"""Recipe nutrition: aggregation of weighed ingredients, per serving and per 100 g."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from .aggregate import NutrientAmounts, RawAmounts, aggregate, to_amounts
from .allergens import PENDING_REVIEW_WARNING
from .common import (
    Allergen,
    FoodRef,
    FoodSource,
    Limitation,
    PortionAmount,
    ToolResult,
)
from .lines import ResolvedLine, build_line
from .references import cite
from .rounding import FOOD_G_DP, round_half_up
from .units import Confidence


class RecipeIngredient(BaseModel):
    food: FoodRef
    amount: PortionAmount


class RecipeRequest(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    ingredients: list[RecipeIngredient] = Field(min_length=1, max_length=100)
    servings: float = Field(gt=0, le=10_000, description="Number of equal servings the recipe yields")
    cooked_weight_g: float | None = Field(
        default=None,
        gt=0,
        le=10_000_000,
        description="Optional measured weight of the finished dish. If given, per-100 g values refer to it; "
        "otherwise to the sum of ingredient weights.",
    )


class RecipeLine(BaseModel):
    ingredient: FoodSource
    grams: float
    conversion_method: str
    conversion_confidence: Confidence
    nutrients: NutrientAmounts


class RecipeAllergens(BaseModel):
    contains: list[Allergen] = Field(description="Union of allergens declared by any ingredient")
    may_contain: list[Allergen]
    unresolved_ingredients: list[str] = Field(
        description="Ingredients whose allergen declaration is missing or incomplete"
    )
    declaration_complete: bool = Field(
        description="True only if every ingredient has a complete declaration. Never a safety guarantee."
    )


class RecipeResult(ToolResult):
    tool: Literal["calculate_recipe_nutrition"] = "calculate_recipe_nutrition"
    recipe_name: str | None = None
    servings: float | None = None
    total_ingredient_weight_g: float | None = None
    per_100g_basis: Literal["cooked_weight_g", "sum_of_ingredient_weights"] | None = None
    per_100g_basis_weight_g: float | None = None
    total: NutrientAmounts | None = None
    per_serving: NutrientAmounts | None = None
    per_100g: NutrientAmounts | None = None
    incomplete_nutrients: dict[str, list[str]] = Field(
        default_factory=dict,
        description="nutrient -> ingredients with NO data. A listed nutrient's total is a LOWER BOUND.",
    )
    ingredients: list[RecipeLine] = Field(default_factory=list)
    allergens: RecipeAllergens | None = None


def _scaled(raw: RawAmounts, factor: float) -> RawAmounts:
    return {k: None if v is None else v * factor for k, v in raw.items()}


def calculate_recipe_nutrition(req: RecipeRequest) -> RecipeResult:
    built: list[ResolvedLine] = []
    problems: list[str] = []
    for i, ing in enumerate(req.ingredients):
        resolved, problem = build_line(ing.food, ing.amount, f"ingredient {i + 1}")
        if resolved:
            built.append(resolved)
        if problem:
            problems.append(problem)
    if problems:
        return RecipeResult(
            status="limitation",
            recipe_name=req.name,
            limitation=Limitation(
                code="ingredient_conversion_failed",
                message="The recipe was not calculated because some ingredient amounts cannot be converted to "
                "grams reliably (nothing is guessed or dropped): " + "; ".join(problems),
            ),
            references=cite("usda_fdc_sr_legacy"),
        )

    lines = [b.line for b in built]
    totals, missing = aggregate(lines)
    total_g = sum(line.grams for line in lines)
    warnings: list[str] = [
        "No cooking retention or yield factors are applied: values are those of the ingredients as entered. "
        "Cooking, draining and losses change nutrient content and weight."
    ]
    if req.cooked_weight_g is None:
        basis, basis_g = "sum_of_ingredient_weights", total_g
        warnings.append(
            "per_100g uses the sum of ingredient weights; supply cooked_weight_g for per-100 g of the finished dish."
        )
    else:
        basis, basis_g = "cooked_weight_g", req.cooked_weight_g
    if missing:
        warnings.append(
            "Some nutrients are missing for some ingredients; their totals are lower bounds (see "
            "incomplete_nutrients). Missing data is never treated as zero."
        )
    provenance = {line.food.source.provenance for line in lines}
    if "user_supplied" in provenance:
        warnings.append("Some values are user_supplied; their accuracy depends on the cited source.")

    contains: set[str] = set()
    may: set[str] = set()
    unresolved: list[str] = []
    for line in lines:
        info = line.food.allergens
        if info is None or not info.complete or line.food.curation_pending_review:
            unresolved.append(line.label)
        if info is not None:
            contains.update(info.contains)
            may.update(info.may_contain)

    if any(line.food.curation_pending_review for line in lines):
        warnings.append(PENDING_REVIEW_WARNING)

    return RecipeResult(
        recipe_name=req.name,
        servings=req.servings,
        total_ingredient_weight_g=round_half_up(total_g, FOOD_G_DP),
        per_100g_basis=basis,
        per_100g_basis_weight_g=round_half_up(basis_g, FOOD_G_DP),
        total=to_amounts(totals),
        per_serving=to_amounts(_scaled(totals, 1.0 / req.servings)),
        per_100g=to_amounts(_scaled(totals, 100.0 / basis_g)),
        incomplete_nutrients=missing,
        ingredients=[
            RecipeLine(
                ingredient=b.line.food.source,
                grams=round_half_up(b.line.grams, FOOD_G_DP),
                conversion_method=b.factor.method,
                conversion_confidence=b.factor.confidence,
                nutrients=to_amounts(aggregate([b.line])[0]),
            )
            for b in built
        ],
        allergens=RecipeAllergens(
            contains=sorted(contains),
            may_contain=sorted(may),
            unresolved_ingredients=unresolved,
            declaration_complete=not unresolved,
        ),
        references=cite("usda_fdc_sr_legacy", "nist_si_units"),
        warnings=warnings,
    )
