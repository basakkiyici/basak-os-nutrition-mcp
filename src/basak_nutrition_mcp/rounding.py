"""Rounding policy.

All calculations are carried out in full double precision and rounded **once**, at the
output boundary, using round-half-up on the shortest decimal representation of the value
(so 2.675 -> 2.68, unlike Python's binary-float ``round``). Classification decisions
(e.g. BMI category) use the *unrounded* value.

Policy by quantity (also documented in docs/ROUNDING.md):

====================  ========
Quantity              Decimals
====================  ========
BMI (kg/m^2)          1
Energy (kcal, kJ)     1
Mass of nutrient (g)  2
Mass of nutrient (mg) 1
Food mass (g)         2
Percent               1
Factors (PAL, g/kg)   2
====================  ========
"""

from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal

KCAL_DP = 1
NUTRIENT_G_DP = 2
NUTRIENT_MG_DP = 1
FOOD_G_DP = 2
BMI_DP = 1
PERCENT_DP = 1
FACTOR_DP = 2

ROUNDING_POLICY = (
    "Computed in full precision; rounded once at output with round-half-up. "
    "BMI 1 dp; energy 1 dp; nutrient grams 2 dp; milligrams 1 dp; food grams 2 dp; percent 1 dp."
)


def round_half_up(value: float, ndigits: int) -> float:
    """Round ``value`` half-up to ``ndigits`` decimals (finite values only)."""
    if not math.isfinite(value):
        raise ValueError("cannot round a non-finite value")
    quantum = Decimal(1).scaleb(-ndigits)
    return float(Decimal(f"{value:.12g}").quantize(quantum, rounding=ROUND_HALF_UP))
