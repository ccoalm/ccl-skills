#!/usr/bin/env bash
# Regression for check_review_evidence_present.py: a pull request that changes
# skills/ or hooks/ must carry at least one conclusive review result; everything
# else passes untouched. Own throwaway git repo.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
GATE="$SCRIPT_DIR/check_review_evidence_present.py"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/review-evidence.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

pass=0
fail() { echo "FAIL: $*" >&2; exit 1; }
ok() { pass=$((pass + 1)); echo "ok   - $1"; }

REPO="$TMP/repo"
git init -q "$REPO"
git -C "$REPO" config user.email test@example.invalid
git -C "$REPO" config user.name "Test User"
mkdir -p "$REPO/skills/demo" "$REPO/docs"
printf -- '---\nname: demo\ndescription: demo skill\n---\n\n# demo\n\nKeep the rule, always.\n' > "$REPO/skills/demo/SKILL.md"
echo "# doc" > "$REPO/docs/a.md"
git -C "$REPO" add -A && git -C "$REPO" commit -qm base
BASE="$(git -C "$REPO" rev-parse HEAD)"

result() { # result <path> <mode> <status>
  mkdir -p "$(dirname "$REPO/$1")"
  printf '{"schema_version":3,"mode":"%s","status":"%s","selected_client":"codex"}\n' \
    "$2" "$3" > "$REPO/$1"
}

# case <label> <expected rc> <expected token> <setup...>: reset to base, apply setup, commit, run.
run_case() {
  local label="$1" want_rc="$2" want="$3"; shift 3
  git -C "$REPO" checkout -q --detach "$BASE"
  git -C "$REPO" clean -qfdx
  "$@"
  git -C "$REPO" add -A
  git -C "$REPO" commit -qm case --allow-empty
  set +e
  out="$(python3 "$GATE" --repo-root "$REPO" --base "$BASE" 2>&1)"
  rc=$?
  set -e
  [ "$rc" = "$want_rc" ] || fail "$label: expected rc=$want_rc got rc=$rc: $out"
  case "$out" in *"$want"*) : ;; *) fail "$label: expected '$want': $out" ;; esac
  ok "$label"
}

docs_only() { echo "more" >> "$REPO/docs/a.md"; }
skill_change() { echo "rule" >> "$REPO/skills/demo/SKILL.md"; }
hook_change() { mkdir -p "$REPO/hooks"; echo "#!/bin/sh" > "$REPO/hooks/h.sh"; }
both_passes() { result specs/r1/evidence/round1-review.json review findings; result specs/r1/evidence/round2-challenge.json challenge passed; }

run_case "no skills or hooks change needs nothing" 0 review_evidence_not_required docs_only
run_case "skill change with no evidence is refused" 1 "no conclusive review result" skill_change
run_case "hook change with no evidence is refused" 1 review_evidence_missing hook_change
run_case "review plus challenge passes" 0 "review_evidence_present_ok: 1 review, 1 challenge" \
  bash -c "$(declare -f result skill_change both_passes); REPO='$REPO'; skill_change; both_passes"
run_case "a file replaced by a symlink still needs evidence" 1 review_evidence_missing \
  bash -c "rm '$REPO/skills/demo/SKILL.md'; ln -s ../../docs/a.md '$REPO/skills/demo/SKILL.md'"
run_case "a review alone is enough for the gate" 0 "review_evidence_present_ok: 1 review, 0 challenge" \
  bash -c "$(declare -f result skill_change); REPO='$REPO'; skill_change; result specs/r1/evidence/round1-review.json review passed"
run_case "a challenge alone does not satisfy the gate" 1 review_evidence_missing \
  bash -c "$(declare -f result skill_change); REPO='$REPO'; skill_change; result specs/r1/evidence/round2-challenge.json challenge passed"
run_case "an inconclusive result does not count" 1 review_evidence_missing \
  bash -c "$(declare -f result skill_change); REPO='$REPO'; skill_change; result specs/r1/evidence/round1-review.json review inconclusive"
run_case "a result outside an evidence directory does not count" 1 review_evidence_missing \
  bash -c "$(declare -f result skill_change); REPO='$REPO'; skill_change; result specs/r1/round1-review.json review passed; result specs/r1/round2-challenge.json challenge passed"
run_case "malformed JSON does not count" 1 review_evidence_missing \
  bash -c "mkdir -p '$REPO/specs/r1/evidence'; echo 'not json' > '$REPO/specs/r1/evidence/round1-review.json'; echo rule >> '$REPO/skills/demo/SKILL.md'"

set +e
out="$(python3 "$GATE" --repo-root "$REPO" --base does-not-exist 2>&1)"
rc=$?
set -e
[ "$rc" = 2 ] || fail "an unresolvable base must be unevaluated (rc=2), got rc=$rc"
case "$out" in *review_evidence_unevaluated*) : ;; *) fail "unresolvable base reason: $out" ;; esac
ok "an unresolvable base is unevaluated, never a pass"

# T1a: hostile ambient GIT_DIR/GIT_WORK_TREE pointing at a clean decoy clone at $BASE
# must NOT let an unreviewed skills/ change pass as review_evidence_not_required (rc=0).
DECOY="$TMP/decoy"
git clone -q "$REPO" "$DECOY"
git -C "$DECOY" checkout -q --detach "$BASE"

git -C "$REPO" checkout -q --detach "$BASE"
git -C "$REPO" clean -qfdx
skill_change
git -C "$REPO" add -A && git -C "$REPO" commit -qm unreviewed-skill
set +e
out="$(GIT_DIR="$DECOY/.git" GIT_WORK_TREE="$DECOY" python3 "$GATE" --repo-root "$REPO" --base "$BASE" 2>&1)"
rc=$?
set -e
[ "$rc" = 1 ] || fail "poisoned GIT_DIR must still refuse unreviewed skill change (rc=1), got rc=$rc: $out"
case "$out" in *review_evidence_missing*) : ;; *) fail "poisoned GIT_DIR reason: $out" ;; esac
ok "ambient GIT_DIR/GIT_WORK_TREE cannot bypass review evidence check"

# T1b: flag-shaped --base must be rejected as unevaluated (rc=2) via --end-of-options,
# never interpreted as a git diff option.
set +e
out="$(python3 "$GATE" --repo-root "$REPO" --base=--numstat 2>&1)"
rc=$?
set -e
[ "$rc" = 2 ] || fail "flag-shaped --base=--numstat must be unevaluated (rc=2), got rc=$rc: $out"
case "$out" in *review_evidence_unevaluated*) : ;; *) fail "flag-shaped --base reason: $out" ;; esac
ok "flag-shaped --base is rejected via --end-of-options"

# T1c: a symlinked evidence JSON (file symlink or parent directory symlink) must NOT count
# as a conclusive review result.
OUTSIDE_JSON="$TMP/outside-review.json"
printf '{"schema_version":3,"mode":"review","status":"passed","selected_client":"codex"}\n' > "$OUTSIDE_JSON"
run_case "a symlinked review evidence JSON does not count" 1 review_evidence_missing \
  bash -c "mkdir -p '$REPO/specs/r1/evidence'; ln -s '$OUTSIDE_JSON' '$REPO/specs/r1/evidence/round1-review.json'; echo rule >> '$REPO/skills/demo/SKILL.md'"

OUTSIDE_DIR="$TMP/outside-evidence-dir"
mkdir -p "$OUTSIDE_DIR"
cp "$OUTSIDE_JSON" "$OUTSIDE_DIR/round1-review.json"
run_case "a symlinked evidence directory does not count" 1 review_evidence_missing \
  bash -c "mkdir -p '$REPO/specs/r1'; ln -s '$OUTSIDE_DIR' '$REPO/specs/r1/evidence'; echo rule >> '$REPO/skills/demo/SKILL.md'"

# A committed evidence directory replaced in the working tree by a symlink to an
# outside directory: git still lists the committed receipt path, so only the
# ancestor walk stops the outside receipt from being read.
git -C "$REPO" checkout -q --detach "$BASE"
git -C "$REPO" clean -qfdx
skill_change
mkdir -p "$REPO/specs/r1/evidence"
printf '{"schema_version":3,"mode":"review","status":"inconclusive","selected_client":"codex"}\n' \
  > "$REPO/specs/r1/evidence/round1-review.json"
git -C "$REPO" add -A && git -C "$REPO" commit -qm committed-evidence-dir
rm -rf "$REPO/specs/r1/evidence"
ln -s "$OUTSIDE_DIR" "$REPO/specs/r1/evidence"
set +e
out="$(python3 "$GATE" --repo-root "$REPO" --base "$BASE" 2>&1)"
rc=$?
set -e
[ "$rc" = 1 ] || fail "a working-tree symlinked ancestor must not count (rc=1), got rc=$rc: $out"
case "$out" in *review_evidence_missing*) : ;; *) fail "symlinked ancestor reason: $out" ;; esac
ok "a working-tree symlinked evidence ancestor does not count"
rm -f "$REPO/specs/r1/evidence"

# A committed receipt replaced in the working tree by a FIFO with no writer is
# rejected without blocking.
git -C "$REPO" checkout -q --detach "$BASE"
git -C "$REPO" clean -qfdx
skill_change
result specs/r1/evidence/round1-review.json review passed
git -C "$REPO" add -A && git -C "$REPO" commit -qm committed-receipt
rm -f "$REPO/specs/r1/evidence/round1-review.json"
mkfifo "$REPO/specs/r1/evidence/round1-review.json"
set +e
out="$(timeout 20 python3 "$GATE" --repo-root "$REPO" --base "$BASE" 2>&1)"
rc=$?
set -e
[ "$rc" = 1 ] || fail "a FIFO receipt must be refused without blocking (rc=1), got rc=$rc: $out"
case "$out" in *review_evidence_missing*) : ;; *) fail "FIFO receipt reason: $out" ;; esac
ok "a FIFO receipt is refused without blocking"
rm -f "$REPO/specs/r1/evidence/round1-review.json"

# A conclusive receipt padded past MAX_EVIDENCE_BYTES (2,000,000) with trailing
# whitespace is still valid JSON, so only the size bound keeps it from counting;
# the same receipt without padding does count (cases above).
oversized() {
  mkdir -p "$REPO/specs/r1/evidence"
  python3 -c 'import sys; open(sys.argv[1],"w").write("{\"schema_version\":3,\"mode\":\"review\",\"status\":\"passed\",\"selected_client\":\"codex\"}" + " " * 2000001)' \
    "$REPO/specs/r1/evidence/round1-review.json"
  echo rule >> "$REPO/skills/demo/SKILL.md"
}
run_case "an oversized review receipt does not count" 1 review_evidence_missing oversized

# A diff-first result counts only from the local host: one from an Orca worker,
# or one recorded before the host field existed, cannot show the reviewer read
# the change. Any result marked as Orca-hosted does not count either.
hosted() { # hosted <extra JSON fields>
  mkdir -p "$REPO/specs/r1/evidence"
  printf '{"schema_version":3,"mode":"review","status":"passed","selected_client":"codex"%s}\n' "$1" \
    > "$REPO/specs/r1/evidence/round1-review.json"
  echo rule >> "$REPO/skills/demo/SKILL.md"
}
run_case "a local diff-first result counts" 0 "review_evidence_present_ok: 1 review" \
  hosted ',"runner":"review_diff","host":"local"'
run_case "an Orca diff-first result does not count" 1 review_evidence_missing \
  hosted ',"runner":"review_diff","host":"orca"'
run_case "a diff-first result without a host does not count" 1 review_evidence_missing \
  hosted ',"runner":"review_diff"'
run_case "an Orca-hosted result without a runner does not count" 1 review_evidence_missing \
  hosted ',"host":"orca"'

# CI passes the target's tip as the base. When the branch lags behind it, changes that landed on the
# target meanwhile are not this pull request's, and evidence there does not cover its own changes.
behind() { # behind <label> <expected rc> <expected token> <branch setup>
  git -C "$REPO" checkout -q --detach "$BASE"
  git -C "$REPO" clean -qfdx
  hook_change; both_passes
  git -C "$REPO" add -A; git -C "$REPO" commit -qm landed
  tip="$(git -C "$REPO" rev-parse HEAD)"
  git -C "$REPO" checkout -q --detach "$BASE"
  "$4"
  git -C "$REPO" add -A; git -C "$REPO" commit -qm branch
  set +e; out="$(python3 "$GATE" --repo-root "$REPO" --base "$tip" 2>&1)"; rc=$?; set -e
  [ "$rc" = "$2" ] || fail "$1: expected rc=$2 got rc=$rc: $out"
  case "$out" in *"$3"*) : ;; *) fail "$1: expected '$3': $out" ;; esac
  ok "$1"
}
behind "a lagging docs branch is not charged for the target's hook change" 0 review_evidence_not_required docs_only
behind "a lagging branch still owes evidence for its own skill change" 1 "changes 1 path(s)" skill_change

# After the branch and the target merged each other there are two merge bases, and git diffs from the
# newer one. Here that is the branch's own commit, so the target's evidence shows up as changed too;
# it is identical on the target and must not count for the branch's own hook change.
git -C "$REPO" checkout -q --detach "$BASE"
git -C "$REPO" clean -qfdx
both_passes; git -C "$REPO" add -A; git -C "$REPO" commit -qm landed
landed="$(git -C "$REPO" rev-parse HEAD)"
git -C "$REPO" checkout -q --detach "$BASE"
docs_only; git -C "$REPO" add -A
GIT_COMMITTER_DATE="2037-01-01T00:00:00Z" git -C "$REPO" commit -qm branch
own="$(git -C "$REPO" rev-parse HEAD)"
git -C "$REPO" merge -q --no-edit "$landed"
hook_change; git -C "$REPO" add -A; git -C "$REPO" commit -qm "own hook change"
head="$(git -C "$REPO" rev-parse HEAD)"
git -C "$REPO" checkout -q --detach "$landed"
git -C "$REPO" merge -q --no-edit "$own"
tip="$(git -C "$REPO" rev-parse HEAD)"
git -C "$REPO" checkout -q --detach "$head"
[ "$(git -C "$REPO" merge-base --all "$tip" HEAD | wc -l)" -eq 2 ] || fail "fixture: expected two merge bases"
[ "$(git -C "$REPO" merge-base "$tip" HEAD)" = "$own" ] || fail "fixture: git did not pick the branch's commit"
set +e; out="$(python3 "$GATE" --repo-root "$REPO" --base "$tip" 2>&1)"; rc=$?; set -e
[ "$rc" = 1 ] || fail "two merge bases: expected rc=1 got rc=$rc: $out"
ok "the target's evidence does not cover the branch's own change when there are two merge bases"

[ "$pass" = 25 ] || fail "expected 25 assertions, saw $pass"
echo "test_check_review_evidence_present_ok ($pass assertions)"
