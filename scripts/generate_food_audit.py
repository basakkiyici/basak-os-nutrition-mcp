#!/usr/bin/env python3
"""Generate the per-food allergen / diet review table (CSV + Markdown) from the single curation source.

Status columns (vegan, vegetarian, gluten, milk, unknown allergens) are produced by calling the SAME
evaluation functions the MCP tools use, so the audit cannot drift from server behaviour.

    python scripts/generate_food_audit.py OUTPUT_DIR

Every row is emitted as PENDING human dietitian review. This script never marks anything approved.
"""

from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

from basak_nutrition_mcp.allergens import evaluate_allergen
from basak_nutrition_mcp.common import ALLERGEN_VALUES, FoodRef
from basak_nutrition_mcp.diet import evaluate_pattern
from basak_nutrition_mcp.foods import resolve_food

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("build_sample_data", HERE / "build_sample_data.py")
assert _spec and _spec.loader
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)

# A = naturally occurring whole food; B = processed/prepared single-ingredient food; C = composite or manufacturer-specific product
COMPOSITION = {
    "A": "A: naturally occurring raw/whole food",
    "B": "B: processed or prepared single-ingredient food",
    "C": "C: composite / manufacturer-specific product",
}
CLASS = {
    "milk_whole": "B", "cheddar_cheese": "C", "egg_whole_raw": "A", "wheat_flour_all_purpose": "B", "bread_whole_wheat": "C",
    "rice_white_raw": "B", "rice_white_cooked": "B", "oats_rolled_dry": "B", "peanut_butter_smooth": "C", "peanuts_raw": "A",
    "almonds_raw": "A", "chicken_breast_raw": "A", "beef_ground_85_raw": "A", "salmon_atlantic_farmed_raw": "A",
    "shrimp_raw": "B", "tofu_regular_calcium_sulfate": "B", "lentils_cooked": "B", "chickpeas_cooked": "B", "olive_oil": "B",
    "butter_salted": "B", "sugar_granulated": "B", "honey": "B", "banana_raw": "A", "apple_raw_with_skin": "A",
    "broccoli_raw": "A", "carrot_raw": "A", "potato_raw": "A", "tomato_raw": "A", "spinach_raw": "A", "onion_raw": "A",
}  # fmt: skip
# Priority for the human reviewer (judgement of this project, not of a dietitian)
PRIORITY_HIGH = {
    "oats_rolled_dry",
    "bread_whole_wheat",
    "peanut_butter_smooth",
    "cheddar_cheese",
    "shrimp_raw",
    "sugar_granulated",
}

COLUMNS = [
    "food_id", "english_name", "turkish_name_project_translation", "usda_fdc_id", "nutrient_and_portion_source",
    "preparation_state", "composition_class", "ingredient_completeness", "declared_allergens", "potential_allergens_hypotheses",
    "allergens_reported_unknown_by_tool", "animal_origin_categories", "animal_origin_completeness", "vegan_status",
    "vegetarian_status", "gluten_related", "milk_related", "cross_contact_limitations", "source_references",
    "confidence_level", "dietitian_review_required", "review_priority", "review_status", "runtime_note",
]  # fmt: skip

SOURCES = (
    "Nutrients/portions: USDA FoodData Central SR Legacy (April 2018), CC0. "
    "Allergen & animal-origin tags: project curation (NOT USDA). Frameworks: Reg. (EU) 1169/2011 Annex II; FASTER Act 2021 / FALCPA."
)


def row(food_id: str, cur: dict) -> dict[str, str]:
    food = resolve_food(FoodRef(food_id=food_id))
    assert food is not None and food.allergens is not None and food.animal is not None
    unknown = [a for a in ALLERGEN_VALUES if evaluate_allergen(food, a)[0] == "unknown"]
    gl_status, gl_reason = evaluate_allergen(food, "gluten")
    mk_status, mk_reason = evaluate_allergen(food, "milk")
    vegan = evaluate_pattern(food, "vegan")
    veg = evaluate_pattern(food, "vegetarian")
    dairy_origin = "dairy" in food.animal.categories
    milk_text = f"{mk_status}: {mk_reason}."
    if dairy_origin:
        milk_text += " Lactose content is NOT modelled; lactose intolerance is not milk-protein allergy."
    return {
        "food_id": food_id,
        "english_name": cur["en"],
        "turkish_name_project_translation": cur["tr"],
        "usda_fdc_id": cur["fdc"],
        "nutrient_and_portion_source": "USDA FDC SR Legacy 2018-04 (CC0)",
        "preparation_state": cur["prep"],
        "composition_class": COMPOSITION[CLASS[food_id]],
        "ingredient_completeness": "single-ingredient identity (declaration treated as complete for declared groups)"
        if food.allergens.complete
        else "INCOMPLETE: composite/unverified; undeclared allergens are UNKNOWN",
        "declared_allergens": ", ".join(food.allergens.contains) or "none declared",
        "potential_allergens_hypotheses": "; ".join(cur["audit"]["potential"]) or "none identified",
        "allergens_reported_unknown_by_tool": f"{len(unknown)} of 15: {', '.join(unknown)}"
        if unknown
        else "none (complete declaration)",
        "animal_origin_categories": ", ".join(food.animal.categories) or "none declared",
        "animal_origin_completeness": "complete" if food.animal.complete else "INCOMPLETE",
        "vegan_status": f"{vegan[0]}: {vegan[1]}",
        "vegetarian_status": f"{veg[0]}: {veg[1]}",
        "gluten_related": f"{gl_status}: {gl_reason}. Not evidence of coeliac suitability.",
        "milk_related": milk_text,
        "cross_contact_limitations": cur["audit"]["cross"],
        "source_references": SOURCES,
        "confidence_level": cur["audit"]["conf"],
        "dietitian_review_required": "YES",
        "review_priority": "HIGH" if food_id in PRIORITY_HIGH else "standard",
        "review_status": build.REVIEW_STATUS.upper(),
        "runtime_note": cur["note"],
    }


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    rows = [row(fid, cur) for fid, cur in build.CURATION.items()]
    with (out / "FOOD_ALLERGEN_REVIEW.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows, {len(COLUMNS)} columns")
    summary = {k: sum(1 for r in rows if v in r["composition_class"]) for k, v in COMPOSITION.items()}
    print("composition classes:", summary)
    print(
        "incomplete allergen declarations:",
        sum(1 for r in rows if r["ingredient_completeness"].startswith("INCOMPLETE")),
    )
    print("incomplete animal-origin:", sum(1 for r in rows if r["animal_origin_completeness"] == "INCOMPLETE"))
    print("review status values:", {r["review_status"] for r in rows})


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]))
