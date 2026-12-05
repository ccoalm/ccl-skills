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
  "$DIR/review_gate_clients.py" "$DIR/review_gate_process.py" "$DIR/git_env.py" \
  "$DIR/reviewer_identity.py" "$DIR/review_receipt.py" "$DIR/review_diff_clients.py" \
  "$DIR/review_diff_acp.py" "$DIR/concern_excerpt.py" "$DIR/verify_native_skill_binding.py" \
  "$DIR/parse_probe_result.py" "$WORK/harness/scripts/"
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
cp "$DIR/../SKILL.md" "$WORK/harness/SKILL.md"

cat >"$WORK/harness/scripts/client_stub.sh" <<'CLIENT_STUB'
#!/usr/bin/env bash
set -u
state="$REVIEW_GATE_TEST_STATE"
client="$(basename "$0" _review.sh)"
mode="review"
diff_file=""
if [ "${1:-}" = "review" ] || [ "${1:-}" = "challenge" ]; then
  mode="$1"
  shift
fi
while [ "$#" -gt 0 ]; do
  case "$1" in
    --mode) mode="$2"; shift 2 ;;
    --diff-file) diff_file="$2"; shift 2 ;;
    *) shift ;;
  esac
done

n=$(( $(cat "$state/${client}_runs" 2>/dev/null || echo 0) + 1 ))
printf '%s' "$n" >"$state/${client}_runs"
printf '%s\n' "$client" >>"$state/client_sequence"
printf '%s\n' "$mode" >"$state/${client}_mode"
if [ -n "$diff_file" ] && [ -f "$diff_file" ]; then
  shasum -a 256 "$diff_file" | awk '{print $1}' >"$state/${client}_hash"
fi

behavior="$(cat "$state/${client}_behavior" 2>/dev/null || printf unavailable)"
case "$client" in
  claude) family=claude; provider=anthropic; model=claude-local-default ;;
  kimi) family=moonshot; provider=kimi-cli; model=kimi-local-default ;;
  codex) family=openai; provider=openai; model=codex-local-default ;;
  *) exit 2 ;;
esac
concern_results='[{"concern":"correctness","conclusion":"Checked routing correctness."},{"concern":"safety","conclusion":"Checked fail-closed safety."},{"concern":"failure_paths","conclusion":"Checked fallback failure paths."},{"concern":"tests_evidence","conclusion":"Checked deterministic test evidence."},{"concern":"compatibility","conclusion":"Checked client-order compatibility."},{"concern":"claim_strength","conclusion":"Checked that no claim reaches past the client-order fixture."}]'

if [ "$client" = "claude" ]; then
  case "$behavior" in
    passed) printf '{"mode":"%s","concern_results":%s,"findings":[],"lens_id":"code-review:%s:no-tools","tool_identity":"code-review:no-tools"}\n' "$mode" "$concern_results" "$mode"; exit 0 ;;
    quota) printf '{"mode":"%s","status":"inconclusive","reason":"quota","reason_code":"quota","fallback_eligible":true,"next_action":"fallback"}\n' "$mode"; exit 2 ;;
    unavailable) printf '{"mode":"%s","status":"inconclusive","reason":"claude missing","reason_code":"client_unavailable","fallback_eligible":true,"next_action":"fallback"}\n' "$mode"; exit 2 ;;
    boundary) printf '{"mode":"%s","status":"inconclusive","reason":"unsafe tools","reason_code":"tool_boundary_violation","fallback_eligible":false,"next_action":"stop_reviewer_lane"}\n' "$mode"; exit 2 ;;
  esac
fi

case "$behavior" in
  passed)
    printf '{"reviewer":"%s","mode":"%s","status":"passed","reviewer_family":"%s","provider":"%s","model":"%s","concern_results":%s,"findings":[]}\n' "$client" "$mode" "$family" "$provider" "$model" "$concern_results"
    exit 0
    ;;
  passed_grok)
    printf '{"reviewer":"%s","mode":"%s","status":"passed","reviewer_family":"grok","provider":"xai","model":"grok-local","concern_results":%s,"findings":[]}\n' "$client" "$mode" "$concern_results"
    exit 0
    ;;
  findings)
    printf '{"reviewer":"%s","mode":"%s","status":"findings","reviewer_family":"%s","provider":"%s","model":"%s","concern_results":%s,"findings":[{"severity":"P1","file":"x","line":1,"failure_path":"breaks","smallest_fix":"fix"}]}\n' "$client" "$mode" "$family" "$provider" "$model" "$concern_results"
    exit 0
    ;;
  unavailable)
    printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"client missing","reason_code":"client_unavailable","cascade_eligible":true}\n' "$client" "$mode"
    exit 2
    ;;
  quota)
    printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"quota","reason_code":"quota","cascade_eligible":true}\n' "$client" "$mode"
    exit 2
    ;;
  same_family)
    printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"same family","reason_code":"same_family_as_implementer","candidate_ineligible":true,"cascade_eligible":true,"reviewer_family":"openai"}\n' "$client" "$mode"
    exit 2
    ;;
  passed_same_family)
    printf '{"reviewer":"%s","mode":"%s","status":"passed","reviewer_family":"openai","provider":"openai","model":"local-default","concern_results":%s,"findings":[]}\n' "$client" "$mode" "$concern_results"
    exit 0
    ;;
  boundary)
    printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"unsafe tools","reason_code":"tool_boundary_violation","cascade_eligible":false}\n' "$client" "$mode"
    exit 2
    ;;
  auth_path)
    printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"unsupported host retry","reason_code":"auth_path_unavailable","cascade_eligible":true}\n' "$client" "$mode"
    exit 2
    ;;
esac
exit 2
CLIENT_STUB
chmod +x "$WORK/harness/scripts/client_stub.sh"
cp "$WORK/harness/scripts/client_stub.sh" "$WORK/harness/scripts/kimi_review.sh"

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
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi " ] && json_fields "$out" selected_client=kimi client_order.0=claude client_order.1=codex client_order.2=kimi client_order.3=opencode'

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
check "Kimi's own same-family refusal is recorded and the next client runs" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "kimi opencode " ] && json_fields "$out" skipped_clients.0.client=kimi skipped_clients.0.stage=postflight skipped_clients.0.reason_code=same_family_as_implementer selected_client=opencode'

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
  '[ "$rc" = 2 ] && json_fields "$out" reason_code=auth_path_unavailable next_action=stop_reviewer_lane'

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

reset_case unavailable passed_same_family unavailable passed
out="$(CODE_REVIEW_CLIENT_ORDER=kimi,codex run_gate openai)"; rc=$?
# Codex of the implementer's family never starts (slice 7), so only Kimi ran.
check "successful same-family result is rejected by the gate postflight" \
  '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "kimi " ] && json_fields "$out" skipped_clients.0.client=kimi skipped_clients.0.stage=postflight reason_code=same_family_as_implementer attempts.0.status=inconclusive attempts.0.reason_code=same_family_as_implementer'

# CODE_REVIEW_CLIENT_ORDER is shared with the diff-first runner, whose dsh,
# gemini and grok clients the packet gate does not run: it passes them over.
reset_case passed passed passed passed
out="$(CODE_REVIEW_CLIENT_ORDER=dsh,codex,grok run_gate claude)"; rc=$?
check "diff-first-only clients are passed over" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/client_sequence")" = codex ] && json_fields "$out" selected_client=codex client_order.0=codex'
reset_case passed passed passed passed
out="$(CODE_REVIEW_CLIENT_ORDER=dsh,gemini run_gate claude)"; rc=$?
check "an order of diff-first-only clients names the packet clients" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input && printf "%s" "$out" | grep -q "claude, codex, kimi, opencode"'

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
  '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude codex kimi " ] && [ ! -e "$WORK/state/opencode_runs" ] && json_fields "$out" reason_code=tool_boundary_violation'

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
# Without the fake, PATH holds only the harness, the Python running this suite
# and the system directories, so no OpenCode the host has installed can run.
mv "$WORK/harness/bin/opencode" "$WORK/harness/bin/opencode.off"
reset_case passed passed passed passed
narrow_path="$WORK/harness/bin:$(dirname "$(command -v python3)"):/usr/bin:/bin"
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

printf '%s\n' '----'
if [ "$fails" -eq 0 ]; then
  echo review_client_order_tests_ok
else
  echo "$fails FAILURES"
  exit 1
fi
