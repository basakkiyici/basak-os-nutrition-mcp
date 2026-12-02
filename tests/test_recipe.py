import pytest
from pydantic import ValidationError

from basak_nutrition_mcp.common import AllergenInfo, CustomFood, FoodRef, Nutrients, PortionAmount
from basak_nutrition_mcp.errors import NutritionError
from basak_nutrition_mcp.recipe import RecipeIngredient, RecipeRequest, calculate_recipe_nutrition


def ing(food_id: str, qty: float, unit: str = "g") -> RecipeIngredient:
    return RecipeIngredient(food=FoodRef(food_id=food_id), amount=PortionAmount(quantity=qty, unit=unit))


def test_aggregation_golden_values() -> None:
    # 100 g flour (364 kcal) + 200 g milk (61 kcal/100 g) + 50 g butter (717 kcal/100 g), per 100 g values
    r = calculate_recipe_nutrition(
        RecipeRequest(
            servings=2,
            ingredients=[
                ing("wheat_flour_all_purpose", 100),
                ing("milk_whole", 200),
                ing("butter_salted", 50),
            ],
        )
    )
    assert r.status == "ok"
    assert r.total_ingredient_weight_g == 350.0
    assert r.total.energy_kcal == 844.5  # 364 + 122 + 358.5
    assert r.per_serving.energy_kcal == 422.3  # 422.25 half-up
    assert r.per_100g.energy_kcal == 241.3  # 844.5 / 3.5 = 241.2857
    assert r.total.protein_g == 17.06  # 10.33 + 6.30 + 0.425 = 17.055 -> half-up
    assert r.per_100g_basis == "sum_of_ingredient_weights"


def test_total_equals_sum_of_parts_and_parts_are_reported() -> None:
    r = calculate_recipe_nutrition(
        RecipeRequest(
            servings=1,
            ingredients=[
                ing("rice_white_cooked", 200),
                ing("chicken_breast_raw", 150),
                ing("olive_oil", 1, "tbsp"),
            ],
        )
    )
    assert [line.grams for line in r.ingredients] == [200.0, 150.0, 13.5]
    assert sum(line.nutrients.energy_kcal for line in r.ingredients) == pytest.approx(r.total.energy_kcal, abs=0.2)
    assert r.ingredients[2].conversion_confidence == "recorded"


def test_household_units_in_recipe() -> None:
    r = calculate_recipe_nutrition(
        RecipeRequest(servings=4, ingredients=[ing("egg_whole_raw", 3, "large"), ing("milk_whole", 1, "cup")])
    )
    assert r.total_ingredient_weight_g == 394.0  # 150 + 244
    assert r.total.energy_kcal == 363.3  # 150*1.43 + 244*0.61 = 214.5 + 148.84 = 363.34


def test_cooked_weight_changes_per_100g_only() -> None:
    base = RecipeRequest(servings=2, ingredients=[ing("rice_white_raw", 100), ing("lentils_cooked", 100)])
    raw_basis = calculate_recipe_nutrition(base)
    cooked = calculate_recipe_nutrition(base.model_copy(update={"cooked_weight_g": 400}))
    assert raw_basis.total == cooked.total and raw_basis.per_serving == cooked.per_serving
    assert cooked.per_100g_basis == "cooked_weight_g"
    assert cooked.per_100g.energy_kcal == 120.3  # (365 + 116) / 4 = 120.25 -> half-up (not banker's 120.2)
    assert cooked.per_100g.energy_kcal != raw_basis.per_100g.energy_kcal


def test_missing_data_is_a_lower_bound_never_zero() -> None:
    cf = CustomFood(name="Sauce X", source="label test", nutrients_per_100g=Nutrients(energy_kcal=100, protein_g=2))
    r = calculate_recipe_nutrition(
        RecipeRequest(
            servings=1,
            ingredients=[
                ing("milk_whole", 100),
                RecipeIngredient(food=FoodRef(custom_food=cf), amount=PortionAmount(quantity=100, unit="g")),
            ],
        )
    )
    assert r.total.energy_kcal == 161.0
    assert r.incomplete_nutrients["sodium_mg"] == ["Sauce X"]
    assert "energy_kcal" not in r.incomplete_nutrients
    assert r.total.fat_g == 3.25  # milk only: lower bound, flagged
    assert "fat_g" in r.incomplete_nutrients
    assert any("lower bounds" in w for w in r.warnings)
    assert any("user_supplied" in w for w in r.warnings)


def test_nutrient_absent_everywhere_stays_null() -> None:
    cf = CustomFood(name="Bare", source="label test", nutrients_per_100g=Nutrients(energy_kcal=50))
    r = calculate_recipe_nutrition(
        RecipeRequest(
            servings=2,
            ingredients=[RecipeIngredient(food=FoodRef(custom_food=cf), amount=PortionAmount(quantity=10, unit="g"))],
        )
    )
    assert r.total.protein_g is None and r.per_serving.protein_g is None and r.per_100g.protein_g is None
    assert r.total.energy_kcal == 5.0 and r.per_serving.energy_kcal == 2.5


def test_unconvertible_ingredient_blocks_the_whole_recipe() -> None:
    r = calculate_recipe_nutrition(
        RecipeRequest(
            servings=2,
            ingredients=[
                ing("milk_whole", 1, "cup"),
                ing("beef_ground_85_raw", 1, "cup"),
                ing("honey", 1, "slice"),
            ],
        )
    )
    assert r.status == "limitation" and r.total is None
    msg = r.limitation.message  # type: ignore[union-attr]
    assert "ingredient 2" in msg and "ingredient 3" in msg and "ingredient 1" not in msg
    assert "nothing is guessed or dropped" in msg


def test_unknown_food_id_is_an_error() -> None:
    with pytest.raises(NutritionError):
        calculate_recipe_nutrition(RecipeRequest(servings=1, ingredients=[ing("not_a_food", 100)]))


@pytest.mark.usefixtures("simulate_reviewed")
def test_allergen_rollup() -> None:
    r = calculate_recipe_nutrition(
        RecipeRequest(
            servings=4,
            ingredients=[
                ing("wheat_flour_all_purpose", 100),
                ing("egg_whole_raw", 50),
                ing("milk_whole", 100),
            ],
        )
    )
    assert r.allergens.contains == ["egg", "gluten", "milk", "wheat"]
    assert r.allergens.declaration_complete is True and r.allergens.unresolved_ingredients == []


def test_allergen_rollup_flags_incomplete_ingredients() -> None:
    cf = CustomFood(name="Mix", source="label test", allergens=AllergenInfo(contains=["soy"], complete=False))
    r = calculate_recipe_nutrition(
        RecipeRequest(
            servings=1,
            ingredients=[
                ing("peanut_butter_smooth", 30),
                RecipeIngredient(food=FoodRef(custom_food=cf), amount=PortionAmount(quantity=10, unit="g")),
            ],
        )
    )
    assert r.allergens.declaration_complete is False
    assert r.allergens.unresolved_ingredients == ["Peanut butter, smooth, with salt", "Mix"]
    assert r.allergens.contains == ["peanut", "soy"]


def test_cooking_factors_are_not_applied_and_say_so() -> None:
    r = calculate_recipe_nutrition(RecipeRequest(servings=1, ingredients=[ing("potato_raw", 100)]))
    assert any("No cooking retention" in w for w in r.warnings)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"servings": 0, "ingredients": [ing("milk_whole", 1)]},
        {"servings": -2, "ingredients": [ing("milk_whole", 1)]},
        {"servings": 2, "ingredients": []},
        {"servings": float("inf"), "ingredients": [ing("milk_whole", 1)]},
        {"servings": 2, "ingredients": [ing("milk_whole", 1)], "cooked_weight_g": 0},
        {"servings": 2, "ingredients": [ing("milk_whole", 1)], "cooked_weight_g": float("nan")},
    ],
)
def test_invalid_requests_rejected(kwargs: dict) -> None:
    with pytest.raises(ValidationError):
        RecipeRequest(**kwargs)
