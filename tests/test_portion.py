import pytest
from pydantic import ValidationError

from basak_nutrition_mcp.common import CustomFood, FoodRef, Measure, Nutrients, PortionAmount
from basak_nutrition_mcp.errors import NutritionError
from basak_nutrition_mcp.portion import (
    ConvertPortionRequest,
    FoodPortionRequest,
    calculate_food_portion,
    convert_portion,
)
from basak_nutrition_mcp.units import canonical_unit, normalize_label


def portion(food_id: str, qty: float, unit: str):
    return calculate_food_portion(
        FoodPortionRequest(food=FoodRef(food_id=food_id), amount=PortionAmount(quantity=qty, unit=unit))
    )


def convert(food_id: str, qty: float, src: str, dst: str):
    return convert_portion(
        ConvertPortionRequest(food=FoodRef(food_id=food_id), quantity=qty, from_unit=src, to_unit=dst)
    )


# --- calculate_food_portion ---


def test_portion_from_grams_scales_per_100g() -> None:
    r = portion("milk_whole", 250, "g")  # 250 g * 61 kcal/100 g = 152.5
    assert r.grams == 250.0
    assert r.nutrients.energy_kcal == 152.5
    assert r.nutrients.protein_g == 7.88  # 3.15 * 2.5 = 7.875 -> half-up
    assert r.conversion_confidence == "exact"
    assert r.missing_nutrients == []


def test_portion_uses_food_specific_household_measure() -> None:
    r = portion("milk_whole", 1, "cup")  # USDA: 1 cup = 244 g
    assert r.grams == 244.0
    assert r.nutrients.energy_kcal == 148.8  # 244 * 0.61 = 148.84
    assert r.conversion_confidence == "recorded"
    assert "USDA" in (r.conversion_method or "")


def test_same_unit_differs_by_food() -> None:
    assert portion("milk_whole", 1, "cup").grams == 244.0
    assert portion("wheat_flour_all_purpose", 1, "cup").grams == 125.0
    assert portion("honey", 1, "cup").grams == 339.0


def test_count_measure_and_fractional_quantity() -> None:
    assert portion("egg_whole_raw", 2, "large").grams == 100.0
    assert portion("egg_whole_raw", 0.5, "large").grams == 25.0


def test_unit_aliases_and_case() -> None:
    assert portion("olive_oil", 2, "Tablespoons").grams == 27.0
    assert portion("olive_oil", 2, "TBSP").grams == 27.0
    assert portion("olive_oil", 1, "teaspoon").grams == 4.5


def test_mass_units_are_exact_definitions() -> None:
    assert portion("rice_white_raw", 1, "oz").grams == 28.35  # 28.349523125
    assert portion("rice_white_raw", 1, "lb").grams == 453.59
    assert portion("rice_white_raw", 0.5, "kg").grams == 500.0


def test_missing_household_measure_returns_explicit_limitation() -> None:
    r = portion("beef_ground_85_raw", 1, "cup")
    assert r.status == "limitation"
    assert r.limitation is not None and r.limitation.code == "no_reliable_conversion"
    assert r.nutrients is None and r.grams is None
    assert "g" in r.limitation.available_units and "cup" not in r.limitation.available_units


def test_measure_of_other_food_is_not_borrowed() -> None:
    r = portion("chicken_breast_raw", 1, "large")  # 'large' exists for eggs, not chicken
    assert r.status == "limitation"
    assert "piece" in r.limitation.available_units  # type: ignore[union-attr]


def test_volume_unit_derived_from_recorded_volume_measure_is_flagged() -> None:
    r = portion("wheat_flour_all_purpose", 2, "tbsp")  # only 'cup' is recorded; 1 cup = 16 tbsp
    assert r.status == "ok"
    assert r.conversion_confidence == "derived"
    assert r.grams == 15.63  # 125 g/cup * 2 * (14.78676478125 / 236.5882365) = 15.625
    assert any("Derived" in w for w in r.warnings)


def test_no_volume_derivation_when_only_descriptive_cups_are_recorded() -> None:
    # Egg's only cup entry is "cup (4.86 large eggs)" and banana has "cup, mashed"/"cup, sliced":
    # descriptive preparations, not a plain volume measure, so no density may be derived.
    assert portion("egg_whole_raw", 1, "ml").status == "limitation"
    assert portion("banana_raw", 1, "cup").status == "limitation"
    assert portion("banana_raw", 1, "cup, sliced").grams == 150.0


def test_zero_nutrient_is_not_confused_with_missing() -> None:
    r = portion("olive_oil", 100, "g")
    assert r.nutrients.protein_g == 0.0 and r.nutrients.carbohydrate_g == 0.0


def test_custom_food_with_missing_nutrients_reports_null_not_zero() -> None:
    cf = CustomFood(
        name="Test bar",
        source="package label, test",
        nutrients_per_100g=Nutrients(energy_kcal=400, protein_g=10),
    )
    r = calculate_food_portion(
        FoodPortionRequest(food=FoodRef(custom_food=cf), amount=PortionAmount(quantity=50, unit="g"))
    )
    assert r.nutrients.energy_kcal == 200.0 and r.nutrients.protein_g == 5.0
    assert r.nutrients.sodium_mg is None and r.nutrients.fat_g is None
    assert "sodium_mg" in r.missing_nutrients
    assert r.food is not None and r.food.provenance == "user_supplied"


def test_custom_food_measure_and_density() -> None:
    cf = CustomFood(
        name="Test syrup",
        source="manufacturer data sheet, test",
        nutrients_per_100g=Nutrients(energy_kcal=300),
        measures=[Measure(label="bottle", grams_per_unit=350)],
        density_g_per_ml=1.3,
    )
    ref = FoodRef(custom_food=cf)
    assert (
        calculate_food_portion(FoodPortionRequest(food=ref, amount=PortionAmount(quantity=1, unit="bottle"))).grams
        == 350.0
    )
    ml = calculate_food_portion(FoodPortionRequest(food=ref, amount=PortionAmount(quantity=100, unit="ml")))
    assert ml.grams == 130.0 and ml.conversion_confidence == "user_supplied"


# --- convert_portion ---


def test_convert_cup_to_grams_and_back() -> None:
    r = convert("milk_whole", 1, "cup", "g")
    assert r.converted_quantity == 244.0 and r.conversion_confidence == "recorded"
    back = convert("milk_whole", 244, "g", "cup")
    assert back.converted_quantity == 1.0


def test_convert_between_household_measures_via_grams() -> None:
    r = convert("egg_whole_raw", 3, "large", "medium")  # 150 g / 44 g
    assert r.converted_quantity == 3.4091
    assert r.equivalent_grams == 150.0


def test_convert_mass_to_mass_is_exact_and_food_independent() -> None:
    r = convert("beef_ground_85_raw", 1, "lb", "g")
    assert r.converted_quantity == 453.5924 and r.conversion_confidence == "exact"
    assert convert("beef_ground_85_raw", 1000, "g", "kg").converted_quantity == 1.0


def test_convert_reports_weakest_confidence() -> None:
    r = convert("wheat_flour_all_purpose", 1, "cup", "tbsp")  # recorded cup -> derived tbsp
    assert r.conversion_confidence == "derived"
    assert r.converted_quantity == 16.0


def test_convert_without_data_is_a_limitation_not_a_guess() -> None:
    r = convert("beef_ground_85_raw", 1, "cup", "g")
    assert r.status == "limitation" and r.converted_quantity is None
    assert r.limitation is not None and "No generic default" in r.limitation.message
    r2 = convert("milk_whole", 1, "cup", "slice")
    assert r2.status == "limitation"


def test_convert_same_unit_warns() -> None:
    r = convert("milk_whole", 2, "cup", "cups")
    assert r.converted_quantity == 2.0
    assert any("same" in w for w in r.warnings)


@pytest.mark.parametrize("bad", [0, -1, float("nan"), float("inf"), 2_000_000])
def test_invalid_quantities_rejected(bad: float) -> None:
    with pytest.raises(ValidationError):
        PortionAmount(quantity=bad, unit="g")
    with pytest.raises(ValidationError):
        ConvertPortionRequest(food=FoodRef(food_id="milk_whole"), quantity=bad, from_unit="g", to_unit="cup")


def test_food_ref_requires_exactly_one_identification_when_both_given() -> None:
    cf = CustomFood(name="x", source="label x")
    with pytest.raises(ValidationError, match="not both"):
        FoodRef(food_id="milk_whole", custom_food=cf)


def test_calculate_with_unidentified_food_is_an_error() -> None:
    with pytest.raises(NutritionError):
        calculate_food_portion(
            FoodPortionRequest(food=FoodRef(description="soup"), amount=PortionAmount(quantity=1, unit="g"))
        )


def test_custom_food_must_cite_a_source_and_be_physically_possible() -> None:
    with pytest.raises(ValidationError):
        CustomFood(name="x", source="")
    with pytest.raises(ValidationError, match="cannot exceed 100"):
        Nutrients(protein_g=60, fat_g=60)
    with pytest.raises(ValidationError, match="saturated_fat_g cannot exceed fat_g"):
        Nutrients(fat_g=5, saturated_fat_g=9)
    with pytest.raises(ValidationError):
        Nutrients(energy_kcal=-1)
    with pytest.raises(ValidationError):
        Nutrients(energy_kcal=5000)


def test_label_normalisation() -> None:
    assert normalize_label("  Fl. Oz ") == "fl oz"
    assert canonical_unit("Fluid Ounces") == "fl oz"
    assert canonical_unit("fl_oz") == "fl oz"
    assert canonical_unit("Large") == "large"
