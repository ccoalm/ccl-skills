#!/usr/bin/env bash
# PreToolUse advisory (Bash tool only): a process detached with nohup, setsid or
# disown is not tracked by the host.
#
# WHY: in one observed extraction round the agent started its test lane with
# `nohup ... &` (a workaround for background runs being terminated), ended the
# turn with "the lane is running", and armed no tracked waiter. The host never
# listed the job and never announced its completion, so the finished lane sat
# unread for 81 minutes until the user typed "continue"; across that session the
# user had to prompt progress about 25 times. A companion round waited with
# `pgrep 'make test'`, which matched another session's process and never exited.
# The rule existed only in a personal memory; this hook is its firing point.
#
# The predicate is only the detach WORD at a command position. Quoted strings are
# masked first so a commit message or grep pattern naming the word stays quiet.
# The hook does not parse shell (see remind-unverified-cli-flag.sh for why a
# parser does not converge), so these residuals are accepted:
#   - NON-FIRE: a detach word inside a quoted launcher payload (`sh -c 'nohup x'`).
#   - FALSE FIRE: a heredoc body that starts a line with the word, or a path
#     argument ending in the word (`ls logs/nohup`). A path-qualified launcher
#     (`/usr/bin/nohup`) and an adjacent redirection (`nohup>log`) do fire.
# It fires on every matching call: there is no per-session marker to keep safe,
# and one line of context per detach is cheap.
#
# NON-BLOCKING by design; NOT a security boundary. Degrade: jq missing or any
# internal issue emits nothing and exits 0.

set -f

input=$(head -c 1048576)

command -v jq >/dev/null 2>&1 || exit 0

cmd=$(printf '%s' "$input" | jq -r '.tool_input.command // empty' 2>/dev/null)
[ -z "$cmd" ] && exit 0

# Mask quoted strings across line breaks (a multi-line commit message is one
# argument), honouring backslash escapes inside double quotes. perl reads the
# whole command at once; sed would mask line by line and miss a quote that spans
# lines. Without perl the hook stays silent rather than guessing.
command -v perl >/dev/null 2>&1 || exit 0
masked=$(printf '%s' "$cmd" | perl -0777 -pe 's/"(?:[^"\\]|\\.)*"/QUOTED/gs; s/'"'"'[^'"'"']*'"'"'/QUOTED/gs' 2>/dev/null) || exit 0

printf '%s' "$masked" \
  | grep -Eq '(^|[;&|({[:space:]/])(nohup|setsid|disown)([;&|)}<>[:space:]]|$)' || exit 0

advisory="⏳ You will not be told when this process finishes. The host does not track anything started with \`nohup\`, \`setsid\` or \`disown\`, and it is not in the task list.
If its result drives your next step, attach a tracked waiter in the same call: a Bash \`run_in_background\` until-loop that watches only the end marker this session writes to its own log, or Monitor. Do not end the turn without a waiter. Do not wait by process name (pgrep), because that also matches other sessions' processes.
If you only started a service and do not need its result, ignore this."

jq -nc --arg r "$advisory" \
  '{hookSpecificOutput:{hookEventName:"PreToolUse",additionalContext:$r}}'
exit 0
