"""Writes the red team's list: the checked points, one list, in the same shape every time.

  python3 scripts/redteam_list.py <run>/points.json <run>/reading.md <the list>.md
  python3 scripts/redteam_list.py <run>/points.json <run>/reading.md <folder>

points.json holds the points once the reviewers are done and Claude has checked each one (SKILL.md shows its
shape). This script first puts every point through redteam_check.py's checks and compares the document's
fingerprint with the reading's; if anything fails, it prints one line per problem and writes no list.

Given a folder, the list is named by the document and the time the run read it ("memo red team 2026-12-02
2140.md"), so a second run never writes over the first.

The list: a verdict in two lines; who it is for, who read it and how; the points by place (must fix, should fix,
consider), numbered through, each with where, what, why, suggested words and the document's own words it rests on;
the annex of points downgraded or set aside, with the reason; the answer key's score, when one was given; and each
reviewer's count. Line numbers are never shown: they belong to the reading, not to the reader's document.

The document is never written to. Standard library only (Python 3.9 or later).
"""
import datetime
import json
import sys
from pathlib import Path

import redteam_check
import redteam_read

TITLES = {"must fix": "Must fix", "should fix": "Should fix", "consider": "Consider"}
ABOUT = {"must fix": "Wrong, or would change the reader's decision or trust in the document.",
         "should fix": "A careful reader would notice, and the case is weaker for it.",
         "consider": "Would make the document better; it would not change a decision."}


def _names(names):
    names = list(names)
    if not names:
        return "none"
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def reviewer_name(stem):
    return str(stem).replace("-", " ").capitalize()


def _quote(text):
    words = redteam_check.CITED.match(str(text))
    return words.group(2).strip() if words else str(text).strip()


def _standing(points):
    """The points that stand, by place, in list order: (list number, point)."""
    items = [p for p in points["points"] if p.get("check") in redteam_check.STANDS]
    ordered = sorted(items, key=lambda p: redteam_check.SEVERITIES.index(p["severity"]))
    return list(enumerate(ordered, 1))


def _merged_into(points):
    """{key of a point that stands: [labels of the points merged into it]}."""
    out = {}
    for p in points["points"]:
        if p.get("check") == "merged":
            out.setdefault(redteam_check.key_of(p.get("into", "")), []).append(redteam_check.label(p))
    return out


def _point(number, p, merged):
    lines = [f"### {number}. {p['what'].strip()}", "",
             f"- **Where:** {p['where'].strip()}",
             f"- **Why:** {p['why'].strip()}",
             f"- **Suggested words:** {p['suggested'].strip()}",
             "- **The document says:**"]
    lines += [f"  - \"{_quote(q)}\"" for q in p["quotes"]]
    for written in p.get("sums", []):
        lines.append(f"- **Worked out again:** `{written}`")
    also = merged.get((p.get("reviewer"), p.get("number")), [])
    lines.append(f"- **Raised by:** {redteam_check.label(p)}" + (f"; also {_names(also)}" if also else ""))
    if p["check"] == "downgraded":
        lines.append(f"- **Downgraded** from {p['raised']}: {p['reason'].strip()}")
    elif p.get("reason"):
        lines.append(f"- **Moved** from {p['raised']}: {p['reason'].strip()}")
    return lines + [""]


def _answer_key(key, numbers):
    faults = key["faults"]
    found = [f for f in faults if f.get("found_by")]
    lines = ["## Against the answer key", ""]
    if key.get("seen"):
        lines.append(f"**Not a blind test.** The reviewers knew of the faults in the answer key "
                     f"({key.get('name', 'given')}) before they read, so this score is weaker evidence than a blind "
                     "run's.")
    else:
        lines.append(f"The answer key ({key.get('name', 'given')}) was read only at the check, so this was a blind "
                     "test: no reviewer saw it.")
    lines += ["", f"Found {len(found)} of {len(faults)}.", ""]
    for f in faults:
        if f.get("found_by"):
            by_point = {}
            for other in f["found_by"]:
                k = redteam_check.key_of(other)
                by_point.setdefault(numbers.get(k), []).append(f"{reviewer_name(k[0])} {k[1]}")
            where = [f"point {at} ({_names(labels)})" if at else _names(labels) for at, labels in by_point.items()]
            lines.append(f"- **Found:** {f['fault'].strip()} By {_names(where)}.")
        else:
            quotes = "; ".join(f"\"{_quote(q)}\"" for q in f.get("quotes", []))
            lines.append(f"- **Missed:** {f['fault'].strip()} It stands at: {quotes}")
    return lines + [""]


def render(points, reading):
    """The list as Markdown."""
    name = points.get("document") or reading.name
    standing = _standing(points)
    merged = _merged_into(points)
    numbers = {(p.get("reviewer"), p.get("number")): n for n, p in standing}
    for p in points["points"]:
        if p.get("check") == "merged":
            target = redteam_check.key_of(p["into"])
            numbers[(p.get("reviewer"), p.get("number"))] = numbers.get(target)
    reviewers = [reviewer_name(r) for r in points["reviewers"]]
    day, time = reading.read.split()
    lines = [f"# Red team review: {name}", ""]
    if points.get("note"):
        lines += [f"*{points['note'].strip()}*", ""]
    lines += ["## Verdict", "", points["verdict"][0].strip(), "",
             points["verdict"][1].strip(), "",
             f"**For:** {_sentence(points['reader'])}", "",
             f"**Read by:** {len(reviewers)} reviewer{'' if len(reviewers) == 1 else 's'} ({'; '.join(reviewers)})"
             + (f", {points['route'].strip()}" if points.get("route") else "") + ".", ""]
    if points.get("not_run"):
        lines += [f"**Not run:** {'; '.join(points['not_run'])}.", ""]
    when = datetime.datetime.strptime(reading.read, "%Y-%m-%d %H:%M")
    lines += [f"**The document:** read on {when.day} {when:%B %Y} at {time} and never changed by this review "
              f"(fingerprint {reading.sha256[:12]}). Every point is a suggestion: you decide what to take.", ""]
    for severity in redteam_check.SEVERITIES:
        here = [(n, p) for n, p in standing if p["severity"] == severity]
        lines += [f"## {TITLES[severity]} ({len(here)})", "", f"*{ABOUT[severity]}*", ""]
        if not here:
            lines += ["None.", ""]
        for n, p in here:
            lines += _point(n, p, merged)
    lines += ["## Annex: points downgraded or set aside", ""]
    downgraded = [(n, p) for n, p in standing if p["check"] == "downgraded"]
    rejected = [p for p in points["points"] if p.get("check") == "rejected"]
    if downgraded:
        lines += ["**Downgraded** (in the list above, at their new place):", ""]
        lines += [f"- Point {n} ({redteam_check.label(p)}), from {p['raised']} to {p['severity']}: "
                  f"{p['reason'].strip()}" for n, p in downgraded]
        lines.append("")
    if rejected:
        lines += ["**Set aside:**", "", "| Point | What it said | Why it was set aside |", "|---|---|---|"]
        lines += [f"| {redteam_check.label(p)} | {_cell(p['what'])} | {_cell(p['reason'])} |" for p in rejected]
        lines.append("")
    if not downgraded and not rejected:
        lines += ["Nothing was downgraded or set aside.", ""]
    if points.get("answer_key"):
        lines += _answer_key(points["answer_key"], numbers)
    lines += ["## The count", "", "| Reviewer | Raised | Kept | Downgraded | Merged | Set aside |",
              "|---|---:|---:|---:|---:|---:|"]
    for stem in points["reviewers"]:
        own = [p for p in points["points"] if p.get("reviewer") == stem]
        counts = [sum(1 for p in own if p.get("check") == c) for c in ("kept", "downgraded", "merged", "rejected")]
        lines.append(f"| {reviewer_name(stem)} | {len(own)} | " + " | ".join(str(c) for c in counts) + " |")
    return "\n".join(lines).rstrip() + "\n"


def _sentence(text):
    text = str(text).strip()
    return text if text.endswith((".", "!", "?")) else text + "."


def _cell(text):
    return " ".join(str(text).replace("|", "/").split())


def list_path(out, points, reading):
    out = Path(out)
    if out.suffix.lower() == ".md":
        return out
    stem = Path(points.get("document") or reading.name).stem
    day, time = reading.read.split()
    return out / f"{stem} red team {day} {time.replace(':', '')}.md"


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 3:
        print("usage: redteam_list.py <run>/points.json <run>/reading.md <the list>.md or <folder>")
        return 2
    points_path, reading_path = Path(args[0]), Path(args[1])
    for path in (points_path, reading_path):
        if not path.is_file():
            print(f"{Path(path).as_posix()}: no such file")
            return 2
    try:
        points = json.loads(points_path.read_text(encoding="utf-8-sig"))
        reading = redteam_read.load(reading_path)
    except ValueError as error:
        print(error)
        return 2
    problems = redteam_check.points_problems(points, reading)
    changed = redteam_check.fingerprint_problem(reading)
    problems += [changed] if changed else []
    if problems:
        for line in problems:
            print(line)
        print(f"Nothing written: {len(problems)} to fix in {points_path.name}")
        return 1
    out = list_path(args[2], points, reading)
    out.parent.mkdir(parents=True, exist_ok=True)
    redteam_read.write_text(out, render(points, reading))
    standing = _standing(points)
    counts = {s: sum(1 for _, p in standing if p["severity"] == s) for s in redteam_check.SEVERITIES}
    set_aside = sum(1 for p in points["points"] if p.get("check") == "rejected")
    print(f"{Path(out).as_posix()}: " + ", ".join(f"{counts[s]} {s}" for s in redteam_check.SEVERITIES)
          + f"; {set_aside} set aside")
    print("OK")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
