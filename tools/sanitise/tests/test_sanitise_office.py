"""Word, PowerPoint and Excel files, made in memory from minimal made-up XML."""
import io
import time
import zipfile


def _scan(run, cwd, *args):
    return run(*args, ".", cwd=cwd)


def test_an_office_file_the_tests_build_twice_seconds_apart_has_the_same_bytes(kit, monkeypatch):
    parts = {"word/document.xml": kit.docx_body(["Northwind Partners"])}
    monkeypatch.setattr(time, "time", lambda: 1_700_000_000.0)
    first = kit.office(parts)
    monkeypatch.setattr(time, "time", lambda: 1_700_000_010.0)
    assert kit.office(parts) == first


def test_a_name_split_across_runs_is_found(tmp_path, kit, config, run):
    (tmp_path / "memo.docx").write_bytes(kit.office({"word/document.xml": kit.docx_body(["Sent to Jane Ex", "ample today"])}))
    result = _scan(run, tmp_path, "--config", config)
    assert result.code == 1
    assert "memo.docx > word/document.xml: text split across runs, names.txt line 4" in result.lines
    assert "Jane" not in result.output


def test_a_name_in_one_run_is_found(tmp_path, kit, config, run):
    (tmp_path / "memo.docx").write_bytes(kit.office({"word/document.xml": kit.docx_body(["For Northwind Partners"])}))
    result = _scan(run, tmp_path, "--config", config)
    assert "memo.docx > word/document.xml: office part, names.txt line 3" in result.lines
    assert not any("split across runs" in line for line in result.lines)


def test_split_names_in_a_deck_and_a_workbook(tmp_path, kit, config, run):
    (tmp_path / "deck.pptx").write_bytes(kit.office({"ppt/slides/slide1.xml": kit.pptx_slide(["North", "wind Partners"])}))
    (tmp_path / "book.xlsx").write_bytes(kit.office({"xl/sharedStrings.xml": kit.xlsx_shared_strings(["Blue", "bell Example"])}))
    result = _scan(run, tmp_path, "--config", config)
    assert "deck.pptx > ppt/slides/slide1.xml: text split across runs, names.txt line 3" in result.lines
    assert "book.xlsx > xl/sharedStrings.xml: text split across runs, client form 2" in result.lines


def test_document_properties_against_the_lists(tmp_path, kit, config, run):
    (tmp_path / "memo.docx").write_bytes(kit.office({
        "word/document.xml": kit.docx_body(["Hello"]),
        "docProps/core.xml": kit.core_xml(creator="Jane Example", title="Trinops"),
        "docProps/app.xml": kit.app_xml(Company="Northwind Partners"),
    }))
    result = _scan(run, tmp_path, "--config", config)
    assert "memo.docx > docProps/core.xml: document property dc:creator, names.txt line 4" in result.lines
    assert "memo.docx > docProps/app.xml: document property Company, names.txt line 3" in result.lines
    assert not any("document properties, names.txt" in line for line in result.lines)


def test_document_properties_in_public_mode(tmp_path, kit, run):
    (tmp_path / "memo.docx").write_bytes(kit.office({
        "word/document.xml": kit.docx_body(["Hello"]),
        "docProps/core.xml": kit.core_xml(creator="Someone Unlisted", lastModifiedBy="Trinops", title="",
                                          subject="A subject", keywords="k", description="d"),
        "docProps/app.xml": kit.app_xml(Company="Some Firm", Manager="Some Manager", Application="Writer"),
    }))
    result = _scan(run, tmp_path, "--public")
    assert result.code == 1
    for field, part in [("dc:creator", "core"), ("dc:subject", "core"), ("cp:keywords", "core"),
                        ("dc:description", "core"), ("Company", "app"), ("Manager", "app")]:
        assert f"memo.docx > docProps/{part}.xml: document property {field}, not on the allowed list" in result.lines
    assert not any("lastModifiedBy" in line or "dc:title" in line or "Application" in line for line in result.lines)
    assert "Someone" not in result.output and "Some Firm" not in result.output


def test_custom_document_properties_are_a_public_hit(tmp_path, kit, run):
    custom = ('<?xml version="1.0"?><Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties" '
              'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
              '<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="2" name="Reference"><vt:lpwstr>x</vt:lpwstr></property>'
              '</Properties>')
    (tmp_path / "memo.docx").write_bytes(kit.office({"word/document.xml": kit.docx_body(["Hi"]), "docProps/custom.xml": custom}))
    result = _scan(run, tmp_path, "--public")
    assert "memo.docx > docProps/custom.xml: custom document property, present (not allowed in public files)" in result.lines


def test_theme_names_against_the_lists(tmp_path, kit, config, run):
    (tmp_path / "deck.pptx").write_bytes(kit.office({
        "ppt/theme/theme1.xml": kit.theme_xml(name="Northwind Partners", colour_scheme="BluebellExample",
                                              font_scheme="Office"),
    }))
    result = _scan(run, tmp_path, "--config", config)
    assert "deck.pptx > ppt/theme/theme1.xml: theme name, names.txt line 3" in result.lines
    assert "deck.pptx > ppt/theme/theme1.xml: theme name, client form 2" in result.lines


def test_palette_colours_in_office_files(tmp_path, kit, config, run):
    body = (f'<?xml version="1.0"?><w:document {kit.W}><w:body><w:p w:rsidR="00123ABC"><w:pPr>'
            '<w:shd w:val="clear" w:color="auto" w:fill="123abc"/></w:pPr>'
            '<w:r><w:rPr><w:color w:val="0A0B0C"/></w:rPr><w:t>Hi</w:t></w:r></w:p></w:body></w:document>')
    (tmp_path / "memo.docx").write_bytes(kit.office({"word/document.xml": body}))
    (tmp_path / "deck.pptx").write_bytes(kit.office({"ppt/theme/theme1.xml": kit.theme_xml(accent="123ABC")}))
    (tmp_path / "book.xlsx").write_bytes(kit.office({"xl/styles.xml": kit.xlsx_styles("FF0A0B0C")}))
    (tmp_path / "clean.docx").write_bytes(kit.office({"word/document.xml": body.replace("123abc", "FFFFFF").replace("0A0B0C", "000000")}))
    result = _scan(run, tmp_path, "--config", config)
    assert "memo.docx > word/document.xml: colour, palette.txt line 2" in result.lines
    assert "memo.docx > word/document.xml: colour, palette.txt line 3" in result.lines
    assert "deck.pptx > ppt/theme/theme1.xml: colour, palette.txt line 2" in result.lines
    assert "book.xlsx > xl/styles.xml: colour, palette.txt line 3" in result.lines
    assert not any(line.startswith("clean.docx") for line in result.lines)


def test_headers_and_footers(tmp_path, kit, config, run):
    header = f'<?xml version="1.0"?><w:hdr {kit.W}><w:p><w:r><w:t>Jane Example</w:t></w:r></w:p></w:hdr>'
    (tmp_path / "memo.docx").write_bytes(kit.office({"word/document.xml": kit.docx_body(["Hi"]), "word/header1.xml": header}))
    result = _scan(run, tmp_path, "--config", config)
    assert "memo.docx > word/header1.xml: header or footer, names.txt line 4" in result.lines


def test_alt_text(tmp_path, kit, config, run):
    (tmp_path / "deck.pptx").write_bytes(kit.office({
        "ppt/slides/slide1.xml": kit.pptx_slide(["Title"], alt_text="Logo of Northwind Partners")}))
    result = _scan(run, tmp_path, "--config", config)
    assert "deck.pptx > ppt/slides/slide1.xml: alt text, names.txt line 3" in result.lines


def test_comments_and_their_authors(tmp_path, kit, config, run):
    comments = (f'<?xml version="1.0"?><w:comments {kit.W}><w:comment w:id="0" w:author="Someone Unlisted" w:initials="SU">'
                '<w:p><w:r><w:t>Check with Jane Example</w:t></w:r></w:p></w:comment></w:comments>')
    (tmp_path / "memo.docx").write_bytes(kit.office({"word/document.xml": kit.docx_body(["Hi"]), "word/comments.xml": comments}))
    private = _scan(run, tmp_path, "--config", config)
    assert "memo.docx > word/comments.xml: comment, names.txt line 4" in private.lines
    public = _scan(run, tmp_path, "--public")
    assert ("memo.docx > word/comments.xml: person named in a comment or tracked change, not on the allowed list"
            in public.lines)
    assert "Someone" not in public.output


def test_external_links_in_public_mode(tmp_path, kit, run):
    rels = kit.rels_xml(
        ("rId1", "https://example.com/report", True),
        ("rId2", "https://www.gov.uk/guidance", True),
        ("rId3", "http://www.gov.uk/guidance", True),
        ("rId4", "mailto:someone@example.com", True),
        ("rId5", "https://docs.github.com/en", True),
        ("rId6", "https://github.com.example.net/x", True),
        ("rId7", "media/image1.png", False),
        ("rId8", "file:///C:/Users/someone/Templates/Normal.dotm", True),
        ("PrivateLinkName", "https://example.org/", True),
    )
    (tmp_path / "memo.docx").write_bytes(kit.office({"word/document.xml": kit.docx_body(["Hi"]),
                                                     "word/_rels/document.xml.rels": rels}))
    result = _scan(run, tmp_path, "--public")
    place = "memo.docx > word/_rels/document.xml.rels: link, external target not on the allowed list"
    for rid in ("rId1", "rId3", "rId4", "rId6", "rId8"):
        assert f"{place} ({rid})" in result.lines
    for rid in ("rId2", "rId5", "rId7"):
        assert f"{place} ({rid})" not in result.lines
    assert f"{place} (an unusual id)" in result.lines
    assert "example.com" not in result.output and "someone" not in result.output
    assert "PrivateLinkName" not in result.output


def test_link_targets_against_the_lists(tmp_path, kit, config, run):
    rels = kit.rels_xml(("rId1", "https://bluebellexample.example/", True))
    (tmp_path / "memo.docx").write_bytes(kit.office({"word/document.xml": kit.docx_body(["Hi"]),
                                                     "word/_rels/document.xml.rels": rels}))
    result = _scan(run, tmp_path, "--config", config)
    assert "memo.docx > word/_rels/document.xml.rels: link, client form 2" in result.lines


def test_hyperlink_fields_in_public_mode(tmp_path, kit, run):
    body = (f'<?xml version="1.0"?><w:document {kit.W}><w:body>'
            '<w:p><w:r><w:instrText xml:space="preserve"> HYPERLINK "https://example.com/x" </w:instrText></w:r></w:p>'
            '<w:p><w:r><w:instrText xml:space="preserve"> HYPERLINK \\l "_Toc1" </w:instrText></w:r></w:p>'
            '</w:body></w:document>')
    (tmp_path / "memo.docx").write_bytes(kit.office({"word/document.xml": body}))
    result = _scan(run, tmp_path, "--public")
    hits = [line for line in result.lines if "link, external target" in line]
    assert hits == ["memo.docx > word/document.xml: link, external target not on the allowed list (a field)"]


def test_custom_xml_parts(tmp_path, kit, config, run):
    item = '<?xml version="1.0"?><root><owner>Jane Example</owner></root>'
    (tmp_path / "memo.docx").write_bytes(kit.office({"word/document.xml": kit.docx_body(["Hi"]), "customXml/item1.xml": item}))
    public = _scan(run, tmp_path, "--public")
    assert "memo.docx > customXml/: custom XML, present (not allowed in public files)" in public.lines
    private = _scan(run, tmp_path, "--config", config)
    assert "memo.docx > customXml/item1.xml: custom XML, names.txt line 4" in private.lines


def test_a_picture_in_media_matching_a_reference(tmp_path, kit, run):
    logo = kit.make_png(colour=(200, 10, 10))
    cfg = kit.write_config(tmp_path / "cfg", pictures={"logo.png": logo})
    target = tmp_path / "t"
    target.mkdir()
    (target / "memo.docx").write_bytes(kit.office({"word/document.xml": kit.docx_body(["Hi"]), "word/media/image1.png": logo}))
    result = run("--config", cfg, ".", cwd=target)
    assert "memo.docx > word/media/image1.png: picture, same as reference picture 1" in result.lines


def test_an_embedded_workbook_inside_a_deck_is_checked(tmp_path, kit, config, run):
    workbook = kit.office({"docProps/core.xml": kit.core_xml(creator="Jane Example")})
    (tmp_path / "deck.pptx").write_bytes(kit.office({"ppt/slides/slide1.xml": kit.pptx_slide(["Chart"]),
                                                     "ppt/embeddings/Workbook1.xlsx": workbook}))
    result = _scan(run, tmp_path, "--config", config)
    assert ("deck.pptx > ppt/embeddings/Workbook1.xlsx > docProps/core.xml: document property dc:creator, names.txt line 4"
            in result.lines)


def test_office_files_are_found_by_content_not_name(tmp_path, kit, config, run):
    (tmp_path / "renamed.bin").write_bytes(kit.office({"word/document.xml": kit.docx_body(["Jane Ex", "ample"])}))
    result = _scan(run, tmp_path, "--config", config)
    assert "renamed.bin > word/document.xml: text split across runs, names.txt line 4" in result.lines


def test_part_names_are_checked_and_redacted(tmp_path, kit, config, run):
    (tmp_path / "memo.docx").write_bytes(kit.office({"word/document.xml": kit.docx_body(["Hi"]),
                                                     "word/embeddings/Northwind Partners.txt": "hello"}))
    result = _scan(run, tmp_path, "--config", config)
    assert "memo.docx > word/embeddings/***.txt: part name, names.txt line 3" in result.lines
    assert "Northwind" not in result.output


def test_a_clean_office_file_passes_both_modes(tmp_path, kit, config, run):
    (tmp_path / "memo.docx").write_bytes(kit.office({
        "word/document.xml": kit.docx_body(["A clean ", "memo"]),
        "docProps/core.xml": kit.core_xml(creator="Trinops", lastModifiedBy="Trinops"),
        "docProps/app.xml": kit.app_xml(Application="Writer", Company=""),
        "word/theme/theme1.xml": kit.theme_xml(),
        "word/_rels/document.xml.rels": kit.rels_xml(("rId1", "https://trinops.io/", True)),
    }))
    assert _scan(run, tmp_path, "--public").code == 0
    assert _scan(run, tmp_path, "--config", config).code == 0


def test_a_damaged_zip_is_noted(tmp_path, config, run):
    (tmp_path / "broken.docx").write_bytes(b"PK\x03\x04" + b"\x00" * 40)
    result = _scan(run, tmp_path, "--config", config)
    assert result.code == 0
    assert any(line.startswith("broken.docx: note, not read") for line in result.lines)


def test_members_of_a_plain_zip_are_checked(tmp_path, config, run, kit):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(kit.zip_entry("notes.txt"), "Meeting with Jane Example\n")
    (tmp_path / "bundle.zip").write_bytes(buffer.getvalue())
    result = _scan(run, tmp_path, "--config", config)
    assert "bundle.zip > notes.txt:1: text, names.txt line 4" in result.lines
