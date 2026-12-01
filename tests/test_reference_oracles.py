"""Independent reference calculations.

Each test re-implements the published formula with exact ``Decimal`` arithmetic and coefficients typed
independently of the production code, then compares the tool's rounded output across a dense grid. This
separates *software correctness* (does the code compute the formula it claims to?) from *scientific
validity* (is the formula appropriate for a person?), which no unit test can establish.
"""

from __future__ import annotations

import json
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from importlib import resources

import pytest

from basak_nutrition_mcp.bmi import BmiRequest, calculate_bmi
from basak_nutrition_mcp.common import FoodRef, PortionAmount
from basak_nutrition_mcp.energy import BmrRequest, TdeeRequest, calculate_bmr, calculate_tdee
from basak_nutrition_mcp.macros import MacrosRequest, calculate_macros
from basak_nutrition_mcp.recipe import RecipeIngredient, RecipeRequest, calculate_recipe_nutrition
from basak_nutrition_mcp.rounding import round_half_up

D = Decimal


def q(value: Decimal, places: str) -> float:
    return float(value.quantize(D(places), rounding=ROUND_HALF_UP))


# coefficients as printed in the primary sources: (intercept, per kg, per cm, per year)
ORACLE = {
    "mifflin_st_jeor": {"male": ("5", "10", "6.25", "-5"), "female": ("-161", "10", "6.25", "-5")},
    "mifflin_st_jeor_unrounded": {"male": ("5", "9.99", "6.25", "-4.92"), "female": ("-161", "9.99", "6.25", "-4.92")},
    "harris_benedict_revised_1984": {
        "male": ("88.362", "13.397", "4.799", "-5.677"),
        "female": ("447.593", "9.247", "3.098", "-4.330"),
    },
    "harris_benedict_original_1919": {
        "male": ("66.4730", "13.7516", "5.0033", "-6.7550"),
        "female": ("655.0955", "9.5634", "1.8496", "-4.6756"),
    },
}


@pytest.mark.parametrize("equation", list(ORACLE))
@pytest.mark.parametrize("sex", ["male", "female"])
def test_bmr_matches_exact_decimal_oracle_on_dense_grid(equation: str, sex: str) -> None:
    a, w, h, y = (D(c) for c in ORACLE[equation][sex])
    checked = 0
    for weight in (x / 2 for x in range(80, 401, 3)):  # 40-200 kg in 1.5 kg steps (includes .0 and .5)
        for height in range(140, 206, 3):
            for age in (18, 19, 25, 30, 40, 55, 78, 90):
                exact = a + w * D(str(weight)) + h * D(height) + y * D(age)
                got = calculate_bmr(
                    BmrRequest(equation=equation, sex=sex, weight_kg=weight, height_cm=height, age_years=age)  # type: ignore[arg-type]
                ).bmr_kcal_per_day
                assert got == q(exact, "0.1"), (equation, sex, weight, height, age, exact, got)
                checked += 1
    assert checked > 3000


def test_exact_tie_regression_float_noise_does_not_change_rounding() -> None:
    # exact value is 1058.950 (a decimal tie); naive float arithmetic yields 1058.9499999999998
    r = calculate_bmr(
        BmrRequest(equation="mifflin_st_jeor_unrounded", sex="male", weight_kg=45, height_cm=140, age_years=55)
    )
    assert r.bmr_kcal_per_day == 1059.0
    assert round_half_up(1058.9499999999998, 1) == 1059.0


def test_unrounded_mifflin_golden_values() -> None:
    # hand: 9.99*70 + 6.25*170 - 4.92*30 = 699.3 + 1062.5 - 147.6 = 1614.2; male +5, female -161
    m = calculate_bmr(
        BmrRequest(equation="mifflin_st_jeor_unrounded", sex="male", weight_kg=70, height_cm=170, age_years=30)
    )
    f = calculate_bmr(
        BmrRequest(equation="mifflin_st_jeor_unrounded", sex="female", weight_kg=70, height_cm=170, age_years=30)
    )
    assert (m.bmr_kcal_per_day, f.bmr_kcal_per_day) == (1619.2, 1453.2)
    simplified = calculate_bmr(
        BmrRequest(equation="mifflin_st_jeor", sex="male", weight_kg=70, height_cm=170, age_years=30)
    )
    assert (
        simplified.bmr_kcal_per_day == 1617.5
    )  # the two published forms differ by 1.7 kcal here: reported, not hidden


def test_tdee_matches_decimal_oracle() -> None:
    for bmr in (x / 10 for x in range(10000, 30001, 701)):
        for pal in (1.2, 1.375, 1.4, 1.55, 1.725, 1.9, 2.0, 1.45):
            got = calculate_tdee(TdeeRequest(bmr_kcal_per_day=bmr, pal=pal)).tdee_kcal_per_day
            assert got == q(D(str(bmr)) * D(str(pal)), "0.1"), (bmr, pal)


def test_bmi_matches_exact_fraction_oracle() -> None:
    for weight in (x / 2 for x in range(40, 600, 7)):
        for height in range(120, 221, 5):
            exact = Fraction(str(weight)) / (Fraction(str(height)) / 100) ** 2
            tenths = Fraction(exact * 10)
            expected = float(int(tenths + Fraction(1, 2)) / 10)  # half-up on a non-negative exact rational
            got = calculate_bmi(BmiRequest(weight_kg=weight, height_cm=height, age_years=40)).bmi_kg_per_m2
            assert got == expected, (weight, height, exact)


def test_macros_energy_conservation_on_grid() -> None:
    for kcal in (1200, 1500, 1800, 2000, 2350, 3100):
        for protein in (10, 15, 20, 25, 30):
            for fat in (20, 25, 30, 35):
                r = calculate_macros(MacrosRequest(energy_kcal=kcal, protein_percent=protein, fat_percent=fat))
                p_g = D(kcal) * D(protein) / D(100) / D(4)
                f_g = D(kcal) * D(fat) / D(100) / D(9)
                c_g = D(kcal) * (D(100) - D(protein) - D(fat)) / D(100) / D(4)
                assert r.protein.grams == q(p_g, "0.01")
                assert r.fat.grams == q(f_g, "0.01")
                assert r.carbohydrate.grams == q(c_g, "0.01")
                # the unrounded macro energies add back to the target (4P + 4C + 9F = kcal)
                assert 4 * p_g + 4 * c_g + 9 * f_g == D(kcal)


def test_recipe_totals_match_independent_aggregation_of_raw_dataset() -> None:
    data = json.loads(
        (resources.files("basak_nutrition_mcp") / "data" / "foods_usda_sr_legacy_sample.json").read_text("utf-8")
    )
    foods = {f["food_id"]: f for f in data["foods"]}
    items = [
        ("wheat_flour_all_purpose", 137.5),
        ("milk_whole", 244.0),
        ("egg_whole_raw", 100.0),
        ("butter_salted", 28.4),
        ("honey", 21.0),
    ]
    req = RecipeRequest(
        servings=3,
        ingredients=[
            RecipeIngredient(food=FoodRef(food_id=i), amount=PortionAmount(quantity=g, unit="g")) for i, g in items
        ],
    )
    r = calculate_recipe_nutrition(req)
    assert r.total is not None and r.per_serving is not None
    for key in ("energy_kcal", "protein_g", "fat_g", "carbohydrate_g", "sodium_mg"):
        exact = sum(D(str(foods[i]["nutrients_per_100g"][key])) * D(str(g)) / D(100) for i, g in items)
        places = "0.1" if key in ("energy_kcal", "sodium_mg") else "0.01"
        assert getattr(r.total, key) == q(exact, places), key
        assert getattr(r.per_serving, key) == q(exact / D(3), places), key
