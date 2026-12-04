#!/usr/bin/env bash
# Regression for the extraction review wrapper. Every call is one single-shot
# pass of the diff-first runner (code-review/scripts/review_diff.py) on the
# local host, in the client order the developer set; no caller option can
# reopen a tracked review chain, move the reviewers to another host or name
# clients outside that order.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
WRAPPER="$SCRIPT_DIR/extraction_review_gate.sh"
REAL_RUNNER="$SCRIPT_DIR/../../code-review/scripts/review_diff.py"
REAL_CONTROLLER="$SCRIPT_DIR/../../code-review/scripts/review_gate.sh"
EVIDENCE_CHECK="$SCRIPT_DIR/check_review_evidence_present.py"
ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd -P)"
[ -x "$WRAPPER" ] || { echo "FAIL: wrapper missing or not executable: $WRAPPER" >&2; exit 1; }
[ -f "$REAL_RUNNER" ] || { echo "FAIL: real runner missing: $REAL_RUNNER" >&2; exit 1; }
[ -x "$REAL_CONTROLLER" ] || { echo "FAIL: real controller missing or not executable: $REAL_CONTROLLER" >&2; exit 1; }

TMP="$(mktemp -d "${TMPDIR:-/tmp}/extraction-review-gate.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

fail() { echo "FAIL: $*" >&2; exit 1; }
assert_rc() { [ "$1" = "$2" ] || fail "expected rc=$2 got rc=$1 ($3)"; }
assert_eq() { [ "$1" = "$2" ] || fail "expected '$2' got '$1' ($3)"; }
assert_contains() { case "$2" in *"$1"*) : ;; *) fail "expected '$1' ($3): $2";; esac; }
assert_not_contains() { case "$2" in *"$1"*) fail "unexpected '$1' ($3): $2";; *) : ;; esac; }

# ---------------------------------------------------------------------------
# Argument handling, against a fake runner that records its argv.
# ---------------------------------------------------------------------------
mkdir -p "$TMP/skills/skill-extraction-workflow/scripts" "$TMP/skills/code-review/scripts"
FAKE_WRAPPER="$TMP/skills/skill-extraction-workflow/scripts/extraction_review_gate.sh"
cp "$WRAPPER" "$FAKE_WRAPPER"
chmod +x "$FAKE_WRAPPER"
cat >"$TMP/skills/code-review/scripts/review_diff.py" <<'PY'
import os, sys
with open(os.environ["CAPTURE_PATH"], "wb") as fh:
    fh.write(b"\0".join(a.encode() for a in sys.argv[1:]) + b"\0")
sys.exit(int(os.environ.get("FAKE_RC", "0")))
PY

captured() {
  python3 - "$TMP/args" <<'PY'
import sys
from pathlib import Path
data = Path(sys.argv[1]).read_bytes()
print(" ".join(i.decode() for i in data.split(b"\0")[:-1]) if data else "")
PY
}

# run_fake ARGS...: runs the wrapper with the fake runner; sets rc and out.
run_fake() {
  : >"$TMP/args"
  set +e
  out="$(CAPTURE_PATH="$TMP/args" "$FAKE_WRAPPER" "$@" 2>&1)"
  rc=$?
  set -e
}

base=(--cwd /synthetic --intent "probe" --implementer-family claude)

# The fixed host comes after every caller argument; with no client order set
# the runner's own default order applies, so no --client-order is passed.
(unset CODE_REVIEW_CLIENT_ORDER; run_fake --mode review "${base[@]}"
 assert_rc "$rc" 0 "plain review"
 assert_eq "$(captured)" "--mode review --cwd /synthetic --intent probe --implementer-family claude --host local" \
   "review argv: caller arguments, then the fixed host, no client order")
CODE_REVIEW_CLIENT_ORDER=claude,kimi run_fake --mode challenge "${base[@]}" --focus f
assert_eq "$(captured)" \
  "--mode challenge --cwd /synthetic --intent probe --implementer-family claude --focus f --host local --client-order claude,kimi" \
  "challenge argv: the developer's client order follows the fixed host"
CODE_REVIEW_CLIENT_ORDER= run_fake --mode=challenge "${base[@]}" --focus f
assert_contains "--mode=challenge" "$(captured)" "--mode=VALUE spelling"
python3 - "$TMP/args" <<'PY' || fail "an empty CODE_REVIEW_CLIENT_ORDER must still be passed, as an empty order"
import sys
from pathlib import Path
args = Path(sys.argv[1]).read_bytes().split(b"\0")[:-1]
assert args[-2:] == [b"--client-order", b""], args
PY

# The runner's exit status is the wrapper's: 0 passed, 1 findings, 2 not a verdict.
for want in 0 1 2; do
  FAKE_RC="$want" run_fake --mode review "${base[@]}"
  assert_rc "$rc" "$want" "wrapper must preserve the runner's exit status"
done

# Missing or unsupported modes fail closed before the runner runs.
for bad in "" "--mode complete" "--mode=complete" "--mo challenge" "--mode"; do
  # shellcheck disable=SC2086
  run_fake $bad "${base[@]}"
  assert_rc "$rc" 2 "mode '$bad' must be refused"
  assert_contains "extraction_review_gate_error" "$out" "mode '$bad' reason"
  [ ! -s "$TMP/args" ] || fail "runner ran for mode '$bad'"
done

# Every chain option, host option and client-order option, full or
# abbreviated, with or without =VALUE, is refused before the runner runs.
refused=(
  --review-chain-id --review-chain-id=x --review-c
  --review-lane --review-lane=staged --review-l
  --autonomous-review-index --autonomous-review-index=2 --au
  --prior-review-result-file --prior-review-result-file=/r.json --prio --pri=x
  --predecessor-chain-result-file --pre
  --completion-review-result-file --com --co=x
  --challenge-budget --challenge-budget=4 --challenge-b=4
  --challenge-index --challenge-index=2 --challenge-i
  --finding-dispositions-file --finding-dispositions-file=/d.json --fi --fi=x
  --host --host=local --host=orca --ho --ho=orca --host-remediation-attempted
  --client-order --client-order=codex --cl --cl=codex
)
for spelling in "${refused[@]}"; do
  run_fake --mode challenge "${base[@]}" --focus f "$spelling" orca
  assert_rc "$rc" 2 "option $spelling must be refused"
  assert_contains "extraction_review_gate_error" "$out" "$spelling reason"
  assert_contains "${spelling%%=*}" "$out" "the refusal names $spelling"
  [ ! -s "$TMP/args" ] || fail "runner ran after $spelling"
done
# A refused option in the place of the mode's value is still refused.
run_fake --mode --ho=orca "${base[@]}"
assert_rc "$rc" 2 "a host option given as the mode value"
assert_contains "--ho" "$out" "the refusal names the host option given as the mode value"
[ ! -s "$TMP/args" ] || fail "runner ran with a host option as the mode value"

# A challenge needs a focus that is not blank, in any spelling the runner
# accepts; the last one given is the one the runner uses.
unfocused() {
  run_fake --mode challenge "${base[@]}" "$@"
  assert_rc "$rc" 2 "an unfocused challenge ($*) must be refused"
  assert_contains "--focus" "$out" "the refusal names --focus ($*)"
  [ ! -s "$TMP/args" ] || fail "runner ran for an unfocused challenge ($*)"
}
unfocused
unfocused --focus ""
unfocused --focus "  "
unfocused --focus=
unfocused --fo=x --focus=
unfocused --focus
unfocused --focus "$(printf '\302\240')"  # a no-break space is blank too
# The same under a C locale with Python's UTF-8 mode off, where the argument
# reaches Python as escaped bytes.
LC_ALL=C PYTHONUTF8=0 PYTHONCOERCECLOCALE=0 unfocused --focus "$(printf '\302\240')"
for focus in "--fo x" "--focus=x" "--foc=x"; do
  # shellcheck disable=SC2086
  run_fake --mode challenge "${base[@]}" $focus
  assert_rc "$rc" 0 "challenge focus spelling '$focus' is accepted"
done
run_fake --mode review "${base[@]}"
assert_rc "$rc" 0 "a review needs no focus"

# A refused option is refused even after --help.
run_fake --help --ho=orca
assert_rc "$rc" 2 "--help does not let a host option through"
[ ! -s "$TMP/args" ] || fail "runner ran for --help --ho=orca"

# --help shows the wrapper's usage and then the runner's own help, so it
# proves the runner can start, without starting a reviewer.
for h in --help -h; do
  : >"$TMP/args"
  set +e
  help_out="$(CAPTURE_PATH="$TMP/args" "$FAKE_WRAPPER" "$h" 2>/dev/null)"
  rc=$?
  set -e
  assert_rc "$rc" 0 "$h exits 0"
  assert_contains "--mode review" "$help_out" "$h names the modes"
  assert_contains "CODE_REVIEW_CLIENT_ORDER" "$help_out" "$h names the client-order source"
  assert_eq "$(captured)" "--help" "$h runs the runner's help and nothing else"
done
# With the real runner but one of its sibling modules missing, --help fails.
mkdir -p "$TMP/partial/skills/skill-extraction-workflow/scripts" "$TMP/partial/skills/code-review/scripts"
cp "$WRAPPER" "$TMP/partial/skills/skill-extraction-workflow/scripts/"
cp "$REAL_RUNNER" "$TMP/partial/skills/code-review/scripts/"
set +e
bash "$TMP/partial/skills/skill-extraction-workflow/scripts/extraction_review_gate.sh" --help >/dev/null 2>&1
rc=$?
set -e
assert_rc "$rc" 2 "--help with the runner's modules missing"

mv "$TMP/skills/code-review/scripts/review_diff.py" "$TMP/runner-away"
run_fake --mode review "${base[@]}"
assert_rc "$rc" 2 "missing runner must fail closed"
assert_contains "review_diff.py is unavailable" "$out" "missing-runner reason"
mv "$TMP/runner-away" "$TMP/skills/code-review/scripts/review_diff.py"

# ---------------------------------------------------------------------------
# The real runner, with fake reviewer CLIs in a throwaway repository. Only the
# fakes and the tools the runner needs are on PATH, so no real reviewer CLI
# can be reached.
# ---------------------------------------------------------------------------
PY_BIN="$(command -v python3)"
mkdir -p "$TMP/bin" "$TMP/sysbin"
for tool in git python3 bash dirname timeout setsid; do
  if path="$(command -v "$tool")"; then ln -sf "$path" "$TMP/sysbin/$tool"; fi
done
TEST_PATH="$TMP/bin:$TMP/sysbin"

# A fake Codex: records the prompt it got, reads the diff the prompt names, and
# answers per FAKE_CODEX with the event stream `codex exec --json` prints, so
# the runner sees a completed turn that read the whole diff.
cat >"$TMP/bin/codex" <<PY
#!$PY_BIN
import json, os, re, sys
log = os.environ["FAKE_LOG"]
args = sys.argv[1:]
out = args[args.index("-o") + 1] if "-o" in args else None
prompt = sys.stdin.read()
open(log + ".codex.prompt", "w").write(prompt)
open(log + ".order", "a").write("codex\n")
m = re.search(r"/[^ \`]*\.diff", prompt)
diff = m.group(0) if m else ""
text = open(diff, encoding="utf-8", errors="replace", newline="").read() if diff else ""
open(log + ".codex.difftext", "w").write(text)
if os.environ.get("FAKE_CODEX") == "fail":
    sys.exit(1)
answer = {"passed": "No findings.\n",
          "findings": "[P1] Reject the empty key — src/app.py:2\n\nAn empty key reaches the store.\n"}[
    os.environ.get("FAKE_CODEX", "passed")]
if out:
    open(out, "w").write(answer)
if "--json" in args:
    for event in (
        {"type": "thread.started", "thread_id": "t"},
        {"type": "turn.started"},
        {"type": "item.completed", "item": {"id": "i1", "type": "command_execution",
         "command": f"/bin/bash -lc 'cat -- {diff}'", "aggregated_output": text,
         "exit_code": 0, "status": "completed"}},
        {"type": "item.completed", "item": {"id": "i2", "type": "agent_message", "text": answer}},
        {"type": "turn.completed"},
    ):
        print(json.dumps(event))
PY
# A fake Orca CLI that only records that it was called.
cat >"$TMP/bin/orca" <<PY
#!$PY_BIN
import os
open(os.environ["FAKE_LOG"] + ".orca", "a").write("called\n")
PY
# A fake Claude, on its own PATH entry so a case can leave it out; it records
# that it started and fails.
mkdir -p "$TMP/bin-claude"
cat >"$TMP/bin-claude/claude" <<PY
#!$PY_BIN
import os, sys
sys.stdin.read()
open(os.environ["FAKE_LOG"] + ".claude.started", "a").write("started\n")
open(os.environ["FAKE_LOG"] + ".order", "a").write("claude\n")
sys.exit(1)
PY
chmod +x "$TMP/bin/codex" "$TMP/bin/orca" "$TMP/bin-claude/claude"
mkdir -p "$TMP/codex-home" "$TMP/home"
printf 'model = "gpt-test"\n' >"$TMP/codex-home/config.toml"
printf '{}' >"$TMP/codex-home/auth.json"

REPO="$TMP/repo"
mkdir -p "$REPO/src"
git -C "$REPO" init -q -b main
git -C "$REPO" config user.email t@example.com
git -C "$REPO" config user.name t
printf 'def get(key):\n    return store[key]\n' >"$REPO/src/app.py"
git -C "$REPO" add -A
git -C "$REPO" commit -q -m base
git -C "$REPO" branch -q base-ref
printf 'def get(key):\n    return store.get(key)\n' >"$REPO/src/app.py"
git -C "$REPO" commit -q -am change

# run_real NAME ARGS...: the real wrapper and runner; sets rc, the result path
# and the fake log prefix. Env assignments before the call pass through;
# IMPLEMENTER (default claude), BASE (default base-ref) and EXTRA_PATH adjust
# the run.
run_real() {
  local name="$1"
  shift
  export FAKE_LOG="$TMP/log-$name"
  result="$TMP/result-$name.json"
  rm -f "$FAKE_LOG".* "$result"
  set +e
  # The developer's Claude model settings would change which family the fake
  # Claude is; the run sees none of them.
  env -u ANTHROPIC_MODEL -u ANTHROPIC_DEFAULT_OPUS_MODEL -u ANTHROPIC_DEFAULT_SONNET_MODEL \
    -u ANTHROPIC_DEFAULT_HAIKU_MODEL -u ANTHROPIC_SMALL_FAST_MODEL \
    PATH="${EXTRA_PATH:+$EXTRA_PATH:}$TEST_PATH" CODEX_HOME="$TMP/codex-home" XDG_CACHE_HOME="$TMP/cache" \
    HOME="$TMP/home" timeout 120 bash "$WRAPPER" --cwd "$REPO" --base "${BASE:-base-ref}" \
    --implementer-family "${IMPLEMENTER:-claude}" \
    --intent "Use get() for missing keys" --out "$result" --timeout 30 --watch none "$@" \
    >"$TMP/stdout-$name" 2>"$TMP/stderr-$name"
  rc=$?
  set -e
}
field() {
  python3 - "$1" "$2" <<'PY'
import json, sys
value = json.load(open(sys.argv[1]))
for key in sys.argv[2].split("."):
    value = value.get(key) if isinstance(value, dict) else None
print("" if value is None else json.dumps(value) if isinstance(value, (list, dict)) else value)
PY
}
REVIEW_MARK="Find defects this change introduces"
CHALLENGE_MARK="Think like an attacker"

# Each pass's result names the requested mode, and the prompt the reviewer got
# carries that pass's brief and not the other's.
CODE_REVIEW_CLIENT_ORDER=codex run_real review --mode review
assert_rc "$rc" 0 "a clean review exits 0: $(cat "$TMP/stderr-review")"
assert_eq "$(field "$result" mode)" review "review result mode"
assert_eq "$(field "$result" runner)" review_diff "review result runner"
assert_eq "$(field "$result" host)" local "review result host"
prompt="$(cat "$FAKE_LOG.codex.prompt")"
assert_contains "$REVIEW_MARK" "$prompt" "review prompt carries the review brief"
assert_not_contains "$CHALLENGE_MARK" "$prompt" "review prompt must not carry the challenge brief"
review_result="$result"

CODE_REVIEW_CLIENT_ORDER=codex run_real challenge --mode challenge --focus "the missing-key path"
assert_rc "$rc" 0 "a clean challenge exits 0: $(cat "$TMP/stderr-challenge")"
assert_eq "$(field "$result" mode)" challenge "challenge result mode"
challenge_result="$result"
prompt="$(cat "$FAKE_LOG.codex.prompt")"
assert_contains "$CHALLENGE_MARK" "$prompt" "challenge prompt carries the challenge brief"
assert_contains "the missing-key path" "$prompt" "challenge prompt carries the focus"
assert_not_contains "$REVIEW_MARK" "$prompt" "challenge prompt must not carry the review brief"

# A finding exits 1; stdout is the runner's summary line, not the envelope.
CODE_REVIEW_CLIENT_ORDER=codex FAKE_CODEX=findings run_real findings --mode review
assert_rc "$rc" 1 "findings exit 1: $(cat "$TMP/stderr-findings")"
first="$(head -n 1 "$TMP/stdout-findings")"
assert_contains "[P1] Reject the empty key — src/app.py:2" "$(cat "$TMP/stdout-findings")" "stdout carries one line per finding"
assert_contains '"status": "findings"' "$first" "stdout summary names the findings status"
assert_not_contains '"schema_version"' "$(cat "$TMP/stdout-findings")" "the envelope stays in the result file"
assert_eq "$(field "$result" status)" findings "findings result status"

# A run that stops before any reviewer exits 2 and writes no result file.
CODE_REVIEW_CLIENT_ORDER=codex BASE=no-such-ref run_real badbase --mode review
assert_rc "$rc" 2 "an unknown --base is not a verdict"
[ ! -e "$result" ] || fail "an unknown --base left a result file"
[ ! -e "$FAKE_LOG.codex.prompt" ] || fail "a reviewer started on an unknown --base"

# A delta pass reviews only the change after the reviewed commit, even in a
# file the extraction skill does not own, and records that base.
reviewed="$(git -C "$REPO" rev-parse HEAD)"
mkdir -p "$REPO/docs"
printf 'later note\n' >"$REPO/docs/later.md"
git -C "$REPO" add -A
git -C "$REPO" commit -q -m later
CODE_REVIEW_CLIENT_ORDER=codex BASE="$reviewed" run_real delta --mode review --focus "the earlier finding, verbatim"
assert_rc "$rc" 0 "a delta pass runs: $(cat "$TMP/stderr-delta")"
difftext="$(cat "$FAKE_LOG.codex.difftext")"
assert_contains "docs/later.md" "$difftext" "the delta diff holds the later change"
assert_not_contains "src/app.py" "$difftext" "the delta diff holds nothing before the reviewed commit"
assert_contains "$reviewed" "$(field "$result" base)" "the delta result records the reviewed commit as its base"
git -C "$REPO" reset -q --hard "$reviewed"

# A daily-review host setting is not inherited: the pass runs locally and no
# Orca CLI is called.
CODE_REVIEW_CLIENT_ORDER=codex CODE_REVIEW_HOST=orca ORCA_CLI_COMMAND="$TMP/bin/orca" run_real hostenv --mode review
assert_rc "$rc" 0 "CODE_REVIEW_HOST=orca still runs locally: $(cat "$TMP/stderr-hostenv")"
assert_eq "$(field "$result" host)" local "inherited host is ignored"
[ ! -e "$FAKE_LOG.orca" ] || fail "the Orca CLI was called"

# CODE_REVIEW_CLIENT_ORDER is the whole list. In each case below a reviewer
# outside it is installed and eligible (the implementer is Kimi), and it never
# starts.
# Only Claude listed, Claude not installed: no eligible reviewer.
CODE_REVIEW_CLIENT_ORDER=claude IMPLEMENTER=kimi run_real onlyclaude --mode review
assert_rc "$rc" 2 "only an unavailable client listed"
[ ! -e "$FAKE_LOG.codex.prompt" ] || fail "Codex, not listed, was started"
assert_eq "$(field "$result" reason_code)" no_eligible_reviewer "only an unavailable client listed: reason"
assert_contains '"not_installed"' "$(field "$result" skipped)" "Claude is recorded as not installed"
assert_contains '"claude"' "$(field "$result" skipped)" "Claude is the skipped client"
# Only Codex listed, Codex fails at runtime: inconclusive, Claude untouched.
CODE_REVIEW_CLIENT_ORDER=codex IMPLEMENTER=kimi FAKE_CODEX=fail EXTRA_PATH="$TMP/bin-claude" \
  run_real codexfails --mode review
assert_rc "$rc" 2 "the only listed client failed"
[ -e "$FAKE_LOG.codex.prompt" ] || fail "the listed Codex never ran"
[ ! -e "$FAKE_LOG.claude.started" ] || fail "Claude, not listed, was started after Codex failed"
status="$(field "$result" status)"
[ "$status" != passed ] && [ "$status" != findings ] || fail "a failed listed client produced a verdict: $status"
# Claude then Codex: Claude fails, Codex answers second.
CODE_REVIEW_CLIENT_ORDER=claude,codex IMPLEMENTER=kimi EXTRA_PATH="$TMP/bin-claude" run_real ordered --mode review
assert_rc "$rc" 0 "the second listed client answers: $(cat "$TMP/stderr-ordered")"
[ -e "$FAKE_LOG.claude.started" ] || fail "the first listed client never ran"
assert_eq "$(field "$result" selected_client)" codex "the second listed client gave the verdict"
assert_eq "$(tr '\n' ' ' <"$FAKE_LOG.order")" "claude codex " "the listed clients ran one after another, in order"
# An empty list is refused before any reviewer starts.
CODE_REVIEW_CLIENT_ORDER= IMPLEMENTER=kimi EXTRA_PATH="$TMP/bin-claude" run_real emptyorder --mode review
assert_rc "$rc" 2 "an empty client order"
[ ! -e "$FAKE_LOG.codex.prompt" ] && [ ! -e "$FAKE_LOG.claude.started" ] \
  || fail "a reviewer started with an empty client order"

# The pull-request evidence check credits a committed result from this lane.
# It is a cross-check only: it accepts a pull request with zero challenges,
# which is why the mode and prompt are checked directly above.
EV="$TMP/evidence-repo"
mkdir -p "$EV/skills/demo"
git -C "$EV" init -q -b main
git -C "$EV" config user.email t@example.com
git -C "$EV" config user.name t
printf 'a\n' >"$EV/skills/demo/SKILL.md"
git -C "$EV" add -A
git -C "$EV" commit -q -m base
ev_base="$(git -C "$EV" rev-parse HEAD)"
printf 'b\n' >"$EV/skills/demo/SKILL.md"
mkdir -p "$EV/specs/demo/evidence"
cp "$review_result" "$EV/specs/demo/evidence/review.json"
cp "$challenge_result" "$EV/specs/demo/evidence/challenge.json"
git -C "$EV" add -A
git -C "$EV" commit -q -m change
set +e
checked="$(python3 "$EVIDENCE_CHECK" --repo-root "$EV" --base "$ev_base" 2>&1)"
rc=$?
set -e
assert_rc "$rc" 0 "the evidence check accepts results written through the wrapper: $checked"
assert_contains "review_evidence_present_ok: 1 review, 1 challenge" "$checked" "both passes are counted"

# ---------------------------------------------------------------------------
# The controller's extraction lane has no caller (the wrapper runs
# review_diff.py) and stays in the controller until slice 9 of the
# review-runner-convergence plan, so its refusals stay covered here.
# ---------------------------------------------------------------------------
python3 - "$TMP/real.diff" "$TMP/real-plan.json" "$ROOT" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

diff_path, plan_path = map(Path, sys.argv[1:3])
root = Path(sys.argv[3])
diff_path.write_text(
    "diff --git a/skills/skill-extraction-workflow/scripts/extraction_review_gate.sh "
    "b/skills/skill-extraction-workflow/scripts/extraction_review_gate.sh\n"
    "--- a/skills/skill-extraction-workflow/scripts/extraction_review_gate.sh\n"
    "+++ b/skills/skill-extraction-workflow/scripts/extraction_review_gate.sh\n"
    "@@ -1 +1 @@\n-old wrapper\n+new wrapper\n",
    encoding="utf-8",
)
required = subprocess.run(
    [sys.executable, str(root / "skills/code-review/scripts/review_gate.py"),
     "--print-required-concerns", "--stage", "release", "--risk-tag", "shared-gate"],
    capture_output=True, text=True, check=True,
).stdout.split()
assert required, "the controller printed no required concerns"
owners = ["skill-extraction-workflow", "code-review", "python-service-dev",
          "testing-strategy", "terminal-cli-dev"]
rows = [
    {"concern": c, "skill": owners[i % len(owners)],
     "conclusion": f"The single-shot lane probe covers {c} within its fixture.",
     "evidence_refs": ["lane-probe"]}
    for i, c in enumerate(required)
]
covered = {r["skill"] for r in rows}
rows += [
    {"concern": required[0], "skill": o,
     "conclusion": f"{o} is covered for {required[0]} by the same probe.",
     "evidence_refs": ["lane-probe"]}
    for o in owners if o not in covered
]
plan_path.write_text(json.dumps({
    "intent": "Prove the controller's extraction lane stays single-shot.",
    "acceptance": ["Both passes reach the reviewer-selection boundary untracked."],
    "self_review": rows,
    "evidence": [{"id": "lane-probe", "result": "The real controller is invoked directly."}],
}, indent=2) + "\n", encoding="utf-8")
PY

mkdir -p "$TMP/fake-bin"
printf '%s\n' '#!/usr/bin/env bash' 'printf invoked >"$CODEX_MARKER"' 'exit 99' >"$TMP/fake-bin/codex"
chmod +x "$TMP/fake-bin/codex"
# Claude is the one client the controller skips before launch (its wrapper names
# no model, so the gate classifies ANTHROPIC_MODEL, unset here, as Claude); a
# Claude implementer therefore reaches reviewer selection with nothing launched.
run_real_controller() {
  CODEX_MARKER="$TMP/codex-invoked" PATH="$TMP/fake-bin:$PATH" CODE_REVIEW_CLIENT_ORDER=claude ANTHROPIC_MODEL= \
    "$REAL_CONTROLLER" "$@"
}
real_args=(
  --cwd "$ROOT" --diff-file "$TMP/real.diff" --implementer-family claude
  --review-plan-file "$TMP/real-plan.json" --review-harness
  --timeout 5 --total-timeout 5
)
for profile in build release shared-gate; do
  risk_args=(--stage "$profile")
  [ "$profile" = shared-gate ] && risk_args=(--stage build --risk-tag shared-gate)
  for pass in review challenge; do
    extra=(--challenge-budget 0)
    [ "$pass" = challenge ] && extra=(--challenge-budget 1 --challenge-index 1 --focus "single-shot probe")
    set +e
    out="$(run_real_controller --review-lane extraction --mode "$pass" "${extra[@]}" \
      "${real_args[@]}" "${risk_args[@]}" 2>&1)"
    rc=$?
    set -e
    assert_rc "$rc" 2 "controller $profile $pass must stop before model inference: $out"
    assert_contains '"reason_code":"no_independent_reviewer_available"' "$out" "controller $pass reaches reviewer selection"
    assert_not_contains 'review_chain_required' "$out" "controller $pass needs no chain"
    assert_contains '"review_lane":"extraction"' "$out" "$profile $pass binds the extraction lane"
  done
  if [ "$profile" != build ]; then
    set +e
    out="$(run_real_controller --mode review --challenge-budget 0 "${real_args[@]}" "${risk_args[@]}" 2>&1)"
    rc=$?
    set -e
    assert_rc "$rc" 2 "staged $profile review still requires challenge capacity"
    assert_contains 'release and high-risk review require at least one challenge' "$out" "staged risk guard remains active"
  fi
done

for incompatible in '--review-chain-id probe' '--challenge-budget 1' '--wording-only-proof-file /missing'; do
  set +e
  # shellcheck disable=SC2086
  out="$(run_real_controller --review-lane extraction --mode review --challenge-budget 0 \
    "${real_args[@]}" --stage release $incompatible 2>&1)"
  rc=$?
  set -e
  assert_rc "$rc" 2 "extraction rejects $incompatible"
  assert_contains 'extraction runs separate single-shot review and challenge passes' "$out" "extraction configuration fails closed"
done
[ ! -e "$TMP/codex-invoked" ] || fail "same-family Codex executable was invoked"

sed 's@skills/skill-extraction-workflow/scripts/extraction_review_gate.sh@src/example.py@g' \
  "$TMP/real.diff" >"$TMP/ordinary.diff"
for pass in review challenge; do
  extra=(--challenge-budget 0)
  [ "$pass" = challenge ] && extra=(--challenge-budget 1 --focus "ordinary candidate")
  set +e
  out="$(run_real_controller "${real_args[@]}" --diff-file "$TMP/ordinary.diff" \
    --review-lane extraction --mode "$pass" --stage release "${extra[@]}" 2>&1)"
  rc=$?
  set -e
  assert_rc "$rc" 2 "ordinary candidate cannot use extraction $pass"
  assert_contains 'extraction lane requires controller-derived skill-extraction-workflow ownership' "$out" "candidate ownership is required"
done
[ ! -e "$TMP/codex-invoked" ] || fail "same-family Codex executable was invoked"

# ---------------------------------------------------------------------------
# The owner documents route non-wording work through this wrapper, with the
# runner's flags and exit contract.
# ---------------------------------------------------------------------------
python3 - "$ROOT" <<'PY'
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
ref = root / "skills/skill-extraction-workflow"
docs = {
    "SKILL": (ref / "SKILL.md").read_text(encoding="utf-8"),
    "quickstart": (ref / "references/extraction-quickstart.md").read_text(encoding="utf-8"),
    "dual-track": (ref / "references/dual-track-review-gate.md").read_text(encoding="utf-8"),
    "validation-and-landing": (ref / "references/validation-and-landing.md").read_text(encoding="utf-8"),
}
for label, text in docs.items():
    assert "scripts/extraction_review_gate.sh" in text, f"{label} does not route through the wrapper"
    for retired in ("validate_extraction_review_state.py", "review_ledger_binding.py",
                    "challenge_budget=1", "succession challenge"):
        assert retired not in text, f"{label} still points at the retired {retired}"
    # A non-wording caller is never told to hand the wrapper a packet-lane
    # input: in a paragraph that names the wrapper, such a flag may appear only
    # in a sentence about the wording-only lane or the controller.
    for paragraph in text.split("\n"):
        if "extraction_review_gate" not in paragraph:
            continue
        for sentence in re.split(r"(?<=[.;])\s", paragraph):
            for flag in ("--review-plan-file", "--diff-file", "--paths"):
                if flag in sentence:
                    assert re.search(r"wording-only|review_gate\.sh|controller", sentence), \
                        f"{label} hands the non-wording lane {flag}: {sentence[:200]}"
assert re.search(r"[Nn]on-wording.{0,240}scripts/extraction_review_gate\.sh",
                 docs["SKILL"], re.DOTALL), "SKILL does not scope the wrapper to non-wording work"
assert re.search(r"[Ww]ording-only.{0,500}(?:single|one)[- ](?:round|review|pass)",
                 docs["quickstart"], re.DOTALL), "quickstart lost the wording-only single-review exception"
assert "--challenge-budget" not in docs["quickstart"], "quickstart must not hand callers the budget flag"
dual = docs["dual-track"]
for pinned in ("post-review delta", "Every post-review delta gets a delta pass", "never left to a human reader"):
    assert pinned in dual, f"dual-track lost '{pinned}'"
for doc in ("dual-track", "quickstart", "validation-and-landing"):
    assert "review_diff.py" in docs[doc], f"{doc} does not name the runner the wrapper drives"
for doc in ("dual-track", "quickstart"):
    assert "CODE_REVIEW_CLIENT_ORDER" in docs[doc], f"{doc} does not say where the lane's client order comes from"
lane = dual.split("### The extraction review lane", 1)[1].split("\n### ", 1)[0]
assert "--autonomous-review-index" not in lane and "--review-chain-id" not in lane, \
    "the delta pass still detours through the generic controller"
assert "exit 1" in dual and "exit 2" in dual, "dual-track does not state the runner's exit contract"
assert "outside the worktree" in dual, "dual-track does not keep each pass's result out of the next pass's candidate"
entry = (root / "skills/code-review/SKILL.md").read_text(encoding="utf-8")
line = next(l for l in entry.splitlines() if "skill-extraction lane" in l)
assert "extraction_review_gate.sh" in line and "review_diff.py" in line, \
    "the code-review entry line does not send the extraction lane to its wrapper"
assert not re.search(r"skill-extraction lane[^.]*use `scripts/review_gate\.sh`", line), \
    "the code-review entry line still sends the extraction lane to the controller"
staged = (root / "skills/code-review/references/staged-review-contract.md").read_text(encoding="utf-8")
assert "The extraction-owned wrapper selects `--review-lane extraction`" not in staged, \
    "staged-review-contract still says the wrapper selects the controller's extraction lane"
runner_doc = (root / "skills/code-review/references/diff-first-runner.md").read_text(encoding="utf-8")
assert "extraction_review_gate.sh" in runner_doc, "diff-first-runner.md does not name the extraction caller"

# The sixth necessary review inherits task authority. A convergence checkpoint
# must not become a fresh permission request, or override an explicit user limit.
completion = (root / "skills/code-review/references/development-completion.md").read_text(encoding="utf-8")
entry_sentence = next(s for s in re.split(r"(?<=\.)\s", completion) if "invoke the review from this skill" in s)
assert "extraction_review_gate.sh" in entry_sentence and not re.search(
    r"review_gate\.sh` with the applicable risk tags for high-risk work and the skill-extraction lane", entry_sentence), \
    "development-completion still sends the extraction lane to the controller"
checkpoint = "#review-continuation-checkpoint"
assert checkpoint in dual, "extraction must use the canonical review continuation checkpoint"
assert "Unresolved P0/P1 or an unreviewed delta still blocks readiness" in dual, "extraction must keep unresolved findings and unreviewed changes pending"
assert "review continuation checkpoint" in docs["SKILL"], "entrypoint must route the continuation decision"
assert "review continuation checkpoint" in docs["quickstart"], "quickstart must route the continuation decision"
for label, text in {"completion": completion, **docs}.items():
    for retired in ("Renewed runs stop at five", "After five delta passes a still-open", "delta pass (at most five)", "delta only (at most five"):
        assert retired not in text, f"{label} restores a task-wide review permission ceiling"
for obligation in (
    "Five renewed runs trigger a progress checkpoint, not an authorization request",
    "Necessary in-scope review inherits the existing task authority",
    "explicit user stop, count, cost or time limit",
    "host permission denial",
    "change the method or gather different evidence",
    "tracked chain's own round ceiling",
    "never reset an unchanged candidate's chain merely to obtain zero findings",
    "A missing conclusive pass or unresolved P0/P1 remains pending",
):
    assert obligation in completion, f"review continuation lost '{obligation}'"
# Daily development: one review, then one challenge on the fixed candidate, then
# agent disposition with evidence; never a fresh full rerun of every changed candidate.
for obligation in (
    "Daily development spends two external passes per change",
    "then one challenge on the candidate with the review's fixes applied",
    "Any other change made after the challenge gets one delta pass",
    "whatever the severity of the finding it fixes",
    "objective high-risk change shapes",
    "That pass is the last call",
    "Deferral never clears a confirmed P0/P1",
    "within this budget neither is a stop or a request for a person",
    "these are advisory fields that no hook or CI check enforces",
    "skill text, agent instructions, prompts, runbooks and other operational recipes are not exempt",
    "run the review with `--challenge-budget 0` and the challenge with `--mode challenge --challenge-budget 1 --focus <surface>`",
    "fix it with a test that fails before and passes after",
    "A confirmed P0/P1 without such evidence is reported as blocking",
    "The budget is not a permission request; finish without asking",
    "testing-strategy/references/ci-fixtures-and-flake-control.md#local-evidence-selection",
):
    assert obligation in completion, f"daily review budget lost '{obligation}'"
assert "a fresh full run per [manual invocation]" not in completion, "completion restores the fresh full rerun of every changed candidate"
assert "only fixes findings below P0/P1" not in completion, "completion restores the P0/P1-only post-challenge delta"
wording_only = (root / "skills/code-review/references/wording-only-review.md").read_text(encoding="utf-8")
assert "--wording-only-proof-file" in wording_only
assert "--challenge-budget 0" in wording_only
PY

echo "test_extraction_review_gate: ok"
