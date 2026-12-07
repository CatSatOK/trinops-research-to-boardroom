"""PDF files: properties, links and text, from minimal made-up PDFs built by hand."""
import zlib


def make_pdf(info, stream_text="", links=(), xmp=None):
    parts = [b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n", b"1 0 obj << /Type /Catalog >> endobj\n"]
    parts.append(b"2 0 obj << " + info + b" >> endobj\n")
    body = zlib.compress(stream_text.encode("latin-1"))
    parts.append(b"3 0 obj << /Length %d /Filter /FlateDecode >>\nstream\n" % len(body) + body + b"\nendstream\nendobj\n")
    for number, uri in enumerate(links, start=4):
        parts.append(b"%d 0 obj << /Type /Annot /Subtype /Link /A << /S /URI /URI (%s) >> >> endobj\n" % (number, uri))
    if xmp:
        parts.append(b"9 0 obj << /Type /Metadata /Subtype /XML >>\nstream\n" + xmp + b"\nendstream\nendobj\n")
    parts.append(b"trailer << /Root 1 0 R /Info 2 0 R >>\n%%EOF\n")
    return b"".join(parts)


def test_pdf_properties_and_links_in_public_mode(tmp_path, run):
    (tmp_path / "memo.pdf").write_bytes(make_pdf(
        b"/Author (Someone Unlisted) /Producer (LibreOffice 7.6) /Creator (Writer) /Title ()",
        links=(b"https://example.com/x", b"https://www.gov.uk/y")))
    result = run("--public", ".", cwd=tmp_path)
    assert result.code == 1
    assert "memo.pdf: PDF property Author, not on the allowed list" in result.lines
    assert "memo.pdf: link, external target not on the allowed list" in result.lines
    assert not any("Producer" in line or "Creator" in line or "Title" in line for line in result.lines)
    assert "Someone" not in result.output and "example.com" not in result.output


def test_pdf_properties_text_and_escapes_against_the_lists(tmp_path, config, run):
    title = "Jane Example".encode("utf-16-be").hex().upper().encode()
    (tmp_path / "memo.pdf").write_bytes(make_pdf(
        b"/Title <FEFF" + title + b"> /Subject (Bluebell\\040Example)",
        stream_text="BT /F1 12 Tf (For Northwind Partners) Tj ET"))
    result = run("--config", config, ".", cwd=tmp_path)
    assert "memo.pdf: PDF property Title, names.txt line 4" in result.lines
    assert "memo.pdf: PDF property Subject, client form 2" in result.lines
    assert "memo.pdf: text in PDF, names.txt line 3" in result.lines


def test_xmp_creator_in_a_pdf(tmp_path, run):
    xmp = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF><rdf:Description><dc:creator><rdf:Seq>'
           b'<rdf:li>Someone Unlisted</rdf:li></rdf:Seq></dc:creator></rdf:Description></rdf:RDF></x:xmpmeta>')
    (tmp_path / "memo.pdf").write_bytes(make_pdf(b"/Producer (LibreOffice)", xmp=xmp))
    result = run("--public", ".", cwd=tmp_path)
    assert "memo.pdf: PDF property XMP dc:creator, not on the allowed list" in result.lines


def test_a_text_file_that_mentions_the_pdf_header_is_read_as_text(tmp_path, config, run):
    (tmp_path / "build.py").write_text(
        'HEADER = b"%PDF-1.4"\nLINK = b"/URI (https://example.com/)"\nOWNER = "Jane Example"\n', encoding="utf-8")
    assert run("--public", ".", cwd=tmp_path).code == 0
    result = run("--config", config, ".", cwd=tmp_path)
    assert "build.py:3: text, names.txt line 4" in result.lines


def test_a_clean_pdf_passes_both_modes(tmp_path, config, run):
    (tmp_path / "memo.pdf").write_bytes(make_pdf(
        b"/Author (Trinops) /Producer (LibreOffice 7.6)", stream_text="BT (A clean memo) Tj ET",
        links=(b"https://trinops.io/",)))
    assert run("--public", ".", cwd=tmp_path).code == 0
    assert run("--config", config, ".", cwd=tmp_path).code == 0
