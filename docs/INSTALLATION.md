# Installation and MCP client configuration

The server is **not yet published on PyPI**. Install from a clone of the repository. Requires Python ≥ 3.10.

```bash
git clone https://github.com/basakkiyici/basak-os-nutrition-mcp.git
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

> Verification status: the commands above follow the documented client configuration formats, but this release was
> verified end-to-end only with the MCP Python SDK client over stdio (see the integration tests). Claude Desktop and
> Claude Code were not available in the development environment, so please report any difference you observe.

## After publication (planned)
Once released to PyPI, `uvx basak-os-nutrition-mcp` would work without cloning. This does not work today.

## Troubleshooting
- *Server not appearing*: run `<ABS>/.venv/bin/basak-nutrition-mcp --version` in a terminal; if that fails the path is wrong.
- *stdout noise*: stdio MCP servers must not print to stdout; this server does not.
- *Python version*: `python3 --version` must be ≥ 3.10.
