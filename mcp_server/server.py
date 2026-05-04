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


def app_revision_delete(name: str) -> str:
    """Delete a specific revision of a Code Engine application."""
    rc, stdout, stderr = _run_ce(["revision", "delete", "--name", name, "--force"])
    if rc != 0:
        raise ValueError(stderr.strip() or f"Revision '{name}' not found")
    return stdout.strip()


def app_delete(name: str) -> str:
    """Delete a Code Engine application and all its revisions."""
    rc, stdout, stderr = _run_ce(["application", "delete", "--name", name, "--force"])
    if rc != 0:
        raise ValueError(stderr.strip() or f"Application '{name}' not found")
    return stdout.strip()


if __name__ == "__main__":
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("ce-apps")
    mcp.tool()(app_list)
    mcp.tool()(app_get)
    mcp.tool()(app_revision_list)
    mcp.tool()(app_update)
    mcp.tool()(app_revision_delete)
    mcp.tool()(app_delete)
    mcp.run()
