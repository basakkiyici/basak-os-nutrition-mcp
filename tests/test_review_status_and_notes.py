"""Curation-review status, clinical-nuance notes and Turkish search."""

from __future__ import annotations

import json
from importlib import resources

import pytest

from basak_nutrition_mcp import foods
from basak_nutrition_mcp.allergens import CheckAllergensRequest, check_allergens
from basak_nutrition_mcp.common import ALLERGEN_VALUES, AllergenInfo, CustomFood, FoodRef, PortionAmount
from basak_nutrition_mcp.diet import CheckDietaryConstraintsRequest, check_dietary_constraints
from basak_nutrition_mcp.foods import search_foods
from basak_nutrition_mcp.meal_plan import (
    DailyTargets,
    Day,
    Meal,
    MealItem,
    MealPlanRequest,
    Restrictions,
    validate_meal_plan,
)
from basak_nutrition_mcp.references import cite

DATA = json.loads(
    (resources.files("basak_nutrition_mcp") / "data" / "foods_usda_sr_legacy_sample.json").read_text("utf-8")
)


def test_every_bundled_food_is_pending_dietitian_review() -> None:
    assert len(DATA["foods"]) == 30
    assert {f["curation_review_status"] for f in DATA["foods"]} == {"pending_dietitian_review"}
    assert all(f["turkish_name"] and f["preparation_state"] for f in DATA["foods"])


def test_search_reports_review_status_and_finds_turkish_names() -> None:
    hit = search_foods("\u0131spanak")[0]
    assert hit.food_id == "spinach_raw" and hit.curation_review_status == "pending_dietitian_review"
    assert [f.food_id for f in search_foods("SÜT")] == ["milk_whole"]
    assert search_foods("tereyagi")[0].food_id == "butter_salted"


def test_sugar_origin_is_not_marked_complete() -> None:
    sugar = next(f for f in DATA["foods"] if f["food_id"] == "sugar_granulated")
    assert sugar["animal_derived"]["complete"] is False
    r = check_dietary_constraints(
        CheckDietaryConstraintsRequest(items=[FoodRef(food_id="sugar_granulated")], patterns=["vegan"])
    )
    assert r.patterns[0].items[0].status == "unknown"


@pytest.mark.usefixtures("simulate_reviewed")
def test_gluten_check_never_implies_coeliac_suitability() -> None:
    r = check_allergens(CheckAllergensRequest(items=[FoodRef(food_id="rice_white_raw")], avoid=["gluten"]))
    assert r.overall_status == "no_known_conflicts_in_provided_data"
    assert any("coeliac" in w and "not evidence" in w for w in r.warnings)
    d = check_dietary_constraints(
        CheckDietaryConstraintsRequest(items=[FoodRef(food_id="rice_white_raw")], patterns=["gluten_free"])
    )
    assert any("coeliac" in w for w in d.warnings)


def test_milk_allergy_is_distinguished_from_lactose_intolerance() -> None:
    r = check_allergens(CheckAllergensRequest(items=[FoodRef(food_id="butter_salted")], avoid=["milk"]))
    assert any("milk-protein allergy" in w and "lactose" in w for w in r.warnings)
    d = check_dietary_constraints(
        CheckDietaryConstraintsRequest(items=[FoodRef(food_id="milk_whole")], patterns=["dairy_free"])
    )
    assert any("lactose" in w for w in d.warnings)


def test_pending_review_warning_only_for_bundled_foods() -> None:
    custom = FoodRef(custom_food=CustomFood(name="X", source="label test", allergens=AllergenInfo(complete=True)))
    assert not any(
        "PENDING" in w for w in check_allergens(CheckAllergensRequest(items=[custom], avoid=["egg"])).warnings
    )
    assert any(
        "PENDING" in w
        for w in check_allergens(CheckAllergensRequest(items=[FoodRef(food_id="honey")], avoid=["egg"])).warnings
    )


def test_meal_plan_carries_the_same_notes() -> None:
    plan = MealPlanRequest(
        days=[
            Day(
                meals=[
                    Meal(
                        name="m",
                        items=[
                            MealItem(food=FoodRef(food_id="milk_whole"), amount=PortionAmount(quantity=1, unit="cup"))
                        ],
                    )
                ]
            )
        ],
        daily_targets=DailyTargets(),
        restrictions=Restrictions(avoid_allergens=["milk", "gluten"]),
    )
    w = " ".join(validate_meal_plan(plan).warnings)
    assert "PENDING" in w and "lactose" in w and "coeliac" in w


def test_unreviewed_bundled_foods_never_return_a_clear_result() -> None:
    items = [FoodRef(food_id=food_id) for food_id in foods._load()[1]]
    assert len(items) == 30
    allergens = check_allergens(CheckAllergensRequest(items=items, avoid=list(ALLERGEN_VALUES)))
    statuses = {f.status for item in allergens.items for f in item.findings}
    assert "no_known_conflict" not in statuses
    assert {"known_conflict", "unknown"} <= statuses
    diets = check_dietary_constraints(
        CheckDietaryConstraintsRequest(
            items=items, patterns=["vegan", "vegetarian", "pescatarian", "gluten_free", "dairy_free"]
        )
    )
    assert "compatible_per_provided_data" not in {f.status for p in diets.patterns for f in p.items}


def test_roza_shizgal_output_carries_secondary_source_caveat() -> None:
    assert "secondary sources only" in cite("roza_shizgal_1984")[0].citation
