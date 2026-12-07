# Security

## Reporting a problem

Email **hello@trinops.io** with what you found, which part it is in, and the steps to see it again. Please don't open a public issue for anything that could put someone's mail, files or repository at risk. We will acknowledge your report, tell you what we plan to do, and credit you in the fix if you would like.

Fixes go into the latest version on `main`; there are no older versions kept up to date alongside it.

## What the tools can reach

| Piece | What it can reach |
|---|---|
| The red team plugin | Skills (instructions for Claude) and Python scripts, standard library only. The scripts read the files you point them at and write new files in your working folder. They make no network calls |
| Claude, running a skill | What your Claude account and your Claude Code permissions allow, and nothing more |
| The guardrails | Two POSIX `sh` hooks that read the command Claude is about to run and the session's environment, and answer with an exit code. A rules file that denies every Gmail tool that sends, drafts, labels or deletes. Nothing is sent anywhere |
| The sanitising scan and its git hooks | The repository and, if present, a private configuration folder outside it. They never print a matched name, only where it is and the rule's number |
| CI | A read-only token (`contents: read`), not kept in the checkout; the development tools installed only when each matches its pinned hash |

The red team plugin has no hooks, MCP server or programs of its own, so installing it runs nothing by itself.

The tools in `requirements-dev.txt` (pytest and Pillow) are pinned at their newest versions, and CI checks them for known flaws. Python 3.9 and 3.10 are past their end of life and those versions no longer install there, so on them the tools are older versions, used only to run the tests.

## What they don't protect against

- **Your own permissions.** A skill runs with the permissions you give Claude Code; a prompt you approve is approved. Read a plugin's `skills/` and `scripts/` before you install it, as you would any plugin: a plugin can run code on your machine with your user rights.
- **The guardrails' limits.** They guard against slips and over-eager runs, not someone set on getting round them. Their [README](claude-code-guardrails/README.md#what-it-does-not-protect-against) lists what they don't cover, such as a Gmail write tool added after they were written.
- **What the scan isn't told.** It finds only what its lists describe. See [what it does not do](tools/sanitise/README.md#what-it-does-not-do).
