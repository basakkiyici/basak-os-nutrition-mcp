"""Nutrient scaling and aggregation with explicit handling of missing data."""

from __future__ import annotations

import math
from dataclasses import dataclass

from pydantic import BaseModel, Field

from .common import NUTRIENT_KEYS, Nutrients, PortionAmount
from .foods import ResolvedFood
from .rounding import FOOD_G_DP, KCAL_DP, NUTRIENT_G_DP, NUTRIENT_MG_DP, round_half_up
from .units import NoConversion, UnitFactor, grams_per_unit

_DP = {
    "energy_kcal": KCAL_DP,
    "protein_g": NUTRIENT_G_DP,
    "fat_g": NUTRIENT_G_DP,
    "saturated_fat_g": NUTRIENT_G_DP,
    "carbohydrate_g": NUTRIENT_G_DP,
    "sugars_g": NUTRIENT_G_DP,
    "fiber_g": NUTRIENT_G_DP,
    "sodium_mg": NUTRIENT_MG_DP,
}


class NutrientAmounts(BaseModel):
    """Rounded nutrient amounts; ``None`` = no data (never zero by default)."""

    energy_kcal: float | None = Field(default=None, description="kcal")
    protein_g: float | None = Field(default=None, description="g")
    fat_g: float | None = Field(default=None, description="g")
    saturated_fat_g: float | None = Field(default=None, description="g")
    carbohydrate_g: float | None = Field(default=None, description="g")
    sugars_g: float | None = Field(default=None, description="g")
    fiber_g: float | None = Field(default=None, description="g")
    sodium_mg: float | None = Field(default=None, description="mg")


RawAmounts = dict[str, float | None]


def to_amounts(raw: RawAmounts) -> NutrientAmounts:
    """Round raw (unrounded) amounts according to the rounding policy."""
    return NutrientAmounts(**{k: None if v is None else round_half_up(v, _DP[k]) for k, v in raw.items()})


def scale_nutrients(per_100g: Nutrients, grams: float) -> RawAmounts:
    """Amounts for ``grams`` of a food given per-100 g values (unrounded)."""
    return {k: None if getattr(per_100g, k) is None else getattr(per_100g, k) * grams / 100.0 for k in NUTRIENT_KEYS}


def portion_grams(food: ResolvedFood, amount: PortionAmount) -> tuple[float, UnitFactor]:
    """Mass in grams for ``amount`` of ``food``; raises :class:`NoConversion` if unsupported."""
    factor = grams_per_unit(food, amount.unit)
    grams = amount.quantity * factor.grams_per_unit
    if not math.isfinite(grams):
        raise NoConversion(amount.unit, [])
    return grams, factor


@dataclass(frozen=True)
class Line:
    """One resolved ingredient/portion: ``label`` is how it is shown in messages."""

    label: str
    food: ResolvedFood
    grams: float


def aggregate(lines: list[Line]) -> tuple[RawAmounts, dict[str, list[str]]]:
    """Sum nutrients over ``lines``.

    Returns ``(totals, missing)``. A total is ``None`` if *no* line has data for that nutrient;
    if only some do, the total is a **lower bound** and ``missing[nutrient]`` lists the lines
    without data. Summation uses ``math.fsum`` for order-independent results.
    """
    totals: RawAmounts = {}
    missing: dict[str, list[str]] = {}
    for key in NUTRIENT_KEYS:
        parts: list[float] = []
        absent: list[str] = []
        for line in lines:
            value = getattr(line.food.nutrients, key)
            if value is None:
                absent.append(line.label)
            else:
                parts.append(value * line.grams / 100.0)
        totals[key] = math.fsum(parts) if parts else None
        if absent:
            missing[key] = absent
    return totals, missing


def food_grams_rounded(grams: float) -> float:
    return round_half_up(grams, FOOD_G_DP)
