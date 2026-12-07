"""CI runs the whole suite on Linux, macOS and Windows with Python 3.9 and 3.12, and the scan's public checks.

The workflow is read as text, so this needs nothing installed: each line CI depends on is looked for, and
each file it names must exist. Whether GitHub runs it as written is proved by the first run on GitHub.
"""
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
WORKFLOW = REPO / ".github" / "workflows" / "ci.yml"


def text():
    return WORKFLOW.read_text(encoding="utf-8")


def test_the_workflow_runs_on_every_push_to_main_and_every_pull_request():
    workflow = text()
    assert re.search(r"^on:\n  push:\n    branches: \[main\]\n  pull_request:", workflow, re.M)


def test_the_workflow_can_only_read_the_repository():
    assert re.search(r"^permissions:\n  contents: read$", text(), re.M)


def test_the_tests_run_on_three_systems_and_two_pythons():
    workflow = text()
    # Linux is pinned to 24.04: GitHub has no Python 3.9 build for the newer Ubuntu that ubuntu-latest became.
    assert re.search(r"^        os: \[ubuntu-24\.04, macos-latest, windows-latest\]$", workflow, re.M)
    assert re.search(r"python-version: \[\"3\.9\", \"3\.12\"\]", workflow)
    assert "fail-fast: false" in workflow


def test_the_tools_are_installed_only_from_the_hashed_file():
    workflow = text()
    assert "pip install --require-hashes -r requirements-dev.txt" in workflow
    assert (REPO / "requirements-dev.txt").is_file()
    assert "pip install -r" not in workflow


def test_the_whole_suite_runs_from_the_root():
    assert "python -m pytest -q" in text()
    assert (REPO / "pytest.ini").is_file()


def test_the_scan_runs_its_public_checks_over_the_whole_history():
    workflow = text()
    assert "python tools/sanitise/scan.py --all --public" in workflow
    assert (REPO / "tools" / "sanitise" / "scan.py").is_file()
    # The history check needs every commit, not GitHub's default of the last one.
    assert "fetch-depth: 0" in workflow


def test_a_pull_request_is_scanned_as_its_author_made_it():
    # GitHub tests a pull request on a merge commit of its own, which no allowed author made.
    assert "ref: ${{ github.event.pull_request.head.sha || github.sha }}" in text()


def test_the_pinned_tools_are_audited_for_known_vulnerabilities():
    assert "pip-audit -r requirements-dev.txt" in text()


def test_the_audit_checks_the_tools_a_supported_python_installs():
    # The pinned file gives Python 3.9 and 3.10, past their end of life, older tools; the audit runs on a current
    # Python, so it checks the set such a Python installs.
    audit = text().split("\n  audit:\n", 1)[1]
    version = re.search(r'python-version: "(3\.\d+)"', audit).group(1)
    assert int(version.split(".")[1]) >= 11


def test_every_action_is_an_official_one_at_a_major_version():
    uses = re.findall(r"uses: (\S+)", text())
    assert uses
    for action in uses:
        assert re.match(r"actions/(checkout|setup-python)@v\d+$", action), action
