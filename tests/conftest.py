"""Shared helpers for the test-suite."""

from __future__ import annotations

from typing import Any

import pytest
from mcp import Client

from basak_nutrition_mcp import foods
from basak_nutrition_mcp.server import create_server


async def call_tool(name: str, arguments: dict[str, Any]) -> Any:
    """Call a tool on a fresh in-memory server/client pair and return the CallToolResult."""
    async with Client(create_server()) as client:
        return await client.call_tool(name, arguments)


@pytest.fixture
def simulate_reviewed(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pretend bundled tags are dietitian-reviewed, to test the engine's clear-result logic.

    No shipped record is reviewed; this changes only the in-memory copy for one test.
    """
    records = foods._load()[1]
    for record in records.values():
        monkeypatch.setattr(record, "curation_review_status", "reviewed")
