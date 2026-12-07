"""Tests for redteam_plan.py: the plan put to the user before any reviewer reads."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from redteam_fixture import MEMO, SCRIPTS  # noqa: E402

import redteam_plan as rp  # noqa: E402

PLUGIN_REVIEWERS = SCRIPTS.parent / "reviewers"


def brief(folder, stem, reads="the whole document", runs="always", body="Read it as a partner would.\n"):
    folder.mkdir(parents=True, exist_ok=True)
    head = "---\n" + f"name: {stem.replace('-', ' ').capitalize()}\n"
    head += (f"reads: {reads}\n" if reads else "") + (f"runs: {runs}\n" if runs else "") + "---\n\n"
    (folder / f"{stem}.md").write_text(head + body, encoding="utf-8")


SPECIALIST = "Check the field.\n\n- Expertise: {e}\n- Check: {c}\n- Warning signs: {w}\n"


@pytest.fixture
def document(tmp_path):
    path = tmp_path / "offices.md"
    path.write_text(MEMO, encoding="utf-8")
    return path


def plan_text(document, folder):
    return "\n".join(rp.plan(document, folder))


def test_the_plan_names_each_reviewer_and_what_it_reads(tmp_path, document):
    folder = tmp_path / "reviewers"
    brief(folder, "numbers")
    brief(folder, "ten-minutes", reads="the skim version")
    text = plan_text(document, folder)
    assert "- Numbers: the whole document" in text
    assert "- Ten minutes: the skim version" in text


def test_a_file_without_reads_and_runs_is_left_out_and_named(tmp_path, document):
    folder = tmp_path / "reviewers"
    brief(folder, "numbers")
    brief(folder, "notes", reads="", runs="")
    brief(folder, "odd", runs="on Tuesdays")
    text = plan_text(document, folder)
    assert "notes.md" in text and "Left out" in text
    assert "odd.md" in text and "on Tuesdays" in text
    assert "- Notes:" not in text


def test_the_specialist_reads_only_once_its_brief_is_filled_in(tmp_path, document):
    folder = tmp_path / "reviewers"
    brief(folder, "specialist", runs="when its brief is filled in", body=SPECIALIST.format(e="", c="", w=""))
    text = plan_text(document, folder)
    assert "Not run" in text and "Expertise, Check and Warning signs" in text
    brief(folder, "specialist", runs="when its brief is filled in",
          body=SPECIALIST.format(e="Office property in the north of England", c="Rents and fit-out costs",
                                 w="Rents quoted per square metre where the market quotes per square foot"))
    text = plan_text(document, folder)
    assert "- Specialist: the whole document" in text and "Not run" not in text


def test_the_cost_is_a_range_that_grows_with_the_reviewers(tmp_path, document):
    folder = tmp_path / "reviewers"
    brief(folder, "numbers")
    one = rp.cost_range(rp.plan_data(document, folder))
    brief(folder, "claims")
    two = rp.cost_range(rp.plan_data(document, folder))
    assert one[0] < one[1] and two[0] > one[0] and two[1] > one[1]
    assert two[0] >= 2 * rp.START_UP_LOW and two[1] >= 2 * rp.START_UP_HIGH
    assert "tokens" in plan_text(document, folder) and "one after another" in plan_text(document, folder)


def test_round_figures():
    assert rp.about(87_400) == "87,000" and rp.about(204_146) == "200,000" and rp.about(950) == "950"


def test_a_pdf_is_planned_by_the_page_and_claude_reads_it(tmp_path):
    folder = tmp_path / "reviewers"
    brief(folder, "numbers")
    pdf = tmp_path / "offices.pdf"
    pdf.write_bytes(b"%PDF-1.4 made up")
    text = plan_text(pdf, folder)
    assert "PDF" in text and "a page" in text


def test_the_user_s_own_reviewers_come_before_the_plugin_s(tmp_path, monkeypatch):
    own = tmp_path / "red-team" / "reviewers"
    brief(own, "partner")
    monkeypatch.chdir(tmp_path)
    assert rp.reviewers_folder(None) == Path("red-team/reviewers")
    assert rp.reviewers_folder(str(tmp_path / "elsewhere")) == tmp_path / "elsewhere"
    monkeypatch.chdir(tmp_path / "red-team")
    assert rp.reviewers_folder(None) == PLUGIN_REVIEWERS


def test_the_command_writes_nothing(tmp_path, document):
    folder = tmp_path / "reviewers"
    brief(folder, "numbers")
    before = sorted(p.name for p in tmp_path.rglob("*"))
    done = subprocess.run([sys.executable, str(SCRIPTS / "redteam_plan.py"), str(document), "--reviewers",
                           str(folder)], capture_output=True, text=True, encoding="utf-8", cwd=tmp_path)
    assert done.returncode == 0, done.stdout
    assert "- Numbers: the whole document" in done.stdout
    assert sorted(p.name for p in tmp_path.rglob("*")) == before


def test_the_plugin_s_own_reviewers_all_have_their_front_matter():
    found = rp.briefs(PLUGIN_REVIEWERS)
    assert len(found) >= 6
    assert all(b.problem is None for b in found), [(b.stem, b.problem) for b in found]
    reads = {b.stem: b.reads for b in found}
    assert reads.get("ten-minutes") == "the skim version"


def test_the_plan_shows_the_reviewers_folder_relative_to_the_working_folder(tmp_path, monkeypatch, document):
    folder = tmp_path / "reviewers"
    brief(folder, "numbers")
    monkeypatch.chdir(tmp_path)
    text = plan_text(document, folder)
    assert "Reviewers from reviewers (your own)" in text
    assert str(tmp_path) not in text
