"""Where the scan finds its private configuration, and how it reads it."""
from pathlib import Path


def _three_configs(tmp_path, kit):
    home = Path.home() / ".config" / "trinops-sanitise"
    kit.write_config(home, names=["i\tAlder Example"])
    env = kit.write_config(tmp_path / "env", names=["", "i\tBirch Example"])
    explicit = kit.write_config(tmp_path / "explicit", names=["", "", "i\tCedar Example"])
    target = tmp_path / "target"
    target.mkdir()
    (target / "notes.md").write_text("Alder Example, Birch Example and Cedar Example.\n", encoding="utf-8")
    return env, explicit, target


def test_config_option_comes_before_the_variable_and_home(tmp_path, kit, run, monkeypatch):
    env, explicit, target = _three_configs(tmp_path, kit)
    monkeypatch.setenv("TRINOPS_SANITISE_CONFIG", str(env))
    result = run("--config", explicit, ".", cwd=target)
    assert result.code == 1
    assert "notes.md:1: text, names.txt line 3" in result.lines
    assert "names.txt line 1" not in result.output and "names.txt line 2" not in result.output


def test_variable_comes_before_home(tmp_path, kit, run, monkeypatch):
    env, _, target = _three_configs(tmp_path, kit)
    monkeypatch.setenv("TRINOPS_SANITISE_CONFIG", str(env))
    result = run(".", cwd=target)
    assert "notes.md:1: text, names.txt line 2" in result.lines
    assert "names.txt line 1" not in result.output and "names.txt line 3" not in result.output


def test_home_folder_is_the_last_resort(tmp_path, kit, run):
    _, _, target = _three_configs(tmp_path, kit)
    result = run(".", cwd=target)
    assert "notes.md:1: text, names.txt line 1" in result.lines
    assert result.code == 1


def test_a_named_folder_that_is_missing_is_an_error(tmp_path, run, monkeypatch):
    (tmp_path / "a.md").write_text("hello\n", encoding="utf-8")
    assert run("--config", tmp_path / "nowhere", ".", cwd=tmp_path).code == 2
    monkeypatch.setenv("TRINOPS_SANITISE_CONFIG", str(tmp_path / "nowhere"))
    assert run(".", cwd=tmp_path).code == 2


def test_no_configuration_runs_the_public_checks_and_says_so_first(tmp_path, run):
    (tmp_path / "a.md").write_text("Northwind Partners\n", encoding="utf-8")
    result = run(".", cwd=tmp_path)
    assert result.code == 0
    assert result.lines[0].startswith("sanitise: public checks only")


def test_an_empty_configuration_folder_counts_as_none(tmp_path, run):
    (tmp_path / "cfg").mkdir()
    (tmp_path / "a.md").write_text("hello\n", encoding="utf-8")
    result = run("--config", tmp_path / "cfg", "a.md", cwd=tmp_path)
    assert result.code == 0
    assert result.lines[0].startswith("sanitise: public checks only")


def test_public_option_ignores_the_configuration(tmp_path, config, run):
    (tmp_path / "a.md").write_text("Northwind Partners\n", encoding="utf-8")
    result = run("--public", "--config", config, "a.md", cwd=tmp_path)
    assert result.code == 0
    assert result.lines[0].startswith("sanitise: public checks only")


def test_first_line_gives_the_private_configuration_and_its_counts(tmp_path, config, run):
    (tmp_path / "a.md").write_text("hello\n", encoding="utf-8")
    result = run("--config", config, "a.md", cwd=tmp_path)
    assert result.code == 0
    first = result.lines[0]
    assert first.startswith("sanitise: private configuration")
    assert "2 names" in first and "1 client form" in first and "2 palette colours" in first


def test_rule_numbers_are_line_numbers_counting_comments_and_blanks(tmp_path, kit, run):
    cfg = kit.write_config(tmp_path / "cfg", names=["# one", "", "# three", "i\tDamson Example"])
    (tmp_path / "a.md").write_text("x\ny\nDamson Example\n", encoding="utf-8")
    result = run("--config", cfg, "a.md", cwd=tmp_path)
    assert "a.md:3: text, names.txt line 4" in result.lines


def test_a_bad_flag_is_an_error_that_never_prints_the_rule(tmp_path, kit, run):
    cfg = kit.write_config(tmp_path / "cfg", names=["x\tSecret Example"])
    (tmp_path / "a.md").write_text("hello\n", encoding="utf-8")
    result = run("--config", cfg, "a.md", cwd=tmp_path)
    assert result.code == 2
    assert "names.txt line 1" in result.output
    assert "Secret" not in result.output


def test_a_bad_pattern_is_an_error_that_never_prints_it(tmp_path, kit, run):
    cfg = kit.write_config(tmp_path / "cfg", names=["i\tSecret (Example"], forms=["Hidden [Example"])
    (tmp_path / "a.md").write_text("hello\n", encoding="utf-8")
    result = run("--config", cfg, "a.md", cwd=tmp_path)
    assert result.code == 2
    assert "Secret" not in result.output and "Hidden" not in result.output


def test_a_pattern_that_matches_empty_text_is_refused(tmp_path, kit, run):
    cfg = kit.write_config(tmp_path / "cfg", forms=["(example)?"])
    (tmp_path / "a.md").write_text("hello\n", encoding="utf-8")
    result = run("--config", cfg, "a.md", cwd=tmp_path)
    assert result.code == 2
    assert "client-forms.txt line 1" in result.output


def test_a_bad_palette_line_is_an_error(tmp_path, kit, run):
    cfg = kit.write_config(tmp_path / "cfg", palette=["12AB3"])
    (tmp_path / "a.md").write_text("hello\n", encoding="utf-8")
    result = run("--config", cfg, "a.md", cwd=tmp_path)
    assert result.code == 2
    assert "palette.txt line 1" in result.output


def test_no_home_folder_means_no_default_configuration(tmp_path, scan, monkeypatch, capsys):
    def no_home():
        raise RuntimeError("no home folder")

    monkeypatch.setattr(scan.Path, "home", staticmethod(no_home))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.md").write_text("hello\n", encoding="utf-8")
    assert scan.main(["a.md"]) == 0
    assert capsys.readouterr().out.startswith("sanitise: public checks only")


def test_reference_pictures_skip_the_readme_and_hidden_files(tmp_path, kit, scan):
    cfg = kit.write_config(tmp_path / "cfg", pictures={"b.png": kit.make_png(colour=(1, 2, 3)),
                                                       "a.png": kit.make_png(colour=(4, 5, 6))})
    (cfg / "pictures" / ".DS_Store").write_bytes(b"\x00\x01")
    loaded = scan.load_config(cfg)
    assert [p.label for p in loaded.pictures] == ["reference picture 1", "reference picture 2"]
    assert [p.path.name for p in loaded.pictures] == ["a.png", "b.png"]
