"""Text files, file and folder names, unknown binary files, and which files are checked."""
import os
import sys

import pytest


def test_a_clean_folder_exits_zero(tmp_path, config, run):
    (tmp_path / "notes.md").write_text("Nothing to see here.\n", encoding="utf-8")
    result = run("--config", config, ".", cwd=tmp_path)
    assert result.code == 0, result
    assert result.lines[-1].startswith("sanitise: clean")


def test_a_name_in_text_gives_the_place_and_rule_never_the_text(tmp_path, config, run):
    (tmp_path / "notes.md").write_text("one\ntwo\nWe met Northwind  Partners today.\n", encoding="utf-8")
    result = run("--config", config, ".", cwd=tmp_path)
    assert result.code == 1
    assert "notes.md:3: text, names.txt line 3" in result.lines
    assert "Northwind" not in result.output and "Partners" not in result.output


def test_case_follows_each_rule(tmp_path, config, run):
    (tmp_path / "upper.md").write_text("NORTHWIND PARTNERS\n", encoding="utf-8")
    (tmp_path / "lower.md").write_text("jane example\n", encoding="utf-8")
    (tmp_path / "exact.md").write_text("Jane Example\n", encoding="utf-8")
    result = run("--config", config, ".", cwd=tmp_path)
    assert "upper.md:1: text, names.txt line 3" in result.lines
    assert "exact.md:1: text, names.txt line 4" in result.lines
    assert not any(line.startswith("lower.md") for line in result.lines)


def test_a_client_form_hit_names_only_its_number(tmp_path, config, run):
    (tmp_path / "memo.md").write_text("Draft for BlueBell Example.\n", encoding="utf-8")
    result = run("--config", config, ".", cwd=tmp_path)
    assert result.code == 1
    assert "memo.md:1: text, client form 2" in result.lines
    assert "bluebell" not in result.output.lower()


def test_a_name_across_a_line_break_is_found(tmp_path, config, run):
    (tmp_path / "wrap.md").write_text("first\nsent to Northwind\nPartners\n", encoding="utf-8")
    result = run("--config", config, ".", cwd=tmp_path)
    assert "wrap.md:2: text, names.txt line 3" in result.lines


def test_html_entities_are_read_as_their_characters(tmp_path, config, run):
    (tmp_path / "page.html").write_text("<p>Jane&#32;Example</p>\n", encoding="utf-8")
    result = run("--config", config, ".", cwd=tmp_path)
    assert "page.html:1: text, names.txt line 4" in result.lines


def test_accents_match_however_they_are_stored(tmp_path, kit, run):
    cfg = kit.write_config(tmp_path / "cfg", names=["i\tCafé Example"])
    target = tmp_path / "t"
    target.mkdir()
    (target / "a.md").write_text("Lunch at Café Example.\n", encoding="utf-8")
    result = run("--config", cfg, ".", cwd=target)
    assert "a.md:1: text, names.txt line 1" in result.lines


def test_file_and_folder_names_are_checked_and_never_printed(tmp_path, config, run):
    folder = tmp_path / "work" / "BluebellExample"
    folder.mkdir(parents=True)
    (folder / "Northwind Partners notes.md").write_text("clean\n", encoding="utf-8")
    result = run("--config", config, ".", cwd=tmp_path)
    assert result.code == 1
    assert "work/***: folder name, client form 2" in result.lines
    assert "work/***/*** notes.md: file name, names.txt line 3" in result.lines
    assert "bluebell" not in result.output.lower() and "Northwind" not in result.output


def test_palette_colours_in_text_are_hits(tmp_path, config, run):
    (tmp_path / "style.css").write_text(
        "a { color: #123abc; }\nb = 0x0A0B0C\nc { color: rgb(18, 58, 188); }\nd = '9123ABC0'\n",
        encoding="utf-8")
    result = run("--config", config, ".", cwd=tmp_path)
    assert "style.css:1: colour, palette.txt line 2" in result.lines
    assert "style.css:2: colour, palette.txt line 3" in result.lines
    assert "style.css:3: colour, palette.txt line 2" in result.lines
    assert not any(line.startswith("style.css:4") for line in result.lines)


def test_an_unknown_binary_file_is_listed_as_not_read(tmp_path, config, run):
    (tmp_path / "blob.bin").write_bytes(bytes(range(256)) * 4)
    result = run("--config", config, ".", cwd=tmp_path)
    assert result.code == 0
    assert any(line.startswith("blob.bin: note, not read") for line in result.lines)


def test_names_inside_binary_files_are_still_found(tmp_path, config, run):
    ascii_name = b"\x00\x01\x02Jane Example\x00\x03"
    wide_name = b"\x00\x01" + "Northwind Partners".encode("utf-16-le") + b"\x00\x00"
    (tmp_path / "a.bin").write_bytes(ascii_name)
    (tmp_path / "b.bin").write_bytes(wide_name)
    result = run("--config", config, ".", cwd=tmp_path)
    assert result.code == 1
    assert "a.bin: text in binary file, names.txt line 4" in result.lines
    assert "b.bin: text in binary file, names.txt line 3" in result.lines


def test_paths_given_on_the_command_line_are_the_only_ones_checked(tmp_path, config, run):
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "a.md").write_text("Jane Example\n", encoding="utf-8")
    (tmp_path / "out.md").write_text("Jane Example\n", encoding="utf-8")
    result = run("--config", config, "in", cwd=tmp_path)
    assert "in/a.md:1: text, names.txt line 4" in result.lines
    assert not any(line.startswith("out.md") for line in result.lines)


def test_default_checks_tracked_and_untracked_files_but_not_ignored_ones(tmp_path, config, kit, run):
    repo = kit.make_repo(tmp_path / "repo")
    kit.commit_file(repo, ".gitignore", "ignored.md\n", "Start")
    kit.commit_file(repo, "tracked.md", "Jane Example\n", "Add notes")
    (repo / "untracked.md").write_text("Jane Example\n", encoding="utf-8")
    (repo / "ignored.md").write_text("Jane Example\n", encoding="utf-8")
    (repo / ".git" / "description").write_text("Jane Example\n", encoding="utf-8")
    result = run("--config", config, cwd=repo)
    assert "tracked.md:1: text, names.txt line 4" in result.lines
    assert "untracked.md:1: text, names.txt line 4" in result.lines
    assert not any("ignored.md" in line or ".git/" in line for line in result.lines)


def test_default_outside_a_repository_checks_the_current_folder(tmp_path, config, run):
    (tmp_path / "a.md").write_text("Jane Example\n", encoding="utf-8")
    result = run("--config", config, cwd=tmp_path)
    assert "a.md:1: text, names.txt line 4" in result.lines


@pytest.mark.skipif(sys.platform == "win32", reason="symbolic links need extra rights on Windows")
def test_a_link_target_is_checked_as_text(tmp_path, config, run):
    os.symlink("/somewhere/Jane Example/file.md", tmp_path / "link.md")
    result = run("--config", config, ".", cwd=tmp_path)
    assert "link.md: link target, names.txt line 4" in result.lines


def test_exit_codes(tmp_path, config, run):
    (tmp_path / "clean.md").write_text("fine\n", encoding="utf-8")
    assert run("--config", config, "clean.md", cwd=tmp_path).code == 0
    (tmp_path / "dirty.md").write_text("Jane Example\n", encoding="utf-8")
    assert run("--config", config, "dirty.md", cwd=tmp_path).code == 1
    assert run("--config", config, "missing.md", cwd=tmp_path).code == 2
    assert run("--staged", "dirty.md", cwd=tmp_path).code == 2
