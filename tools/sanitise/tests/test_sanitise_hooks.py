"""The git hooks, run by git itself on temporary repositories with the scan copied in."""
import os
import sys
from pathlib import Path

import pytest

HOOKS = ("pre-commit", "commit-msg", "pre-push")
OUTSIDER = "Someone Unlisted <someone@unlisted.example>"
posix_only = pytest.mark.skipif(sys.platform == "win32", reason="checks POSIX file modes or symbolic links")


@pytest.fixture
def repo(tmp_path, kit, config, monkeypatch):
    """A repository with the scan and hooks installed, one clean commit made through the hooks."""
    monkeypatch.setenv("TRINOPS_SANITISE_CONFIG", str(config))
    folder = kit.install_scan(kit.make_repo(tmp_path / "repo"))
    kit.git(folder, "add", "-A")
    first = kit.git(folder, "commit", "-q", "-m", "Install the scan", check=False)
    assert first.returncode == 0, first.stdout + first.stderr
    return folder


def _commit(kit, repo, name, content, message, author=None):
    (repo / name).write_text(content, encoding="utf-8")
    kit.git(repo, "add", name)
    args = ["commit", "-q", "-m", message] + ([f"--author={author}"] if author else [])
    return kit.git(repo, *args, check=False)


def _no_hooks(repo):
    empty = repo / ".git" / "no-hooks"
    empty.mkdir(exist_ok=True)
    return f"core.hooksPath={empty}"


def _remote(kit, tmp_path, repo):
    remote = tmp_path / "remote.git"
    kit.git(tmp_path, "init", "-q", "--bare", str(remote))
    kit.git(repo, "remote", "add", "origin", str(remote))
    return remote


def _remote_head(kit, remote, branch="main"):
    done = kit.git(remote, "rev-parse", "--verify", "-q", f"refs/heads/{branch}", check=False)
    return done.stdout.strip() if done.returncode == 0 else None


def test_the_hooks_are_posix_shell_with_lf_endings(kit):
    for name in HOOKS:
        data = (kit.hooks_dir / name).read_bytes()
        assert data.startswith(b"#!/bin/sh\n"), name
        assert b"\r" not in data, name
        assert b"\xe2\x80\x94" not in data and b"\xe2\x80\x93" not in data, name  # no em or en dashes


@posix_only
def test_the_hooks_are_executable_on_disk_and_in_git(kit):
    for name in HOOKS:
        assert os.access(kit.hooks_dir / name, os.X_OK), name
    if not (kit.repo_root / ".git").exists():
        pytest.skip("not a git checkout")
    listed = kit.git(kit.repo_root, "ls-files", "-s", "--", ".githooks").stdout
    modes = {line.split("\t")[1]: line.split()[0] for line in listed.splitlines()}
    for name in HOOKS:
        assert modes.get(f".githooks/{name}") == "100755", name


def test_pre_commit_lets_a_clean_commit_through(repo, kit):
    done = _commit(kit, repo, "notes.md", "A clean note.\n", "Add a note")
    assert done.returncode == 0, done.stdout + done.stderr


def test_pre_commit_blocks_a_listed_name_and_never_prints_it(repo, kit):
    before = kit.git(repo, "rev-parse", "HEAD").stdout
    done = _commit(kit, repo, "notes.md", "Call with Jane Example.\n", "Add a note")
    output = done.stdout + done.stderr
    assert done.returncode != 0
    assert "notes.md:1: text, names.txt line 4" in output
    assert "pre-commit: blocked" in output
    assert "Jane" not in output
    assert kit.git(repo, "rev-parse", "HEAD").stdout == before


def test_pre_commit_blocks_an_author_not_on_the_allowed_list(repo, kit):
    done = _commit(kit, repo, "notes.md", "A clean note.\n", "Add a note", author=OUTSIDER)
    output = done.stdout + done.stderr
    assert done.returncode != 0
    assert "the commit being made: author email, not on the allowed authors list" in output
    assert "unlisted" not in output.lower()


def test_commit_msg_blocks_a_listed_name_in_the_message(repo, kit):
    done = _commit(kit, repo, "notes.md", "A clean note.\n", "Notes from Jane Example")
    output = done.stdout + done.stderr
    assert done.returncode != 0
    assert "the commit message: commit message, names.txt line 4" in output
    assert "commit-msg: blocked" in output
    assert "Jane" not in output


def test_pre_push_lets_clean_history_through_and_blocks_a_bad_author(repo, kit, tmp_path):
    remote = _remote(kit, tmp_path, repo)
    pushed = kit.git(repo, "push", "-q", "origin", "main", check=False)
    assert pushed.returncode == 0, pushed.stdout + pushed.stderr
    good = _remote_head(kit, remote)
    assert good == kit.git(repo, "rev-parse", "HEAD").stdout.strip()
    (repo / "b.md").write_text("fine\n", encoding="utf-8")
    kit.git(repo, "add", "b.md")
    kit.git(repo, "-c", _no_hooks(repo), "commit", "-q", "-m", "Add", f"--author={OUTSIDER}")
    blocked = kit.git(repo, "push", "-q", "origin", "main", check=False)
    output = blocked.stdout + blocked.stderr
    assert blocked.returncode != 0
    assert "author email, not on the allowed authors list" in output
    assert "pre-push: blocked" in output
    assert _remote_head(kit, remote) == good


def test_pre_push_checks_only_what_the_remote_lacks_but_all_of_a_new_branch(repo, kit, tmp_path):
    remote = _remote(kit, tmp_path, repo)
    (repo / "b.md").write_text("fine\n", encoding="utf-8")
    kit.git(repo, "add", "b.md")
    kit.git(repo, "-c", _no_hooks(repo), "commit", "-q", "-m", "Notes from Jane Example")
    kit.git(repo, "-c", _no_hooks(repo), "push", "-q", "origin", "main")
    assert _commit(kit, repo, "c.md", "fine\n", "Add another note").returncode == 0
    pushed = kit.git(repo, "push", "-q", "origin", "main", check=False)
    assert pushed.returncode == 0, pushed.stdout + pushed.stderr
    kit.git(repo, "branch", "feature")
    blocked = kit.git(repo, "push", "-q", "origin", "feature", check=False)
    output = blocked.stdout + blocked.stderr
    assert blocked.returncode != 0
    assert "commit message, names.txt line 4" in output
    assert _remote_head(kit, remote, "feature") is None


@posix_only
def test_the_hooks_fall_back_to_python_when_python3_will_not_run(repo, kit, tmp_path, monkeypatch):
    shims = tmp_path / "shims"
    shims.mkdir()
    (shims / "python3").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    os.chmod(shims / "python3", 0o755)
    os.symlink(sys.executable, shims / "python")
    monkeypatch.setenv("PATH", f"{shims}{os.pathsep}{os.environ['PATH']}")
    done = _commit(kit, repo, "notes.md", "Call with Jane Example.\n", "Add a note")
    assert done.returncode != 0
    assert "notes.md:1: text, names.txt line 4" in done.stdout + done.stderr


@posix_only
def test_the_hooks_block_with_one_clear_line_when_there_is_no_python(repo, kit, tmp_path, monkeypatch):
    shims = tmp_path / "shims"
    shims.mkdir()
    for name in ("python3", "python"):
        (shims / name).write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        os.chmod(shims / name, 0o755)
    monkeypatch.setenv("PATH", f"{shims}{os.pathsep}{os.environ['PATH']}")
    done = _commit(kit, repo, "notes.md", "A clean note.\n", "Add a note")
    output = done.stdout + done.stderr
    assert done.returncode != 0
    assert "pre-commit: blocked: the sanitising scan needs Python 3.9 or later" in output
