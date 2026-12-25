#!/usr/bin/env bash
# Production-wiring regression for the register firing-path gate.
#
# test_register_firing_path_resolution.sh exercises the Ruby gate DIRECTLY, so it
# stays green even if the `ruby "$firing_path_gate" "$root"` line is deleted from
# check-ccl-skills.sh — the gate would be unreachable in production while its
# own suite reported success. That is the same unregistered-suite false green this
# repository has hit before, one layer up: registered, passing, and enforcing
# nothing. This test closes it by driving the checker ENTRYPOINT.
#
# ALIAS_AUDIT_CMD=true stands in for a passing private R0 audit so the assertion
# isolates firing-path enforcement from the separate R0 interim path.
set -euo pipefail
# Ruby takes its encoding from the locale; under a POSIX/unset locale it reads the UTF-8 skill text as US-ASCII and crashes. Pin UTF-8, as CI runs.
case " ${RUBYOPT:-} " in *" -Ku "*) ;; *) export RUBYOPT="-Ku${RUBYOPT:+ $RUBYOPT}" ;; esac

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
CHECK_SCRIPT="$SCRIPT_DIR/check-ccl-skills.sh"
[ -f "$CHECK_SCRIPT" ] || { echo "FAIL: checker not found: $CHECK_SCRIPT" >&2; exit 1; }
ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd -P)"

TMP="$(mktemp -d "${TMPDIR:-/tmp}/regfiringwire.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

passed=0
fail() { echo "FAIL: $*" >&2; exit 1; }
pass() { passed=$((passed + 1)); echo "PASS: $*"; }

# Static/executed three-way pin: the tail guard's literal must equal the
# script's own pass-call inventory, so a dropped or added case cannot leave the
# guard silently stale again (the observed drift shape: a 16 guarding 13
# executed cases, accumulated while this suite could not run).
static_pass_calls="$(grep -c '^pass "' "$0")"
[ "$static_pass_calls" = "23" ] \
  || fail "pass-call inventory drifted: counted $static_pass_calls, guard expects 23"
pass "executed-count guard matches the script's own pass-call inventory"

REPO="$TMP/repo"
git clone -q "$ROOT" "$REPO"
git -C "$REPO" config user.email test@example.invalid
git -C "$REPO" config user.name "Test User"
# Give the clone its own base branch and upstream, the same fixture shape the
# sibling register tests use. The checker resolves its diff base from
# `@{upstream}` and falls back to `origin/main`; a clone made while CI has the
# project checked out at a DETACHED HEAD carries neither, so impact-chain fails
# closed with `impact_chain_merge_base_missing: origin/main` and this test would
# red for a reason unrelated to the wiring it asserts. Pinning
# CCL_SKILL_BASE_REF=HEAD instead is NOT equivalent: it makes the
# evidence-card detector's self-test take its no-base branch and fail
# (`no-base clean changed-scope should be degraded`). A real branch with a real
# upstream keeps every other gate on its normal path.
git -C "$REPO" branch -f fixture-base HEAD
git -C "$REPO" switch -q -C fixture-work fixture-base
git -C "$REPO" branch --set-upstream-to=fixture-base fixture-work >/dev/null 2>&1
REGISTER="$REPO/skills/skill-extraction-workflow/references/source-register.md"
[ -f "$REGISTER" ] || fail "cloned register missing: $REGISTER"

# The distributed register starts as a source-neutral template. Add one live,
# repository-local locator to this clone so the wiring test can mutate a real
# anchor without shipping task provenance in the published repository. The
# anchor lives in a note file THIS FIXTURE writes and commits itself, so every
# byte of the anchor vocabulary is suite-owned: the previous design pinned a
# README heading literal (stale the moment the README evolved, undetected while
# the heavy lane never ran), and the replacement runtime-derivation grew a
# fence-parsing surface that produced same-class findings across two adversarial
# rounds (fenced decoy, mixed-marker fence, close-suffix recognition) — parsing
# an artifact the suite does not own was the defect class, so the capability is
# deleted rather than hardened further.
FIXTURE_NOTE_REL="skills/skill-extraction-workflow/references/wiring-fixture-note.md"
FIXTURE_ANCHOR="Wiring fixture anchor heading for the resolution gate"
printf '# %s\n\nSynthetic fixture note committed by the wiring suite; the heading above is the seeded firing-path anchor.\n' \
  "$FIXTURE_ANCHOR" > "$REPO/$FIXTURE_NOTE_REL"
printf '| wiring fixture | firing-path: file:%s#%s | `updated` | synthetic test |\n' \
  "$FIXTURE_NOTE_REL" "$FIXTURE_ANCHOR" >> "$REGISTER"
git -C "$REPO" add "$REGISTER" "$FIXTURE_NOTE_REL"
git -C "$REPO" commit -qm "Add wiring fixture"
git -C "$REPO" branch -f fixture-base HEAD

run_check() {
  set +e
  out="$(env -u CCL_SKILL_BASE_REF ALIAS_AUDIT_CMD='true' bash "$CHECK_SCRIPT" "$REPO" 2>&1)"
  rc=$?
  set -e
}

# Always show the checker's own output when an assertion fails; without this a
# CI red says only "got rc=1" and the actual cause has to be re-derived by hand.
dump() { printf '%s\n' "--- checker output (rc=$rc) ---" "$out" | tail -25 >&2; }

# ── Control: the pristine clone passes and the gate's token is emitted ───────
run_check
[ "$rc" = "0" ] || { dump; fail "pristine clone should pass the checker, got rc=$rc"; }
case "$out" in
  *register_firing_path_resolution_ok*) : ;;
  *) dump; fail "checker did not emit the firing-path gate token — the gate is not wired in" ;;
esac
pass "checker entrypoint runs the firing-path gate on a clean tree"

# ── RED: break a historical anchor; the CHECKER (not just the gate) must fail ─
# Reproduces the observed shape: an anchored rule reworded after its row landed.
# Take the row this suite seeded, never the register's first row: a real row can
# be exempted once its anchor moves, and then there is nothing left to mutate.
anchor_line="$(grep -oF "firing-path: file:$FIXTURE_NOTE_REL#$FIXTURE_ANCHOR" "$REGISTER")"
[ -n "$anchor_line" ] || fail "seeded file: anchor missing from the cloned register"
target_rel="${anchor_line#firing-path: file:}"; target_rel="${target_rel%%#*}"
anchor_text="${anchor_line#*#}"
target="$REPO/$target_rel"
[ -f "$target" ] || fail "anchor target missing in clone: $target"
python3 - "$target" "$anchor_text" <<'PY'
import sys
p, anchor = sys.argv[1], sys.argv[2].strip()
s = open(p, encoding="utf-8").read()
assert anchor in s, "fixture precondition failed: anchor not present before mutation"
# Rewrite the anchor's TAIL. Appending would leave the original anchor intact as
# a substring, so the fixture would assert nothing while looking like a mutation.
assert len(anchor) > 12, "anchor too short to mutate safely"
mutated = anchor[:-8] + "ZZQXZZQX"
s2 = s.replace(anchor, mutated, 1)
assert anchor not in s2, "fixture failed to remove the anchor — mutation is a no-op"
open(p, "w", encoding="utf-8").write(s2)
PY
run_check
[ "$rc" != "0" ] || { dump; fail "checker must FAIL when a historical firing-path anchor no longer resolves"; }
case "$out" in
  *register_firing_path_unresolved*) : ;;
  *) dump; fail "checker failed, but not via the firing-path gate (wrong-reason RED)" ;;
esac
pass "reworded historical anchor turns the CHECKER ENTRYPOINT red for the right reason"

# ── RED: rc=0 without the gate's terminal token must NOT read as a pass ──────
# A clean rc has to pair with a clean terminal line. A gate that dies quietly
# after `set -e` is disarmed inside it, or whose token gets reworded, still
# exits 0 — and a bare `ruby "$gate" "$root"` call site cannot tell that apart
# from a real clean run, so the checker certifies a gate that never adjudicated
# anything. The stub reproduces exactly that: exit 0, print nothing.
#
# The call site resolves the gate from the CHECKER's own directory, not from
# $root, so stubbing the clone's copy would be a no-op — the fixture has to
# drive a checker whose sibling scripts dir it owns.
# Keep the installed skills/<skill>/scripts layout: the evidence-claims gate
# loads code-review/scripts/git_env.py relative to its own directory.
STUB_SCRIPTS="$TMP/stubskills/skills/skill-extraction-workflow/scripts"
mkdir -p "$(dirname "$STUB_SCRIPTS")" "$TMP/stubskills/skills/code-review/scripts"
cp -R "$SCRIPT_DIR" "$STUB_SCRIPTS"
cp "$SCRIPT_DIR/../../code-review/scripts/git_env.py" "$TMP/stubskills/skills/code-review/scripts/git_env.py"
STUB_CHECK="$STUB_SCRIPTS/check-ccl-skills.sh"
STUB_GATE="$STUB_SCRIPTS/register-firing-path-resolution.rb"
[ -f "$STUB_GATE" ] || fail "stub scripts dir missing the firing-path gate: $STUB_GATE"
printf '%s\n' '#!/usr/bin/env ruby' 'exit 0' > "$STUB_GATE"

run_stub_check() {
  set +e
  out="$(env -u CCL_SKILL_BASE_REF -u REGISTER_FIRING_PATH_EXEMPT_DIGESTS -u REGISTER_FIRING_PATH_MOVED_PATHS \
    ALIAS_AUDIT_CMD='true' bash "$STUB_CHECK" "$REPO" 2>&1)"
  rc=$?
  set -e
}

# The clone still carries the r1 anchor mutation from the RED above; restore it
# so this assertion isolates the silent-rc-0 path from the unresolved-anchor one.
git -C "$REPO" checkout -- . >/dev/null 2>&1 || fail "could not restore the clone before the stub case"
run_stub_check
[ "$rc" = "2" ] || { dump; fail "a gate exiting 0 with no terminal token must fail closed as rc=2, got rc=$rc"; }
case "$out" in
  *register_firing_path_terminal_missing*) : ;;
  *) dump; fail "checker rejected the silent gate, but not via the terminal-token contract (wrong-reason RED)" ;;
esac
case "$out" in
  *ccl_skill_check_clean_ok*) dump; fail "a silent gate must never yield a clean-landing token" ;;
  *) : ;;
esac
pass "gate rc=0 without its terminal token fails closed instead of certifying a pass"

# ── RED: a non-git root must not print a clean-landing token ─────────────────
# Every gate above (impact-chain, firing-path resolution, register pending
# status, diff --check) sits inside `if git rev-parse --is-inside-work-tree`.
# On an exported copy / build artifact directory that branch is simply skipped,
# and with nothing marking the skip the run still reaches the clean token — four
# gates silently not run, reported as a clean landing. Skip must never read as
# clean (same honesty shape as the size gate's `*_unevaluated` token).
NONGIT="$TMP/nongit"
mkdir -p "$NONGIT"
git -C "$REPO" archive HEAD | tar -x -C "$NONGIT"
[ -d "$NONGIT/skills" ] || fail "non-git fixture export produced no skills/ tree"
[ ! -e "$NONGIT/.git" ] || fail "non-git fixture is still a git work tree"

set +e
out="$(env -u CCL_SKILL_BASE_REF ALIAS_AUDIT_CMD='true' bash "$CHECK_SCRIPT" "$NONGIT" 2>&1)"
rc=$?
set -e
case "$out" in
  *ccl_skill_check_clean_ok*) dump; fail "a non-git root skips the git-dependent gates — it must not report a clean landing" ;;
  *) : ;;
esac
case "$out" in
  *ccl_skill_check_interim_ok*) : ;;
  *) dump; fail "a non-git root should downgrade to interim, saw neither clean nor interim token" ;;
esac
case "$out" in
  *"not a git work tree"*) : ;;
  *) dump; fail "the interim downgrade must name the skipped git-dependent gates" ;;
esac
pass "non-git root downgrades to interim instead of silently reporting clean"

# ── RED: an export nested INSIDE another checkout is not a clean landing ─────
# `--is-inside-work-tree` answers true for a directory that merely sits under
# some other repository, so a bare inside-work-tree predicate lets the four
# git-dependent gates adjudicate the ENCLOSING repository's state while reading
# this directory's files — the wrong tree, reported clean. $root must be the
# work tree's own top level.
NESTED="$REPO/nested-export-fixture"
mkdir -p "$NESTED"
git -C "$REPO" archive HEAD | tar -x -C "$NESTED"
[ -d "$NESTED/skills" ] || fail "nested fixture export produced no skills/ tree"
[ "$(git -C "$NESTED" rev-parse --is-inside-work-tree 2>/dev/null)" = "true" ] \
  || fail "nested fixture precondition failed: git does not consider it inside a work tree"
[ "$(git -C "$NESTED" rev-parse --show-toplevel 2>/dev/null)" != "$NESTED" ] \
  || fail "nested fixture precondition failed: it IS its own toplevel, so nothing is being tested"

set +e
out="$(env -u CCL_SKILL_BASE_REF ALIAS_AUDIT_CMD='true' bash "$CHECK_SCRIPT" "$NESTED" 2>&1)"
rc=$?
set -e
case "$out" in
  *ccl_skill_check_clean_ok*) dump; fail "an export nested inside another checkout must not report a clean landing" ;;
  *) : ;;
esac
case "$out" in
  *"not a git work tree root"*) : ;;
  *) dump; fail "the nested-export downgrade must name the skipped git-dependent gates" ;;
esac
# "Downgraded" means it reached a SUCCESSFUL interim verdict. Asserting only the
# absence of the clean token would also accept an unrelated hard failure.
[ "$rc" = "0" ] || { dump; fail "the nested-export downgrade must still succeed, got rc=$rc"; }
case "$out" in
  *ccl_skill_check_interim_ok*) : ;;
  *) dump; fail "the nested-export run must end on the interim token, not merely lack the clean one" ;;
esac
pass "export nested inside another checkout downgrades instead of adjudicating the enclosing repo"

# ── RED: a TRUNCATED terminal line is a malfunction, not a pass ──────────────
# The shape a gate crashing mid-print actually produces. An unanchored substring
# check accepts it, which would defeat the terminal-token contract above.
printf '%s\n' '#!/usr/bin/env ruby' \
  'print "register_firing_path_resolution_ok (269 locators resolved"' \
  'exit 0' > "$STUB_GATE"
run_stub_check
[ "$rc" = "2" ] || { dump; fail "a truncated terminal line must fail closed as rc=2, got rc=$rc"; }
assert_out_has_terminal_missing() {
  case "$out" in
    *register_firing_path_terminal_missing*) : ;;
    *) dump; fail "truncated terminal line rejected, but not via the terminal-token contract" ;;
  esac
}
assert_out_has_terminal_missing
pass "truncated gate terminal line fails closed instead of matching as a substring"

# ── RED: bulk output BEFORE a valid token must NOT read as missing ──────────
# The false-RED direction of the contract. Under `pipefail`, a `printf | grep -q`
# form has the writer take SIGPIPE once grep short-circuits, so the pipeline
# reports 141 and a gate that DID emit its token gets rejected as malfunctioning.
# The bulk goes BEFORE the token because the terminal line must stay last — the
# two properties are checked together on purpose, so neither can be satisfied by
# weakening the other. 50k lines is 4,538,890 bytes (measured), well past the
# 64 KiB pipe buffer where SIGPIPE starts.
printf '%s\n' '#!/usr/bin/env ruby' \
  '50_000.times { |i| puts "leading diagnostic line #{i} " + ("x" * 60) }' \
  'puts "register_firing_path_resolution_ok (271 locators resolved)"' \
  'exit 0' > "$STUB_GATE"
run_stub_check
case "$out" in
  *register_firing_path_terminal_missing*) dump; fail "a complete terminal line preceded by bulk output must not be reported as missing (SIGPIPE false RED)" ;;
  *) : ;;
esac
# Assert the SUCCESS, not merely the absence of rc=2: `!= 2` would also accept a
# false red arriving as 1/126/127/141 — including the very SIGPIPE status this
# case exists to rule out.
[ "$rc" = "0" ] || { dump; fail "bulk output preceding a valid terminal line must still pass, got rc=$rc"; }
case "$out" in
  *ccl_skill_check_clean_ok*) : ;;
  *) dump; fail "a valid terminal line plus bulk output must still reach the clean-landing token" ;;
esac
pass "valid terminal line survives bulk preceding output (no pipefail/SIGPIPE false RED)"

# ── RED: a token that is NOT the last line must not certify a clean run ─────
# The shape of a gate that reached its terminal line and then died on a later
# path. An any-line match accepts it; the last-line contract does not.
printf '%s\n' '#!/usr/bin/env ruby' \
  'puts "register_firing_path_resolution_ok (271 locators resolved)"' \
  'puts "post-terminal work continued and produced this"' \
  'exit 0' > "$STUB_GATE"
run_stub_check
[ "$rc" = "2" ] || { dump; fail "a token followed by further stdout must fail closed as rc=2, got rc=$rc"; }
case "$out" in
  *register_firing_path_terminal_missing*) : ;;
  *) dump; fail "non-terminal token rejected, but not via the terminal-token contract" ;;
esac
pass "a token that is not the last stdout line fails closed"

# ── RED: an undiagnosed non-zero rc is infra failure, not a ledger violation ─
# A Ruby syntax error, an uncaught exception, and a silent `exit 1` all arrive
# as rc=1. Forwarding that as rc=1 tells CI "the ledger is wrong" when the truth
# is "the gate did not run" — and leaves no diagnosable cause in the log.
printf '%s\n' '#!/usr/bin/env ruby' 'exit 1' > "$STUB_GATE"
run_stub_check
[ "$rc" = "2" ] || { dump; fail "a silent rc=1 must be re-tiered to rc=2, got rc=$rc"; }
case "$out" in
  *register_firing_path_gate_failed*) : ;;
  *) dump; fail "silent rc=1 rejected, but not via the gate-failure tier" ;;
esac
pass "undiagnosed non-zero rc is re-tiered as gate failure, not a ledger violation"

# GREEN control: a DIAGNOSED rc=1 must still pass through as a rule failure, so
# the re-tiering above cannot be satisfied by mapping every failure to rc=2.
printf '%s\n' '#!/usr/bin/env ruby' \
  'warn "register_firing_path_unresolved: a recorded firing path no longer resolves"' \
  'warn "  fixture-source.md:1: anchor text absent from target: file:demo#anchor"' \
  'exit 1' > "$STUB_GATE"
run_stub_check
[ "$rc" = "1" ] || { dump; fail "a diagnosed ledger violation must stay rc=1, got rc=$rc"; }
pass "diagnosed rc=1 still surfaces as a ledger violation"

# ── RED: failing to create the capture directory is infra, not a violation ──
# The checker cannot run the gate at all if it has nowhere to capture output.
# An unchecked `mktemp` would exit with whatever status it happened to have —
# typically 1, indistinguishable from an adjudicated ledger violation — so CI
# would read "the ledger is wrong" when the truth is "the checker could not
# start". A PATH shim fails only THIS mktemp so the rest of the checker keeps
# its normal path; setting TMPDIR to a bad directory would instead trip an
# earlier, unrelated mktemp and test nothing about this call site.
REAL_MKTEMP="$(command -v mktemp)"
[ -n "$REAL_MKTEMP" ] || fail "mktemp not found; cannot build the shim"
SHIM_DIR="$TMP/shimbin"
mkdir -p "$SHIM_DIR"
{
  echo '#!/usr/bin/env bash'
  echo 'case "$*" in *firingpath*) echo "mktemp: shimmed failure" >&2; exit 1;; esac'
  echo "exec $REAL_MKTEMP \"\$@\""
} > "$SHIM_DIR/mktemp"
chmod +x "$SHIM_DIR/mktemp"
# Confirm the shim actually discriminates before trusting a RED it produces.
PATH="$SHIM_DIR:$PATH" mktemp -d "${TMPDIR:-/tmp}/firingpath.XXXXXX" >/dev/null 2>&1 \
  && fail "shim precondition failed: the firingpath template should have failed"
shim_passthrough="$(PATH="$SHIM_DIR:$PATH" mktemp -d "${TMPDIR:-/tmp}/shimprobe.XXXXXX")" \
  || fail "shim precondition failed: unrelated templates must still succeed"
rm -rf "$shim_passthrough"

# Restore the real gate: this case is about the checker's own capture setup.
cp "$SCRIPT_DIR/register-firing-path-resolution.rb" "$STUB_GATE"
set +e
out="$(env -u CCL_SKILL_BASE_REF ALIAS_AUDIT_CMD='true' PATH="$SHIM_DIR:$PATH" bash "$STUB_CHECK" "$REPO" 2>&1)"
rc=$?
set -e
[ "$rc" = "2" ] || { dump; fail "a failed capture-directory creation must fail closed as rc=2, got rc=$rc"; }
case "$out" in
  *register_firing_path_gate_failed*) : ;;
  *) dump; fail "capture-setup failure rejected, but not via the gate-failure tier" ;;
esac
pass "capture-directory creation failure is reported as infrastructure, not a ledger violation"

# ── RED: the digest-table seam must never yield a clean landing ─────────────
# The injected table exists so a fixture can describe its own synthetic ledger,
# but an injected table can only ever be weaker than the built-in one for the
# real ledger. If the seam were silent, an inherited test environment would
# disable the digest and missing-row layers on a real run and still report a
# clean landing — the exact false-green shape this whole change exists to close.
git -C "$REPO" checkout -- . >/dev/null 2>&1 || fail "could not restore the clone before the seam case"
SEAM_TABLE="$TMP/injected-exempt-digests.json"
printf '{}\n' > "$SEAM_TABLE"
set +e
out="$(env -u CCL_SKILL_BASE_REF ALIAS_AUDIT_CMD='true' \
  REGISTER_FIRING_PATH_EXEMPT_DIGESTS="$SEAM_TABLE" bash "$CHECK_SCRIPT" "$REPO" 2>&1)"
rc=$?
set -e
[ "$rc" = "0" ] || { dump; fail "an injected digest table is a downgrade, not a failure, got rc=$rc"; }
case "$out" in
  *ccl_skill_check_clean_ok*) dump; fail "a run with an injected EXEMPT digest table must not report a clean landing" ;;
  *) : ;;
esac
case "$out" in
  *ccl_skill_check_interim_ok*) : ;;
  *) dump; fail "the injected-table run must end on the interim token" ;;
esac
case "$out" in
  *register_firing_path_exempt_digests_injected*) : ;;
  *) dump; fail "the gate must announce that its waiver-row bindings were replaced" ;;
esac
pass "injected EXEMPT digest table downgrades to interim instead of silently bypassing"

# RED: deleting a real waived row must fail on the missing-row binding.
# Synthetic ledgers deliberately inject an empty digest table, so they cannot
# exercise the built-in bindings. Mutate one of the real historical rows in the
# throwaway clone instead: the repository ledger stays untouched, while the
# production checker and built-in table run exactly as they do for landing.
WAIVED_LOCATOR="file:skills/product-ui-ux-design/references/external-ui-ux-quality-benchmarks.md#Disabled semantics are real, not painted"
git -C "$REPO" checkout -- . >/dev/null 2>&1 \
  || fail "could not restore the clone before the missing waived-row case"
python3 - "$REGISTER" "$WAIVED_LOCATOR" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
locator = sys.argv[2]
lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
matches = [index for index, line in enumerate(lines) if locator in line]
assert len(matches) == 1, f"expected one real waived row, found {len(matches)}"
del lines[matches[0]]
path.write_text("".join(lines), encoding="utf-8")
assert locator not in path.read_text(encoding="utf-8"), "waived-row deletion was a no-op"
PY
run_check
[ "$rc" = "1" ] || { dump; fail "deleting a real waived row must be an adjudicated rc=1 violation, got rc=$rc"; }
case "$out" in
  *"EXEMPT entry has no citing row in the ledger"*) : ;;
  *) dump; fail "deleted waived row failed, but not via the exact missing-row diagnostic" ;;
esac
case "$out" in
  *ccl_skill_check_clean_ok*) dump; fail "a missing real waived row must never yield a clean-landing token" ;;
  *) : ;;
esac
pass "deleting a real waived citing row fails closed with the missing-row diagnostic"

# RED: retaining the locator on a rewritten row must fail its digest.
# Use the same real row, but change only its claim text. The locator count stays
# at one, so a RED here proves row identity comes from the digest rather than the
# use-count layer or the missing-row branch.
git -C "$REPO" checkout -- . >/dev/null 2>&1 \
  || fail "could not restore the clone before the waived-row digest case"
python3 - "$REGISTER" "$WAIVED_LOCATOR" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
locator = sys.argv[2]
lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
matches = [index for index, line in enumerate(lines) if locator in line]
assert len(matches) == 1, f"expected one real waived row, found {len(matches)}"
index = matches[0]
assert lines[index].startswith("| "), "waived row is not a markdown table row"
lines[index] = lines[index].replace("| ", "| Fixture-rewritten claim: ", 1)
path.write_text("".join(lines), encoding="utf-8")
rewritten = path.read_text(encoding="utf-8")
assert rewritten.count(locator) == 1, "fixture must retain exactly one waived locator"
PY
run_check
[ "$rc" = "1" ] || { dump; fail "rewriting a real waived row must be an adjudicated rc=1 violation, got rc=$rc"; }
case "$out" in
  *"EXEMPT citing row does not match the waived row"*) : ;;
  *) dump; fail "rewritten waived row failed, but not via the exact digest-mismatch diagnostic" ;;
esac
case "$out" in
  *"EXEMPT entry has no citing row in the ledger"*) dump; fail "digest fixture lost its locator and hit the missing-row branch" ;;
  *ccl_skill_check_clean_ok*) dump; fail "a digest-mismatched waived row must never yield a clean-landing token" ;;
  *) : ;;
esac
pass "rewriting a real waived citing row fails closed with the digest-mismatch diagnostic"

# RED: a second row quoting the same retired locator is a new claim and cannot
# inherit the one-row historical waiver, even when the duplicated bytes have the
# same digest as the original row.
git -C "$REPO" checkout -- . >/dev/null 2>&1 \
  || fail "could not restore the clone before the waived-row reuse case"
python3 - "$REGISTER" "$WAIVED_LOCATOR" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
locator = sys.argv[2]
lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
matches = [index for index, line in enumerate(lines) if locator in line]
assert len(matches) == 1, f"expected one real waived row, found {len(matches)}"
index = matches[0]
lines.insert(index + 1, lines[index])
path.write_text("".join(lines), encoding="utf-8")
assert path.read_text(encoding="utf-8").count(locator) == 2
PY
run_check
[ "$rc" = "1" ] || { dump; fail "reusing a waived locator in a second row must be rc=1, got rc=$rc"; }
case "$out" in
  *"EXEMPT locator cited by 2 rows (allowance 1)"*) : ;;
  *) dump; fail "second waived-row citation failed, but not via the over-use diagnostic" ;;
esac
case "$out" in
  *ccl_skill_check_clean_ok*) dump; fail "waiver reuse must never yield a clean-landing token" ;;
  *) : ;;
esac
pass "a second row cannot inherit a one-row historical locator waiver"

# A retired locator that several historical rows cited is waived as ONE entry
# binding every one of those rows by digest. Each row stays individually pinned:
# removing one, rewriting one, or adding one more citation must each red.
MULTI_LOCATOR="command:skills/skill-extraction-workflow/scripts/test_review_ledger_binding.sh"
multi_row_case() {
  multi_case="$1"
  git -C "$REPO" checkout -- . >/dev/null 2>&1 \
    || fail "could not restore the clone before the multi-row waiver $multi_case case"
  python3 - "$REGISTER" "$MULTI_LOCATOR" "$multi_case" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
locator, case = sys.argv[2], sys.argv[3]
lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
matches = [i for i, line in enumerate(lines) if line.startswith("|") and locator in line]
assert len(matches) > 1, f"expected several real waived rows, found {len(matches)}"
index = matches[len(matches) // 2]
if case == "delete":
    del lines[index]
elif case == "rewrite":
    lines[index] = lines[index].replace("| ", "| Fixture-rewritten claim: ", 1)
else:
    lines.insert(index + 1, lines[index])
path.write_text("".join(lines), encoding="utf-8")
PY
  run_check
  [ "$rc" = "1" ] || { dump; fail "multi-row waiver $multi_case must be rc=1, got rc=$rc"; }
  case "$multi_case:$out" in
    delete:*"EXEMPT entry has no citing row in the ledger for 1 of"*) : ;;
    rewrite:*"EXEMPT citing row does not match the waived row"*) : ;;
    duplicate:*"EXEMPT locator cited by"*"rows (allowance"*) : ;;
    *) dump; fail "multi-row waiver $multi_case failed, but not via its exact diagnostic" ;;
  esac
  case "$out" in
    *ccl_skill_check_clean_ok*) dump; fail "a multi-row waiver $multi_case must never yield a clean-landing token" ;;
    *) : ;;
  esac
}
multi_row_case delete
pass "multi-row waiver: deleting one citing row fails closed"
multi_row_case rewrite
pass "multi-row waiver: rewriting one citing row fails closed"
multi_row_case duplicate
pass "multi-row waiver: a further citing row fails closed"

# A waiver also covers a page that was deleted on purpose, but only for the row it
# was written for. The unchanged ledger, which the cases above start from, is green.
git -C "$REPO" checkout -- . >/dev/null 2>&1 \
  || fail "could not restore the clone before the deleted-page case"
PAGE_LOCATOR='ci_templates/README.md#projects with different Feishu apps must not share a CI machine'
[ ! -e "$REPO/skills/test-artifact-management/references/ci_templates/README.md" ] \
  || fail "the deleted-page case needs a page that is gone"
python3 - "$REGISTER" "$PAGE_LOCATOR" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
matches = [i for i, line in enumerate(lines) if sys.argv[2] in line]
assert len(matches) == 1, f"expected one row about the deleted page, found {len(matches)}"
lines[matches[0]] = lines[matches[0]].replace("| ", "| Fixture-rewritten claim: ", 1)
path.write_text("".join(lines), encoding="utf-8")
PY
run_check
[ "$rc" = "1" ] || { dump; fail "a rewritten row about a deleted page must be rc=1, got rc=$rc"; }
case "$out" in
  *"EXEMPT citing row does not match the waived row"*) : ;;
  *) dump; fail "a rewritten row about a deleted page failed, but not via the digest" ;;
esac
pass "a waiver for a deleted page covers only its own row"

# Every other page has to exist, even if the text that a waived locator names is gone from it.
git -C "$REPO" checkout -- . >/dev/null 2>&1 \
  || fail "could not restore the clone before the missing-page case"
LIVE_PAGE='skills/tighten-doc/references/doc-charter-first.md'
WAIVED_TEXT='也是 charter 与 Genre 两格必须先锁的原因'  # an old row names it, and the page no longer has it
rm "$REPO/$LIVE_PAGE"
set +e
out="$(ruby "$(dirname "$0")/register-firing-path-resolution.rb" "$REPO" 2>&1)"; rc=$?
set -e
[ "$rc" = "1" ] || { dump; fail "a missing page that a waived locator names must be rc=1, got rc=$rc"; }
case "$out" in
  *"file not found: file:$LIVE_PAGE#$WAIVED_TEXT"*) : ;;
  *) dump; fail "a missing page failed, but not as a missing file" ;;
esac
git -C "$REPO" checkout -- "$LIVE_PAGE"
pass "a waived locator does not hide that a page is missing"

# RED: adding an EXEMPT key without a row digest silently downgrades identity
# binding unless the production gate rejects the incomplete waiver definition.
# The checker resolves the gate beside itself, so mutate STUB_GATE — never the
# stale gate inside the origin/dev fixture clone, which this execution path does
# not read. Restore the current candidate first so this case exercises the real
# built-in table and missing-digest branch.
FIXTURE_LOCATOR="file:$FIXTURE_NOTE_REL#$FIXTURE_ANCHOR"
cp "$SCRIPT_DIR/register-firing-path-resolution.rb" "$STUB_GATE"
python3 - "$STUB_GATE" "$FIXTURE_LOCATOR" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
locator = sys.argv[2]
text = path.read_text(encoding="utf-8")
assert locator not in text, "fixture locator unexpectedly exists before mutation"
needle = "EXEMPT = {\n"
assert text.count(needle) == 1, "EXEMPT table declaration shape changed"
text = text.replace(needle, needle + f'  {locator!r} => "fixture missing digest",\n', 1)
path.write_text(text, encoding="utf-8")
mutated = path.read_text(encoding="utf-8")
assert mutated.count(locator) == 1, "fixture must add exactly one unbound EXEMPT key"
PY
ruby -c "$STUB_GATE" >/dev/null \
  || fail "missing-digest mutation produced invalid Ruby instead of a valid incomplete waiver"
run_stub_check
[ "$rc" = "1" ] || { dump; fail "an EXEMPT key without a digest must be rc=1, got rc=$rc"; }
case "$out" in
  *"EXEMPT entry has no recorded citing-row digest"*) : ;;
  *) dump; fail "missing EXEMPT digest failed, but not via the exact diagnostic" ;;
esac
case "$out" in
  *ccl_skill_check_clean_ok*) dump; fail "an unbound EXEMPT entry must never yield a clean-landing token" ;;
  *) : ;;
esac
pass "a new EXEMPT entry without a citing-row digest fails closed"

# ── RED: a failure while the cleanup trap is armed must keep its status ─────
# The narrow window between arming the temp-dir cleanup trap and disarming it.
# `rm -rf` succeeds inside the trap and overwrites the pending exit status, so a
# trap that does not save and restore `$?` first converts this block's rc=2 for
# an unreadable capture into rc=0 — a failure reported as success.
CAT_SHIM_DIR="$TMP/catshim"
mkdir -p "$CAT_SHIM_DIR"
REAL_CAT="$(command -v cat)"
[ -n "$REAL_CAT" ] || fail "cat not found; cannot build the shim"
{
  echo '#!/usr/bin/env bash'
  echo 'case "$*" in *firingpath*/out|*firingpath*/err) echo "cat: shimmed failure" >&2; exit 1;; esac'
  echo "exec $REAL_CAT \"\$@\""
} > "$CAT_SHIM_DIR/cat"
chmod +x "$CAT_SHIM_DIR/cat"
PATH="$CAT_SHIM_DIR:$PATH" cat /dev/null >/dev/null 2>&1 \
  || fail "shim precondition failed: unrelated cat invocations must still work"

git -C "$REPO" checkout -- . >/dev/null 2>&1 || fail "could not restore the clone before the trap-status case"
cp "$SCRIPT_DIR/register-firing-path-resolution.rb" "$STUB_GATE"
set +e
out="$(env -u CCL_SKILL_BASE_REF ALIAS_AUDIT_CMD='true' PATH="$CAT_SHIM_DIR:$PATH" \
  bash "$STUB_CHECK" "$REPO" 2>&1)"
rc=$?
set -e
[ "$rc" = "2" ] || { dump; fail "an unreadable capture must keep its rc=2 through the cleanup trap, got rc=$rc"; }
case "$out" in
  *register_firing_path_gate_failed*) : ;;
  *) dump; fail "capture read failure rejected, but not via the gate-failure tier" ;;
esac
pass "a failure inside the cleanup-trap window keeps its exit status"

[ "$passed" -eq 23 ] || fail "expected 23 assertions, saw $passed"
echo "register_firing_path_wiring_tests_ok ($passed assertions)"
