#!/usr/bin/env python3
"""Build the bundled sample food dataset from the USDA FoodData Central SR Legacy CSV release.

Why this script exists
----------------------
Nutrient values and household-measure gram weights are *never typed by hand*. They are
extracted mechanically from the public-domain (CC0 1.0) USDA SR Legacy release so that every
number in ``foods_usda_sr_legacy_sample.json`` is traceable to an FDC identifier.

The only project-authored content is the small ``CURATION`` table below (allergen and
animal-origin classification). Those tags are a *classification of food identity*, not
measured data, and the dataset marks them as project-curated.

Usage
-----
    python scripts/build_sample_data.py PATH/TO/FoodData_Central_sr_legacy_food_csv_2018-04 \
        src/basak_nutrition_mcp/data/foods_usda_sr_legacy_sample.json

Download the CSV bundle from https://fdc.nal.usda.gov/download-datasets (SR Legacy, CSV).
The script uses only the standard library and is not needed at runtime.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

# nutrient key -> USDA FDC nutrient id (see nutrient.csv in the SR Legacy release)
NUTRIENT_IDS: dict[str, str] = {
    "energy_kcal": "1008",
    "protein_g": "1003",
    "fat_g": "1004",
    "saturated_fat_g": "1258",
    "carbohydrate_g": "1005",
    "sugars_g": "2000",
    "fiber_g": "1079",
    "sodium_mg": "1093",
}

# household-measure labels that are plain US-customary volume units: label -> millilitres
VOLUME_LABELS_ML: dict[str, float] = {
    "tsp": 4.92892159375,
    "tbsp": 14.78676478125,
    "fl oz": 29.5735295625,
    "cup": 236.5882365,
    "quart": 946.352946,
}
# labels that merely restate a mass; the exact mass definition is used instead
MASS_LABELS = {"oz", "lb", "g", "kg"}
# USDA uses a few spellings for the same unit; normalise so lookups are unambiguous
LABEL_ALIASES = {"tablespoon": "tbsp", "teaspoon": "tsp"}

# Project curation: food_id -> (fdc_id, display name, allergens contains, allergen list complete?,
#                               animal-derived categories, animal list complete?, note)
# "complete" is True only for single-ingredient foods where the identity of the food determines
# its allergen/animal-origin profile. Composite or processed products are NOT complete: their
# undeclared allergens are reported as *unknown*, never as absent.
Curated = tuple[str, str, list[str], bool, list[str], bool, str]
CURATION: dict[str, Curated] = {
    "milk_whole": ("171265", "Milk, whole (3.25% milkfat)", ["milk"], True, ["dairy"], True, ""),
    "cheddar_cheese": (
        "173414",
        "Cheddar cheese",
        ["milk"],
        False,
        ["dairy"],
        False,
        "Processed product: rennet source and other ingredients are not specified.",
    ),
    "egg_whole_raw": ("171287", "Egg, whole, raw", ["egg"], True, ["egg"], True, ""),
    "wheat_flour_all_purpose": (
        "168894",
        "Wheat flour, all-purpose, enriched, bleached",
        ["wheat", "gluten"],
        True,
        [],
        True,
        "",
    ),
    "bread_whole_wheat": (
        "172688",
        "Bread, whole-wheat, commercially prepared",
        ["wheat", "gluten"],
        False,
        [],
        False,
        "Commercial formulations vary (e.g. soy, milk, sesame may be present).",
    ),
    "rice_white_raw": ("168877", "Rice, white, long-grain, raw, enriched", [], True, [], True, ""),
    "rice_white_cooked": ("168878", "Rice, white, long-grain, cooked, enriched", [], True, [], True, ""),
    "oats_rolled_dry": (
        "173904",
        "Oats, regular and quick, dry",
        ["gluten"],
        True,
        [],
        True,
        "Oats are listed among gluten-containing cereals in EU Regulation 1169/2011 "
        "Annex II; oat products are frequently cross-contaminated with wheat/barley.",
    ),
    "peanut_butter_smooth": (
        "174266",
        "Peanut butter, smooth, with salt",
        ["peanut"],
        False,
        [],
        False,
        "Commercial formulations vary.",
    ),
    "peanuts_raw": ("172430", "Peanuts, raw", ["peanut"], True, [], True, ""),
    "almonds_raw": ("170567", "Almonds, raw", ["tree_nuts"], True, [], True, ""),
    "chicken_breast_raw": (
        "171077",
        "Chicken breast, skinless, boneless, raw",
        [],
        True,
        ["poultry"],
        True,
        "",
    ),
    "beef_ground_85_raw": ("171796", "Beef, ground, 85% lean, raw", [], True, ["meat"], True, ""),
    "salmon_atlantic_farmed_raw": (
        "175167",
        "Salmon, Atlantic, farmed, raw",
        ["fish"],
        True,
        ["fish"],
        True,
        "",
    ),
    "shrimp_raw": (
        "174210",
        "Shrimp, mixed species, raw",
        ["crustaceans"],
        False,
        ["shellfish"],
        True,
        "USDA record notes the product may contain additives to retain moisture (sulphites are not excluded).",
    ),
    "tofu_regular_calcium_sulfate": (
        "172476",
        "Tofu, raw, regular, calcium sulfate",
        ["soy"],
        True,
        [],
        True,
        "",
    ),
    "lentils_cooked": ("172421", "Lentils, cooked, boiled, no salt", [], True, [], True, ""),
    "chickpeas_cooked": ("173757", "Chickpeas, cooked, boiled, no salt", [], True, [], True, ""),
    "olive_oil": ("171413", "Olive oil", [], True, [], True, ""),
    "butter_salted": ("173410", "Butter, salted", ["milk"], True, ["dairy"], True, ""),
    "sugar_granulated": ("169655", "Sugar, granulated", [], True, [], True, ""),
    "honey": ("169640", "Honey", [], True, ["honey"], True, ""),
    "banana_raw": ("173944", "Banana, raw", [], True, [], True, ""),
    "apple_raw_with_skin": ("171688", "Apple, raw, with skin", [], True, [], True, ""),
    "broccoli_raw": ("170379", "Broccoli, raw", [], True, [], True, ""),
    "carrot_raw": ("170393", "Carrot, raw", [], True, [], True, ""),
    "potato_raw": ("170026", "Potato, flesh and skin, raw", [], True, [], True, ""),
    "tomato_raw": ("170457", "Tomato, red, ripe, raw", [], True, [], True, ""),
    "spinach_raw": ("168462", "Spinach, raw", [], True, [], True, ""),
    "onion_raw": ("170000", "Onion, raw", [], True, [], True, ""),
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def main(src: Path, dest: Path) -> None:
    foods = {row["fdc_id"]: row for row in read_csv(src / "food.csv")}
    nutrient_rows: dict[tuple[str, str], str] = {
        (row["fdc_id"], row["nutrient_id"]): row["amount"] for row in read_csv(src / "food_nutrient.csv")
    }
    portions: dict[str, list[dict[str, str]]] = {}
    for row in read_csv(src / "food_portion.csv"):
        portions.setdefault(row["fdc_id"], []).append(row)

    out_foods: list[dict[str, Any]] = []
    for food_id, (fdc_id, name, allergens, a_complete, animal, o_complete, note) in CURATION.items():
        record = foods[fdc_id]
        nutrients: dict[str, float | None] = {}
        for key, nid in NUTRIENT_IDS.items():
            raw = nutrient_rows.get((fdc_id, nid))
            nutrients[key] = float(raw) if raw not in (None, "") else None
        measures: list[dict[str, Any]] = []
        for row in sorted(portions.get(fdc_id, []), key=lambda r: int(r["seq_num"] or 0)):
            label = (row["modifier"] or row["portion_description"]).strip()
            label = LABEL_ALIASES.get(label.lower(), label)
            amount = float(row["amount"])
            grams = float(row["gram_weight"])
            if not label or amount <= 0 or grams <= 0 or label.lower() in MASS_LABELS:
                continue
            if any(m["label"].lower() == label.lower() for m in measures):
                continue  # USDA occasionally lists a label twice; keep the first (lowest seq_num)
            entry: dict[str, Any] = {
                "label": label,
                "grams_per_unit": round(grams / amount, 6),
                "usda_amount": amount,
                "usda_gram_weight": grams,
            }
            if label.lower() in VOLUME_LABELS_ML:
                entry["volume_ml"] = VOLUME_LABELS_ML[label.lower()]
            measures.append(entry)
        out_foods.append(
            {
                "food_id": food_id,
                "name": name,
                "fdc_id": int(fdc_id),
                "fdc_description": record["description"],
                "nutrients_per_100g": nutrients,
                "measures": measures,
                "allergens": {"contains": allergens, "may_contain": [], "complete": a_complete},
                "animal_derived": {"categories": animal, "complete": o_complete},
                "curation_note": note,
            }
        )

    dataset = {
        "dataset": {
            "id": "usda_sr_legacy_sample",
            "title": "BASAK OS Nutrition MCP sample foods (subset of USDA FoodData Central SR Legacy)",
            "source": "U.S. Department of Agriculture, Agricultural Research Service. "
            "FoodData Central, SR Legacy (April 2018 release). https://fdc.nal.usda.gov/",
            "data_license": "CC0 1.0 Universal (public domain dedication) as published by USDA FDC",
            "values_basis": "per 100 g edible portion, as published; not modified",
            "curated_fields": "allergens and animal_derived are project-curated classifications "
            "of food identity, not USDA data. Absence of a tag is not a safety guarantee.",
            "food_count": len(out_foods),
        },
        "foods": out_foods,
    }
    dest.write_text(json.dumps(dataset, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(out_foods)} foods to {dest}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(Path(sys.argv[1]), Path(sys.argv[2]))
