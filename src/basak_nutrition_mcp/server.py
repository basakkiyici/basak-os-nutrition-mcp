"""MCP server: registers the calculation engines as tools.

Each tool's input schema is generated from the engine's Pydantic request model, so validation rules
live in exactly one place. Tool functions are pure and read-only (no network, no filesystem writes).
"""

from __future__ import annotations

import inspect
import json
from collections.abc import Callable
from typing import Annotated, Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field, ValidationError

from . import __version__
from .allergens import CheckAllergensRequest, CheckAllergensResult, check_allergens
from .bmi import BmiRequest, BmiResult, calculate_bmi
from .common import DISCLAIMER, ToolResult
from .diet import CheckDietaryConstraintsRequest, CheckDietaryConstraintsResult, check_dietary_constraints
from .energy import BmrRequest, BmrResult, TdeeRequest, TdeeResult, calculate_bmr, calculate_tdee
from .errors import NutritionError
from .foods import FoodSummary, dataset_info, search_foods
from .macros import MacrosRequest, MacrosResult, calculate_macros
from .meal_plan import MealPlanRequest, MealPlanResult, validate_meal_plan
from .portion import (
    ConvertPortionRequest,
    ConvertPortionResult,
    FoodPortionRequest,
    FoodPortionResult,
    calculate_food_portion,
    convert_portion,
)
from .recipe import RecipeRequest, RecipeResult, calculate_recipe_nutrition
from .references import cite
from .rounding import ROUNDING_POLICY

INSTRUCTIONS = f"""\
BASAK OS Nutrition MCP: deterministic nutrition calculation and dietary validation.

Rules for using these tools:
1. NEVER invent nutrition values, portion weights or allergen information. Use bundled foods (find ids with
   search_foods) or pass custom_food with values copied from a cited source (package label, database).
   Omit any nutrient you do not have; missing data is reported as missing, never as zero.
2. If a tool returns status "limitation", relay the limitation to the user. Do not substitute a guess.
3. Allergen and diet results are about the PROVIDED DATA only. "no_known_conflict" is never a guarantee of
   safety; always present 'unknown' and 'insufficient_information' items to the user.
4. Equation choice (BMR) and activity level (TDEE) have no defaults: ask the user or the supervising
   professional rather than choosing silently.
5. This server is decision-support software, not a medical device, and is not clinically validated.

Rounding: {ROUNDING_POLICY}
""".strip()


def _format_validation_error(exc: ValidationError) -> str:
    parts = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err["loc"])
        parts.append(f"{loc + ': ' if loc else ''}{err['msg']}")
    return "Invalid input: " + "; ".join(parts)


def _make_tool(
    model: type[BaseModel],
    core: Callable[[Any], ToolResult],
    result: type[ToolResult],
    name: str,
    description: str,
) -> Callable[..., ToolResult]:
    """Build a tool function whose flat signature mirrors ``model``'s fields."""
    params = [
        inspect.Parameter(
            field_name,
            inspect.Parameter.KEYWORD_ONLY,
            annotation=Annotated[info.annotation, info],
        )
        for field_name, info in model.model_fields.items()
    ]

    def tool(**kwargs: Any) -> ToolResult:
        try:
            return core(model(**kwargs))
        except ValidationError as exc:
            raise ToolError(_format_validation_error(exc)) from None
        except NutritionError as exc:
            raise ToolError(str(exc)) from None

    tool.__name__ = name
    tool.__doc__ = description
    tool.__signature__ = inspect.Signature(params, return_annotation=result)  # type: ignore[attr-defined]
    tool.__annotations__ = {p.name: p.annotation for p in params} | {"return": result}
    return tool


# --- search_foods (supporting tool) --------------------------------------------------------


class SearchFoodsRequest(BaseModel):
    query: str = Field(default="", max_length=100, description="Words to match, e.g. 'whole milk'; empty lists foods")
    limit: int = Field(default=10, ge=1, le=50)


class SearchFoodsResult(ToolResult):
    tool: str = "search_foods"
    dataset: dict[str, Any]
    count: int
    foods: list[FoodSummary]


def _search(req: SearchFoodsRequest) -> SearchFoodsResult:
    foods = search_foods(req.query, req.limit)
    return SearchFoodsResult(
        dataset=dataset_info(),
        count=len(foods),
        foods=foods,
        references=cite("usda_fdc_sr_legacy"),
        warnings=["Small illustrative sample, not a complete food composition database."],
    )


# --- registry ----------------------------------------------------------------------------

_READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)

TOOL_SPECS: list[tuple[str, str, type[BaseModel], Callable[[Any], ToolResult], type[ToolResult], str]] = [
    (
        "calculate_bmi",
        "Calculate BMI",
        BmiRequest,
        calculate_bmi,
        BmiResult,
        "Body mass index (kg/m2) with the WHO adult category. Height is in centimetres. Categories are only "
        "assigned for age >= 18 (WHO TRS 894). Screening indicator, not a diagnosis.",
    ),
    (
        "calculate_bmr",
        "Calculate BMR (resting energy)",
        BmrRequest,
        calculate_bmr,
        BmrResult,
        "Estimate resting energy expenditure (kcal/day) for ADULTS with a published equation: "
        "mifflin_st_jeor (1990, simplified coefficients 10/6.25/-5), mifflin_st_jeor_unrounded (9.99/6.25/-4.92), "
        "harris_benedict_revised_1984 (Roza & Shizgal) or harris_benedict_original_1919. "
        "The equation and sex coefficient category must be given explicitly.",
    ),
    (
        "calculate_tdee",
        "Calculate TDEE (total daily energy)",
        TdeeRequest,
        calculate_tdee,
        TdeeResult,
        "Total daily energy expenditure = BMR x physical activity level (PAL). Provide a BMR value or the inputs to "
        "compute it, and exactly one of pal or activity_level. Estimate only; do not add exercise calories on top.",
    ),
    (
        "calculate_macros",
        "Calculate macronutrient targets",
        MacrosRequest,
        calculate_macros,
        MacrosResult,
        "Convert an energy target into grams of protein, carbohydrate and fat using Atwater general factors "
        "(4/4/9 kcal/g). Protein may be given as percent of energy or g/kg. Compares to adult IOM AMDR when age "
        "is given.",
    ),
    (
        "calculate_food_portion",
        "Nutrition of a food portion",
        FoodPortionRequest,
        calculate_food_portion,
        FoodPortionResult,
        "Nutrient amounts for a portion of ONE food given as grams or a food-specific household measure "
        "(e.g. '1 cup' of milk). Uses bundled USDA data (see search_foods) or a custom_food with a cited source. "
        "Returns status 'limitation' if no reliable weight for the unit exists. Missing nutrients are null.",
    ),
    (
        "convert_portion",
        "Convert a food portion between units",
        ConvertPortionRequest,
        convert_portion,
        ConvertPortionResult,
        "Convert a quantity of ONE food between units. Mass-to-mass is exact; household measures use that food's "
        "recorded gram weights; other volume conversions are derived and flagged. Returns status 'limitation' "
        "instead of guessing when no reliable data exist.",
    ),
    (
        "validate_meal_plan",
        "Validate a meal plan",
        MealPlanRequest,
        validate_meal_plan,
        MealPlanResult,
        "Check a multi-day meal plan against explicit per-day nutrient ranges and optional allergen/diet "
        "restrictions. Only the supplied criteria are checked (no hidden defaults). Returns pass / fail / "
        "incomplete; missing data is never counted as zero.",
    ),
    (
        "check_allergens",
        "Check foods for allergen conflicts",
        CheckAllergensRequest,
        check_allergens,
        CheckAllergensResult,
        "Screen foods for allergens to avoid. Per item and allergen returns known_conflict, possible_cross_contact, "
        "unknown, insufficient_information or no_known_conflict. Never a guarantee of safety; 'unknown' means data "
        "are missing or incomplete.",
    ),
    (
        "check_dietary_constraints",
        "Check foods against dietary patterns",
        CheckDietaryConstraintsRequest,
        check_dietary_constraints,
        CheckDietaryConstraintsResult,
        "Check foods against vegan, vegetarian, pescatarian, gluten_free or dairy_free patterns. Reports conflict, "
        "unknown, insufficient_information or compatible_per_provided_data. Not a certification.",
    ),
    (
        "calculate_recipe_nutrition",
        "Calculate recipe nutrition",
        RecipeRequest,
        calculate_recipe_nutrition,
        RecipeResult,
        "Aggregate nutrients for a recipe: totals, per serving and per 100 g, with per-ingredient detail, "
        "incomplete-data reporting and an allergen roll-up. No cooking retention/yield factors are applied.",
    ),
    (
        "search_foods",
        "Search bundled foods",
        SearchFoodsRequest,
        _search,
        SearchFoodsResult,
        "Find bundled food ids (small USDA FoodData Central SR Legacy sample) with the units available for each. "
        "Use these ids in other tools; never invent a food_id.",
    ),
]


def create_server() -> MCPServer:
    """Build the MCP server with all tools and resources registered."""
    server = MCPServer(
        name="basak-os-nutrition",
        title="BASAK OS Nutrition MCP",
        instructions=INSTRUCTIONS,
        version=__version__,
    )
    for name, title, model, core, result, description in TOOL_SPECS:
        server.tool(name=name, title=title, description=description, annotations=_READ_ONLY)(
            _make_tool(model, core, result, name, description)
        )

    @server.resource("nutrition://foods", name="bundled_foods", mime_type="application/json")
    def bundled_foods() -> str:
        """Index of the bundled sample foods and their available units."""
        return json.dumps(
            {
                "dataset": dataset_info(),
                "foods": [f.model_dump() for f in search_foods("", limit=1000)],
            },
            indent=2,
        )

    @server.resource("nutrition://limitations", name="limitations", mime_type="text/plain")
    def limitations() -> str:
        """Scope, data and clinical limitations of this server."""
        return (
            f"{DISCLAIMER}\n\n"
            "- Adult equations only; pediatric, pregnancy, lactation, oedema, amputation and acute illness are "
            "out of scope.\n"
            "- Bundled foods are a small illustrative sample of USDA SR Legacy; allergen and animal-origin tags are "
            "project-curated and not exhaustive.\n"
            "- 'no_known_conflict' / 'compatible_per_provided_data' never guarantee safety.\n"
            "- No cooking retention or yield factors; no micronutrients beyond sodium, fibre, sugars, saturated fat.\n"
            "- No patient data is stored or transmitted; all tools are local and read-only.\n"
        )

    return server
