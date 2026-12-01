import pytest
from pydantic import ValidationError

from basak_nutrition_mcp.errors import NutritionError
from basak_nutrition_mcp.macros import MacrosRequest, calculate_macros


def test_percent_split_golden() -> None:
    r = calculate_macros(MacrosRequest(energy_kcal=2000, protein_percent=20, fat_percent=30))
    assert (r.protein.grams, r.protein.kcal) == (100.0, 400.0)  # 400 kcal / 4
    assert (r.carbohydrate.grams, r.carbohydrate.kcal) == (250.0, 1000.0)  # remainder 50% / 4
    assert (r.fat.grams, r.fat.kcal) == (66.67, 600.0)  # 600 / 9 = 66.666...
    assert r.carbohydrate.percent_of_energy == 50.0
    assert r.energy_factors_kcal_per_g == {"protein": 4.0, "carbohydrate": 4.0, "fat": 9.0}


def test_all_three_percents_must_sum_to_100() -> None:
    ok = calculate_macros(MacrosRequest(energy_kcal=1800, protein_percent=15, carbohydrate_percent=55, fat_percent=30))
    assert ok.carbohydrate.grams == 247.5  # 990 / 4
    with pytest.raises(NutritionError) as exc:
        calculate_macros(MacrosRequest(energy_kcal=1800, protein_percent=15, carbohydrate_percent=55, fat_percent=35))
    assert exc.value.code == "percent_sum_mismatch"


def test_protein_by_body_weight() -> None:
    r = calculate_macros(MacrosRequest(energy_kcal=2000, protein_g_per_kg=1.5, weight_kg=70, fat_percent=30))
    assert r.protein.grams == 105.0  # 1.5 * 70
    assert r.protein.kcal == 420.0
    assert r.protein.grams_per_kg == 1.5
    assert r.carbohydrate.grams == 245.0  # (2000 - 420 - 600) / 4


def test_protein_mode_is_exclusive_and_needs_weight() -> None:
    with pytest.raises(ValidationError, match="exactly one"):
        MacrosRequest(energy_kcal=2000, fat_percent=30)
    with pytest.raises(ValidationError, match="exactly one"):
        MacrosRequest(energy_kcal=2000, fat_percent=30, protein_percent=20, protein_g_per_kg=1.2, weight_kg=70)
    with pytest.raises(ValidationError, match="weight_kg is required"):
        MacrosRequest(energy_kcal=2000, fat_percent=30, protein_g_per_kg=1.2)


def test_protein_and_fat_cannot_exceed_energy() -> None:
    with pytest.raises(NutritionError) as exc:
        calculate_macros(MacrosRequest(energy_kcal=2000, protein_percent=60, fat_percent=60))
    assert exc.value.code == "energy_exceeded"


def test_zero_carbohydrate_remainder_is_allowed() -> None:
    r = calculate_macros(MacrosRequest(energy_kcal=2000, protein_percent=50, fat_percent=50))
    assert r.carbohydrate.grams == 0.0


def test_amdr_comparison_for_adults() -> None:
    r = calculate_macros(MacrosRequest(energy_kcal=2000, protein_percent=20, fat_percent=40, age_years=30))
    assert r.amdr_status == "compared"
    assert r.protein.within_amdr is True
    assert r.fat.within_amdr is False  # 40% > 35%
    assert r.fat.amdr_adult_range_percent == (20.0, 35.0)
    assert r.carbohydrate.within_amdr is False  # 40% < 45%


def test_amdr_boundaries_are_inclusive() -> None:
    r = calculate_macros(MacrosRequest(energy_kcal=2000, protein_percent=35, fat_percent=20, age_years=30))
    assert r.protein.within_amdr is True and r.fat.within_amdr is True
    assert r.carbohydrate.percent_of_energy == 45.0 and r.carbohydrate.within_amdr is True


def test_amdr_not_compared_without_age_or_for_children() -> None:
    no_age = calculate_macros(MacrosRequest(energy_kcal=2000, protein_percent=20, fat_percent=30))
    assert no_age.amdr_status == "not_compared_age_unknown"
    assert no_age.protein.within_amdr is None
    child = calculate_macros(MacrosRequest(energy_kcal=1600, protein_percent=20, fat_percent=30, age_years=10))
    assert child.amdr_status == "not_compared_not_adult"
    assert child.fat.amdr_adult_range_percent is None


@pytest.mark.parametrize(
    "kwargs",
    [
        {"energy_kcal": 0, "protein_percent": 20, "fat_percent": 30},
        {"energy_kcal": -5, "protein_percent": 20, "fat_percent": 30},
        {"energy_kcal": 2000, "protein_percent": -1, "fat_percent": 30},
        {"energy_kcal": 2000, "protein_percent": 20, "fat_percent": 101},
        {"energy_kcal": float("nan"), "protein_percent": 20, "fat_percent": 30},
        {"energy_kcal": 1e9, "protein_percent": 20, "fat_percent": 30},
    ],
)
def test_invalid_inputs_rejected(kwargs: dict) -> None:
    with pytest.raises(ValidationError):
        MacrosRequest(**kwargs)
