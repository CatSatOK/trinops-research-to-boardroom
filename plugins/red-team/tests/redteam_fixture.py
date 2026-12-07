"""A made-up document and a set of checked points for the red team's tests (Northwind Partners is invented).

The memo has two faults planted for the reviewers: Table 1's total (400) is not what its rows add to (380), and the
text gives the loan as £152 million where Table 2 gives £146.0m.
"""
import copy
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import redteam_read  # noqa: E402

MEMO = """# Northwind Partners: three new offices

## Summary

We recommend opening offices in Leeds, York and Hull in 2027. Together they add 380 desks.

## The offices

**Table 1: desks by office**

| Office | Desks |
|---|---:|
| Leeds | 120 |
| York | 60 |
| Hull | 200 |
| **Total** | **400** |

Hull is the largest because the client base there grew fastest.

## Funding

**Table 2: sources of funds** (£m)

| Source | £m |
|---|---:|
| Bank loan | 146.0 |
| Partners' capital | 79.0 |
| **Total** | **225.0** |

A bank loan of £152 million, 65% of the cost, pays for most of it.

Analysts expect rents in all three cities to fall by 10% by 2028.

## Conclusion

Approve the three offices at the March meeting.
"""


def make_reading(tmp_path, text=MEMO, name="offices.md"):
    """(the document's path, the reading's path, the Reading as parsed back) in tmp_path."""
    document = tmp_path / name
    document.write_text(text, encoding="utf-8")
    reading_path = tmp_path / "run" / "reading.md"
    redteam_read.save(redteam_read.read(document), reading_path)
    return document, reading_path, redteam_read.load(reading_path)


def line_of(reading, start):
    return next(p.number for p in reading.paragraphs if p.text.startswith(start))


def good_points(reading):
    """Points as Claude writes them after the check: every rule met."""
    total = line_of(reading, "| **Total** | **400**")
    loan_text = line_of(reading, "A bank loan of")
    loan_row = line_of(reading, "| Bank loan")
    rents = line_of(reading, "Analysts expect")
    hull = line_of(reading, "Hull is the largest")
    approve = line_of(reading, "Approve the three")
    summary = line_of(reading, "We recommend")
    return {
        "reader": "the made-up partners of Northwind Partners, deciding on the offices in March",
        "route": "one after another in one session",
        "reviewers": ["numbers", "claims-and-sources", "ten-minutes"],
        "not_run": ["specialist: its brief is not filled in"],
        "verdict": ["Not ready: two figures the decision rests on are wrong or disagree.",
                    "The case for the offices is clear; fix the desk total and the loan, then send."],
        "points": [
            {"reviewer": "numbers", "number": 1, "where": "Table 1, the total row",
             "what": "Correct the desk total in Table 1 to 380.",
             "why": "The rows add to 380, not 400, and the summary says 380, so a reader cannot trust either.",
             "suggested": "| Total | 380 |",
             "quotes": [f"[{total}] | **Total** | **400** |", f"[{summary}] Together they add 380 desks."],
             "sums": ["120 + 60 + 200 = 380"],
             "raised": "must fix", "check": "kept", "severity": "must fix"},
            {"reviewer": "numbers", "number": 2, "where": "Funding, the paragraph under Table 2",
             "what": "Give the bank loan as £146.0 million, as Table 2 does.",
             "why": "The text says £152 million and Table 2 says 146.0: a reader will ask which is right.",
             "suggested": "A bank loan of £146.0 million, 65% of the cost, pays for most of it.",
             "quotes": [f"[{loan_text}] A bank loan of £152 million, 65% of the cost",
                        f"[{loan_row}] | Bank loan | 146.0 |"],
             "sums": ["146.0 / 225.0 = 65%"],
             "raised": "must fix", "check": "kept", "severity": "must fix"},
            {"reviewer": "claims-and-sources", "number": 1, "where": "Funding, the last paragraph",
             "what": "Name the analysts behind the 10% fall in rents, or take the claim out.",
             "why": "An unnamed forecast is the first thing a sceptical partner will ask about.",
             "suggested": "Rents in the three cities are forecast to fall by 10% by 2028 (the source, its date).",
             "quotes": [f"[{rents}] Analysts expect rents in all three cities to fall by 10% by 2028."],
             "raised": "must fix", "check": "downgraded", "severity": "should fix",
             "reason": "The case does not rest on rents: no figure in the funding depends on them."},
            {"reviewer": "claims-and-sources", "number": 2, "where": "Table 1, the total row",
             "what": "The total desks disagree with the summary.", "why": "As Numbers 1.",
             "suggested": "As Numbers 1.", "quotes": [f"[{total}] | **Total** | **400** |"],
             "raised": "should fix", "check": "merged", "into": "numbers 1"},
            {"reviewer": "ten-minutes", "number": 1, "where": "The offices",
             "what": "Say why Hull grew fastest.", "why": "The reason is given without evidence.",
             "suggested": "Hull's client base grew fastest (the figures).",
             "quotes": [f"[{hull}] Hull is the largest because the client base there grew fastest."],
             "raised": "consider", "check": "kept", "severity": "consider"},
            {"reviewer": "ten-minutes", "number": 2, "where": "Conclusion",
             "what": "Ask for the decision earlier than March.", "why": "Sooner is better.",
             "suggested": "Approve the three offices now.",
             "quotes": [f"[{approve}] Approve the three offices at the March meeting."],
             "raised": "should fix", "check": "rejected",
             "reason": "A matter of taste: the memo gives no reason March is too late."},
        ],
    }


def copied(points):
    return copy.deepcopy(points)
