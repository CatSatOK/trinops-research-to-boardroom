"""The subagent check (hooks/no-subagents-in-the-cloud.sh), run as Claude Code runs it."""
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "hooks" / "no-subagents-in-the-cloud.sh"


def test_hook_is_plain_sh_with_unix_line_endings():
    text = HOOK.read_text(encoding="utf-8")
    assert text.startswith("#!/bin/sh\n")
    assert "\r" not in text
    for bashism in ("[[", "${!", "<<<", "$'"):
        assert bashism not in text, bashism


@pytest.mark.parametrize("tool", ("Agent", "Task"))
@pytest.mark.parametrize("name,value", [
    ("CLAUDE_CODE_REMOTE", "true"),
    ("CLAUDE_CODE_REMOTE_SESSION_ID", "session_0123"),
    ("CLAUDE_CODE_REMOTE_SESSION_ID", ""),  # set to anything counts, empty too
    ("GUARDRAILS_NO_SUBAGENTS", "1"),  # the switch, to try the route by hand anywhere
    ("GUARDRAILS_NO_SUBAGENTS", ""),
])
def test_a_cloud_session_or_the_switch_stops_the_subagent_with_one_line(tool, name, value, run_hook, agent_call):
    result = run_hook("no-subagents-in-the-cloud.sh", agent_call(tool), **{name: value})
    assert result.returncode == 2, (name, value, result.stderr)
    lines = result.stderr.strip("\n").split("\n")
    assert len(lines) == 1 and lines[0].startswith("Subagents are off in cloud runs"), result.stderr
    assert result.stdout == ""


@pytest.mark.parametrize("tool", ("Agent", "Task"))
def test_a_laptop_starts_the_subagent(tool, run_hook, agent_call):
    result = run_hook("no-subagents-in-the-cloud.sh", agent_call(tool))
    assert result.returncode == 0, result.stderr
    assert result.stderr == "" and result.stdout == ""


def test_a_cloud_flag_other_than_true_is_not_a_cloud_session(run_hook, agent_call):
    assert run_hook("no-subagents-in-the-cloud.sh", agent_call(), CLAUDE_CODE_REMOTE="false").returncode == 0


def test_input_it_cannot_read_does_not_change_the_answer(run_hook):
    assert run_hook("no-subagents-in-the-cloud.sh", "not json").returncode == 0
    assert run_hook("no-subagents-in-the-cloud.sh", "not json", cloud=True).returncode == 2
