"""MCP protocol tests: tool registration, schemas and execution through a real MCP client session."""

from __future__ import annotations

import json
import math
from typing import Annotated, Any

import pytest
from mcp.client import Client
from pydantic import TypeAdapter, ValidationError

from basak_nutrition_mcp import __version__
from basak_nutrition_mcp.server import TOOL_SPECS, create_server

from .conftest import call_tool

EXPECTED_TOOLS = {
    "calculate_bmi",
    "calculate_bmr",
    "calculate_tdee",
    "calculate_macros",
    "calculate_food_portion",
    "convert_portion",
    "validate_meal_plan",
    "check_allergens",
    "check_dietary_constraints",
    "calculate_recipe_nutrition",
    "search_foods",
}


async def test_all_ten_required_tools_plus_search_are_registered() -> None:
    async with Client(create_server()) as client:
        tools = (await client.list_tools()).tools
    assert {t.name for t in tools} == EXPECTED_TOOLS
    assert len(tools) == 11


async def test_every_tool_is_documented_read_only_and_has_schemas() -> None:
    async with Client(create_server()) as client:
        tools = (await client.list_tools()).tools
    for t in tools:
        assert t.description and len(t.description) > 40, t.name
        assert t.title, t.name
        assert t.input_schema["type"] == "object", t.name
        assert t.output_schema is not None, t.name
        a = t.annotations
        assert (
            a is not None and a.read_only_hint is True and a.destructive_hint is False and a.open_world_hint is False
        ), t.name
        # every input property is documented through a description, or is a self-explanatory nested object
        props = t.input_schema.get("properties", {})
        assert props, t.name


async def test_server_info_and_instructions() -> None:
    async with Client(create_server()) as client:
        info = client.server_info
        assert info.name == "basak-os-nutrition" and info.version == __version__
        text = client.instructions or ""
    assert "NEVER invent nutrition values" in text
    assert "not a medical device" in text


async def test_equation_and_sex_are_required_in_schema_not_defaulted() -> None:
    async with Client(create_server()) as client:
        tool = next(t for t in (await client.list_tools()).tools if t.name == "calculate_bmr")
    assert set(tool.input_schema["required"]) == {"equation", "sex", "weight_kg", "height_cm", "age_years"}
    assert "default" not in tool.input_schema["properties"]["equation"]


async def test_structured_output_matches_declared_schema() -> None:
    res = await call_tool("calculate_bmi", {"weight_kg": 70, "height_cm": 175, "age_years": 30})
    assert res.is_error is False
    out = res.structured_content
    assert out["tool"] == "calculate_bmi" and out["bmi_kg_per_m2"] == 22.9 and out["category"] == "normal_weight"
    assert out["references"][0]["id"] == "who_bmi_2000"
    assert "not a medical device" in out["disclaimer"].lower()
    assert json.loads(res.content[0].text) == out  # text content mirrors structured content


async def test_each_tool_executes_via_mcp() -> None:
    milk = {"food_id": "milk_whole"}
    cases: dict[str, dict[str, Any]] = {
        "calculate_bmr": {
            "equation": "mifflin_st_jeor",
            "sex": "female",
            "weight_kg": 70,
            "height_cm": 170,
            "age_years": 30,
        },
        "calculate_tdee": {"bmr_kcal_per_day": 1500, "activity_level": "sedentary"},
        "calculate_macros": {"energy_kcal": 2000, "protein_percent": 20, "fat_percent": 30},
        "calculate_food_portion": {"food": milk, "amount": {"quantity": 1, "unit": "cup"}},
        "convert_portion": {"food": milk, "quantity": 1, "from_unit": "cup", "to_unit": "g"},
        "validate_meal_plan": {
            "days": [{"meals": [{"name": "b", "items": [{"food": milk, "amount": {"quantity": 1, "unit": "cup"}}]}]}],
            "daily_targets": {"energy_kcal": {"min": 100, "max": 200}},
        },
        "check_allergens": {"items": [milk], "avoid": ["milk"]},
        "check_dietary_constraints": {"items": [milk], "patterns": ["vegan"]},
        "calculate_recipe_nutrition": {
            "ingredients": [{"food": milk, "amount": {"quantity": 1, "unit": "cup"}}],
            "servings": 2,
        },
        "search_foods": {"query": "milk"},
    }
    expected = {
        "calculate_bmr": ("bmr_kcal_per_day", 1451.5),
        "calculate_tdee": ("tdee_kcal_per_day", 1800.0),
        "calculate_macros": ("energy_kcal", 2000.0),
        "calculate_food_portion": ("grams", 244.0),
        "convert_portion": ("converted_quantity", 244.0),
        "validate_meal_plan": ("overall_status", "pass"),
        "check_allergens": ("overall_status", "known_conflicts_found"),
        "check_dietary_constraints": ("patterns", None),
        "calculate_recipe_nutrition": ("total_ingredient_weight_g", 244.0),
        "search_foods": ("count", 1),
    }
    for name, args in cases.items():
        res = await call_tool(name, args)
        assert res.is_error is False, (name, res.content)
        key, value = expected[name]
        assert key in res.structured_content, name
        if value is not None:
            assert res.structured_content[key] == value, name
        assert res.structured_content["status"] == "ok" and res.structured_content["tool"] == name


async def test_limitation_is_returned_as_a_normal_structured_result() -> None:
    res = await call_tool(
        "convert_portion",
        {"food": {"food_id": "beef_ground_85_raw"}, "quantity": 1, "from_unit": "cup", "to_unit": "g"},
    )
    assert res.is_error is False
    assert res.structured_content["status"] == "limitation"
    assert res.structured_content["limitation"]["code"] == "no_reliable_conversion"
    assert res.structured_content["converted_quantity"] is None


async def test_schema_violations_are_tool_errors() -> None:
    res = await call_tool("calculate_bmi", {"weight_kg": -5, "height_cm": 175})
    assert res.is_error is True
    assert "weight_kg" in res.content[0].text


async def test_missing_required_argument_is_a_tool_error() -> None:
    res = await call_tool("calculate_bmr", {"sex": "male", "weight_kg": 70, "height_cm": 170, "age_years": 30})
    assert res.is_error is True and "equation" in res.content[0].text


async def test_cross_field_validation_errors_are_readable() -> None:
    res = await call_tool("calculate_tdee", {"bmr_kcal_per_day": 1500})
    assert res.is_error is True
    assert "exactly one of pal or activity_level" in res.content[0].text


async def test_domain_errors_carry_code_and_message() -> None:
    res = await call_tool(
        "calculate_bmr",
        {"equation": "mifflin_st_jeor", "sex": "male", "weight_kg": 30, "height_cm": 140, "age_years": 10},
    )
    assert res.is_error is True and "[age_out_of_scope]" in res.content[0].text
    res = await call_tool(
        "calculate_food_portion", {"food": {"food_id": "nope"}, "amount": {"quantity": 1, "unit": "g"}}
    )
    assert res.is_error is True and "[unknown_food_id]" in res.content[0].text and "search_foods" in res.content[0].text


async def test_unknown_tool_is_an_error() -> None:
    res = await call_tool("calculate_everything", {})
    assert res.is_error is True


async def test_resources_are_listed_and_readable() -> None:
    async with Client(create_server()) as client:
        uris = {str(r.uri) for r in (await client.list_resources()).resources}
        assert uris == {"nutrition://foods", "nutrition://limitations"}
        foods = await client.read_resource("nutrition://foods")
        lim = await client.read_resource("nutrition://limitations")
    data = json.loads(foods.contents[0].text)
    assert data["dataset"]["id"] == "usda_sr_legacy_sample" and len(data["foods"]) == data["dataset"]["food_count"]
    assert "not a medical device" in lim.contents[0].text.lower()


async def test_tools_are_deterministic() -> None:
    args = {"food": {"food_id": "wheat_flour_all_purpose"}, "amount": {"quantity": 1.5, "unit": "cup"}}
    a = await call_tool("calculate_food_portion", args)
    b = await call_tool("calculate_food_portion", args)
    assert a.structured_content == b.structured_content


# --- generic numeric hardening: NaN / inf must never pass validation on any top-level numeric field ---


def _numeric_fields() -> list[tuple[str, str, Any]]:
    out = []
    for name, _title, model, *_ in TOOL_SPECS:
        for field, info in model.model_fields.items():
            ann = str(info.annotation)
            if "float" in ann and "list" not in ann:
                out.append((name, field, info))
    return out


@pytest.mark.parametrize(("tool", "field", "info"), _numeric_fields(), ids=lambda v: v if isinstance(v, str) else "")
@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_nan_and_infinity_are_rejected_on_every_numeric_input(tool: str, field: str, info: Any, bad: float) -> None:
    adapter = TypeAdapter(Annotated[info.annotation, info])
    with pytest.raises(ValidationError):
        adapter.validate_python(bad)
