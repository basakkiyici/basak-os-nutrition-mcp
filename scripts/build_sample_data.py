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

# Project curation. Every food is keyed by a slug. Fields:
#   fdc     USDA FDC id (the ONLY source of nutrient values and portion weights)
#   en/tr   display names (tr = project translation, NOT an official TurKomp/USDA name)
#   prep    preparation state as stated in the USDA description
#   contains / a_complete   declared allergens; True ONLY for single-ingredient foods where food identity
#                           determines the allergen profile (cross-contact is never excluded by this flag)
#   animal / o_complete     animal-origin categories; same completeness rule
#   note    runtime-visible caution
#   audit   NOT shipped at runtime; used by scripts/generate_food_audit.py:
#           potential = allergens NOT declared but plausible for this kind of product (hypotheses, not data)
#           cross     = cross-contact limitation text
#           conf      = confidence in the curation (high / medium / low)
# All allergen / animal-origin tags are project curation, are NOT USDA data, and are PENDING dietitian review.
REVIEW_STATUS = "pending_dietitian_review"


def _f(fdc, en, tr, prep, contains, a_complete, animal, o_complete, note, potential, cross, conf):
    return {
        "fdc": fdc, "en": en, "tr": tr, "prep": prep,
        "contains": contains, "a_complete": a_complete, "animal": animal, "o_complete": o_complete,
        "note": note, "audit": {"potential": potential, "cross": cross, "conf": conf},
    }  # fmt: skip


_CROSS_STD = "Cross-contact in growing, harvesting, processing or kitchen settings is not represented."
CURATION: dict[str, dict] = {
    "milk_whole": _f("171265", "Milk, whole (3.25% milkfat)", "Süt, tam yağlı (%3,25 yağ)", "fluid, as sold (vitamin D added)",
                     ["milk"], True, ["dairy"], True, "", [], _CROSS_STD, "high"),
    "cheddar_cheese": _f("173414", "Cheddar cheese", "Çedar peyniri", "processed dairy product",
                         ["milk"], False, ["dairy"], False,
                         "Processed product: rennet source and other ingredients are not specified.",
                         ["egg (lysozyme is used in some cheeses)", "animal-derived rennet (origin, not an allergen)"],
                         "Manufacturer-specific formulation not represented. " + _CROSS_STD, "low"),
    "egg_whole_raw": _f("171287", "Egg, whole, raw", "Yumurta, bütün, çiğ", "raw",
                        ["egg"], True, ["egg"], True, "", [], _CROSS_STD, "high"),
    "wheat_flour_all_purpose": _f("168894", "Wheat flour, all-purpose, enriched, bleached", "Buğday unu, çok amaçlı, zenginleştirilmiş, ağartılmış",
                                  "dry flour", ["wheat", "gluten"], True, [], True, "",
                                  ["other gluten cereals (rye, barley) via milling cross-contact"], _CROSS_STD, "high"),
    "bread_whole_wheat": _f("172688", "Bread, whole-wheat, commercially prepared", "Tam buğday ekmeği, ticari", "baked commercial product",
                            ["wheat", "gluten"], False, [], False,
                            "Commercial formulations vary (e.g. soy, milk, sesame may be present).",
                            ["soy", "milk", "egg", "sesame", "mustard (varies by recipe)"],
                            "Manufacturer-specific formulation not represented. " + _CROSS_STD, "low"),
    "rice_white_raw": _f("168877", "Rice, white, long-grain, raw, enriched", "Pirinç, beyaz, uzun taneli, çiğ, zenginleştirilmiş", "raw, dry",
                         [], True, [], True, "", [], "Milling/packing cross-contact with gluten cereals is not represented.", "high"),
    "rice_white_cooked": _f("168878", "Rice, white, long-grain, cooked, enriched", "Pirinç, beyaz, uzun taneli, pişmiş, zenginleştirilmiş", "cooked, boiled (USDA record)",
                            [], True, [], True, "", [], "Cooking-liquid or kitchen cross-contact not represented.", "medium"),
    "oats_rolled_dry": _f("173904", "Oats, regular and quick, dry", "Yulaf, kuru (haşlanmamış)", "dry, uncooked",
                          ["gluten"], True, [], True,
                          "Oats are listed among gluten-containing cereals in EU Regulation 1169/2011 Annex II; "
                          "oat products are frequently cross-contaminated with wheat/barley.",
                          ["wheat", "barley", "rye (cross-contamination)"],
                          "Oats are commonly cross-contaminated with wheat/barley/rye. Uncontaminated oats are tolerated by many "
                          "people with coeliac disease but that is a clinical judgement this tool does not make.", "medium"),
    "peanut_butter_smooth": _f("174266", "Peanut butter, smooth, with salt", "Fıstık ezmesi, pürüzsüz, tuzlu", "processed spread",
                               ["peanut"], False, [], False, "Commercial formulations vary.",
                               ["soy (stabiliser oils)", "tree nuts (cross-contact)", "milk", "sesame"],
                               "Manufacturer-specific formulation not represented. " + _CROSS_STD, "low"),
    "peanuts_raw": _f("172430", "Peanuts, raw", "Yer fıstığı, çiğ", "raw (all types)",
                      ["peanut"], True, [], True, "", ["tree nuts (cross-contact)"], _CROSS_STD, "high"),
    "almonds_raw": _f("170567", "Almonds, raw", "Badem, çiğ", "raw",
                      ["tree_nuts"], True, [], True, "", ["peanut and other tree nuts (cross-contact)"], _CROSS_STD, "high"),
    "chicken_breast_raw": _f("171077", "Chicken breast, skinless, boneless, raw", "Tavuk göğsü, derisiz, kemiksiz, çiğ", "raw",
                             [], True, ["poultry"], True, "", [], _CROSS_STD, "high"),
    "beef_ground_85_raw": _f("171796", "Beef, ground, 85% lean, raw", "Sığır kıyma, %85 yağsız, çiğ", "raw",
                             [], True, ["meat"], True, "", [], _CROSS_STD, "high"),
    "salmon_atlantic_farmed_raw": _f("175167", "Salmon, Atlantic, farmed, raw", "Somon, Atlantik, çiftlik, çiğ", "raw",
                                     ["fish"], True, ["fish"], True, "", [], _CROSS_STD, "high"),
    "shrimp_raw": _f("174210", "Shrimp, mixed species, raw", "Karides, karışık türler, çiğ", "raw (USDA: may contain moisture-retaining additives)",
                     ["crustaceans"], False, ["shellfish"], True,
                     "USDA record notes the product may contain additives to retain moisture (sulphites are not excluded).",
                     ["sulphites (preservative additives)", "molluscs (cross-contact)"], _CROSS_STD, "medium"),
    "tofu_regular_calcium_sulfate": _f("172476", "Tofu, raw, regular, calcium sulfate", "Tofu, çiğ, normal, kalsiyum sülfatlı", "raw (unflavoured block)",
                                       ["soy"], True, [], True, "", [], "Plain tofu only; flavoured/marinated tofu is a different product. " + _CROSS_STD, "medium"),
    "lentils_cooked": _f("172421", "Lentils, cooked, boiled, no salt", "Mercimek, haşlanmış, tuzsuz", "cooked, boiled, no salt",
                         [], True, [], True, "", [], "Dry pulses can be cross-contaminated with cereals during harvest/packing.", "medium"),
    "chickpeas_cooked": _f("173757", "Chickpeas, cooked, boiled, no salt", "Nohut, haşlanmış, tuzsuz", "cooked, boiled, no salt",
                           [], True, [], True, "", [], "Dry pulses can be cross-contaminated with cereals during harvest/packing.", "medium"),
    "olive_oil": _f("171413", "Olive oil", "Zeytinyağı", "refined/salad or cooking oil",
                    [], True, [], True, "", [], _CROSS_STD, "high"),
    "butter_salted": _f("173410", "Butter, salted", "Tereyağı, tuzlu", "dairy fat, salted",
                        ["milk"], True, ["dairy"], True, "", [],
                        "Contains milk protein traces; low lactose is NOT modelled and does not imply suitability for milk-protein allergy. " + _CROSS_STD, "medium"),
    "sugar_granulated": _f("169655", "Sugar, granulated", "Şeker, toz (kristal)", "refined sugar",
                           [], True, [], False,
                           "Refining aids (e.g. bone char) cannot be determined from composition data, so origin is not marked complete.",
                           [], "Refining-process animal-derived aids not represented.", "medium"),
    "honey": _f("169640", "Honey", "Bal", "as sold",
                [], True, ["honey"], True, "", [], _CROSS_STD, "high"),
    "banana_raw": _f("173944", "Banana, raw", "Muz, çiğ", "raw", [], True, [], True, "", [],
                     "Fruit-latex or pollen cross-reactivity is not modelled. " + _CROSS_STD, "high"),
    "apple_raw_with_skin": _f("171688", "Apple, raw, with skin", "Elma, kabuklu, çiğ", "raw", [], True, [], True, "", [],
                              "Pollen-food cross-reactivity (oral allergy syndrome) is not modelled. " + _CROSS_STD, "high"),
    "broccoli_raw": _f("170379", "Broccoli, raw", "Brokoli, çiğ", "raw", [], True, [], True, "", [], _CROSS_STD, "high"),
    "carrot_raw": _f("170393", "Carrot, raw", "Havuç, çiğ", "raw", [], True, [], True, "", [],
                     "Celery-carrot-mugwort cross-reactivity is not modelled. " + _CROSS_STD, "high"),
    "potato_raw": _f("170026", "Potato, flesh and skin, raw", "Patates, kabuklu, çiğ", "raw", [], True, [], True, "", [], _CROSS_STD, "high"),
    "tomato_raw": _f("170457", "Tomato, red, ripe, raw", "Domates, kırmızı, olgun, çiğ", "raw", [], True, [], True, "", [], _CROSS_STD, "high"),
    "spinach_raw": _f("168462", "Spinach, raw", "Ispanak, çiğ", "raw", [], True, [], True, "", [], _CROSS_STD, "high"),
    "onion_raw": _f("170000", "Onion, raw", "Soğan, çiğ", "raw", [], True, [], True, "", [], _CROSS_STD, "high"),
}  # fmt: skip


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
    for food_id, cur in CURATION.items():
        fdc_id, name = cur["fdc"], cur["en"]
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
                "turkish_name": cur["tr"],
                "preparation_state": cur["prep"],
                "allergens": {"contains": cur["contains"], "may_contain": [], "complete": cur["a_complete"]},
                "animal_derived": {"categories": cur["animal"], "complete": cur["o_complete"]},
                "curation_note": cur["note"],
                "curation_review_status": REVIEW_STATUS,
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
            "curated_fields": "turkish_name, preparation_state, allergens, animal_derived and curation_note are "
            "project-authored (not USDA data). Allergen and animal-origin tags are classifications of food identity, "
            "all pending dietitian review. Absence of a tag is not a safety guarantee.",
            "usda_origin_fields": "nutrients_per_100g, measures[].grams_per_unit, measures[].usda_amount, "
            "measures[].usda_gram_weight, fdc_id, fdc_description",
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
