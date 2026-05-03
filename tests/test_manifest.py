"""Tests for .claude-plugin/plugin.json manifest correctness."""


def test_manifest_file_exists(plugin_root):
    assert (plugin_root / ".claude-plugin" / "plugin.json").exists()


def test_manifest_has_name(plugin_manifest):
    assert "name" in plugin_manifest
    assert plugin_manifest["name"], "name must not be empty"


def test_manifest_name_value(plugin_manifest):
    assert plugin_manifest["name"] == "ibmcloud-code-engine"


def test_manifest_has_version(plugin_manifest):
    assert "version" in plugin_manifest
    assert plugin_manifest["version"], "version must not be empty"


def test_manifest_version_format(plugin_manifest):
    # Expect semver-style: MAJOR.MINOR.PATCH
    parts = plugin_manifest["version"].split(".")
    assert len(parts) == 3, "version should be in MAJOR.MINOR.PATCH format"
    assert all(p.isdigit() for p in parts), "all version parts must be numeric"


def test_manifest_has_description(plugin_manifest):
    assert "description" in plugin_manifest
    assert len(plugin_manifest["description"]) > 20, "description is too short"


def test_manifest_no_extra_files_in_plugin_dir(plugin_root):
    """Only plugin.json should live inside .claude-plugin/."""
    plugin_dir = plugin_root / ".claude-plugin"
    files = list(plugin_dir.iterdir())
    assert len(files) == 1, f".claude-plugin/ should only contain plugin.json, found: {files}"
    assert files[0].name == "plugin.json"
