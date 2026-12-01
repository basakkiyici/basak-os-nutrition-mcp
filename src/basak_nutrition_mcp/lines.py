"""Resolve (food, amount) pairs into weighed lines, collecting conversion problems."""

from __future__ import annotations

from dataclasses import dataclass

from .aggregate import Line, portion_grams
from .common import FoodRef, PortionAmount
from .foods import resolve_food
from .units import NoConversion, UnitFactor


@dataclass(frozen=True)
class ResolvedLine:
    line: Line
    factor: UnitFactor

    @property
    def food_curated(self) -> bool:
        return self.line.food.curation_pending_review


def build_line(ref: FoodRef, amount: PortionAmount, where: str) -> tuple[ResolvedLine | None, str | None]:
    """Return ``(line, None)`` or ``(None, problem)``. ``where`` prefixes the problem message.

    A bad ``food_id`` / unidentified food raises :class:`NutritionError` (a caller error).
    A missing unit conversion is returned as a problem so that *all* problems can be reported at once.
    """
    food = resolve_food(ref)
    assert food is not None  # require_identified=True
    try:
        grams, factor = portion_grams(food, amount)
    except NoConversion as exc:
        return None, (
            f"{where}: no reliable conversion for unit '{exc.unit}' for '{food.name}' "
            f"(available: {', '.join(exc.available)})"
        )
    return ResolvedLine(Line(label=food.name, food=food, grams=grams), factor), None
