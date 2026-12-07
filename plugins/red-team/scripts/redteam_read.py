"""Turns a document into the red team's reading: one text file in reading order, each line numbered, no word lost.

  python3 scripts/redteam_read.py <document> <run>/reading.md
  python3 scripts/redteam_read.py --skim <run>/reading.md <run>/skim.md

The first command reads a Word file (.docx), Markdown (.md) or plain text (.txt) and writes the reading: one
numbered line for each paragraph, heading ("[3] ## Costs") and table row ("[8] | Fit-out | 0.7 |"). Every reviewer
reads it and every quote is checked against it. Its first line notes the document's name, its fingerprint (sha256)
and when it was read, so the list can show the document was never changed.

From a Word file it also keeps text boxes, footnotes and endnotes (as [^1] where they are cited, and their words
at the end), leaves out tracked deletions, counts the working marks still in it (comments, tracked changes,
highlights), and saves each picture next to the reading, marked by a line in the place it appears. Claude then looks
at each picture and writes out what it shows under that line, as "[9 picture 1] ...", so the reviewers see what the
pictures show.

A PDF is not read here: Claude reads it page by page and saves its text as Markdown (SKILL.md says how), then
gives that file to this script.

The second command writes the skim version, for the reviewer with ten minutes: the summary and the conclusion
whole, and from every other section its heading and first line, all with their line numbers from the reading.

The document is only ever read. Standard library only (Python 3.9 or later).
"""
import datetime
import hashlib
import io
import os
import posixpath
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
V = "{urn:schemas-microsoft-com:vml}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
RELATIONSHIP = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"
BODY_PART = "word/document.xml"

PDF_MESSAGE = ("this script doesn't open PDFs. Go through it page by page yourself and save the text in the run folder "
               "as document.md, in Markdown: headings as # lines, paragraphs with a blank line between them, table "
               "rows as lines with | between the cells, every word kept, and each chart or picture described in "
               "words at the place it appears. Then give document.md to this script")
OLD_WORD = ("a Word format this script can't read (an old .doc, or a locked file): open it in Word, use Save As to "
            "make a .docx, and give that instead")
LOCK_FILE = "a lock file, which Word leaves next to a document while it is open, not the document: give the document"
NOT_WORD = "this can't be opened as a Word file (it may be damaged, or protected by a password): save it again as .docx"
OTHER = "the red team can't read this kind of file: it takes Word (.docx), PDF, Markdown (.md) and plain text (.txt)"
TEXT_ENDINGS = (".md", ".markdown", ".txt")

# Elements that can hold a paragraph's runs: links, tracked insertions, fields and content controls. Tracked
# deletions (w:del, w:moveFrom) are left out on purpose, as their words have been taken out of the document.
WRAPPERS = {f"{W}{tag}" for tag in ("hyperlink", "smartTag", "ins", "moveTo", "fldSimple", "sdt", "sdtContent",
                                    "customXml", "dir", "bdo")}
HEADING_NAME = re.compile(r"^heading (\d)$")
MAX_LEVEL = 6
MARKS = ("comments", "tracked insertions", "tracked deletions", "highlights")

HEAD = re.compile(r"^<!-- red-team reading \| document: (.*) \| lines: (\d+) \| pictures: (\d+) \| "
                  r"sha256: ([0-9a-f]{64}) \| read: (\d{4}-\d\d-\d\d \d\d:\d\d) \| source: (.*) -->$")
MARKS_LINE = re.compile(r"^<!-- working marks: (.*) -->$")
MARK_COUNT = re.compile(r"(\d+) (comment|tracked insertion|tracked deletion|highlight)s?")
LINE = re.compile(r"^\[(\d+)\] (.*)$")
WRITTEN_OUT = re.compile(r"^\[(\d+) picture (\d+)\] (.*)$")
PICTURE_MARK = re.compile(r"\[picture (\d+): [^\]]+\]")
HEADING_LINE = re.compile(r"^(#{1,6}) \S")
NEW_BLOCK = re.compile(r"^(#{1,6}\s|[-*+]\s|\d+[.)]\s|\|)")
DIVIDER = re.compile(r"^\|?[\s:|-]+\|?$")  # a Markdown table's divider row: no words

# The skim
WHOLE = re.compile(r"\b(summary|conclusions?|recommendations?)\b", re.I)
WHOLE_TITLE = re.compile(r"^(executive summary|summary|conclusions?|recommendations?)$", re.I)
SUMMARY = re.compile(r"\bsummary\b", re.I)
TITLE_WORDS = 10
TITLE_RUN = 3  # past this many title-like lines in a row, they are a list set out as lines, not headings
OPENING_LINES = 5
OPENING_WORDS = 200
LAST_LINES = 3
NUMBERING = re.compile(r"^(?:\d+(?:\.\d+)*\.?|[A-Z]\.)\s+")  # "3 ", "3.2 ", "A. " before a title's words
SKIM_HEAD = "<!-- red-team skim of {name} | {route} -->"


@dataclass
class Paragraph:
    number: int
    text: str  # the line as the reading shows it: a heading with its #s, a table row between | marks
    kind: str = "text"  # text, heading, table, or picture (Claude's description written under a picture)
    level: int = 0
    picture: int = 0


@dataclass
class Reading:
    name: str
    sha256: str
    read: str
    source: str  # the document's path: in full when read, relative to the reading's folder once saved
    paragraphs: list = field(default_factory=list)
    pictures: int = 0
    marks: dict = field(default_factory=dict)  # Word only
    base: Path = None  # the reading file's folder, once parsed

    def source_path(self):
        path = Path(self.source)
        if not path.is_absolute() and self.base is not None:
            path = self.base / path
        return path.resolve()

    def lines(self):
        """{line number: [the line's words, then any lines written out under it]}."""
        out = {}
        for p in self.paragraphs:
            out.setdefault(p.number, []).append(p.text)
        return out


def write_text(path, text):
    """Writes UTF-8 with plain line endings on every system (Python 3.9 has no newline= on Path.write_text)."""
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def file_problem(path):
    """A line saying why a document can't be read here, or None."""
    path = Path(path)
    if not path.is_file():
        return f"{path}: no such file"
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return f"{path.name}: {PDF_MESSAGE}"
    if suffix in TEXT_ENDINGS:
        return None
    if path.name.startswith("~$"):
        return f"{path.name}: {LOCK_FILE}"
    if suffix in (".doc", ".docm", ".dotx", ".rtf", ".odt"):
        return f"{path.name}: {OLD_WORD}"
    if suffix != ".docx":
        return f"{path.name}: {OTHER}"
    try:
        with zipfile.ZipFile(path) as z:
            if BODY_PART in z.namelist():
                return None
    except (zipfile.BadZipFile, OSError):
        pass
    return f"{path.name}: {NOT_WORD}"


# Markdown and text

def _read_text(text):
    blocks = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        if not line:
            blocks.append(None)
        elif line.startswith("|") and DIVIDER.match(line):
            continue
        elif blocks and blocks[-1] is not None and not NEW_BLOCK.match(line) \
                and not HEADING_LINE.match(blocks[-1]) and not blocks[-1].startswith("|"):
            blocks[-1] += " " + line
        else:
            blocks.append(line)
    return [_paragraph(i, text) for i, text in enumerate((b for b in blocks if b), 1)]


def _paragraph(number, text):
    heading = HEADING_LINE.match(text)
    if heading:
        return Paragraph(number, text, "heading", len(heading.group(1)))
    return Paragraph(number, text, "table" if text.startswith("|") else "text")


# Word

def _relationships(z, part):
    folder, base = posixpath.split(part)
    rels = posixpath.join(folder, "_rels", base + ".rels")
    if rels not in z.namelist():
        return {}
    out = {}
    for rel in ET.fromstring(z.read(rels)).iter(RELATIONSHIP):
        if rel.get("TargetMode") == "External":
            continue
        target = rel.get("Target", "")
        out[rel.get("Id", "")] = target.lstrip("/") if target.startswith("/") else posixpath.normpath(
            posixpath.join(folder, target))
    return out


def _outline_level(element):
    value = element.get(f"{W}val", "")
    return min(int(value) + 1, MAX_LEVEL) if value.isdigit() and int(value) <= 8 else 0


def _heading_styles(z):
    """({style id: heading level}, the ids named as headings): from the style's name (Title, heading 1 to 6), or
    failing that from an outline level, its own or inherited from its base style, the closest one counting."""
    if "word/styles.xml" not in z.namelist():
        return {}, set()
    named, outline, based = {}, {}, {}
    for style in ET.fromstring(z.read("word/styles.xml")).iter(f"{W}style"):
        sid = style.get(f"{W}styleId", "")
        name_element = style.find(f"{W}name")
        name = (name_element.get(f"{W}val", "") if name_element is not None else "").strip().lower()
        found = HEADING_NAME.match(name)
        if found:
            named[sid] = min(int(found.group(1)), MAX_LEVEL)
        elif name == "title":
            named[sid] = 1
        level = style.find(f"{W}pPr/{W}outlineLvl")
        if level is not None:
            outline[sid] = _outline_level(level)
        parent = style.find(f"{W}basedOn")
        if parent is not None:
            based[sid] = parent.get(f"{W}val", "")
    levels = dict(named)
    for sid in set(outline) | set(based):
        if sid in named:
            continue
        at, seen = sid, set()
        while at and at not in seen and at not in outline and at not in named:
            seen.add(at)
            at = based.get(at)
        level = outline.get(at, named.get(at, 0)) if at and at not in seen else 0
        if level:
            levels[sid] = level
    return levels, set(named)


def _runs(element):
    """A paragraph's own runs, through links, fields and tracked insertions; not a text box's, which has its own."""
    for child in element:
        if child.tag == f"{W}r":
            yield child
        elif child.tag in WRAPPERS:
            yield from _runs(child)


def _pictures_in(element):
    """Each picture's relationship id in a run, listed once (skipping the fallback copy kept for older Word)."""
    found = []
    for child in element:
        if child.tag in (f"{MC}Fallback", f"{W}txbxContent"):
            continue
        if child.tag == f"{A}blip" and child.get(f"{R}embed"):
            found.append(child.get(f"{R}embed"))
        elif child.tag == f"{V}imagedata" and child.get(f"{R}id"):
            found.append(child.get(f"{R}id"))
        found += _pictures_in(child)
    return found


def _paragraphs_in(element):
    for child in element:
        if child.tag == f"{MC}Fallback":
            continue
        if child.tag == f"{W}p":
            yield child
        yield from _paragraphs_in(child)


def _own(element, tag):
    """The direct rows of a table, or cells of a row, skipping any nested table's."""
    for child in element:
        if child.tag == f"{MC}Fallback":
            continue
        if child.tag == tag:
            yield child
        elif child.tag != f"{W}tbl":
            yield from _own(child, tag)


def _notes(z, part, tag):
    """{note id: its words} of a footnotes or endnotes part, separators left out."""
    if part not in z.namelist():
        return {}
    out = {}
    for note in ET.fromstring(z.read(part)).iter(f"{W}{tag}"):
        if note.get(f"{W}type") in ("separator", "continuationSeparator", "continuationNotice"):
            continue
        words = " ".join(" ".join("".join(t.text or "" for t in p.iter(f"{W}t")).split())
                         for p in note.iter(f"{W}p")).strip()
        if words:
            out[note.get(f"{W}id", "")] = words
    return out


def _read_word(data):
    """(paragraphs, [(picture number, part name, bytes)], marks) of a Word file's body."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = set(z.namelist())
        body = ET.fromstring(z.read(BODY_PART)).find(f"{W}body")
        targets = _relationships(z, BODY_PART)
        levels, named = _heading_styles(z)
        media = {rid: z.read(part) for rid, part in targets.items() if part in names and part.startswith("word/media/")}
        footnotes = _notes(z, "word/footnotes.xml", "footnote")
        endnotes = _notes(z, "word/endnotes.xml", "endnote")
    pictures, lines, cited = [], [], []  # cited: (mark, words) of each note, in the order the body cites them

    def note(kind, nid):
        source = footnotes if kind == "foot" else endnotes
        if nid not in source:
            return ""
        mark = f"[^{len([c for c in cited if c[0].startswith('[^' + ('e' if kind == 'end' else ''))]) + 1}]" \
            if kind == "foot" else f"[^e{len([c for c in cited if c[0].startswith('[^e')]) + 1}]"
        cited.append((mark, source[nid]))
        return mark

    def pieces(p):
        """What a paragraph holds, in order: ("text", words) or ("picture", its number)."""
        out, words = [], []
        for r in _runs(p):
            for child in r:
                if child.tag == f"{W}t":
                    words.append(child.text or "")
                elif child.tag in (f"{W}tab", f"{W}br", f"{W}cr"):
                    words.append(" ")
                elif child.tag == f"{W}noBreakHyphen":
                    words.append("-")
                elif child.tag == f"{W}footnoteReference":
                    words.append(note("foot", child.get(f"{W}id", "")))
                elif child.tag == f"{W}endnoteReference":
                    words.append(note("end", child.get(f"{W}id", "")))
            for rid in _pictures_in(r):
                if rid in media:
                    pictures.append((len(pictures) + 1, targets[rid], media[rid]))
                    out.append(("text", "".join(words)))
                    words = []
                    out.append(("picture", len(pictures)))
        out.append(("text", "".join(words)))
        return [(kind, " ".join(value.split()) if kind == "text" else value) for kind, value in out
                if kind == "picture" or value.strip()]

    def paragraph(p):
        style = p.find(f"{W}pPr/{W}pStyle")
        sid = style.get(f"{W}val", "") if style is not None else ""
        level = levels.get(sid, 0)
        own_outline = p.find(f"{W}pPr/{W}outlineLvl")
        if own_outline is not None and sid not in named:
            level = _outline_level(own_outline)
        for kind, value in pieces(p):
            if kind == "picture":
                lines.append(Paragraph(0, f"\x00{value}\x00", "text"))
            elif level:
                lines.append(Paragraph(0, "#" * level + " " + value, "heading", level))
            else:
                lines.append(Paragraph(0, value, "text"))

    def row(tr):
        cells = []
        for tc in _own(tr, f"{W}tc"):
            parts = []
            for p in _paragraphs_in(tc):
                parts += [value if kind == "text" else f"\x00{value}\x00" for kind, value in pieces(p)]
            cells.append(" ".join(parts))
        if any(cells):
            lines.append(Paragraph(0, "| " + " | ".join(cells) + " |", "table"))

    def walk(element):
        for child in element:
            if child.tag == f"{MC}Fallback":
                continue
            if child.tag == f"{W}p":
                paragraph(child)
                walk(child)  # a text box's paragraphs, after the paragraph that holds it
            elif child.tag == f"{W}tbl":
                for tr in _own(child, f"{W}tr"):
                    row(tr)
            else:
                walk(child)

    marks = dict.fromkeys(MARKS, 0)
    if body is not None:
        walk(body)
        marks["comments"] = sum(1 for _ in body.iter(f"{W}commentReference"))
        marks["tracked insertions"] = sum(1 for _ in body.iter(f"{W}ins"))
        marks["tracked deletions"] = sum(1 for _ in body.iter(f"{W}del"))
        marks["highlights"] = sum(1 for r in body.iter(f"{W}r") if r.find(f"{W}rPr/{W}highlight") is not None)
    lines += [Paragraph(0, f"{mark}: {words}") for mark, words in cited]
    for number, line in enumerate(lines, 1):
        line.number = number
    return lines, pictures, marks


def read(path, pictures=None):
    """The Reading of a document. A Word file's pictures are saved in the folder `pictures`, when given."""
    path = Path(path)
    data = path.read_bytes()
    reading = Reading(path.name, hashlib.sha256(data).hexdigest(), now(), str(path.resolve()))
    if path.suffix.lower() == ".docx":
        lines, found, marks = _read_word(data)
        folder = Path(pictures) if pictures else None
        names = {}
        for number, part, picture in found:
            file_name = f"picture-{number}{posixpath.splitext(part)[1].lower()}"
            names[number] = f"{folder.name}/{file_name}" if folder else file_name
            if folder:
                folder.mkdir(parents=True, exist_ok=True)
                (folder / file_name).write_bytes(picture)
        for line in lines:
            line.text = re.sub("\x00(\\d+)\x00", lambda m: f"[picture {m.group(1)}: {names[int(m.group(1))]}]",
                               line.text)
        reading.paragraphs, reading.pictures, reading.marks = lines, len(found), marks
    else:
        reading.paragraphs = _read_text(data.decode("utf-8-sig"))
    return reading


# The reading file

def _plural(count, word):
    """"1 comment", "2 comments": word is the singular, or the plural ending in s."""
    word = word[:-1] if word.endswith("s") else word
    return f"{count} {word}{'' if count == 1 else 's'}"


def render(reading, source=None):
    own = sum(1 for p in reading.paragraphs if p.kind != "picture")
    lines = [f"<!-- red-team reading | document: {reading.name} | lines: {own} | pictures: {reading.pictures} | "
             f"sha256: {reading.sha256} | read: {reading.read} | source: {source or reading.source} -->"]
    if reading.marks:
        lines.append("<!-- working marks: " + ", ".join(_plural(reading.marks.get(k, 0), k) for k in MARKS) + " -->")
    for p in reading.paragraphs:
        lines.append(f"[{p.number} picture {p.picture}] {p.text}" if p.kind == "picture" else f"[{p.number}] {p.text}")
    return "\n".join(lines) + "\n"


def save(reading, out):
    """Writes the reading, naming the document by its path relative to the reading's folder where it can."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        source = Path(os.path.relpath(Path(reading.source).resolve(), out.parent.resolve())).as_posix()
    except ValueError:  # another drive, on Windows
        source = reading.source
    write_text(out, render(reading, source))


def parse(text, path=None):
    """The Reading a reading file holds, with the lines Claude wrote out under its pictures."""
    lines = text.replace("\r\n", "\n").split("\n")
    head = HEAD.match(lines[0]) if lines else None
    if not head:
        raise ValueError("this is not a reading made by redteam_read.py: its first line lacks the note that script "
                         "puts there")
    reading = Reading(head.group(1), head.group(4), head.group(5), head.group(6), pictures=int(head.group(3)),
                      base=Path(path).resolve().parent if path else None)
    for line in lines[1:]:
        marks = MARKS_LINE.match(line)
        if marks:
            reading.marks = {kind + "s": int(count) for count, kind in MARK_COUNT.findall(marks.group(1))}
            continue
        written = WRITTEN_OUT.match(line)
        if written:
            reading.paragraphs.append(Paragraph(int(written.group(1)), written.group(3), "picture",
                                                picture=int(written.group(2))))
            continue
        numbered = LINE.match(line)
        if numbered:
            reading.paragraphs.append(_paragraph(int(numbered.group(1)), numbered.group(2)))
    return reading


def load(path):
    path = Path(path)
    return parse(path.read_text(encoding="utf-8"), path)


def pictures_to_write(reading):
    """[(picture number, its line, the heading above it)] for each picture marked in the reading."""
    found, heading = [], ""
    for p in reading.paragraphs:
        if p.kind == "heading":
            heading = p.text.lstrip("#").strip()
        elif p.kind != "picture":
            found += [(int(n), p.number, heading) for n in PICTURE_MARK.findall(p.text)]
    return found


def not_written_out(reading):
    written = {p.picture for p in reading.paragraphs if p.kind == "picture"}
    return [(n, line) for n, line, _ in pictures_to_write(reading) if n not in written]


# Comparing words, for the quote checks

QUOTE_MARKS = {"\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'", "\u201c": '"', "\u201d": '"',
               "\u201e": '"', "\u00a0": " ", "\u202f": " "}
ITALIC = re.compile(r"(?<!\w)([*_])(?!\s)(.+?)(?<!\s)\1(?!\w)")


def plain(text, italics=True):
    """Text ready to compare: curly quote marks made straight, bold marks and extra spacing dropped, and italic marks
    dropped too unless italics is False (so a quote that kept a stray * still matches)."""
    text = str(text)
    for mark, straight in QUOTE_MARKS.items():
        text = text.replace(mark, straight)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    if italics:
        text = ITALIC.sub(r"\2", text)
    return " ".join(text.split())


def contains(words, text):
    """Whether a quote's words stand in a text, compared plain, with or without italic marks."""
    return plain(words) in plain(text) or plain(words, False) in plain(text, False)


def found_near(words, line, reading, near=3):
    """Whether words stand in the reading within `near` lines of the line cited."""
    lines = reading.lines()
    text = " ".join(t for n in range(line - near, line + near + 1) for t in lines.get(n, []))
    return contains(words, text)


def whole_text(reading):
    return " ".join(p.text for p in reading.paragraphs)


# The skim

def _bare(text):
    return NUMBERING.sub("", text.lstrip("#").strip()).strip()


def _title_like(p):
    if p.kind != "text":
        return False
    text = p.text.strip()
    if text.startswith(("-", "*", "+", "[", "|")) or text.endswith((".", ",", ";", ":", "?", "!")):
        return False
    return any(c.isalpha() for c in text) and len(_bare(text).split()) <= TITLE_WORDS


def _sections(own):
    """({line number: level} of the lines that head sections, how they were found)."""
    heads = {p.number: p.level for p in own if p.kind == "heading"}
    if len(heads) > 1:
        return heads, "headings"
    run, found = 0, {}
    for i, p in enumerate(own):
        if _title_like(p):
            run += 1
            if run == 1:
                found[p.number] = 1 if i == 0 else 2
        else:
            run = 0
    if len(found) > 1:
        return found, "title-like lines (the document has no headings)"
    return {}, "first and last lines (the document has no headings or title-like lines)"


def skim(reading):
    """(the lines kept, in reading order, the route line saying how the sections were found)."""
    own = [p for p in reading.paragraphs if p.kind != "picture"]
    if not own:
        return [], "Route: empty document"
    heads, how = _sections(own)
    kept, notes = set(), []
    index = {p.number: i for i, p in enumerate(own)}
    if not heads:
        kept.update(p.number for p in own[:OPENING_LINES] + own[-LAST_LINES:])
        notes.append("no sections found: the first and last lines kept")
    else:
        kept.add(own[0].number)
        start = 1 if own[0].number in heads else 0
        words = 0
        for p in own[start:start + OPENING_LINES]:
            if p.number in heads:
                break
            words += len(p.text.split())
            if words > OPENING_WORDS and kept - {own[0].number}:
                break
            kept.add(p.number)
        summary = conclusion = None
        is_whole = WHOLE if how == "headings" else WHOLE_TITLE
        for number, level in heads.items():
            kept.add(number)
            at = index[number]
            if number != own[0].number and is_whole.search(_bare(own[at].text)):
                end = at + 1
                while end < len(own) and not (own[end].number in heads and heads[own[end].number] <= level):
                    kept.add(own[end].number)
                    end += 1
                span = f"under \"{_bare(own[at].text)}\" (lines {number} to {own[end - 1].number})"
                if SUMMARY.search(own[at].text):
                    summary = summary or span
                else:
                    conclusion = span
            elif at + 1 < len(own) and own[at + 1].number not in heads:
                kept.add(own[at + 1].number)
        notes.append(f"summary: kept whole {summary}" if summary
                     else "no section is called a summary: the opening stands in for it")
        notes.append(f"conclusion: kept whole {conclusion}" if conclusion
                     else "no section is called a conclusion or recommendation")
    out = [p for p in reading.paragraphs if p.number in kept]
    return out, f"Route: {how}; " + "; ".join(notes)


# The commands

def _make_reading(source, out):
    problem = file_problem(source)
    if problem:
        print(problem)
        return 2
    out = Path(out)
    reading = read(source, pictures=out.parent / f"{out.stem}-pictures")
    save(reading, out)
    own = sum(1 for p in reading.paragraphs if p.kind == "heading")
    print(f"{Path(out).as_posix()}: {len(reading.paragraphs)} lines, {own} headings, "
          f"{sum(1 for p in reading.paragraphs if p.kind == 'table')} table rows, {_plural(reading.pictures, 'picture')}")
    if reading.marks:
        print("Working marks still in the document: "
              + ", ".join(_plural(reading.marks.get(k, 0), k) for k in MARKS))
    for number, line, heading in pictures_to_write(reading):
        print(f"Picture {number}, line {line}" + (f", under \"{heading}\"" if heading else "")
              + f": describe it under its line, starting [{line} picture {number}] ...")
    print("OK")
    return 0


def _make_skim(reading_path, out):
    reading_path = Path(reading_path)
    if not reading_path.is_file():
        print(f"{Path(reading_path).as_posix()}: no such file")
        return 2
    try:
        reading = load(reading_path)
    except ValueError as error:
        print(error)
        return 2
    missing = not_written_out(reading)
    if missing:
        for number, line in missing:
            print(f"picture {number} (line {line}) is not written out yet: add [{line} picture {number}] lines "
                  "under its line in the reading first")
        return 1
    kept, route = skim(reading)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = [SKIM_HEAD.format(name=reading_path.name, route=route)]
    lines += [f"[{p.number} picture {p.picture}] {p.text}" if p.kind == "picture" else f"[{p.number}] {p.text}"
              for p in kept]
    write_text(out, "\n".join(lines) + "\n")
    words = sum(len(p.text.split()) for p in kept)
    print(f"{Path(out).as_posix()}: {len(kept)} of {len(reading.paragraphs)} lines, about {words} words")
    print(route)
    print("OK")
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) == 3 and args[0] == "--skim":
        return _make_skim(args[1], args[2])
    if len(args) == 2 and not args[0].startswith("--"):
        return _make_reading(args[0], args[1])
    print("usage: redteam_read.py <document> <run>/reading.md\n"
          "       redteam_read.py --skim <run>/reading.md <run>/skim.md")
    return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
