import pytest
from pydantic import ValidationError

from basak_nutrition_mcp.common import AnimalInfo, CustomFood, FoodRef
from basak_nutrition_mcp.diet import CheckDietaryConstraintsRequest, check_dietary_constraints


def run(items: list[FoodRef], patterns: list[str]):
    return check_dietary_constraints(CheckDietaryConstraintsRequest(items=items, patterns=patterns))  # type: ignore[arg-type]


def by_pattern(result) -> dict[str, dict[str, str]]:
    return {p.pattern: {i.item: i.status for i in p.items} for p in result.patterns}


F = FoodRef


@pytest.mark.usefixtures("simulate_reviewed")
def test_vegan_conflicts() -> None:
    r = run(
        [
            F(food_id="honey"),
            F(food_id="egg_whole_raw"),
            F(food_id="milk_whole"),
            F(food_id="lentils_cooked"),
        ],
        ["vegan"],
    )
    s = by_pattern(r)["vegan"]
    assert (
        s["Honey"] == "conflict"
        and s["Egg, whole, raw"] == "conflict"
        and s["Milk, whole (3.25% milkfat)"] == "conflict"
    )
    assert s["Lentils, cooked, boiled, no salt"] == "compatible_per_provided_data"
    assert r.patterns[0].overall_status == "conflicts_found"


@pytest.mark.usefixtures("simulate_reviewed")
def test_vegetarian_allows_dairy_egg_honey_but_not_meat_or_fish() -> None:
    items = [
        F(food_id=i)
        for i in (
            "milk_whole",
            "egg_whole_raw",
            "honey",
            "beef_ground_85_raw",
            "salmon_atlantic_farmed_raw",
            "shrimp_raw",
            "chicken_breast_raw",
        )
    ]
    s = by_pattern(run(items, ["vegetarian"]))["vegetarian"]
    ok = {k for k, v in s.items() if v == "compatible_per_provided_data"}
    bad = {k for k, v in s.items() if v == "conflict"}
    assert len(ok) == 3 and len(bad) == 4


@pytest.mark.usefixtures("simulate_reviewed")
def test_pescatarian_allows_fish_and_shellfish() -> None:
    s = by_pattern(
        run(
            [
                F(food_id="salmon_atlantic_farmed_raw"),
                F(food_id="shrimp_raw"),
                F(food_id="chicken_breast_raw"),
                F(food_id="beef_ground_85_raw"),
            ],
            ["pescatarian"],
        )
    )["pescatarian"]
    assert s["Salmon, Atlantic, farmed, raw"] == "compatible_per_provided_data"
    assert s["Shrimp, mixed species, raw"] == "compatible_per_provided_data"
    assert s["Chicken breast, skinless, boneless, raw"] == "conflict"
    assert s["Beef, ground, 85% lean, raw"] == "conflict"


@pytest.mark.usefixtures("simulate_reviewed")
def test_dairy_free() -> None:
    s = by_pattern(
        run([F(food_id="butter_salted"), F(food_id="cheddar_cheese"), F(food_id="olive_oil")], ["dairy_free"])
    )["dairy_free"]
    assert s["Butter, salted"] == "conflict" and s["Cheddar cheese"] == "conflict"
    assert s["Olive oil"] == "compatible_per_provided_data"


@pytest.mark.usefixtures("simulate_reviewed")
def test_gluten_free_uses_allergen_engine() -> None:
    s = by_pattern(
        run(
            [
                F(food_id="wheat_flour_all_purpose"),
                F(food_id="rice_white_raw"),
                F(food_id="bread_whole_wheat"),
                F(food_id="oats_rolled_dry"),
            ],
            ["gluten_free"],
        )
    )["gluten_free"]
    assert s["Wheat flour, all-purpose, enriched, bleached"] == "conflict"
    assert s["Bread, whole-wheat, commercially prepared"] == "conflict"
    assert s["Oats, regular and quick, dry"] == "conflict"
    assert s["Rice, white, long-grain, raw, enriched"] == "compatible_per_provided_data"


def test_incomplete_origin_data_is_unknown_not_compatible() -> None:
    # cheddar's rennet source is unspecified -> a vegetarian check cannot be settled
    r = run([F(food_id="cheddar_cheese")], ["vegetarian"])
    assert r.patterns[0].items[0].status == "unknown"
    assert r.patterns[0].overall_status == "unresolved_items"


def test_missing_and_unidentified_data() -> None:
    unknown = F(custom_food=CustomFood(name="Mystery bar", source="test label"))
    r = run([unknown, F(description="house sauce")], ["vegan"])
    statuses = [i.status for i in r.patterns[0].items]
    assert statuses == ["unknown", "insufficient_information"]
    assert r.patterns[0].overall_status == "unresolved_items"


def test_custom_food_with_complete_origin_data() -> None:
    plant = F(
        custom_food=CustomFood(
            name="Oat drink", source="label test", animal_derived=AnimalInfo(categories=[], complete=True)
        )
    )
    assert run([plant], ["vegan"]).patterns[0].overall_status == "no_known_conflicts_in_provided_data"
    partial = F(
        custom_food=CustomFood(
            name="Soup", source="label test", animal_derived=AnimalInfo(categories=["dairy"], complete=False)
        )
    )
    assert by_pattern(run([partial], ["vegan"]))["vegan"]["Soup"] == "conflict"
    assert by_pattern(run([partial], ["dairy_free"]))["dairy_free"]["Soup"] == "conflict"
    assert by_pattern(run([partial], ["vegetarian"]))["vegetarian"]["Soup"] == "unknown"


@pytest.mark.usefixtures("simulate_reviewed")
def test_multiple_patterns_reported_separately() -> None:
    r = run([F(food_id="honey")], ["vegan", "vegetarian"])
    assert {p.pattern: p.overall_status for p in r.patterns} == {
        "vegan": "conflicts_found",
        "vegetarian": "no_known_conflicts_in_provided_data",
    }


def test_religious_diets_are_declared_unsupported() -> None:
    r = run([F(food_id="honey")], ["vegan"])
    assert "halal" in r.not_supported and "kosher" in r.not_supported
    with pytest.raises(ValidationError):
        CheckDietaryConstraintsRequest(items=[F(food_id="honey")], patterns=["halal"])  # type: ignore[list-item]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"items": [], "patterns": ["vegan"]},
        {"items": [{"food_id": "honey"}], "patterns": []},
        {"items": [{"food_id": "honey"}], "patterns": ["vegan", "vegan"]},
    ],
)
def test_invalid_requests_rejected(kwargs: dict) -> None:
    with pytest.raises(ValidationError):
        CheckDietaryConstraintsRequest(**kwargs)
