#!/usr/bin/env python3
"""Independently verify the bundled dataset against the raw USDA SR Legacy CSV bundle.

For every food, re-reads fdc_id, description, the 8 nutrient values and every household-measure gram weight
directly from the USDA CSV files and compares them with the shipped JSON. Also prints SHA-256 hashes of the
inputs so a provenance record can be reproduced. Exit status 1 on any mismatch.

    python scripts/verify_dataset_against_usda.py PATH/TO/FoodData_Central_sr_legacy_food_csv_2018-04 \
        src/basak_nutrition_mcp/data/foods_usda_sr_legacy_sample.json [PATH/TO/sr.zip]
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

NUTRIENTS = {
    "energy_kcal": "1008", "protein_g": "1003", "fat_g": "1004", "saturated_fat_g": "1258",
    "carbohydrate_g": "1005", "sugars_g": "2000", "fiber_g": "1079", "sodium_mg": "1093",
}  # fmt: skip
ALIASES = {"tablespoon": "tbsp", "teaspoon": "tsp"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main(src: Path, dataset: Path, zip_path: Path | None) -> int:
    data = json.loads(dataset.read_text("utf-8"))
    food = {r["fdc_id"]: r for r in rows(src / "food.csv")}
    nut_defs = {r["id"]: r for r in rows(src / "nutrient.csv")}
    nut = {(r["fdc_id"], r["nutrient_id"]): r["amount"] for r in rows(src / "food_nutrient.csv")}
    por: dict[str, list[dict[str, str]]] = {}
    for r in rows(src / "food_portion.csv"):
        por.setdefault(r["fdc_id"], []).append(r)

    problems: list[str] = []
    n_values = n_measures = 0
    for f in data["foods"]:
        fid = str(f["fdc_id"])
        if fid not in food:
            problems.append(f"{f['food_id']}: FDC id {fid} not in food.csv")
            continue
        if food[fid]["description"] != f["fdc_description"]:
            problems.append(f"{f['food_id']}: description differs")
        if food[fid]["data_type"] != "sr_legacy_food":
            problems.append(f"{f['food_id']}: data_type {food[fid]['data_type']}")
        for key, nid in NUTRIENTS.items():
            raw = nut.get((fid, nid))
            expected = float(raw) if raw not in (None, "") else None
            n_values += 1
            if f["nutrients_per_100g"][key] != expected:
                problems.append(f"{f['food_id']}.{key}: json={f['nutrients_per_100g'][key]} usda={expected}")
        usda_measures: dict[str, tuple[float, float]] = {}
        for r in sorted(por.get(fid, []), key=lambda r: int(r["seq_num"] or 0)):
            label = (r["modifier"] or r["portion_description"]).strip()
            label = ALIASES.get(label.lower(), label)
            if not label or label.lower() in {"oz", "lb", "g", "kg"} or label.lower() in usda_measures:
                continue
            usda_measures[label.lower()] = (float(r["amount"]), float(r["gram_weight"]))
        json_measures = {m["label"].lower(): (m["usda_amount"], m["usda_gram_weight"]) for m in f["measures"]}
        if usda_measures != json_measures:
            problems.append(f"{f['food_id']}: measures differ: usda={usda_measures} json={json_measures}")
        for m in f["measures"]:
            n_measures += 1
            if abs(m["grams_per_unit"] - m["usda_gram_weight"] / m["usda_amount"]) > 1e-5:
                problems.append(
                    f"{f['food_id']}.{m['label']}: grams_per_unit inconsistent with USDA gram weight/amount"
                )

    print(f"foods checked: {len(data['foods'])}; nutrient values: {n_values}; household measures: {n_measures}")
    print("nutrient definitions used (USDA nutrient.csv):")
    for key, nid in NUTRIENTS.items():
        d = nut_defs[nid]
        print(f"  {key:16s} id={nid:5s} name={d['name']!r} unit={d['unit_name']}")
    print("input hashes (SHA-256):")
    if zip_path:
        print(f"  {zip_path.name} {sha256(zip_path)}")
    for name in ("food.csv", "food_nutrient.csv", "food_portion.csv", "nutrient.csv"):
        print(f"  {name} {sha256(src / name)}")
    print(f"  {dataset.name} {sha256(dataset)}")
    if problems:
        print(f"\nMISMATCHES: {len(problems)}")
        for p in problems:
            print("  -", p)
        return 1
    print("\nRESULT: every USDA-derived field in the dataset matches the raw USDA CSV exactly (0 mismatches).")
    return 0


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) == 4 else None))
