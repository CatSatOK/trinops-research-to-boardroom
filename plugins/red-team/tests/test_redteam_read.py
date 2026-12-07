"""Tests for redteam_read.py: a document turned into the numbered reading the reviewers read and quote.

Every document here is made up (Northwind Partners, Jane Example). Word files are built in memory.
"""
import hashlib
import io
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import redteam_read as rr  # noqa: E402

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
MC_NS = "http://schemas.openxmlformats.org/markup-compatibility/2006"

MEMO = """# Northwind Partners: the case for a second office

**A note to the partners**

## Summary

We recommend opening a second office in Leeds.
It pays back in three years.

- It costs £1.2m to open.
- It adds twelve consultants.

## The market

Demand for advice in the region grew 5% last year.
Most of it came from mid-sized firms.

| Item | £m |
|---|---:|
| Fit-out | 0.7 |
| Staff | 0.5 |
| **Total** | **1.2** |

## Conclusion

Open the office in 2027.
"""


FIXED_TIME = (2026, 1, 1, 0, 0, 0)  # every part's time in the zip, so the same call gives the same bytes


def _put(z, name, data):
    """One part of a zip, at the fixed time rather than the clock's, and made by the same system on any machine."""
    info = zipfile.ZipInfo(name, FIXED_TIME)
    info.create_system = 3
    z.writestr(info, data)


def docx(body, styles="", rels="", media=None, footnotes="", comments=False):
    """A Word file's bytes: the body's XML inside a document, with optional styles, relationships and parts."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        _put(z, "[Content_Types].xml",
                '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="xml" ContentType="application/xml"/></Types>')
        _put(z, "word/document.xml",
                f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{W_NS}" xmlns:r="{R_NS}" '
                f'xmlns:a="{A_NS}" xmlns:mc="{MC_NS}"><w:body>{body}</w:body></w:document>')
        if styles:
            _put(z, "word/styles.xml", f'<?xml version="1.0"?><w:styles xmlns:w="{W_NS}">{styles}</w:styles>')
        if rels:
            _put(z, "word/_rels/document.xml.rels",
                    '<?xml version="1.0"?><Relationships '
                    f'xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rels}</Relationships>')
        for name, data in (media or {}).items():
            _put(z, name, data)
        if footnotes:
            _put(z, "word/footnotes.xml",
                    f'<?xml version="1.0"?><w:footnotes xmlns:w="{W_NS}">{footnotes}</w:footnotes>')
    return buffer.getvalue()


def test_a_word_file_the_tests_build_twice_seconds_apart_has_the_same_bytes(monkeypatch):
    body = para("Northwind Partners: a plain line")
    monkeypatch.setattr(time, "time", lambda: 1_700_000_000.0)
    first = docx(body, footnotes="<w:footnote/>", media={"word/media/image1.png": b"made up"})
    monkeypatch.setattr(time, "time", lambda: 1_700_000_010.0)
    assert docx(body, footnotes="<w:footnote/>", media={"word/media/image1.png": b"made up"}) == first


def para(text, style=""):
    pstyle = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f"<w:p>{pstyle}<w:r><w:t xml:space=\"preserve\">{text}</w:t></w:r></w:p>"


HEADING_STYLES = (
    '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="NorthwindHead"><w:name w:val="Northwind Head"/>'
    '<w:basedOn w:val="Heading1"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="Outline2"><w:name w:val="Side head"/>'
    '<w:pPr><w:outlineLvl w:val="1"/></w:pPr></w:style>'
)


def write(tmp_path, name, data):
    path = tmp_path / name
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_bytes(data)
    return path


def texts(reading):
    return [p.text for p in reading.paragraphs]


# Markdown and text

def test_markdown_gives_one_line_a_paragraph_with_headings_bullets_and_table_rows(tmp_path):
    reading = rr.read(write(tmp_path, "office.md", MEMO))
    lines = texts(reading)
    assert lines[0] == "# Northwind Partners: the case for a second office"
    assert "We recommend opening a second office in Leeds. It pays back in three years." in lines
    assert "- It costs £1.2m to open." in lines and "- It adds twelve consultants." in lines
    assert "| Fit-out | 0.7 |" in lines and "| **Total** | **1.2** |" in lines
    assert not any(set(line) <= set("|-: ") for line in lines), "a table's divider row carries no words"
    assert [p.number for p in reading.paragraphs] == list(range(1, len(lines) + 1))
    kinds = {p.text: p.kind for p in reading.paragraphs}
    assert kinds["## Summary"] == "heading" and kinds["| Staff | 0.5 |"] == "table"
    assert [p.level for p in reading.paragraphs if p.kind == "heading"] == [1, 2, 2, 2]


def test_plain_text_is_read_the_same_way(tmp_path):
    reading = rr.read(write(tmp_path, "note.txt", "First line\nruns on.\n\nSecond paragraph.\n"))
    assert texts(reading) == ["First line runs on.", "Second paragraph."]


def test_the_reading_notes_the_document_and_its_fingerprint_and_reads_back(tmp_path):
    source = write(tmp_path, "office.md", MEMO)
    out = tmp_path / "run" / "reading.md"
    rr.save(rr.read(source), out)
    text = out.read_text(encoding="utf-8")
    first = text.splitlines()[0]
    assert "office.md" in first and hashlib.sha256(source.read_bytes()).hexdigest() in first
    assert text.splitlines()[1] == "[1] # Northwind Partners: the case for a second office"
    back = rr.parse(text, out)
    assert texts(back) == texts(rr.read(source))
    assert back.source_path() == source.resolve()


def test_the_reading_names_the_document_by_a_path_relative_to_itself(tmp_path):
    source = write(tmp_path, "office.md", MEMO)
    out = tmp_path / "run" / "reading.md"
    rr.save(rr.read(source), out)
    assert str(tmp_path) not in out.read_text(encoding="utf-8"), "no full path of the user's machine in the reading"


def test_a_pdf_is_not_read_here_and_the_message_says_what_to_do(tmp_path):
    problem = rr.file_problem(write(tmp_path, "deck.pdf", b"%PDF-1.4"))
    assert "PDF" in problem and "document.md" in problem


def test_an_old_word_file_or_a_lock_file_is_refused_with_what_to_do(tmp_path):
    assert ".docx" in rr.file_problem(write(tmp_path, "old.doc", b"not a zip"))
    assert "lock file" in rr.file_problem(write(tmp_path, "~$office.docx", b"x"))
    assert "Word" in rr.file_problem(write(tmp_path, "broken.docx", b"not a zip"))


def test_the_command_writes_the_reading_and_never_touches_the_document(tmp_path):
    source = write(tmp_path, "office.md", MEMO)
    before = source.read_bytes()
    out = tmp_path / "run" / "reading.md"
    done = subprocess.run([sys.executable, str(SCRIPTS / "redteam_read.py"), str(source), str(out)],
                          capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stdout + done.stderr
    assert out.is_file() and source.read_bytes() == before
    assert "OK" in done.stdout


def test_the_command_refuses_a_pdf_and_writes_nothing(tmp_path):
    source = write(tmp_path, "deck.pdf", b"%PDF-1.4")
    out = tmp_path / "reading.md"
    done = subprocess.run([sys.executable, str(SCRIPTS / "redteam_read.py"), str(source), str(out)],
                          capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 2 and not out.exists()


# Word

def test_word_headings_by_name_by_the_style_they_are_based_on_and_by_outline_level(tmp_path):
    body = (para("The case for Leeds", "Heading1") + para("Opening words.") + para("Costs", "NorthwindHead")
            + para("Staff", "Outline2") + para("Body text."))
    reading = rr.read(write(tmp_path, "office.docx", docx(body, HEADING_STYLES)))
    shown = [(p.kind, p.level, p.text) for p in reading.paragraphs]
    assert shown == [("heading", 1, "# The case for Leeds"), ("text", 0, "Opening words."),
                     ("heading", 1, "# Costs"), ("heading", 2, "## Staff"), ("text", 0, "Body text.")]
    rendered = rr.render(reading).splitlines()
    assert "[1] # The case for Leeds" in rendered and "[4] ## Staff" in rendered


def test_word_tables_are_one_line_a_row_and_tracked_deletions_are_left_out(tmp_path):
    cell = "<w:tc>{}</w:tc>"
    row = "<w:tr>" + cell.format(para("Fit-out")) + cell.format(para("0.7")) + "</w:tr>"
    body = (f"<w:tbl>{row}</w:tbl>"
            "<w:p><w:r><w:t>Costs are </w:t></w:r><w:del><w:r><w:delText>about </w:delText></w:r></w:del>"
            "<w:ins><w:r><w:t>exactly </w:t></w:r></w:ins><w:r><w:t>£1.2m.</w:t></w:r></w:p>")
    reading = rr.read(write(tmp_path, "office.docx", docx(body)))
    assert texts(reading) == ["| Fit-out | 0.7 |", "Costs are exactly £1.2m."]
    assert "[1] | Fit-out | 0.7 |" in rr.render(reading)
    assert reading.marks["tracked deletions"] == 1 and reading.marks["tracked insertions"] == 1


def test_word_working_marks_are_counted(tmp_path):
    body = ('<w:p><w:r><w:rPr><w:highlight w:val="yellow"/></w:rPr><w:t>Check this.</w:t></w:r>'
            '<w:r><w:commentReference w:id="0"/></w:r></w:p>')
    reading = rr.read(write(tmp_path, "office.docx", docx(body)))
    assert reading.marks["comments"] == 1 and reading.marks["highlights"] == 1
    assert "1 comment" in rr.render(reading).splitlines()[1]


def test_word_text_box_paragraphs_are_read_once(tmp_path):
    box = ('<w:r><mc:AlternateContent><mc:Choice><w:drawing><w:txbxContent>' + para("Boxed note.")
           + '</w:txbxContent></w:drawing></mc:Choice><mc:Fallback><w:pict><w:txbxContent>' + para("Boxed note.")
           + '</w:txbxContent></w:pict></mc:Fallback></mc:AlternateContent></w:r>')
    body = f"<w:p><w:r><w:t>Before the box.</w:t></w:r>{box}</w:p>"
    reading = rr.read(write(tmp_path, "office.docx", docx(body)))
    assert texts(reading) == ["Before the box.", "Boxed note."]


def test_word_pictures_are_saved_and_given_a_line_where_they_stand(tmp_path):
    png = b"\x89PNG\r\n\x1a\nmade-up"
    body = (para("Costs") + f'<w:p><w:r><w:drawing><a:blip r:embed="rId5"/></w:drawing></w:r></w:p>'
            + para("After the chart."))
    rels = ('<Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
            'Target="media/image1.png"/>')
    source = write(tmp_path, "office.docx", docx(body, rels=rels, media={"word/media/image1.png": png}))
    out = tmp_path / "run" / "reading.md"
    reading = rr.read(source, pictures=out.parent / "reading-pictures")
    assert reading.pictures == 1
    assert texts(reading)[1] == "[picture 1: reading-pictures/picture-1.png]"
    assert (out.parent / "reading-pictures" / "picture-1.png").read_bytes() == png
    assert rr.pictures_to_write(reading) == [(1, 2, "")]


def test_word_footnotes_are_kept_where_they_are_cited_and_at_the_end(tmp_path):
    body = ('<w:p><w:r><w:t>Demand grew 5%.</w:t></w:r><w:r><w:footnoteReference w:id="2"/></w:r></w:p>'
            + para("Next paragraph."))
    notes = ('<w:footnote w:id="0"><w:p><w:r><w:separator/></w:r></w:p></w:footnote>'
             '<w:footnote w:id="2"><w:p><w:r><w:t>Made-Up Office of Statistics, 2026.</w:t></w:r></w:p></w:footnote>')
    reading = rr.read(write(tmp_path, "office.docx", docx(body, footnotes=notes)))
    assert texts(reading) == ["Demand grew 5%.[^1]", "Next paragraph.", "[^1]: Made-Up Office of Statistics, 2026."]


# Pictures written out by Claude

def test_lines_written_out_under_a_picture_are_read_as_evidence(tmp_path):
    source = write(tmp_path, "office.md", "# Costs\n\nSee the chart.\n")
    out = tmp_path / "reading.md"
    rr.save(rr.read(source), out)
    text = out.read_text(encoding="utf-8") + "[2 picture 1] Bar chart: fit-out £0.7m, staff £0.5m\n"
    back = rr.parse(text, out)
    assert back.paragraphs[-1].kind == "picture" and back.paragraphs[-1].number == 2
    assert rr.found_near("fit-out £0.7m", 3, back)


# Finding a quote near its line

def test_a_quote_is_found_within_three_lines_of_the_line_it_cites_and_not_further(tmp_path):
    reading = rr.read(write(tmp_path, "office.md", MEMO))
    line = next(p.number for p in reading.paragraphs if p.text.startswith("Demand for advice"))
    assert rr.found_near("grew 5% last year", line, reading)
    assert rr.found_near("grew 5% last year", line + 3, reading)
    assert not rr.found_near("grew 5% last year", line + 4, reading)


def test_quotes_compare_with_curly_quote_marks_and_bold_marks_aside(tmp_path):
    reading = rr.read(write(tmp_path, "office.md", "It is the \u201cbest\u201d option, **by far**.\n"))
    assert rr.found_near('the "best" option, by far', 1, reading)
    assert rr.found_near("**by far**", 1, reading)
    assert not rr.found_near("the worst option", 1, reading)


# The skim version

def test_the_skim_keeps_the_summary_and_conclusion_whole_and_each_other_section_opening(tmp_path):
    reading = rr.read(write(tmp_path, "office.md", MEMO))
    kept, route = rr.skim(reading)
    shown = [p.text for p in kept]
    assert "It pays back" in " ".join(shown) and "- It adds twelve consultants." in shown
    assert "## The market" in shown and "Demand for advice in the region grew 5% last year. " \
        "Most of it came from mid-sized firms." in shown
    assert "| Fit-out | 0.7 |" not in shown, "only a section's first line, besides its heading"
    assert "Open the office in 2027." in shown
    assert "headings" in route and "summary" in route
    numbers = {p.text: p.number for p in reading.paragraphs}
    assert all(numbers[p.text] == p.number for p in kept), "each kept line keeps its number in the reading"


def test_the_skim_keeps_the_opening_where_no_heading_names_a_summary(tmp_path):
    text = "# A note\n\nFirst point.\n\nSecond point.\n\n## Detail\n\nMore detail.\n\nEven more.\n"
    kept, route = rr.skim(rr.read(write(tmp_path, "note.md", text)))
    assert [p.text for p in kept] == ["# A note", "First point.", "Second point.", "## Detail", "More detail."]
    assert "no section is called a summary" in route


def test_the_skim_finds_title_like_lines_where_there_are_no_headings(tmp_path):
    text = ("Northwind Partners office case\n\nWe should open in Leeds.\n\nCosts\n\nIt costs £1.2m.\n\n"
            "Staff are hired locally.\n\nConclusion\n\nOpen in 2027.\n")
    kept, route = rr.skim(rr.read(write(tmp_path, "note.txt", text)))
    shown = [p.text for p in kept]
    assert "Costs" in shown and "It costs £1.2m." in shown and "Staff are hired locally." not in shown
    assert shown[-2:] == ["Conclusion", "Open in 2027."]
    assert "title-like lines" in route


def test_the_skim_refuses_while_a_picture_is_not_written_out(tmp_path):
    png = b"\x89PNG\r\n\x1a\nmade-up"
    body = f'<w:p><w:r><w:drawing><a:blip r:embed="rId5"/></w:drawing></w:r></w:p>'
    rels = ('<Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
            'Target="media/image1.png"/>')
    source = write(tmp_path, "office.docx", docx(body, rels=rels, media={"word/media/image1.png": png}))
    out = tmp_path / "reading.md"
    rr.save(rr.read(source, pictures=tmp_path / "reading-pictures"), out)
    done = subprocess.run([sys.executable, str(SCRIPTS / "redteam_read.py"), "--skim", str(out),
                           str(tmp_path / "skim.md")], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 1 and "picture 1" in done.stdout
    assert not (tmp_path / "skim.md").exists()


def test_the_skim_command_writes_lines_with_their_numbers(tmp_path):
    source = write(tmp_path, "office.md", MEMO)
    out = tmp_path / "reading.md"
    rr.save(rr.read(source), out)
    done = subprocess.run([sys.executable, str(SCRIPTS / "redteam_read.py"), "--skim", str(out),
                           str(tmp_path / "skim.md")], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stdout
    lines = (tmp_path / "skim.md").read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("<!-- red-team skim") and "[1] # Northwind Partners" in lines[1]
    assert "Route:" in done.stdout


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
