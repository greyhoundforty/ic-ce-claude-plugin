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


# ---------------------------------------------------------------------------
# app_revision_delete
# ---------------------------------------------------------------------------

def test_app_revision_delete_happy_path():
    with patch("subprocess.run", return_value=make_result(stdout="Deleting application revision 'my-app-00003'...\nOK")) as mock_run:
        result = server.app_revision_delete(name="my-app-00003")
        cmd = mock_run.call_args[0][0]
        assert "revision" in cmd
        assert "delete" in cmd
        assert "--name" in cmd
        assert cmd[cmd.index("--name") + 1] == "my-app-00003"
        assert "--force" in cmd
        assert "OK" in result


def test_app_revision_delete_not_found():
    with patch("subprocess.run", return_value=make_result(returncode=1, stderr="Revision 'missing-00001' not found")):
        with pytest.raises(ValueError, match="not found"):
            server.app_revision_delete(name="missing-00001")


# ---------------------------------------------------------------------------
# app_delete
# ---------------------------------------------------------------------------

def test_app_delete_happy_path():
    with patch("subprocess.run", return_value=make_result(stdout="Deleting application 'my-app'...\nOK")) as mock_run:
        result = server.app_delete(name="my-app")
        cmd = mock_run.call_args[0][0]
        assert "application" in cmd
        assert "delete" in cmd
        assert "--name" in cmd
        assert cmd[cmd.index("--name") + 1] == "my-app"
        assert "--force" in cmd
        assert "OK" in result


def test_app_delete_not_found():
    with patch("subprocess.run", return_value=make_result(returncode=1, stderr="Application 'missing' not found")):
        with pytest.raises(ValueError, match="not found"):
            server.app_delete(name="missing")
