#!/usr/bin/env bash
# Fast regression contract for test_review_gate.sh fixture reuse and helper parity.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
TARGET="$DIR/test_review_gate.sh"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/review-gate-fixture-reuse.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

fails=0
check() {
  if eval "$2"; then
    printf 'ok   - %s\n' "$1"
  else
    printf 'FAIL - %s\n' "$1" >&2
    fails=$((fails + 1))
  fi
}

# 1. Shared Git template cloning: test_review_gate.sh initializes at most 1 template repo
# and clones .git via init_git_from_template instead of running 6 separate git init setups.
git_init_count="$(grep -cE '(^|[^#])git( -C [^ ]+)? init\b|git\("init"|"\binit", "-q"' "$TARGET" || true)"
check "test_review_gate.sh defines init_git_from_template and runs git init at most once (got $git_init_count)" \
  'grep -q "^init_git_from_template()" "$TARGET" && [ "$git_init_count" -le 1 ]'

# 2. Extract helpers and verify batched wording-proof generation writes valid proof JSONs from heredoc stdin.
wording_calls="$(grep -c '^write_wording_proof ' "$TARGET" || true)"
python3 - "$TARGET" "$WORK/helpers.sh" <<'PY'
from pathlib import Path
import re
import sys

src = Path(sys.argv[1]).read_text(encoding="utf-8")
out = []
for fn in (
    "prune_dead_pgid_records",
    "review_owned_pgids",
    "reset_case",
    "json_fields",
    "json_lacks",
    "write_wording_proof_batch",
):
    m = re.search(rf"(?ms)^{fn}\(\)\s*\{{.*?^\}}", src)
    assert m, f"missing function {fn}"
    out.append(m.group(0))
Path(sys.argv[2]).write_text("\n\n".join(out) + "\n", encoding="utf-8")
PY

mkdir -p "$WORK/shim-bin" "$WORK/state/pgids" "$WORK/state/audit"
SHIM_LOG="$WORK/shim.log"
cat >"$WORK/shim-bin/find" <<'SH'
#!/bin/sh
printf 'find\n' >> "$SHIM_LOG"
exit 99
SH
cat >"$WORK/shim-bin/python3" <<'SH'
#!/bin/sh
printf 'python3\n' >> "$SHIM_LOG"
exit 98
SH
cat >"$WORK/shim-bin/awk" <<'SH'
#!/bin/sh
printf 'awk\n' >> "$SHIM_LOG"
exit 97
SH
chmod +x "$WORK/shim-bin/find" "$WORK/shim-bin/python3" "$WORK/shim-bin/awk"

WORK_REAL="$WORK"
# shellcheck disable=SC1090
. "$WORK/helpers.sh"

printf 'diff --git a/skills/code-review/references/p.md b/skills/code-review/references/p.md\n' >"$WORK/sample-punc.patch"
printf 'diff --git a/skills/code-review/references/t.md b/skills/code-review/references/t.md\n' >"$WORK/sample-tok.patch"
expected_punc_sha="$(shasum -a 256 "$WORK/sample-punc.patch" | awk '{print $1}')"
expected_tok_sha="$(shasum -a 256 "$WORK/sample-tok.patch" | awk '{print $1}')"
batch_rc=0
write_wording_proof_batch <<'SPECS' || batch_rc=$?
sample-punc.patch|sample-punc-proof.json|markdown-punctuation-only
sample-tok.patch|sample-tok-proof.json|markdown-token-replacement|teh|the|1
SPECS
check "test_review_gate.sh batches wording-proof generation and writes valid proof JSONs from heredoc (standalone calls=$wording_calls)" \
  '[ "$wording_calls" -eq 0 ] && [ "$batch_rc" -eq 0 ] && [ -f "$WORK/sample-punc-proof.json" ] && [ -f "$WORK/sample-tok-proof.json" ] && json_fields "$(cat "$WORK/sample-punc-proof.json")" schema_version=1 candidate_sha256="$expected_punc_sha" check.kind=markdown-punctuation-only && json_fields "$(cat "$WORK/sample-tok-proof.json")" schema_version=1 candidate_sha256="$expected_tok_sha" check.kind=markdown-token-replacement check.old_token=teh check.new_token=the check.expected_count=1'

# 3. reset_case removes state files without spawning external `find`, while preserving pgids/ and audit/.
printf 'stale\n' >"$WORK/state/client_sequence"
ln -s "$WORK/missing-target" "$WORK/state/dangling_link"
printf 'keep-audit\n' >"$WORK/state/audit/escaped_pid"

: >"$SHIM_LOG"
reset_ok=0
if (
  export SHIM_LOG
  PATH="$WORK/shim-bin:$PATH"
  reset_case passed quota unavailable codex_ok
); then
  [ ! -s "$SHIM_LOG" ] && reset_ok=1
fi
check "reset_case clears state files/symlinks with 0 external find spawns and preserves pgids/ + audit/" \
  '[ "$reset_ok" -eq 1 ] && [ ! -e "$WORK/state/client_sequence" ] && [ ! -L "$WORK/state/dangling_link" ] && [ -d "$WORK/state/pgids" ] && [ -f "$WORK/state/audit/escaped_pid" ] && [ "$(cat "$WORK/state/claude_behavior")" = "passed" ] && [ "$(cat "$WORK/state/kimi_behavior")" = "quota" ] && [ "$(cat "$WORK/state/codex_behavior")" = "codex_ok" ]'

# 3b. prune_dead_pgid_records drops a dead group's record only from a successful process
# snapshot; a failed snapshot keeps every record so live groups survive to abort cleanup.
# The failing shim still prints a partial, non-matching list, so only the pipeline status
# (not the empty-snapshot guard) can keep the record; the empty shim succeeds with no rows.
mkdir -p "$WORK/ps-fail" "$WORK/ps-empty"
cat >"$WORK/ps-fail/ps" <<'SH'
#!/bin/sh
case "$*" in *pgid=*) printf '1\n' ;; esac
exit 1
SH
cat >"$WORK/ps-empty/ps" <<'SH'
#!/bin/sh
exit 0
SH
chmod +x "$WORK/ps-fail/ps" "$WORK/ps-empty/ps"
dead_pgid=2147480000
printf 'recorded\n' >"$WORK/state/pgids/$dead_pgid"
( PATH="$WORK/ps-fail:$PATH"; prune_dead_pgid_records )
kept_on_failed_snapshot=0
[ -f "$WORK/state/pgids/$dead_pgid" ] && kept_on_failed_snapshot=1
( PATH="$WORK/ps-empty:$PATH"; prune_dead_pgid_records )
kept_on_empty_snapshot=0
[ -f "$WORK/state/pgids/$dead_pgid" ] && kept_on_empty_snapshot=1
prune_dead_pgid_records
check "prune_dead_pgid_records keeps records on failed or empty ps snapshots and drops a dead group on a good one" \
  '[ "$kept_on_failed_snapshot" -eq 1 ] && [ "$kept_on_empty_snapshot" -eq 1 ] && [ ! -e "$WORK/state/pgids/$dead_pgid" ]'

# 4. json_fields and json_lacks run via jq without python3 and preserve exact Python semantics.
sample_json='{"status":"passed","count":2,"flag":true,"empty_flag":false,"nothing":null,"focus":"Requester: a=b=c","items":[{"name":"code-review"},{"name":"testing-strategy"}]}'
: >"$SHIM_LOG"
jf_ok=0
if (
  export SHIM_LOG
  PATH="$WORK/shim-bin:$PATH"
  json_fields "$sample_json" \
    status=passed \
    status=PASSED \
    count=2 \
    flag=true \
    flag=True \
    empty_flag=false \
    nothing=None \
    nothing=none \
    "focus=Requester: a=b=c" \
    items.0.name=code-review \
    items.1.name=testing-strategy &&
    ! json_fields "$sample_json" status=findings &&
    ! json_fields "$sample_json" missing_key=None &&
    ! json_fields "$sample_json" items.9.name=code-review &&
    json_lacks "$sample_json" absent_field &&
    ! json_lacks "$sample_json" nothing &&
    ! json_lacks "$sample_json" empty_flag &&
    ! json_fields "$(printf '{"status":"findings"}\n{"status":"passed"}')" status=passed &&
    ! json_lacks "$(printf '{"absent_field":1}\n{"other":1}')" absent_field &&
    json_fields '{"status":"passed"}' status=passed &&
    ! json_fields "$(printf '{"status":"passed"}\n{"status":"findings"}')" status=passed &&
    json_lacks '{"other":1}' absent_field &&
    ! json_lacks "$(printf '{"other":1}\n{"absent_field":1}')" absent_field &&
    ! json_fields '' status=passed &&
    ! json_lacks '' absent_field
); then
  [ ! -s "$SHIM_LOG" ] && jf_ok=1
fi
check "json_fields and json_lacks preserve exact type/null/has() parity with 0 python3 spawns" \
  '[ "$jf_ok" -eq 1 ]'

# 5. Stub wrappers avoid python3/awk forks across quota, passed, placeholder_coverage, missing_wording_boundary, extra_coverage.
python3 - "$TARGET" "$WORK/claude_stub.sh" "$WORK/candidate_stub.sh" <<'PY'
from pathlib import Path
import re
import sys

src = Path(sys.argv[1]).read_text(encoding="utf-8")
m1 = re.search(r"(?ms)<<'CLAUDE_STUB'\n(.*?)\nCLAUDE_STUB", src)
m2 = re.search(r"(?ms)<<'CLIENT_STUB'\n(.*?)\nCLIENT_STUB", src)
assert m1 and m2, "missing stub heredocs"
Path(sys.argv[2]).write_text(m1.group(1) + "\n", encoding="utf-8")
Path(sys.argv[3]).write_text(m2.group(1) + "\n", encoding="utf-8")
PY
chmod +x "$WORK/claude_stub.sh" "$WORK/candidate_stub.sh"
cp "$WORK/candidate_stub.sh" "$WORK/kimi_review.sh"
chmod +x "$WORK/kimi_review.sh"

printf 'diff --git a/a b/a\n' >"$WORK/stub.diff"
printf '{"required_concerns":[{"id":"correctness"},{"id":"wording_only_boundary"}]}\n' >"$WORK/stub.profile"

: >"$SHIM_LOG"
stub_ok=0
if (
  export REVIEW_GATE_TEST_STATE="$WORK/state" SHIM_LOG
  PATH="$WORK/shim-bin:$PATH"
  printf 'quota' >"$WORK/state/claude_behavior"
  printf 'quota' >"$WORK/state/kimi_behavior"
  rc1=0
  out1="$("$WORK/claude_stub.sh" review --diff-file "$WORK/stub.diff" --review-profile-file "$WORK/stub.profile")" || rc1=$?
  rc2=0
  out2="$("$WORK/kimi_review.sh" --mode review --diff-file "$WORK/stub.diff" --review-profile-file "$WORK/stub.profile")" || rc2=$?
  [ "$rc1" -eq 2 ] && [ "$rc2" -eq 2 ] &&
    json_fields "$out1" status=inconclusive reason_code=quota &&
    json_fields "$out2" reviewer=kimi status=inconclusive reason_code=quota &&
    printf 'passed' >"$WORK/state/claude_behavior" &&
    out3="$("$WORK/claude_stub.sh" review --diff-file "$WORK/stub.diff" --review-profile-file "$WORK/stub.profile")" &&
    json_fields "$out3" concern_results.0.concern=correctness concern_results.1.concern=wording_only_boundary &&
    printf 'missing_wording_boundary' >"$WORK/state/claude_behavior" &&
    out4="$("$WORK/claude_stub.sh" review --diff-file "$WORK/stub.diff" --review-profile-file "$WORK/stub.profile")" &&
    [ "$(jq '.concern_results | length' <<<"$out4")" -eq 1 ] &&
    printf 'extra_coverage' >"$WORK/state/claude_behavior" &&
    out5="$("$WORK/claude_stub.sh" review --diff-file "$WORK/stub.diff" --review-profile-file "$WORK/stub.profile")" &&
    json_fields "$out5" concern_results.2.concern=invented &&
    printf 'passed' >"$WORK/state/kimi_behavior" &&
    out6="$("$WORK/kimi_review.sh" --mode review --diff-file "$WORK/stub.diff" --review-profile-file "$WORK/stub.profile")" &&
    json_fields "$out6" reviewer=kimi status=passed concern_results.0.concern=correctness
); then
  [ ! -s "$SHIM_LOG" ] && stub_ok=1
fi
check "claude and candidate stubs run with 0 python3/awk spawns across verdict and non-verdict behaviors" \
  '[ "$stub_ok" -eq 1 ]'

[ "$fails" -eq 0 ]
