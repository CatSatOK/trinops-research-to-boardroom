"""Tests for redteam_sums.py: a sum a point rests on, worked out again from the document's own figures."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import redteam_sums as rs  # noqa: E402

DOCUMENT = ("Fit-out costs £0.7m and staff £0.5m, so the office costs £1.25m in all. "
            "| Leeds | 120 | | York | 60 | | Hull | 200 | | Total | 400 | "
            "Debt of £152 million, 65% of the cost. Margin rose from 18% to 21.5% over 12 months. "
            "The firm has 2,189,000 clients.")


@pytest.mark.parametrize("text, value, places", [
    ("£1.2m", 1.2e6, 1), ("18%", 0.18, 0), ("2,189,000", 2189000, 0), (".5", 0.5, 1), ("4bn", 4e9, 0),
    ("$3k", 3000, 0), ("21.5%", 0.215, 1),
])
def test_figures_are_read_with_their_units(text, value, places):
    found = rs.figure(text)
    assert found.value == pytest.approx(value) and found.places == places


@pytest.mark.parametrize("left, value", [
    ("1.2m + 1.5m", 2.7e6), ("2 + 3 * 4", 14), ("(2 + 3) * 4", 20), ("-2 + 5", 3), ("10 / 4", 2.5),
    ("3 x 4", 12), ("3 × 4", 12), ("8 ÷ 2", 4), ("120 + 60 + 200 + 0", 380), ("50% * 1.2m", 6e5),
])
def test_sums_are_worked_out_with_the_usual_order_and_no_eval(left, value):
    assert rs.evaluate(left)[0] == pytest.approx(value)


@pytest.mark.parametrize("left", ["1 / 0", "(1 + 2", "1 +", "1 2", "import os", "1 ** 2"])
def test_a_sum_that_cannot_be_worked_out_says_so(left):
    with pytest.raises(rs.SumError):
        rs.evaluate(left)


def test_a_sum_that_adds_up_passes():
    assert rs.check("120 + 60 + 200 = 380", DOCUMENT, "The rows add to 380, not 400.") == []


def test_a_sum_that_does_not_add_up_says_what_it_makes():
    problems = rs.check("120 + 60 + 200 = 400", DOCUMENT, "The rows add to 400.")
    assert problems and "380" in problems[0]


def test_a_figure_not_in_the_document_is_refused():
    problems = rs.check("125 + 60 = 185", DOCUMENT, "They add to 185.")
    assert any("125" in p and "isn't in the document" in p for p in problems)


def test_a_small_whole_number_may_be_a_count_of_its_own():
    assert rs.check("£0.7m / 12 = £0.058m", DOCUMENT, "About £0.058m a month.") == []


def test_the_result_must_be_in_the_point_s_own_words():
    problems = rs.check("120 + 60 + 200 = 380", DOCUMENT, "The rows do not add up.")
    assert any("isn't in its words" in p for p in problems)


def test_a_result_in_the_words_must_stand_as_a_number_of_its_own():
    assert rs.check("120 + 60 + 200 = 380", DOCUMENT, "The total should be 3800.")
    assert rs.check("120 + 60 + 200 = 380", DOCUMENT, "The total should be 380 MWh.") == []


def test_rounding_is_allowed_to_the_places_the_result_is_stated_to():
    assert rs.check("£152 million / £1.25m = 122", DOCUMENT, "about 122 times the cost") == []
    assert rs.check("21.5% - 18% = 3.5%", DOCUMENT, "It rose 3.5%.") == []
    assert rs.check("0.7m / 1.25m = 56%", DOCUMENT, "56% of the cost.") == []
    assert rs.check("0.7m / 1.25m = 55%", DOCUMENT, "55% of the cost.") != []


@pytest.mark.parametrize("digits, present", [
    ("380", False), ("400", True), ("38", False), ("1.2", False), ("152", True), ("2,189,000", True),
    ("189", False), ("21.5", True), ("21", False),
])
def test_a_figure_stands_in_the_document_only_as_a_number_of_its_own(digits, present):
    assert rs.in_text(digits, DOCUMENT) is present


def test_a_sum_needs_one_equals_sign():
    assert "one =" in rs.check("120 + 60", DOCUMENT, "")[0]
