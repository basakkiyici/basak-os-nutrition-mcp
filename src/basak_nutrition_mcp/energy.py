"""Resting energy expenditure (BMR) equations and total daily energy expenditure (TDEE)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .common import ToolResult
from .errors import NutritionError
from .references import cite
from .rounding import KCAL_DP, round_half_up

KJ_PER_KCAL = 4.184  # thermochemical calorie

Equation = Literal[
    "mifflin_st_jeor",
    "mifflin_st_jeor_unrounded",
    "harris_benedict_revised_1984",
    "harris_benedict_original_1919",
]
Sex = Literal["male", "female"]

# equation -> {sex: (intercept, weight_coef [per kg], height_coef [per cm], age_coef [per year])}
_COEFFICIENTS: dict[str, dict[str, tuple[float, float, float, float]]] = {
    # Simplified sex-specific form printed in the Mifflin et al. (1990) abstract: 10, 6.25, -5, +5 / -161.
    "mifflin_st_jeor": {
        "male": (5.0, 10.0, 6.25, -5.0),
        "female": (-161.0, 10.0, 6.25, -5.0),
    },
    # Combined regression as published: 9.99*w + 6.25*h - 4.92*a + 166*sex(male=1) - 161  =>  male +5, female -161.
    "mifflin_st_jeor_unrounded": {
        "male": (5.0, 9.99, 6.25, -4.92),
        "female": (-161.0, 9.99, 6.25, -4.92),
    },
    "harris_benedict_revised_1984": {
        "male": (88.362, 13.397, 4.799, -5.677),
        "female": (447.593, 9.247, 3.098, -4.330),
    },
    "harris_benedict_original_1919": {
        "male": (66.4730, 13.7516, 5.0033, -6.7550),
        "female": (655.0955, 9.5634, 1.8496, -4.6756),
    },
}
_REFERENCE_IDS: dict[str, str] = {
    "mifflin_st_jeor": "mifflin_1990",
    "mifflin_st_jeor_unrounded": "mifflin_1990",
    "harris_benedict_revised_1984": "roza_shizgal_1984",
    "harris_benedict_original_1919": "harris_benedict_1919",
}

# Conventional activity multipliers (widely used with BMR equations; NOT a primary-validated PAL scale).
ACTIVITY_MULTIPLIERS: dict[str, float] = {
    "sedentary": 1.2,
    "lightly_active": 1.375,
    "moderately_active": 1.55,
    "very_active": 1.725,
    "extra_active": 1.9,
}
ActivityLevel = Literal["sedentary", "lightly_active", "moderately_active", "very_active", "extra_active"]


def bmr_kcal(equation: str, sex: str, weight_kg: float, height_cm: float, age_years: float) -> float:
    """Unrounded BMR in kcal/day. Pure function; the single place the coefficients are applied."""
    a, w, h, y = _COEFFICIENTS[equation][sex]
    return a + w * weight_kg + h * height_cm + y * age_years


def _formula_text(equation: str, sex: str) -> str:
    a, w, h, y = _COEFFICIENTS[equation][sex]
    return f"{a:g} + {w:g}*weight_kg + {h:g}*height_cm - {abs(y):g}*age_years"


class BmrRequest(BaseModel):
    equation: Equation = Field(
        description="Equation to use. There is no default: the choice of equation is a professional "
        "decision and results differ between equations."
    )
    sex: Sex = Field(
        description="Sex category whose coefficients the published equation requires. Never inferred "
        "from names or other data."
    )
    weight_kg: float = Field(ge=20, le=500, description="Body mass in kilograms")
    height_cm: float = Field(ge=100, le=272, description="Stature in centimetres (NOT metres)")
    age_years: float = Field(ge=0, le=120, description="Age in whole or fractional years (adults only)")


class BmrResult(ToolResult):
    tool: Literal["calculate_bmr"] = "calculate_bmr"
    equation: Equation
    formula: str
    bmr_kcal_per_day: float
    bmr_kj_per_day: float
    terminology: str = (
        "Predictive equations estimate resting energy expenditure (REE/RMR), commonly labelled BMR. "
        "The value is an estimate, not a measurement."
    )


def _bmr_checked(req: BmrRequest) -> tuple[float, list[str]]:
    """Unrounded BMR plus warnings; raises for out-of-scope ages. Shared by BMR and TDEE."""
    if req.age_years < 18:
        raise NutritionError(
            "age_out_of_scope",
            "These equations are for adults (>= 18 years). Children and adolescents need age-specific "
            "methods (e.g. Schofield), which are not implemented.",
        )
    kcal = bmr_kcal(req.equation, req.sex, req.weight_kg, req.height_cm, req.age_years)
    warnings = [
        "Estimates only: individual resting energy expenditure can differ by hundreds of kcal/day. "
        "Equations are not reliable in pregnancy, lactation, oedema, amputation or acute illness.",
    ]
    if req.equation.startswith("mifflin_st_jeor") and not 19 <= req.age_years <= 78:
        warnings.append("Age is outside the 19-78 years range of the Mifflin et al. (1990) study sample.")
    return kcal, warnings


def calculate_bmr(req: BmrRequest) -> BmrResult:
    kcal, warnings = _bmr_checked(req)
    return BmrResult(
        equation=req.equation,
        formula=_formula_text(req.equation, req.sex),
        bmr_kcal_per_day=round_half_up(kcal, KCAL_DP),
        bmr_kj_per_day=round_half_up(kcal * KJ_PER_KCAL, KCAL_DP),
        references=cite(_REFERENCE_IDS[req.equation]),
        warnings=warnings,
    )


# --- TDEE --------------------------------------------------------------------------------


def pal_category(pal: float) -> str:
    """FAO/WHO/UNU (2004) lifestyle categories by PAL value."""
    if pal < 1.40:
        return "below_1.40_(below_typical_free_living_range)"
    if pal < 1.70:
        return "sedentary_or_light_activity_lifestyle_(1.40-1.69)"
    if pal < 2.00:
        return "active_or_moderately_active_lifestyle_(1.70-1.99)"
    if pal <= 2.40:
        return "vigorous_lifestyle_(2.00-2.40)"
    return "above_2.40_(above_typical_free_living_range)"


class TdeeRequest(BaseModel):
    # Energy source: EITHER a ready BMR value OR the inputs to compute one.
    bmr_kcal_per_day: float | None = Field(
        default=None, ge=300, le=6000, description="BMR/REE in kcal/day (e.g. from calculate_bmr)"
    )
    equation: Equation | None = Field(default=None, description="Needed with sex/weight/height/age if no bmr value")
    sex: Sex | None = None
    weight_kg: float | None = Field(default=None, ge=20, le=500)
    height_cm: float | None = Field(default=None, ge=100, le=272)
    age_years: float | None = Field(default=None, ge=0, le=120)
    # Activity: EITHER an explicit PAL OR a named conventional level. No silent default.
    pal: float | None = Field(
        default=None,
        ge=1.0,
        le=2.5,
        description="Physical activity level (TDEE/BMR ratio). Provide this OR activity_level.",
    )
    activity_level: ActivityLevel | None = Field(
        default=None,
        description="Conventional multiplier: sedentary 1.2, lightly_active 1.375, moderately_active 1.55, "
        "very_active 1.725, extra_active 1.9. Provide this OR pal.",
    )

    @model_validator(mode="after")
    def _check(self) -> TdeeRequest:
        if (self.pal is None) == (self.activity_level is None):
            raise ValueError("provide exactly one of pal or activity_level (there is no default activity level)")
        inputs = (self.equation, self.sex, self.weight_kg, self.height_cm, self.age_years)
        if self.bmr_kcal_per_day is not None:
            if any(v is not None for v in inputs):
                raise ValueError("provide either bmr_kcal_per_day OR equation/sex/weight/height/age, not both")
        elif any(v is None for v in inputs):
            raise ValueError("provide bmr_kcal_per_day, or all of equation, sex, weight_kg, height_cm and age_years")
        return self


class TdeeResult(ToolResult):
    tool: Literal["calculate_tdee"] = "calculate_tdee"
    tdee_kcal_per_day: float
    tdee_kj_per_day: float
    bmr_kcal_per_day_used: float
    bmr_source: str
    pal_used: float
    pal_source: str
    pal_category: str


def calculate_tdee(req: TdeeRequest) -> TdeeResult:
    warnings = [
        "TDEE is an estimate. The activity multiplier already represents habitual activity including "
        "exercise: do not add exercise calories on top (double counting).",
    ]
    refs = ["fao_who_unu_2004"]
    if req.bmr_kcal_per_day is not None:
        bmr = req.bmr_kcal_per_day
        source = "caller_supplied"
    else:
        if (
            req.equation is None
            or req.sex is None
            or req.weight_kg is None
            or req.height_cm is None
            or req.age_years is None
        ):  # unreachable after validation; keeps the type checker honest
            raise NutritionError("missing_inputs", "BMR inputs are incomplete")
        bmr, bmr_warnings = _bmr_checked(
            BmrRequest(
                equation=req.equation,
                sex=req.sex,
                weight_kg=req.weight_kg,
                height_cm=req.height_cm,
                age_years=req.age_years,
            )
        )
        source = f"computed:{req.equation}"
        refs.append(_REFERENCE_IDS[req.equation])
        warnings.extend(bmr_warnings)
    if req.pal is not None:
        pal, pal_source = req.pal, "caller_supplied"
    else:
        pal = ACTIVITY_MULTIPLIERS[str(req.activity_level)]
        pal_source = f"conventional_multiplier:{req.activity_level}"
        warnings.append(
            "Named activity levels use conventional multipliers (1.2-1.9) that are widely used but are not "
            "a primary-validated PAL scale; prefer an explicit PAL where one can be justified."
        )
    tdee = bmr * pal
    return TdeeResult(
        tdee_kcal_per_day=round_half_up(tdee, KCAL_DP),
        tdee_kj_per_day=round_half_up(tdee * KJ_PER_KCAL, KCAL_DP),
        bmr_kcal_per_day_used=round_half_up(bmr, KCAL_DP),
        bmr_source=source,
        pal_used=pal,
        pal_source=pal_source,
        pal_category=pal_category(pal),
        references=cite(*refs),
        warnings=warnings,
    )
