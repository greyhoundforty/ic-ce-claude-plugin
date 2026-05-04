# Design: Custom MCP Server for Code Engine App Visibility

**Date:** 2026-05-04  
**Status:** Approved  

## Problem

The IBM Cloud CLI's built-in MCP transport (`ibmcloud --mcp-transport stdio`) does not expose app-level subcommands (`application list`, `application get`, `revision list`, `application update`). Querying app status requires falling back to raw CLI calls via Bash. This design adds a custom MCP server that fills that gap, surfacing app tools alongside the existing `ibmcloud` MCP server.

## Approach

A thin Python MCP server (`mcp_server/server.py`) using the official `mcp` SDK. Each tool wraps an `ibmcloud ce application` CLI subcommand via `subprocess.run`, parses JSON output, and returns structured results. Runtime is managed by `uv run` — no venv activation or install step required. Targets Python ≥ 3.11.

## File Layout

```
mcp_server/
├── pyproject.toml     # uv project: name, python version, mcp dependency
└── server.py          # all 4 tools (~150 lines)
tests/
└── test_mcp_server.py # new pytest file alongside existing test files
docs/
└── superpowers/specs/
    └── 2026-05-04-app-mcp-server-design.md
```

## MCP Configuration

`.mcp.json` gains a second server entry `ce-apps` alongside the existing `ibmcloud` entry:

```json
{
  "mcpServers": {
    "ibmcloud": {
      "command": "ibmcloud",
      "args": ["--mcp-transport", "stdio", "--mcp-tools", "..."]
    },
    "ce-apps": {
      "command": "uv",
      "args": ["run", "--project", "mcp_server", "python", "mcp_server/server.py"]
    }
  }
}
```

Tools surface as `mcp__ce-apps__app_list`, `mcp__ce-apps__app_get`, etc. The existing `ibmcloud` server entry is unchanged.

## Tools

All tools assume the CE project is already selected (same assumption as the existing `ibmcloud` MCP server).

### `app_list`
- **Params:** none
- **Runs:** `ibmcloud ce application list --output json`
- **Returns:** parsed JSON list of all apps in the current project; empty list if no apps found

### `app_get`
- **Params:** `name` (required)
- **Runs:** `ibmcloud ce application get --name <name> --output json`
- **Returns:** parsed JSON for a single app (status, URL, active revision, scaling config)

### `app_revision_list`
- **Params:** `application` (required)
- **Runs:** `ibmcloud ce revision list --application <name> --output json`
- **Returns:** parsed JSON list of revisions, newest first

### `app_update`
- **Params:** `name` (required); at least one of the following optional params must be set:

| Param | CLI flag | Type | Notes |
|---|---|---|---|
| `image` | `--image` | string | New container image reference |
| `cpu` | `--cpu` | string | e.g. `"0.25"`, `"1"` |
| `memory` | `--memory` | string | e.g. `"0.5G"`, `"4G"` |
| `min_scale` | `--min-scale` | integer | Minimum running instances |
| `max_scale` | `--max-scale` | integer | Maximum running instances |
| `env` | `--env` | list[string] | `KEY=VALUE` pairs; one `--env` flag per item |
| `wait` | `--wait` | bool | Block until new revision is Ready (default: false) |

- **Returns:** raw stdout confirmation string (CE CLI does not support `--output json` for updates)
- **Error:** returns `McpError` if only `name` is provided with no other params

## Error Handling

- Non-zero subprocess exit → `McpError` with stderr as the message
- `app_list` returning empty/no-apps stdout → valid empty list, not an error
- `app_update` stdout is plain text (not JSON) → returned as-is
- JSON parse failure on other commands → raw stdout returned with a warning prefix
- No retry logic or token refresh — auth state inherited from the active CLI session

## Testing

File: `tests/test_mcp_server.py`. All tests mock `subprocess.run` — no IBM Cloud auth required.

| Test | What it covers |
|---|---|
| `test_app_list_happy_path` | Parses JSON app list correctly |
| `test_app_list_empty_project` | Returns `[]` when no apps found |
| `test_app_list_cli_error` | Raises `McpError` on non-zero exit |
| `test_app_get_happy_path` | Returns single app JSON |
| `test_app_get_not_found` | Raises `McpError` with stderr |
| `test_app_revision_list_happy_path` | Returns revision list JSON |
| `test_app_revision_list_no_revisions` | Returns `[]` |
| `test_app_update_image` | Builds correct CLI args for image update |
| `test_app_update_multiple_params` | Combines cpu + memory + min_scale correctly |
| `test_app_update_no_params` | Raises `McpError` when no update params given |
| `test_mcp_config_has_ce_apps_server` | `.mcp.json` has `ce-apps` entry with `uv run` command |

`tests/requirements.txt` is unchanged — `mcp` is a runtime dependency only.

## mise task addition

```toml
[tasks.serve]
description = "Run the custom CE apps MCP server locally for testing"
run = "uv run --project mcp_server python mcp_server/server.py"
```
