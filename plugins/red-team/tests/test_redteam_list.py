"""Tests for redteam_list.py: the checked points written as one list, in the same shape every time."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from redteam_fixture import SCRIPTS, good_points, line_of, make_reading  # noqa: E402

import redteam_check as rc  # noqa: E402
import redteam_list as rl  # noqa: E402


@pytest.fixture
def run(tmp_path):
    document, reading_path, reading = make_reading(tmp_path)
    return document, reading_path, reading, good_points(reading)


def write_list(tmp_path, reading_path, points, out):
    points_path = tmp_path / "run" / "points.json"
    points_path.write_text(json.dumps(points), encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPTS / "redteam_list.py"), str(points_path), str(reading_path),
                           str(out)], capture_output=True, text=True, encoding="utf-8")


def test_the_list_opens_with_the_two_line_verdict(run):
    _, _, reading, points = run
    text = rl.render(points, reading)
    lines = [line for line in text.splitlines() if line.strip()]
    assert lines[0] == "# Red team review: offices.md"
    verdict = text.index("## Verdict")
    assert text.index(points["verdict"][0]) > verdict and text.index(points["verdict"][1]) > verdict
    assert text.index("## Verdict") < text.index("## Must fix")


def test_points_go_by_place_must_fix_then_should_fix_then_consider(run):
    _, _, reading, points = run
    text = rl.render(points, reading)
    must, should, consider = (text.index(h) for h in ("## Must fix", "## Should fix", "## Consider"))
    assert must < text.index("Correct the desk total") < should
    assert should < text.index("Name the analysts") < consider < text.index("Say why Hull grew fastest")


def test_each_point_has_where_what_why_suggested_words_and_the_document_s_words(run):
    _, _, reading, points = run
    text = rl.render(points, reading)
    block = text[text.index("### 1."):text.index("### 2.")]
    for heading in ("**Where:**", "**Why:**", "**Suggested words:**", "**The document says:**"):
        assert heading in block
    assert "Together they add 380 desks." in block
    assert "120 + 60 + 200 = 380" in block


def test_points_are_numbered_through_the_list(run):
    _, _, reading, points = run
    numbers = re.findall(r"^### (\d+)\.", rl.render(points, reading), flags=re.M)
    assert numbers == ["1", "2", "3", "4"]


def test_the_list_never_shows_a_line_number(run):
    _, _, reading, points = run
    assert rc.list_problems(rl.render(points, reading), points) == []
    assert not re.search(r"\[\d+\]", rl.render(points, reading))


def test_a_point_raised_by_more_than_one_reviewer_is_listed_once_with_the_others_named(run):
    _, _, reading, points = run
    text = rl.render(points, reading)
    assert text.count("Correct the desk total") == 1
    assert "Claims and sources 2" in text[text.index("### 1."):text.index("### 2.")]


def test_the_annex_gives_each_point_set_aside_and_each_downgraded_with_the_reason(run):
    _, _, reading, points = run
    annex = rl.render(points, reading).split("## Annex", 1)[1]
    assert "Ten minutes 2" in annex and "A matter of taste" in annex
    assert "Claims and sources 1" in annex and "must fix to should fix" in annex


def test_the_list_says_who_read_it_what_did_not_run_and_that_the_document_was_not_changed(run):
    _, _, reading, points = run
    text = rl.render(points, reading)
    assert "the made-up partners of Northwind Partners" in text
    assert "3 reviewers (Numbers; Claims and sources; Ten minutes)" in text
    assert "deciding on the offices in March." in text
    assert "specialist: its brief is not filled in" in text
    assert "never changed" in text and reading.sha256[:12] in text


def test_the_count_of_each_reviewer_s_points(run):
    _, _, reading, points = run
    count = rl.render(points, reading).split("## The count", 1)[1]
    assert "| Numbers | 2 | 2 | 0 | 0 | 0 |" in count
    assert "| Claims and sources | 2 | 0 | 1 | 1 | 0 |" in count


def test_an_answer_key_is_scored_and_says_whether_the_reviewers_had_it_in_view(run):
    _, _, reading, points = run
    hull = line_of(reading, "Hull is the largest")
    points["answer_key"] = {"name": "faults.md", "seen": True, "faults": [
        {"fault": "The desk total does not add up.", "found_by": ["numbers 1", "claims-and-sources 2"]},
        {"fault": "Hull's growth is asserted, not shown.", "found_by": [],
         "quotes": [f"[{hull}] the client base there grew fastest"]}]}
    section = rl.render(points, reading).split("## Against the answer key", 1)[1]
    assert "1 of 2" in section and "Not a blind test" in section
    points["answer_key"]["seen"] = False
    assert "a blind test" in rl.render(points, reading).split("## Against the answer key", 1)[1]
    assert "By point 1 (Numbers 1 and Claims and sources 2)." in section
    assert "the client base there grew fastest" in section


def test_the_command_writes_the_list_and_never_touches_the_document(run, tmp_path):
    document, reading_path, _, points = run
    before = document.read_bytes()
    out = tmp_path / "out" / "review.md"
    done = write_list(tmp_path, reading_path, points, out)
    assert done.returncode == 0, done.stdout
    assert out.is_file() and document.read_bytes() == before
    assert str(out) in done.stdout or out.name in done.stdout


def test_given_a_folder_the_list_is_named_by_the_document_and_the_time_it_was_read(run, tmp_path):
    _, reading_path, reading, points = run
    folder = tmp_path / "out"
    folder.mkdir()
    done = write_list(tmp_path, reading_path, points, folder)
    assert done.returncode == 0, done.stdout
    day, time = reading.read.split()
    assert (folder / f"offices red team {day} {time.replace(':', '')}.md").is_file()


def test_the_command_refuses_points_with_problems_and_writes_nothing(run, tmp_path):
    _, reading_path, _, points = run
    points["points"][0]["quotes"][0] = "[2] words that are not there"
    out = tmp_path / "review.md"
    done = write_list(tmp_path, reading_path, points, out)
    assert done.returncode == 1 and "Numbers 1" in done.stdout and not out.exists()


def test_the_command_refuses_once_the_document_has_changed(run, tmp_path):
    document, reading_path, _, points = run
    document.write_text("A new version.\n", encoding="utf-8")
    out = tmp_path / "review.md"
    done = write_list(tmp_path, reading_path, points, out)
    assert done.returncode == 1 and "different now from when it was read" in done.stdout and not out.exists()


def test_an_optional_note_goes_under_the_title(run):
    _, _, reading, points = run
    points["note"] = "Made up for a test: Northwind Partners is invented."
    lines = rl.render(points, reading).splitlines()
    assert lines[2] == "*Made up for a test: Northwind Partners is invented.*"
    points["note"] = "Made up\u2014for a test."
    assert any("note" in line and "dash" in line for line in rc.points_problems(points, reading))
