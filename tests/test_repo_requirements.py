"""The development tools are pinned with hashes, made from requirements-dev.in, on every platform CI runs.

CI installs with pip's --require-hashes, so a package without a hash, or a version that drifted from the
.in file, fails the install. These tests catch that before a push. The tools themselves need nothing from
this file: it holds what the tests and the scan use.
"""
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / "requirements-dev.in"
PINNED = REPO / "requirements-dev.txt"
HASH = re.compile(r"--hash=sha256:[0-9a-f]{64}")


def requirements(path):
    """Each requirement in a requirements file, its continuation lines joined, comments dropped."""
    joined = re.sub(r"\\\n", " ", path.read_text(encoding="utf-8"))
    lines = (line.split(" #")[0].strip() for line in joined.splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def name_of(requirement):
    return re.match(r"[A-Za-z0-9._-]+", requirement).group(0).lower().replace("_", "-")


def test_every_pinned_package_has_a_version_and_a_hash():
    pinned = requirements(PINNED)
    assert pinned
    for requirement in pinned:
        assert re.match(r"[A-Za-z0-9._-]+==[^\s;]+", requirement), requirement
        assert HASH.search(requirement), f"no hash: {requirement.split()[0]}"


def test_every_package_asked_for_is_pinned_at_the_version_asked():
    pinned = {}
    for requirement in requirements(PINNED):
        pinned.setdefault(name_of(requirement), set()).add(requirement.split("==")[1].split()[0])
    for wanted in requirements(SOURCE):
        name = name_of(wanted)
        assert name in pinned, f"{name} is in requirements-dev.in but not pinned"
        package = wanted.split(";")[0]
        if "==" in package:
            assert package.split("==")[1].strip() in pinned[name]


def test_the_pins_cover_windows_and_python_3_9_to_3_12():
    text = PINNED.read_text(encoding="utf-8")
    # A universal file carries the markers for the platforms and versions it was solved for.
    assert "sys_platform == 'win32'" in text
    assert "python_full_version < '3.11'" in text


def _pins(python, platform="linux"):
    """The version of each package pip installs from the pinned file on this Python and platform."""
    from packaging.markers import Marker
    where = {"python_version": ".".join(python.split(".")[:2]), "python_full_version": python,
             "sys_platform": platform}
    found = {}
    for requirement in requirements(PINNED):
        head = requirement.split(" --hash")[0]
        marker = head.split(";", 1)[1].strip() if ";" in head else ""
        if not marker or Marker(marker).evaluate(where):
            found.setdefault(name_of(head), []).append(head.split("==")[1].split(";")[0].strip())
    return found


def _version(text):
    return tuple(int(part) for part in text.split("."))


@pytest.mark.parametrize("python", ["3.9.6", "3.10.20", "3.11.0", "3.12.13", "3.13.0", "3.14.0"])
@pytest.mark.parametrize("platform", ["linux", "darwin", "win32"])
def test_each_python_from_3_9_gets_one_version_of_each_tool(python, platform):
    pins = _pins(python, platform)
    assert {"pytest", "pillow"} <= set(pins)
    assert all(len(versions) == 1 for versions in pins.values()), pins


@pytest.mark.parametrize("python", ["3.11.0", "3.12.13", "3.13.0", "3.14.0"])
def test_a_supported_python_gets_the_tools_with_their_known_flaws_fixed(python):
    # CI's first audit: Pillow 11.3.0's flaws were fixed by 13.0.0, pytest 8.4.2's by 9.0.3.
    pins = _pins(python)
    assert _version(pins["pillow"][0]) >= (13, 0, 0)
    assert _version(pins["pytest"][0]) >= (9, 0, 3)


def test_the_older_tools_are_only_for_the_pythons_past_their_end_of_life():
    # Pillow 12 and pytest 9 no longer install on Python 3.9, nor Pillow 13 on 3.10.
    assert _pins("3.9.6")["pillow"] == ["11.3.0"] and _pins("3.9.6")["pytest"] == ["8.4.2"]
    assert _version(_pins("3.10.20")["pytest"][0]) >= (9, 0, 3)
    for python in ("3.11.0", "3.12.13"):
        assert "11.3.0" not in _pins(python)["pillow"] and "8.4.2" not in _pins(python)["pytest"]


def test_security_says_the_older_test_tools_are_for_an_end_of_life_python_only():
    text = (REPO / "SECURITY.md").read_text(encoding="utf-8")
    assert "end of life" in text and "Python 3.9" in text and "only to run the tests" in text


def test_the_pinned_file_says_how_it_was_made_and_names_no_machine():
    text = PINNED.read_text(encoding="utf-8")
    assert "uv pip compile requirements-dev.in --generate-hashes --universal" in text
    assert not re.search(r"(/Users/|/home/|[A-Za-z]:\\)", text), "a path from the machine that made it"
