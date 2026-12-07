"""Shared by the guardrails tests: run a hook script the way Claude Code does, as a subprocess with the
tool call as JSON on its standard input and a small, controlled environment."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parent.parent
HOOKS = FOLDER / "hooks"


def _sh():
    """The sh to run a hook with, or None. On Windows, Git Bash's, as Claude Code runs hooks there."""
    if sys.platform != "win32":
        return shutil.which("sh")
    candidates = []
    if os.environ.get("CLAUDE_CODE_GIT_BASH_PATH"):
        candidates.append(Path(os.environ["CLAUDE_CODE_GIT_BASH_PATH"]).with_name("sh.exe"))
    git = shutil.which("git")
    if git:
        root = Path(git).resolve().parent.parent
        candidates += [root / "bin" / "sh.exe", root / "usr" / "bin" / "sh.exe"]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def _tools_path():
    """The PATH a hook runs with: the system's own on Windows (Git Bash turns it into its own form), else the basics."""
    return os.environ["PATH"] if sys.platform == "win32" else "/usr/bin:/bin"


@pytest.fixture
def posix_shell():
    """The sh to run a hook's command line with, as Claude Code does: Git Bash's on Windows. Skips when there is none."""
    sh = _sh()
    if sh is None:
        pytest.skip("needs sh (on Windows, Git for Windows' sh.exe)")

    def run(command, **kwargs):
        return subprocess.run([sh, "-c", command], **kwargs)

    run.tools_path = _tools_path()
    return run


@pytest.fixture
def run_hook(tmp_path):
    """run_hook(script, payload, cloud=False, **env) -> CompletedProcess. HOME is an empty folder in
    tmp_path, so a test decides whether the push marker exists. The environment holds nothing else but
    a path to the basic tools, so a developer's own settings cannot leak in."""
    sh = _sh()
    if sh is None:
        pytest.skip("needs sh (on Windows, Git for Windows' sh.exe)")
    home = tmp_path / "home"
    home.mkdir()

    def run(script, payload, cloud=False, **extra):
        env = {"HOME": str(home), "PATH": _tools_path()}
        if cloud:
            env["CLAUDE_CODE_REMOTE"] = "true"
        env.update(extra)
        text = payload if isinstance(payload, str) else json.dumps(payload)
        return subprocess.run([sh, str(HOOKS / script)], input=text, capture_output=True, text=True,
                              encoding="utf-8", env=env, timeout=20)

    run.home = home
    return run


@pytest.fixture
def bash_call():
    """bash_call(command) -> what Claude Code passes a PreToolUse hook for the Bash tool."""
    return _bash_call


@pytest.fixture
def agent_call():
    """agent_call(tool="Agent") -> the same for the subagent tool (Task in older versions)."""
    return _agent_call


def _bash_call(command, description="Run it"):
    return {"session_id": "s", "cwd": "/project", "hook_event_name": "PreToolUse", "tool_name": "Bash",
            "tool_input": {"command": command, "description": description}, "tool_use_id": "t"}


def _agent_call(tool="Agent"):
    return {"session_id": "s", "cwd": "/project", "hook_event_name": "PreToolUse", "tool_name": tool,
            "tool_input": {"description": "A helper", "prompt": "Read the notes"}, "tool_use_id": "t"}
