"""Command-line entry point: ``basak-nutrition-mcp`` / ``python -m basak_nutrition_mcp``."""

from __future__ import annotations

import argparse

from . import __version__
from .server import create_server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="basak-nutrition-mcp",
        description="BASAK OS Nutrition MCP server (stdio transport). Decision-support software; not a medical device.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.parse_args(argv)
    create_server().run(transport="stdio")


if __name__ == "__main__":
    main()
