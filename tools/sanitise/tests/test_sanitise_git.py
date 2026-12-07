"""The git checks, on temporary repositories with made-up authors and messages."""

OUTSIDER = "Someone Unlisted <someone@unlisted.example>"


def _head(kit, repo, rev="HEAD"):
    return kit.git(repo, "rev-parse", rev).stdout.strip()


def test_all_finds_an_author_not_on_the_allowed_list(tmp_path, kit, run):
    repo = kit.make_repo(tmp_path / "repo")
    kit.commit_file(repo, "a.md", "fine\n", "Add a note", author=OUTSIDER)
    short = _head(kit, repo)[:7]
    result = run("--public", "--all", cwd=repo)
    assert result.code == 1
    assert f"commit {short}: author email, not on the allowed authors list" in result.lines
    assert not any("committer" in line for line in result.lines)
    assert "unlisted" not in result.output.lower()


def test_allowed_authors_pass(tmp_path, kit, run):
    repo = kit.make_repo(tmp_path / "repo")
    kit.commit_file(repo, "a.md", "fine\n", "Add a note")
    result = run("--public", "--all", cwd=repo)
    assert result.code == 0, result
    assert "1 commit" in result.lines[-1]


def test_all_finds_a_listed_name_in_a_message_and_never_prints_it(tmp_path, kit, config, run):
    repo = kit.make_repo(tmp_path / "repo")
    kit.commit_file(repo, "a.md", "fine\n", "Notes from the call with Jane Example")
    short = _head(kit, repo)[:7]
    result = run("--config", config, "--all", cwd=repo)
    assert f"commit {short}: commit message, names.txt line 4" in result.lines
    assert "Jane" not in result.output


def test_all_checks_author_names_and_emails_against_the_lists(tmp_path, kit, config, run):
    repo = kit.make_repo(tmp_path / "repo")
    kit.commit_file(repo, "a.md", "fine\n", "Add", author="Jane Example <jane@bluebellexample.test>")
    short = _head(kit, repo)[:7]
    result = run("--config", config, "--all", cwd=repo)
    assert f"commit {short}: author name, names.txt line 4" in result.lines
    assert f"commit {short}: author email, client form 2" in result.lines
    assert f"commit {short}: author email, not on the allowed authors list" in result.lines


def test_all_finds_a_file_deleted_from_the_working_tree(tmp_path, kit, config, run):
    repo = kit.make_repo(tmp_path / "repo")
    kit.commit_file(repo, "old/Northwind Partners.md", "Met Jane Example.\n", "Add")
    blob = kit.git(repo, "rev-parse", "HEAD:old/Northwind Partners.md").stdout.strip()[:7]
    kit.git(repo, "rm", "-q", "old/Northwind Partners.md")
    kit.git(repo, "-c", f"core.hooksPath={repo / '.git' / 'no-hooks'}", "commit", "-q", "-m", "Remove")
    assert run("--config", config, cwd=repo).code == 0
    result = run("--config", config, "--all", cwd=repo)
    assert f"history/{blob}/old/***.md:1: text, names.txt line 4" in result.lines
    assert "history/old/***.md: file name, names.txt line 3" in result.lines
    assert "Northwind" not in result.output


def test_history_already_in_the_working_tree_is_not_repeated(tmp_path, kit, config, run):
    repo = kit.make_repo(tmp_path / "repo")
    kit.commit_file(repo, "notes.md", "Met Jane Example.\n", "Add")
    result = run("--config", config, "--all", cwd=repo)
    assert "notes.md:1: text, names.txt line 4" in result.lines
    assert not any(line.startswith("history/") for line in result.lines)


def test_a_history_range_checks_only_that_range(tmp_path, kit, config, run):
    repo = kit.make_repo(tmp_path / "repo")
    kit.commit_file(repo, "readme.md", "fine\n", "Start")
    first = _head(kit, repo)
    kit.commit_file(repo, "bad.md", "Jane Example\n", "Notes for Jane Example")
    bad = _head(kit, repo)
    kit.git(repo, "rm", "-q", "bad.md")
    kit.git(repo, "-c", f"core.hooksPath={repo / '.git' / 'no-hooks'}", "commit", "-q", "-m", "Remove")
    last = _head(kit, repo)
    clean = run("--config", config, "--history", f"{bad}..{last}", cwd=repo)
    assert clean.code == 0, clean
    dirty = run("--config", config, "--history", f"{first}..{last}", cwd=repo)
    assert f"commit {bad[:7]}: commit message, names.txt line 4" in dirty.lines
    assert any(line.startswith("history/") and line.endswith("text, names.txt line 4") for line in dirty.lines)
    both = run("--config", config, "--history", f"{bad}..{last}", "--history", last, cwd=repo)
    assert f"commit {bad[:7]}: commit message, names.txt line 4" in both.lines


def test_a_bad_range_is_an_error(tmp_path, kit, run):
    repo = kit.make_repo(tmp_path / "repo")
    kit.commit_file(repo, "a.md", "fine\n", "Start")
    assert run("--public", "--history", "nosuchref..HEAD", cwd=repo).code == 2


def test_history_outside_a_repository_is_an_error(tmp_path, run):
    assert run("--public", "--all", cwd=tmp_path).code == 2


def test_an_empty_repository_is_clean(tmp_path, kit, run):
    repo = kit.make_repo(tmp_path / "repo")
    assert run("--public", "--all", cwd=repo).code == 0


def test_staged_checks_the_staged_version_not_the_working_tree(tmp_path, kit, config, run):
    repo = kit.make_repo(tmp_path / "repo")
    kit.commit_file(repo, "a.md", "fine\n", "Start")
    (repo / "b.md").write_text("Jane Example\n", encoding="utf-8")
    kit.git(repo, "add", "b.md")
    (repo / "b.md").write_text("cleaned in the working tree only\n", encoding="utf-8")
    (repo / "c.md").write_text("Jane Example, not staged\n", encoding="utf-8")
    result = run("--config", config, "--staged", cwd=repo)
    assert "b.md:1: text, names.txt line 4" in result.lines
    assert not any(line.startswith("c.md") for line in result.lines)


def test_staged_checks_the_identity_of_the_commit_being_made(tmp_path, kit, run, monkeypatch):
    repo = kit.make_repo(tmp_path / "repo", name="Someone Unlisted", email="someone@unlisted.example")
    (repo / "a.md").write_text("fine\n", encoding="utf-8")
    kit.git(repo, "add", "a.md")
    result = run("--public", "--staged", cwd=repo)
    assert "the commit being made: author email, not on the allowed authors list" in result.lines
    assert "the commit being made: committer email, not on the allowed authors list" in result.lines
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", kit.allowed_author[1])
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", kit.allowed_author[1])
    assert run("--public", "--staged", cwd=repo).code == 0


def test_ref_names_and_tags(tmp_path, kit, config, run):
    repo = kit.make_repo(tmp_path / "repo")
    kit.commit_file(repo, "a.md", "fine\n", "Start")
    kit.git(repo, "branch", "bluebellexample-notes")
    kit.git(repo, "-c", "user.email=someone@unlisted.example", "tag", "-a", "v1", "-m", "Made for Northwind Partners")
    result = run("--config", config, "--all", cwd=repo)
    assert "ref refs/heads/***-notes: ref name, client form 2" in result.lines
    assert "tag v1: tag message, names.txt line 3" in result.lines
    assert "tag v1: tagger email, not on the allowed authors list" in result.lines
    assert "bluebell" not in result.output.lower()


def test_a_commit_message_file(tmp_path, config, run):
    message = tmp_path / "MSG"
    message.write_text("Notes for Jane Example\n\n# Jane Example in a comment line\n", encoding="utf-8")
    result = run("--config", config, "--message-file", message, cwd=tmp_path)
    assert result.code == 1
    assert "the commit message: commit message, names.txt line 4" in result.lines
    assert result.lines[-1] == "sanitise: 1 hit (the commit message checked)"
    assert "Jane" not in result.output
    message.write_text("A clean message\n# Jane Example only in a comment\n", encoding="utf-8")
    clean = run("--config", config, "--message-file", message, cwd=tmp_path)
    assert clean.code == 0 and clean.lines[-1] == "sanitise: clean (the commit message checked)"
    message.write_text("Notes for Jane Example\n", encoding="utf-8")
    public = run("--public", "--message-file", message, cwd=tmp_path)
    assert public.code == 0 and public.lines[0].startswith("sanitise: public checks only")
