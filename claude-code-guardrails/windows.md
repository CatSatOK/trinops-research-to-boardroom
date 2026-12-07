# The Windows fixes

Three things make the guardrails hold on Windows. Each is already in the files you copy; this page says why.

## 1. Claude's commands stay in Git Bash

The rules in `settings.json` are written for the Bash tool: `Bash(git push --force:*)` and the rest. On Windows, Claude Code runs the Bash tool in Git Bash, which comes with [Git for Windows](https://git-scm.com/download/win). Install that first. If Claude Code cannot find it, point it there with the environment variable `CLAUDE_CODE_GIT_BASH_PATH` (the full path to `bash.exe`).

The hooks are run with `sh` through that same Git Bash. Their command in `settings.json` turns the project folder from a Windows path into a Git Bash path (`cygpath -u`) before running the script, and falls back to the folder as it is on Mac and Linux.

## 2. The PowerShell tool is off

Claude Code on Windows can offer a second tool, PowerShell. The rules and hooks are written for Bash, so a push or a file change made through PowerShell would go round them. `settings.json` carries this line to switch the PowerShell tool off:

```
"env": { "CLAUDE_CODE_USE_POWERSHELL_TOOL": "0" }
```

It does no harm on Mac and Linux. If you remove it, add equivalent rules for PowerShell yourself, and test them.

## 3. Line endings

Git on Windows can turn the line endings of a text file into Windows ones (carriage return, then line feed) when it checks the file out. A shell script with those endings fails, because each line then ends in an invisible extra character. `gitattributes`, copied to the project as `.gitattributes`, tells Git to keep Unix endings for the hooks and the settings file:

```
*.sh text eol=lf
.claude/hooks/* text eol=lf
.claude/settings.json text eol=lf
```

If a hook fails on Windows with an error about `\r` or "command not found" on a line that looks fine, this is the cause. Add the file, then check the hooks out again (delete them and run `git checkout -- .claude/hooks`, or clone afresh).

## Checking on Windows

In Git Bash, from the project folder, run the by-hand check in the [README](README.md#check-it-works). To run this folder's tests, `python -m pytest -q claude-code-guardrails` from the repository root: they use Git Bash's `sh`, and skip if Git for Windows is not found.
