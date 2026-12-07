#!/bin/sh
# Stops subagents in cloud sessions. Claude Code calls this hook each time a run is about to start a
# subagent (the Agent tool, named Task in older releases). Exit code 2 says no; exit code 0 lets it begin.
#
# On your own machine, subagents are fine: you are watching. In a cloud session, a scheduled run above
# all, nobody is, and each subagent is a separate agent with its own appetite for tokens, so one run
# can cost many times what it should. This check stops them in the cloud only. A deny rule in
# settings.json would stop them everywhere, your own machine too.
#
# How it tells a cloud session: CLAUDE_CODE_REMOTE_SESSION_ID is present, with any value, or
# CLAUDE_CODE_REMOTE is "true". With GUARDRAILS_NO_SUBAGENTS present, it says no on any machine, a way
# to try a run without subagents by hand.

# The JSON on standard input is drained and ignored: only the kind of session matters here.
cat > /dev/null 2>&1

if [ -n "${CLAUDE_CODE_REMOTE_SESSION_ID+set}" ] || [ -n "${GUARDRAILS_NO_SUBAGENTS+set}" ] \
  || [ "${CLAUDE_CODE_REMOTE:-}" = "true" ]; then
  echo "Subagents are off in cloud runs, to hold down the cost. Carry on without one: do that work here yourself, and mention in your report that you did." >&2
  exit 2
fi

exit 0
