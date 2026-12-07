"""Tests for redteam_check.py: every point checked against the document, and the list checked as written."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from redteam_fixture import SCRIPTS, copied, good_points, line_of, make_reading  # noqa: E402

import redteam_check as rc  # noqa: E402


@pytest.fixture
def run(tmp_path):
    document, reading_path, reading = make_reading(tmp_path)
    return document, reading_path, reading, good_points(reading)


def point(points, label):
    return next(p for p in points["points"] if rc.label(p) == label)


def test_good_points_pass(run):
    _, _, reading, points = run
    assert rc.points_problems(points, reading) == []


def test_labels_read_both_ways():
    assert rc.label({"reviewer": "claims-and-sources", "number": 2}) == "Claims and sources 2"
    assert rc.key_of("Claims and sources 2") == ("claims-and-sources", 2)
    assert rc.key_of("numbers 1") == ("numbers", 1)
    assert rc.key_of("numbers") is None


def test_a_quote_further_than_three_lines_from_its_line_is_refused(run):
    _, _, reading, points = run
    p = point(points, "Numbers 1")
    p["quotes"][1] = "[20] Together they add 380 desks."
    problems = rc.points_problems(points, reading)
    assert any("Numbers 1" in line and "line 20 of the reading" in line for line in problems)


def test_a_quote_with_no_line_or_not_in_the_document_is_refused(run):
    _, _, reading, points = run
    point(points, "Numbers 1")["quotes"][1] = "Together they add 380 desks."
    point(points, "Numbers 2")["quotes"][0] = "[12] A bank loan of £150 million"
    problems = rc.points_problems(points, reading)
    assert any("Numbers 1" in line and "has no line number in front" in line for line in problems)
    assert any("Numbers 2" in line and "£150 million" in line for line in problems)


def test_a_where_with_a_line_number_is_refused(run):
    _, _, reading, points = run
    point(points, "Numbers 1")["where"] = "line 9"
    assert any("where" in line for line in rc.points_problems(points, reading))


@pytest.mark.parametrize("field", ["where", "what", "why", "suggested"])
def test_each_point_needs_where_what_why_and_suggested_words(run, field):
    _, _, reading, points = run
    point(points, "Ten minutes 1")[field] = ""
    assert any("Ten minutes 1" in line for line in rc.points_problems(points, reading))


def test_a_downgraded_point_needs_a_reason_and_a_lower_place(run):
    _, _, reading, points = run
    p = point(points, "Claims and sources 1")
    p["severity"] = "must fix"
    del p["reason"]
    problems = rc.points_problems(points, reading)
    assert any("without a reason" in line for line in problems)
    assert any("sit below" in line for line in problems)


def test_a_kept_point_moved_to_another_place_needs_a_reason(run):
    _, _, reading, points = run
    point(points, "Ten minutes 1")["severity"] = "should fix"
    assert any("Ten minutes 1" in line and "reason" in line for line in rc.points_problems(points, reading))


def test_a_rejected_point_needs_a_reason(run):
    _, _, reading, points = run
    del point(points, "Ten minutes 2")["reason"]
    assert any("Ten minutes 2" in line for line in rc.points_problems(points, reading))


def test_a_merged_point_must_name_a_point_that_stands(run):
    _, _, reading, points = run
    point(points, "Claims and sources 2")["into"] = "ten minutes 2"
    assert any("Claims and sources 2" in line for line in rc.points_problems(points, reading))
    point(points, "Claims and sources 2")["into"] = "numbers 9"
    assert any("numbers 9" in line for line in rc.points_problems(points, reading))


def test_a_sum_that_does_not_add_up_or_uses_a_figure_not_in_the_document_is_refused(run):
    _, _, reading, points = run
    point(points, "Numbers 1")["sums"] = ["120 + 60 + 200 = 400"]
    point(points, "Numbers 2")["sums"] = ["150 / 225.0 = 67%"]
    problems = rc.points_problems(points, reading)
    assert any("Numbers 1" in line and "makes 380" in line for line in problems)
    assert any("Numbers 2" in line and "150 isn't in the document" in line for line in problems)


def test_a_rejected_point_s_sums_are_not_worked_out(run):
    _, _, reading, points = run
    point(points, "Ten minutes 2")["sums"] = ["1 + 1 = 3"]
    assert rc.points_problems(points, reading) == []


@pytest.mark.parametrize("dash", ["\u2014", "\u2013", " - "])
def test_no_dash_in_our_own_words(run, dash):
    _, _, reading, points = run
    point(points, "Ten minutes 1")["why"] = f"The reason is given{dash}without evidence."
    points["verdict"][0] = f"Not ready{dash}two figures disagree."
    problems = rc.points_problems(points, reading)
    assert any("Ten minutes 1" in line and "dash" in line for line in problems)
    assert any("verdict" in line and "dash" in line for line in problems)


def test_a_dash_inside_the_document_s_own_words_is_fine(tmp_path):
    _, _, reading = make_reading(tmp_path, "Costs rose \u2014 sharply \u2014 in 2026.\n")
    points = {"reader": "the partners", "reviewers": ["numbers"], "verdict": ["Ready.", "Send it."],
              "points": [{"reviewer": "numbers", "number": 1, "where": "The only paragraph",
                          "what": "Say how much costs rose.", "why": "A reader will ask.",
                          "suggested": "Costs rose by 12% in 2026.", "quotes": ["[1] Costs rose \u2014 sharply"],
                          "raised": "consider", "check": "kept", "severity": "consider"}]}
    assert rc.points_problems(points, reading) == []


def test_the_reviewers_and_the_verdict_are_checked(run):
    _, _, reading, points = run
    points["verdict"] = ["Only one line."]
    point(points, "Ten minutes 1")["reviewer"] = "nobody"
    point(points, "Numbers 2")["number"] = 1
    problems = rc.points_problems(points, reading)
    assert any("verdict" in line and "two lines" in line for line in problems)
    assert any("Nobody 1" in line and "not one of those in this run" in line for line in problems)
    assert any("Numbers 1" in line and "appear twice" in line for line in problems)


def test_an_answer_key_fault_found_by_a_rejected_point_means_the_check_was_wrong(run):
    _, _, reading, points = run
    points["answer_key"] = {"name": "faults.md", "seen": False, "faults": [
        {"fault": "The desk total is wrong.", "found_by": ["numbers 1"]},
        {"fault": "March is too late.", "found_by": ["ten minutes 2"]}]}
    problems = rc.points_problems(points, reading)
    assert any("March is too late" in line and "rejected" in line for line in problems)


def test_a_missed_fault_must_quote_where_it_stands(run):
    _, _, reading, points = run
    hull = line_of(reading, "Hull is the largest")
    points["answer_key"] = {"name": "faults.md", "seen": True, "faults": [
        {"fault": "Hull's growth is asserted.", "found_by": []}]}
    assert any("quote" in line for line in rc.points_problems(points, reading))
    points["answer_key"]["faults"][0]["quotes"] = [f"[{hull}] the client base there grew fastest"]
    assert rc.points_problems(points, reading) == []


def test_a_changed_document_is_caught_by_its_fingerprint(run):
    document, _, reading, _ = run
    assert rc.fingerprint_problem(reading) is None
    document.write_text(document.read_text(encoding="utf-8") + "\nOne more line.\n", encoding="utf-8")
    assert "different now from when it was read" in rc.fingerprint_problem(reading)


def test_the_list_as_written_shows_no_line_number_and_every_point_that_stands():
    points = {"points": [
        {"reviewer": "numbers", "number": 1, "what": "Correct the total.", "check": "kept",
         "quotes": ["[3] see line 4 of the table"]},
        {"reviewer": "numbers", "number": 2, "what": "Name the source.", "check": "downgraded"},
        {"reviewer": "numbers", "number": 3, "what": "Shorter.", "check": "rejected"}]}
    good = "Correct the total. The document says: see line 4 of the table. Name the source. Numbers 3: Shorter."
    assert rc.list_problems(good, points) == []
    assert any("line number" in p for p in rc.list_problems(good + " As [12] shows.", points))
    assert any("line number" in p for p in rc.list_problems(good + " See line 12.", points))
    assert any("Numbers 2" in p for p in rc.list_problems("Correct the total. Numbers 3", points))
    assert any("Numbers 3" in p for p in rc.list_problems("Correct the total. Name the source.", points))


def test_the_command_says_ok_with_its_counts_and_fails_on_a_problem(run, tmp_path):
    _, reading_path, reading, points = run
    points_path = tmp_path / "run" / "points.json"
    points_path.write_text(json.dumps(points), encoding="utf-8")
    list_path = tmp_path / "list.md"
    done = subprocess.run([sys.executable, str(SCRIPTS / "redteam_list.py"), str(points_path), str(reading_path),
                           str(list_path)], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stdout
    command = [sys.executable, str(SCRIPTS / "redteam_check.py"), str(points_path), str(reading_path), str(list_path)]
    done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stdout
    assert done.stdout.strip().endswith("OK")
    assert "8 quotes" in done.stdout and "2 sums" in done.stdout
    list_path.write_text(list_path.read_text(encoding="utf-8") + "\nSee line 12.\n", encoding="utf-8")
    done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 1 and "line number" in done.stdout
