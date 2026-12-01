import math

import pytest

from basak_nutrition_mcp.rounding import round_half_up


@pytest.mark.parametrize(
    ("value", "digits", "expected"),
    [
        (2.675, 2, 2.68),  # binary float round() gives 2.67; policy is half-up on the decimal repr
        (0.125, 2, 0.13),
        (1.005, 2, 1.01),
        (1617.55, 1, 1617.6),
        (0.5, 0, 1.0),
        (1.5, 0, 2.0),
        (2.5, 0, 3.0),  # banker's rounding would give 2
        (0.0, 2, 0.0),
        (66.666666, 2, 66.67),
    ],
)
def test_round_half_up(value: float, digits: int, expected: float) -> None:
    assert round_half_up(value, digits) == expected


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_round_rejects_non_finite(bad: float) -> None:
    with pytest.raises(ValueError, match="non-finite"):
        round_half_up(bad, 1)
