#!/usr/bin/env bash
# Regression for check_evidence_claims.py: lines added to Markdown under a
# round's evidence directory must not close a step as unable to run without an
# attempt record, and must not cite identifiers, repository scripts or script
# flags that exist at neither the merge base nor the working tree. Own
# throwaway git repo; never executes text from the records.
#
# Names the gate must reject are assembled at runtime ("NAME_${X}PART" with an
# empty X), so this file never contains them whole and cannot vouch for them
# in the real repository's index.
set -euo pipefail

# Fixture git commands must never be routed into the caller's repository.
while IFS='=' read -r name _; do
  case "$name" in
    GIT_DIR|GIT_WORK_TREE|GIT_IMPLICIT_WORK_TREE|GIT_INDEX_FILE|GIT_COMMON_DIR|GIT_NAMESPACE|\
GIT_OBJECT_DIRECTORY|GIT_ALTERNATE_OBJECT_DIRECTORIES|GIT_CEILING_DIRECTORIES|GIT_CONFIG|\
GIT_CONFIG_GLOBAL|GIT_CONFIG_SYSTEM|GIT_CONFIG_NOSYSTEM|GIT_CONFIG_PARAMETERS|GIT_CONFIG_COUNT|\
GIT_CONFIG_KEY_*|GIT_CONFIG_VALUE_*|GIT_TEMPLATE_DIR|GIT_PREFIX)
      unset "$name" ;;
  esac
done < <(env)

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
GATE="${EVIDENCE_CLAIMS_GATE:-$SCRIPT_DIR/check_evidence_claims.py}"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/evidence-claims.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT
X=""

pass=0
fail() { echo "FAIL: $*" >&2; exit 1; }
ok() { pass=$((pass + 1)); echo "ok   - $1"; }

REPO="$TMP/repo"
git init -q "$REPO"
git -C "$REPO" config user.email test@example.invalid
git -C "$REPO" config user.name "Test User"
mkdir -p "$REPO/skills/demo/scripts" "$REPO/specs/r1/evidence" "$REPO/lib" "$REPO/scripts"
echo "#!/bin/sh" > "$REPO/scripts/other.sh"
cat > "$REPO/skills/demo/scripts/tool.py" <<'PY'
import argparse
REAL_LIMIT = 3
parser = argparse.ArgumentParser()
parser.add_argument("--known")
PY
cat > "$REPO/skills/demo/scripts/helper.sh" <<'SH'
#!/bin/sh
# accepts --sibling-flag
SH
cat > "$REPO/skills/demo/scripts/legacy.py" <<'PY'
# accepts --retired-flag
PY
cat > "$REPO/lib/runner.rb" <<'RB'
out, status = Open3.capture2e("git", "status")
env = Scrubber.clean_env
RB
printf '# r1\n\n| `OLD_LABEL_ONLY` | pre-existing |\nThe old step was unrunnable here.\nSee `GHOST_%sCONST`.\n' "$X" \
  > "$REPO/specs/r1/evidence/validation.md"
printf '# old\n\nThe step was unrunnable here.\n' > "$REPO/specs/r1/notes.md"
printf 'one\xe2\x80\xa8two\nthree\n' > "$REPO/specs/r1/evidence/sep.md"
git -C "$REPO" add -A && git -C "$REPO" commit -qm base
BASE="$(git -C "$REPO" rev-parse HEAD)"
# The working tree drops the flag the base script accepted.
printf '# rewritten\n' > "$REPO/skills/demo/scripts/legacy.py"
git -C "$REPO" commit -qam "drop retired flag"
TIP="$(git -C "$REPO" rev-parse HEAD)"

EV="specs/r1/evidence/validation.md"

# run_case <label> <expected rc> <expected token> <unexpected token or -> <setup...>
run_case() {
  local label="$1" want_rc="$2" want="$3" unwanted="$4"; shift 4
  # EVIDENCE_CLAIMS_ONLY=<label> runs one case (used to show a case RED on its own).
  if [ -n "${EVIDENCE_CLAIMS_ONLY:-}" ] && [ "$label" != "$EVIDENCE_CLAIMS_ONLY" ]; then return 0; fi
  git -C "$REPO" checkout -q -f --detach "$TIP"
  git -C "$REPO" clean -qfdx
  "$@"
  set +e
  out="$(python3 "$GATE" --repo "$REPO" --base "$BASE" 2>&1)"
  rc=$?
  set -e
  [ "$rc" = "$want_rc" ] || fail "$label: expected rc=$want_rc got rc=$rc: $out"
  case "$out" in *"$want"*) : ;; *) fail "$label: expected '$want': $out" ;; esac
  if [ "$unwanted" != "-" ]; then
    case "$out" in *"$unwanted"*) fail "$label: unexpected '$unwanted': $out" ;; esac
  fi
  ok "$label"
}

add() { printf '%s\n' "$1" >> "$REPO/$EV"; }

run_case "no added evidence lines" 0 "evidence_claims_ok (0 lines checked)" - true
run_case "pre-existing unrunnable line and unknown constant never fire" 0 evidence_claims_ok - \
  add "Unrelated added prose."
run_case "real identifiers, script and flag resolve" 0 evidence_claims_ok - \
  add 'Ran `python3 skills/demo/scripts/tool.py --known x`; `REAL_LIMIT` and `Open3.capture2e` and `Scrubber.clean_env()` hold.'
run_case "unknown SCREAMING_SNAKE identifier is refused" 1 "evidence_identifier_unresolved: $EV:6: \`SAFE_ENV_TA${X}BLE\`" - \
  add "RED was fixed by \`SAFE_ENV_TA${X}BLE\`."
run_case "unknown method on a real receiver is refused" 1 "\`Scrubber.scrub_a${X}ll\`" - \
  add "Mutant drops \`Scrubber.scrub_a${X}ll\`."
run_case "dotted identifier must match a whole token, not a prefix" 1 "\`Open3.captu${X}re2\`" - \
  add "It inherited the environment through \`Open3.captu${X}re2\`."
run_case "legend label in the same file resolves" 0 evidence_claims_ok - \
  add 'Legend: `ROW_LABEL`=the first table. Then `ROW_LABEL` again.'
run_case "a table keyed by a missing identifier is refused" 1 "\`M_GHOST_K${X}EY\`" - \
  add "| \`M_GHOST_K${X}EY\` | applied |"
run_case "an added line that starts with ++ is content, not a diff header" 1 "\`PLUS_GHO${X}ST\`" - \
  add "++ counter uses \`PLUS_GHO${X}ST\`."
receipt_vouches() {
  printf '{"note": "RECEIPT_ONLY_%sNAME"}\n' "$X" > "$REPO/specs/r1/evidence/r-review.json"
  add "Uses \`RECEIPT_ONLY_NA${X}ME\`."
}
run_case "a review receipt under specs cannot vouch for an identifier" 1 "\`RECEIPT_ONLY_NA${X}ME\`" - receipt_vouches
captured_output() {
  printf '{"stdout": "SENTINEL_FOXTROT"}\n' > "$REPO/specs/r1/evidence/run-output.json"
  add 'The run printed `SENTINEL_FOXTROT`.'
}
run_case "captured run output under specs vouches for a quoted value" 0 evidence_claims_ok - captured_output
unicode_path() {
  printf 'Uses `UNICODE_PATH_%sGHOST`.\n' "$X" > "$REPO/specs/r1/evidence/交接.md"
  git -C "$REPO" add -A
}
run_case "a non-ASCII evidence file name is checked" 1 "evidence_identifier_unresolved" - unicode_path
no_diff_attribute() {
  printf '*.md -diff\n' > "$REPO/.gitattributes"
  add "Uses \`NODIFF_GH${X}OST\`."
}
run_case "a -diff attribute does not hide added lines" 1 "\`NODIFF_GH${X}OST\`" - no_diff_attribute
run_case "external marker exempts a third-party identifier" 0 evidence_claims_ok - \
  add 'The host reads `VENDOR_PLUGIN_DIRS` (external).'
run_case "absent marker lets a retrospective quote a missing identifier" 0 evidence_claims_ok - \
  add "The handoff cited \`GHOST_TA${X}BLE\` (absent)."
run_case "unrunnable without an attempt is refused" 1 "evidence_unavailable_without_attempt: $EV:6" - \
  add 'The review step is unrunnable inside the sandbox.'
run_case "Chinese unavailability phrase without an attempt is refused" 1 evidence_unavailable_without_attempt - \
  add '评审在沙箱里跑不了，留给主机执行。'
run_case "unavailability with an attempt record passes" 0 evidence_claims_ok - \
  add 'The review step is unrunnable here; attempted: `python3 skills/demo/scripts/tool.py --known x` -> rc=1 (network denied); next: run on the credentialed host.'
run_case "attempt record without rc does not count" 1 evidence_unavailable_without_attempt - \
  add 'The review step is unrunnable here; attempted: `python3 skills/demo/scripts/tool.py --known x` (it failed).'
run_case "an rc that is not a number does not count" 1 evidence_unavailable_without_attempt - \
  add 'The review step is unrunnable here; attempted: `npm test` -> rc=1x.'
run_case "an rc inside a code span does not count" 1 evidence_unavailable_without_attempt - \
  add 'The review step is unrunnable here; attempted: `npm test` then `rc=1`.'
attempt_across_lines() {
  add ''
  add 'The npm checks were unavailable in the sandbox.'
  add 'attempted: `npm test`'
  add '-> rc=1 ENOTFOUND registry'
}
run_case "attempt fields on separate lines of one paragraph count" 0 evidence_claims_ok - attempt_across_lines
attempt_other_row() {
  add '| npm | could not run in the sandbox |'
  add '| other | attempted: `npm test` -> rc=1 |'
}
run_case "attempt in another table row does not count" 1 evidence_unavailable_without_attempt - attempt_other_row
run_case "conditional clause describing behavior does not fire" 0 evidence_claims_ok - \
  add 'When the guard cannot run, every command is blocked; a guard that cannot run denies.'
run_case "phrases inside code spans do not fire" 0 evidence_claims_ok - \
  add 'Output: `review lane is unavailable` from the stub, as designed.'
quoted_continuation() {
  add 'Error text: `candidate'
  add 'branch name is unavailable`, an effect of the checkout.'
}
run_case "an interior line of a multi-line code span does not fire" 0 evidence_claims_ok - quoted_continuation
claim_before_span() {
  add 'The review step is unrunnable here: `see'
  add 'the log`.'
}
run_case "a claim before an opening multi-line span still fires" 1 evidence_unavailable_without_attempt - claim_before_span
fenced_block() {
  add '```text'
  add "network unavailable; FENCED_GH${X}OST"
  add 'the step was unrunnable'
  add '```'
}
run_case "fenced blocks are not prose or citations" 0 evidence_claims_ok - fenced_block
run_case "missing repository script is refused" 1 "evidence_script_unresolved: $EV:6: \`skills/demo/scripts/ghost.sh\`" - \
  add '`bash skills/demo/scripts/ghost.sh` -> passed'
run_case "a quoted script path is checked" 1 "\`skills/demo/scripts/ghost_q.sh\`" - \
  add '`bash "skills/demo/scripts/ghost_q.sh"` -> passed'
run_case "a ./ script is an explicit invocation" 1 "\`ghost_local.sh\`" - \
  add '`./ghost_local.sh --known` -> passed'
run_case "an interpreter makes a misspelled top-level directory count" 1 "\`skils/demo/scripts/tool.py\`" - \
  add '`python3 skils/demo/scripts/tool.py` -> passed'
run_case "glob, elided and placeholder paths are patterns, not scripts" 0 evidence_claims_ok - \
  add '`node --test test/*.test.mjs`, `bash .../check-ccl-skills.sh`, `python3 skills/demo/scripts/<name>.py`'
run_case "a bare scratch script name is not a repository script" 0 evidence_claims_ok - \
  add 'Probe, run as `bash probe.sh <dir>` (shown inline below).'
run_case "missing script in a chained command is refused" 1 "\`skills/demo/scripts/ghost_two.sh\`" - \
  add '`python3 skills/demo/scripts/tool.py --known x && bash skills/demo/scripts/ghost_two.sh` -> passed'
run_case "script path relative to a skill resolves by suffix" 0 evidence_claims_ok - \
  add '`python3 scripts/tool.py --known y`'
run_case "a not-committed marker on the span passes" 0 evidence_claims_ok - \
  add 'Walk: `python3 skills/demo/scripts/mutwalk.py` (not committed; scratch).'
run_case "the word uncommitted elsewhere on the line does not exempt" 1 "\`skills/demo/scripts/ghost_u.sh\`" - \
  add 'Uncommitted notes aside, `bash skills/demo/scripts/ghost_u.sh` -> passed'
run_case "absent marker lets a retrospective quote a missing script" 0 evidence_claims_ok - \
  add 'The handoff ran `bash skills/demo/scripts/never.sh` (absent; no commit has it).'
run_case "paths outside repository top-level directories are not scripts" 0 evidence_claims_ok - \
  add 'Fixture task edits `src/widget.js`.'
run_case "unknown flag on a real script is refused" 1 "evidence_script_flag_unresolved: $EV:6: \`--no-such-flag\`" - \
  add '`python3 skills/demo/scripts/tool.py --no-such-flag`'
run_case "flag documented beside the script resolves" 0 evidence_claims_ok - \
  add '`python3 skills/demo/scripts/tool.py --sibling-flag`'
run_case "a flag only the merge-base script accepted resolves" 0 evidence_claims_ok - \
  add 'RED on base: `python3 skills/demo/scripts/legacy.py --retired-flag` -> rc=1'
run_case "untracked evidence file is checked" 1 "specs/r1/evidence/handoff.md:1" - \
  bash -c "printf 'Uses \`PLANNED_ONLY_%sNAME\`.\n' '' > '$REPO/specs/r1/evidence/handoff.md'"
run_case "a symlinked evidence file is refused" 1 "evidence_file_unreadable: specs/r1/evidence/link.md" - \
  bash -c "ln -s validation.md '$REPO/specs/r1/evidence/link.md'"
symlinked_dir() {
  rm -rf "$TMP/outside" && mkdir -p "$TMP/outside"
  printf 'x = OUTSIDE_%sNAME\n' "$X" > "$TMP/outside/runner.rb"
  rm -rf "$REPO/lib" && ln -s "$TMP/outside" "$REPO/lib"
  add "Uses \`OUTSIDE_NA${X}ME\`."
}
run_case "files behind a symlinked tracked directory cannot vouch" 1 "\`OUTSIDE_NA${X}ME\`" - symlinked_dir
run_case "non-evidence spec files are not checked" 0 evidence_claims_ok - \
  bash -c "printf 'Planned: \`PLANNED_ONLY_%sNAME\`; this step is unrunnable.\n' '' > '$REPO/specs/r1/plan.md'"
rename_within() {
  git -C "$REPO" mv "$EV" specs/r1/evidence/validation-moved.md
}
run_case "a rename inside evidence scope re-checks no old lines" 0 evidence_claims_ok - rename_within
rename_into() {
  git -C "$REPO" mv specs/r1/notes.md specs/r1/evidence/notes.md
}
run_case "a file moved into evidence scope is checked whole" 1 "evidence_unavailable_without_attempt: specs/r1/evidence/notes.md:3" - rename_into
spaced_tracked() {
  printf 'Uses `SPACED_PATH_%sGHOST`.\n' "$X" > "$REPO/specs/r1/evidence/with space.md"
  git -C "$REPO" add -A
}
run_case "a tracked evidence path with a space is checked" 1 "specs/r1/evidence/with space.md:1" - spaced_tracked
quoted_rename_other() {
  printf 'x\n' > "$REPO/specs/r1/capture \"old\".txt"
  git -C "$REPO" add -A && git -C "$REPO" commit -qm quoted
  git -C "$REPO" mv "specs/r1/capture \"old\".txt" "specs/r1/evidence/capture \"old\".txt"
}
run_case "a quoted rename of a non-Markdown file stays out of scope" 0 evidence_claims_ok - quoted_rename_other
quoted_rename_md() {
  printf 'The step was unrunnable here.\n' > "$REPO/specs/r1/old \"x\".md"
  git -C "$REPO" add -A && git -C "$REPO" commit -qm quoted
  git -C "$REPO" mv "specs/r1/old \"x\".md" "specs/r1/evidence/moved \"x\".md"
}
run_case "a quoted Markdown move into evidence is checked whole" 1 "specs/r1/evidence/moved \"x\".md:1" - quoted_rename_md
one_line_untracked() {
  printf 'Plain line.\n' > "$REPO/specs/r1/evidence/one.md"
}
run_case "a one-line file counts one line" 0 "evidence_claims_ok (1 lines checked)" - one_line_untracked
committed_ghost() {
  add "Uses \`COMMITTED_GH${X}OST\`."
  git -C "$REPO" commit -qam c
}
run_case "committed added lines are checked against the merge base" 1 evidence_identifier_unresolved - committed_ghost

noprefix_config() {
  git -C "$REPO" config diff.noprefix true
  add "Uses \`NOPREFIX_GH${X}OST\`."
}
run_case "a diff.noprefix configuration does not hide added lines" 1 "\`NOPREFIX_GH${X}OST\`" - noprefix_config
separator_line() {
  printf 'Uses `SEPARATOR_GH%sOST`.\n' "$X" >> "$REPO/specs/r1/evidence/sep.md"
}
run_case "an unchanged U+2028 line does not shift added line numbers" 1 "specs/r1/evidence/sep.md:3" - separator_line
run_case "a bare unavailable status cell is a claim" 1 evidence_unavailable_without_attempt - \
  add '| Private audit | unavailable (no credentials) | hand off to host |'
run_case "a cell that only mentions the word is not a status" 0 evidence_claims_ok - \
  add '| Note | the unavailable list was empty |'
run_case "a leading status word used descriptively is not a status" 0 evidence_claims_ok - \
  add '| Scope | Unavailable checks that the host lacks are listed separately |'
run_case "a status with a reason delimiter is a claim" 1 evidence_unavailable_without_attempt - \
  add '| npm | not run: no registry access |'
list_items() {
  add ''
  add '- Smoke: attempted: `npm test` -> rc=0'
  add '- The private audit was unavailable in the sandbox.'
}
run_case "each list item needs its own attempt" 1 "evidence_unavailable_without_attempt: $EV:8" - list_items
self_vouching_flag() {
  printf 'import sys\n' > "$REPO/specs/r1/evidence/walk.py"
  git -C "$REPO" add -A
  add '`python3 specs/r1/evidence/walk.py --invented-option`'
}
run_case "a record cannot vouch for a flag of the script beside it" 1 "\`--invented-option\`" - self_vouching_flag
run_case "an env wrapper does not hide a missing script" 1 "\`skills/demo/scripts/ghost_env.py\`" - \
  add '`env FOO=1 python3 skills/demo/scripts/ghost_env.py` -> passed'
run_case "env options with operands do not hide a missing script" 1 "\`skills/demo/scripts/ghost_unset.py\`" - \
  add '`env -u PYTHONPATH python3 skills/demo/scripts/ghost_unset.py` -> passed'
run_case "a versioned interpreter does not hide a missing script" 1 "\`skills/demo/scripts/ghost_ver.py\`" - \
  add '`python3.11 skills/demo/scripts/ghost_ver.py` -> passed'
dangling_script() {
  ln -s missing-target.sh "$REPO/skills/demo/scripts/dangling.sh"
  git -C "$REPO" add -A
  add '`bash skills/demo/scripts/dangling.sh` -> passed'
}
run_case "a dangling tracked symlink is not a script" 1 "\`skills/demo/scripts/dangling.sh\`" - dangling_script
large_paragraph() {
  python3 -c 'import sys; sys.stdout.write("".join("row `REAL_LIMIT` %d\n" % n for n in range(40000)))' \
    >> "$REPO/$EV"
  add "row \`TAIL_GH${X}OST\` last"
}
git -C "$REPO" checkout -q -f --detach "$TIP"
git -C "$REPO" clean -qfdx
large_paragraph
set +e
out="$(timeout 60 python3 "$GATE" --repo "$REPO" --base "$BASE" 2>&1)"
rc=$?
set -e
[ "$rc" = 1 ] || fail "a 40,000-line paragraph must finish within the bound (rc=$rc): ${out:0:300}"
case "$out" in *"$EV:40006: \`TAIL_GH${X}OST\`"*) : ;; *) fail "a 40,000-line paragraph must be scanned to its end: ${out:0:300}" ;; esac
ok "a 40,000-line paragraph of code spans is checked in bounded time"

# A decoy repository routed in through GIT_DIR/GIT_WORK_TREE must not replace
# the repository under check. Only the gate's process sees the decoy.
DECOY="$TMP/decoy"
git init -q "$DECOY"
git -C "$DECOY" config user.email test@example.invalid
git -C "$DECOY" config user.name "Test User"
git -C "$DECOY" commit -qm empty --allow-empty
git -C "$REPO" checkout -q -f --detach "$TIP"
git -C "$REPO" clean -qfdx
add "Fixed by \`DECOY_HIDDEN_N${X}AME\`."
set +e
out="$(GIT_DIR="$DECOY/.git" GIT_WORK_TREE="$DECOY" python3 "$GATE" --repo "$REPO" --base "$BASE" 2>&1)"
rc=$?
set -e
[ "$rc" = 1 ] || fail "decoy GIT_DIR must not hide the finding (rc=$rc): $out"
ok "decoy GIT_DIR does not hide findings"

# Text in a record is never executed: the gate must run to a clean verdict on
# a record naming a real script, and the script's side effect must not occur.
git -C "$REPO" checkout -q -f --detach "$TIP"
git -C "$REPO" clean -qfdx
printf '#!/bin/sh\ntouch "%s/executed"\n' "$TMP" > "$REPO/skills/demo/scripts/boom.sh"
add '`sh skills/demo/scripts/boom.sh --known` -> passed'
set +e
out="$(python3 "$GATE" --repo "$REPO" --base "$BASE" 2>&1)"
rc=$?
set -e
[ "$rc" = 0 ] || fail "non-execution fixture must pass the gate (rc=$rc): $out"
case "$out" in *"evidence_claims_ok (1 lines checked)"*) : ;; *) fail "non-execution fixture: $out" ;; esac
[ ! -e "$TMP/executed" ] || fail "a command named in a record was executed"
ok "commands named in records are never executed"

# An unresolvable base is owned by the impact-chain gate: skip, rc 0.
git -C "$REPO" clean -qfdx
set +e
out="$(python3 "$GATE" --repo "$REPO" --base does-not-exist 2>&1)"
rc=$?
set -e
[ "$rc" = 0 ] || fail "unresolvable base: rc=$rc: $out"
case "$out" in *evidence_claims_skipped*) : ;; *) fail "unresolvable base: $out" ;; esac
ok "unresolvable base skips"

# Wiring: the shipped check-ccl-skills.sh, on a clone of this repository with
# the default (upstream) base, blocks a bad added record and names the cause.
CHECK_SCRIPT="$SCRIPT_DIR/check-ccl-skills.sh"
REAL_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd -P)"
if [ -z "${EVIDENCE_CLAIMS_GATE:-}" ] && [ -f "$CHECK_SCRIPT" ] && [ -d "$REAL_ROOT/.git" -o -f "$REAL_ROOT/.git" ]; then
  CLONE="$TMP/clone"
  git clone -q "$REAL_ROOT" "$CLONE"
  git -C "$CLONE" config user.email test@example.invalid
  git -C "$CLONE" config user.name "Test User"
  git -C "$CLONE" branch fixture-base HEAD
  git -C "$CLONE" switch -q -c wiring-case
  git -C "$CLONE" branch --set-upstream-to=fixture-base wiring-case >/dev/null 2>&1
  mkdir -p "$CLONE/specs/wiring-fixture/evidence"
  printf 'Fixed by `WIRING_GH%sOST`.\n' "$X" > "$CLONE/specs/wiring-fixture/evidence/validation.md"
  git -C "$CLONE" add -A && git -C "$CLONE" commit -qm wiring
  set +e
  out="$(env -u CCL_SKILL_BASE_REF ALIAS_AUDIT_CMD='true' bash "$CHECK_SCRIPT" "$CLONE" 2>&1)"
  rc=$?
  set -e
  [ "$rc" = 1 ] || fail "check-ccl-skills.sh must block a bad record (rc=$rc): $(printf '%s' "$out" | tail -n 5)"
  case "$out" in *evidence_claims_blocking_failed*) : ;; *) fail "wiring: blocking token missing" ;; esac
  case "$out" in *"WIRING_GH${X}OST"*) : ;; *) fail "wiring: finding missing" ;; esac
  ok "check-ccl-skills.sh blocks a bad record through its default base"
fi

echo "test_check_evidence_claims_ok ($pass cases)"
