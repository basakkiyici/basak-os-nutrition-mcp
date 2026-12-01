"""Integrity tests for the bundled dataset and for data governance guarantees."""

import json
from importlib import resources

import pytest

from basak_nutrition_mcp.common import ALLERGEN_VALUES, FoodRef
from basak_nutrition_mcp.errors import NutritionError
from basak_nutrition_mcp.foods import DATASET_FILE, all_food_ids, dataset_info, resolve_food, search_foods


def raw() -> dict:
    return json.loads((resources.files("basak_nutrition_mcp") / "data" / DATASET_FILE).read_text("utf-8"))


def test_dataset_metadata_declares_source_and_license() -> None:
    info = dataset_info()
    assert "fdc.nal.usda.gov" in info["source"]
    assert "CC0" in info["data_license"]
    assert info["food_count"] == len(all_food_ids()) == len(raw()["foods"])


def test_every_food_has_traceable_usda_id_and_unique_slug() -> None:
    foods = raw()["foods"]
    assert len({f["food_id"] for f in foods}) == len(foods)
    assert len({f["fdc_id"] for f in foods}) == len(foods)
    for f in foods:
        assert isinstance(f["fdc_id"], int) and f["fdc_id"] > 100000
        assert f["fdc_description"]


def test_nutrient_values_are_physically_plausible() -> None:
    """Energy must roughly match Atwater 4/4/9 from the macros (USDA uses specific factors, so allow 12%)."""
    for f in raw()["foods"]:
        n = f["nutrients_per_100g"]
        assert all(v is None or v >= 0 for v in n.values()), f["food_id"]
        p, c, fat, e = n["protein_g"], n["carbohydrate_g"], n["fat_g"], n["energy_kcal"]
        assert None not in (p, c, fat, e), f["food_id"]
        assert p + c + fat <= 100.5, f["food_id"]
        atwater = 4 * p + 4 * c + 9 * fat
        assert abs(e - atwater) <= max(0.12 * atwater, 10), (f["food_id"], e, atwater)


def test_spot_check_against_published_usda_values() -> None:
    """Constants below were read from the USDA SR Legacy CSV (FDC ids in comments)."""
    milk = resolve_food(FoodRef(food_id="milk_whole"))  # FDC 171265
    assert milk is not None and milk.nutrients.energy_kcal == 61.0 and milk.nutrients.protein_g == 3.15
    assert {m.label: m.grams_per_unit for m in milk.measures}["cup"] == 244.0
    egg = resolve_food(FoodRef(food_id="egg_whole_raw"))  # FDC 171287
    assert egg is not None and egg.nutrients.energy_kcal == 143.0
    assert {m.label: m.grams_per_unit for m in egg.measures}["large"] == 50.0
    oil = resolve_food(FoodRef(food_id="olive_oil"))  # FDC 171413
    assert oil is not None and oil.nutrients.energy_kcal == 884.0
    assert {m.label: m.grams_per_unit for m in oil.measures}["tbsp"] == 13.5


def test_measures_are_unique_per_food_and_positive() -> None:
    for f in raw()["foods"]:
        labels = [m["label"].lower() for m in f["measures"]]
        assert len(labels) == len(set(labels)), f["food_id"]
        assert all(m["grams_per_unit"] > 0 for m in f["measures"])
        assert not any(label in {"oz", "lb", "g", "kg"} for label in labels)  # mass units use exact definitions


def test_curated_tags_use_controlled_vocabulary() -> None:
    for f in raw()["foods"]:
        assert set(f["allergens"]["contains"]) <= set(ALLERGEN_VALUES), f["food_id"]
        # wheat always implies gluten in the curation
        if "wheat" in f["allergens"]["contains"]:
            assert "gluten" in f["allergens"]["contains"], f["food_id"]


def test_composite_products_are_never_marked_complete() -> None:
    by_id = {f["food_id"]: f for f in raw()["foods"]}
    for food_id in ("bread_whole_wheat", "peanut_butter_smooth", "cheddar_cheese", "shrimp_raw"):
        assert by_id[food_id]["allergens"]["complete"] is False, food_id


def test_unknown_food_id_is_an_error_not_a_guess() -> None:
    with pytest.raises(NutritionError) as exc:
        resolve_food(FoodRef(food_id="mystery_food"))
    assert exc.value.code == "unknown_food_id"
    assert "search_foods" in str(exc.value)


def test_free_text_only_reference_is_not_resolved_for_nutrition() -> None:
    with pytest.raises(NutritionError) as exc:
        resolve_food(FoodRef(description="some soup"))
    assert exc.value.code == "food_not_identified"
    assert resolve_food(FoodRef(description="some soup"), require_identified=False) is None


def test_search_foods() -> None:
    assert [f.food_id for f in search_foods("whole milk")] == ["milk_whole"]
    assert {f.food_id for f in search_foods("rice")} == {"rice_white_raw", "rice_white_cooked"}
    assert search_foods("zzzz") == []
    assert len(search_foods("", limit=5)) == 5
    hit = search_foods("egg")[0]
    assert "large" in hit.available_units and "g" in hit.available_units


def test_no_private_or_patient_data_markers_in_dataset() -> None:
    text = (resources.files("basak_nutrition_mcp") / "data" / DATASET_FILE).read_text("utf-8").lower()
    for marker in ("patient", "client", "dani\u015fan", "@", "api_key", "password"):
        assert marker not in text
