"""The settings file, the hooks it wires in, the gitattributes and the helper that adds a connector name."""
import fnmatch
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parent.parent
SETTINGS = FOLDER / "settings.json"

# Every Gmail tool that changes anything, as the connector offers them.
WRITE_TOOLS = (
    "apply_sensitive_message_label", "apply_sensitive_thread_label", "create_draft", "create_label",
    "delete_draft", "delete_label", "forward", "label_message", "label_thread", "mark_message_spam",
    "mark_thread_spam", "reply", "send_message", "trash_message", "trash_thread", "unlabel_message",
    "unlabel_thread", "unmark_message_spam", "unmark_thread_spam", "untrash_message", "untrash_thread",
    "update_draft", "update_label", "update_message_labels",
)
READ_TOOLS = ("get_draft", "get_message", "get_thread", "list_drafts", "list_labels", "search_threads")
# The names the connector goes by: the cloud and terminal, and a Gmail server added by hand.
SERVERS = ("claude_ai_Gmail", "Gmail")


def _settings():
    return json.loads(SETTINGS.read_text(encoding="utf-8"))


def test_the_settings_are_valid_json_with_the_three_parts():
    settings = _settings()
    assert set(settings) == {"env", "permissions", "hooks"}
    assert set(settings["permissions"]) == {"allow", "deny"}


@pytest.mark.parametrize("server", SERVERS)
@pytest.mark.parametrize("tool", WRITE_TOOLS)
def test_every_gmail_write_tool_is_denied_under_every_name(server, tool):
    rules = _settings()["permissions"]
    assert "mcp__%s__%s" % (server, tool) in rules["deny"]
    assert "mcp__%s__%s" % (server, tool) not in rules["allow"]


@pytest.mark.parametrize("server", SERVERS)
@pytest.mark.parametrize("tool", READ_TOOLS)
def test_every_gmail_read_tool_is_allowed_under_every_name(server, tool):
    rules = _settings()["permissions"]
    assert "mcp__%s__%s" % (server, tool) in rules["allow"]
    assert "mcp__%s__%s" % (server, tool) not in rules["deny"]


def test_nothing_that_writes_is_allowed():
    for rule in _settings()["permissions"]["allow"]:
        assert rule.split("__")[-1] in READ_TOOLS, rule


def test_forced_and_wide_pushes_are_denied_everywhere():
    deny = _settings()["permissions"]["deny"]
    for rule in ("Bash(git push --force:*)", "Bash(git push -f:*)", "Bash(git push --all:*)",
                 "Bash(git push --mirror:*)", "Bash(git push --delete:*)", "Bash(git -* push)", "Bash(git -* push *)",
                 "Bash(git push * --force*)", "Bash(git push * -f)", "Bash(git push * -f *)", "Bash(git push * --delete*)",
                 "Bash(git push * -d *)", "Bash(git push * --mirror*)", "Bash(git push * --all*)"):
        assert rule in deny


def _denied(command):
    """Whether a deny rule stops a Bash command, matched as Claude Code does: "X:*" a prefix, any other "*"
    any run of characters, tried on the whole line and on each command in it (split on &&, ||, ; and |)."""
    parts = [command] + [p.strip() for p in re.split(r"&&|\|\||;|\|", command)]
    for rule in _settings()["permissions"]["deny"]:
        if not (rule.startswith("Bash(") and rule.endswith(")")):
            continue
        pattern = rule[len("Bash("):-1]
        for part in parts:
            if pattern.endswith(":*"):
                if part == pattern[:-2] or part.startswith(pattern[:-2] + " "):
                    return True
            elif fnmatch.fnmatchcase(part, pattern):
                return True
    return False


# Claude often chains a check before a push; a deny rule must not stop the push for that (Step 11, 7 Dec 2026:
# "git * push *" matched the whole chained line and refused a plain push to main on the user's own laptop).
LET_THROUGH = (
    "git fetch origin && git status -sb | head -1 && git push origin main",
    "git push origin main",
    "git push origin side",
    "git status && git push -u origin side",
    "git push origin HEAD:side",
    "git push -u origin side",
    "git push origin side --follow-tags",
    "git push origin side --tags",
)
STOPPED = (
    "git -c core.x=y push origin main",
    "git -C dir push --force",
    "git --git-dir=x push",
    "git -C dir push",
    "git -C dir push origin main",
    "git push --force origin feature",
    "git push -f origin feature",
    "git push origin +feature",
    "git push --all origin",
    "git push --mirror origin",
    "git push --delete origin feature",
    # the flag after the branch, as git also takes it
    "git push origin feature --force",
    "git push origin main --force-with-lease",
    "git push origin feature -f",
    "git push origin -f feature",
    "git push origin --delete feature",
    "git push origin feature --delete",
    "git push origin -d feature",
    "git push origin --mirror",
    "git push origin --all",
    "git status && git push origin feature --force",
)


@pytest.mark.parametrize("command", LET_THROUGH)
def test_a_plain_push_is_not_denied_even_after_other_commands(command):
    assert not _denied(command), command


@pytest.mark.parametrize("command", STOPPED)
def test_forced_wide_and_option_first_pushes_are_denied(command):
    assert _denied(command), command

def test_the_powershell_tool_is_off():
    assert _settings()["env"]["CLAUDE_CODE_USE_POWERSHELL_TOOL"] == "0"


def test_subagents_are_not_denied_outright():
    # a deny on Agent would hold on a laptop too: that is the hook's job, in the cloud only
    deny = _settings()["permissions"]["deny"]
    assert not [rule for rule in deny if rule.startswith(("Agent", "Task"))]


def _hooks():
    found = []
    for entry in _settings()["hooks"]["PreToolUse"]:
        for hook in entry["hooks"]:
            found.append((entry["matcher"], hook))
    return found


def test_two_hooks_are_wired_in_for_the_right_tools():
    assert [matcher for matcher, _ in _hooks()] == ["Bash", "Agent|Task"]


@pytest.mark.parametrize("index", (0, 1))
def test_each_hook_command_points_at_a_file_in_the_folder(index):
    _, hook = _hooks()[index]
    assert hook["type"] == "command" and hook["onFailure"] == "block"
    words = shlex.split(hook["command"])
    assert words[0] == "sh"
    script = words[1].rsplit("/.claude/hooks/", 1)[1]
    assert (FOLDER / "hooks" / script).is_file()
    assert "$CLAUDE_PROJECT_DIR" in hook["command"]


def test_the_hook_files_listed_are_all_there_is():
    wired = {shlex.split(h["command"])[1].rsplit("/", 1)[1] for _, h in _hooks()}
    assert wired == {path.name for path in (FOLDER / "hooks").iterdir()}


@pytest.mark.parametrize("name", ("main-push-check.sh", "no-subagents-in-the-cloud.sh"))
def test_the_hooks_are_sh_with_unix_endings(name):
    data = (FOLDER / "hooks" / name).read_bytes()
    assert data.startswith(b"#!/bin/sh\n")
    assert b"\r" not in data


def test_the_hook_command_runs_under_sh_with_the_project_folder(tmp_path, posix_shell):
    # the command line as Claude Code runs it, through sh (Git Bash's on Windows), against a copy of the hooks in a
    # project's .claude folder
    import shutil
    hooks = tmp_path / "project" / ".claude" / "hooks"
    shutil.copytree(FOLDER / "hooks", hooks)
    _, hook = _hooks()[1]
    result = posix_shell(hook["command"], input="{}", capture_output=True, text=True, encoding="utf-8",
                         env={"CLAUDE_PROJECT_DIR": str(tmp_path / "project"), "PATH": posix_shell.tools_path,
                              "HOME": str(tmp_path), "CLAUDE_CODE_REMOTE": "true"})
    assert result.returncode == 2 and "Subagents are off" in result.stderr


def test_the_gitattributes_keep_hooks_on_unix_line_endings():
    lines = (FOLDER / "gitattributes").read_text(encoding="utf-8").splitlines()
    assert "*.sh text eol=lf" in lines
    assert ".claude/hooks/* text eol=lf" in lines


def test_the_files_here_carry_no_personal_paths_or_scripts():
    text = SETTINGS.read_text(encoding="utf-8")
    for word in ("/Users/", "C:\\\\", "scripts/", ".claude/skills", "@"):
        assert word not in text, word


# the helper that copies the rules to another name for the connector

def _add(tmp_path, server):
    path = tmp_path / "settings.json"
    path.write_text(SETTINGS.read_text(encoding="utf-8"), encoding="utf-8")
    return path, subprocess.run([sys.executable, str(FOLDER / "scripts" / "add_gmail_server.py"), server, str(path)],
                                capture_output=True, text=True, encoding="utf-8")


def test_adding_a_connector_code_copies_every_rule(tmp_path):
    path, result = _add(tmp_path, "0a1b2c3d-1111-2222-3333-444455556666")
    assert result.returncode == 0, result.stderr
    rules = json.loads(path.read_text(encoding="utf-8"))["permissions"]
    for tool in WRITE_TOOLS:
        assert "mcp__0a1b2c3d-1111-2222-3333-444455556666__%s" % tool in rules["deny"]
    for tool in READ_TOOLS:
        assert "mcp__0a1b2c3d-1111-2222-3333-444455556666__%s" % tool in rules["allow"]
    assert "Added 30 rules" in result.stdout


def test_adding_a_connector_twice_adds_nothing_the_second_time(tmp_path):
    path, _ = _add(tmp_path, "abc")
    again = subprocess.run([sys.executable, str(FOLDER / "scripts" / "add_gmail_server.py"), "abc", str(path)],
                           capture_output=True, text=True, encoding="utf-8")
    assert "Added 0 rules" in again.stdout


@pytest.mark.parametrize("bad", ("two words", "a__b", ""))
def test_a_bad_server_name_is_refused_and_the_file_left_alone(bad, tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(SETTINGS.read_text(encoding="utf-8"), encoding="utf-8")
    before = path.read_text(encoding="utf-8")
    result = subprocess.run([sys.executable, str(FOLDER / "scripts" / "add_gmail_server.py"), bad, str(path)],
                            capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 2
    assert path.read_text(encoding="utf-8") == before


# The README, on what the settings and the marker file do and don't do.
README = FOLDER / "README.md"
# The first Claude Code release whose hooks take onFailure (its hooks documentation, the command hook fields).
ON_FAILURE_FROM = "2.1.295"


def test_the_readme_says_which_claude_code_the_hooks_need_to_block_when_they_fail():
    text = README.read_text(encoding="utf-8")
    assert f"Claude Code {ON_FAILURE_FROM} or later" in text
    said = [line for line in text.splitlines() if "onFailure" in line]
    assert said and all(ON_FAILURE_FROM in line for line in said), "every line on onFailure gives the version"


def test_the_readme_treats_the_marker_as_a_mark_not_a_secret():
    """The hook names the marker file and Claude can read the hook: what guards main in the cloud is the cloud
    session check, so the README gives no advice to keep the file's name secret."""
    text = README.read_text(encoding="utf-8").lower()
    assert "to yourself" not in text and "secret" not in text
    assert "the cloud session check" in text
