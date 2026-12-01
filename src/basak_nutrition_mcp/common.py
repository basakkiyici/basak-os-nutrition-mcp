"""Shared schemas: nutrients, food references, portion amounts and the result envelope."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .references import Citation

DISCLAIMER = (
    "Informational calculation tool. Not a medical device and not clinically validated. "
    "Results do not replace the judgement of a qualified health professional."
)

# --- controlled vocabularies -------------------------------------------------------------

# EU 1169/2011 Annex II (14 groups) combined with the US major allergens (9). "wheat" is kept
# separate from "gluten" because wheat allergy and gluten avoidance are different restrictions;
# wheat implies gluten, never the reverse.
Allergen = Literal[
    "celery",
    "gluten",
    "wheat",
    "crustaceans",
    "egg",
    "fish",
    "lupin",
    "milk",
    "molluscs",
    "mustard",
    "peanut",
    "sesame",
    "soy",
    "sulphites",
    "tree_nuts",
]
ALLERGEN_VALUES: tuple[str, ...] = (
    "celery", "gluten", "wheat", "crustaceans", "egg", "fish", "lupin", "milk",
    "molluscs", "mustard", "peanut", "sesame", "soy", "sulphites", "tree_nuts",
)  # fmt: skip

AnimalCategory = Literal["meat", "poultry", "fish", "shellfish", "dairy", "egg", "honey", "other_animal"]

# nutrient key -> (unit label, output decimals)
NUTRIENT_KEYS: tuple[str, ...] = (
    "energy_kcal",
    "protein_g",
    "fat_g",
    "saturated_fat_g",
    "carbohydrate_g",
    "sugars_g",
    "fiber_g",
    "sodium_mg",
)
NUTRIENT_UNITS: dict[str, str] = {
    "energy_kcal": "kcal",
    "protein_g": "g",
    "fat_g": "g",
    "saturated_fat_g": "g",
    "carbohydrate_g": "g",
    "sugars_g": "g",
    "fiber_g": "g",
    "sodium_mg": "mg",
}


# --- nutrient bundle ---------------------------------------------------------------------


class Nutrients(BaseModel):
    """Nutrient amounts. ``None`` means *no data*, which is never the same as zero."""

    energy_kcal: float | None = Field(default=None, ge=0, le=900, description="kcal")
    protein_g: float | None = Field(default=None, ge=0, le=100, description="grams")
    fat_g: float | None = Field(default=None, ge=0, le=100, description="grams")
    saturated_fat_g: float | None = Field(default=None, ge=0, le=100, description="grams")
    carbohydrate_g: float | None = Field(default=None, ge=0, le=100, description="grams, by difference")
    sugars_g: float | None = Field(default=None, ge=0, le=100, description="grams, total sugars")
    fiber_g: float | None = Field(default=None, ge=0, le=100, description="grams, total dietary fibre")
    sodium_mg: float | None = Field(default=None, ge=0, le=40000, description="milligrams")

    @model_validator(mode="after")
    def _check_physical_consistency(self) -> Nutrients:
        tol = 0.5  # published composition values carry rounding error
        p, f, c = self.protein_g, self.fat_g, self.carbohydrate_g
        known = [v for v in (p, f, c) if v is not None]
        if sum(known) > 100 + tol:
            raise ValueError("protein + fat + carbohydrate cannot exceed 100 g per 100 g of food")
        if self.saturated_fat_g is not None and f is not None and self.saturated_fat_g > f + tol:
            raise ValueError("saturated_fat_g cannot exceed fat_g")
        if self.sugars_g is not None and c is not None and self.sugars_g > c + tol:
            raise ValueError("sugars_g cannot exceed carbohydrate_g")
        if self.fiber_g is not None and c is not None and self.fiber_g > c + tol:
            raise ValueError("fiber_g cannot exceed carbohydrate_g (carbohydrate is by difference)")
        return self

    def present_keys(self) -> list[str]:
        return [k for k in NUTRIENT_KEYS if getattr(self, k) is not None]


# --- food data ---------------------------------------------------------------------------


class Measure(BaseModel):
    """A food-specific household measure: the mass of ONE unit of this measure."""

    label: str = Field(min_length=1, max_length=60, description="e.g. 'cup', 'tbsp', 'large', 'slice'")
    grams_per_unit: float = Field(gt=0, le=100_000, description="grams in one unit of this measure")
    volume_ml: float | None = Field(default=None, gt=0, description="set only when the label is a plain volume unit")


class AllergenInfo(BaseModel):
    """Allergen declaration for a food."""

    contains: list[Allergen] = Field(default_factory=list, description="allergens the food contains")
    may_contain: list[Allergen] = Field(default_factory=list, description="precautionary ('may contain') allergens")
    complete: bool = Field(
        default=False,
        description="True ONLY if this declaration reflects the food's full ingredient information. "
        "When False, allergens not listed are reported as UNKNOWN rather than absent.",
    )


class AnimalInfo(BaseModel):
    """Animal-origin declaration for a food."""

    categories: list[AnimalCategory] = Field(default_factory=list)
    complete: bool = Field(
        default=False,
        description="True ONLY if the list reflects the full ingredient information; "
        "otherwise unlisted categories are reported as UNKNOWN.",
    )


class CustomFood(BaseModel):
    """A food whose values are supplied by the caller. ``source`` is mandatory so that the
    origin of every number stays visible in the output (provenance = ``user_supplied``)."""

    name: str = Field(min_length=1, max_length=120)
    source: str = Field(
        min_length=3,
        max_length=300,
        description="Where the values come from (e.g. 'package label, Brand X, 2026-01' or "
        "'USDA FDC 123456'). Never invent values; omit nutrients you do not have.",
    )
    nutrients_per_100g: Nutrients = Field(default_factory=Nutrients)
    measures: list[Measure] = Field(default_factory=list)
    density_g_per_ml: float | None = Field(default=None, gt=0, le=25)
    allergens: AllergenInfo | None = Field(default=None, description="None = allergen data unknown")
    animal_derived: AnimalInfo | None = Field(default=None, description="None = origin data unknown")


class FoodRef(BaseModel):
    """Identifies a food: a bundled ``food_id`` (see ``search_foods``) or a ``custom_food``."""

    food_id: str | None = Field(default=None, max_length=80, description="id from search_foods")
    custom_food: CustomFood | None = None
    description: str | None = Field(
        default=None,
        max_length=200,
        description="Free-text label. Only used by the allergen and dietary checks, which then report "
        "'insufficient_information' for an item that has neither food_id nor custom_food.",
    )

    @model_validator(mode="after")
    def _not_both(self) -> FoodRef:
        if self.food_id is not None and self.custom_food is not None:
            raise ValueError("provide either food_id or custom_food, not both")
        return self


class PortionAmount(BaseModel):
    """A quantity with a unit: mass, volume, or a food-specific household measure."""

    quantity: float = Field(gt=0, le=1_000_000)
    unit: str = Field(default="g", min_length=1, max_length=60, description="g, kg, oz, ml, cup, 'large', ...")


# --- result envelope ---------------------------------------------------------------------


class Limitation(BaseModel):
    """Returned instead of a number when reliable data is not available."""

    code: str
    message: str
    available_units: list[str] = Field(default_factory=list)


class FoodSource(BaseModel):
    """Where a food's values came from."""

    food_id: str | None
    name: str
    provenance: Literal["bundled_usda_sr_legacy", "user_supplied"]
    source: str
    fdc_id: int | None = None


class ToolResult(BaseModel):
    """Fields present on every tool result."""

    status: Literal["ok", "limitation"] = "ok"
    limitation: Limitation | None = None
    references: list[Citation] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str = DISCLAIMER
