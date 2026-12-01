import math

import pytest
from pydantic import ValidationError

from basak_nutrition_mcp.bmi import BmiRequest, calculate_bmi


def bmi(weight: float, height: float, age: float | None = 30):
    return calculate_bmi(BmiRequest(weight_kg=weight, height_cm=height, age_years=age))


def test_basic_value_and_units() -> None:
    r = bmi(70, 175)  # 70 / 1.75^2 = 22.857...
    assert r.bmi_kg_per_m2 == 22.9
    assert r.category == "normal_weight"
    assert r.category_status == "assigned"
    assert r.references[0].id == "who_bmi_2000"


# height 200 cm => h^2 = 4.0 m^2 exactly, so BMI = weight / 4. Cut-offs are inclusive at the lower edge.
@pytest.mark.parametrize(
    ("weight", "expected"),
    [
        (63.96, "underweight_severe"),  # 15.99
        (64.0, "underweight_moderate"),  # 16.00
        (67.96, "underweight_moderate"),  # 16.99
        (68.0, "underweight_mild"),  # 17.00
        (73.96, "underweight_mild"),  # 18.49
        (74.0, "normal_weight"),  # 18.50
        (99.96, "normal_weight"),  # 24.99
        (100.0, "overweight_pre_obese"),  # 25.00 exactly
        (119.96, "overweight_pre_obese"),  # 29.99
        (120.0, "obesity_class_1"),  # 30.00
        (139.96, "obesity_class_1"),
        (140.0, "obesity_class_2"),  # 35.00
        (159.96, "obesity_class_2"),
        (160.0, "obesity_class_3"),  # 40.00
        (200.0, "obesity_class_3"),
    ],
)
def test_who_category_boundaries(weight: float, expected: str) -> None:
    assert bmi(weight, 200).category == expected


def test_category_uses_unrounded_value_and_warns_when_rounding_crosses_cutoff() -> None:
    r = bmi(99.84, 200)  # 24.96 -> displays 25.0 but is below the cut-off
    assert r.bmi_kg_per_m2 == 25.0
    assert r.category == "normal_weight"
    assert any("rounds to 25.0" in w for w in r.warnings)


def test_no_category_without_age() -> None:
    r = bmi(70, 175, age=None)
    assert r.category is None
    assert r.category_status == "not_assigned_age_unknown"
    assert r.bmi_kg_per_m2 == 22.9


@pytest.mark.parametrize("age", [0, 5, 17, 17.99])
def test_no_adult_category_under_18(age: float) -> None:
    r = bmi(40, 150, age=age)
    assert r.category is None
    assert r.category_status == "not_applicable_under_18"
    assert any("growth-reference" in w for w in r.warnings)


def test_age_18_gets_category() -> None:
    assert bmi(70, 175, age=18).category == "normal_weight"


def test_implausible_bmi_warns() -> None:
    assert any("verify" in w for w in bmi(2, 272).warnings)  # BMI 0.27
    assert any("verify" in w for w in bmi(400, 120).warnings)  # BMI 277


@pytest.mark.parametrize(
    "kwargs",
    [
        {"weight_kg": 0, "height_cm": 170},
        {"weight_kg": -70, "height_cm": 170},
        {"weight_kg": 70, "height_cm": 0},
        {"weight_kg": 70, "height_cm": 1.7},  # metres entered as cm
        {"weight_kg": 70, "height_cm": 500},
        {"weight_kg": 1000, "height_cm": 170},
        {"weight_kg": math.nan, "height_cm": 170},
        {"weight_kg": 70, "height_cm": math.inf},
        {"weight_kg": 70, "height_cm": 170, "age_years": -1},
        {"weight_kg": 70, "height_cm": 170, "age_years": 200},
    ],
)
def test_invalid_inputs_rejected(kwargs: dict) -> None:
    with pytest.raises(ValidationError):
        BmiRequest(**kwargs)


def test_missing_required_values_rejected() -> None:
    with pytest.raises(ValidationError):
        BmiRequest(weight_kg=70)  # type: ignore[call-arg]
