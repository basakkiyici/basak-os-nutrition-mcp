"""Integration test: launch the real server as a subprocess and talk to it over stdio,
exactly as Claude Desktop / Claude Code would."""

from __future__ import annotations

import sys

import pytest
from mcp import StdioServerParameters
from mcp.client import Client

pytestmark = pytest.mark.integration


def params() -> StdioServerParameters:
    return StdioServerParameters(command=sys.executable, args=["-m", "basak_nutrition_mcp"])


async def test_server_starts_lists_tools_and_answers_over_stdio() -> None:
    async with Client(params()) as client:
        names = {t.name for t in (await client.list_tools()).tools}
        assert {
            "calculate_bmi",
            "calculate_recipe_nutrition",
            "check_allergens",
            "validate_meal_plan",
        } <= names
        assert len(names) == 11
        bmr = await client.call_tool(
            "calculate_bmr",
            {
                "equation": "mifflin_st_jeor",
                "sex": "male",
                "weight_kg": 70,
                "height_cm": 170,
                "age_years": 30,
            },
        )
        assert bmr.is_error is False and bmr.structured_content["bmr_kcal_per_day"] == 1617.5
        portion = await client.call_tool(
            "calculate_food_portion",
            {"food": {"food_id": "egg_whole_raw"}, "amount": {"quantity": 2, "unit": "large"}},
        )
        assert portion.structured_content["grams"] == 100.0
        assert portion.structured_content["nutrients"]["energy_kcal"] == 143.0
        bad = await client.call_tool("calculate_bmi", {"weight_kg": 0, "height_cm": 170})
        assert bad.is_error is True


async def test_packaged_dataset_is_available_in_the_subprocess() -> None:
    async with Client(params()) as client:
        res = await client.call_tool("search_foods", {"query": "salmon"})
        assert res.structured_content["count"] == 1
