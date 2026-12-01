"""Shared helpers for the test-suite."""

from __future__ import annotations

from typing import Any

from mcp.client import Client

from basak_nutrition_mcp.server import create_server


async def call_tool(name: str, arguments: dict[str, Any]) -> Any:
    """Call a tool on a fresh in-memory server/client pair and return the CallToolResult."""
    async with Client(create_server()) as client:
        return await client.call_tool(name, arguments)
