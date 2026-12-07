"""Tests that the saved demo is what the scripts make: the review of the story's memo in examples/."""
import json
import re
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
EXAMPLES = PLUGIN / "examples"
RUN = EXAMPLES / "memo-run"
LIST = EXAMPLES / "memo-review.md"
sys.path.insert(0, str(PLUGIN / "scripts"))

import redteam_list  # noqa: E402
import redteam_read  # noqa: E402


def check_output():
    done = subprocess.run([sys.executable, str(PLUGIN / "scripts" / "redteam_check.py"), str(RUN / "points.json"),
                           str(RUN / "reading.md"), str(LIST)], capture_output=True, text=True, encoding="utf-8")
    return done.returncode, done.stdout


def points():
    return json.loads((RUN / "points.json").read_text(encoding="utf-8"))


def test_the_saved_review_passes_the_check_by_script_against_the_memo_as_it_stands():
    code, out = check_output()
    assert code == 0, out
    assert out == (RUN / "check.txt").read_text(encoding="utf-8"), "check.txt is stale: run the check again"


def test_the_examples_page_shows_the_saved_check_word_for_word():
    page = (EXAMPLES / "README.md").read_text(encoding="utf-8")
    shown = page.split("## The check by script", 1)[1].split("```\n", 2)[1]
    assert shown == (RUN / "check.txt").read_text(encoding="utf-8")


def test_the_saved_list_is_exactly_what_the_list_script_writes():
    reading = redteam_read.load(RUN / "reading.md")
    assert LIST.read_text(encoding="utf-8") == redteam_list.render(points(), reading)


def test_each_reviewer_s_file_holds_the_points_points_json_gives_it():
    data = points()
    for stem in data["reviewers"]:
        written = re.findall(r"^## (\d+)$", (RUN / "points" / f"{stem}.md").read_text(encoding="utf-8"), re.M)
        given = sorted(p["number"] for p in data["points"] if p["reviewer"] == stem)
        assert [int(n) for n in written] == given, stem


def test_the_score_against_the_answer_key_matches_the_readme():
    faults = points()["answer_key"]["faults"]
    found = sum(1 for f in faults if f["found_by"])
    assert f"Found {found} of {len(faults)}." in LIST.read_text(encoding="utf-8")
    assert f"{found} of {len(faults)}" in (EXAMPLES / "README.md").read_text(encoding="utf-8")


def test_the_answer_key_in_the_story_still_names_five_faults():
    key = (PLUGIN.parents[1] / "examples" / "story" / "memo-faults.md").read_text(encoding="utf-8")
    assert len(re.findall(r"^## Fault \d", key, re.M)) == len(points()["answer_key"]["faults"])
