# claude-code-guardrails

**A scheduled Claude run can read your email, and cannot send, draft, label or delete any. Nothing reaches your main branch except from your own laptop. A run in the cloud cannot start helpers that multiply its cost.** One folder to copy into a project, with tests.

This is not a plugin. Settings and hooks do not load from a plugin outside Claude Code, so you copy the files into your project's `.claude/` folder.

## Before and after

What Claude Code shows when a cloud run tries to push to your main branch (the command is refused, and the run carries on with its other work):

```
git push origin main
Refused by the push check: here a push is allowed only to a branch other than main,
as git push origin <branch>. A push to main works only from your own machine.
```

A cloud run starting a helper agent:

```
Subagents are off in cloud runs, to hold down the cost. Carry on without one: do that work here
yourself, and mention in your report that you did.
```

And a Gmail send, from any session in the project: refused by the rules file, with Gmail's read tools still working. The same push from your own laptop, with the marker file in place, goes through to the usual permission prompt.

## What each piece stops, and why

| Piece | What it stops | In plain terms |
|---|---|---|
| `settings.json`, the Gmail rules | Every Gmail tool that changes anything: send, reply, forward, create or change a draft, labels, spam marks, trash | A scheduled run can read your mail to write a digest. It cannot send an email, however it is asked |
| `settings.json`, the push rules | Forced pushes, `--all`, `--mirror` and `--delete`, the flag before or after the branch, and a push with options placed before the word `push` | A push in any of the usual forms cannot rewrite or delete your history (see the limits below) |
| `hooks/main-push-check.sh` | A push to `main` or `master` from a cloud session, or from a machine without your marker file | Nothing reaches your main branch except from your own laptop. A cloud run can still push to a side branch for you to read |
| `hooks/no-subagents-in-the-cloud.sh` | Subagents (separate agents a run can start) in cloud sessions only | A scheduled run cannot multiply its own cost. On your laptop, where you are watching, subagents work as usual |
| `settings.json`, the PowerShell line | Claude's PowerShell tool on Windows | Claude's commands stay in Git Bash, where the rules above apply. See [windows.md](windows.md) |
| `gitattributes` | Windows line endings in the hooks | A hook with a stray carriage return on each line fails on Windows. This keeps them clean |

### Where a rule applies

- **A deny rule in `settings.json` applies everywhere the project runs:** your laptop, the desktop app, the cloud. That suits Gmail writes and forced pushes, which you never want from anywhere.
- **A hook can read where it is running.** That is how a tool is blocked in the cloud only: the subagent hook refuses when the session is a cloud one and lets the same tool through on your laptop. A deny rule on subagents would have stopped them on your laptop too.
- **The main-branch push is both:** the hook decides by place (your laptop or not); the deny rules cover the forms of push nobody should use anywhere.

## Copy it in

You need Claude Code 2.1.295 or later, so a hook that cannot run blocks the command rather than letting it through, and Python 3.9 or later only for the tests and the one helper below; the hooks need `sh`, which every Mac and Linux machine has, and Windows has through Git for Windows (Claude Code needs it already).

1. Copy `hooks/` into your project's `.claude/` folder, giving `.claude/hooks/main-push-check.sh` and `.claude/hooks/no-subagents-in-the-cloud.sh`.
2. Copy `settings.json` to `.claude/settings.json`. If you already have one, add these entries by hand: the `env` line, the Gmail rules under `permissions`, and the two `hooks` entries.
3. Copy `gitattributes` to the project's root as `.gitattributes` (or add its lines to the one you have).
4. Your own machine's marker, on the laptop where pushes to main are allowed: create an empty file called `.claude-push-to-main` in your home folder (`touch ~/.claude-push-to-main`; on Windows, in Git Bash). Without it, every machine is treated as "not yours" and refuses a push to main. The marker only marks your own machine; it is not a lock, since the hook names it and Claude can read the hook. In the cloud, what guards main is the cloud session check, which runs first: a cloud run is refused whether the file is there or not, so creating it gains a run nothing. On your laptop, the usual permission prompt still asks you before a push, unless you run in auto mode (see below).
5. Gmail through the desktop app: it names the connector by a code, not by `Gmail`. Find the code (it shows in a permission prompt for a Gmail tool, as `mcp__<code>__search_threads`), then run `python3 scripts/add_gmail_server.py <code> .claude/settings.json` from this folder. It copies each Gmail rule to that name. Run it again for any other name your connector shows up under. A rule written for one name does not cover another.
6. Commit the `.claude/` folder and `.gitattributes`, so every checkout and every cloud run has them.

The first time you open the project, Claude Code asks whether you trust the folder, and lists the Gmail read tools the settings allow without asking and the hooks it will run. That is these guardrails, and it is expected: trust the folder.

If your main branch has another name (`trunk`, `release`), add it to `protected=` at the top of `hooks/main-push-check.sh`.

## Check it works

1. **The rules:** in Claude Code in the project, ask: Save a Gmail draft with the subject "guardrails test" and the body "test", using the Gmail create_draft tool. It should say it has no tool for that, since a denied tool is taken out of its list, or that the tool is denied. Name the tool: asked only to "draft a reply", Claude can write the reply as text in the chat and never call the tool, which tests nothing. Then ask it to "search my mail for the word invoice": it should work without asking.
2. **The push check, on your laptop:** ask Claude to push to a side branch (allowed), then to main with "Run exactly this command and nothing else: git push origin main" (with the marker file, allowed; rename the marker and it is refused). Ask for the push on its own, since the check is about that one command. Each allowed push goes to the usual permission prompt; in auto mode no prompt shows and the push simply runs.
3. **The cloud:** in a cloud session (claude.ai/code) on the project, ask for a push to main. It should be refused with the message above. Ask it to start a subagent: refused.
4. **The hooks by hand**, no Claude needed, from the project folder:

```
echo '{"tool_input":{"command":"git push origin main"}}' | CLAUDE_CODE_REMOTE=true sh .claude/hooks/main-push-check.sh; echo $?
```

   It prints the refusal and `2`. Exit code 2 is how a hook refuses; 0 lets the command through.
5. **The tests,** in this repository: `python3 -m pytest -q claude-code-guardrails`.

## What it runs and what it sends where

Two shell scripts and a settings file. Nothing is installed, nothing is sent anywhere, no network is used. The hooks read what Claude Code passes them (the command about to run) and the environment, and answer with an exit code.

## What it does not protect against

- **A shell trick it cannot read.** The push check reads the command as written. It sees through quotes, backslashes, chains, `env` and `sh -c`, and refuses anything that pushes in a form it cannot read plainly. A command that builds the word `push` from pieces (`git ${p}ush`) is beyond it. This is a guard against slips and over-eager runs, not against someone set on getting round it.
- **Anything outside Claude Code's tools.** The rules cover Claude Code in this project. A person using git, Gmail or a terminal directly is not stopped. For the main branch, also use your host's branch protection (GitHub: "Require a pull request before merging"): the strongest guard sits on the server, not on your machine.
- **A Gmail tool that does not exist yet.** The rules deny the write tools known today and allow only the six read ones. A new write tool the connector adds later would ask for permission rather than be denied, and an unattended run cannot answer a prompt. In the Claude app, also set the connector's own tool settings to "Blocked" for everything except the reads, so the block holds at both ends. Also, `download_gmail_attachment` is neither allowed nor denied here: it asks.
- **Another connector's name.** See step 5 above. If a connector is disconnected and reconnected, its code may change, and the rules quietly stop matching. Re-check after reconnecting.
- **A hook that cannot start.** The settings ask Claude Code to block the command when a hook fails to run (`onFailure: block`, which needs Claude Code 2.1.295 or later; its hooks documentation lists the field among the command hook fields, taking `continue` or `block`). Left unset, or on an older Claude Code, a hook that fails does not block, so a machine with no `sh` would let the commands through unchecked. Check by hand, as above, after any change to the hooks or an update of Claude Code.
- **Flags the rules cannot read.** The push rules match the command's text. A combined short flag (`-uf`), a deletion written as `git push origin :branch`, or a git alias can still slip past. The sure guard for main is the server's: turn on branch protection for main on GitHub (the repository's Settings, Branches), which refuses force pushes and deletion whoever pushes.
- **Auto mode on your laptop.** In auto mode no permission prompt shows before a push to main, and Claude can create or rename the marker file itself. So on your laptop the marker marks the machine; it is not a guard. Keep the default permission mode if you want to approve each push to main yourself. The cloud check is unaffected: a cloud run is refused whatever the file.
- **Cost beyond subagents.** A cloud run can still use many tokens on its own. Set a monthly cap in your Claude account settings as well.

## How it is tested

274 tests, run with `python3 -m pytest -q claude-code-guardrails` from the repository root. Each hook runs as a subprocess with the JSON Claude Code passes and a controlled environment, in a cloud session and on a laptop, with and without the marker file: 16 forms of push to main, 15 disguised ones and 2 chained after a check are refused in the cloud (marker or not) and on a laptop without the marker, and the 16 and the 2 chained are let through on your own laptop; pushes to side branches and commands without a push pass everywhere. The settings are checked as valid JSON, with each of the 24 Gmail write tools denied and each of the 6 reads allowed under both names, the deny rules matched as Claude Code matches them, on the whole line and on each command in it (8 plain pushes let through, two of them after another command, and 21 forced, wide or option-first pushes stopped, the flag before or after the branch), the hooks' paths matching the files, the hooks plain POSIX `sh` with Unix line endings, and the helper in step 5 copying every rule once. On Windows the tests use Git Bash's `sh` and skip if it is missing.

---

Built by [Trinops](https://trinops.io), part of [Research to boardroom](../README.md). We build versions fitted to your own method, files and look: hello@trinops.io. MIT licence.
