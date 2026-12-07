"""Pictures: metadata, comparison with the reference pictures, SVG. All made up."""
import io
import struct
import zlib

import pytest

try:
    from PIL import Image
except ImportError:  # the tests that need Pillow skip
    Image = None

needs_pillow = pytest.mark.skipif(Image is None, reason="Pillow is not installed")
PUBLIC = "present (not allowed in public files)"


def _ifd(entries, start):
    body, extra = b"", b""
    data_at = start + 2 + 12 * len(entries) + 4
    for tag, kind, count, data in sorted(entries):
        if len(data) <= 4:
            body += struct.pack("<HHI", tag, kind, count) + data.ljust(4, b"\x00")
        else:
            body += struct.pack("<HHII", tag, kind, count, data_at + len(extra))
            extra += data + (b"\x00" if len(data) % 2 else b"")
    return struct.pack("<H", len(entries)) + body + struct.pack("<I", 0) + extra


def _size(entries):
    return 2 + 12 * len(entries) + 4 + sum(len(d) + len(d) % 2 for *_, d in entries if len(d) > 4)


def make_tiff(ifd0, exif=None, gps=None):
    """A little-endian TIFF/EXIF block: ifd0 maps tags to text; exif and gps to bytes."""
    first = [(tag, 2, len(v) + 1, v.encode() + b"\x00") for tag, v in ifd0.items()]
    subs = [(tag, entries) for tag, entries in ((0x8769, exif), (0x8825, gps)) if entries is not None]
    position = 8 + _size(first + [(tag, 4, 1, b"\x00" * 4) for tag, _ in subs])
    pointers, blocks = [], []
    for tag, entries in subs:
        built = [(t, 7, len(v), v) for t, v in entries.items()]
        pointers.append((tag, 4, 1, struct.pack("<I", position)))
        blocks.append(_ifd(built, position))
        position += _size(built)
    return b"II*\x00" + struct.pack("<I", 8) + _ifd(first + pointers, 8) + b"".join(blocks)


def jpeg_with(*segments):
    """A JPEG made of the given (marker, payload) segments; enough for the metadata reader."""
    out = b"\xff\xd8"
    for marker, payload in segments:
        out += bytes([0xFF, marker]) + struct.pack(">H", len(payload) + 2) + payload
    return out + b"\xff\xd9"


# ---------------------------------------------------------------- PNG

def test_a_png_text_chunk_is_a_public_hit(tmp_path, kit, run):
    (tmp_path / "chart.png").write_bytes(kit.make_png(chunks=[(b"tEXt", b"Author\x00Someone Unlisted")]))
    result = run("--public", ".", cwd=tmp_path)
    assert result.code == 1
    assert f"chart.png: picture metadata PNG tEXt Author, {PUBLIC}" in result.lines
    assert "Someone" not in result.output


def test_png_text_against_the_lists(tmp_path, kit, config, run):
    (tmp_path / "chart.png").write_bytes(kit.make_png(chunks=[(b"tEXt", b"Comment\x00made for Jane Example")]))
    result = run("--config", config, ".", cwd=tmp_path)
    assert "chart.png: picture metadata PNG tEXt Comment, names.txt line 4" in result.lines
    assert not any("text in binary file" in line for line in result.lines)


def test_compressed_png_text_chunks(tmp_path, kit, config, run):
    ztxt = b"Description\x00\x00" + zlib.compress(b"for Northwind Partners")
    itxt = b"Title\x00\x01\x00en\x00\x00" + zlib.compress("BlueBell Example".encode("utf-8"))
    (tmp_path / "chart.png").write_bytes(kit.make_png(chunks=[(b"zTXt", ztxt), (b"iTXt", itxt)]))
    private = run("--config", config, ".", cwd=tmp_path)
    assert "chart.png: picture metadata PNG zTXt Description, names.txt line 3" in private.lines
    assert "chart.png: picture metadata PNG iTXt Title, client form 2" in private.lines
    public = run("--public", ".", cwd=tmp_path)
    assert f"chart.png: picture metadata PNG zTXt Description, {PUBLIC}" in public.lines
    assert f"chart.png: picture metadata PNG iTXt Title, {PUBLIC}" in public.lines


def test_a_software_chunk_naming_a_known_library_is_a_note(tmp_path, kit, run):
    (tmp_path / "plot.png").write_bytes(kit.make_png(chunks=[(b"tEXt", b"Software\x00Matplotlib version3.9.0, https://matplotlib.org/")]))
    (tmp_path / "other.png").write_bytes(kit.make_png(chunks=[(b"tEXt", b"Software\x00Bespoke Studio 2")]))
    result = run("--public", ".", cwd=tmp_path)
    assert "plot.png: note, picture metadata PNG tEXt Software names a known library" in result.lines
    assert not any(line.startswith("plot.png: picture metadata") for line in result.lines)
    assert f"other.png: picture metadata PNG tEXt Software, {PUBLIC}" in result.lines


def test_a_custom_png_keyword_is_never_printed(tmp_path, kit, run):
    (tmp_path / "chart.png").write_bytes(kit.make_png(chunks=[(b"tEXt", b"ProjectQuill\x00x")]))
    result = run("--public", ".", cwd=tmp_path)
    assert f"chart.png: picture metadata PNG tEXt (a custom keyword), {PUBLIC}" in result.lines
    assert "ProjectQuill" not in result.output


def test_exif_inside_a_png(tmp_path, kit, run):
    (tmp_path / "chart.png").write_bytes(kit.make_png(chunks=[(b"eXIf", make_tiff({0x013B: "Someone Unlisted"}))]))
    result = run("--public", ".", cwd=tmp_path)
    assert f"chart.png: picture metadata EXIF Artist, {PUBLIC}" in result.lines


def test_a_clean_png_passes(tmp_path, kit, config, run):
    (tmp_path / "chart.png").write_bytes(kit.make_png())
    assert run("--public", ".", cwd=tmp_path).code == 0
    assert run("--config", config, ".", cwd=tmp_path).code == 0


# ---------------------------------------------------------------- JPEG, TIFF, WebP, GIF, EMF

@needs_pillow
def test_a_jpeg_with_an_exif_author(tmp_path, config, run):
    exif = Image.Exif()
    exif[0x013B] = "Jane Example"
    exif.get_ifd(0x8825)[1] = "N"
    exif.get_ifd(0x8769)[0x9286] = b"ASCII\x00\x00\x00a note"
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), (10, 20, 30)).save(buffer, "JPEG", exif=exif)
    (tmp_path / "photo.jpg").write_bytes(buffer.getvalue())
    public = run("--public", ".", cwd=tmp_path)
    for field in ("Artist", "GPS", "UserComment"):
        assert f"photo.jpg: picture metadata EXIF {field}, {PUBLIC}" in public.lines
    private = run("--config", config, ".", cwd=tmp_path)
    assert "photo.jpg: picture metadata EXIF Artist, names.txt line 4" in private.lines
    assert "Jane" not in private.output


def test_jpeg_comments_xmp_and_iptc(tmp_path, kit, config, run):
    xmp = b"http://ns.adobe.com/xap/1.0/\x00<x:xmpmeta><dc:creator>Jane Example</dc:creator></x:xmpmeta>"
    picture = jpeg_with((0xFE, b"a comment"), (0xE1, xmp), (0xED, b"Photoshop 3.0\x008BIM"))
    (tmp_path / "photo.jpg").write_bytes(picture)
    public = run("--public", ".", cwd=tmp_path)
    for field in ("JPEG comment", "XMP", "IPTC"):
        assert f"photo.jpg: picture metadata {field}, {PUBLIC}" in public.lines
    private = run("--config", config, ".", cwd=tmp_path)
    assert "photo.jpg: picture metadata XMP, names.txt line 4" in private.lines


def test_exif_in_a_tiff_and_a_webp(tmp_path, kit, run):
    tiff = make_tiff({0x013C: "office-laptop-07"}, exif={0xA430: b"Someone\x00"}, gps={1: b"N\x00"})
    (tmp_path / "scan.tif").write_bytes(tiff)
    chunk = b"Exif\x00\x00" + tiff
    webp = b"RIFF" + struct.pack("<I", 4 + 8 + len(chunk)) + b"WEBP" + b"EXIF" + struct.pack("<I", len(chunk)) + chunk
    (tmp_path / "photo.webp").write_bytes(webp)
    result = run("--public", ".", cwd=tmp_path)
    for name in ("scan.tif", "photo.webp"):
        for field in ("HostComputer", "CameraOwnerName", "GPS"):
            assert f"{name}: picture metadata EXIF {field}, {PUBLIC}" in result.lines
    assert "laptop" not in result.output


def test_a_gif_comment(tmp_path, run):
    gif = b"GIF89a" + struct.pack("<HHBBB", 1, 1, 0, 0, 0) + b"\x21\xfe\x09a comment\x00" + b"\x3b"
    (tmp_path / "anim.gif").write_bytes(gif)
    result = run("--public", ".", cwd=tmp_path)
    assert f"anim.gif: picture metadata GIF comment, {PUBLIC}" in result.lines


def test_an_emf_description(tmp_path, config, run):
    text = "Drawn for Jane Example\x00\x00".encode("utf-16-le")
    header = struct.pack("<II", 1, 88 + len(text)) + b"\x00" * 32 + b" EMF" + b"\x00" * 16
    header += struct.pack("<II", len(text) // 2, 88) + b"\x00" * 20
    (tmp_path / "figure.emf").write_bytes(header + text)
    public = run("--public", ".", cwd=tmp_path)
    assert f"figure.emf: picture metadata EMF description, {PUBLIC}" in public.lines
    private = run("--config", config, ".", cwd=tmp_path)
    assert "figure.emf: picture metadata EMF description, names.txt line 4" in private.lines


def test_pictures_are_found_by_content_not_name(tmp_path, kit, run):
    (tmp_path / "data.bin").write_bytes(kit.make_png(chunks=[(b"tEXt", b"Author\x00x")]))
    result = run("--public", ".", cwd=tmp_path)
    assert f"data.bin: picture metadata PNG tEXt Author, {PUBLIC}" in result.lines


# ---------------------------------------------------------------- SVG

SVG_HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"'


def test_svg_metadata_comments_editor_names_and_links(tmp_path, run):
    (tmp_path / "logo.svg").write_text(
        SVG_HEAD + ' xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd" sodipodi:docname="x.svg">\n'
        '<metadata><title>t</title></metadata>\n<!-- drawn by hand -->\n'
        '<a xlink:href="https://example.com/"><rect width="1" height="1"/></a>\n'
        '<a href="https://www.gov.uk/x"><rect width="1" height="1"/></a>\n</svg>\n', encoding="utf-8")
    result = run("--public", ".", cwd=tmp_path)
    for field in ("SVG metadata", "SVG comment", "SVG editor file name"):
        assert f"logo.svg: picture metadata {field}, {PUBLIC}" in result.lines
    assert "logo.svg: link, external target not on the allowed list" in result.lines
    assert sum("link" in line for line in result.lines) == 1


def test_svg_text_and_colours_against_the_lists(tmp_path, config, run):
    (tmp_path / "logo.svg").write_text(
        SVG_HEAD + '>\n<text fill="#123ABC">Jane Example</text>\n</svg>\n', encoding="utf-8")
    result = run("--config", config, ".", cwd=tmp_path)
    assert "logo.svg:3: text, names.txt line 4" in result.lines
    assert "logo.svg:3: colour, palette.txt line 2" in result.lines


def test_a_clean_svg_and_markdown_comments_pass(tmp_path, run):
    (tmp_path / "logo.svg").write_text(SVG_HEAD + '>\n<rect width="1" height="1"/>\n</svg>\n', encoding="utf-8")
    (tmp_path / "notes.md").write_text("<!-- a note -->\n<svg><rect/></svg>\n", encoding="utf-8")
    assert run("--public", ".", cwd=tmp_path).code == 0


# ---------------------------------------------------------------- reference pictures

def _pattern(size, horizontal):
    picture = Image.new("RGB", (64, 64), (255, 255, 255))
    for x in range(64):
        for y in range(64):
            dark = (x < 32) if horizontal else (y < 32)
            if dark or (40 <= x < 56 and 40 <= y < 56):
                picture.putpixel((x, y), (20, 30, 120))
    return picture.resize((size, size))


def _encode(picture, kind):
    buffer = io.BytesIO()
    picture.save(buffer, kind)
    return buffer.getvalue()


@needs_pillow
def test_a_picture_that_looks_like_a_reference(tmp_path, kit, run):
    reference = _encode(_pattern(64, True), "PNG")
    cfg = kit.write_config(tmp_path / "cfg", pictures={"mark.png": reference})
    target = tmp_path / "t"
    target.mkdir()
    (target / "copy.png").write_bytes(reference)
    (target / "resaved.jpg").write_bytes(_encode(_pattern(96, True), "JPEG"))
    (target / "different.png").write_bytes(_encode(_pattern(64, False), "PNG"))
    result = run("--config", cfg, ".", cwd=target)
    assert "copy.png: picture, same as reference picture 1" in result.lines
    assert "resaved.jpg: picture, looks like reference picture 1" in result.lines
    assert not any(line.startswith("different.png") for line in result.lines)


@needs_pillow
def test_without_pillow_pictures_are_compared_by_exact_hash_only(tmp_path, kit, scan, monkeypatch):
    reference = _encode(_pattern(64, True), "PNG")
    cfg = kit.write_config(tmp_path / "cfg", pictures={"mark.png": reference})
    target = tmp_path / "t"
    target.mkdir()
    (target / "copy.png").write_bytes(reference)
    (target / "resaved.jpg").write_bytes(_encode(_pattern(96, True), "JPEG"))
    monkeypatch.setattr(scan, "Image", None)
    out = io.StringIO()
    code = scan.run(["--config", str(cfg), "."], target, {}, tmp_path, out)
    text = out.getvalue()
    assert code == 1
    assert text.count("pictures compared by exact hash only") == 1
    assert "copy.png: picture, same as reference picture 1" in text
    assert "resaved.jpg" not in text
