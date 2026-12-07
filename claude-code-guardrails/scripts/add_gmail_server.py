"""Copy the Gmail rules in settings.json to another name for the same connector.

Claude Code names a Gmail tool after the server that offers it: mcp__claude_ai_Gmail__send_message in
the cloud and the terminal, and in the desktop app often a code instead of a name
(mcp__<code>__send_message). The rules only hold for the names they are written for, so each name your
connector shows up under needs its own copy. This adds one.

Usage: python3 add_gmail_server.py <server name or code> [path to settings.json]
The settings file defaults to ../settings.json, next to this folder. Safe to run twice.
Standard library only.
"""
import json
import sys
from pathlib import Path

MODEL = "mcp__claude_ai_Gmail__"


def add_server(settings, server):
    """Add a copy of every rule for the model server under the name server. Returns how many were added."""
    if not server or "__" in server or any(c.isspace() for c in server):
        raise ValueError("a server name has no spaces and no double underscore")
    added = 0
    for kind in ("allow", "deny"):
        rules = settings.setdefault("permissions", {}).setdefault(kind, [])
        for rule in list(rules):
            if rule.startswith(MODEL):
                copy = "mcp__%s__%s" % (server, rule[len(MODEL):])
                if copy not in rules:
                    rules.append(copy)
                    added += 1
    return added


def main(argv):
    for stream in (sys.stdout, sys.stderr):  # UTF-8 on every system: Windows would use its own code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    path = Path(argv[2]) if len(argv) == 3 else Path(__file__).resolve().parent.parent / "settings.json"
    settings = json.loads(path.read_text(encoding="utf-8"))
    try:
        added = add_server(settings, argv[1])
    except ValueError as error:
        print(error, file=sys.stderr)
        return 2
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    print("Added %d rules for %s to %s" % (added, argv[1], path))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
