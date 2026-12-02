# Installation and MCP client configuration

The server is **not yet published on PyPI**. Install from a clone of the repository. Requires Python ≥ 3.11 (the MCP SDK documentation states Python 3.11+).

```bash
git clone --branch v0.1.0 https://github.com/basakkiyici/basak-os-nutrition-mcp.git
cd basak-os-nutrition-mcp
python3 -m venv .venv
.venv/bin/pip install .
.venv/bin/basak-nutrition-mcp --version
```

Note the absolute path of `.venv/bin/basak-nutrition-mcp` (call it `<ABS>`); MCP hosts need absolute paths because they
do not run in your shell. Equivalent: `<ABS-to-venv>/bin/python -m basak_nutrition_mcp`.

## Claude Desktop

Edit the config file (Settings → Developer → Edit Config; on macOS
`~/Library/Application Support/Claude/claude_desktop_config.json`) and add:

```json
{
  "mcpServers": {
    "basak-nutrition": {
      "command": "<ABS>/.venv/bin/basak-nutrition-mcp",
      "args": []
    }
  }
}
```
Restart Claude Desktop. The ten nutrition tools plus `search_foods` should appear in the tools menu.

## Claude Code

```bash
claude mcp add basak-nutrition -- <ABS>/.venv/bin/basak-nutrition-mcp
claude mcp list
```
Or commit a project-scoped `.mcp.json`:

```json
{
  "mcpServers": {
    "basak-nutrition": { "command": "<ABS>/.venv/bin/basak-nutrition-mcp", "args": [] }
  }
}
```

### Integration verification status (2026-12-01, on a pre-release commit)

| Client | Status | Evidence |
|---|---|---|
| MCP Python SDK client over stdio (CI + tests) | **Verified** | `tests/test_integration_stdio.py` launches the installed server as a subprocess |
| **Claude Code 2.1.333** | **Verified (isolated config)** | A real `claude -p` session loaded the server through `--mcp-config <file> --strict-mcp-config`: server status `connected`, 11 tools exposed, `calculate_bmr` returned 1617.5 and `check_allergens` returned `known_conflicts_found` with `unknown` / `insufficient_information` items intact, and the model relayed them faithfully. The `claude mcp add` command and a project-scoped `.mcp.json` were **not** exercised (they edit client configuration), but the JSON schema is the same `mcpServers` object used above. |
| **Claude Desktop** | **Unverified** | The app is installed on the development machine but its GUI cannot be driven by the test harness and its configuration file was deliberately not touched. The snippet above follows the documented format; please report any difference. |

## After publication (planned)
Once released to PyPI, `uvx basak-os-nutrition-mcp` would work without cloning. This does not work today.

## Troubleshooting
- *Server not appearing*: run `<ABS>/.venv/bin/basak-nutrition-mcp --version` in a terminal; if that fails the path is wrong.
- *stdout noise*: stdio MCP servers must not print to stdout; this server does not.
- *Python version*: `python3 --version` must be ≥ 3.11; older interpreters are refused by pip.
