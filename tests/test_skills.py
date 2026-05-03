"""
Tests for skill structure, frontmatter correctness, and content completeness.

Each test that uses the `skill_name` fixture runs once per skill via
pytest parametrize (defined in conftest.py), so failures are reported
per skill rather than as one aggregated failure.
"""
import pytest

from conftest import EXPECTED_SKILLS


# ---------------------------------------------------------------------------
# File structure
# ---------------------------------------------------------------------------

def test_skill_directory_exists(plugin_root, skill_name):
    assert (plugin_root / "skills" / skill_name).is_dir()


def test_skill_file_exists(plugin_root, skill_name):
    assert (plugin_root / "skills" / skill_name / "SKILL.md").is_file()


def test_no_unexpected_skill_dirs(plugin_root):
    actual = {d.name for d in (plugin_root / "skills").iterdir() if d.is_dir()}
    unexpected = actual - set(EXPECTED_SKILLS)
    assert not unexpected, f"Unexpected skill directories found: {unexpected}"


# ---------------------------------------------------------------------------
# Frontmatter: required fields
# ---------------------------------------------------------------------------

def test_frontmatter_has_name(skill_frontmatters, skill_name):
    fm = skill_frontmatters[skill_name]
    assert "name" in fm, f"{skill_name}: missing 'name' in frontmatter"
    assert fm["name"], f"{skill_name}: 'name' is empty"


def test_frontmatter_name_matches_directory(skill_frontmatters, skill_name):
    """The frontmatter name must match the skill's directory name."""
    fm = skill_frontmatters[skill_name]
    assert fm.get("name") == skill_name, (
        f"{skill_name}: frontmatter name '{fm.get('name')}' does not match directory"
    )


def test_frontmatter_has_description(skill_frontmatters, skill_name):
    fm = skill_frontmatters[skill_name]
    assert "description" in fm, f"{skill_name}: missing 'description' in frontmatter"
    assert fm["description"], f"{skill_name}: 'description' is empty"


def test_frontmatter_description_length(skill_frontmatters, skill_name):
    """Descriptions that are too short won't give the model enough signal to trigger correctly."""
    desc = skill_frontmatters[skill_name].get("description", "")
    assert len(desc) >= 80, (
        f"{skill_name}: description is too short ({len(desc)} chars); "
        "aim for at least 80 chars to give the model enough trigger signal"
    )


def test_frontmatter_description_mentions_ibm_or_ce(skill_frontmatters, skill_name):
    """Every skill description should anchor to IBM Cloud or Code Engine to avoid
    triggering on generic questions."""
    desc = skill_frontmatters[skill_name].get("description", "").lower()
    assert "ibm" in desc or "code engine" in desc, (
        f"{skill_name}: description does not mention 'IBM' or 'Code Engine'; "
        "add domain anchoring to prevent false triggers on generic questions"
    )


def test_frontmatter_description_has_triggers(skill_frontmatters, skill_name):
    """Descriptions should include explicit trigger keywords ('Triggers on:')."""
    desc = skill_frontmatters[skill_name].get("description", "")
    assert "Triggers on:" in desc or "triggers on:" in desc, (
        f"{skill_name}: description should include 'Triggers on:' keyword list"
    )


def test_frontmatter_no_unexpected_fields(skill_frontmatters, skill_name):
    """Catch typos in frontmatter keys — only name and description are supported."""
    fm = skill_frontmatters[skill_name]
    known_fields = {"name", "description", "_extra_keys"}
    unexpected = (fm.get("_extra_keys") or set()) - {"name", "description"}
    assert not unexpected, f"{skill_name}: unexpected frontmatter fields: {unexpected}"


# ---------------------------------------------------------------------------
# Body content completeness
# ---------------------------------------------------------------------------

def test_body_has_prerequisites_section(skill_bodies, skill_name):
    body = skill_bodies[skill_name]
    assert "## Prerequisites" in body, (
        f"{skill_name}: missing '## Prerequisites' section — "
        "every skill must remind users to login and select a project"
    )


def test_body_prerequisites_includes_project_select(skill_bodies, skill_name):
    body = skill_bodies[skill_name]
    assert "project select" in body, (
        f"{skill_name}: Prerequisites section should include 'ibmcloud ce project select'"
    )


def test_body_has_failure_patterns_section(skill_bodies, skill_name):
    body = skill_bodies[skill_name]
    assert "## Common failure patterns" in body or "## Common Failure Patterns" in body, (
        f"{skill_name}: missing 'Common failure patterns' section"
    )


def test_body_has_iam_section_or_mention(skill_bodies, skill_name):
    """IAM is a common pain point — every skill should surface it somewhere."""
    body = skill_bodies[skill_name]
    assert "IAM" in body, (
        f"{skill_name}: no IAM mention found; add IAM requirements or note relevant roles"
    )


def test_body_has_cli_examples(skill_bodies, skill_name):
    """Skills should contain real ibmcloud CLI examples, not just prose."""
    body = skill_bodies[skill_name]
    assert "ibmcloud ce" in body, (
        f"{skill_name}: no 'ibmcloud ce' command examples found in body"
    )


def test_body_not_a_stub(skill_bodies, skill_name):
    """Catch Phase 1/2 stubs that were never filled in."""
    body = skill_bodies[skill_name]
    assert "Skill status:" not in body, (
        f"{skill_name}: body still contains a stub placeholder"
    )


def test_body_minimum_length(skill_bodies, skill_name):
    """A meaningful skill body should be at least 1000 characters."""
    body = skill_bodies[skill_name]
    assert len(body) >= 1000, (
        f"{skill_name}: body is only {len(body)} chars — likely incomplete"
    )
