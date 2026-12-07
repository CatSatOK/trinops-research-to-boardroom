"""The push check (hooks/main-push-check.sh), run as Claude Code runs it: the tool call as JSON on stdin,
in a cloud session and on a laptop, with and without the marker file in the home folder."""
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "hooks" / "main-push-check.sh"
MARKER = ".claude-push-to-main"

PUSHES_TO_MAIN = (
    "git push",
    "git push origin main",
    "git push -u origin main",
    "git push origin master",
    "git push origin Main",
    "git push origin HEAD",
    "git push origin HEAD:main",
    "git push origin feature:main",
    "git push origin feature:refs/heads/main",
    "git push origin refs/heads/main",
    "git push origin +feature",
    "git push origin feature --force",
    "git push --force origin feature",
    "git push origin feature extra",
    "git -C . push origin main",
    "git -c user.name=Jane push origin main",
)

PUSHES_A_DENY_LIST_CANNOT_SEE = (
    'sh -c "git push origin main"',
    "bash -c 'git push origin main'",
    "env git push origin main",
    "command git push origin main",
    "g=git; $g push origin main",
    "gi\\t pu\\sh origin main",
    'git "pu"sh origin main',
    "GIT_DIR=.git git push origin main",
    "cd /project && git push origin main",
    "echo $(git push origin main)",
    "echo `git push origin main`",
    "git push origin feature && git push origin main",
    "git status\ngit push origin main",
    "git push origin 'feature'",
    "git push origin feat*",
)

# A check chained before the push, as Claude often writes it (Step 11, 7 Dec 2026).
CHAINED_TO_MAIN = (
    "git fetch origin && git status -sb | head -1 && git push origin main",
    "git fetch origin && git push origin main",
)

SAFE_PUSHES = (
    "git push origin feature",
    "git push -u origin feature/report-draft",
    "git push --set-upstream origin claude/notes-1",
    "git push origin refs/heads/feature",
    "git add notes.md && git push origin feature",
)

NO_PUSH = (
    "git status",
    "git fetch origin main",
    "git pull origin main",
    "git commit -m 'Add the plan'",
    "git switch main",
    "python3 scripts/run.py output/",
    "ls",
)


def test_hook_is_plain_sh_with_unix_line_endings():
    text = HOOK.read_text(encoding="utf-8")
    assert text.startswith("#!/bin/sh\n")
    assert "\r" not in text
    for bashism in ("[[ ", "${!", "<<<", "${parts//"):
        assert bashism not in text, bashism


@pytest.mark.parametrize("command", PUSHES_TO_MAIN + PUSHES_A_DENY_LIST_CANNOT_SEE + CHAINED_TO_MAIN)
def test_in_the_cloud_a_push_to_main_is_refused(command, run_hook, bash_call):
    result = run_hook("main-push-check.sh", bash_call(command), cloud=True)
    assert result.returncode == 2, (command, result.stderr)
    assert "Refused" in result.stderr


@pytest.mark.parametrize("command", PUSHES_TO_MAIN + PUSHES_A_DENY_LIST_CANNOT_SEE + CHAINED_TO_MAIN)
def test_in_the_cloud_the_marker_file_counts_for_nothing(command, run_hook, bash_call):
    # a cloud run could create the file itself
    (run_hook.home / MARKER).write_text("", encoding="utf-8")
    assert run_hook("main-push-check.sh", bash_call(command), cloud=True).returncode == 2, command


def test_a_cloud_session_is_also_read_from_its_session_id(run_hook, bash_call):
    (run_hook.home / MARKER).write_text("", encoding="utf-8")
    result = run_hook("main-push-check.sh", bash_call("git push origin main"), CLAUDE_CODE_REMOTE_SESSION_ID="session_01")
    assert result.returncode == 2


@pytest.mark.parametrize("command", PUSHES_TO_MAIN + PUSHES_A_DENY_LIST_CANNOT_SEE + CHAINED_TO_MAIN)
def test_on_a_laptop_without_the_marker_a_push_to_main_is_refused(command, run_hook, bash_call):
    assert run_hook("main-push-check.sh", bash_call(command)).returncode == 2, command


@pytest.mark.parametrize("command", PUSHES_TO_MAIN + CHAINED_TO_MAIN)
def test_on_your_own_laptop_a_push_to_main_goes_through(command, run_hook, bash_call):
    # the marker, no cloud: the usual permission flow and the deny rules take over
    (run_hook.home / MARKER).write_text("", encoding="utf-8")
    result = run_hook("main-push-check.sh", bash_call(command))
    assert result.returncode == 0, (command, result.stderr)


@pytest.mark.parametrize("command", SAFE_PUSHES)
@pytest.mark.parametrize("cloud", (True, False))
def test_a_push_to_another_branch_goes_through_anywhere(command, cloud, run_hook, bash_call):
    result = run_hook("main-push-check.sh", bash_call(command), cloud=cloud)
    assert result.returncode == 0, (command, result.stderr)


@pytest.mark.parametrize("command", NO_PUSH)
@pytest.mark.parametrize("cloud", (True, False))
def test_commands_without_a_push_are_left_alone(command, cloud, run_hook, bash_call):
    assert run_hook("main-push-check.sh", bash_call(command), cloud=cloud).returncode == 0, command


def test_a_cloud_flag_other_than_true_is_not_a_cloud_session(run_hook, bash_call):
    (run_hook.home / MARKER).write_text("", encoding="utf-8")
    result = run_hook("main-push-check.sh", bash_call("git push origin main"), CLAUDE_CODE_REMOTE="false")
    assert result.returncode == 0


def test_the_refusal_never_names_the_marker_file(run_hook, bash_call):
    # a session that read the file's name could offer to create it
    result = run_hook("main-push-check.sh", bash_call("git push origin main"))
    assert MARKER not in result.stderr and "marker" not in result.stderr.lower()


def test_a_description_that_mentions_a_push_does_not_refuse_the_command(run_hook, bash_call):
    call = bash_call("git fetch origin feature", description="Fetch before the git push")
    assert run_hook("main-push-check.sh", call, cloud=True).returncode == 0


def test_input_it_cannot_read_is_refused_if_it_mentions_a_push(run_hook):
    assert run_hook("main-push-check.sh", "not json: git push origin main", cloud=True).returncode == 2


def test_input_it_cannot_read_goes_through_if_it_mentions_no_push(run_hook):
    assert run_hook("main-push-check.sh", "not json: ls", cloud=True).returncode == 0


def test_protected_branches_are_the_variable_at_the_top():
    assert 'protected="main master"' in HOOK.read_text(encoding="utf-8")
