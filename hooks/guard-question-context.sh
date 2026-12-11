#!/usr/bin/env bash
# PreToolUse check for popup question tools (Claude Code AskUserQuestion, OpenCode question).
# A popup is read without the conversation beside it, so a question that is only the ask is
# denied once with a request to add one sentence of current state. Advisory on failure: a
# missing interpreter or unreadable input never blocks the question.
set -u
HELPER="$(cd "$(dirname "$0")" && pwd)/host-input.py"
if ! command -v python3 >/dev/null 2>&1 || [ ! -r "$HELPER" ]; then
  exit 0
fi
python3 "$HELPER" question-context 2>/dev/null || true
exit 0
