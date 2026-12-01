"""Unit definitions and food-specific portion conversion.

Rules (deliberately conservative):

1. **Mass <-> mass** uses exact SI / avoirdupois definitions and needs no food data.
2. **Household measures** (``cup``, ``large``, ``slice`` ...) convert only through a measure
   recorded for *that food* (USDA gram weights, or caller-supplied measures).
3. **Volume <-> mass** for a unit that is not recorded for the food is *derived* from a recorded
   volume measure (or a caller-supplied density) and always flagged as derived, because
   packing, temperature and preparation change density.
4. Otherwise a :class:`NoConversion` is raised and the tool returns an explicit limitation.
   There is no generic "1 cup = 240 g" fallback.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from .foods import ResolvedFood

MASS_G: dict[str, float] = {
    "mg": 0.001,
    "g": 1.0,
    "kg": 1000.0,
    "oz": 28.349523125,  # avoirdupois ounce, exact
    "lb": 453.59237,  # avoirdupois pound, exact
}
# U.S. customary volume (NIST); the cup is the U.S. customary cup (8 fl oz), not the 240 mL label cup.
VOLUME_ML: dict[str, float] = {
    "ml": 1.0,
    "l": 1000.0,
    "tsp": 4.92892159375,
    "tbsp": 14.78676478125,
    "fl oz": 29.5735295625,
    "cup": 236.5882365,
    "quart": 946.352946,
}

_ALIASES: dict[str, str] = {
    "milligram": "mg", "milligrams": "mg",
    "gram": "g", "grams": "g", "gr": "g",
    "kilogram": "kg", "kilograms": "kg", "kilo": "kg", "kilos": "kg",
    "ounce": "oz", "ounces": "oz",
    "pound": "lb", "pounds": "lb", "lbs": "lb",
    "milliliter": "ml", "milliliters": "ml", "millilitre": "ml", "millilitres": "ml",
    "liter": "l", "liters": "l", "litre": "l", "litres": "l",
    "teaspoon": "tsp", "teaspoons": "tsp", "tsps": "tsp",
    "tablespoon": "tbsp", "tablespoons": "tbsp", "tbs": "tbsp", "tbsps": "tbsp",
    "fluid ounce": "fl oz", "fluid ounces": "fl oz", "floz": "fl oz", "fl-oz": "fl oz",
    "cups": "cup",
    "quarts": "quart", "qt": "quart",
}  # fmt: skip

Confidence = Literal["exact", "recorded", "derived", "user_supplied"]


class NoConversion(Exception):
    """No reliable conversion exists for this food and unit."""

    def __init__(self, unit: str, available: list[str]) -> None:
        super().__init__(unit)
        self.unit = unit
        self.available = available


def normalize_label(text: str) -> str:
    """Lowercase, collapse whitespace, unify ``fl_oz``/``fl. oz``; used to compare unit labels."""
    t = re.sub(r"[_\s]+", " ", text.strip().lower()).rstrip(".")
    t = t.replace("fl. oz", "fl oz")
    return t


def canonical_unit(text: str) -> str:
    """Map aliases (``tablespoons`` -> ``tbsp``). Unknown text is returned normalised, unchanged."""
    t = normalize_label(text)
    return _ALIASES.get(t, t)


@dataclass(frozen=True)
class UnitFactor:
    """Grams in ONE unit of the requested unit, plus how that number was obtained."""

    grams_per_unit: float
    method: str
    confidence: Confidence
    note: str | None = None


def _volume_measures(food: ResolvedFood) -> list[tuple[float, float]]:
    """(volume_ml, grams) for recorded measures that are plain volume units."""
    out: list[tuple[float, float]] = []
    for m in food.measures:
        ml = m.volume_ml or VOLUME_ML.get(canonical_unit(m.label))
        if ml:
            out.append((ml, m.grams_per_unit))
    return out


def _density_g_per_ml(food: ResolvedFood) -> tuple[float, str, Confidence] | None:
    if food.density_g_per_ml is not None:
        return food.density_g_per_ml, "caller-supplied density", "user_supplied"
    vols = _volume_measures(food)
    if vols:
        # Largest recorded volume: its published gram weight has the smallest relative rounding error.
        ml, grams = max(vols, key=lambda v: v[0])
        return grams / ml, "recorded volume measure", "derived"
    return None


def available_units_for(food: ResolvedFood) -> list[str]:
    """Units that :func:`grams_per_unit` can resolve for ``food`` (labels as recorded)."""
    units = list(MASS_G)
    if _density_g_per_ml(food) is not None:
        units += list(VOLUME_ML)
    for m in food.measures:
        if canonical_unit(m.label) not in units:
            units.append(m.label)
    return units


def grams_per_unit(food: ResolvedFood, unit: str) -> UnitFactor:
    """Resolve grams in one ``unit`` of ``food`` or raise :class:`NoConversion`."""
    canon = canonical_unit(unit)

    if canon in MASS_G:
        return UnitFactor(MASS_G[canon], "exact unit definition", "exact")

    for m in food.measures:  # direct recorded measure, matched on the normalised label
        if canonical_unit(m.label) == canon:
            prov = "caller-supplied" if food.source.provenance == "user_supplied" else "USDA SR Legacy"
            conf: Confidence = "user_supplied" if food.source.provenance == "user_supplied" else "recorded"
            return UnitFactor(m.grams_per_unit, f"{prov} household measure '{m.label}'", conf)

    if canon in VOLUME_ML:
        dens = _density_g_per_ml(food)
        if dens is not None:
            rho, basis, conf = dens
            return UnitFactor(
                VOLUME_ML[canon] * rho,
                f"derived from {basis} (density {rho:.4f} g/mL)",
                conf,
                "Derived by volume scaling; real density varies with packing, temperature and "
                "preparation. Prefer weighing for accuracy.",
            )

    raise NoConversion(unit, available_units_for(food))
