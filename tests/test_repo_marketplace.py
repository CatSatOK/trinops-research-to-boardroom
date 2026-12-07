"""The marketplace lists exactly the plugins in plugins/, and each plugin's own manifest agrees with it.

A plugin missing from the marketplace can't be installed; one listed but missing breaks every install; a
version or description that differs between the two files shows the user two stories. These tests read the
files as Claude Code does: the marketplace at .claude-plugin/marketplace.json, each plugin's manifest at
plugins/<name>/.claude-plugin/plugin.json, and each skill's SKILL.md front matter.
"""
import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MARKETPLACE = REPO / ".claude-plugin" / "marketplace.json"
HOME = "https://github.com/CatSatOK/trinops-research-to-boardroom"
VERSION = re.compile(r"^\d+\.\d+\.\d+$")
# Plugin names are permanent once published: a rename breaks every existing install.
NAME = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def plugin_folders():
    return sorted(p.parent.parent for p in (REPO / "plugins").glob("*/.claude-plugin/plugin.json"))


def entries():
    return load(MARKETPLACE)["plugins"]


def front_matter(skill_md):
    text = skill_md.read_text(encoding="utf-8")
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert match, f"{skill_md.relative_to(REPO)} has no front matter"
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields


def test_the_marketplace_is_trinops():
    market = load(MARKETPLACE)
    assert market["name"] == "trinops"
    assert market["owner"]["name"] == "Trinops"
    assert market["owner"]["url"] == "https://trinops.io"
    assert market["metadata"]["description"].strip()
    # Only the fields Claude Code reads there: `claude plugin validate` warns of any other, which it ignores.
    assert set(market["metadata"]) <= {"description", "version", "pluginRoot"}, "metadata has a field Claude Code ignores"


def test_the_marketplace_lists_exactly_the_plugins_there_are():
    listed = [entry["name"] for entry in entries()]
    assert len(listed) == len(set(listed)), "a plugin is listed twice"
    assert sorted(listed) == [folder.name for folder in plugin_folders()]


def test_every_folder_under_plugins_is_a_plugin():
    folders = sorted(p for p in (REPO / "plugins").iterdir() if p.is_dir())
    assert folders == plugin_folders(), "a folder under plugins/ has no .claude-plugin/plugin.json"


@pytest.mark.parametrize("entry", entries(), ids=lambda e: e["name"])
def test_each_entry_points_at_its_own_folder(entry):
    assert NAME.match(entry["name"])
    assert entry["source"] == f"./plugins/{entry['name']}"
    assert (REPO / entry["source"]).is_dir()


@pytest.mark.parametrize("entry", entries(), ids=lambda e: e["name"])
def test_each_manifest_agrees_with_the_marketplace(entry):
    manifest = load(REPO / "plugins" / entry["name"] / ".claude-plugin" / "plugin.json")
    assert manifest["name"] == entry["name"]
    assert VERSION.match(manifest["version"])
    assert manifest["version"] == entry["version"]
    assert manifest["description"] == entry["description"]
    assert manifest["author"] == {"name": "Trinops", "url": "https://trinops.io"}
    assert manifest["homepage"] == HOME
    assert manifest["repository"] == HOME
    assert manifest["license"] == "MIT"


def test_every_plugin_has_the_same_version():
    assert len({entry["version"] for entry in entries()}) == 1


@pytest.mark.parametrize("folder", plugin_folders(), ids=lambda p: p.name)
def test_each_plugin_has_the_standard_layout(folder):
    for part in ("README.md", "skills", "tests", "examples"):
        assert (folder / part).exists(), f"{folder.name} has no {part}"
    skills = sorted((folder / "skills").glob("*/SKILL.md"))
    assert skills, f"{folder.name} has no skill"
    tests = list((folder / "tests").glob("test_*.py"))
    assert tests, f"{folder.name} has no tests"


@pytest.mark.parametrize("skill_md", sorted((REPO / "plugins").glob("*/skills/*/SKILL.md")),
                         ids=lambda p: f"{p.parents[2].name}:{p.parent.name}")
def test_each_skill_is_named_for_its_folder_and_says_when_to_use_it(skill_md):
    fields = front_matter(skill_md)
    assert fields.get("name") == skill_md.parent.name
    assert len(fields.get("description", "")) >= 40


def test_no_test_file_name_is_used_twice():
    names = [p.name for p in REPO.rglob("test_*.py") if ".git" not in p.parts]
    assert len(names) == len(set(names)), sorted(n for n in names if names.count(n) > 1)


def test_the_licence_is_mit():
    licence = (REPO / "LICENSE").read_text(encoding="utf-8")
    assert licence.startswith("MIT License") and "Trinops" in licence


def test_the_marketplace_offers_the_red_team_only():
    # The other tools are not in this repository: the gallery shows what they make, and they are set up for a
    # client by Trinops, so nothing here may offer to install them.
    assert [entry["name"] for entry in entries()] == ["red-team"]
