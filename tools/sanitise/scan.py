#!/usr/bin/env python3
"""The sanitising scan: finds anything in a repository that could identify a past client.

    python3 tools/sanitise/scan.py [--all | --staged | --message-file FILE | PATH ...]
                                   [--config DIR] [--public] [--history RANGE]

With no PATH it checks every file git tracks or would track in the working tree.
--staged checks the staged versions and the identity of the commit being made.
--all also checks the git history: authors, committers, messages, refs, tags and every
file that was ever committed. --history RANGE limits the history to a range (the
pre-push hook passes one per pushed branch). --message-file checks a commit message.

The private configuration (names, client forms, palette, reference pictures) lives
outside the repository: --config DIR, else $TRINOPS_SANITISE_CONFIG, else
~/.config/trinops-sanitise/. Without one, or with --public, only the public checks run.

Every hit is one line, "<place>: <check>, <rule>". A hit never prints the text it
matched: only where it is and the number of the rule. Exit codes: 0 clean, 1 hits,
2 an error. Standard library only; Pillow, when installed, adds a comparison of
pictures by how they look. See tools/sanitise/README.md.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import io
import os
import re
import struct
import subprocess
import sys
import unicodedata
import zipfile
import zlib
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

try:  # optional: lets pictures be compared by how they look
    from PIL import Image
except ImportError:  # pragma: no cover (depends on the machine)
    Image = None

HERE = Path(__file__).resolve().parent
CONFIG_VARIABLE = "TRINOPS_SANITISE_CONFIG"
LOOKALIKE_DISTANCE = 6          # bits of 64 that may differ for "looks like"
MAX_DEPTH = 4                   # zips inside zips
MAX_MEMBER_BYTES = 200 * 1024 * 1024
PUBLIC_RULE = "present (not allowed in public files)"
NOT_ALLOWED = "not on the allowed list"
REDACTED = "***"


class ScanError(Exception):
    """A problem that stops the scan (exit code 2)."""


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


# --------------------------------------------------------------------------- configuration

class Rule:
    __slots__ = ("label", "regex")

    def __init__(self, label: str, regex):
        self.label = label
        self.regex = regex


class Picture:
    __slots__ = ("label", "path", "sha256", "look")

    def __init__(self, label: str, path: Path, sha256: str, look):
        self.label = label
        self.path = path
        self.sha256 = sha256
        self.look = look


class Config:
    def __init__(self, source: Path | None = None):
        self.source = source
        self.names: list[Rule] = []
        self.forms: list[Rule] = []
        self.palette: list[tuple[str, str]] = []
        self.pictures: list[Picture] = []

    @property
    def rules(self) -> list[Rule]:
        return self.names + self.forms

    @property
    def empty(self) -> bool:
        return not (self.names or self.forms or self.palette or self.pictures)


def _numbered_lines(path: Path):
    text = path.read_text(encoding="utf-8-sig")
    for number, line in enumerate(text.split("\n"), start=1):
        yield number, line.rstrip("\r")


def _skip(line: str) -> bool:
    return not line.strip() or line.lstrip().startswith("#")


def _compile(pattern: str, flags: int, where: str):
    try:
        regex = re.compile(nfc(pattern), flags)
    except re.error:
        raise ScanError(f"{where}: not a valid pattern") from None
    if regex.search(""):
        raise ScanError(f"{where}: the pattern matches empty text")
    return regex


def load_config(folder: Path) -> Config:
    """Read the private configuration. Any file may be missing."""
    config = Config(folder)
    names = folder / "names.txt"
    if names.is_file():
        for number, line in _numbered_lines(names):
            if _skip(line):
                continue
            flag, tab, pattern = line.partition("\t")
            where = f"names.txt line {number}"
            if not tab or flag.strip() not in ("i", "c") or not pattern:
                raise ScanError(f"{where}: expected i or c, a tab, then a pattern")
            flags = re.IGNORECASE if flag.strip() == "i" else 0
            config.names.append(Rule(where, _compile(pattern, flags, where)))
    forms = folder / "client-forms.txt"
    if forms.is_file():
        for number, line in _numbered_lines(forms):
            if _skip(line):
                continue
            where = f"client-forms.txt line {number}"
            config.forms.append(Rule(f"client form {number}", _compile(line, re.IGNORECASE, where)))
    palette = folder / "palette.txt"
    if palette.is_file():
        for number, line in _numbered_lines(palette):
            match = re.fullmatch(r"#?([0-9A-Fa-f]{6})", line.strip())
            if not match and _skip(line):  # "#12AB34" is a colour, "# note" a comment
                continue
            if not match:
                raise ScanError(f"palette.txt line {number}: expected a six-digit hex colour")
            config.palette.append((f"palette.txt line {number}", match.group(1).upper()))
    pictures = folder / "pictures"
    if pictures.is_dir():
        files = sorted(p for p in pictures.iterdir()
                       if p.is_file() and p.name != "README.txt" and not p.name.startswith("."))
        for index, path in enumerate(files, start=1):
            data = path.read_bytes()
            config.pictures.append(Picture(f"reference picture {index}", path,
                                           hashlib.sha256(data).hexdigest(), None))
    return config


def find_config(cli_value: str | None, environ, home: Path | None) -> Path | None:
    """--config, else the environment variable, else ~/.config/trinops-sanitise/."""
    if cli_value:
        folder = Path(cli_value).expanduser()
        if not folder.is_dir():
            raise ScanError("--config names a folder that does not exist")
        return folder
    value = environ.get(CONFIG_VARIABLE)
    if value:
        folder = Path(value).expanduser()
        if not folder.is_dir():
            raise ScanError(f"{CONFIG_VARIABLE} names a folder that does not exist")
        return folder
    if home is None:
        return None
    folder = home / ".config" / "trinops-sanitise"
    return folder if folder.is_dir() else None


def load_allowed(name: str) -> list[str]:
    """One of the repository's public allowed lists, next to this script."""
    path = HERE / name
    if not path.is_file():
        return []
    return [line.strip() for _, line in _numbered_lines(path) if not _skip(line)]


# --------------------------------------------------------------------------- report

class Report:
    """Prints each hit and note once, with every place redacted against the rules."""

    def __init__(self, out=None):
        self.out = out or sys.stdout
        self.rules: list[Rule] = []
        self.seen: set[str] = set()
        self.hits = 0
        self.notes = 0
        self.files = 0
        self.commits = 0

    def redact(self, text: str) -> str:
        text = nfc(text)
        for rule in self.rules:
            text = rule.regex.sub(REDACTED, text)
        return text

    def say(self, line: str):
        print(self.redact(line), file=self.out)

    def _emit(self, line: str) -> bool:
        if line in self.seen:
            return False
        self.seen.add(line)
        print(line, file=self.out)
        return True

    def hit(self, place: str, check: str, rule: str):
        if self._emit(f"{self.redact(place)}: {check}, {rule}"):
            self.hits += 1

    def note(self, place: str, text: str):
        if self._emit(f"{self.redact(place)}: note, {text}"):
            self.notes += 1


# --------------------------------------------------------------------------- content kinds

def decode_text(data: bytes) -> str | None:
    """The text of a file, or None if it looks binary."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError:
            return None
    if b"\x00" in data[:8192]:
        return None
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    sample = data[:8192]
    printable = sum(1 for b in sample if b >= 0x20 or b in (9, 10, 13))
    if sample and printable / len(sample) >= 0.95:
        return data.decode("cp1252", errors="replace")
    return None


STRING_RUNS = (
    re.compile(rb"(?:[\x20-\x7e\t]|[\xc2-\xf4][\x80-\xbf]{1,3}){4,}"),
    re.compile(rb"(?:[\x20-\x7e]\x00){4,}"),
    re.compile(rb"(?:\x00[\x20-\x7e]){4,}"),
)


def binary_strings(data: bytes) -> str:
    """Readable runs in a binary file: UTF-8, UTF-16LE and UTF-16BE."""
    utf8, little, big = STRING_RUNS
    runs = [m.decode("utf-8", "replace") for m in utf8.findall(data)]
    runs += [m.decode("utf-16-le", "replace") for m in little.findall(data)]
    runs += [m.decode("utf-16-be", "replace") for m in big.findall(data)]
    return nfc("\n".join(runs))


def palette_regex(colour: str):
    red, green, blue = (int(colour[i:i + 2], 16) for i in (0, 2, 4))
    return re.compile(
        rf"(?<![0-9A-Fa-f]){colour}(?![0-9A-Fa-f])"
        rf"|rgba?\(\s*{red}\s*,\s*{green}\s*,\s*{blue}\s*[,)]",
        re.IGNORECASE,
    )


def picture_kind(data: bytes) -> str | None:
    """The kind of picture, by its first bytes, or None."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if data[:4] in (b"II*\x00", b"MM\x00*"):
        return "tiff"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[:2] == b"BM" and len(data) > 18 and struct.unpack("<I", data[14:18])[0] in (12, 40, 52, 56, 64, 108, 124):
        return "bmp"
    if len(data) >= 44 and data[:4] == b"\x01\x00\x00\x00" and data[40:44] == b" EMF":
        return "emf"
    if data[:4] == b"\xd7\xcd\xc6\x9a" or data[:6] in (b"\x01\x00\x09\x00\x00\x03", b"\x02\x00\x09\x00\x00\x03"):
        return "wmf"
    return None


SVG_ROOT = re.compile(r"\s*(?:<\?xml[^>]*>\s*)?(?:<!--.*?-->\s*|<!DOCTYPE[^>]*>\s*)*<svg([\s>][^>]*)", re.S | re.I)


def sniff(data: bytes, name: str = "") -> str:
    if data[:4] in (b"PK\x03\x04", b"PK\x05\x06"):
        return "zip"
    text = decode_text(data)
    if data.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"%PDF-") or (text is None and b"%PDF-" in data[:1024]):
        return "pdf"
    if picture_kind(data):
        return "picture"
    if text is None:
        return "binary"
    root = SVG_ROOT.match(text)
    if root and (name.lower().endswith(".svg") or "http://www.w3.org/2000/svg" in root.group(1)):
        return "svg"
    return "text"


# --------------------------------------------------------------------------- picture metadata

EXIF_TEXT_TAGS = {
    0x010E: "ImageDescription", 0x010F: "Make", 0x0110: "Model", 0x0131: "Software", 0x013B: "Artist",
    0x013C: "HostComputer", 0x8298: "Copyright", 0x9286: "UserComment", 0x9C9B: "XPTitle",
    0x9C9C: "XPComment", 0x9C9D: "XPAuthor", 0x9C9E: "XPKeywords", 0x9C9F: "XPSubject",
    0xA430: "CameraOwnerName", 0xA431: "BodySerialNumber", 0xA435: "LensSerialNumber",
}
EXIF_NOT_PUBLIC_HITS = {"Make", "Model"}       # the kind of camera, not who used it
EXIF_POINTERS = {0x8769, 0x8825, 0xA005}        # Exif, GPS and Interop sub-IFDs
EXIF_TYPE_SIZES = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8, 13: 4}
PNG_TEXT_CHUNKS = (b"tEXt", b"zTXt", b"iTXt")
PNG_KEYWORDS = {
    "Title", "Author", "Description", "Copyright", "Creation Time", "Software", "Disclaimer",
    "Warning", "Source", "Comment", "XML:com.adobe.xmp", "Raw profile type exif",
    "Raw profile type xmp", "Raw profile type iptc", "date:create", "date:modify", "date:timestamp",
}
KNOWN_LIBRARIES = ("matplotlib", "pillow", "pil ", "imagemagick", "graphicsmagick", "libreoffice",
                   "inkscape", "cairo", "ghostscript", "poppler", "pdftoppm", "librsvg", "skia", "qt ")
TEXT_LIMIT = 10 * 1024 * 1024


class Meta:
    """One piece of picture metadata: its label, its text, and how the public check treats it."""
    __slots__ = ("label", "value", "public")

    def __init__(self, label: str, value: str, public: str = "hit"):
        self.label = label
        self.value = value
        self.public = public  # "hit", "note" or "" (checked against the lists only)


def _inflate(data: bytes) -> bytes:
    try:
        return zlib.decompressobj().decompress(data, TEXT_LIMIT)
    except zlib.error:
        return b""


def _exif_value(tag: int, raw: bytes, order: str) -> str:
    if 0x9C9B <= tag <= 0x9C9F:
        return raw.decode("utf-16-le", "replace").strip("\x00 ")
    if tag == 0x9286:
        code, body = raw[:8], raw[8:]
        if code.startswith(b"UNICODE"):
            return body.decode("utf-16-le" if order == "<" else "utf-16-be", "replace").strip("\x00 ")
        return body.decode("latin-1").strip("\x00 ")
    return raw.decode("utf-8", "replace").strip("\x00 ")


def parse_exif(tiff: bytes) -> list[Meta]:
    """The text fields of an EXIF or TIFF block, and whether it holds a GPS position."""
    if tiff[:2] == b"II":
        order = "<"
    elif tiff[:2] == b"MM":
        order = ">"
    else:
        return []
    found: list[Meta] = []
    try:
        queue = [(struct.unpack(order + "I", tiff[4:8])[0], True)]
    except struct.error:
        return []
    seen = set()
    while queue:
        offset, first = queue.pop()
        if offset in seen or offset < 8 or offset + 2 > len(tiff):
            continue
        seen.add(offset)
        count = struct.unpack(order + "H", tiff[offset:offset + 2])[0]
        for index in range(min(count, 1000)):
            entry = offset + 2 + 12 * index
            if entry + 12 > len(tiff):
                break
            tag, kind, number = struct.unpack(order + "HHI", tiff[entry:entry + 8])
            if tag in EXIF_POINTERS:
                if tag == 0x8825:
                    found.append(Meta("EXIF GPS", ""))
                queue.append((struct.unpack(order + "I", tiff[entry + 8:entry + 12])[0], False))
                continue
            size = EXIF_TYPE_SIZES.get(kind, 1) * number
            if size <= 4:
                raw = tiff[entry + 8:entry + 8 + size]
            else:
                start = struct.unpack(order + "I", tiff[entry + 8:entry + 12])[0]
                raw = tiff[start:start + min(size, TEXT_LIMIT)]
            if tag in EXIF_TEXT_TAGS:
                name = EXIF_TEXT_TAGS[tag]
                value = _exif_value(tag, raw, order)
                if value:
                    found.append(Meta(f"EXIF {name}", value, "" if name in EXIF_NOT_PUBLIC_HITS else "hit"))
            elif kind == 2:
                found.append(Meta("EXIF text", raw.decode("utf-8", "replace").strip("\x00 "), ""))
        if first:  # IFD0 links to IFD1, the thumbnail's
            link = offset + 2 + 12 * count
            if link + 4 <= len(tiff):
                queue.append((struct.unpack(order + "I", tiff[link:link + 4])[0], True))
    return found


def png_metadata(data: bytes) -> list[Meta]:
    found, position = [], 8
    while position + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[position:position + 8])
        body = data[position + 8:position + 8 + length]
        position += 12 + length
        if kind == b"IEND":
            break
        if kind == b"eXIf":
            found += parse_exif(body)
            continue
        if kind not in PNG_TEXT_CHUNKS:
            continue
        key, _, rest = body.partition(b"\x00")
        if kind == b"tEXt":
            value = rest.decode("latin-1")
        elif kind == b"zTXt":
            value = _inflate(rest[1:]).decode("latin-1")
        else:
            compressed = rest[:1] == b"\x01"
            _language, _, rest = rest[2:].partition(b"\x00")
            translated, _, text = rest.partition(b"\x00")
            value = translated.decode("utf-8", "replace") + "\n" + (
                _inflate(text) if compressed else text).decode("utf-8", "replace")
        keyword = key.decode("latin-1")
        shown = keyword if keyword in PNG_KEYWORDS else "(a custom keyword)"
        public = "hit"
        if keyword == "Software" and any(lib in value.lower() + " " for lib in KNOWN_LIBRARIES):
            public = "note"
        found.append(Meta(f"PNG {kind.decode()} {shown}", keyword + "\n" + value, public))
    return found


def jpeg_metadata(data: bytes) -> list[Meta]:
    found, position = [], 2
    while position + 4 <= len(data):
        if data[position] != 0xFF:
            break
        marker = data[position + 1]
        if marker == 0xFF:
            position += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            position += 2
            continue
        if marker in (0xD9, 0xDA):  # metadata comes before the image data
            break
        length = struct.unpack(">H", data[position + 2:position + 4])[0]
        body = data[position + 4:position + 2 + length]
        position += 2 + length
        if marker == 0xE1 and body.startswith(b"Exif\x00"):
            found += parse_exif(body[6:])
        elif marker == 0xE1 and body.startswith(b"http://ns.adobe.com/x"):
            found.append(Meta("XMP", body.decode("utf-8", "replace")))
        elif marker == 0xED:
            found.append(Meta("IPTC", body.decode("latin-1")))
        elif marker == 0xFE:
            found.append(Meta("JPEG comment", body.decode("utf-8", "replace")))
    return found


def webp_metadata(data: bytes) -> list[Meta]:
    found, position = [], 12
    while position + 8 <= len(data):
        kind = data[position:position + 4]
        size = struct.unpack("<I", data[position + 4:position + 8])[0]
        body = data[position + 8:position + 8 + size]
        position += 8 + size + (size & 1)
        if kind == b"EXIF":
            found += parse_exif(body[6:] if body.startswith(b"Exif\x00") else body)
        elif kind == b"XMP ":
            found.append(Meta("XMP", body.decode("utf-8", "replace")))
    return found


def gif_metadata(data: bytes) -> list[Meta]:
    found = []
    if len(data) < 13:
        return found
    position = 13
    packed = data[10]
    if packed & 0x80:
        position += 3 * (2 ** ((packed & 7) + 1))

    def blocks(at):
        chunks = []
        while at < len(data) and data[at]:
            chunks.append(data[at + 1:at + 1 + data[at]])
            at += 1 + data[at]
        return b"".join(chunks), at + 1

    while position < len(data):
        introducer = data[position]
        if introducer == 0x21 and position + 1 < len(data):
            label = data[position + 1]
            body, position = blocks(position + 2)
            if label == 0xFE:
                found.append(Meta("GIF comment", body.decode("latin-1")))
            elif label == 0xFF and body.startswith(b"XMP DataXMP"):
                found.append(Meta("XMP", body.decode("utf-8", "replace")))
        elif introducer == 0x2C and position + 10 <= len(data):
            flags = data[position + 9]
            position += 10
            if flags & 0x80:
                position += 3 * (2 ** ((flags & 7) + 1))
            _, position = blocks(position + 1)
        else:
            break
    return found


def emf_metadata(data: bytes) -> list[Meta]:
    if len(data) < 68:
        return []
    count, offset = struct.unpack("<II", data[60:68])
    if not count or offset + 2 * count > len(data):
        return []
    text = data[offset:offset + 2 * count].decode("utf-16-le", "replace").replace("\x00", " ").strip()
    return [Meta("EMF description", text)] if text else []


def picture_metadata(kind: str | None, data: bytes) -> list[Meta]:
    readers = {"png": png_metadata, "jpeg": jpeg_metadata, "tiff": parse_exif, "webp": webp_metadata,
               "gif": gif_metadata, "emf": emf_metadata}
    reader = readers.get(kind or "")
    try:
        return reader(data) if reader else []
    except (struct.error, IndexError, ValueError):
        return []


def look_of(data: bytes):
    """A 64-bit average hash of a picture, or None if Pillow can't read it or it is flat."""
    if Image is None:
        return None
    try:
        with Image.open(io.BytesIO(data)) as picture:
            picture = picture.convert("RGBA")
            background = Image.new("RGBA", picture.size, (255, 255, 255, 255))
            background.alpha_composite(picture)
            resample = getattr(Image, "Resampling", Image).LANCZOS
            pixels = background.convert("L").resize((8, 8), resample).tobytes()
    except Exception:  # any picture Pillow can't read is compared by hash only
        return None
    mean = sum(pixels) / len(pixels)
    bits = 0
    for value in pixels:
        bits = (bits << 1) | (value > mean)
    if bits == 0 or bits == (1 << 64) - 1:
        return None
    return bits


# --------------------------------------------------------------------------- PDF

PDF_FIELD = re.compile(
    rb"/(Author|Title|Subject|Keywords|Creator|Producer)\s*"
    rb"(\((?:\\.|[^\\()]|\((?:\\.|[^\\()])*\))*\)|<[0-9A-Fa-f\s]*>)", re.S)
PDF_LINK = re.compile(rb"/URI\s*(\((?:\\.|[^\\()])*\)|<[0-9A-Fa-f\s]*>)", re.S)
PDF_PUBLIC_FIELDS = {"Author", "Title", "Subject", "Keywords"}
PDF_STREAM = re.compile(rb"(?<!end)stream\r?\n")
XMP_FIELD = re.compile(r"<(dc:creator|dc:title|dc:subject|dc:description|pdf:Keywords)>(.*?)</\1>", re.S)
PDF_ESCAPES = {ord("n"): b"\n", ord("r"): b"\r", ord("t"): b"\t", ord("b"): b"\b", ord("f"): b"\f"}


def pdf_string(raw: bytes) -> str:
    if raw.startswith(b"<"):
        digits = re.sub(rb"[^0-9A-Fa-f]", b"", raw[1:-1])
        value = bytes.fromhex((digits + b"0" * (len(digits) % 2)).decode())
    else:
        body, out, index = raw[1:-1], bytearray(), 0
        while index < len(body):
            char = body[index]
            if char != 0x5C or index + 1 >= len(body):
                out.append(char)
                index += 1
                continue
            following = body[index + 1]
            if following in PDF_ESCAPES:
                out += PDF_ESCAPES[following]
                index += 2
            elif 0x30 <= following <= 0x37:
                digits = re.match(rb"[0-7]{1,3}", body[index + 1:index + 4]).group(0)
                out.append(int(digits, 8) & 0xFF)
                index += 1 + len(digits)
            elif following in (0x0A, 0x0D):
                index += 2
            else:
                out.append(following)
                index += 2
        value = bytes(out)
    if value.startswith(b"\xfe\xff"):
        return value[2:].decode("utf-16-be", "replace")
    if value.startswith(b"\xef\xbb\xbf"):
        return value[3:].decode("utf-8", "replace")
    return value.decode("latin-1")


def pdf_streams(data: bytes) -> list[bytes]:
    streams = []
    for match in PDF_STREAM.finditer(data):
        end = data.find(b"endstream", match.end())
        if end < 0:
            break
        body = data[match.end():end]
        inflated = _inflate(body)
        streams.append(inflated if inflated else body)
    return streams


# --------------------------------------------------------------------------- Office parts

OFFICE_XML_SUFFIXES = (".xml", ".rels", ".vml")
CORE_FIELDS = {"creator": "dc:creator", "lastModifiedBy": "cp:lastModifiedBy", "title": "dc:title",
               "subject": "dc:subject", "keywords": "cp:keywords", "description": "dc:description"}
APP_FIELDS = {"Company": "Company", "Manager": "Manager"}
PERSON_ATTRIBUTES = {"author", "initials", "userId", "displayName"}
PERSON_ELEMENTS = {"cmAuthor", "author", "person"}
THEME_ELEMENTS = {"theme", "clrScheme", "fontScheme", "fmtScheme"}
ALT_TEXT_ELEMENTS = {"cNvPr", "docPr"}
PARAGRAPH_ELEMENTS = {"p", "si", "is"}
TEXT_ELEMENTS = {"t", "delText"}
COLOUR_ATTRIBUTE = re.compile(
    r'\b(?:[A-Za-z0-9]+:)?(val|color|fill|lastClr|rgb|fillcolor|strokecolor)\s*=\s*'
    r'"#?([0-9A-Fa-f]{6}(?:[0-9A-Fa-f]{2})?)"')
FIELD_LINK = re.compile(r'\b(?:HYPERLINK|INCLUDEPICTURE|INCLUDETEXT)\s+(\\l\s+)?"([^"]*)"')


def local(tag) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def part_label(member: str) -> str:
    low = member.lower()
    if low.startswith("docprops/"):
        return "document properties"
    if low.startswith("customxml/"):
        return "custom XML"
    if "theme/" in low:
        return "theme"
    if re.search(r"(^|/)(header|footer)\d*\.xml$", low):
        return "header or footer"
    if "comment" in low or "/persons/" in low or low.endswith("people.xml"):
        return "comment"
    if low.endswith(".rels"):
        return "link"
    return "office part"


def decode_xml(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace")
    return data.decode("utf-8-sig", "replace")


# --------------------------------------------------------------------------- the scanner

class Scanner:
    def __init__(self, config: Config, report: Report, public_only: bool):
        self.config = config
        self.report = report
        self.public_only = public_only
        self.rules = [] if public_only else config.rules
        self.palette_hex = [] if public_only else list(config.palette)
        self.palette = [(label, palette_regex(c)) for label, c in self.palette_hex]
        self.report.rules = self.rules
        self.allowed_authors = {a.lower() for a in load_allowed("allowed-authors.txt")}
        self.allowed_properties = set(load_allowed("allowed-properties.txt"))
        self.allowed_domains = [d.lower() for d in load_allowed("allowed-domains.txt")]
        self.paths_done: set[str] = set()
        self.blob_ids: set[str] = set()
        self.pictures = [] if public_only else config.pictures
        for picture in self.pictures:
            picture.look = look_of(picture.path.read_bytes())
        self.object_format = "sha1"

    # ---- rules

    def rule_hits(self, text: str) -> list[Rule]:
        if not self.rules or not text:
            return []
        text = nfc(text)
        return [rule for rule in self.rules if rule.regex.search(text)]

    # ---- names of files and folders

    def check_path(self, relpath: str, prefix: str = ""):
        parts = [p for p in relpath.split("/") if p]
        for index, part in enumerate(parts):
            sub = "/".join(parts[:index + 1])
            if sub in self.paths_done:
                continue
            self.paths_done.add(sub)
            kind = "file name" if index == len(parts) - 1 else "folder name"
            for rule in self.rule_hits(part):
                self.report.hit(prefix + sub, kind, rule.label)

    # ---- one file's content, whatever it is

    def check_blob(self, place: str, data: bytes, depth: int = 0):
        kind = sniff(data, place)
        if kind == "zip":
            self.check_zip(place, data, depth)
        elif kind == "picture":
            self.check_picture(place, data, picture_kind(data))
        elif kind == "pdf":
            self.check_pdf(place, data)
        elif kind == "svg":
            self.check_svg(place, data, decode_text(data) or "")
        elif kind == "text":
            self.check_text(place, decode_text(data) or "")
        else:
            self.check_binary(place, data)
            self.report.note(place, "not read (a binary file of an unknown kind"
                             + ("; searched for plain text only)" if self.rules else ")"))

    def check_text(self, place: str, text: str):
        text = nfc(text)
        versions = [text]
        unescaped = html.unescape(text)
        if unescaped != text:
            versions.append(unescaped)
        for version in versions:
            for rule in self.rules:
                for match in rule.regex.finditer(version):
                    line = version.count("\n", 0, match.start()) + 1
                    self.report.hit(f"{place}:{line}", "text", rule.label)
        for label, regex in self.palette:
            for match in regex.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                self.report.hit(f"{place}:{line}", "colour", label)

    def check_binary(self, place: str, data: bytes, already: set | None = None):
        if not self.rules:
            return
        strings = binary_strings(data)
        for rule in self.rules:
            if already and rule.label in already:
                continue
            if rule.regex.search(strings):
                self.report.hit(place, "text in binary file", rule.label)

    def allowed_url(self, url: str) -> bool:
        """https:// to an allowed domain or one of its subdomains."""
        try:
            parts = urlsplit(url.strip())
            host = (parts.hostname or "").lower()
        except ValueError:
            return False
        return (parts.scheme.lower() == "https" and bool(host)
                and any(host == d or host.endswith("." + d) for d in self.allowed_domains))

    def allowed_value(self, value: str) -> bool:
        value = value.strip()
        return not value or value in self.allowed_properties

    # ---- zips and Office files

    def check_zip(self, place: str, data: bytes, depth: int):
        try:
            archive = zipfile.ZipFile(io.BytesIO(data))
            infos = archive.infolist()
        except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, ValueError, EOFError):
            self.check_binary(place, data)
            self.report.note(place, "not read (a damaged zip file)")
            return
        office = any(info.filename == "[Content_Types].xml" for info in infos)
        for info in infos:
            member = info.filename
            member_place = f"{place} > {member}"
            for rule in self.rule_hits(member):
                self.report.hit(member_place, "part name", rule.label)
            if info.is_dir():
                continue
            if info.flag_bits & 0x1:
                self.report.note(member_place, "not read (encrypted)")
                continue
            if info.file_size > MAX_MEMBER_BYTES:
                self.report.note(member_place, "not read (too large)")
                continue
            try:
                content = archive.read(info)
            except (zipfile.BadZipFile, zlib.error, OSError, NotImplementedError, EOFError, RuntimeError):
                self.report.note(member_place, "not read (damaged)")
                continue
            if office and member.lower().endswith(OFFICE_XML_SUFFIXES):
                self.check_office_part(place, member, content)
            elif depth >= MAX_DEPTH:
                self.report.note(member_place, "not read (nested too deeply)")
            else:
                self.check_blob(member_place, content, depth + 1)

    def check_office_part(self, outer: str, member: str, data: bytes):
        place = f"{outer} > {member}"
        lower = member.lower()
        text = decode_xml(data)
        try:
            root = ET.fromstring(data)
        except ET.ParseError:
            root = None
            self.report.note(place, "not read as XML (searched as plain text)")
        done: set[str] = set()

        def found(check: str, rule: Rule):
            self.report.hit(place, check, rule.label)
            done.add(rule.label)

        if lower.startswith("customxml/"):
            self.report.hit(f"{outer} > customXml/", "custom XML", PUBLIC_RULE)
        if root is not None:
            fields = {"docprops/core.xml": CORE_FIELDS, "docprops/app.xml": APP_FIELDS}.get(lower, {})
            for element in root.iter():
                tag = local(element.tag)
                if tag in fields:
                    value = "".join(element.itertext()).strip()
                    if not self.allowed_value(value):
                        self.report.hit(place, f"document property {fields[tag]}", NOT_ALLOWED)
                    for rule in self.rule_hits(value):
                        found(f"document property {fields[tag]}", rule)
                if tag == "property" and lower == "docprops/custom.xml":
                    self.report.hit(place, "custom document property", PUBLIC_RULE)
                if tag == "Relationship" and element.get("TargetMode") == "External":
                    target = element.get("Target", "")
                    if not self.allowed_url(target):
                        rid = element.get("Id", "")  # printed only in its usual shape: it could be any text
                        shown = rid if re.fullmatch(r"rId\d+", rid) else "an unusual id"
                        self.report.hit(place, "link", f"external target {NOT_ALLOWED} ({shown})")
                    for rule in self.rule_hits(target):
                        found("link", rule)
                for key, value in element.attrib.items():
                    name = local(key)
                    if name in PERSON_ATTRIBUTES or (name == "name" and tag in PERSON_ELEMENTS):
                        if not self.allowed_value(value):
                            self.report.hit(place, "person named in a comment or tracked change", NOT_ALLOWED)
                if tag == "author" and not self.allowed_value(element.text or ""):
                    self.report.hit(place, "person named in a comment or tracked change", NOT_ALLOWED)
                if tag in THEME_ELEMENTS:
                    for rule in self.rule_hits(element.get("name", "")):
                        found("theme name", rule)
                if tag in ALT_TEXT_ELEMENTS:
                    for attribute in ("descr", "title"):
                        for rule in self.rule_hits(element.get(attribute, "")):
                            found("alt text", rule)
        unescaped = nfc(html.unescape(text))
        sources = [unescaped] + (["".join(root.itertext())] if root is not None else [])
        for source in sources:
            for match in FIELD_LINK.finditer(source):
                if match.group(1):  # \l: a place in the same document
                    continue
                if not self.allowed_url(match.group(2)):
                    self.report.hit(place, "link", f"external target {NOT_ALLOWED} (a field)")
                for rule in self.rule_hits(match.group(2)):
                    found("link", rule)
        for match in COLOUR_ATTRIBUTE.finditer(text):
            attribute, value = match.group(1), match.group(2).upper()
            if len(value) == 8:
                if attribute != "rgb":  # eight digits elsewhere are ids, not colours
                    continue
                value = value[2:]
            for label, colour in self.palette_hex:
                if value == colour:
                    self.report.hit(place, "colour", label)
        label = part_label(member)
        for rule in self.rules:
            if rule.label not in done and rule.regex.search(unescaped):
                found(label, rule)
        if root is not None and self.rules:
            for element in root.iter():
                if local(element.tag) not in PARAGRAPH_ELEMENTS:
                    continue
                joined = "".join(t.text or "" for t in element.iter() if local(t.tag) in TEXT_ELEMENTS)
                for rule in self.rule_hits(joined):
                    if rule.label not in done:
                        found("text split across runs", rule)

    # ---- pictures

    def compare_picture(self, place: str, data: bytes):
        if not self.pictures:
            return
        digest = hashlib.sha256(data).hexdigest()
        for picture in self.pictures:
            if digest == picture.sha256:
                self.report.hit(place, "picture", f"same as {picture.label}")
                return
        look = look_of(data)
        if look is None:
            return
        for picture in self.pictures:
            if picture.look is not None and bin(look ^ picture.look).count("1") <= LOOKALIKE_DISTANCE:
                self.report.hit(place, "picture", f"looks like {picture.label}")

    def check_metadata(self, place: str, items: list[Meta]) -> set[str]:
        """Public: metadata present is a hit. Private: its text against the lists."""
        done: set[str] = set()
        for item in items:
            check = f"picture metadata {item.label}"
            if item.public == "hit":
                self.report.hit(place, check, PUBLIC_RULE)
            elif item.public == "note":
                self.report.note(place, f"{check} names a known library")
            for rule in self.rule_hits(item.value):
                self.report.hit(place, check, rule.label)
                done.add(rule.label)
        return done

    def check_picture(self, place: str, data: bytes, kind: str | None):
        self.compare_picture(place, data)
        done = self.check_metadata(place, picture_metadata(kind, data))
        self.check_binary(place, data, done)

    def check_svg(self, place: str, data: bytes, text: str):
        self.check_text(place, text)
        self.compare_picture(place, data)
        if re.search(r"<(?:\w+:)?metadata[\s>/]", text):
            self.report.hit(place, "picture metadata SVG metadata", PUBLIC_RULE)
        if "<!--" in text:
            self.report.hit(place, "picture metadata SVG comment", PUBLIC_RULE)
        if re.search(r"\b(?:sodipodi:docname|sodipodi:absref|\w+:export-filename)\s*=", text):
            self.report.hit(place, "picture metadata SVG editor file name", PUBLIC_RULE)
        for match in re.finditer(r"\b(?:xlink:)?href\s*=\s*[\"']([^\"']*)[\"']", text):
            target = html.unescape(match.group(1)).strip()
            if target and not target.startswith(("#", "data:")) and not self.allowed_url(target):
                self.report.hit(place, "link", f"external target {NOT_ALLOWED}")

    # ---- PDF

    def check_pdf(self, place: str, data: bytes):
        blobs = [data] + pdf_streams(data)
        done: set[str] = set()

        def property_value(check: str, value: str, public: bool):
            if public and not self.allowed_value(value):
                self.report.hit(place, check, NOT_ALLOWED)
            for rule in self.rule_hits(value):
                self.report.hit(place, check, rule.label)
                done.add(rule.label)

        for blob in blobs:
            for match in PDF_FIELD.finditer(blob):
                key = match.group(1).decode()
                property_value(f"PDF property {key}", pdf_string(match.group(2)), key in PDF_PUBLIC_FIELDS)
            for match in PDF_LINK.finditer(blob):
                target = pdf_string(match.group(1))
                if not self.allowed_url(target):
                    self.report.hit(place, "link", f"external target {NOT_ALLOWED}")
                for rule in self.rule_hits(target):
                    self.report.hit(place, "link", rule.label)
                    done.add(rule.label)
            if b"<x:xmpmeta" in blob or b"<rdf:RDF" in blob:
                for match in XMP_FIELD.finditer(blob.decode("utf-8", "replace")):
                    value = " ".join(re.sub(r"<[^>]+>", " ", match.group(2)).split())
                    property_value(f"PDF property XMP {match.group(1)}", html.unescape(value), True)
        if self.rules:
            strings = "\n".join(binary_strings(blob) for blob in blobs)
            for rule in self.rules:
                if rule.label not in done and rule.regex.search(strings):
                    self.report.hit(place, "text in PDF", rule.label)

    # ---- people and messages in git

    def check_identity(self, place: str, role: str, name: str, email: str):
        if email.strip().lower() not in self.allowed_authors:
            self.report.hit(place, f"{role} email", "not on the allowed authors list")
        for rule in self.rule_hits(name):
            self.report.hit(place, f"{role} name", rule.label)
        for rule in self.rule_hits(email):
            self.report.hit(place, f"{role} email", rule.label)

    def check_message(self, place: str, check: str, message: str):
        for rule in self.rule_hits(message):
            self.report.hit(place, check, rule.label)

    # ---- working tree, staged files, paths

    def check_file(self, path: Path, place: str):
        self.check_path(place)
        if path.is_symlink():
            target = os.readlink(path)
            for rule in self.rule_hits(target):
                self.report.hit(place, "link target", rule.label)
            return
        try:
            data = path.read_bytes()
        except OSError:
            self.report.note(place, "not read (could not be opened)")
            return
        self.report.files += 1
        self.blob_ids.add(git_blob_id(data, self.object_format))
        self.check_blob(place, data)


def git_blob_id(data: bytes, algorithm: str = "sha1") -> str:
    digest = hashlib.new(algorithm)
    digest.update(b"blob %d\x00" % len(data))
    digest.update(data)
    return digest.hexdigest()


# --------------------------------------------------------------------------- git

def run_git(args: list[str], cwd: Path, data: bytes | None = None) -> bytes:
    try:
        completed = subprocess.run(["git", *args], cwd=str(cwd), input=data,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except FileNotFoundError:
        raise ScanError("git is not installed") from None
    if completed.returncode != 0:
        message = completed.stderr.decode("utf-8", "replace").strip().splitlines()
        raise ScanError(f"git {args[0]} failed: {message[-1] if message else 'no message'}")
    return completed.stdout


def repo_top(cwd: Path) -> Path | None:
    try:
        out = run_git(["rev-parse", "--show-toplevel"], cwd)
    except ScanError:
        return None
    return Path(out.decode("utf-8").strip())


def read_blobs(top: Path, ids: list[str]) -> dict[str, bytes]:
    """Read many git objects at once with cat-file --batch."""
    if not ids:
        return {}
    out = run_git(["cat-file", "--batch"], top, ("\n".join(ids) + "\n").encode())
    blobs, pos = {}, 0
    for object_id in ids:
        end = out.index(b"\n", pos)
        header = out[pos:end].split()
        pos = end + 1
        if len(header) < 3 or header[1] == b"missing":
            continue
        size = int(header[2])
        blobs[object_id] = out[pos:pos + size]
        pos += size + 1
    return blobs


def working_tree_files(top: Path) -> list[str]:
    out = run_git(["ls-files", "-z", "--cached", "--others", "--exclude-standard"], top)
    return sorted({p for p in out.decode("utf-8", "replace").split("\0") if p})


LOG_FORMAT = "--format=%H%x1f%an%x1f%ae%x1f%cn%x1f%ce%x1f%B%x1e"
REF_FORMAT = "--format=%(refname)%1f%(objecttype)%1f%(taggername)%1f%(taggeremail)%1f%(contents)%1e"


def check_history(scanner: Scanner, top: Path, ranges: list[str], refs: bool):
    """Commits, their files (every blob not already seen), path names, and with refs, refs and tags."""
    specs = [[spec] for spec in ranges] if ranges else [["--all"]]
    commits: set[str] = set()
    for spec in specs:
        out = run_git(["-c", "log.showSignature=false", "log", "--no-color", "--encoding=UTF-8",
                       LOG_FORMAT, *spec, "--"], top)
        for record in out.decode("utf-8", "replace").split("\x1e"):
            fields = record.lstrip("\n").split("\x1f")
            if len(fields) < 6 or fields[0] in commits:
                continue
            commit, author, author_email, committer, committer_email, message = fields[:6]
            commits.add(commit)
            place = f"commit {commit[:7]}"
            scanner.check_identity(place, "author", author, author_email)
            scanner.check_identity(place, "committer", committer, committer_email)
            scanner.check_message(place, "commit message", message)
    scanner.report.commits += len(commits)

    for spec in specs:
        out = run_git(["log", "--name-only", "--no-renames", "-m", "--format=", "-z", *spec, "--"], top)
        for path in sorted({p.strip("\n") for p in out.decode("utf-8", "replace").split("\0")} - {""}):
            scanner.check_path(path, "history/")

    paths: dict[str, str] = {}
    for spec in specs:
        out = run_git(["rev-list", "--objects", *spec, "--"], top)
        for line in out.decode("utf-8", "replace").splitlines():
            object_id, _, path = line.partition(" ")
            if path:
                paths.setdefault(object_id, path)
    if paths:
        kinds = run_git(["cat-file", "--batch-check=%(objectname) %(objecttype)"], top,
                        ("\n".join(paths) + "\n").encode())
        blobs = [line.split()[0] for line in kinds.decode().splitlines() if line.endswith(" blob")]
        unseen = sorted(b for b in blobs if b not in scanner.blob_ids)
        contents = read_blobs(top, unseen)
        for object_id in unseen:
            scanner.blob_ids.add(object_id)
            scanner.check_blob(f"history/{object_id[:7]}/{paths[object_id]}", contents.get(object_id, b""))

    if refs:
        out = run_git(["for-each-ref", REF_FORMAT], top)
        for record in out.decode("utf-8", "replace").split("\x1e"):
            fields = record.lstrip("\n").split("\x1f")
            if len(fields) < 5:
                continue
            refname, kind, tagger, tagger_email, contents = fields[:5]
            for rule in scanner.rule_hits(refname):
                scanner.report.hit(f"ref {refname}", "ref name", rule.label)
            if kind == "tag":
                place = f"tag {refname[len('refs/tags/'):] if refname.startswith('refs/tags/') else refname}"
                scanner.check_identity(place, "tagger", tagger, tagger_email.strip().strip("<>"))
                scanner.check_message(place, "tag message", contents)


def check_commit_identity(scanner: Scanner, top: Path):
    """The author and committer of the commit about to be made (the pre-commit hook)."""
    for role, variable in (("author", "GIT_AUTHOR_IDENT"), ("committer", "GIT_COMMITTER_IDENT")):
        ident = run_git(["var", variable], top).decode("utf-8", "replace").strip()
        match = re.match(r"^(.*?) <(.*)> \d+ [+-]\d{4}$", ident)
        name, email = (match.group(1), match.group(2)) if match else (ident, "")
        scanner.check_identity("the commit being made", role, name, email)


def check_message_file(scanner: Scanner, path: Path):
    """A commit message as git will store it: comment lines and anything below the scissors left out."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        raise ScanError("--message-file: the file could not be read") from None
    kept = []
    for line in text.split("\n"):
        if line.startswith("# ------------------------ >8"):
            break
        if not line.startswith("#"):
            kept.append(line)
    scanner.check_message("the commit message", "commit message", "\n".join(kept))


def walk(paths: list[Path], cwd: Path) -> list[tuple[Path, str]]:
    found = []
    for given in paths:
        if not given.exists() and not given.is_symlink():
            raise ScanError(f"{given}: no such file or folder")
        if given.is_dir() and not given.is_symlink():
            for root, dirs, files in os.walk(given):
                dirs[:] = sorted(d for d in dirs if d != ".git")
                for name in sorted(files):
                    found.append(Path(root) / name)
        else:
            found.append(given)
    out = []
    for path in found:
        place = Path(os.path.relpath(path, cwd)).as_posix()
        out.append((path, place))
    return out


# --------------------------------------------------------------------------- command line

def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="scan.py", description="Check a repository for anything that identifies a past client.")
    parser.add_argument("paths", nargs="*", help="files or folders to check (default: the working tree)")
    parser.add_argument("--all", action="store_true", help="also check the whole git history")
    parser.add_argument("--staged", action="store_true", help="check the staged files and the commit identity")
    parser.add_argument("--message-file", help="check a commit message (the commit-msg hook)")
    parser.add_argument("--history", action="append", default=[], metavar="RANGE",
                        help="check the git history in this range (may be repeated)")
    parser.add_argument("--config", help="the private configuration folder")
    parser.add_argument("--public", action="store_true", help="run only the checks that need no private list")
    args = parser.parse_args(argv)
    chosen = sum(bool(x) for x in (args.all, args.staged, args.message_file, args.paths))
    if chosen > 1:
        parser.error("choose one of --all, --staged, --message-file or paths")
    return args


def run(argv, cwd: Path, environ, home: Path | None, out) -> int:
    args = parse_args(argv)
    report = Report(out)
    if args.public:
        config, why = Config(), "--public"
    else:
        folder = find_config(args.config, environ, home)
        config = load_config(folder) if folder else Config()
        why = "the configuration folder is empty" if folder else "no private configuration found"
    public_only = args.public or config.empty
    scanner = Scanner(config, report, public_only)
    if public_only:
        report.say(f"sanitise: public checks only ({why})")
    else:
        report.say(
            f"sanitise: private configuration from {config.source}: {len(config.names)} names, "
            f"{len(config.forms)} client form{'s' if len(config.forms) != 1 else ''}, "
            f"{len(config.palette)} palette colour{'s' if len(config.palette) != 1 else ''}, "
            f"{len(config.pictures)} reference picture{'s' if len(config.pictures) != 1 else ''}")
        if config.pictures and Image is None:
            report.say("sanitise: note, pictures compared by exact hash only (Pillow is not installed)")

    top = repo_top(cwd)
    if top is not None:
        try:
            scanner.object_format = run_git(["rev-parse", "--show-object-format"], top).decode().strip() or "sha1"
        except ScanError:
            scanner.object_format = "sha1"
    if (args.staged or args.all or args.history) and top is None:
        raise ScanError("--staged, --all and --history need a git repository")
    if args.message_file:
        check_message_file(scanner, cwd / args.message_file)
    elif args.staged:
        check_staged(scanner, top)
        check_commit_identity(scanner, top)
    elif args.paths:
        for path, place in walk([cwd / p for p in args.paths], cwd):
            scanner.check_file(path, place)
    elif top is not None:
        for relpath in working_tree_files(top):
            path = top / relpath
            if path.is_file() or path.is_symlink():
                scanner.check_file(path, relpath)
    else:
        for path, place in walk([cwd], cwd):
            scanner.check_file(path, place)
    if args.all or args.history:
        check_history(scanner, top, args.history, refs=args.all)

    if args.message_file:
        summary = "the commit message"
    else:
        summary = f"{report.files} file{'s' if report.files != 1 else ''}"
    if report.commits:
        summary += f", {report.commits} commit{'s' if report.commits != 1 else ''}"
    notes = f"; {report.notes} note{'s' if report.notes != 1 else ''}" if report.notes else ""
    if report.hits:
        report.say(f"sanitise: {report.hits} hit{'s' if report.hits != 1 else ''} ({summary} checked{notes})")
        return 1
    report.say(f"sanitise: clean ({summary} checked{notes})")
    return 0


def check_staged(scanner: Scanner, top: Path):
    out = run_git(["ls-files", "-z", "--stage"], top)
    entries = []
    for record in out.decode("utf-8", "replace").split("\0"):
        if not record:
            continue
        meta, _, path = record.partition("\t")
        mode, object_id, _stage = meta.split()
        if mode == "160000":
            continue
        entries.append((mode, object_id, path))
    blobs = read_blobs(top, sorted({e[1] for e in entries}))
    for mode, object_id, path in sorted(entries, key=lambda e: e[2]):
        scanner.check_path(path)
        data = blobs.get(object_id, b"")
        if mode == "120000":
            for rule in scanner.rule_hits(data.decode("utf-8", "replace")):
                scanner.report.hit(path, "link target", rule.label)
            continue
        scanner.report.files += 1
        scanner.blob_ids.add(object_id)
        scanner.check_blob(path, data)


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):  # UTF-8 on every system: Windows would use its own code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        home = Path.home()
    except (RuntimeError, KeyError):  # no home folder: there is no default configuration
        home = None
    try:
        return run(sys.argv[1:] if argv is None else argv, Path.cwd(), os.environ, home, sys.stdout)
    except ScanError as error:
        print(f"sanitise: error: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 2
    except Exception as error:  # a fault in the scan: never let it pass as "clean" or "hits"
        import traceback
        where = "".join(traceback.format_tb(error.__traceback__)[-2:])
        # The message is left out: it could quote the text being checked.
        print(f"sanitise: error: the scan failed ({type(error).__name__})\n{where}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
