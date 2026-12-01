"""Exception types used by the calculation engines."""

from __future__ import annotations


class NutritionError(ValueError):
    """Raised for input that is well-formed but cannot be calculated on safely.

    The MCP layer turns this into a tool error carrying ``code`` and ``message`` so a
    client can show the reason instead of a silent fallback value.
    """

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message

    def __str__(self) -> str:
        return f"[{self.code}] {self.message}"
