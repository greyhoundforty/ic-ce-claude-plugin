"""Tests for .mcp.json MCP server configuration correctness."""

REQUIRED_CE_TOOLS = [
    "target",
    "resource_groups",
    "code-engine_apps",
    "code-engine_job",
    "code-engine_project_select",
    "code-engine_project_list",
    "code-engine_project_get",
    "code-engine_project_current",
    "code-engine_build_list",
    "code-engine_build_get",
    "code-engine_buildrun_logs",
    "code-engine_buildrun_list",
    "code-engine_buildrun_get",
]


def test_mcp_config_file_exists(plugin_root):
    assert (plugin_root / ".mcp.json").exists()


def test_mcp_config_has_mcp_servers(mcp_config):
    assert "mcpServers" in mcp_config


def test_mcp_config_has_ibmcloud_server(mcp_config):
    assert "ibmcloud" in mcp_config["mcpServers"]


def test_mcp_server_command(mcp_config):
    server = mcp_config["mcpServers"]["ibmcloud"]
    assert server.get("command") == "ibmcloud", "MCP server must use the ibmcloud CLI command"


def test_mcp_server_has_args(mcp_config):
    server = mcp_config["mcpServers"]["ibmcloud"]
    assert "args" in server
    assert isinstance(server["args"], list)
    assert len(server["args"]) > 0


def test_mcp_server_uses_stdio_transport(mcp_config):
    args = mcp_config["mcpServers"]["ibmcloud"]["args"]
    assert "--mcp-transport" in args
    transport_idx = args.index("--mcp-transport")
    assert args[transport_idx + 1] == "stdio"


def test_mcp_server_has_tools_flag(mcp_config):
    args = mcp_config["mcpServers"]["ibmcloud"]["args"]
    assert "--mcp-tools" in args


def test_mcp_server_includes_required_tools(mcp_config):
    args = mcp_config["mcpServers"]["ibmcloud"]["args"]
    tools_idx = args.index("--mcp-tools")
    tools_str = args[tools_idx + 1]
    tools = [t.strip() for t in tools_str.split(",")]

    missing = [t for t in REQUIRED_CE_TOOLS if t not in tools]
    assert not missing, f"MCP config is missing required tools: {missing}"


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
    assert "--with" in args
    idx = args.index("--with")
    assert args[idx + 1] == "mcp"
    assert "mcp_server/server.py" in args
