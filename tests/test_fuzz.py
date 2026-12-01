"""Seeded random-input robustness test: no tool may crash, hang or emit non-finite numbers.

Only ``ValidationError`` and ``NutritionError`` are acceptable failures for arbitrary input.
"""

from __future__ import annotations

import math
import random
from typing import Any

from pydantic import BaseModel, ValidationError

from basak_nutrition_mcp.errors import NutritionError
from basak_nutrition_mcp.foods import all_food_ids
from basak_nutrition_mcp.server import TOOL_SPECS

UNITS = ["g", "kg", "oz", "lb", "ml", "l", "cup", "tbsp", "tsp", "fl oz", "large", "slice", "piece", "bogus", "", " "]
WILD = [0, -1, 1e-9, 0.5, 1, 7, 100, 1e6, 1e12, float("nan"), float("inf"), -float("inf"), "x", None, True]


def wild(rng: random.Random) -> Any:
    return rng.choice(WILD)


def random_args(rng: random.Random, model: type[BaseModel]) -> dict[str, Any]:
    """Mostly-plausible arguments with random corruption so both valid and invalid paths run."""
    ids = all_food_ids()
    args: dict[str, Any] = {}
    for name, info in model.model_fields.items():
        ann = str(info.annotation)
        if rng.random() < 0.15:
            continue  # omit (may be required)
        if rng.random() < 0.1:
            args[name] = wild(rng)
        elif "FoodRef" in ann and "list" not in ann:
            args[name] = {"food_id": rng.choice([*ids, "nope"])}
        elif "PortionAmount" in ann:
            args[name] = {"quantity": rng.choice([0.5, 1, 2, 250, wild(rng)]), "unit": rng.choice(UNITS)}
        elif "float" in ann or "int" in ann:
            args[name] = rng.choice([1, 5, 30, 70, 170, 1500, 2000, wild(rng)])
        elif "str" in ann and "list" not in ann:
            args[name] = rng.choice(["mifflin_st_jeor", "male", "female", "sedentary", "g", "cup", "milk"])
        else:
            args[name] = wild(rng)
    return args


def all_numbers(obj: Any) -> list[float]:
    if isinstance(obj, float):
        return [obj]
    if isinstance(obj, dict):
        return [n for v in obj.values() for n in all_numbers(v)]
    if isinstance(obj, list | tuple):
        return [n for v in obj for n in all_numbers(v)]
    return []


def test_random_inputs_never_crash_or_emit_non_finite_numbers() -> None:
    rng = random.Random(20261201)
    ok = rejected = 0
    for name, _title, model, core, _result, _desc in TOOL_SPECS:
        for _ in range(400):
            try:
                req = model(**random_args(rng, model))
            except ValidationError:
                rejected += 1
                continue
            try:
                result = core(req)
            except NutritionError:
                rejected += 1
                continue
            ok += 1
            assert all(math.isfinite(n) for n in all_numbers(result.model_dump())), name
    assert ok > 200 and rejected > 200  # both paths were genuinely exercised
