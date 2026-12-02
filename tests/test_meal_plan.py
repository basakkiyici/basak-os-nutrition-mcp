import pytest
from pydantic import ValidationError

from basak_nutrition_mcp.common import CustomFood, FoodRef, Nutrients, PortionAmount
from basak_nutrition_mcp.meal_plan import (
    DailyTargets,
    Day,
    Meal,
    MealItem,
    MealPlanRequest,
    NutrientRange,
    Restrictions,
    validate_meal_plan,
)


def item(food_id: str, qty: float, unit: str = "g") -> MealItem:
    return MealItem(food=FoodRef(food_id=food_id), amount=PortionAmount(quantity=qty, unit=unit))


def plan(items: list[MealItem], **kw) -> MealPlanRequest:
    return MealPlanRequest(days=[Day(meals=[Meal(name="Lunch", items=items)])], **kw)


# 200 g rice_white_cooked = 260 kcal, 5.38 g protein; 150 g chicken = 180 kcal, 33.75 g protein
BASE = [item("rice_white_cooked", 200), item("chicken_breast_raw", 150)]


def test_within_range_passes() -> None:
    r = validate_meal_plan(plan(BASE, daily_targets=DailyTargets(energy_kcal=NutrientRange(min=400, max=500))))
    assert r.overall_status == "pass"
    check = r.days[0].target_checks[0]
    assert (check.nutrient, check.value, check.status) == ("energy_kcal", 440.0, "within_range")


@pytest.mark.parametrize(
    ("rng", "status"),
    [
        (NutrientRange(min=441), "below_min"),
        (NutrientRange(max=439.9), "above_max"),
        (NutrientRange(min=440, max=440), "within_range"),  # inclusive on both edges
        (NutrientRange(min=440), "within_range"),
        (NutrientRange(max=440), "within_range"),
    ],
)
def test_range_edges(rng: NutrientRange, status: str) -> None:
    r = validate_meal_plan(plan(BASE, daily_targets=DailyTargets(energy_kcal=rng)))
    assert r.days[0].target_checks[0].status == status
    assert r.overall_status == ("pass" if status == "within_range" else "fail")


def test_comparison_uses_the_displayed_rounded_value() -> None:
    # 100 g chicken breast = 120 kcal; protein 22.5 g -> a max of 22.5 is satisfied
    r = validate_meal_plan(
        plan([item("chicken_breast_raw", 100)], daily_targets=DailyTargets(protein_g=NutrientRange(max=22.5)))
    )
    assert r.days[0].target_checks[0].status == "within_range"


def test_units_in_checks() -> None:
    r = validate_meal_plan(
        plan(
            BASE,
            daily_targets=DailyTargets(
                energy_kcal=NutrientRange(max=9999),
                sodium_mg=NutrientRange(max=9999),
                protein_g=NutrientRange(min=1),
            ),
        )
    )
    assert {c.nutrient: c.unit for c in r.days[0].target_checks} == {
        "energy_kcal": "kcal",
        "protein_g": "g",
        "sodium_mg": "mg",
    }


def test_multi_meal_day_totals_and_per_meal_summaries() -> None:
    req = MealPlanRequest(
        days=[
            Day(
                label="Mon",
                meals=[
                    Meal(name="Breakfast", items=[item("milk_whole", 1, "cup")]),
                    Meal(name="Lunch", items=BASE),
                ],
            )
        ],
        daily_targets=DailyTargets(energy_kcal=NutrientRange(min=1)),
    )
    d = validate_meal_plan(req).days[0]
    assert d.day == "Mon"
    assert [m.name for m in d.meals] == ["Breakfast", "Lunch"]
    assert d.meals[0].grams == 244.0 and d.meals[0].nutrients.energy_kcal == 148.8
    assert d.totals.energy_kcal == 588.8  # 148.84 + 440


def test_multiple_days_are_evaluated_independently() -> None:
    req = MealPlanRequest(
        days=[
            Day(meals=[Meal(name="m", items=[item("olive_oil", 10)])]),
            Day(meals=[Meal(name="m", items=[item("olive_oil", 100)])]),
        ],
        daily_targets=DailyTargets(energy_kcal=NutrientRange(max=100)),
    )
    r = validate_meal_plan(req)
    assert [d.status for d in r.days] == ["pass", "fail"]
    assert [d.day for d in r.days] == ["day 1", "day 2"]
    assert r.overall_status == "fail"


def test_missing_data_is_incomplete_not_pass_or_zero() -> None:
    cf = CustomFood(name="Bar", source="label test", nutrients_per_100g=Nutrients(energy_kcal=400))
    req = plan(
        [MealItem(food=FoodRef(custom_food=cf), amount=PortionAmount(quantity=50, unit="g"))],
        daily_targets=DailyTargets(sodium_mg=NutrientRange(max=2000), energy_kcal=NutrientRange(min=100)),
    )
    r = validate_meal_plan(req)
    checks = {c.nutrient: c for c in r.days[0].target_checks}
    assert checks["sodium_mg"].status == "incomplete_data" and checks["sodium_mg"].value is None
    assert checks["energy_kcal"].status == "within_range"
    assert r.overall_status == "incomplete"


def test_exceeded_max_is_definitive_even_with_partial_data() -> None:
    cf = CustomFood(name="Salty", source="label test", nutrients_per_100g=Nutrients(sodium_mg=3000))
    nodata = CustomFood(name="Unknown sauce", source="label test", nutrients_per_100g=Nutrients(energy_kcal=10))
    req = plan(
        [
            MealItem(food=FoodRef(custom_food=cf), amount=PortionAmount(quantity=100, unit="g")),
            MealItem(food=FoodRef(custom_food=nodata), amount=PortionAmount(quantity=100, unit="g")),
        ],
        daily_targets=DailyTargets(sodium_mg=NutrientRange(max=2000)),
    )
    r = validate_meal_plan(req)
    assert r.days[0].target_checks[0].status == "above_max"  # known 3000 mg already exceeds 2000
    assert "sodium_mg" in r.days[0].incomplete_nutrients
    assert r.overall_status == "fail"


def test_below_min_with_partial_data_is_incomplete_not_fail() -> None:
    cf = CustomFood(name="Half", source="label test", nutrients_per_100g=Nutrients(fiber_g=1))
    other = CustomFood(name="NoFibre", source="label test", nutrients_per_100g=Nutrients(energy_kcal=10))
    req = plan(
        [
            MealItem(food=FoodRef(custom_food=cf), amount=PortionAmount(quantity=100, unit="g")),
            MealItem(food=FoodRef(custom_food=other), amount=PortionAmount(quantity=100, unit="g")),
        ],
        daily_targets=DailyTargets(fiber_g=NutrientRange(min=25)),
    )
    assert validate_meal_plan(req).days[0].target_checks[0].status == "incomplete_data"


def test_allergen_and_diet_restrictions_flag_the_offending_items() -> None:
    req = plan(
        [item("milk_whole", 1, "cup"), item("rice_white_cooked", 100), item("peanut_butter_smooth", 30)],
        restrictions=Restrictions(avoid_allergens=["milk", "egg"], dietary_patterns=["vegan"]),
    )
    r = validate_meal_plan(req)
    checks = {c.check: c for c in r.restriction_checks}
    assert checks["allergen:milk"].status == "conflict"
    assert [f.item for f in checks["allergen:milk"].flags if f.status == "known_conflict"] == [
        "Milk, whole (3.25% milkfat)"
    ]
    # peanut butter is a composite product -> egg is UNKNOWN there, so the egg check is unresolved, not clear
    assert checks["allergen:egg"].status == "unresolved"
    assert checks["diet:vegan"].status == "conflict"
    assert r.overall_status == "fail"
    assert r.days[0].target_checks == []


@pytest.mark.usefixtures("simulate_reviewed")
def test_clear_restrictions_pass() -> None:
    req = plan(
        [item("rice_white_cooked", 100), item("lentils_cooked", 100)],
        restrictions=Restrictions(avoid_allergens=["peanut"], dietary_patterns=["vegan", "gluten_free"]),
    )
    r = validate_meal_plan(req)
    assert r.overall_status == "pass"
    assert all(c.status == "no_known_conflict_in_provided_data" and not c.flags for c in r.restriction_checks)


def test_unresolved_restriction_makes_plan_incomplete_not_pass() -> None:
    r = validate_meal_plan(
        plan([item("peanut_butter_smooth", 30)], restrictions=Restrictions(avoid_allergens=["sesame"]))
    )
    assert r.overall_status == "incomplete"
    assert r.restriction_checks[0].flags[0].status == "unknown"


def test_unconvertible_item_returns_limitation_listing_every_problem() -> None:
    req = plan(
        [item("beef_ground_85_raw", 1, "cup"), item("milk_whole", 1, "cup"), item("honey", 2, "slice")],
        daily_targets=DailyTargets(energy_kcal=NutrientRange(max=2000)),
    )
    r = validate_meal_plan(req)
    assert r.status == "limitation" and r.overall_status is None and r.days == []
    msg = r.limitation.message  # type: ignore[union-attr]
    assert "day 1 / Lunch / item 1" in msg and "day 1 / Lunch / item 3" in msg and "item 2" not in msg


def test_requires_at_least_one_criterion() -> None:
    with pytest.raises(ValidationError, match="at least one daily target or restriction"):
        plan(BASE)


@pytest.mark.parametrize("rng", [{}, {"min": 10, "max": 5}, {"min": -1}, {"max": float("nan")}])
def test_invalid_ranges_rejected(rng: dict) -> None:
    with pytest.raises(ValidationError):
        NutrientRange(**rng)


@pytest.mark.parametrize(
    "days",
    [
        [],
        [Day.model_construct(label=None, meals=[])],
    ],
)
def test_structure_validation(days: list) -> None:
    with pytest.raises(ValidationError):
        MealPlanRequest.model_validate(
            {
                "days": [d if isinstance(d, dict) else d.model_dump() for d in days],
                "daily_targets": {"energy_kcal": {"max": 1}},
            }
        )


def test_too_many_days_rejected() -> None:
    day = Day(meals=[Meal(name="m", items=BASE)])
    with pytest.raises(ValidationError):
        MealPlanRequest(days=[day] * 15, daily_targets=DailyTargets(energy_kcal=NutrientRange(max=1)))


def test_no_hidden_defaults_when_only_one_target_given() -> None:
    r = validate_meal_plan(plan(BASE, daily_targets=DailyTargets(protein_g=NutrientRange(min=10))))
    assert [c.nutrient for c in r.days[0].target_checks] == ["protein_g"]
    assert any("no defaults or tolerances" in w for w in r.warnings)
