"""
Shared fixtures for plugin validation tests.

All tests resolve paths relative to the plugin root (one level above tests/).
"""
import json
import re
from pathlib import Path

import pytest


PLUGIN_ROOT = Path(__file__).parent.parent

EXPECTED_SKILLS = [
    "code-engine-apps",
    "code-engine-builds",
    "code-engine-datastores",
    "code-engine-event-subscriptions",
    "code-engine-jobs",
    "code-engine-networking",
    "code-engine-observability",
    "code-engine-projects",
    "code-engine-secrets-configmaps",
    "code-engine-service-bindings",
]


def _parse_frontmatter(content):
    """
    Parse SKILL.md frontmatter without a strict YAML parser.

    Description values contain 'Triggers on: ...' which has bare colons that
    violate strict YAML unless the value is quoted. Rather than require every
    author to remember quoting rules, we extract name/description with regex so
    tests remain robust regardless of quoting style.

    Returns a dict with at least 'name' and 'description' keys if present.
    """
    parts = content.split("---\n", 2)
    if len(parts) < 3:
        return {}

    fm_text = parts[1]
    result = {}

    name_match = re.search(r'^name:\s*(.+)$', fm_text, re.MULTILINE)
    if name_match:
        result["name"] = name_match.group(1).strip().strip('"').strip("'")

    # Description may be quoted ("..." or '...') or bare; capture the full line
    desc_match = re.search(r'^description:\s*(.+)$', fm_text, re.MULTILINE)
    if desc_match:
        result["description"] = desc_match.group(1).strip().strip('"').strip("'")

    # Capture any other top-level keys for the unexpected-fields test
    for line in fm_text.splitlines():
        m = re.match(r'^(\w[\w-]*):\s*', line)
        if m:
            key = m.group(1)
            if key not in result:
                result.setdefault("_extra_keys", set()).add(key)

    return result


@pytest.fixture(scope="session")
def plugin_root():
    return PLUGIN_ROOT


@pytest.fixture(scope="session")
def plugin_manifest(plugin_root):
    manifest_path = plugin_root / ".claude-plugin" / "plugin.json"
    return json.loads(manifest_path.read_text())


@pytest.fixture(scope="session")
def mcp_config(plugin_root):
    mcp_path = plugin_root / ".mcp.json"
    return json.loads(mcp_path.read_text())


@pytest.fixture(scope="session", params=EXPECTED_SKILLS)
def skill_name(request):
    return request.param


@pytest.fixture(scope="session")
def skill_frontmatters(plugin_root):
    """
    Returns a dict of skill_name -> parsed frontmatter for all expected skills.
    Fails fast if any SKILL.md is missing or has no recognisable frontmatter.
    """
    results = {}
    for skill in EXPECTED_SKILLS:
        skill_file = plugin_root / "skills" / skill / "SKILL.md"
        content = skill_file.read_text()
        parts = content.split("---\n", 2)
        assert len(parts) >= 3, f"{skill}/SKILL.md: could not split YAML frontmatter"
        results[skill] = _parse_frontmatter(content)
    return results


@pytest.fixture(scope="session")
def skill_bodies(plugin_root):
    """Returns a dict of skill_name -> body text (everything after frontmatter)."""
    results = {}
    for skill in EXPECTED_SKILLS:
        skill_file = plugin_root / "skills" / skill / "SKILL.md"
        content = skill_file.read_text()
        parts = content.split("---\n", 2)
        results[skill] = parts[2] if len(parts) >= 3 else ""
    return results
