#!/bin/sh
# Guards the main branch. Claude Code calls this hook before each Bash command (see "hooks" in
# settings.json). Exit code 2 stops the command; exit code 0 passes it on to the normal permission rules.
#
# A push to the main branch goes through only from your own machine: where the file
# ~/.claude-push-to-main exists and the session is not a cloud one. Everywhere else, a push is allowed
# only in the plain form "git push [-u] <remote> <branch>" with a branch that is not protected.
# Anything else that mentions a push is refused. The deny rules in settings.json still stop forced
# pushes, --all, --mirror, --delete and options placed before "push", on your machine too.
#
# Plain POSIX sh, so it runs the same on macOS, Linux, the cloud and Git Bash on Windows. It reads the
# command without jq, which Git Bash does not have.

protected="main master"   # lower case; add your own, for example "trunk" or "release"

input=$(cat)

cloud=no
if [ -n "${CLAUDE_CODE_REMOTE_SESSION_ID+set}" ] || [ "${CLAUDE_CODE_REMOTE:-}" = "true" ]; then
  cloud=yes
fi

# Your own machine: the marker file is there and this is not a cloud session. A cloud run could create
# the file itself, so the cloud check comes first and the marker counts for nothing there.
if [ "$cloud" = no ] && [ -f "${HOME:-/nonexistent}/.claude-push-to-main" ]; then
  exit 0
fi

# The command as written in the JSON Claude Code sends. If it cannot be found, everything that came
# in is checked instead.
command=$(printf '%s' "$input" | LC_ALL=C sed -nE 's/.*"command"[[:space:]]*:[[:space:]]*"(([^"\\]|\\.)*)".*/\1/p' | head -n 1)
[ -n "$command" ] || command=$input

# Strip quotes and backslashes first, so a disguise such as git "pu"sh or gi\t is still seen as git push.
plain() { printf '%s' "$1" | LC_ALL=C tr -d '\\"'"'" | LC_ALL=C tr '[:upper:]' '[:lower:]'; }

case "$(plain "$command")" in
  *git*push* | *push*git*) ;;
  *) exit 0 ;;
esac

refuse() {
  echo "Refused by the push check: here a push is allowed only to a branch other than main, as git push origin <branch>. A push to main works only from your own machine." >&2
  exit 2
}

# Split the command wherever one command can follow another: a new line, &&, ||, | or ;.
parts=$(printf '%s' "$command" | sed -e 's/\\n/;/g' -e 's/&/;/g' -e 's/|/;/g' | tr ';' '\n')

while IFS= read -r part || [ -n "$part" ]; do
  case "$(plain "$part")" in
    *push*) ;;
    *) continue ;;
  esac
  # A part that pushes must be plain words, nothing the shell could expand or reshape.
  case "$part" in
    *'\'* | *'"'* | *"'"* | *'$'* | *'`'* | *'('* | *')'* | *'{'* | *'}'* | *'<'* | *'>'* | *'*'* | *'?'* | *'['*) refuse ;;
  esac
  set -f
  set -- $part
  set +f
  [ "${1:-}" = git ] && [ "${2:-}" = push ] || refuse
  shift 2
  while [ $# -gt 0 ]; do
    case "$1" in
      -u | --set-upstream) shift ;;
      *) break ;;
    esac
  done
  [ $# -eq 2 ] || refuse
  case "$1" in -* | '') refuse ;; esac
  case "$2" in -* | +* | *:* | '') refuse ;; esac
  branch=$(printf '%s' "$2" | LC_ALL=C tr '[:upper:]' '[:lower:]')
  branch=${branch#refs/heads/}
  case "$branch" in head | orig_head | fetch_head | @) refuse ;; esac
  for name in $protected; do
    [ "$branch" = "$name" ] && refuse
  done
done <<EOT
$parts
EOT

exit 0
