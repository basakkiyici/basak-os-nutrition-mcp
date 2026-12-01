"""Bundled food dataset access and food resolution.

The bundled dataset is a small subset of USDA FoodData Central SR Legacy (public domain, CC0 1.0),
produced by ``scripts/build_sample_data.py``. Nothing in this module invents values: a food either
comes from that file, or from the caller's ``custom_food`` (provenance ``user_supplied``).
"""

from __future__ import annotations

import json
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
from typing import Any

from pydantic import BaseModel, Field

from .common import (
    AllergenInfo,
    AnimalInfo,
    FoodRef,
    FoodSource,
    Measure,
    Nutrients,
)
from .errors import NutritionError

DATASET_FILE = "foods_usda_sr_legacy_sample.json"


class _BundledRecord(BaseModel):
    food_id: str
    name: str
    fdc_id: int
    fdc_description: str
    turkish_name: str = ""
    preparation_state: str = ""
    nutrients_per_100g: Nutrients
    measures: list[Measure] = Field(default_factory=list)
    allergens: AllergenInfo
    animal_derived: AnimalInfo
    curation_note: str = ""
    curation_review_status: str = "pending_dietitian_review"


@dataclass(frozen=True)
class ResolvedFood:
    """A food ready for calculation, with its provenance."""

    source: FoodSource
    nutrients: Nutrients
    measures: tuple[Measure, ...]
    density_g_per_ml: float | None
    allergens: AllergenInfo | None
    animal: AnimalInfo | None
    note: str = ""
    curation_pending_review: bool = False

    @property
    def name(self) -> str:
        return self.source.name


class FoodSummary(BaseModel):
    """Compact listing entry returned by ``search_foods``."""

    food_id: str
    name: str
    turkish_name: str
    preparation_state: str
    fdc_id: int
    energy_kcal_per_100g: float | None
    available_units: list[str]
    allergen_data_complete: bool
    curation_review_status: str
    note: str = ""


@lru_cache(maxsize=1)
def _load() -> tuple[dict[str, Any], dict[str, _BundledRecord]]:
    raw = json.loads((resources.files("basak_nutrition_mcp") / "data" / DATASET_FILE).read_text("utf-8"))
    records = {r["food_id"]: _BundledRecord.model_validate(r) for r in raw["foods"]}
    return raw["dataset"], records


def dataset_info() -> dict[str, Any]:
    """Dataset-level metadata (source, license, curation note)."""
    return dict(_load()[0])


def all_food_ids() -> list[str]:
    return sorted(_load()[1])


def _resolve_bundled(food_id: str) -> ResolvedFood:
    records = _load()[1]
    rec = records.get(food_id)
    if rec is None:
        raise NutritionError(
            "unknown_food_id",
            f"food_id '{food_id}' is not in the bundled dataset. Call search_foods to find valid ids, "
            "or pass custom_food with values from a documented source. Values must never be guessed.",
        )
    return ResolvedFood(
        source=FoodSource(
            food_id=rec.food_id,
            name=rec.name,
            provenance="bundled_usda_sr_legacy",
            source=f"USDA FoodData Central SR Legacy, FDC id {rec.fdc_id}",
            fdc_id=rec.fdc_id,
        ),
        nutrients=rec.nutrients_per_100g,
        measures=tuple(rec.measures),
        density_g_per_ml=None,
        allergens=rec.allergens,
        animal=rec.animal_derived,
        note=rec.curation_note,
        curation_pending_review=rec.curation_review_status != "reviewed",
    )


def resolve_food(ref: FoodRef, *, require_identified: bool = True) -> ResolvedFood | None:
    """Resolve a :class:`FoodRef`.

    Returns ``None`` only when the reference identifies nothing and ``require_identified`` is
    False (used by the safety checks, which then report *insufficient information*).
    """
    if ref.food_id is not None:
        return _resolve_bundled(ref.food_id)
    if ref.custom_food is not None:
        cf = ref.custom_food
        return ResolvedFood(
            source=FoodSource(food_id=None, name=cf.name, provenance="user_supplied", source=cf.source),
            nutrients=cf.nutrients_per_100g,
            measures=tuple(cf.measures),
            density_g_per_ml=cf.density_g_per_ml,
            allergens=cf.allergens,
            animal=cf.animal_derived,
        )
    if require_identified:
        label = f" ('{ref.description}')" if ref.description else ""
        raise NutritionError(
            "food_not_identified",
            f"A food reference{label} needs food_id or custom_food; nutrition values are never inferred "
            "from a free-text name.",
        )
    return None


def _fold(text: str) -> str:
    """Lowercase and strip diacritics so Turkish dotted/dotless i variants and accents all match."""
    text = text.replace("\u0130", "i").replace("\u0131", "i").casefold()
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def search_foods(query: str, limit: int = 10) -> list[FoodSummary]:
    """Case-insensitive search over bundled food ids, names and USDA descriptions.

    An empty query lists foods alphabetically. Every whitespace-separated token must match.
    """
    from .units import available_units_for  # local import: units depends on this module's types

    tokens = [t for t in _fold(query).replace(",", " ").split() if t]
    out: list[FoodSummary] = []
    for rec in sorted(_load()[1].values(), key=lambda r: r.food_id):
        haystack = _fold(f"{rec.food_id} {rec.name} {rec.turkish_name} {rec.fdc_description}").replace("_", " ")
        if all(t in haystack for t in tokens):
            resolved = _resolve_bundled(rec.food_id)
            out.append(
                FoodSummary(
                    food_id=rec.food_id,
                    name=rec.name,
                    turkish_name=rec.turkish_name,
                    preparation_state=rec.preparation_state,
                    fdc_id=rec.fdc_id,
                    energy_kcal_per_100g=rec.nutrients_per_100g.energy_kcal,
                    available_units=available_units_for(resolved),
                    allergen_data_complete=rec.allergens.complete,
                    curation_review_status=rec.curation_review_status,
                    note=rec.curation_note,
                )
            )
        if len(out) >= limit:
            break
    return out
