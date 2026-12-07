"""Tests that the red team's words hold together: SKILL.md, the reviewers and the README match the scripts, and
follow the repository's style (no dashes used as dashes, no emojis)."""
import json
import re
import sys
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parents[1]
SKILL = PLUGIN / "skills" / "review" / "SKILL.md"
sys.path.insert(0, str(PLUGIN / "scripts"))

import redteam_check  # noqa: E402
import redteam_plan  # noqa: E402

WORDS = sorted([SKILL, *(PLUGIN / "reviewers").glob("*.md"), *PLUGIN.glob("*.md"),
                *(PLUGIN / "examples").glob("*.md")])


def skill_text():
    return SKILL.read_text(encoding="utf-8")


def test_the_skill_is_named_for_its_action_and_says_when_to_use_it():
    meta = redteam_plan.front_matter(skill_text())
    assert meta["name"] == "review"
    assert "Use when" in meta["description"] and "never edited" in meta["description"]


def test_every_script_the_skill_runs_exists_and_every_script_is_run():
    named = set(re.findall(r"scripts/(redteam_\w+\.py)", skill_text()))
    present = {p.name for p in (PLUGIN / "scripts").glob("redteam_*.py")}
    assert named <= present, named - present
    assert present - named <= {"redteam_sums.py"}, "a script the skill never runs"


def test_the_commands_go_through_the_plugin_s_folder():
    commands = [line for line in skill_text().splitlines() if line.startswith("python3 ")]
    assert len(commands) == 5
    assert all('"${CLAUDE_PLUGIN_ROOT}/scripts/' in line for line in commands)
    assert "python3" in skill_text() and "Windows" in skill_text()


def test_the_example_points_follow_the_rules_the_scripts_check():
    block = re.search(r"```json\n(.*?)\n```", skill_text(), re.S).group(1)
    points = json.loads(block)
    for p in points["points"]:
        assert p["check"] in redteam_check.CHECKS and p["raised"] in redteam_check.SEVERITIES
        if p["check"] in redteam_check.STANDS:
            assert p["severity"] in redteam_check.SEVERITIES
        for words in (p["what"], p["why"], p["suggested"], p.get("reason", "")):
            assert not redteam_check.has_dash(words)
    assert len(points["verdict"]) == 2


# A figure of two digits or more, or a share: what a worked example could give away.
FIGURE = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?(?:%|(?=\b))")


def _figures(text):
    text = re.sub(r"\[\d+[^\]]*\]", " ", text)  # a line reference such as [12] is not an example figure
    return {f for f in FIGURE.findall(text) if f.endswith("%") or len(f.replace(",", "").split(".")[0]) >= 2}


@pytest.mark.parametrize("path", sorted([SKILL, *(PLUGIN / "reviewers").glob("*.md")]), ids=lambda p: p.name)
def test_the_examples_the_reviewers_see_give_nothing_away_about_the_story_memo(path):
    """The demo runs on the story's memo with five faults planted in it: an example figure or quoted phrase in a
    brief or in the skill that is also in the memo would hint at a fault, and the blind run would not be fair."""
    memo = (PLUGIN.parents[1] / "examples" / "story" / "memo.md").read_text(encoding="utf-8")
    text = path.read_text(encoding="utf-8")
    shared = sorted(_figures(text) & _figures(memo))
    assert not shared, f"{path.name} uses figures the memo has: {shared}"
    phrases = [p for p in re.findall(r"\"([^\"\n]{6,60})\"", text) if " " in p and p.lower() in memo.lower()]
    assert not phrases, f"{path.name} quotes words the memo has: {phrases}"


def test_the_reviewer_prompt_asks_for_every_part_of_a_point():
    prompt = re.search(r"You are reviewing a document as one member of a red team\..*?```", skill_text(), re.S).group(0)
    for part in ("where:", "what:", "why:", "suggested words:", "quotes:", "sums:", "place:"):
        assert part in prompt
    assert "never a line number" in prompt and "Never edit the document" in prompt


def test_the_skill_names_both_routes_and_the_veto():
    text = skill_text()
    assert "Separate agents" in text and "One after another" in text
    assert "The document is never edited" in text and "veto" in text


@pytest.mark.parametrize("path", WORDS, ids=lambda p: p.name)
def test_no_dashes_and_no_emojis(path):
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = re.sub(r"`[^`]*`", "", line)  # a sum in code may hold a minus sign
        assert "\u2014" not in line and "\u2013" not in line, f"{path.name}:{number}"
        assert " - " not in line.lstrip(), f"{path.name}:{number}: a spaced hyphen used as a dash"
        assert not re.search("[\U0001F300-\U0001FAFF☀-➿]", line), f"{path.name}:{number}"


def test_no_dash_characters_in_any_file_of_the_plugin():
    """Code that looks for dashes spells them as escapes, so no file holds one."""
    found = []
    for path in sorted(PLUGIN.rglob("*")):
        if path.is_file() and path.suffix in (".py", ".md", ".json", ".txt"):
            text = path.read_text(encoding="utf-8")
            if chr(0x2014) in text or chr(0x2013) in text:
                found.append(str(path.relative_to(PLUGIN)))
    assert found == []


def test_the_readme_s_before_and_after_quote_the_memo_and_the_list_as_they_stand():
    readme = (PLUGIN / "README.md").read_text(encoding="utf-8")
    memo = (PLUGIN.parents[1] / "examples" / "story" / "memo.md").read_text(encoding="utf-8")
    review = (PLUGIN / "examples" / "memo-review.md").read_text(encoding="utf-8")
    before = re.search(r"^> (On the batteries: .*)$", readme, re.M).group(1)
    assert before in memo
    after = re.search(r"^> \*\*Must fix 1\. (.*)\*\*$", readme, re.M).group(1)
    assert f"### 1. {after}" in review
    for piece in re.search(r"^> (A fall in the skip rate .*)$", readme, re.M).group(1).split(" [...] "):
        assert piece in review
    counts = re.search(r"(\d+) must fix, (\d+) should fix and (\d+) consider, with (\d+) points set aside", readme)
    for heading, count in zip(("Must fix", "Should fix", "Consider"), counts.groups()):
        assert f"## {heading} ({count})" in review
    set_aside = review.split("**Set aside:**", 1)[1].split("\n## ", 1)[0]
    assert set_aside.count("\n| ") - 1 == int(counts.group(4))
