import pytest
from pydantic import ValidationError

from basak_nutrition_mcp.allergens import CheckAllergensRequest, check_allergens, evaluate_allergen
from basak_nutrition_mcp.common import AllergenInfo, CustomFood, FoodRef
from basak_nutrition_mcp.foods import resolve_food


def check(items: list[FoodRef], avoid: list[str]):
    return check_allergens(CheckAllergensRequest(items=items, avoid=avoid))  # type: ignore[arg-type]


def status_map(result) -> dict[tuple[str, str], str]:
    return {(i.item, f.allergen): f.status for i in result.items for f in i.findings}


def custom(allergens: AllergenInfo | None, name: str = "Test food") -> FoodRef:
    return FoodRef(custom_food=CustomFood(name=name, source="test label", allergens=allergens))


def test_known_conflict() -> None:
    r = check([FoodRef(food_id="milk_whole")], ["milk"])
    assert r.overall_status == "known_conflicts_found"
    assert r.known_conflicts == ["Milk, whole (3.25% milkfat): milk"]


@pytest.mark.usefixtures("simulate_reviewed")
def test_complete_declaration_without_allergen_is_no_known_conflict_not_safe() -> None:
    r = check([FoodRef(food_id="rice_white_cooked")], ["peanut", "milk"])
    assert r.overall_status == "no_known_conflicts_in_provided_data"
    assert "guarantee" in r.safety_statement
    assert "safe" not in r.overall_status.split("_")


def test_incomplete_declaration_is_unknown_not_clear() -> None:
    # peanut butter is a composite product: only peanut is declared, sesame/soy etc. are UNKNOWN
    r = check([FoodRef(food_id="peanut_butter_smooth")], ["peanut", "sesame"])
    s = status_map(r)
    assert s[("Peanut butter, smooth, with salt", "peanut")] == "known_conflict"
    assert s[("Peanut butter, smooth, with salt", "sesame")] == "unknown"
    assert r.overall_status == "known_conflicts_found"
    assert r.unresolved == ["Peanut butter, smooth, with salt: sesame"]


def test_no_allergen_data_is_unknown() -> None:
    r = check([custom(None)], ["egg"])
    assert r.overall_status == "unresolved_items"
    assert status_map(r)[("Test food", "egg")] == "unknown"


def test_unidentified_item_is_insufficient_information() -> None:
    r = check([FoodRef(description="mystery sauce")], ["gluten", "soy"])
    assert {f.status for f in r.items[0].findings} == {"insufficient_information"}
    assert r.items[0].food is None
    assert r.items[0].item == "mystery sauce"
    assert r.overall_status == "unresolved_items"


def test_unidentified_item_without_description_is_labelled_by_position() -> None:
    r = check([FoodRef(food_id="milk_whole"), FoodRef()], ["egg"])
    assert r.items[1].item == "item 2"


def test_unknown_outranks_clear_but_conflict_outranks_unknown() -> None:
    clear = FoodRef(food_id="rice_white_cooked")
    unknown = FoodRef(description="sauce")
    conflict = FoodRef(food_id="egg_whole_raw")
    assert check([clear, unknown], ["egg"]).overall_status == "unresolved_items"
    assert check([clear, unknown, conflict], ["egg"]).overall_status == "known_conflicts_found"


def test_may_contain_is_possible_cross_contact() -> None:
    ref = custom(AllergenInfo(contains=["soy"], may_contain=["peanut"], complete=True))
    r = check([ref], ["peanut", "soy", "milk"])
    s = status_map(r)
    assert s[("Test food", "peanut")] == "possible_cross_contact"
    assert s[("Test food", "soy")] == "known_conflict"
    assert s[("Test food", "milk")] == "no_known_conflict"


def test_cross_contact_overall_when_no_conflict() -> None:
    ref = custom(AllergenInfo(may_contain=["peanut"], complete=True))
    assert check([ref], ["peanut"]).overall_status == "possible_cross_contact_found"


def test_wheat_implies_gluten_but_gluten_does_not_imply_wheat() -> None:
    flour = resolve_food(FoodRef(food_id="wheat_flour_all_purpose"))
    assert evaluate_allergen(flour, "gluten")[0] == "known_conflict"
    assert evaluate_allergen(flour, "wheat")[0] == "known_conflict"
    oats = resolve_food(FoodRef(food_id="oats_rolled_dry"))  # tagged gluten only (EU Annex II cereal)
    assert evaluate_allergen(oats, "gluten")[0] == "known_conflict"
    status, reason = evaluate_allergen(oats, "wheat")
    assert status == "unknown" and "cereal is not specified" in reason


def test_wheat_may_contain_implies_possible_gluten_cross_contact() -> None:
    ref = custom(AllergenInfo(may_contain=["wheat"], complete=True))
    assert check([ref], ["gluten"]).items[0].findings[0].status == "possible_cross_contact"


def test_shrimp_declares_crustaceans_but_other_allergens_unknown() -> None:
    r = check([FoodRef(food_id="shrimp_raw")], ["crustaceans", "sulphites"])
    s = status_map(r)
    assert s[("Shrimp, mixed species, raw", "crustaceans")] == "known_conflict"
    assert s[("Shrimp, mixed species, raw", "sulphites")] == "unknown"  # additives not excluded


def test_every_allergen_in_vocabulary_can_be_screened() -> None:
    from basak_nutrition_mcp.common import ALLERGEN_VALUES

    r = check([FoodRef(food_id="rice_white_raw")], list(ALLERGEN_VALUES))
    assert len(r.items[0].findings) == 15


def test_references_cite_regulations() -> None:
    ids = {c.id for c in check([FoodRef(food_id="milk_whole")], ["milk"]).references}
    assert {"eu_1169_2011_annex_ii", "us_faster_act_2021"} <= ids


@pytest.mark.parametrize(
    "kwargs",
    [
        {"items": [], "avoid": ["milk"]},
        {"items": [{"food_id": "milk_whole"}], "avoid": []},
        {"items": [{"food_id": "milk_whole"}], "avoid": ["milk", "milk"]},
        {"items": [{"food_id": "milk_whole"}], "avoid": ["kryptonite"]},
    ],
)
def test_invalid_requests_rejected(kwargs: dict) -> None:
    with pytest.raises(ValidationError):
        CheckAllergensRequest(**kwargs)
