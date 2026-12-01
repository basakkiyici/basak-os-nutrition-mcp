"""BMR/TDEE tests. Expected values are hand-computed from the published coefficients
(70 kg, 170 cm, 30 y) and are independent of the implementation."""

import pytest
from pydantic import ValidationError

from basak_nutrition_mcp.energy import (
    BmrRequest,
    TdeeRequest,
    calculate_bmr,
    calculate_tdee,
    pal_category,
)
from basak_nutrition_mcp.errors import NutritionError


def bmr(equation: str, sex: str, w: float = 70, h: float = 170, a: float = 30):
    return calculate_bmr(BmrRequest(equation=equation, sex=sex, weight_kg=w, height_cm=h, age_years=a))


@pytest.mark.parametrize(
    ("equation", "sex", "expected"),
    [
        ("mifflin_st_jeor", "male", 1617.5),  # 10*70 + 6.25*170 - 5*30 + 5
        ("mifflin_st_jeor", "female", 1451.5),  # ... - 161
        ("harris_benedict_revised_1984", "male", 1671.7),  # 1671.672
        ("harris_benedict_revised_1984", "female", 1491.6),  # 1491.643
        ("harris_benedict_original_1919", "male", 1677.0),  # 1676.996
        ("harris_benedict_original_1919", "female", 1498.7),  # 1498.6975
    ],
)
def test_bmr_golden_values(equation: str, sex: str, expected: float) -> None:
    assert bmr(equation, sex).bmr_kcal_per_day == expected


def test_kilojoule_conversion() -> None:
    assert bmr("mifflin_st_jeor", "male").bmr_kj_per_day == 6767.6  # 1617.5 * 4.184 = 6767.62


def test_equations_are_distinct_and_cited() -> None:
    results = {
        e: bmr(e, "male") for e in ("mifflin_st_jeor", "harris_benedict_revised_1984", "harris_benedict_original_1919")
    }
    assert len({r.bmr_kcal_per_day for r in results.values()}) == 3
    assert results["mifflin_st_jeor"].references[0].id == "mifflin_1990"
    assert results["harris_benedict_revised_1984"].references[0].id == "roza_shizgal_1984"
    assert results["harris_benedict_original_1919"].references[0].id == "harris_benedict_1919"


def test_height_unit_confusion_is_rejected() -> None:
    with pytest.raises(ValidationError):
        BmrRequest(equation="mifflin_st_jeor", sex="male", weight_kg=70, height_cm=1.7, age_years=30)


@pytest.mark.parametrize("age", [0, 10, 17.9])
def test_pediatric_age_is_out_of_scope(age: float) -> None:
    with pytest.raises(NutritionError) as exc:
        bmr("mifflin_st_jeor", "male", a=age)
    assert exc.value.code == "age_out_of_scope"


def test_mifflin_age_range_warning() -> None:
    assert any("19-78" in w for w in bmr("mifflin_st_jeor", "male", a=85).warnings)
    assert not any("19-78" in w for w in bmr("mifflin_st_jeor", "male", a=40).warnings)


@pytest.mark.parametrize("missing", ["equation", "sex", "weight_kg", "height_cm", "age_years"])
def test_bmr_requires_every_input(missing: str) -> None:
    data = {"equation": "mifflin_st_jeor", "sex": "male", "weight_kg": 70, "height_cm": 170, "age_years": 30}
    del data[missing]
    with pytest.raises(ValidationError):
        BmrRequest(**data)


def test_invalid_equation_and_sex_rejected() -> None:
    with pytest.raises(ValidationError):
        BmrRequest(equation="made_up", sex="male", weight_kg=70, height_cm=170, age_years=30)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        BmrRequest(equation="mifflin_st_jeor", sex="unknown", weight_kg=70, height_cm=170, age_years=30)  # type: ignore[arg-type]


# --- TDEE ---


def test_tdee_from_bmr_value_and_pal() -> None:
    r = calculate_tdee(TdeeRequest(bmr_kcal_per_day=1617.5, pal=1.55))
    assert r.tdee_kcal_per_day == 2507.1  # 2507.125
    assert r.bmr_source == "caller_supplied"
    assert r.pal_source == "caller_supplied"
    # 1.55 sits in the FAO/WHO/UNU 1.40-1.69 band even though the conventional label says "moderately active"
    assert r.pal_category.startswith("sedentary_or_light")


@pytest.mark.parametrize(
    ("level", "expected"),
    [
        ("sedentary", 1941.0),
        ("lightly_active", 2224.1),  # 1617.5 * 1.375 = 2224.0625
        ("moderately_active", 2507.1),
        ("very_active", 2790.2),  # 1617.5 * 1.725 = 2790.1875
        ("extra_active", 3073.3),  # 1617.5 * 1.9 = 3073.25
    ],
)
def test_tdee_named_levels(level: str, expected: float) -> None:
    r = calculate_tdee(TdeeRequest(bmr_kcal_per_day=1617.5, activity_level=level))  # type: ignore[arg-type]
    assert r.tdee_kcal_per_day == expected
    assert r.pal_source == f"conventional_multiplier:{level}"
    assert any("conventional" in w for w in r.warnings)


def test_tdee_computes_bmr_without_double_rounding() -> None:
    r = calculate_tdee(
        TdeeRequest(
            equation="harris_benedict_original_1919", sex="female", weight_kg=70, height_cm=170, age_years=30, pal=1.5
        )
    )
    assert r.tdee_kcal_per_day == 2248.0  # 1498.6975 * 1.5 = 2248.04625 (rounded BMR 1498.7 would give 2248.05)
    assert r.bmr_source == "computed:harris_benedict_original_1919"
    assert {c.id for c in r.references} >= {"harris_benedict_1919", "fao_who_unu_2004"}


def test_tdee_has_no_default_activity() -> None:
    with pytest.raises(ValidationError, match="exactly one of pal or activity_level"):
        TdeeRequest(bmr_kcal_per_day=1600)


def test_tdee_rejects_both_activity_inputs() -> None:
    with pytest.raises(ValidationError, match="exactly one"):
        TdeeRequest(bmr_kcal_per_day=1600, pal=1.5, activity_level="sedentary")


def test_tdee_rejects_ambiguous_or_missing_bmr_source() -> None:
    with pytest.raises(ValidationError, match="not both"):
        TdeeRequest(bmr_kcal_per_day=1600, sex="male", pal=1.5)
    with pytest.raises(ValidationError, match="provide bmr_kcal_per_day, or all of"):
        TdeeRequest(sex="male", weight_kg=70, pal=1.5)


@pytest.mark.parametrize("pal", [0.9, 2.6, -1])
def test_tdee_pal_bounds(pal: float) -> None:
    with pytest.raises(ValidationError):
        TdeeRequest(bmr_kcal_per_day=1600, pal=pal)


def test_tdee_pediatric_propagates_scope_error() -> None:
    with pytest.raises(NutritionError):
        calculate_tdee(
            TdeeRequest(equation="mifflin_st_jeor", sex="male", weight_kg=40, height_cm=150, age_years=12, pal=1.5)
        )


@pytest.mark.parametrize(
    ("pal", "prefix"),
    [
        (1.39, "below_1.40"),
        (1.40, "sedentary_or_light"),
        (1.69, "sedentary_or_light"),
        (1.70, "active_or_moderately_active"),
        (1.99, "active_or_moderately_active"),
        (2.00, "vigorous"),
        (2.40, "vigorous"),
        (2.41, "above_2.40"),
    ],
)
def test_pal_categories_follow_fao_who_unu_ranges(pal: float, prefix: str) -> None:
    assert pal_category(pal).startswith(prefix)
