"""Shared helpers for the sanitising scan's tests.

Every name, colour, address and picture in these tests is made up. No test reads the
real private configuration: an automatic fixture points HOME at an empty folder and
clears the configuration variable before each test.
"""
import importlib.util
import io
import os
import shutil
import struct
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path

import pytest

SANITISE_DIR = Path(__file__).resolve().parent.parent
SCAN_PY = SANITISE_DIR / "scan.py"
REPO_ROOT = SANITISE_DIR.parent.parent
HOOKS_DIR = REPO_ROOT / ".githooks"

GIT_VARIABLES = (
    "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
    "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_AUTHOR_DATE",
    "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL", "GIT_COMMITTER_DATE",
)


@pytest.fixture(autouse=True)
def _no_real_configuration(tmp_path_factory, monkeypatch):
    # Packages installed with "pip install --user" live under HOME; keep them visible
    # to the scans these tests start, once HOME points elsewhere.
    import site
    monkeypatch.setenv("PYTHONUSERBASE", site.getuserbase())
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.delenv("TRINOPS_SANITISE_CONFIG", raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for name in GIT_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    return home


@pytest.fixture(scope="session")
def scan():
    """The scan loaded as a module, for tests that call it in-process."""
    spec = importlib.util.spec_from_file_location("trinops_sanitise_scan", SCAN_PY)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class Result:
    def __init__(self, completed):
        self.code = completed.returncode
        self.stdout = completed.stdout
        self.stderr = completed.stderr
        self.output = completed.stdout + completed.stderr
        self.lines = [line for line in self.output.splitlines() if line.strip()]

    def __repr__(self):
        return f"Result(code={self.code}, output={self.output!r})"


def run_scan(*args, cwd, scan_py=SCAN_PY):
    completed = subprocess.run(
        [sys.executable, str(scan_py), *[str(a) for a in args]],
        cwd=str(cwd), capture_output=True, text=True, encoding="utf-8",
    )
    return Result(completed)


@pytest.fixture
def run():
    return run_scan


def write_config(folder, names=None, forms=None, palette=None, pictures=None):
    """Write a made-up private configuration. A list of None leaves the file out."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if names is not None:
        (folder / "names.txt").write_text("\n".join(names) + "\n", encoding="utf-8")
    if forms is not None:
        (folder / "client-forms.txt").write_text("\n".join(forms) + "\n", encoding="utf-8")
    if palette is not None:
        (folder / "palette.txt").write_text("\n".join(palette) + "\n", encoding="utf-8")
    if pictures is not None:
        pics = folder / "pictures"
        pics.mkdir(exist_ok=True)
        (pics / "README.txt").write_text("Reference pictures.\n", encoding="utf-8")
        for name, data in pictures.items():
            (pics / name).write_bytes(data)
    return folder


# The standard made-up configuration most tests use.
MADE_UP_NAMES = [
    "# made-up names for the tests",
    "",
    "i\tNorthwind\\s+Partners",
    "c\tJane Example",
]
MADE_UP_FORMS = [
    "# made-up client forms",
    "bluebell\\s*example",
]
MADE_UP_PALETTE = ["# made-up palette", "123ABC", "#0a0b0c"]


@pytest.fixture
def config(tmp_path_factory):
    """Kept outside tmp_path, so a scan of tmp_path never sees the configuration itself."""
    return write_config(tmp_path_factory.mktemp("config"), names=MADE_UP_NAMES,
                        forms=MADE_UP_FORMS, palette=MADE_UP_PALETTE)


# ---------------------------------------------------------------- Office files

CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '</Types>'
)
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
A = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
P = 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
R = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
RELS = 'xmlns="http://schemas.openxmlformats.org/package/2006/relationships"'
SML = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'


FIXED_TIME = (2026, 1, 1, 0, 0, 0)  # every part's time in the zip, so the same call gives the same bytes


def office(parts):
    """A minimal Office file (a zip with [Content_Types].xml) from a dict of parts."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in [("[Content_Types].xml", CONTENT_TYPES), *parts.items()]:
            archive.writestr(zip_entry(name), data, zipfile.ZIP_DEFLATED)
    return buffer.getvalue()


def zip_entry(name):
    """A zip entry at the fixed time, made by the same system on any machine (Python sets 0 on Windows, 3 elsewhere)."""
    info = zipfile.ZipInfo(name, FIXED_TIME)
    info.create_system = 3
    return info


def docx_body(*paragraphs):
    """word/document.xml with one paragraph per argument; each argument is a list of runs."""
    body = "".join(
        "<w:p>" + "".join(f"<w:r><w:t xml:space=\"preserve\">{run}</w:t></w:r>" for run in runs) + "</w:p>"
        for runs in paragraphs
    )
    return f'<?xml version="1.0" encoding="UTF-8"?><w:document {W}><w:body>{body}</w:body></w:document>'


def core_xml(**fields):
    tags = {
        "creator": "dc:creator", "lastModifiedBy": "cp:lastModifiedBy", "title": "dc:title",
        "subject": "dc:subject", "keywords": "cp:keywords", "description": "dc:description",
    }
    inner = "".join(f"<{tags[k]}>{v}</{tags[k]}>" for k, v in fields.items())
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">' + inner + '</cp:coreProperties>'
    )


def app_xml(**fields):
    inner = "".join(f"<{k}>{v}</{k}>" for k, v in fields.items())
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        + inner + '</Properties>'
    )


def theme_xml(name="Office Theme", colour_scheme="Office", font_scheme="Office", accent="4472C4"):
    return (
        f'<?xml version="1.0" encoding="UTF-8"?><a:theme {A} name="{name}"><a:themeElements>'
        f'<a:clrScheme name="{colour_scheme}"><a:accent1><a:srgbClr val="{accent}"/></a:accent1></a:clrScheme>'
        f'<a:fontScheme name="{font_scheme}"><a:majorFont><a:latin typeface="Arial"/></a:majorFont></a:fontScheme>'
        '</a:themeElements></a:theme>'
    )


def rels_xml(*relationships):
    """Relationships as (id, target, external) tuples."""
    inner = "".join(
        f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" '
        f'Target="{target}"' + (' TargetMode="External"' if external else '') + '/>'
        for rid, target, external in relationships
    )
    return f'<?xml version="1.0" encoding="UTF-8"?><Relationships {RELS}>{inner}</Relationships>'


def pptx_slide(*paragraphs, alt_text=None):
    shapes = "".join(
        '<p:sp><p:txBody><a:p>' + "".join(f"<a:r><a:t>{run}</a:t></a:r>" for run in runs) + '</a:p></p:txBody></p:sp>'
        for runs in paragraphs
    )
    if alt_text is not None:
        shapes += f'<p:pic><p:nvPicPr><p:cNvPr id="4" name="Picture 3" descr="{alt_text}"/></p:nvPicPr></p:pic>'
    return f'<?xml version="1.0" encoding="UTF-8"?><p:sld {P} {A} {R}><p:cSld><p:spTree>{shapes}</p:spTree></p:cSld></p:sld>'


def xlsx_shared_strings(*items):
    """sharedStrings.xml; each item is a list of rich-text runs."""
    inner = "".join(
        "<si>" + "".join(f"<r><t>{run}</t></r>" for run in runs) + "</si>" for runs in items
    )
    return f'<?xml version="1.0" encoding="UTF-8"?><sst {SML} count="{len(items)}">{inner}</sst>'


def xlsx_styles(fill_argb):
    return (
        f'<?xml version="1.0" encoding="UTF-8"?><styleSheet {SML}><fills count="1"><fill>'
        f'<patternFill patternType="solid"><fgColor rgb="{fill_argb}"/></patternFill></fill></fills></styleSheet>'
    )


# ---------------------------------------------------------------- pictures

def png_chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def make_png(width=4, height=4, colour=(10, 20, 30), chunks=()):
    """A PNG built byte by byte; chunks are (type, data) placed before the image data."""
    raw = b"".join(b"\x00" + bytes(colour) * width for _ in range(height))
    out = b"\x89PNG\r\n\x1a\n"
    out += png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    for kind, data in chunks:
        out += png_chunk(kind, data)
    out += png_chunk(b"IDAT", zlib.compress(raw))
    out += png_chunk(b"IEND", b"")
    return out


# ---------------------------------------------------------------- git

def git(cwd, *args, check=True, env=None):
    if shutil.which("git") is None:
        pytest.skip("needs git, which is not installed here")
    completed = subprocess.run(
        ["git", *args], cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", env=env,
    )
    if check and completed.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {completed.stdout}{completed.stderr}")
    return completed


ALLOWED_AUTHOR = ("Trinops", "CatSatOK@users.noreply.github.com")


def make_repo(folder, name=ALLOWED_AUTHOR[0], email=ALLOWED_AUTHOR[1]):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    git(folder, "init", "-q")
    git(folder, "symbolic-ref", "HEAD", "refs/heads/main")
    git(folder, "config", "user.name", name)
    git(folder, "config", "user.email", email)
    git(folder, "config", "commit.gpgsign", "false")
    git(folder, "config", "core.autocrlf", "false")
    return folder


def commit_file(repo, relpath, content, message, author=None, hooks=False):
    """Write a file and commit it. Hooks are off unless asked for, so tests can build bad history."""
    path = Path(repo) / relpath
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8")
    git(repo, "add", relpath)
    args = []
    if not hooks:
        empty = Path(repo) / ".git" / "no-hooks"
        empty.mkdir(exist_ok=True)
        args += ["-c", f"core.hooksPath={empty}"]
    args += ["commit", "-q", "-m", message]
    if author:
        args += [f"--author={author}"]
    return git(repo, *args, check=hooks is False)


def install_scan(repo):
    """Copy the scan, its allowed lists and the hooks into a test repository."""
    repo = Path(repo)
    target = repo / "tools" / "sanitise"
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SCAN_PY, target / "scan.py")
    for listing in SANITISE_DIR.glob("allowed-*.txt"):
        shutil.copy2(listing, target / listing.name)
    hooks = repo / ".githooks"
    hooks.mkdir(exist_ok=True)
    for hook in HOOKS_DIR.iterdir():
        if hook.is_file():
            shutil.copy2(hook, hooks / hook.name)
            os.chmod(hooks / hook.name, 0o755)
    git(repo, "config", "core.hooksPath", ".githooks")
    return repo


@pytest.fixture
def kit():
    """The helpers above, for the test files (conftest is not importable by name)."""
    from types import SimpleNamespace
    return SimpleNamespace(
        write_config=write_config, office=office, zip_entry=zip_entry, docx_body=docx_body, core_xml=core_xml,
        app_xml=app_xml, theme_xml=theme_xml, rels_xml=rels_xml, pptx_slide=pptx_slide,
        xlsx_shared_strings=xlsx_shared_strings, xlsx_styles=xlsx_styles, png_chunk=png_chunk,
        make_png=make_png, git=git, make_repo=make_repo, commit_file=commit_file,
        install_scan=install_scan, W=W, A=A, P=P, R=R, RELS=RELS, SML=SML,
        names=MADE_UP_NAMES, forms=MADE_UP_FORMS, palette=MADE_UP_PALETTE,
        allowed_author=ALLOWED_AUTHOR, repo_root=REPO_ROOT, scan_py=SCAN_PY,
        hooks_dir=HOOKS_DIR,
    )
