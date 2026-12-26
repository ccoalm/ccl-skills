#!/usr/bin/env bash
# Contract tests for configurable reviewer-client routing. Every CLI wrapper is
# replaced by one deterministic fake; no live model or repository command runs.
set -uo pipefail
# The Claude wrapper is classified by ANTHROPIC_MODEL and the alias override
# variables; the suite never inherits them.
unset ANTHROPIC_MODEL ANTHROPIC_DEFAULT_OPUS_MODEL ANTHROPIC_DEFAULT_SONNET_MODEL \
  ANTHROPIC_DEFAULT_HAIKU_MODEL ANTHROPIC_SMALL_FAST_MODEL KIMI_MODEL_NAME
# The packet controller reads CODE_REVIEW_CLIENT_ORDER; a developer's own value
# would replace the default order the cases below rely on. Cases set it per call.
unset CODE_REVIEW_CLIENT_ORDER

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/review-client-order-test.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT
fails=0

mkdir -p "$WORK/harness/scripts" "$WORK/state" "$WORK/repo"
cp "$DIR/review_gate.sh" "$DIR/review_gate.py" "$DIR/review_gate_egress.py" "$DIR/review_gate_packet.py" \
  "$DIR/review_gate_clients.py" "$DIR/review_gate_process.py" "$DIR/review_gate_plan.py" \
  "$DIR/review_gate_result.py" "$DIR/review_gate_profile.py" "$DIR/review_gate_wording.py" \
  "$DIR/git_env.py" "$DIR/reviewer_identity.py" "$DIR/review_receipt.py" "$DIR/review_diff_clients.py" \
  "$DIR/review_diff_acp.py" "$DIR/concern_excerpt.py" "$DIR/verify_native_skill_binding.py" \
  "$DIR/parse_probe_result.py" "$DIR/probe_envelope.py" "$DIR/probe_init_policy.py" "$WORK/harness/scripts/"
# The controller drives Codex through its adapter (review_diff_clients.py), so
# Codex is a fake CLI on PATH with a private source home, never the user's.
python3 "$DIR/test_codex_packet.py" --write-fake "$WORK/harness/bin"
# Claude too (slice 8a): a fake `claude` CLI answering by the same behavior names.
python3 "$DIR/test_claude_packet.py" --write-fake "$WORK/harness/bin"
# And OpenCode (slice 8b): a fake `opencode` CLI with a private user config
# naming a DeepSeek model; opencode_model below points it at another model.
python3 "$DIR/test_opencode_packet.py" --write-fake "$WORK/harness/bin" \
  --home "$WORK/opencode-config" "$WORK/opencode-data"
export XDG_CONFIG_HOME="$WORK/opencode-config" XDG_DATA_HOME="$WORK/opencode-data"
unset FAKE_OPENCODE_BEHAVIOR FAKE_OPENCODE_STATE OPENCODE_CONFIG
opencode_model() {
  python3 "$DIR/test_opencode_packet.py" --write-fake "$WORK/harness/bin" \
    --home "$WORK/opencode-config" "$WORK/opencode-data" "$1"
}
mkdir -p "$WORK/codex-source" "$WORK/cache"
printf 'model = "gpt-test"\n' >"$WORK/codex-source/config.toml"
printf '{"tokens":{"access":"seeded"}}' >"$WORK/codex-source/auth.json"
export PATH="$WORK/harness/bin:$PATH" CODEX_HOME="$WORK/codex-source" XDG_CACHE_HOME="$WORK/cache"
unset FAKE_CODEX_BEHAVIOR FAKE_CODEX_STATE
# And Kimi (slice 8c): a fake `kimi` CLI speaking ACP, with a private Kimi Code
# home whose alias selects a Kimi model; kimi_model below points it elsewhere.
python3 "$DIR/test_kimi_packet.py" --write-fake "$WORK/harness/bin" --home "$WORK/kimi-home"
export KIMI_CODE_HOME="$WORK/kimi-home"
unset FAKE_KIMI_BEHAVIOR FAKE_KIMI_STATE KIMI_BIN
kimi_model() {
  python3 "$DIR/test_kimi_packet.py" --write-fake "$WORK/harness/bin" --home "$WORK/kimi-home" "$1"
}
# And the opt-in dsh client (slice 8d): a fake `dsh` CLI with a private dsh
# home whose profile pins a DeepSeek model. It is on PATH in every case, so a
# case that does not name dsh shows the gate never runs it.
python3 "$DIR/test_dsh_packet.py" --write-fake "$WORK/harness/bin" --home "$WORK/dsh-home"
export DSH_HOME="$WORK/dsh-home"
unset FAKE_DSH_BEHAVIOR FAKE_DSH_STATE DSH_PERMISSION_MODE
dsh_case() { printf '%s' "$1" >"$WORK/state/dsh_behavior"; }
# And the ACP clients (slice 8e): a fake `agy` for Gemini, which keeps its
# session records under $HOME, and a fake `grok` that only records a launch,
# so a host agy or grok is never started.
python3 "$DIR/test_acp_packet.py" --write-fake "$WORK/harness/bin"
export HOME="$WORK/home"
mkdir -p "$HOME"
unset FAKE_AGY_BEHAVIOR FAKE_AGY_STATE
gemini_case() { printf '%s' "$1" >"$WORK/state/gemini_behavior"; }
cp "$DIR/../SKILL.md" "$WORK/harness/SKILL.md"


printf 'diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n' >"$WORK/diff.patch"
printf 'diff --git a/c b/c\n--- a/c\n+++ b/c\n@@ -1 +1 @@\n-x\n+aws_key = "AKIAIOSFODNN7EXAMPLE"\n' >"$WORK/secret-diff.patch"
# The plan's required concern set has ONE owner. A fixture keeping its own copy
# stops satisfying the gate the moment that set changes, and the suite runner
# aborts at its first failing target, so the drift surfaces rounds later -- five
# fixtures drifted that way at once. Ask the controller instead.
python3 - "$WORK/review-plan.json" "$DIR" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

plan_path, script_dir = Path(sys.argv[1]), Path(sys.argv[2])
required = subprocess.run(
    [sys.executable, str(script_dir / "review_gate.py"),
     "--print-required-concerns", "--stage", "build"],
    capture_output=True, text=True, check=True,
).stdout.split()
assert required, "the controller printed no required concerns"
plan_path.write_text(json.dumps({
    "intent": "Preserve independent reviewer routing while adding staged review.",
    "acceptance": ["Client ordering and model-family exclusion remain deterministic."],
    "self_review": [
        {"concern": concern,
         "conclusion": f"The deterministic client-routing stubs cover {concern}.",
         "evidence_refs": ["e1"]}
        for concern in required
    ],
    "evidence": [{"id": "e1", "result": "Deterministic client routing contract fixture."}],
}, indent=2) + "\n", encoding="utf-8")
PY

reset_case() {
  rm -f "$WORK/state"/*
  printf '%s' "$1" >"$WORK/state/claude_behavior"
  printf '%s' "$2" >"$WORK/state/kimi_behavior"
  printf '%s' "$3" >"$WORK/state/opencode_behavior"
  printf '%s' "$4" >"$WORK/state/codex_behavior"
  # Gemini (slice 8e): refused at session start unless a case says otherwise,
  # so a case written for the other clients moves past it.
  printf '%s' "${5:-unavailable}" >"$WORK/state/gemini_behavior"
}

run_gate() {
  local implementer="$1"
  shift
  REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
    --mode review --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
    --implementer-family "$implementer" --review-plan-file "$WORK/review-plan.json" \
    --allow-fallback-egress "$@"
}

run_gate_no_egress() {
  local implementer="$1"
  shift
  REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
    --mode review --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
    --implementer-family "$implementer" --review-plan-file "$WORK/review-plan.json" "$@"
}

check() {
  if eval "$2"; then echo "ok   - $1"; else echo "FAIL - $1"; fails=$((fails+1)); fi
}

json_fields() {
  local payload="$1"
  shift
  JSON_PAYLOAD="$payload" python3 - "$@" <<'PY' 2>/dev/null
import json
import os
import sys

payload = json.loads(os.environ["JSON_PAYLOAD"])
for expected in sys.argv[1:]:
    path, wanted = expected.split("=", 1)
    value = payload
    for part in path.split("."):
        value = value[int(part)] if isinstance(value, list) else value[part]
    assert str(value).lower() == wanted.lower(), (path, value, wanted)
PY
}

reset_case quota passed unavailable unavailable
out="$(run_gate openai)"; rc=$?
check "default order selects Kimi CLI before OpenCode" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude gemini kimi " ] && json_fields "$out" selected_client=kimi client_order.0=claude client_order.1=codex client_order.2=gemini client_order.3=grok client_order.4=kimi client_order.5=opencode'

reset_case unavailable unavailable passed unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=opencode,claude,kimi,codex run_gate moonshot)"; rc=$?
check "environment order may put OpenCode first" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/client_sequence")" = opencode ] && json_fields "$out" selected_client=opencode client_order.0=opencode'

opencode_model xai/grok-4
reset_case unavailable unavailable passed unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=opencode run_gate claude)"; rc=$?
opencode_model deepseek/deepseek-v4-flash
check "OpenCode is credited the family of the model it launches" \
  '[ "$rc" = 0 ] && json_fields "$out" selected_client=opencode attempts.0.reviewer_family=grok attempts.0.model=xai/grok-4'

reset_case passed passed unavailable unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=kimi,claude run_gate_no_egress deepseek --diff-file "$WORK/secret-diff.patch")"; rc=$?
check "a secret-bearing egress-denied client is skipped without blocking a later Claude review" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/client_sequence")" = claude ] && json_fields "$out" skipped_clients.0.client=kimi skipped_clients.0.reason_code=egress_denied skipped_clients.0.stage=preflight selected_client=claude'

reset_case unavailable passed unavailable passed
out="$(CODE_REVIEW_CLIENT_ORDER=codex,kimi run_gate openai)"; rc=$?
# The controller does not judge Codex by name: the adapter classifies the model
# its private home launches (gpt-test here) and Codex never starts for a
# same-family run (test_codex_packet.py); the attempt records that refusal.
check "Codex's same-family refusal is recorded, Codex never starts, and the next client runs" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "kimi " ] && json_fields "$out" skipped_clients.0.client=codex skipped_clients.0.stage=postflight skipped_clients.0.reason_code=same_family_as_implementer selected_client=kimi'

# Slice 7 A11: a Codex whose home runs a Claude model is Claude's family.
printf 'model = "claude-opus-4"\nmodel_provider = "gw"\n[model_providers.gw]\nbase_url = "https://gateway.invalid"\n' >"$CODEX_HOME/config.toml"
reset_case unavailable passed unavailable passed
out="$(CODE_REVIEW_CLIENT_ORDER=codex,kimi run_gate claude)"; rc=$?
printf 'model = "gpt-test"\n' >"$CODEX_HOME/config.toml"
check "slice 7 A11: Codex on a Claude model never starts under a Claude implementer" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "kimi " ] && json_fields "$out" skipped_clients.0.client=codex skipped_clients.0.reason_code=same_family_as_implementer selected_client=kimi'

# Slice 7 A6: a tool item from Codex stops the lane; no later client runs.
reset_case unavailable passed unavailable boundary
out="$(CODE_REVIEW_CLIENT_ORDER=codex,kimi run_gate claude)"; rc=$?
check "slice 7 A6: a Codex tool call is terminal and Kimi never runs" \
  '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "codex " ] && json_fields "$out" reason_code=tool_boundary_violation next_action=stop_reviewer_lane attempts.0.attempted_tool=command_execution'

# Slice 7 A7: dropped events from Codex stop the lane.
reset_case unavailable passed unavailable stream_gap
out="$(CODE_REVIEW_CLIENT_ORDER=codex,kimi run_gate claude)"; rc=$?
check "slice 7 A7: an unverifiable Codex stream is terminal and Kimi never runs" \
  '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "codex " ] && json_fields "$out" reason_code=transport_unverifiable next_action=stop_reviewer_lane'

reset_case passed unavailable passed passed
out="$(run_gate claude)"; rc=$?
check "Claude implementer defaults to Codex review" \
  '[ "$rc" = 0 ] && [ ! -e "$WORK/state/claude_runs" ] && [ "$(cat "$WORK/state/client_sequence")" = codex ] && json_fields "$out" skipped_clients.0.client=claude selected_client=codex'

reset_case unavailable same_family passed unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=kimi,opencode run_gate moonshot)"; rc=$?
# Slice 8c A11: Kimi is judged by the model its alias selects and never starts
# for a same-family run; the attempt records the refusal.
check "Kimi's same-family refusal is recorded, Kimi never starts, and the next client runs" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "opencode " ] && json_fields "$out" skipped_clients.0.client=kimi skipped_clients.0.stage=postflight skipped_clients.0.reason_code=same_family_as_implementer selected_client=opencode'

reset_case unavailable unavailable passed unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=kimi,opencode run_gate claude)"; rc=$?
check "missing client is recorded and the next client runs" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "kimi opencode " ] && json_fields "$out" skipped_clients.0.client=kimi skipped_clients.0.reason_code=client_unavailable selected_client=opencode'

reset_case unavailable auth_path unavailable unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=kimi run_gate claude)"; rc=$?
check "Kimi auth-path code requests one bounded host retry" \
  '[ "$rc" = 2 ] && json_fields "$out" reason_code=auth_path_unavailable next_action=host_retry'

reset_case unavailable auth_path unavailable unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=kimi run_gate claude --host-remediation-attempted)"; rc=$?
check "Kimi auth-path retry is bounded to one host attempt" \
  '[ "$rc" = 2 ] && json_fields "$out" reason_code=auth_unavailable_after_host_retry attempts.0.next_action=fallback && ! json_fields "$out" next_action=host_retry'

reset_case unavailable unavailable unavailable auth
out="$(CODE_REVIEW_CLIENT_ORDER=codex run_gate claude)"; rc=$?
check "a Codex credential failure cannot request a host retry" \
  '[ "$rc" = 2 ] && json_fields "$out" reason_code=provider_unavailable next_action=stop_reviewer_lane attempts.0.reason=codex_auth_unavailable'

opencode_model custom-gw/claude-sonnet-5
reset_case unavailable unavailable passed passed
out="$(CODE_REVIEW_CLIENT_ORDER=opencode,codex run_gate claude)"; rc=$?
opencode_model deepseek/deepseek-v4-flash
check "slice 8b A11: OpenCode on a Claude model behind a custom provider is refused before inference" \
  '[ "$rc" = 0 ] && [ ! -e "$WORK/state/opencode_invoked" ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "opencode codex " ] && json_fields "$out" skipped_clients.0.client=opencode skipped_clients.0.reason_code=same_family_as_implementer selected_client=codex'

kimi_model gpt-5
reset_case unavailable passed unavailable passed
out="$(CODE_REVIEW_CLIENT_ORDER=kimi,codex run_gate openai)"; rc=$?
kimi_model kimi-for-coding
# Slice 8c A11: a Kimi alias selecting a GPT model is OpenAI's family, and
# Codex of the implementer's family never starts (slice 7): no client runs.
check "slice 8c A11: Kimi on a GPT model never starts under an OpenAI implementer" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" skipped_clients.0.client=kimi skipped_clients.0.stage=postflight reason_code=same_family_as_implementer attempts.0.status=inconclusive attempts.0.reason_code=same_family_as_implementer attempts.0.model=gpt-5'

# CODE_REVIEW_CLIENT_ORDER is shared with the diff-first runner, whose gemini
# and grok clients the packet gate does not run: it passes them over. dsh is a
# packet client since slice 8d, run where the list names it.
reset_case passed passed passed passed
out="$(CODE_REVIEW_CLIENT_ORDER=dsh,codex,grok run_gate claude)"; rc=$?
check "slice 8d A15: a listed dsh runs first; diff-first-only clients are passed over" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/client_sequence")" = dsh ] && json_fields "$out" selected_client=dsh client_order.0=dsh client_order.1=codex'
reset_case passed passed passed passed
out="$(CODE_REVIEW_CLIENT_ORDER=dsh,gemini run_gate claude)"; rc=$?
check "slice 8d A15: dsh with a diff-first-only client runs dsh" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/client_sequence")" = dsh ] && json_fields "$out" selected_client=dsh'
reset_case passed passed passed passed passed
out="$(CODE_REVIEW_CLIENT_ORDER=gemini,grok run_gate claude)"; rc=$?
check "slice 8e A15: an order of only the ACP clients runs them" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/client_sequence")" = gemini ] && json_fields "$out" selected_client=gemini client_order.0=gemini client_order.1=grok'

for bad_order in 'claude,,kimi' 'claude,claude' 'claude,unknown' 'codex,typo,dsh' 'dsh,dsh,codex'; do
  reset_case passed passed passed passed
  out="$(CODE_REVIEW_CLIENT_ORDER="$bad_order" run_gate deepseek)"; rc=$?
  check "invalid order '$bad_order' fails before wrappers" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input'
done

reset_case passed passed passed passed
out="$(run_gate unknown-family)"; rc=$?
check "unmapped implementer family fails before wrappers" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=unmapped_implementer_family'

reset_case quota boundary passed unavailable
out="$(run_gate deepseek)"; rc=$?
check "tool-boundary failure is terminal" \
  '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude codex gemini kimi " ] && [ ! -e "$WORK/state/opencode_runs" ] && json_fields "$out" reason_code=tool_boundary_violation'

reset_case quota quota passed unavailable
out="$(run_gate gemini)"; rc=$?
claude_hash="$(cat "$WORK/state/claude_hash")"
check "every attempted client receives the same frozen packet" \
  '[ "$rc" = 0 ] && [ "$claude_hash" = "$(cat "$WORK/state/kimi_hash")" ] && [ "$claude_hash" = "$(cat "$WORK/state/opencode_hash")" ] && json_fields "$out" packet_sha256="$claude_hash"'

# Slice 8a: the controller drives Claude through its adapter; Claude is the fake
# CLI from test_claude_packet.py on PATH, Kimi the stub wrapper.
for terminal_case in tool_bash tool_use_read mcp_server bypass denials; do
  reset_case "$terminal_case" passed unavailable unavailable
  out="$(CODE_REVIEW_CLIENT_ORDER=claude,kimi run_gate gemini)"; rc=$?
  check "slice 8a A6: a Claude boundary violation ($terminal_case) stops the lane and Kimi never runs" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/kimi_runs" ] && json_fields "$out" reason_code=tool_boundary_violation next_action=stop_reviewer_lane attempts.0.cascade_eligible=false'
done
for unverifiable_case in nonjson_first no_init init_no_tools dup_tools no_result partial_read; do
  reset_case "$unverifiable_case" passed unavailable unavailable
  out="$(CODE_REVIEW_CLIENT_ORDER=claude,kimi run_gate gemini)"; rc=$?
  check "slice 8a A7: an unverifiable Claude turn ($unverifiable_case) stops the lane and Kimi never runs" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/kimi_runs" ] && json_fields "$out" reason_code=transport_unverifiable next_action=stop_reviewer_lane'
done
for cascade_case in quota drift unavailable; do
  reset_case "$cascade_case" passed unavailable unavailable
  out="$(CODE_REVIEW_CLIENT_ORDER=claude,kimi run_gate gemini)"; rc=$?
  check "slice 8a A5/A10: Claude $cascade_case moves to the next client" \
    '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi " ] && json_fields "$out" selected_client=kimi attempts.0.cascade_eligible=true'
done
reset_case text_finding_then_quota passed unavailable unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=claude,kimi run_gate gemini)"; rc=$?
check "slice 8a A8: a finding Claude said before its quota stops the lane with the excerpt" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/kimi_runs" ] && json_fields "$out" attempts.0.reason_code=quota attempts.0.concern_evidence=true && printf "%s" "$out" | grep -q "fallback.py:7"'
reset_case reports_gpt passed unavailable unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=claude,kimi run_gate gemini)"; rc=$?
check "slice 8a A11: a Claude whose init reports another family's model is not credited" \
  '[ "$rc" = 0 ] && json_fields "$out" attempts.0.client=claude attempts.0.model=gpt-5.2 attempts.0.reason_code=missing_or_unmapped_reviewer_family selected_client=kimi'
reset_case reports_gpt passed unavailable unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=claude run_gate openai)"; rc=$?
check "slice 8a A11: a Claude that reports a GPT model is not credited under an OpenAI implementer" \
  '[ "$rc" = 2 ] && json_fields "$out" status=inconclusive attempts.0.model=gpt-5.2'
for only_claude in unavailable passed; do
  reset_case "$only_claude" passed passed passed
  family=gemini
  [ "$only_claude" = passed ] && family=claude
  out="$(CODE_REVIEW_CLIENT_ORDER=claude run_gate "$family")"; rc=$?
  check "slice 8a A20: CODE_REVIEW_CLIENT_ORDER=claude ($only_claude, implementer $family) never reaches another client" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/kimi_runs" ] && [ ! -e "$WORK/state/opencode_runs" ] && [ ! -e "$WORK/state/codex_invoked" ] && json_fields "$out" status=inconclusive'
done

# Slice 8b: OpenCode runs through its adapter with the fake CLI.
# A provider alias to a Claude model is credited as Claude end to end: the
# attempt reports the upstream model, so the controller's postflight agrees.
cp "$WORK/opencode-config/opencode/opencode.json" "$WORK/opencode.json.saved"
printf '%s' '{"model":"gw/review","provider":{"gw":{"models":{"review":{"modelID":"claude-sonnet-4-6"}}}}}' \
  >"$WORK/opencode-config/opencode/opencode.json"
reset_case unavailable passed passed unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=opencode run_gate openai)"; rc=$?
cp "$WORK/opencode.json.saved" "$WORK/opencode-config/opencode/opencode.json"
check "slice 8b A11: an OpenCode provider alias is credited as the upstream model's family through the controller" \
  '[ "$rc" = 0 ] && json_fields "$out" selected_client=opencode attempts.0.reviewer_family=claude attempts.0.model=gw/claude-sonnet-4-6'

reset_case unavailable passed boundary unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=opencode,kimi run_gate claude)"; rc=$?
check "slice 8b A6: an OpenCode tool use is terminal and Kimi never runs" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/kimi_runs" ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "opencode " ] && json_fields "$out" reason_code=tool_boundary_violation next_action=stop_reviewer_lane attempts.0.attempted_tool=read'
for unverifiable in no_finish export_other_id unknown_event; do
  reset_case unavailable passed "$unverifiable" unavailable
  out="$(CODE_REVIEW_CLIENT_ORDER=opencode,kimi run_gate claude)"; rc=$?
  check "slice 8b A7: an unverifiable OpenCode turn ($unverifiable) stops the lane and Kimi never runs" \
    '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "opencode " ] && json_fields "$out" reason_code=transport_unverifiable next_action=stop_reviewer_lane'
done
reset_case unavailable passed quota unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=opencode,kimi run_gate claude)"; rc=$?
check "slice 8b A10: an OpenCode quota moves to the next listed client" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "opencode kimi " ] && json_fields "$out" attempts.0.reason_code=quota selected_client=kimi'
reset_case unavailable passed finding_then_quota unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=opencode,kimi run_gate claude)"; rc=$?
check "slice 8b A8: a finding OpenCode said before its quota stops the lane" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/kimi_runs" ] && json_fields "$out" attempts.0.reason_code=quota attempts.0.concern_evidence=true'
for only_opencode in unavailable same_family; do
  reset_case passed passed unavailable passed
  [ "$only_opencode" = same_family ] && { opencode_model custom-gw/claude-sonnet-5; printf passed >"$WORK/state/opencode_behavior"; }
  out="$(CODE_REVIEW_CLIENT_ORDER=opencode run_gate claude)"; rc=$?
  opencode_model deepseek/deepseek-v4-flash
  check "slice 8b A20: CODE_REVIEW_CLIENT_ORDER=opencode ($only_opencode) never reaches another client" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/opencode_invoked" ] && [ ! -e "$WORK/state/kimi_runs" ] && [ ! -e "$WORK/state/claude_runs" ] && [ ! -e "$WORK/state/codex_invoked" ] && json_fields "$out" status=inconclusive'
done
# Without the fake, PATH holds only the harness, a launcher for the Python running
# this suite and the system directories, so no OpenCode the host has installed can
# run. The folder of that Python is not used: it may hold host clients as well.
mv "$WORK/harness/bin/opencode" "$WORK/harness/bin/opencode.off"
reset_case passed passed passed passed
mkdir -p "$WORK/python-only"
# The interpreter itself, not a version manager's shim, which would find this launcher again.
python3 -c 'import shlex, sys; print("#!/bin/sh\nexec", shlex.quote(sys.executable), "\"$@\"")' >"$WORK/python-only/python3"
chmod +x "$WORK/python-only/python3"
narrow_path="$WORK/harness/bin:$WORK/python-only:/usr/bin:/bin"
if PATH="$narrow_path" command -v opencode >/dev/null 2>&1; then
  out='{"status":"host-opencode-on-the-narrowed-path"}'; rc=0
else
  out="$(PATH="$narrow_path" CODE_REVIEW_CLIENT_ORDER=opencode run_gate claude)"; rc=$?
fi
mv "$WORK/harness/bin/opencode.off" "$WORK/harness/bin/opencode"
check "slice 8b A20: CODE_REVIEW_CLIENT_ORDER=opencode with OpenCode not installed never reaches another client" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/kimi_runs" ] && [ ! -e "$WORK/state/claude_runs" ] && [ ! -e "$WORK/state/codex_invoked" ] && json_fields "$out" status=inconclusive attempts.0.reason=opencode_not_installed attempts.0.reason_code=client_unavailable'
reset_case unavailable passed partial_coverage unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=opencode,kimi run_gate claude)"; rc=$?
check "slice 8b A9: an OpenCode answer without every concern conclusion is a coverage failure, not a pass" \
  '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "opencode " ] && json_fields "$out" status=inconclusive attempts.0.client=opencode'

# Slice 8c A6/A7: a Kimi boundary violation or unverifiable turn stops the lane.
for kimi_stop in acp_tool_call:tool_boundary_violation record_tool_call:tool_boundary_violation \
    prompt_one_byte:transport_unverifiable no_end_turn:transport_unverifiable; do
  reset_case unavailable "${kimi_stop%%:*}" passed unavailable
  out="$(CODE_REVIEW_CLIENT_ORDER=kimi,opencode run_gate claude)"; rc=$?
  check "slice 8c A6/A7: a Kimi ${kimi_stop%%:*} stops the lane and OpenCode never runs" \
    '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "kimi " ] && [ ! -e "$WORK/state/opencode_invoked" ] && json_fields "$out" reason_code="${kimi_stop#*:}" next_action=stop_reviewer_lane attempts.0.cascade_eligible=false'
done
reset_case unavailable quota passed unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=kimi,opencode run_gate claude)"; rc=$?
check "slice 8c A10: a Kimi quota moves to the next listed client" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "kimi opencode " ] && json_fields "$out" attempts.0.reason=kimi_quota attempts.0.reason_code=quota selected_client=opencode'
# Slice 8c A20: CODE_REVIEW_CLIENT_ORDER=kimi never reaches an unlisted client.
for only_kimi in same_family model_override; do
  reset_case passed passed passed passed
  if [ "$only_kimi" = same_family ]; then
    out="$(CODE_REVIEW_CLIENT_ORDER=kimi run_gate moonshot)"; rc=$?
  else
    out="$(KIMI_MODEL_NAME=kimi-k3 CODE_REVIEW_CLIENT_ORDER=kimi run_gate claude)"; rc=$?
  fi
  check "slice 8c A20: CODE_REVIEW_CLIENT_ORDER=kimi ($only_kimi) never reaches another client" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && [ ! -e "$WORK/state/opencode_invoked" ] && [ ! -e "$WORK/state/claude_runs" ] && [ ! -e "$WORK/state/codex_invoked" ] && json_fields "$out" status=inconclusive attempts.0.client=kimi'
done
# Without the fake, and with a home holding no Kimi Code, no Kimi CLI the host
# has installed can run (the adapter also looks in ~/.kimi-code/bin).
mv "$WORK/harness/bin/kimi" "$WORK/harness/bin/kimi.off"
reset_case passed passed passed passed
mkdir -p "$WORK/no-kimi-user"
if PATH="$narrow_path" command -v kimi >/dev/null 2>&1; then
  out='{"status":"host-kimi-on-the-narrowed-path"}'; rc=0
else
  out="$(HOME="$WORK/no-kimi-user" PATH="$narrow_path" CODE_REVIEW_CLIENT_ORDER=kimi run_gate claude)"; rc=$?
fi
mv "$WORK/harness/bin/kimi.off" "$WORK/harness/bin/kimi"
check "slice 8c A20: CODE_REVIEW_CLIENT_ORDER=kimi with Kimi not installed never reaches another client" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && [ ! -e "$WORK/state/claude_runs" ] && [ ! -e "$WORK/state/codex_invoked" ] && json_fields "$out" status=inconclusive attempts.0.reason=kimi_client_not_found attempts.0.reason_code=client_unavailable'

# Slice 8d: the opt-in dsh client through its adapter.
reset_case unavailable unavailable unavailable unavailable
out="$(run_gate gemini)"; rc=$?
check "slice 8d A15: with no order set, every default client failing never reaches dsh" \
  '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude codex gemini kimi opencode " ] && [ ! -e "$WORK/state/dsh_dumps" ] && [ ! -e "$WORK/state/dsh_invoked" ] && json_fields "$out" status=inconclusive'
reset_case passed passed passed passed
out="$(CODE_REVIEW_CLIENT_ORDER=dsh run_gate claude)"; rc=$?
check "slice 8d A15/A16: CODE_REVIEW_CLIENT_ORDER=dsh alone runs dsh through its adapter" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/client_sequence")" = dsh ] && json_fields "$out" status=passed selected_client=dsh attempts.0.reviewer_family=deepseek attempts.0.client=dsh attempts.0.model=deepseek-v4.1-flash attempts.0.provider=deepseek-official packet_sha256="$(cat "$WORK/state/dsh_hash")"'
for dsh_stop in tool_call:tool_boundary_violation stream_tool_call:tool_boundary_violation \
    prompt_one_byte:transport_unverifiable no_record:transport_unverifiable max_tokens:transport_unverifiable \
    model_other:binding_mismatch concern_cascade:invalid_model_output; do
  reset_case unavailable unavailable unavailable passed
  dsh_case "${dsh_stop%%:*}"
  out="$(CODE_REVIEW_CLIENT_ORDER=dsh,codex run_gate claude)"; rc=$?
  check "slice 8d A6/A7/A8: a dsh ${dsh_stop%%:*} stops the lane and Codex never runs" \
    '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "dsh " ] && [ ! -e "$WORK/state/codex_invoked" ] && json_fields "$out" reason_code="${dsh_stop#*:}" next_action=stop_reviewer_lane attempts.0.cascade_eligible=false'
done
reset_case unavailable unavailable unavailable passed
dsh_case quota
out="$(CODE_REVIEW_CLIENT_ORDER=dsh,codex run_gate claude)"; rc=$?
check "slice 8d A10: a dsh quota moves to the next listed client" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "dsh codex " ] && json_fields "$out" attempts.0.reason=dsh_quota attempts.0.reason_code=quota selected_client=codex'
reset_case unavailable unavailable unavailable unavailable
dsh_case partial_coverage
out="$(CODE_REVIEW_CLIENT_ORDER=dsh,codex run_gate claude)"; rc=$?
check "slice 8d A9: a dsh answer without every concern conclusion is a coverage failure, not a pass" \
  '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "dsh " ] && json_fields "$out" status=inconclusive attempts.0.client=dsh'
# Slice 8d A19: CODE_REVIEW_CLIENT_ORDER=dsh never reaches an unlisted client.
for only_dsh in same_family profile_extra; do
  reset_case passed passed passed passed
  if [ "$only_dsh" = same_family ]; then
    out="$(CODE_REVIEW_CLIENT_ORDER=dsh run_gate deepseek)"; rc=$?
  else
    dsh_case profile_extra
    out="$(CODE_REVIEW_CLIENT_ORDER=dsh run_gate claude)"; rc=$?
  fi
  check "slice 8d A19: CODE_REVIEW_CLIENT_ORDER=dsh ($only_dsh) never reaches another client" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && [ ! -e "$WORK/state/claude_runs" ] && [ ! -e "$WORK/state/codex_invoked" ] && [ ! -e "$WORK/state/kimi_runs" ] && json_fields "$out" status=inconclusive attempts.0.client=dsh'
done
mv "$WORK/harness/bin/dsh" "$WORK/harness/bin/dsh.off"
reset_case passed passed passed passed
if PATH="$narrow_path" command -v dsh >/dev/null 2>&1; then
  # The host installed dsh beside Python: this case cannot hide it.
  mv "$WORK/harness/bin/dsh.off" "$WORK/harness/bin/dsh"
  echo "ok   - slice 8d A19: dsh not installed (skipped: a host dsh is on the narrowed PATH)"
else
  out="$(PATH="$narrow_path" CODE_REVIEW_CLIENT_ORDER=dsh run_gate claude)"; rc=$?
  mv "$WORK/harness/bin/dsh.off" "$WORK/harness/bin/dsh"
  check "slice 8d A19: CODE_REVIEW_CLIENT_ORDER=dsh with dsh not installed never reaches another client" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && [ ! -e "$WORK/state/claude_runs" ] && [ ! -e "$WORK/state/codex_invoked" ] && json_fields "$out" status=inconclusive attempts.0.reason=dsh_client_not_found attempts.0.reason_code=client_unavailable'
fi

# Slice 8e: Gemini through the shared ACP packet input; Grok refused before launch.
reset_case unavailable unavailable unavailable unavailable passed
out="$(run_gate claude)"; rc=$?
check "slice 8e A15/A16: with no order set, the gate reaches Gemini after Codex (Claude is the implementer)" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "codex gemini " ] && json_fields "$out" status=passed selected_client=gemini attempts.1.client=gemini attempts.1.reviewer_family=gemini attempts.1.provider=antigravity attempts.1.model=gemini-4-neon-high packet_sha256="$(cat "$WORK/state/gemini_hash")"'
reset_case passed passed passed passed passed
out="$(CODE_REVIEW_CLIENT_ORDER=gemini run_gate claude)"; rc=$?
check "slice 8e A15: CODE_REVIEW_CLIENT_ORDER=gemini alone runs Gemini" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/client_sequence")" = gemini ] && json_fields "$out" status=passed selected_client=gemini'
for gemini_stop in tool_call:tool_boundary_violation truncated:transport_unverifiable \
  packet_agent_lost:transport_unverifiable second_model:binding_mismatch prose_finding:invalid_model_output; do
  reset_case passed passed passed passed "${gemini_stop%%:*}"
  out="$(CODE_REVIEW_CLIENT_ORDER=gemini,codex run_gate claude)"; rc=$?
  check "slice 8e A6/A7/A8: a Gemini ${gemini_stop%%:*} stops the lane and Codex never runs" \
    '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "gemini " ] && [ ! -e "$WORK/state/codex_invoked" ] && json_fields "$out" reason_code="${gemini_stop#*:}" next_action=stop_reviewer_lane attempts.0.cascade_eligible=false'
done
reset_case passed passed passed passed partial_coverage
out="$(CODE_REVIEW_CLIENT_ORDER=gemini,codex run_gate claude)"; rc=$?
check "slice 8e A9: a Gemini answer without every concern conclusion is a coverage failure, not a pass" \
  '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "gemini " ] && json_fields "$out" status=inconclusive attempts.0.client=gemini'
reset_case passed passed passed passed agent_ignored
out="$(CODE_REVIEW_CLIENT_ORDER=gemini,codex run_gate claude)"; rc=$?
check "slice 8e A3: a canary without the packet word sends nothing and moves to the next listed client" \
  '[ "$rc" = 0 ] && [ ! -e "$WORK/state/gemini_invoked" ] && json_fields "$out" selected_client=codex attempts.0.reason=acp_tool_capability_unverified attempts.0.reason_code=capability_missing'
# Slice 8e A19: CODE_REVIEW_CLIENT_ORDER=gemini never reaches an unlisted client.
for only_gemini in claude_model canary_wrong; do
  reset_case passed passed passed passed "$only_gemini"
  out="$(CODE_REVIEW_CLIENT_ORDER=gemini run_gate claude)"; rc=$?
  check "slice 8e A19: CODE_REVIEW_CLIENT_ORDER=gemini ($only_gemini) never reaches another client" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/gemini_invoked" ] && [ ! -e "$WORK/state/claude_runs" ] && [ ! -e "$WORK/state/codex_invoked" ] && [ ! -e "$WORK/state/kimi_runs" ] && json_fields "$out" status=inconclusive attempts.0.client=gemini'
done
mv "$WORK/harness/bin/agy" "$WORK/harness/bin/agy.off"
if PATH="$narrow_path" command -v agy >/dev/null 2>&1; then
  mv "$WORK/harness/bin/agy.off" "$WORK/harness/bin/agy"
  echo "ok   - slice 8e A19: agy not installed (skipped: a host agy is on the narrowed PATH)"
else
  reset_case passed passed passed passed passed
  out="$(PATH="$narrow_path" CODE_REVIEW_CLIENT_ORDER=gemini run_gate claude)"; rc=$?
  mv "$WORK/harness/bin/agy.off" "$WORK/harness/bin/agy"
  check "slice 8e A19: CODE_REVIEW_CLIENT_ORDER=gemini with agy not installed never reaches another client" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && [ ! -e "$WORK/state/claude_runs" ] && json_fields "$out" status=inconclusive attempts.0.reason=gemini_client_not_found attempts.0.reason_code=client_unavailable'
fi
reset_case passed passed passed passed passed
out="$(CODE_REVIEW_CLIENT_ORDER=grok,codex run_gate claude)"; rc=$?
check "slice 8e A20: a listed Grok is never launched and the gate moves to the next listed client" \
  '[ "$rc" = 0 ] && [ ! -e "$WORK/state/grok_launched" ] && json_fields "$out" selected_client=codex attempts.0.client=grok attempts.0.reason=grok_packet_unverified attempts.0.reason_code=capability_missing'

printf '%s\n' '----'
if [ "$fails" -eq 0 ]; then
  echo review_client_order_tests_ok
else
  echo "$fails FAILURES"
  exit 1
fi
