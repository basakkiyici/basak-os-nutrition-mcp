"""Macronutrient targets from an energy target (Atwater general factors)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .common import ToolResult
from .errors import NutritionError
from .references import cite
from .rounding import KCAL_DP, NUTRIENT_G_DP, PERCENT_DP, round_half_up

KCAL_PER_G = {"protein": 4.0, "carbohydrate": 4.0, "fat": 9.0}  # Atwater general factors

# IOM (2005) Acceptable Macronutrient Distribution Ranges for adults (percent of energy).
AMDR_ADULT: dict[str, tuple[float, float]] = {
    "protein": (10.0, 35.0),
    "carbohydrate": (45.0, 65.0),
    "fat": (20.0, 35.0),
}
_SUM_TOLERANCE = 0.05  # percentage points


class MacrosRequest(BaseModel):
    energy_kcal: float = Field(gt=0, le=20000, description="Energy target in kcal/day")
    protein_percent: float | None = Field(default=None, ge=0, le=100, description="% of energy")
    protein_g_per_kg: float | None = Field(
        default=None, ge=0, le=10, description="g protein per kg body mass; needs weight_kg"
    )
    fat_percent: float = Field(ge=0, le=100, description="% of energy from fat")
    carbohydrate_percent: float | None = Field(
        default=None,
        ge=0,
        le=100,
        description="% of energy. Omit to take the remainder after protein and fat; if given with the "
        "other two, the three must sum to 100.",
    )
    weight_kg: float | None = Field(default=None, ge=2, le=500, description="Needed for g/kg values")
    age_years: float | None = Field(
        default=None, ge=0, le=120, description="Optional; enables the adult AMDR comparison (>= 19 y)"
    )

    @model_validator(mode="after")
    def _check(self) -> MacrosRequest:
        if (self.protein_percent is None) == (self.protein_g_per_kg is None):
            raise ValueError("provide exactly one of protein_percent or protein_g_per_kg")
        if self.protein_g_per_kg is not None and self.weight_kg is None:
            raise ValueError("weight_kg is required when protein_g_per_kg is used")
        return self


class MacroLine(BaseModel):
    grams: float
    kcal: float
    percent_of_energy: float
    grams_per_kg: float | None = None
    amdr_adult_range_percent: tuple[float, float] | None = None
    within_amdr: bool | None = None


class MacrosResult(ToolResult):
    tool: Literal["calculate_macros"] = "calculate_macros"
    energy_kcal: float
    protein: MacroLine
    carbohydrate: MacroLine
    fat: MacroLine
    energy_factors_kcal_per_g: dict[str, float]
    amdr_status: Literal["compared", "not_compared_age_unknown", "not_compared_not_adult"]


def calculate_macros(req: MacrosRequest) -> MacrosResult:
    energy = req.energy_kcal
    warnings = [
        "Gram values are rounded for display; kcal and percent are derived from unrounded grams. "
        "Alcohol energy is not modelled. Individual protein needs depend on health status; "
        "the IOM adult RDA is 0.8 g/kg/day for healthy adults."
    ]

    if req.protein_percent is not None:
        protein_kcal = energy * req.protein_percent / 100.0
    else:
        assert req.protein_g_per_kg is not None and req.weight_kg is not None
        protein_kcal = req.protein_g_per_kg * req.weight_kg * KCAL_PER_G["protein"]
    fat_kcal = energy * req.fat_percent / 100.0

    if req.carbohydrate_percent is not None:
        carb_kcal = energy * req.carbohydrate_percent / 100.0
        total_pct = (protein_kcal + fat_kcal + carb_kcal) / energy * 100.0
        if abs(total_pct - 100.0) > _SUM_TOLERANCE:
            raise NutritionError(
                "percent_sum_mismatch",
                f"protein + fat + carbohydrate = {total_pct:.2f}% of energy, expected 100% "
                f"(tolerance {_SUM_TOLERANCE} points). Adjust the split or omit carbohydrate_percent "
                "to take the remainder.",
            )
    else:
        carb_kcal = energy - protein_kcal - fat_kcal
        if carb_kcal < -1e-9:
            raise NutritionError(
                "energy_exceeded",
                f"protein and fat alone ({protein_kcal + fat_kcal:.1f} kcal) exceed the energy target "
                f"({energy:.1f} kcal); no energy remains for carbohydrate.",
            )
        carb_kcal = max(carb_kcal, 0.0)

    age = req.age_years
    if age is None:
        amdr_status: Literal["compared", "not_compared_age_unknown", "not_compared_not_adult"] = (
            "not_compared_age_unknown"
        )
    elif age < 19:
        amdr_status = "not_compared_not_adult"
        warnings.append("AMDR comparison is implemented for adults (>= 19 years) only.")
    else:
        amdr_status = "compared"

    def line(name: str, kcal: float) -> MacroLine:
        pct = kcal / energy * 100.0
        rng = AMDR_ADULT[name] if amdr_status == "compared" else None
        within = None if rng is None else rng[0] <= round_half_up(pct, PERCENT_DP) <= rng[1]
        return MacroLine(
            grams=round_half_up(kcal / KCAL_PER_G[name], NUTRIENT_G_DP),
            kcal=round_half_up(kcal, KCAL_DP),
            percent_of_energy=round_half_up(pct, PERCENT_DP),
            grams_per_kg=(
                None if req.weight_kg is None else round_half_up(kcal / KCAL_PER_G[name] / req.weight_kg, NUTRIENT_G_DP)
            ),
            amdr_adult_range_percent=rng,
            within_amdr=within,
        )

    return MacrosResult(
        energy_kcal=energy,
        protein=line("protein", protein_kcal),
        carbohydrate=line("carbohydrate", carb_kcal),
        fat=line("fat", fat_kcal),
        energy_factors_kcal_per_g=dict(KCAL_PER_G),
        amdr_status=amdr_status,
        references=cite("atwater_general_factors", "iom_dri_macronutrients_2005"),
        warnings=warnings,
    )
