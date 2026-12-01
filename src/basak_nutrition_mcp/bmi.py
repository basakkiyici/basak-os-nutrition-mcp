"""Body mass index (WHO adult classification)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import BaseModel, Field

from .common import ToolResult
from .references import cite
from .rounding import BMI_DP

BmiCategory = Literal[
    "underweight_severe",
    "underweight_moderate",
    "underweight_mild",
    "normal_weight",
    "overweight_pre_obese",
    "obesity_class_1",
    "obesity_class_2",
    "obesity_class_3",
]

# (upper bound exclusive, category); WHO TRS 894 (2000), adults >= 18 y.
_CUTOFFS: tuple[tuple[str, BmiCategory], ...] = (
    ("16.00", "underweight_severe"),
    ("17.00", "underweight_moderate"),
    ("18.50", "underweight_mild"),
    ("25.00", "normal_weight"),
    ("30.00", "overweight_pre_obese"),
    ("35.00", "obesity_class_1"),
    ("40.00", "obesity_class_2"),
)


class BmiRequest(BaseModel):
    weight_kg: float = Field(ge=2, le=500, description="Body mass in kilograms")
    height_cm: float = Field(ge=50, le=272, description="Stature in centimetres (NOT metres)")
    age_years: float | None = Field(
        default=None,
        ge=0,
        le=120,
        description="Optional. WHO adult categories are only assigned for age >= 18; without age "
        "only the numeric BMI is returned.",
    )


class BmiResult(ToolResult):
    tool: Literal["calculate_bmi"] = "calculate_bmi"
    weight_kg: float
    height_cm: float
    bmi_kg_per_m2: float = Field(description="Rounded to 1 decimal, half-up")
    category: BmiCategory | None = Field(description="WHO adult category, or null when not assigned")
    category_status: Literal["assigned", "not_assigned_age_unknown", "not_applicable_under_18"]
    category_basis: str


def classify(bmi: Decimal) -> BmiCategory:
    """WHO adult category for an exact ``Decimal`` BMI (boundaries are inclusive at the lower edge)."""
    for upper, category in _CUTOFFS:
        if bmi < Decimal(upper):
            return category
    return "obesity_class_3"


def calculate_bmi(req: BmiRequest) -> BmiResult:
    # Decimal arithmetic on the shortest decimal repr: a BMI of exactly 25.00 is exactly 25.00.
    height_m = Decimal(repr(req.height_cm)) / Decimal(100)
    exact = Decimal(repr(req.weight_kg)) / (height_m * height_m)
    rounded = float(exact.quantize(Decimal(1).scaleb(-BMI_DP), rounding=ROUND_HALF_UP))

    warnings: list[str] = []
    category: BmiCategory | None = None
    if req.age_years is None:
        status = "not_assigned_age_unknown"
        warnings.append("age_years not provided: WHO adult categories were not assigned.")
    elif req.age_years < 18:
        status = "not_applicable_under_18"
        warnings.append(
            "WHO adult BMI categories do not apply under 18 years. Interpret BMI-for-age with "
            "growth-reference percentiles or z-scores, which this tool does not implement."
        )
    else:
        status = "assigned"
        category = classify(exact)
        for upper, _ in _CUTOFFS:
            cut = Decimal(upper)
            if exact < cut and exact.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP) >= cut:
                warnings.append(
                    f"BMI rounds to {rounded} but is below the {upper} cut-off; the category uses the unrounded value."
                )
    if exact < 12 or exact > 60:
        warnings.append("BMI is outside the usual physiological range: verify the weight and height values.")
    warnings.append(
        "BMI does not distinguish fat from lean mass and is a screening indicator, not a diagnosis. "
        "Cut-offs may need adjustment for some populations."
    )
    return BmiResult(
        weight_kg=req.weight_kg,
        height_cm=req.height_cm,
        bmi_kg_per_m2=rounded,
        category=category,
        category_status=status,
        category_basis="WHO TRS 894 adult cut-offs (>= 18 years), classified on the unrounded BMI",
        references=cite("who_bmi_2000"),
        warnings=warnings,
    )
