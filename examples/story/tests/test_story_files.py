"""Checks on the made-up story in examples/story, which the red team's demo and the gallery share.

The memo's sources, the memo in Word, the question's facts, and the files the story's README lists.
"""

import re
from pathlib import Path

import pytest

STORY = Path(__file__).resolve().parents[1]


def read(path):
    return path.read_text(encoding="utf-8")


def svg_problems(text):
    """What in an SVG would carry metadata or a link out."""
    problems = []
    for marker in ("<metadata", "<!--", "inkscape", "sodipodi", "xlink", "<image"):
        if marker in text:
            problems.append(marker)
    links = set(re.findall(r"https?://[^\"'\s>]+", text)) - {"http://www.w3.org/2000/svg"}
    problems.extend(sorted(links))
    return problems


# The looks


# The logos


# The sources

SOURCE_HEADING = re.compile(r"^### ([SD]\d+)\. (.+)$", re.M)
MARKER = re.compile(r"\[(S\d+)\]")
STORY_MARKDOWN = sorted(p for p in STORY.rglob("*.md") if "tests" not in p.parts)


def sources():
    """Each entry in sources.md, by its id (S1, D01), as the text of its entry."""
    text = read(STORY / "sources.md")
    found = list(SOURCE_HEADING.finditer(text))
    entries = {}
    for i, match in enumerate(found):
        end = found[i + 1].start() if i + 1 < len(found) else len(text)
        entries[match.group(1)] = text[match.end():end].split("\n## ", 1)[0]
    return entries


def field(entry, name):
    match = re.search(rf"^- {name}: (.+)$", entry, re.M)
    return match.group(1).strip() if match else None


def test_sources_md_lists_the_sources():
    entries = sources()
    assert any(key.startswith("S") for key in entries)
    assert any(key.startswith("D") for key in entries)


def test_every_source_has_its_publisher_date_link_and_licence():
    missing = []
    for key, entry in sources().items():
        for name in ("Publisher", "Date", "URL", "Licence"):
            if not field(entry, name):
                missing.append(f"{key}: no {name}")
        url = field(entry, "URL") or ""
        if url and not url.startswith("https://"):
            missing.append(f"{key}: the link is not https")
    assert not missing, "\n".join(missing)


def test_sources_md_gives_the_wording_each_licence_asks_for():
    text = read(STORY / "sources.md")
    assert "Contains public sector information licensed under the Open Government Licence v3.0" in text
    assert "Supported by National Energy SO Open Data" in text
    assert "Crown copyright" in text


@pytest.mark.parametrize("path", STORY_MARKDOWN, ids=lambda p: str(p.relative_to(STORY)))
def test_every_source_marker_is_in_sources_md(path):
    known = set(sources())
    unknown = sorted(set(MARKER.findall(read(path))) - known)
    assert not unknown, f"{path.name} cites sources not in sources.md: {unknown}"


def test_every_fact_cites_a_source():
    facts = re.findall(r"^\*\*(F\d\d)\.\*\* (.+)$", read(STORY / "facts.md"), re.M)
    assert len(facts) >= 30
    uncited = [key for key, line in facts if not MARKER.search(line)]
    assert not uncited, f"facts with no source: {uncited}"


# The memo


def memo_body():
    """The memo up to its list of sources."""
    return read(STORY / "memo.md").split("\n## Sources", 1)[0]


def blocks(text):
    """Paragraphs, lists and tables: the text between blank lines."""
    return [block for block in re.split(r"\n\s*\n", text) if block.strip()]


def test_memo_is_board_length():
    words = len(re.findall(r"[A-Za-z0-9£%.,/]+", memo_body()))
    assert 1500 <= words <= 2500, f"the memo is {words} words"


def test_every_source_the_memo_cites_says_which_figures():
    entries = sources()
    cited = set(MARKER.findall(read(STORY / "memo.md")))
    without = sorted(key for key in cited if not field(entries[key], "In the memo"))
    assert not without, f"sources cited in the memo with no 'In the memo' line: {without}"


def test_every_sourced_figure_sits_next_to_its_source():
    """Each figure sources.md says the memo takes from a source is in a paragraph citing it."""
    memo_blocks = blocks(memo_body())
    missing = []
    for key, entry in sources().items():
        figures = re.findall(r"`([^`]+)`", field(entry, "In the memo") or "")
        citing = [block for block in memo_blocks if f"[{key}]" in block]
        for figure in figures:
            if not any(figure in block for block in citing):
                missing.append(f"{key}: {figure}")
    assert not missing, "figures not found next to their source:\n" + "\n".join(missing)


def test_the_answer_key_lists_five_faults_found_in_the_memo():
    key = read(STORY / "memo-faults.md")
    faults = re.findall(r"^## Fault (\d)\. (.+)$", key, re.M)
    assert [number for number, _ in faults] == ["1", "2", "3", "4", "5"]
    memo = read(STORY / "memo.md")
    quotes = re.findall(r"^- The memo says: `([^`]+)`$", key, re.M)
    assert len(quotes) >= 5, "each fault quotes the memo"
    absent = [quote for quote in quotes if quote not in memo]
    assert not absent, f"quoted in the key but not in the memo: {absent}"


def test_memo_docx_is_made_from_the_memo_and_names_no_one():
    import zipfile

    allowed = {
        line.strip() for line in read(STORY.parents[1] / "tools" / "sanitise" / "allowed-properties.txt").splitlines()
        if line.strip() and not line.startswith("#")
    }
    with zipfile.ZipFile(STORY / "memo.docx") as docx:
        names = docx.namelist()
        assert not any(name.startswith("customXml/") for name in names)
        if "docProps/custom.xml" in names:  # pandoc writes it empty
            assert b"<property" not in docx.read("docProps/custom.xml"), "memo.docx has custom properties"
        props = ""
        for part in ("docProps/core.xml", "docProps/app.xml"):
            if part in names:
                props += docx.read(part).decode("utf-8")
        body = docx.read("word/document.xml").decode("utf-8")
    for tag in ("dc:creator", "cp:lastModifiedBy", "dc:title", "dc:subject", "cp:keywords",
                "dc:description", "Company", "Manager"):
        for value in re.findall(rf"<{tag}[^>]*>([^<]*)</{tag}>", props):
            assert not value.strip() or value.strip() in allowed, f"memo.docx {tag} is not allowed"
    text = re.sub(r"<[^>]+>", "", body)
    for heading in re.findall(r"^## (.+)$", read(STORY / "memo.md"), re.M):
        assert heading in text, f"memo.docx lacks the heading '{heading}': make it again with pandoc"
    assert COVER_LINE in text, "memo.docx lacks the cover line: make it again with pandoc"


# On the memo's cover, in Trinops' own words: the firms' names are made up.
COVER_LINE = "Firm name made up for demo, to keep real clients private."


def test_the_memo_s_cover_note_opens_with_the_cover_line_on_its_ninth_line():
    """The note keeps its line, so every line below it stays put; the rest of the note keeps its own italic mark,
    so every quote of it the red team's demo saved is still word for word."""
    lines = read(STORY / "memo.md").splitlines()
    assert lines[8].startswith("*" + COVER_LINE + "* *Made up for the Trinops demo story."), lines[8][:80]
    assert lines[8].endswith("*") and lines[7] == lines[9] == ""
    assert lines[10] == "## 1. Summary"


# What the later steps run on


def test_the_question_draws_on_facts_that_exist():
    facts = set(re.findall(r"^\*\*(F\d\d)\.\*\*", read(STORY / "facts.md"), re.M))
    named = set(re.findall(r"\b(F\d\d)\b", read(STORY / "question.md")))
    assert named, "question.md names no facts"
    assert named <= facts, f"facts named but not in facts.md: {sorted(named - facts)}"


# The README and the links between the files

LINK = re.compile(r"\]\(([^)\s]+)\)")


def relative_links(path):
    return [target for target in LINK.findall(read(path)) if not re.match(r"[a-z]+:", target)]


def test_every_file_the_readme_lists_exists():
    readme = STORY / "README.md"
    listed = relative_links(readme)
    assert len(listed) >= 10, "the README links to too few files"
    missing = [target for target in listed if not (STORY / target.split("#")[0]).exists()]
    assert not missing, f"the README lists files that do not exist: {missing}"


def test_the_readme_lists_every_file_and_folder_of_the_story():
    listed = {target.split("#")[0].rstrip("/") for target in relative_links(STORY / "README.md")}
    unlisted = [
        path.name for path in sorted(STORY.iterdir())
        if path.name not in {"README.md", "tests", "__pycache__"} and not path.name.startswith(".")
        and path.name not in listed
    ]
    assert not unlisted, f"in the story but not in its README: {unlisted}"


@pytest.mark.parametrize("path", STORY_MARKDOWN, ids=lambda p: str(p.relative_to(STORY)))
def test_every_link_between_the_story_files_resolves(path):
    broken = [t for t in relative_links(path) if not (path.parent / t.split("#")[0]).resolve().exists()]
    assert not broken, f"{path.name} links to files that do not exist: {broken}"


