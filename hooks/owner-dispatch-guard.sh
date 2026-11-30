#!/usr/bin/env bash
# PreToolUse handler — owner-dispatch firing gate (fast path).
# Existing opt-in policy takes precedence. The default source-edit checkpoint
# creates one model replan opportunity per actor/context; it is not a load-proof
# gate. Failures preserve the engine output and never synthesize an allow.
_odg_dir="${0%/*}"
[ "$_odg_dir" = "$0" ] && _odg_dir="."
SCRIPT_DIR="$(cd "$_odg_dir" && pwd)"
IN=$(cat 2>/dev/null) || exit 0
ENGINE="${CLAUDE_PLUGIN_ROOT:-$(cd "$SCRIPT_DIR/.." && pwd)}/scripts/owner-dispatch/owner-dispatch.sh"
_defer_flag=""
[ "${CCL_DEFER_HAZARD_COMMIT:-}" = "1" ] && _defer_flag="--defer-allow-hazards"
unset _odg_dir CCL_DEFER_HAZARD_COMMIT CCL_HAZARD_CLAIM_MODE
out=""
if [ -r "$ENGINE" ]; then
  out=$(printf '%s' "$IN" | bash "$ENGINE" pretool 2>/dev/null) || out=""
fi
if command -v python3 >/dev/null 2>&1 && [ -r "$SCRIPT_DIR/skill-loading.py" ]; then
  if [ -n "$_defer_flag" ]; then
    result=$(printf '%s' "$IN" | python3 "$SCRIPT_DIR/skill-loading.py" "$_defer_flag" "$out" 2>/dev/null)
  else
    result=$(printf '%s' "$IN" | python3 "$SCRIPT_DIR/skill-loading.py" "$out" 2>/dev/null)
  fi
  if [ $? -eq 0 ]; then
    [ -n "$result" ] && printf '%s' "$result"
    exit 0
  fi
fi
[ -n "$out" ] && printf '%s' "$out"
exit 0
