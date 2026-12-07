"""The last pass over a review before the user sees it: the points against the document, then the saved list.

  python3 scripts/redteam_check.py <run>/points.json <run>/reading.md <the list>.md

Nothing is taken on trust, from the reviewers or from Claude's own check of their points. It confirms that:
1. Each quote opens with its line number in the reading ("[12] ...") and its words appear no more than three
   lines away from that line.
2. Each sum behind a point still in the list comes out right on the document's own figures (redteam_sums.py).
3. Each point is complete: where, what, why and suggested words; a severity (must fix, should fix or consider); a
   reason wherever it was downgraded, moved or set aside; a where with no line number; a merged point naming one
   still in the list; no dash in our own words.
4. The document's fingerprint matches the one taken when it was read.
5. The saved list gives no line number except inside quoted words, and holds every point.

redteam_list.py runs checks 1 to 4 before it writes the list; this script runs all five on the list as saved.
Each problem is one printed line, and the exit code is 1. Standard library only (Python 3.9 or later).
"""
import hashlib
import json
import re
import sys
from pathlib import Path

import redteam_read
import redteam_sums

SEVERITIES = ("must fix", "should fix", "consider")
CHECKS = ("kept", "downgraded", "rejected", "merged")
STANDS = ("kept", "downgraded")
CITED = re.compile(r"^\s*\[(\d+)(?: picture \d+)?\]\s*(.*)$", re.S)
LINE_NUMBER = re.compile(r"\[\d+(?: picture \d+)?\]|\blines? \d", re.I)
DASHES = ("\u2014", "\u2013", " - ")
DASH = "a dash in it: rewrite with a comma, colon, brackets or two sentences"
OWN_WORDS = ("where", "what", "why", "suggested", "reason")
NEAR = 3


def label(point):
    """"Claims and sources 2" for the point numbered 2 by reviewers/claims-and-sources.md."""
    return f"{str(point.get('reviewer', '?')).replace('-', ' ').capitalize()} {point.get('number', '?')}"


def key_of(text):
    """("claims-and-sources", 2) from "Claims and sources 2" or "claims-and-sources 2", else None."""
    found = re.match(r"^\s*(.*\S)\s+(\d+)\s*$", str(text))
    return (found.group(1).lower().replace(" ", "-"), int(found.group(2))) if found else None


def has_dash(text):
    return any(dash in str(text) for dash in DASHES)


def _strings(value, at_least=1):
    return isinstance(value, list) and len(value) >= at_least and all(isinstance(v, str) and v.strip() for v in value)


def quote_problems(name, quotes, reading):
    out = []
    for quote in quotes:
        cited = CITED.match(str(quote))
        if not cited:
            out.append(f"{name}: \"{quote}\" has no line number in front: begin it with the reading's line, "
                       "such as [12] ")
        elif not redteam_read.found_near(cited.group(2), int(cited.group(1)), reading, NEAR):
            out.append(f"{name}: \"{cited.group(2)}\" is not on line {cited.group(1)} of the reading or the three "
                       "lines either side: copy the words exactly as the reading has them, with the right line")
    return out


def _point_problems(point, name, reviewers, document):
    out = []
    if point.get("reviewer") not in reviewers:
        out.append(f"{name}: the reviewer named is not one of those in this run")
    if not isinstance(point.get("number"), int) or point["number"] < 1:
        out.append(f"{name}: give it a number: 1, 2, 3 and so on")
    for field, words in (("where", "where"), ("what", "what"), ("why", "why"), ("suggested", "suggested words")):
        if not isinstance(point.get(field), str) or not point[field].strip():
            out.append(f"{name}: fill in its {words}")
    if LINE_NUMBER.search(str(point.get("where", ""))):
        out.append(f"{name}: its where gives a line number, which the reader never sees: point to the section, "
                   "table or figure instead (line numbers go on quotes only)")
    for field in OWN_WORDS:
        if has_dash(point.get(field, "")):
            out.append(f"{name}: its {field} has {DASH}")
    if point.get("raised") not in SEVERITIES:
        out.append(f"{name}: raised should say where its reviewer put it: must fix, should fix or consider")
    check = point.get("check")
    if check not in CHECKS:
        return out + [f"{name}: check should be one of kept, downgraded, rejected, merged"]
    if check in ("downgraded", "rejected") and not str(point.get("reason", "")).strip():
        out.append(f"{name}: {check} without a reason: give one")
    if check in STANDS:
        severity = point.get("severity")
        if severity not in SEVERITIES:
            out.append(f"{name}: a point that is {check} needs a severity: must fix, should fix or consider")
        elif point.get("raised") in SEVERITIES:
            moved = SEVERITIES.index(severity) - SEVERITIES.index(point["raised"])
            if check == "downgraded" and moved <= 0:
                out.append(f"{name}: a downgraded point has to sit below {point['raised']}, where its "
                           "reviewer raised it")
            if check == "kept" and moved and not str(point.get("reason", "")).strip():
                out.append(f"{name}: kept, yet moved from {point['raised']} to {severity} without a reason: "
                           "give one")
        sums = point.get("sums", [])
        if not isinstance(sums, list) or not all(isinstance(s, str) for s in sums):
            out.append(f"{name}: sums should be a list of strings such as \"240 + 135 + 85 = 460\"")
        else:
            words = redteam_read.plain(" ".join(str(point.get(k, "")) for k in ("what", "why", "suggested")))
            for written in sums:
                out += [f"{name}: {line}" for line in redteam_sums.check(written, document, words)]
    return out


def points_problems(points, reading):
    """The problems in points.json, one line each; [] when there are none."""
    out = []
    if not isinstance(points.get("reader"), str) or not points["reader"].strip():
        out.append("reader is empty: name who the document is written for")
    verdict = points.get("verdict")
    if not _strings(verdict, 2) or len(verdict) != 2:
        out.append("verdict: give exactly two lines, as a list of two strings")
    else:
        out += [f"verdict: {DASH}" for line in verdict if has_dash(line)][:1]
    if "note" in points and (not isinstance(points["note"], str) or has_dash(points["note"])):
        out.append(f"note: one line of text for under the list's title, without {DASH}")
    reviewers = points.get("reviewers")
    if not _strings(reviewers):
        out.append("reviewers is empty: list the reviewers this run used, by file name")
        reviewers = []
    items = points.get("points")
    if not isinstance(items, list):
        return out + ["points is missing: give a list, an empty one if nothing was raised"]
    document = redteam_read.plain(redteam_read.whole_text(reading))
    by_key, seen = {}, set()
    for point in items:
        if isinstance(point, dict):
            by_key.setdefault((point.get("reviewer"), point.get("number")), point)
    for i, point in enumerate(items, 1):
        if not isinstance(point, dict):
            out.append(f"point {i}: not an object with a reviewer, a number and the rest")
            continue
        name = label(point)
        key = (point.get("reviewer"), point.get("number"))
        if key in seen:
            out.append(f"{name}: this reviewer and number appear twice: number each reviewer's points 1, 2, 3")
        seen.add(key)
        out += _point_problems(point, name, reviewers, document)
        quotes = point.get("quotes")
        if not _strings(quotes):
            out.append(f"{name}: quotes is empty: give the document's words this point stands on, each led by "
                       "its line")
        else:
            out += quote_problems(name, quotes, reading)
        if point.get("check") == "merged":
            target = by_key.get(key_of(point.get("into", "")))
            if target is None or target is point or target.get("check") not in STANDS:
                out.append(f"{name}: merged into {point.get('into')!r}, but that is not a different point still "
                           "in the list")
    out += _answer_key_problems(points.get("answer_key"), by_key, reading)
    return out


def _answer_key_problems(key, by_key, reading):
    if key is None:
        return []
    if not isinstance(key, dict) or not isinstance(key.get("faults"), list):
        return ["answer_key: expected {\"name\": ..., \"seen\": true or false, \"faults\": [...]}"]
    out = []
    if not isinstance(key.get("seen"), bool):
        out.append("answer_key: seen is true if the reviewers could see the key, false if not")
    for i, fault in enumerate(key["faults"], 1):
        if not isinstance(fault, dict) or not str(fault.get("fault", "")).strip():
            out.append(f"answer key fault {i}: the fault is empty: copy it from the key")
            continue
        name = f"answer key fault {i} ({fault['fault']})"
        found_by = fault.get("found_by", [])
        if not isinstance(found_by, list):
            out.append(f"{name}: found_by should list points, for example [\"numbers 1\"]")
            continue
        for other in found_by:
            target = by_key.get(key_of(other))
            if target is None:
                out.append(f"{name}: found_by gives {other}, and no point has that name")
            elif target.get("check") == "rejected":
                out.append(f"{name}: {other} found this fault, yet the check rejected it: that rejection was a "
                           "mistake, so keep the point")
        if not found_by:
            if not _strings(fault.get("quotes")):
                out.append(f"{name}: no point found it, so quote the place in the document where it sits, led "
                           "by its line")
            else:
                out += quote_problems(name, fault["quotes"], reading)
    return out


def fingerprint_problem(reading):
    source = reading.source_path()
    if not source.is_file():
        return f"{source.as_posix()}: the document is not at the path the reading recorded: put it back there"
    if hashlib.sha256(source.read_bytes()).hexdigest() != reading.sha256:
        return (f"{source.name}: the document is different now from when it was read: make a new reading with "
                "redteam_read.py and check each point again against it")
    return None


def _words_of(quote):
    cited = CITED.match(str(quote))
    return cited.group(2) if cited else str(quote)


def list_problems(text, points):
    """Checks the saved list: line numbers only inside quoted words, and every point present."""
    out = []
    shown = redteam_read.plain(text, italics=False)
    quotes = [q for p in points.get("points", []) for q in p.get("quotes", [])]
    quotes += [q for f in (points.get("answer_key") or {}).get("faults", []) if isinstance(f, dict)
               for q in f.get("quotes", [])]
    for quote in sorted({redteam_read.plain(_words_of(q), italics=False) for q in quotes}, key=len, reverse=True):
        shown = shown.replace(quote, " ")
    found = LINE_NUMBER.search(shown)
    if found:
        out.append(f"the list shows a line number ({found.group(0)}), which the reader can't use: point to the "
                   "section, table or figure instead")
    plain_text = redteam_read.plain(text, italics=False)
    for point in points.get("points", []):
        name = label(point)
        if point.get("check") in STANDS:
            if redteam_read.plain(point.get("what", ""), italics=False) not in plain_text:
                out.append(f"{name} is missing from the list: rewrite the list from points.json")
        elif not re.search(r"\b" + re.escape(name) + r"\b", text):
            out.append(f"{name} is missing from the list: points set aside or merged are named there as well")
    return out


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 3:
        print("usage: redteam_check.py <run>/points.json <run>/reading.md <the list>.md")
        return 2
    paths = [Path(a) for a in args]
    for path in paths:
        if not path.is_file():
            print(f"{Path(path).as_posix()}: not found")
            return 2
    try:
        points = json.loads(paths[0].read_text(encoding="utf-8-sig"))
        reading = redteam_read.load(paths[1])
    except ValueError as error:
        print(error)
        return 2
    problems = points_problems(points, reading)
    changed = fingerprint_problem(reading)
    problems += [changed] if changed else []
    problems += list_problems(paths[2].read_text(encoding="utf-8"), points)
    if problems:
        for line in problems:
            print(line)
        print(f"{len(problems)} to correct in {paths[0].name}: correct them, write the list afresh and run this "
              "check again")
        return 1
    items = points.get("points", [])
    quotes = sum(len(p.get("quotes", [])) for p in items)
    quotes += sum(len(f.get("quotes", [])) for f in (points.get("answer_key") or {}).get("faults", []))
    sums = sum(len(p.get("sums", [])) for p in items if p.get("check") in STANDS)
    standing = sum(1 for p in items if p.get("check") in STANDS)
    print(f"{quotes} quotes: every one is in the reading, at or near the line it gives")
    print(f"{sums} sums: every one, recomputed from the document's figures, comes to what its point claims"
          if sums else "no sums: no point still in the list depends on one")
    print(f"{paths[2].name}: shows no line numbers, holds all {standing} points still standing and names the "
          f"{len(items) - standing} merged or set aside")
    print(f"{reading.name}: the same as when it was read (sha256 {reading.sha256[:12]}...)")
    print("OK")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
