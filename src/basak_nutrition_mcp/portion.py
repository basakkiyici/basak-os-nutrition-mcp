"""Food portion nutrition (``calculate_food_portion``) and unit conversion (``convert_portion``)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from .aggregate import NutrientAmounts, portion_grams, scale_nutrients, to_amounts
from .common import NUTRIENT_KEYS, FoodRef, FoodSource, Limitation, PortionAmount, ToolResult
from .foods import resolve_food
from .references import Citation, cite
from .rounding import FOOD_G_DP, round_half_up
from .units import Confidence, NoConversion, canonical_unit, grams_per_unit

_DATA_REFS = {"bundled_usda_sr_legacy": "usda_fdc_sr_legacy"}


def _limitation(unit: str, available: list[str], what: str) -> Limitation:
    return Limitation(
        code="no_reliable_conversion",
        message=f"No reliable {what} data is available for unit '{unit}' for this food. "
        "No generic default is applied; weigh the food in grams, or supply a measure for this food "
        "via custom_food.measures / density_g_per_ml.",
        available_units=available,
    )


def _refs_for(source: FoodSource, *extra: str) -> list[Citation]:
    ids = list(extra)
    if source.provenance in _DATA_REFS:
        ids.append(_DATA_REFS[source.provenance])
    return cite(*ids)


# --- calculate_food_portion --------------------------------------------------------------


class FoodPortionRequest(BaseModel):
    food: FoodRef
    amount: PortionAmount


class FoodPortionResult(ToolResult):
    tool: Literal["calculate_food_portion"] = "calculate_food_portion"
    food: FoodSource | None = None
    grams: float | None = Field(default=None, description="Edible portion mass used, 2 dp")
    conversion_method: str | None = None
    conversion_confidence: Confidence | None = None
    nutrients: NutrientAmounts | None = Field(default=None, description="Amounts in this portion")
    nutrients_per_100g: NutrientAmounts | None = None
    missing_nutrients: list[str] = Field(
        default_factory=list, description="Nutrients with no data for this food (null, not zero)"
    )


def calculate_food_portion(req: FoodPortionRequest) -> FoodPortionResult:
    food = resolve_food(req.food)
    assert food is not None
    try:
        grams, factor = portion_grams(food, req.amount)
    except NoConversion as exc:
        return FoodPortionResult(
            status="limitation",
            food=food.source,
            limitation=_limitation(exc.unit, exc.available, "portion-weight"),
            references=_refs_for(food.source),
        )
    per100 = to_amounts({k: getattr(food.nutrients, k) for k in NUTRIENT_KEYS})
    warnings: list[str] = []
    if factor.note:
        warnings.append(factor.note)
    if food.note:
        warnings.append(food.note)
    return FoodPortionResult(
        food=food.source,
        grams=round_half_up(grams, FOOD_G_DP),
        conversion_method=factor.method,
        conversion_confidence=factor.confidence,
        nutrients=to_amounts(scale_nutrients(food.nutrients, grams)),
        nutrients_per_100g=per100,
        missing_nutrients=[k for k in NUTRIENT_KEYS if getattr(food.nutrients, k) is None],
        references=_refs_for(food.source, *(["nist_si_units"] if factor.confidence == "exact" else [])),
        warnings=warnings,
    )


# --- convert_portion ---------------------------------------------------------------------


class ConvertPortionRequest(BaseModel):
    food: FoodRef
    quantity: float = Field(gt=0, le=1_000_000)
    from_unit: str = Field(min_length=1, max_length=60)
    to_unit: str = Field(min_length=1, max_length=60)


class ConvertPortionResult(ToolResult):
    tool: Literal["convert_portion"] = "convert_portion"
    food: FoodSource | None = None
    quantity: float
    from_unit: str
    to_unit: str
    converted_quantity: float | None = Field(default=None, description="4 significant decimals, half-up")
    equivalent_grams: float | None = None
    from_method: str | None = None
    to_method: str | None = None
    conversion_confidence: Confidence | None = Field(
        default=None,
        description="Weakest confidence among the two legs (exact > recorded > user_supplied > derived)",
    )


_RANK: dict[str, int] = {"exact": 0, "recorded": 1, "user_supplied": 2, "derived": 3}


def convert_portion(req: ConvertPortionRequest) -> ConvertPortionResult:
    food = resolve_food(req.food)
    assert food is not None
    base = {
        "food": food.source,
        "quantity": req.quantity,
        "from_unit": req.from_unit,
        "to_unit": req.to_unit,
    }
    try:
        src = grams_per_unit(food, req.from_unit)
        dst = grams_per_unit(food, req.to_unit)
    except NoConversion as exc:
        return ConvertPortionResult(
            status="limitation",
            limitation=_limitation(exc.unit, exc.available, "food-specific conversion"),
            references=_refs_for(food.source),
            **base,
        )
    grams = req.quantity * src.grams_per_unit
    converted = grams / dst.grams_per_unit
    weakest = max((src.confidence, dst.confidence), key=lambda c: _RANK[c])
    warnings = [n for n in (src.note, dst.note) if n]
    if canonical_unit(req.from_unit) == canonical_unit(req.to_unit):
        warnings.append("from_unit and to_unit are the same; the quantity is returned unchanged.")
    if food.note:
        warnings.append(food.note)
    return ConvertPortionResult(
        converted_quantity=round_half_up(converted, 4),
        equivalent_grams=round_half_up(grams, FOOD_G_DP),
        from_method=src.method,
        to_method=dst.method,
        conversion_confidence=weakest,
        references=_refs_for(food.source, "nist_si_units"),
        warnings=list(dict.fromkeys(warnings)),
        **base,
    )
