"""The plan put to the user before any reviewer reads: who reads, on what, and a rough cost.

  python3 scripts/redteam_plan.py <document> [--reviewers <folder>]

The reviewers are the Markdown files in a folder: the one given with --reviewers; else red-team/reviewers/ in the
current folder, where a user keeps their own copies to edit; else the plugin's own reviewers/. Each file opens with
front matter:

  ---
  name: Numbers
  reads: the whole document        (or: the skim version)
  runs: always                     (or: when its brief is filled in)
  ---

A file without reads and runs is left out, and the plan says so. A reviewer that runs "when its brief is filled in"
(the specialist) reads only once every "- Label:" line under its brief has words after it.

The cost is a rough range in tokens for separate agents (each starts with its own set-up before it reads a word),
with a note on the cheaper route, one after another in one conversation. Nothing is written: the document is only
read. Standard library only (Python 3.9 or later).
"""
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import redteam_read

PLUGIN_REVIEWERS = Path(__file__).resolve().parent.parent / "reviewers"
OWN_REVIEWERS = Path("red-team") / "reviewers"
READS = ("the whole document", "the skim version")
RUNS = ("always", "when its brief is filled in")
TOKENS_PER_WORD = 4 / 3  # a rough rate for English text
TOKENS_PER_PAGE = 700  # about, for a page of a PDF
# What a separate agent reads before the document: its own instructions, tools and brief. It differs from run to
# run, so the plan gives a range. Rough figures from our own runs of five reviewers on a short document.
START_UP_LOW = 40_000
START_UP_HIGH = 70_000
CHECK_PER_REVIEWER = 3_000  # about, for checking one reviewer's points against the document


@dataclass
class Brief:
    stem: str
    name: str
    reads: str
    runs: str
    text: str
    problem: str = None


def front_matter(text):
    """{key: value} of a file's front matter, {} where it has none."""
    found = re.match(r"^---\s*\n(.*?)\n---\s*(\n|$)", text.replace("\r\n", "\n"), re.S)
    if not found:
        return {}
    out = {}
    for line in found.group(1).split("\n"):
        if ":" in line:
            key, value = line.split(":", 1)
            out[key.strip().lower()] = value.strip()
    return out


def empty_brief_lines(text):
    """The labels of the "- Label:" lines left empty in a brief to fill in, in order."""
    body = re.sub(r"^---\s*\n.*?\n---\s*\n", "", text.replace("\r\n", "\n"), count=1, flags=re.S)
    return [m.group(1) for m in re.finditer(r"^- ([A-Z][^:\n]*):[ \t]*$", body, flags=re.M)]


def briefs(folder):
    out = []
    for path in sorted(Path(folder).glob("*.md")):
        if path.name.lower() == "readme.md":
            continue
        text = path.read_text(encoding="utf-8")
        meta = front_matter(text)
        b = Brief(path.stem, meta.get("name") or path.stem.replace("-", " ").capitalize(), meta.get("reads", ""),
                  meta.get("runs", ""), text)
        if not b.reads or not b.runs:
            b.problem = f"{path.name} (no front matter with reads and runs)"
        elif b.reads not in READS:
            b.problem = f"{path.name} (reads \"{b.reads}\": give {READS[0]} or {READS[1]})"
        elif b.runs not in RUNS:
            b.problem = f"{path.name} (runs \"{b.runs}\": give {RUNS[0]} or {RUNS[1]})"
        out.append(b)
    return out


def reviewers_folder(given):
    if given:
        return Path(given)
    if OWN_REVIEWERS.is_dir() and any(OWN_REVIEWERS.glob("*.md")):
        return OWN_REVIEWERS
    return PLUGIN_REVIEWERS


def about(number):
    """Rounded to two significant figures, so 87,400 becomes "87,000"."""
    step = 10 ** max(len(str(int(number))) - 2, 0)
    return f"{int(number / step + 0.5) * step:,}"


def _names(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _words(paragraphs):
    return sum(len(p.text.lstrip("#").split()) for p in paragraphs)


def plan_data(document, folder):
    """{"readers": [(Brief, reads skim)], "not_run": [...], "left_out": [...], "reading": Reading or None,
    "whole": tokens, "skim": tokens} for a document and a reviewers' folder."""
    document = Path(document)
    readers, not_run, left_out = [], [], []
    for b in briefs(folder):
        if b.problem:
            left_out.append(b.problem)
            continue
        if b.runs == RUNS[1]:
            empty = empty_brief_lines(b.text)
            if empty:
                not_run.append(f"{b.name}: its brief is not filled in ({_names(empty)} are empty in "
                               f"{b.stem}.md): fill them in to use it")
                continue
        readers.append((b, b.reads == READS[1]))
    data = {"readers": readers, "not_run": not_run, "left_out": left_out, "reading": None, "whole": None,
            "skim": None, "document": document}
    if document.suffix.lower() != ".pdf" and redteam_read.file_problem(document) is None:
        reading = redteam_read.read(document)
        data["reading"] = reading
        data["whole"] = _words(reading.paragraphs) * TOKENS_PER_WORD
        data["skim"] = _words(redteam_read.skim(reading)[0]) * TOKENS_PER_WORD
    return data


def cost_range(data):
    """(low, high) tokens for the reviewers as separate agents, and the check after them."""
    whole = data["whole"] or 0
    skim = data["skim"] or 0
    reading = sum(skim if skims else whole for _, skims in data["readers"])
    count = len(data["readers"])
    check = whole + count * CHECK_PER_REVIEWER
    return count * START_UP_LOW + reading + check, count * START_UP_HIGH + reading + check


def plan(document, folder):
    data = plan_data(document, folder)
    reading = data["reading"]
    lines = []
    if Path(document).suffix.lower() == ".pdf":
        lines.append(f"The plan for {Path(document).name}: a PDF. Claude reads it page by page and saves its text "
                     f"first; count about {TOKENS_PER_PAGE} tokens a page for each reviewer that reads it.")
    elif reading is None:
        lines.append(redteam_read.file_problem(document))
    else:
        words = _words(reading.paragraphs)
        rows = sum(1 for p in reading.paragraphs if p.kind == "table")
        pictures = (f"{reading.pictures} picture{'' if reading.pictures == 1 else 's'} to write out first"
                    if reading.pictures else "no pictures")
        lines.append(f"{reading.name}, before the review: about {about(words)} words, roughly "
                     f"{about(data['whole'])} tokens; {rows} table rows; {pictures}.")
    where = "the plugin's own" if Path(folder).resolve() == PLUGIN_REVIEWERS else "your own"
    try:
        shown = Path(folder).resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:  # outside the working folder, as an installed plugin's own reviewers are
        shown = str(folder)
    lines.append(f"Reviewers from {shown} ({where}).")
    lines += ["", "Each reviewer works alone, with nothing but the document and its own brief:"]
    for b, skims in data["readers"]:
        size = f" (about {about(data['skim'] / TOKENS_PER_WORD)} words)" if skims and data["skim"] else ""
        lines.append(f"- {b.name}: {READS[1] + size if skims else READS[0]}")
    if not data["readers"]:
        lines.append("- none: every brief is left out or not filled in")
    if data["not_run"]:
        lines += ["", "Not run:"] + [f"- {line}" for line in data["not_run"]]
    if data["left_out"]:
        lines += ["", "Left out: " + "; ".join(data["left_out"])]
    count = len(data["readers"])
    lines.append("")
    if reading is not None:
        low, high = cost_range(data)
        lines.append(f"Rough cost as separate agents: about {about(low)} to {about(high)} tokens for {count} "
                     f"reviewer{'' if count == 1 else 's'} and the check (setting up each agent takes roughly "
                     f"{about(START_UP_LOW)} to {about(START_UP_HIGH)} tokens, before the document is read).")
    else:
        lines.append(f"Rough cost as separate agents: about {about(START_UP_LOW)} to {about(START_UP_HIGH)} tokens "
                     f"for each of the {count} reviewers' set-up, plus the pages each reads, plus the check.")
    lines.append("The cheaper route, one after another in one conversation, reads the document once, but each "
                 "reviewer then has the earlier reviewers' points in view.")
    return lines


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    folder = None
    if "--reviewers" in args:
        at = args.index("--reviewers")
        if at + 1 >= len(args):
            print("--reviewers needs a folder")
            return 2
        folder = args[at + 1]
        del args[at:at + 2]
    if len(args) != 1:
        print("usage: redteam_plan.py <document> [--reviewers <folder>]")
        return 2
    document = Path(args[0])
    if not document.is_file():
        print(f"{Path(document).as_posix()}: no such file")
        return 2
    folder = reviewers_folder(folder)
    if not folder.is_dir():
        print(f"{Path(folder).as_posix()}: no such folder of reviewers")
        return 2
    for line in plan(document, folder):
        print(line)
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
