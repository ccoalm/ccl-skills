#!/usr/bin/env bash
# UserPromptSubmit + PostToolUse (question popups) — record what the user said.
#
# guard-merge-authorization.sh hard-denies platform merges until the agent quotes
# the user's own words in a `ccl-merge-grant add` call. Hooks cannot see the
# conversation, so this one keeps the words: every typed prompt and every popup
# answer goes to the session's timeline with its time. A message that is only a
# stop phrase also revokes. merge-guard-grant.py owns the format and the rules.
#
# Degrade: python3 missing, no session_id or an unwritable TMPDIR → silent; with
# nothing recorded the guard refuses every registration (fail-closed).
command -v python3 >/dev/null 2>&1 || exit 0
path=${BASH_SOURCE[0]}
while [ -L "$path" ]; do
  target=$(readlink "$path") || exit 0
  case "$target" in /*) path=$target ;; *) path=$(dirname "$path")/$target ;; esac
done
python3 -I "$(dirname "$path")/merge-guard-grant.py" record 2>/dev/null
exit 0
