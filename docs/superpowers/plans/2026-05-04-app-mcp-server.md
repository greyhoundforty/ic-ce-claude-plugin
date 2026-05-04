# CE Apps MCP Server Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a custom Python MCP server (`mcp_server/`) that exposes `app_list`, `app_get`, `app_revision_list`, and `app_update` tools wrapping the `ibmcloud ce` CLI, wired into `.mcp.json` alongside the existing `ibmcloud` server.

**Architecture:** Pure functions in `mcp_server/server.py` call `ibmcloud ce` via `subprocess.run` and parse JSON output. FastMCP tool registration lives in the `__main__` guard so the module imports cleanly during tests without needing the `mcp` package. `uv run` manages the runtime dependency.

**Tech Stack:** Python ≥ 3.11, `mcp` SDK (FastMCP), `subprocess`, `pytest`, `uv`

---

## File Map

| Action | Path | Responsibility |
|---|---|---|
| Create | `mcp_server/pyproject.toml` | uv project config + `mcp` dependency |
| Create | `mcp_server/server.py` | `_run_ce` helper + 4 pure tool functions + FastMCP registration in `__main__` |
| Create | `tests/test_mcp_server.py` | 10 unit tests mocking `subprocess.run` |
| Modify | `tests/test_mcp_config.py` | Add 3 tests asserting `ce-apps` server entry in `.mcp.json` |
| Modify | `.mcp.json` | Add `ce-apps` server entry with `uv run` command |
| Modify | `mise.toml` | Add `serve` task |

---

## Task 1: Create `mcp_server/pyproject.toml`

**Files:**
- Create: `mcp_server/pyproject.toml`

- [ ] **Step 1: Create the file**

```toml
[project]
name = "ce-apps-mcp-server"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = ["mcp>=1.0"]
```

- [ ] **Step 2: Verify uv can resolve the dependency**

```bash
cd mcp_server && uv sync
```

Expected: uv creates a lockfile and resolves `mcp>=1.0` without errors. A `.venv/` and `uv.lock` will appear — these are managed by uv automatically.

- [ ] **Step 3: Add uv artifacts to .gitignore**

Open `.gitignore` and confirm (or add) these lines:

```
mcp_server/.venv/
mcp_server/uv.lock
```

- [ ] **Step 4: Commit**

```bash
git add mcp_server/pyproject.toml .gitignore
git commit -m "feat: add mcp_server project with mcp dependency"
```

---

## Task 2: Write failing tests and skeleton server

**Files:**
- Create: `tests/test_mcp_server.py`
- Create: `mcp_server/server.py` (skeleton — functions raise `NotImplementedError`)

- [ ] **Step 1: Create `tests/test_mcp_server.py`**

```python
"""Unit tests for the ce-apps MCP server tool functions.

subprocess.run is mocked throughout — no IBM Cloud auth required.
"""
import json
import subprocess
import sys
import os
from unittest.mock import patch, MagicMock
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "mcp_server"))
import server


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_result(returncode=0, stdout="", stderr=""):
    m = MagicMock(spec=subprocess.CompletedProcess)
    m.returncode = returncode
    m.stdout = stdout
    m.stderr = stderr
    return m


APP_LIST_JSON = json.dumps({
    "metadata": {"resourceVersion": "123"},
    "items": [{"metadata": {"name": "my-app"}}],
})

APP_DETAIL_JSON = json.dumps({
    "metadata": {"name": "my-app"},
    "status": {
        "url": "https://my-app.example.us-south.codeengine.appdomain.cloud",
        "latestReadyRevisionName": "my-app-00002",
    },
})

REVISION_LIST_JSON = json.dumps({
    "items": [
        {"metadata": {"name": "my-app-00002"}},
        {"metadata": {"name": "my-app-00001"}},
    ]
})


# ---------------------------------------------------------------------------
# app_list
# ---------------------------------------------------------------------------

def test_app_list_happy_path():
    with patch("subprocess.run", return_value=make_result(stdout=APP_LIST_JSON)) as mock_run:
        result = server.app_list()
        assert "my-app" in result
        mock_run.assert_called_once_with(
            ["ibmcloud", "ce", "application", "list", "--output", "json"],
            capture_output=True,
            text=True,
        )


def test_app_list_empty_project():
    with patch("subprocess.run", return_value=make_result(stdout="No applications found.")):
        result = server.app_list()
        assert result == "[]"


def test_app_list_cli_error():
    with patch("subprocess.run", return_value=make_result(returncode=1, stderr="No project selected")):
        with pytest.raises(ValueError, match="No project selected"):
            server.app_list()


# ---------------------------------------------------------------------------
# app_get
# ---------------------------------------------------------------------------

def test_app_get_happy_path():
    with patch("subprocess.run", return_value=make_result(stdout=APP_DETAIL_JSON)) as mock_run:
        result = server.app_get(name="my-app")
        assert "my-app" in result
        mock_run.assert_called_once_with(
            ["ibmcloud", "ce", "application", "get", "--name", "my-app", "--output", "json"],
            capture_output=True,
            text=True,
        )


def test_app_get_not_found():
    with patch("subprocess.run", return_value=make_result(returncode=1, stderr="Application 'missing' not found")):
        with pytest.raises(ValueError, match="not found"):
            server.app_get(name="missing")


# ---------------------------------------------------------------------------
# app_revision_list
# ---------------------------------------------------------------------------

def test_app_revision_list_happy_path():
    with patch("subprocess.run", return_value=make_result(stdout=REVISION_LIST_JSON)) as mock_run:
        result = server.app_revision_list(application="my-app")
        assert "my-app-00002" in result
        mock_run.assert_called_once_with(
            ["ibmcloud", "ce", "revision", "list", "--application", "my-app", "--output", "json"],
            capture_output=True,
            text=True,
        )


def test_app_revision_list_no_revisions():
    with patch("subprocess.run", return_value=make_result(stdout="No revisions found.")):
        result = server.app_revision_list(application="my-app")
        assert result == "[]"


# ---------------------------------------------------------------------------
# app_update
# ---------------------------------------------------------------------------

def test_app_update_image():
    with patch("subprocess.run", return_value=make_result(stdout="Updating application 'my-app'...\nOK")) as mock_run:
        result = server.app_update(name="my-app", image="icr.io/ns/img:v2")
        cmd = mock_run.call_args[0][0]
        assert "--name" in cmd
        assert "my-app" in cmd
        assert "--image" in cmd
        idx = cmd.index("--image")
        assert cmd[idx + 1] == "icr.io/ns/img:v2"
        assert "OK" in result


def test_app_update_multiple_params():
    with patch("subprocess.run", return_value=make_result(stdout="OK")) as mock_run:
        server.app_update(name="my-app", cpu="0.5", memory="2G", min_scale=1)
        cmd = mock_run.call_args[0][0]
        assert "--cpu" in cmd
        assert cmd[cmd.index("--cpu") + 1] == "0.5"
        assert "--memory" in cmd
        assert cmd[cmd.index("--memory") + 1] == "2G"
        assert "--min-scale" in cmd
        assert cmd[cmd.index("--min-scale") + 1] == "1"


def test_app_update_no_params():
    with pytest.raises(ValueError, match="At least one update parameter"):
        server.app_update(name="my-app")
```

- [ ] **Step 2: Create skeleton `mcp_server/server.py`**

```python
import json
import subprocess


def _run_ce(args: list[str]) -> tuple[int, str, str]:
    result = subprocess.run(
        ["ibmcloud", "ce"] + args,
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout, result.stderr


def app_list() -> str:
    raise NotImplementedError


def app_get(name: str) -> str:
    raise NotImplementedError


def app_revision_list(application: str) -> str:
    raise NotImplementedError


def app_update(
    name: str,
    image: str | None = None,
    cpu: str | None = None,
    memory: str | None = None,
    min_scale: int | None = None,
    max_scale: int | None = None,
    env: list[str] | None = None,
    wait: bool = False,
) -> str:
    raise NotImplementedError


if __name__ == "__main__":
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("ce-apps")
    mcp.tool()(app_list)
    mcp.tool()(app_get)
    mcp.tool()(app_revision_list)
    mcp.tool()(app_update)
    mcp.run()
```

- [ ] **Step 3: Run tests and confirm they all fail**

```bash
cd /Users/ryan/claude-projects/ic-ce-claude-plugin/tests
pip install -r requirements.txt -q
pytest test_mcp_server.py -v
```

Expected: 10 tests collected, all FAILED with `NotImplementedError`.

- [ ] **Step 4: Commit the failing tests and skeleton**

```bash
git add tests/test_mcp_server.py mcp_server/server.py
git commit -m "test: add failing tests for ce-apps MCP server tools"
```

---

## Task 3: Implement all four tool functions

**Files:**
- Modify: `mcp_server/server.py` (replace `NotImplementedError` stubs with real implementations)

- [ ] **Step 1: Replace `mcp_server/server.py` with the full implementation**

```python
import json
import subprocess


def _run_ce(args: list[str]) -> tuple[int, str, str]:
    result = subprocess.run(
        ["ibmcloud", "ce"] + args,
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout, result.stderr


def app_list() -> str:
    """List all applications in the current Code Engine project."""
    rc, stdout, stderr = _run_ce(["application", "list", "--output", "json"])
    if rc != 0:
        raise ValueError(stderr.strip() or "ibmcloud command failed")
    stdout = stdout.strip()
    if not stdout or "No applications" in stdout:
        return "[]"
    return stdout


def app_get(name: str) -> str:
    """Get details for a single Code Engine application."""
    rc, stdout, stderr = _run_ce(
        ["application", "get", "--name", name, "--output", "json"]
    )
    if rc != 0:
        raise ValueError(stderr.strip() or f"Application '{name}' not found")
    return stdout.strip()


def app_revision_list(application: str) -> str:
    """List all revisions for a Code Engine application, newest first."""
    rc, stdout, stderr = _run_ce(
        ["revision", "list", "--application", application, "--output", "json"]
    )
    if rc != 0:
        raise ValueError(stderr.strip() or "ibmcloud command failed")
    stdout = stdout.strip()
    if not stdout or "No revisions" in stdout:
        return "[]"
    return stdout


def app_update(
    name: str,
    image: str | None = None,
    cpu: str | None = None,
    memory: str | None = None,
    min_scale: int | None = None,
    max_scale: int | None = None,
    env: list[str] | None = None,
    wait: bool = False,
) -> str:
    """Update a Code Engine application. At least one optional param must be set."""
    has_update = any([image, cpu, memory, min_scale is not None, max_scale is not None, bool(env)])
    if not has_update:
        raise ValueError("At least one update parameter must be provided besides 'name'")

    cmd = ["application", "update", "--name", name]
    if image:
        cmd += ["--image", image]
    if cpu:
        cmd += ["--cpu", cpu]
    if memory:
        cmd += ["--memory", memory]
    if min_scale is not None:
        cmd += ["--min-scale", str(min_scale)]
    if max_scale is not None:
        cmd += ["--max-scale", str(max_scale)]
    if env:
        for kv in env:
            cmd += ["--env", kv]
    if wait:
        cmd.append("--wait")

    rc, stdout, stderr = _run_ce(cmd)
    if rc != 0:
        raise ValueError(stderr.strip() or "application update failed")
    return stdout.strip()


if __name__ == "__main__":
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("ce-apps")
    mcp.tool()(app_list)
    mcp.tool()(app_get)
    mcp.tool()(app_revision_list)
    mcp.tool()(app_update)
    mcp.run()
```

- [ ] **Step 2: Run the tests and confirm they all pass**

```bash
cd /Users/ryan/claude-projects/ic-ce-claude-plugin/tests
pytest test_mcp_server.py -v
```

Expected output (10 passed):
```
test_mcp_server.py::test_app_list_happy_path PASSED
test_mcp_server.py::test_app_list_empty_project PASSED
test_mcp_server.py::test_app_list_cli_error PASSED
test_mcp_server.py::test_app_get_happy_path PASSED
test_mcp_server.py::test_app_get_not_found PASSED
test_mcp_server.py::test_app_revision_list_happy_path PASSED
test_mcp_server.py::test_app_revision_list_no_revisions PASSED
test_mcp_server.py::test_app_update_image PASSED
test_mcp_server.py::test_app_update_multiple_params PASSED
test_mcp_server.py::test_app_update_no_params PASSED
```

- [ ] **Step 3: Commit**

```bash
git add mcp_server/server.py
git commit -m "feat: implement ce-apps MCP server tool functions"
```

---

## Task 4: Update `.mcp.json`, `test_mcp_config.py`, and `mise.toml`

**Files:**
- Modify: `.mcp.json`
- Modify: `tests/test_mcp_config.py`
- Modify: `mise.toml`

- [ ] **Step 1: Write 3 failing tests for the `ce-apps` server entry**

Append to the bottom of `tests/test_mcp_config.py`:

```python


def test_mcp_config_has_ce_apps_server(mcp_config):
    assert "ce-apps" in mcp_config["mcpServers"], \
        "ce-apps MCP server entry missing from .mcp.json"


def test_ce_apps_server_command(mcp_config):
    server = mcp_config["mcpServers"]["ce-apps"]
    assert server.get("command") == "uv", \
        "ce-apps server must use 'uv' as the command"


def test_ce_apps_server_args(mcp_config):
    args = mcp_config["mcpServers"]["ce-apps"]["args"]
    assert "run" in args
    assert "--project" in args
    idx = args.index("--project")
    assert args[idx + 1] == "mcp_server"
```

- [ ] **Step 2: Run new tests to confirm they fail**

```bash
cd /Users/ryan/claude-projects/ic-ce-claude-plugin/tests
pytest test_mcp_config.py::test_mcp_config_has_ce_apps_server \
       test_mcp_config.py::test_ce_apps_server_command \
       test_mcp_config.py::test_ce_apps_server_args -v
```

Expected: 3 FAILED (`KeyError: 'ce-apps'`).

- [ ] **Step 3: Update `.mcp.json` to add the `ce-apps` server**

Replace the contents of `.mcp.json` with:

```json
{
  "mcpServers": {
    "ibmcloud": {
      "command": "ibmcloud",
      "args": [
        "--mcp-transport",
        "stdio",
        "--mcp-tools",
        "target,resource_groups,code-engine_apps,code-engine_job,code-engine_project_select,code-engine_project_list,code-engine_project_get,code-engine_project_current,code-engine_build_list,code-engine_build_get,code-engine_buildrun_logs,code-engine_buildrun_list,code-engine_buildrun_get"
      ]
    },
    "ce-apps": {
      "command": "uv",
      "args": [
        "run",
        "--project",
        "mcp_server",
        "python",
        "mcp_server/server.py"
      ]
    }
  }
}
```

- [ ] **Step 4: Add `serve` task to `mise.toml`**

Append to `mise.toml`:

```toml

[tasks.serve]
description = "Run the custom CE apps MCP server locally for manual testing"
run = "uv run --project mcp_server python mcp_server/server.py"
```

- [ ] **Step 5: Run the 3 new config tests and confirm they pass**

```bash
cd /Users/ryan/claude-projects/ic-ce-claude-plugin/tests
pytest test_mcp_config.py::test_mcp_config_has_ce_apps_server \
       test_mcp_config.py::test_ce_apps_server_command \
       test_mcp_config.py::test_ce_apps_server_args -v
```

Expected: 3 PASSED.

- [ ] **Step 6: Commit**

```bash
git add .mcp.json tests/test_mcp_config.py mise.toml
git commit -m "feat: wire ce-apps MCP server into .mcp.json and add serve task"
```

---

## Task 5: Full test suite green

**Files:** None changed — verification only.

- [ ] **Step 1: Run the complete test suite**

```bash
cd /Users/ryan/claude-projects/ic-ce-claude-plugin/tests
pytest -v
```

Expected: all tests pass. The suite currently has 144 tests (manifest, MCP config, skills) plus the 13 new ones (10 server + 3 config). Total: 157 passed, 0 failed.

- [ ] **Step 2: Verify the server starts without error**

```bash
cd /Users/ryan/claude-projects/ic-ce-claude-plugin
echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"test","version":"0"}}}' \
  | uv run --project mcp_server python mcp_server/server.py
```

Expected: server responds with a JSON-RPC initialize response (contains `"serverInfo"`) and then waits. Press `Ctrl+C` to exit.

- [ ] **Step 3: Reload the plugin in your Claude session**

Inside your active Claude Code session (launched with `claude --plugin-dir ./ibmcloud-code-engine` or equivalent):

```
/reload-plugins
```

Then verify the new tools are visible:

```
What tools are available from the ce-apps MCP server?
```

Expected: Claude lists `app_list`, `app_get`, `app_revision_list`, `app_update`.
