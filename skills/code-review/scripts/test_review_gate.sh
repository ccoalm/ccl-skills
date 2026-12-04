#!/usr/bin/env bash
# Deterministic safety tests for packet freezing and cross-client gate behavior.
# Fake wrappers ensure no live reviewer CLI is invoked.
set -uo pipefail
# The Claude wrapper is classified by ANTHROPIC_MODEL and the alias override
# variables; the suite never inherits them.
unset ANTHROPIC_MODEL ANTHROPIC_DEFAULT_OPUS_MODEL ANTHROPIC_DEFAULT_SONNET_MODEL \
  ANTHROPIC_DEFAULT_HAIKU_MODEL ANTHROPIC_SMALL_FAST_MODEL KIMI_MODEL_NAME

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/review-gate-test.XXXXXX")"
WORK_REAL="$(cd "$WORK" && pwd -P)"
# The escaped-descendant case below starts a TERM-ignoring process that outlives
# its wrapper by design. It kills it inline, but an abort (outer timeout, CI
# cancellation) can land while that case is mid-flight and the in-memory handle is
# not assigned yet, so fall back to the pid the fixture recorded on disk.
cleanup_escaped_descendant() {
  escaped_cleanup_pid="${escaped_child_trap_pid:-}"
  [ -n "$escaped_cleanup_pid" ] ||
    escaped_cleanup_pid="$(cat "$WORK/state/escaped_hang_child_pid" 2>/dev/null || true)"
  case "$escaped_cleanup_pid" in
    ''|*[!0-9]*) return 0 ;;
  esac
  # Same ownership re-proof as the wrapper reaper: this pid was cached earlier and the
  # case may already have killed it, so by the time an abort runs this trap the number
  # can belong to someone else. The descendant setsid's away from the wrapper's group but
  # keeps this run's state path in its argv, which is what identifies it.
  case "$(ps -o command= -p "$escaped_cleanup_pid" 2>/dev/null || true)" in
    *"$WORK/"*|*"$WORK_REAL/"*) kill -KILL "$escaped_cleanup_pid" 2>/dev/null || true ;;
  esac
}
# The controller starts every reviewer wrapper with start_new_session=True, so each
# sits in its own session where no group- or terminal-directed signal reaches it, and
# several fixture behaviors deliberately ignore SIGTERM — which leaves the controller
# as the only party that reaps them on the happy path. An abort that removes the
# controller first (tree-kill, CI cancellation, host suspend) leaves them with no
# reaper at all; one such wrapper was observed alive for 39 hours with ppid=1. This is
# the suite's own reaper for that case.
#
# Two records answer "did this run start it", and the union is what the suite audits
# and reaps:
#
#   by GROUP  — every wrapper writes its process-group id under state/pgids before it
#               does anything else, and the controller starts each wrapper with
#               start_new_session, so that group holds the wrapper AND everything it
#               spawns, including a descendant whose argv names no path at all.
#   by PATH   — anything naming this run's private WORK directory. This still matters:
#               the controller itself, and any descendant that outlives its group's
#               record, is caught here.
#
# Neither alone is enough. A path-only scan misses a bare `sleep`; a pgid-only scan
# misses whatever ran before its wrapper recorded a group. Known residual boundary: a
# descendant that deliberately setsid's out of its wrapper's group AND carries no WORK
# path leaves both records — the escaped-descendant case does exactly that on purpose
# and carries its own dedicated cleanup above.
#
# The needles go through the environment, NOT through `awk -v`: `ps -e` lists this very
# awk, and an argv-passed needle makes the scanner match itself — a fresh pid every call
# that is already gone by the time anything inspects it. Measured as a false leak report
# on a clean run.
#
# Zombies are excluded: an unreaped corpse still appears in ps, and whether its parent
# has gotten around to reaping it is the OS's business, not this suite's.
prune_dead_pgid_records() {
  local pgids live_pgids pgid
  pgids="$(review_owned_pgids)"
  [ -n "$pgids" ] || return 0
  # Here-string, not a pipe: under pipefail `grep -q` exits on its match while `tr`
  # still writes the process table, `tr` takes SIGPIPE, and a live group's record
  # would be dropped as dead. Snapshot once per prune instead of once per PGID.
  # A failed or empty snapshot proves nothing dead (ps always lists this shell's own
  # group), so keep every record rather than dropping live groups before abort cleanup.
  live_pgids="$(ps -eo pgid= 2>/dev/null | tr -d ' ')" || return 0
  [ -n "$live_pgids" ] || return 0
  for pgid in $pgids; do
    grep -qx "$pgid" <<<"$live_pgids" && continue
    rm -f "$WORK/state/pgids/$pgid" 2>/dev/null || true
  done
}
# A group id is a recycled number, so the record stores the LEADER's start time and
# every read re-proves the group is still the one that registered. Three cases, and the
# middle one is why the record is trusted at all:
#   leader alive, start time matches   -> ours
#   no process holds pid == pgid       -> ours: the leader died, so anything still
#                                         carrying that group id descends from it, and
#                                         nothing can have become that group's leader
#   leader alive, start time differs   -> the number was recycled; drop the record and
#                                         never signal that group
# REPORTING may be broad; SIGNALLING may only be what identity proves. That split is
# the structural answer to a class of narrowing objections about recycled group ids,
# and it is deliberate rather than a compromise: on a shared gate a false leak REPORT
# costs a red run, while a false SIGNAL kills a stranger's process group.
#
#   verified  — a process still holds pid == pgid and its start time matches the record.
#               The group is provably ours: report AND signal it.
#   leaderless— nothing holds pid == pgid. Anything still carrying the id is most likely
#               our dead leader's descendant, but the id could also have been recycled by
#               a process that led a group and exited while its children ran on. Report
#               it, never signal it.
#   recycled  — a leader exists with a different start time. Drop the record entirely.
review_owned_pgids() {   # $1: "verified" to exclude leaderless records
  local pgid_file pgid recorded_start current_start leader_command leader_owned
  for pgid_file in "$WORK"/state/pgids/*; do
    [ -e "$pgid_file" ] || continue
    pgid="${pgid_file##*/}"
    case "$pgid" in ''|*[!0-9]*) continue ;; esac
    current_start="$(ps -o lstart= -p "$pgid" 2>/dev/null || true)"
    if [ -z "$current_start" ]; then
      [ "${1:-}" = "verified" ] && continue
      printf '%s\n' "$pgid"
      continue
    fi
    recorded_start="$(cat "$pgid_file" 2>/dev/null || true)"
    leader_command="$(ps -o command= -p "$pgid" 2>/dev/null || true)"
    # Start time alone is second-granular, so a pid recycled inside the same second would
    # match. The leader of one of our groups is always a wrapper, and a wrapper's command
    # line names this run's private WORK path — require both. Matched with `case` rather
    # than a regex so the path needs no escaping.
    leader_owned=0
    case "$leader_command" in
      *"$WORK/"*|*"$WORK_REAL/"*) leader_owned=1 ;;
    esac
    if [ "$current_start" != "$recorded_start" ] || [ "$leader_owned" != 1 ]; then
      rm -f "$pgid_file" 2>/dev/null || true
      continue
    fi
    printf '%s\n' "$pgid"
  done
}
# The escaped-descendant fixture deliberately setsid's out of its wrapper's group and
# carries no WORK path, so it is invisible to both records above — the one member of the
# residual boundary this suite actually knows the pid of. Its own case kills it inline
# and the EXIT trap kills it again, but neither is what PROVES it is gone: read the pid
# the fixture recorded, so a cleanup that silently stops working is caught here instead
# of leaving a detached process the exit assertion cannot see.
review_escaped_descendant_alive() {
  local pid
  local record start
  record="$(cat "$WORK/state/audit/escaped_pid" 2>/dev/null || true)"
  pid="${record%% *}"
  case "$pid" in ''|*[!0-9]*) return 0 ;; esac
  start="$(ps -o lstart= -p "$pid" 2>/dev/null || true)"
  [ -n "$start" ] || return 0
  # The record carries the descendant's start time for the same reason every other
  # ownership check here does: a bare pid outlives its process and a recycled one would
  # be reported as this suite's leak.
  [ "$start" = "${record#* }" ] || return 0
  case "$(ps -o stat= -p "$pid" 2>/dev/null || true)" in
    *Z*) return 0 ;;
  esac
  printf '%s\n' "$pid"
}
review_harness_pids_by_path() {
  ps -eo pid=,stat=,command= 2>/dev/null |
    REVIEW_WORK_DIR="$WORK/" REVIEW_WORK_DIR_REAL="$WORK_REAL/" \
    awk 'BEGIN { a = ENVIRON["REVIEW_WORK_DIR"]; b = ENVIRON["REVIEW_WORK_DIR_REAL"] }
         (index($0, a) || index($0, b)) && $2 !~ /Z/ { print $1 }'
}
review_harness_pids_alive() {
  {
    review_escaped_descendant_alive
    review_harness_pids_by_path
    review_owned_pgids | while read -r owned_pgid; do
      ps -eo pid=,pgid=,stat= 2>/dev/null |
        awk -v want="$owned_pgid" '$2 == want && $3 !~ /Z/ { print $1 }'
    done
  } | sort -un
}
# Irreducible residual, stated rather than patched further: every ownership proof here is
# a `ps` read followed by a `kill`, and nothing in a shell binds the two — a group or pid
# that dies in that gap and is recycled would receive the signal. Successive review rounds
# can always name a narrower instance of this window; what the code can do is prove
# ownership as late as possible (which it does, immediately before each signal) and keep
# the dangerous half narrow: only groups with a verified live leader are signalled, and a
# leaderless record is reported but never signalled.
reap_review_wrappers() {
  local pid pgid
  # Groups first, so a wrapper's descendants go with it rather than being re-parented
  # into a second pass that no longer recognises them.
  for pgid in $(review_owned_pgids verified); do
    kill -KILL -"$pgid" 2>/dev/null || true
  done
  # By pid, and only for pids the PATH scan just matched: a pid known solely through a
  # leaderless group record is reported, not signalled. Re-prove ownership immediately
  # before signalling — the scan above is already history, and a pid that exited in
  # between is a number the OS hands to someone else.
  for pid in $(review_harness_pids_by_path); do
    case "$(ps -o command= -p "$pid" 2>/dev/null || true)" in
      *"$WORK/"*|*"$WORK_REAL/"*) : ;;
      *) continue ;;
    esac
    kill -KILL -"$pid" 2>/dev/null || true
    kill -KILL "$pid" 2>/dev/null || true
  done
}
trap 'cleanup_escaped_descendant; reap_review_wrappers; rm -rf "$WORK"' EXIT
# `exit` runs the EXIT trap above, so the abort paths reuse one cleanup body. Without
# these, an interrupted run leaves the wrappers behind: that is the defect this
# guards, and EXIT alone never fires on a signal.
trap 'exit 130' INT
trap 'exit 143' TERM HUP
fails=0

mkdir -p "$WORK/harness/scripts" "$WORK/state" "$WORK/repo" "$WORK/empty-registry" "$WORK/git-template-repo"
env -u GIT_DIR -u GIT_WORK_TREE -u GIT_IMPLICIT_WORK_TREE -u GIT_INDEX_FILE \
  -u GIT_COMMON_DIR -u GIT_NAMESPACE -u GIT_OBJECT_DIRECTORY \
  -u GIT_ALTERNATE_OBJECT_DIRECTORIES -u GIT_TEMPLATE_DIR \
  git -C "$WORK/git-template-repo" init -q
env -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE -u GIT_COMMON_DIR \
  git -C "$WORK/git-template-repo" config user.name 'Review Gate Test'
env -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE -u GIT_COMMON_DIR \
  git -C "$WORK/git-template-repo" config user.email 'review-gate@example.invalid'
init_git_from_template() {
  mkdir -p "$1"
  rm -rf "$1/.git"
  cp -R "$WORK/git-template-repo/.git" "$1/.git"
}
cp "$DIR/review_gate.sh" "$DIR/review_gate.py" "$DIR/review_gate_egress.py" "$DIR/review_gate_packet.py" \
  "$DIR/review_gate_clients.py" "$DIR/review_gate_process.py" "$DIR/git_env.py" \
  "$DIR/reviewer_identity.py" "$DIR/review_receipt.py" "$DIR/review_diff_clients.py" \
  "$DIR/review_diff_acp.py" "$DIR/concern_excerpt.py" "$DIR/verify_native_skill_binding.py" \
  "$WORK/harness/scripts/"
# The controller drives Codex through its adapter (review_diff_clients.py), so
# Codex is a fake CLI on PATH with a private source home, never the user's.
python3 "$DIR/test_codex_packet.py" --write-fake "$WORK/harness/bin"
mkdir -p "$WORK/codex-source" "$WORK/cache"
printf 'model = "gpt-test"\n' >"$WORK/codex-source/config.toml"
printf '{"tokens":{"access":"seeded"}}' >"$WORK/codex-source/auth.json"
export PATH="$WORK/harness/bin:$PATH" CODEX_HOME="$WORK/codex-source" XDG_CACHE_HOME="$WORK/cache"
unset FAKE_CODEX_BEHAVIOR FAKE_CODEX_STATE
cp "$DIR/../SKILL.md" "$WORK/harness/SKILL.md"
mkdir -p "$WORK/testing-strategy/references" "$WORK/python-service-dev" "$WORK/terminal-cli-dev" \
  "$WORK/app-cross-platform-dev" "$WORK/go-microservice-dev" "$WORK/web-react-dev" \
  "$WORK/typescript-dev" "$WORK/no-typescript-registry/web-react-dev"
printf '%s\n' '# TypeScript Dev' >"$WORK/typescript-dev/SKILL.md"
printf '%s\n' '# Web React Dev' >"$WORK/no-typescript-registry/web-react-dev/SKILL.md"
printf '%s\n' '# Testing Strategy' >"$WORK/testing-strategy/SKILL.md"
printf '%s\n' '# Focused Tests' >"$WORK/testing-strategy/references/focused-tests.md"
printf '%s\n' '# Python Service Dev' >"$WORK/python-service-dev/SKILL.md"
printf '%s\n' '# Terminal CLI Dev' >"$WORK/terminal-cli-dev/SKILL.md"
printf '%s\n' '# App Cross Platform Dev' >"$WORK/app-cross-platform-dev/SKILL.md"
printf '%s\n' '# Go Microservice Dev' >"$WORK/go-microservice-dev/SKILL.md"
printf '%s\n' '# Web React Dev' >"$WORK/web-react-dev/SKILL.md"

PYTHONPATH="$WORK/harness/scripts" python3 - "$WORK" <<'PY'
from pathlib import Path
import sys

from review_gate import candidate_paths_from_packet, decode_git_c_path, derive_owner_selection

registry = Path(sys.argv[1])
packet = (
    b'diff --git "a/services/my file.py" "b/services/my file.py"\n'
    b'--- "a/services/my file.py"\n'
    b'+++ "b/services/my file.py"\n'
    b'@@ -1 +1 @@\n'
    b'--- a/skills/fake-owner/SKILL.md\n'
    b'+++ b/skills/fake-owner/SKILL.md\n'
    b'diff --git "a/services/caf\\303\\251.py" "b/services/caf\\303\\251.py"\n'
    + (
        'diff --git "a/services/caf\N{LATIN SMALL LETTER E WITH ACUTE} file.py" '
        '"b/services/caf\N{LATIN SMALL LETTER E WITH ACUTE} file.py"\n'
    ).encode()
)
paths = candidate_paths_from_packet(packet)
assert "services/my file.py" in paths, paths
assert "services/caf\N{LATIN SMALL LETTER E WITH ACUTE}.py" in paths, paths
assert "services/caf\N{LATIN SMALL LETTER E WITH ACUTE} file.py" in paths, paths
assert decode_git_c_path(
    '"caf\N{LATIN SMALL LETTER E WITH ACUTE} file\\\\name.md"', strict_utf8=True
) == "caf\N{LATIN SMALL LETTER E WITH ACUTE} file\\name.md"
assert decode_git_c_path('"caf\\303\\251.md"', strict_utf8=True) == "caf\N{LATIN SMALL LETTER E WITH ACUTE}.md"
assert decode_git_c_path('"python\\x2descape.md"', strict_utf8=True) is None
assert decode_git_c_path('"bad\\377.md"', strict_utf8=True) is None
assert decode_git_c_path('"bad\\400.md"', strict_utf8=True) is None
assert decode_git_c_path('"bad\\777.md"', strict_utf8=True) is None
assert "skills/fake-owner/SKILL.md" not in paths, paths
assert not any(
    row["skill"] == "README.md"
    for row in derive_owner_selection(["skills/README.md"], registry)
)
assert not derive_owner_selection(["service.py", "tests/test_service.py"], registry / "empty-registry")
assert any(
    row["skill"] == "testing-strategy"
    for row in derive_owner_selection(
        ["skills/testing-strategy/references/focused-tests.md"], registry
    )
)
def suffix_owners(name, root=registry):
    return {row["skill"] for row in derive_owner_selection([f"src/{name}"], root)}

# A TypeScript suffix proves the language, not the runtime: .ts/.mts/.cts on
# Node.js, Deno or a library is not React, while .tsx carries JSX.
for name in ("service.ts", "module.mts", "module.cts", "types.d.ts", "LEGACY.TS"):
    assert suffix_owners(name) == {"typescript-dev"}, (name, suffix_owners(name))
assert suffix_owners("View.tsx") == {"typescript-dev", "web-react-dev"}, suffix_owners("View.tsx")
# JavaScript reaches the type layer only under checkJs, which a suffix cannot show.
for name in ("a.js", "a.mjs", "a.cjs", "A.jsx", "A.vue"):
    assert suffix_owners(name) == {"web-react-dev"}, (name, suffix_owners(name))
no_ts = registry / "no-typescript-registry"
assert suffix_owners("View.tsx", no_ts) == {"web-react-dev"}, suffix_owners("View.tsx", no_ts)
assert suffix_owners("service.ts", no_ts) == set(), suffix_owners("service.ts", no_ts)
for suffix in (".cjs", ".js", ".jsx", ".mjs", ".tsx", ".vue"):
    assert any(
        row["skill"] == "web-react-dev"
        for row in derive_owner_selection([f"src/component{suffix}"], registry)
    ), suffix

# A single-concern profile (challenge mode) has one slot, so the concern id
# carries no coverage information. A reviewer that names that slot after the
# supplied focus instead of echoing the profile id is still a complete answer;
# rejecting it loses a valid review round to model-output jitter.
from review_gate import normalize_concern_results

single = [{"id": "challenge_focus", "title": "focus"}]
conclusion = "The release path drops an outcome when the caller is cancelled mid-hook."
renamed = normalize_concern_results(
    {"concern_results": [{"concern": "any_remaining_defect", "conclusion": conclusion}]},
    single,
    synthetic_slot=True,
)
assert renamed == [{"concern": "challenge_focus", "conclusion": conclusion}], renamed
echoed = normalize_concern_results(
    {"concern_results": [{"concern": "challenge_focus", "conclusion": conclusion}]},
    single,
    synthetic_slot=True,
)
assert echoed == [{"concern": "challenge_focus", "conclusion": conclusion}], echoed

# The relaxation is scoped to one slot in and one slot out: it must not let a
# multi-concern profile pass with partial coverage, and must not accept two
# results against a single-concern profile.
multi = [{"id": "correctness", "title": "c"}, {"id": "safety", "title": "s"}]
# synthetic_slot=True on purpose. With the flag off this exercises only the
# pre-existing set comparison, so it would stay green if the branch ever stopped
# requiring exactly one concern — which is the escape hatch it is named for. The
# flag is what makes the assertion reach the new code.
assert (
    normalize_concern_results(
        {"concern_results": [{"concern": "correctness", "conclusion": conclusion}]},
        multi,
        synthetic_slot=True,
    )
    is None
)
assert (
    normalize_concern_results(
        {
            "concern_results": [
                {"concern": "a", "conclusion": conclusion},
                {"concern": "b", "conclusion": conclusion},
            ]
        },
        single,
        synthetic_slot=True,
    )
    is None
)
# Every substantive check still applies to the renamed single result, not just the
# length floor: the branch runs after the per-item loop, so a renamed result must
# not become a way past placeholder, over-length, malformed-value, or duplicate-id
# rejection.
assert (
    normalize_concern_results(
        {"concern_results": [{"concern": "whatever", "conclusion": "too short"}]},
        single,
        synthetic_slot=True,
    )
    is None
), "a renamed result must still fail the length floor"
assert (
    normalize_concern_results(
        {"concern_results": [{"concern": "whatever", "conclusion": "No issues were found here."}]},
        single,
        synthetic_slot=True,
    )
    is None
), "a renamed result must still fail placeholder rejection"
assert (
    normalize_concern_results(
        {"concern_results": [{"concern": "whatever", "conclusion": "x" * 2001}]},
        single,
        synthetic_slot=True,
    )
    is None
), "a renamed result must still fail the length ceiling"
assert (
    normalize_concern_results(
        {"concern_results": [{"concern": 17, "conclusion": conclusion}]},
        single,
        synthetic_slot=True,
    )
    is None
), "a non-string concern value must still be rejected"
assert (
    normalize_concern_results(
        {"concern_results": [{"concern": "a", "conclusion": conclusion}, {"concern": "a", "conclusion": conclusion}]},
        single,
        synthetic_slot=True,
    )
    is None
), "duplicate ids must be rejected in the loop, never collapsed into one slot"
for blank in ("", "   "):
    assert (
        normalize_concern_results(
            {"concern_results": [{"concern": blank, "conclusion": conclusion}]},
            single,
            synthetic_slot=True,
        )
        is None
    ), "an empty or whitespace-only concern id is structurally broken output, not a rename"

# Accepting any id made it an unbounded reviewer-controlled string that reaches
# the result verbatim through the attempt record. Bounded by shape, not by
# spelling: length and control characters, nothing about which words are allowed.
from review_gate import MAX_CONCERN_ID_LENGTH

for oversized in ("x" * (MAX_CONCERN_ID_LENGTH + 1), "y" * 100000):
    assert (
        normalize_concern_results(
            {"concern_results": [{"concern": oversized, "conclusion": conclusion}]},
            single,
            synthetic_slot=True,
        )
        is None
    ), f"an id of {len(oversized)} characters must not reach the record"
assert (
    normalize_concern_results(
        {"concern_results": [{"concern": "x" * MAX_CONCERN_ID_LENGTH, "conclusion": conclusion}]},
        single,
        synthetic_slot=True,
    )
    == [{"concern": "challenge_focus", "conclusion": conclusion}]
), "the bound is a ceiling, not an off-by-one rejection at the limit"
# One per rejected category, not a list of remembered codepoints: C0 and DEL
# (Cc), NEL (Cc above C0 — the one that walked through the first attempt),
# zero-width space and BOM (Cf), a lone surrogate (Cs), private use (Co),
# unassigned (Cn), and the line and paragraph separators (Zl, Zp).
for control in (
    "focus\x00slug", "focus\nslug", "focus\rslug", "focus\x1bslug", "focus\x7fslug",
    "focus\x85slug", "focus\u200bslug", "focus\ufeffslug", "focus\ud800slug",
    "focus\ue000slug", "focus\u0378slug", "focus\u2028slug", "focus\u2029slug",
):
    assert (
        normalize_concern_results(
            {"concern_results": [{"concern": control, "conclusion": conclusion}]},
            single,
            synthetic_slot=True,
        )
        is None
    ), f"a control character in an id must be rejected: {control!r}"
assert (
    normalize_concern_results(
        {"concern_results": [{"concern": "a_focus_shaped_slug", "conclusion": conclusion}]},
        single,
        synthetic_slot=True,
    )
    == [{"concern": "challenge_focus", "conclusion": conclusion}]
), "the bound must not re-reject the ordinary renamed slug this change exists to accept"
# The id that broke the ceiling in the field, verbatim. A focus is a sentence,
# so its slug is that sentence: this one is 133 characters and the first
# ceiling was 128, which lost a complete verdict to invalid_model_output — the
# failure the relaxation exists to prevent, reintroduced by its own guard.
field_slug = (
    "ways_a_registered_cleanup_could_be_skipped_run_twice_or_leak_a_resource_"
    "when_the_request_is_cancelled_times_out_or_the_handler_raises"
)
assert len(field_slug) > 128, len(field_slug)
assert (
    normalize_concern_results(
        {"concern_results": [{"concern": field_slug, "conclusion": conclusion}]},
        single,
        synthetic_slot=True,
    )
    == [{"concern": "challenge_focus", "conclusion": conclusion}]
), "a focus-sentence slug must fit under the ceiling"
assert (
    normalize_concern_results(
        {"concern_results": [{"concern": "\u53d6\u6d88\u8def\u5f84", "conclusion": conclusion}]},
        single,
        synthetic_slot=True,
    )
    == [{"concern": "challenge_focus", "conclusion": conclusion}]
), "the rule bounds shape, not vocabulary: letters in any script are text"
# The positive half. A rejected-category list is still a denylist: a round
# reached past it with an id of nothing but combining marks — visually empty,
# every character structurally legal. An id must carry a letter or a digit.
for markup_only in ("\ufe0f", "\u0301", "\u0301\u0302", "---", "___", "..."):
    assert (
        normalize_concern_results(
            {"concern_results": [{"concern": markup_only, "conclusion": conclusion}]},
            single,
            synthetic_slot=True,
        )
        is None
    ), f"an id with no letter or digit must be rejected: {markup_only!r}"
assert (
    normalize_concern_results(
        {"concern_results": [{"concern": "r\u0301esum\u0301e_slug", "conclusion": conclusion}]},
        single,
        synthetic_slot=True,
    )
    == [{"concern": "challenge_focus", "conclusion": conclusion}]
), "combining marks alongside letters are ordinary text, not a rejection"
# The bound applies to reviewer-chosen ids, not to ids the controller itself
# put in the profile. A profile carrying an unusual required id must still
# match a reply that echoes it exactly, or the gate rejects its own contract.
for controller_id in ("z" * (MAX_CONCERN_ID_LENGTH + 1), "---", "\u0301"):
    assert normalize_concern_results(
        {"concern_results": [{"concern": controller_id, "conclusion": conclusion}]},
        [{"id": controller_id, "description": "a controller-owned concern"}],
        synthetic_slot=False,
    ) == [{"concern": controller_id, "conclusion": conclusion}], (
        f"an exact match on a controller-owned id is exempt from the shape bound: {controller_id!r}"
    )

# The relaxation rests on challenge mode's slot naming no review dimension, so it
# applies only there. Inside that slot the id is accepted as-is, including forms
# that resemble a dimension name: distinguishing those would be a denylist over an
# open set of spellings, and it cannot detect the thing it appears to protect
# against, since a model answering the wrong question can still label it correctly.
for alias in ("any_remaining_defect", "challenge_focus", " safety ", "tests-evidence", "safety."):
    assert normalize_concern_results(
        {"concern_results": [{"concern": alias, "conclusion": conclusion}]}, single, synthetic_slot=True
    ) == [{"concern": "challenge_focus", "conclusion": conclusion}], alias

# The closed guard is the scoping: a one-item profile whose id IS a review
# dimension gets no relaxation, so a result answering a different dimension can
# never be recorded as coverage of it.
semantic_slot = [{"id": "safety", "title": "safety"}]
assert (
    normalize_concern_results(
        {"concern_results": [{"concern": "tests_evidence", "conclusion": conclusion}]},
        semantic_slot,
        synthetic_slot=False,
    )
    is None
), "a semantic one-item profile must not accept another dimension's result"

# The relaxation is told by the construction site, so the same one-item profile
# gets no relaxation when that fact is absent.
assert (
    normalize_concern_results(
        {"concern_results": [{"concern": "invented", "conclusion": conclusion}]},
        single,
        synthetic_slot=False,
    )
    is None
), "without the synthetic-slot fact a mismatched id is not an alias"
assert (
    normalize_concern_results(
        {"concern_results": [{"concern": "invented", "conclusion": conclusion}]},
        single,
    )
    is None
), "the default must not enable the relaxation"

# The flag is a statement by the construction site, not something this function
# re-derives, so it is trusted here. What keeps it honest lives in
# freeze_review_profile: it is set only on the branch that builds the challenge
# slot, and cleared again when a high-risk run appends a second concern. The
# assertions below therefore pin the untold case, which is the one this function
# owns.
assert (
    normalize_concern_results(
        {"concern_results": [{"concern": "tests_evidence", "conclusion": conclusion}]},
        semantic_slot,
        synthetic_slot=False,
    )
    is None
), "a profile not declared synthetic gets strict matching"
assert normalize_concern_results(
    {"concern_results": [{"concern": "safety", "conclusion": conclusion}]},
    semantic_slot,
    synthetic_slot=False,
) == [{"concern": "safety", "conclusion": conclusion}], "exact matching is unaffected"

# The told case: the rule that decides the flag, exercised directly so the
# construction site and this contract cannot drift apart.
from review_gate import builds_synthetic_slot

assert builds_synthetic_slot("challenge", False) is True
assert builds_synthetic_slot("challenge", True) is False, "a high-risk run appends a second concern"
for other in ("review", "complete", "consult"):
    assert builds_synthetic_slot(other, False) is False, other
    assert builds_synthetic_slot(other, True) is False, other
assert normalize_concern_results(
    {"concern_results": [{"concern": "safety", "conclusion": conclusion}]},
    semantic_slot,
    synthetic_slot=False,
) == [{"concern": "safety", "conclusion": conclusion}], "an exact match still passes"

# What the id check never did: a challenge round objected that the relaxation
# lets an answer to some other question be recorded as satisfying the focus.
# It does, and so did strict matching — the required ids are stated in the
# packet, so echoing one costs a reviewer nothing and buys no topical
# guarantee. Pinned from the strict side, with synthetic_slot=False, so the
# demonstration cannot be waved off as a property of the new branch: an
# unrelated conclusion is accepted whenever the id matches. Nothing here reads
# the conclusion's subject, and no id rule could. The gate records the focus
# string beside the conclusion so the pairing stays auditable; judging whether
# the answer fits the question is the reader's, and it is unchanged by this
# candidate.
off_focus = "The retry loop reuses one idempotency key across attempts."
assert normalize_concern_results(
    {"concern_results": [{"concern": "challenge_focus", "conclusion": off_focus}]},
    [{"id": "challenge_focus", "description": "does cancellation drop an outcome?"}],
    synthetic_slot=False,
) == [{"concern": "challenge_focus", "conclusion": off_focus}], (
    "strict matching accepts an off-focus conclusion under the literal id"
)

assert any(
    row["skill"] == "go-microservice-dev"
    for row in derive_owner_selection(["cmd/service.go"], registry)
)
assert any(
    row["skill"] == "app-cross-platform-dev"
    for row in derive_owner_selection(["lib/screen.dart"], registry)
)
PY
if [ "$?" -ne 0 ]; then
  printf 'FAIL - owner path extraction handles quoted paths and non-skill registry files\n' >&2
  exit 1
fi

PYTHONPATH="$WORK/harness/scripts" python3 - "$WORK" <<'PY'
from pathlib import Path
import sys
import unicodedata

from review_gate import (
    _validate_untracked_path_text,
    GateError,
    candidate_paths_from_packet,
    derive_owner_selection,
    render_untracked_file,
)

registry = Path(sys.argv[1])
probe = registry / "untracked-path-probe"
probe.write_text("probe\n", encoding="utf-8")
metadata = probe.stat()
probe.unlink()

relative_paths = (
    "skills/testing-strategy/references/café.py",
    "skills/testing-strategy/references/emoji-🚀.py",
    "skills/testing-strategy/references/space name.py",
    'skills/testing-strategy/references/quote"name.py',
    "skills/testing-strategy/references/back\\slash.py",
)
for relative in relative_paths:
    packet = render_untracked_file(relative, b"print('ok')\n", metadata)
    paths = candidate_paths_from_packet(packet)
    assert paths == [relative], (relative, paths, packet)

for codepoint in range(sys.maxunicode + 1):
    character = chr(codepoint)
    if unicodedata.category(character) not in {"Cc", "Zl", "Zp"}:
        continue
    try:
        _validate_untracked_path_text(f"before{character}after.py")
    except GateError as exc:
        assert "control-character" in exc.reason, (codepoint, exc.reason)
    else:
        raise AssertionError(f"transport control U+{codepoint:04X} was accepted")

owners = {
    row["skill"]
    for row in derive_owner_selection([relative_paths[0]], registry)
}
assert {"python-service-dev", "testing-strategy"}.issubset(owners), owners

try:
    render_untracked_file(
        "skills/testing-strategy/references/non-utf8-\udcff.py",
        b"print('ok')\n",
        metadata,
    )
except GateError as exc:
    assert exc.reason_code == "invalid_input", exc.reason_code
    assert "non-UTF-8 untracked path" in exc.reason, exc.reason
else:
    raise AssertionError("surrogate-bearing untracked path did not fail closed")
PY
if [ "$?" -ne 0 ]; then
  printf 'FAIL - untracked path rendering round-trips Unicode, quoting, and owner routing\n' >&2
  exit 1
fi

cat >"$WORK/harness/scripts/claude_review.sh" <<'CLAUDE_STUB'
#!/usr/bin/env bash
set -u
state="$REVIEW_GATE_TEST_STATE"
# Record this wrapper's process GROUP before anything else. The suite reaps and audits
# by group, not by pid: a descendant started from here can carry an argv that names no
# path under WORK (a bare `sleep`), and a pid-keyed record would name only the wrapper
# while the group is what actually holds everything this wrapper spawned.
review_pgid="$(ps -o pgid= -p $$ 2>/dev/null | tr -d ' ')"
case "$review_pgid" in
  ''|*[!0-9]*) : ;;
  *)
    mkdir -p "$state/pgids" 2>/dev/null &&
      ps -o lstart= -p "$review_pgid" 2>/dev/null >"$state/pgids/$review_pgid" 2>/dev/null
    ;;
esac
mode="$1"
shift
diff_file=""
profile_file=""
skill_registry_root=""
review_skills=""
host_attempted=0
while [ "$#" -gt 0 ]; do
  case "$1" in
    --diff-file) diff_file="$2"; shift 2 ;;
    --review-profile-file) profile_file="$2"; shift 2 ;;
    --skill-registry-root) skill_registry_root="$2"; shift 2 ;;
    --review-skill) review_skills="${review_skills}${review_skills:+ }$2"; shift 2 ;;
    --timeout) printf '%s\n' "$2" >"$state/claude_timeout"; shift 2 ;;
    --host-remediation-attempted) host_attempted=1; shift ;;
    *) shift ;;
  esac
done
printf '%s\n' "$skill_registry_root" >"$state/claude_skill_registry_root"
printf '%s\n' "$review_skills" >"$state/claude_review_skills"
printf '%s\n' claude >>"$state/client_sequence"
printf '%s\n' "$mode" >"$state/claude_mode"
hash_out="$(shasum -a 256 "$diff_file")"
printf '%s\n' "${hash_out%% *}" >"$state/claude_hash"
cp "$diff_file" "$state/claude_packet"
hash_out="$(shasum -a 256 "$profile_file")"
printf '%s\n' "${hash_out%% *}" >"$state/claude_profile_hash"
cp "$profile_file" "$state/claude_profile"
behavior="$(cat "$state/claude_behavior")"
concern_results='[]'
case "$behavior" in
  passed|missing_wording_boundary|missing_binding|passed_slow|placeholder_coverage|extra_coverage|findings)
    concern_results="$(jq -cr --arg b "$behavior" '[.required_concerns[] | select(($b == "missing_wording_boundary" and .id == "wording_only_boundary") | not) | {concern: .id, conclusion: (if $b == "placeholder_coverage" then "no issues were found here" else ("Checked " + .id + " against the frozen candidate.") end)}]' "$profile_file")"
    ;;
esac
native_skill_binding="not_requested"
[ -z "$review_skills" ] || native_skill_binding="established"
case "$behavior" in
  passed) printf '{"mode":"%s","native_skill_binding":"%s","concern_results":%s,"findings":[]}\n' "$mode" "$native_skill_binding" "$concern_results"; exit 0 ;;
  missing_wording_boundary) printf '{"mode":"%s","native_skill_binding":"%s","concern_results":%s,"findings":[]}\n' "$mode" "$native_skill_binding" "$concern_results"; exit 0 ;;
  missing_binding) printf '{"mode":"%s","concern_results":%s,"findings":[]}\n' "$mode" "$concern_results"; exit 0 ;;
  passed_slow)
    sleep 5
    printf '{"mode":"%s","native_skill_binding":"%s","concern_results":%s,"findings":[]}\n' "$mode" "$native_skill_binding" "$concern_results"
    exit 0
    ;;
  placeholder_coverage) printf '{"mode":"%s","native_skill_binding":"%s","concern_results":%s,"findings":[]}\n' "$mode" "$native_skill_binding" "$concern_results"; exit 0 ;;
  missing_coverage) printf '{"mode":"%s","findings":[]}\n' "$mode"; exit 0 ;;
  partial_coverage) printf '{"mode":"%s","concern_results":[{"concern":"correctness","conclusion":"Only one concern was checked."}],"findings":[]}\n' "$mode"; exit 0 ;;
  renamed_concern) printf '{"mode":"%s","native_skill_binding":"%s","concern_results":[{"concern":"a_focus_shaped_slug","conclusion":"The release path drops an outcome when the caller is cancelled."}],"findings":[]}\n' "$mode" "$native_skill_binding"; exit 0 ;;
  oversized_concern_id)
    printf -v long_id '%600s' ''
    long_id="${long_id// /x}"
    printf '{"mode":"%s","native_skill_binding":"%s","concern_results":[{"concern":"%s","conclusion":"The release path drops an outcome when the caller is cancelled."}],"findings":[]}\n' "$mode" "$native_skill_binding" "$long_id"
    exit 0 ;;
  extra_coverage)
    extra_results="${concern_results%]}, {\"concern\":\"invented\",\"conclusion\":\"An unrequested concern was injected.\"}]"
    printf '{"mode":"%s","concern_results":%s,"findings":[]}\n' "$mode" "$extra_results"
    exit 0 ;;
  findings) printf '{"mode":"%s","native_skill_binding":"%s","concern_results":%s,"findings":[{"severity":"P1","file":"x","line":1,"failure_path":"breaks","smallest_fix":"fix"}]}\n' "$mode" "$native_skill_binding" "$concern_results"; exit 0 ;;
  quota) printf '{"mode":"%s","status":"inconclusive","reason":"quota","reason_code":"quota","fallback_eligible":true,"next_action":"fallback"}\n' "$mode"; exit 2 ;;
  quota_slow)
    sleep 2
    printf '{"mode":"%s","status":"inconclusive","reason":"quota","reason_code":"quota","fallback_eligible":true,"next_action":"fallback"}\n' "$mode"
    exit 2
    ;;
  hang)
    trap '' TERM
    (
      trap '' TERM
      printf '%s\n' "$BASHPID" >"$state/hang_child_pid"
      printf '%s\n' "$$" >"$state/claude_hang_started"
      # Bounded, like the escaped-descendant fixture below: this must outlive every
      # budget any case gives it (largest is --total-timeout 50) so the controller's
      # kill is what ends it, but it must NOT be unbounded. When an abort removes the
      # controller before its timeout path runs, nothing else can signal this process
      # group — it is TERM-immune and lives in its own session — so an unbounded loop
      # is a wrapper that survives for days. Measured before this bound: 39 hours.
      hang_left="${REVIEW_GATE_TEST_HANG_SECONDS:-300}"
      hang_bound="$hang_left"
      while [ "$hang_left" -gt 0 ]; do sleep 1; hang_left=$((hang_left-1)); done
      # Record that the BOUND is what ended this process. Nothing else writes this file,
      # and a signalled process never reaches the line, so its presence is a fact about
      # which code path ran rather than an observation of when. The abort probe reads it
      # to tell "the fixture's own bound expired" apart from "some reaper got here first"
      # — a distinction it used to make by checking whether the process was still alive
      # at one instant, which a corpse awaiting reaping answers wrongly.
      printf '%s\n' "$hang_bound" >"$state/claude_hang_bound_reached"
    ) &
    wait "$!"
    ;;
  escaped_hang)
    trap '' TERM
    printf '%s\n' "$$" >"$state/escaped_hang_wrapper_pid"
    # Sleeps far longer than any plausible run of this case: the test proves the
    # envelope did not wait for these pipes by observing that this descendant is
    # STILL ALIVE when the gate returns, so its lifetime must not be a deadline
    # the runner can race. The caller kills it as soon as it has read that.
    # Heartbeat rather than one opaque sleep: when this descendant turns up missing,
    # "gone" alone cannot separate a controller that killed it from one that never
    # let it detach. The beat file records the post-setsid identity once and then a
    # liveness stamp, so the failure diagnostic can say whether it ever escaped its
    # wrapper's session and how long it survived after that.
    python3 - "$state/escaped_hang_child_pid" "$state/escaped_hang_child_beat" "$state/escaped_gate_returned" <<'PY' &
import os
from pathlib import Path
import signal
import sys
import time

os.setsid()
signal.signal(signal.SIGTERM, signal.SIG_IGN)
pid_path = Path(sys.argv[1])
beat_path = Path(sys.argv[2])
returned_path = Path(sys.argv[3])
started = time.monotonic()
witnessed = 0
# Deliberately not `ppid=`: it carries `pid=` as a substring, and the shell-side
# suffix-strip parse would then read the PARENT's pid and compare the wrong number.
identity = "pid=%d sid=%d pgid=%d parent=%d" % (
    os.getpid(),
    os.getsid(0),
    os.getpgrp(),
    os.getppid(),
)


def beat():
    # witnessed= is the load-bearing field, and it is deliberately an observation
    # made BY this descendant rather than a clock comparison made about it: the
    # case wants "the pipes were still held when the envelope came back", and the
    # only party that can testify to that without a shared clock is the holder
    # itself, while it is still running. The caller drops the marker the instant
    # the gate returns; seeing it means this process — which still holds the
    # inherited reviewer pipes, since it never closes them — outlived that return.
    beat_path.write_text(
        "detached %s at=%d alive=%.1f witnessed=%d\n"
        % (identity, int(time.time()), time.monotonic() - started, witnessed),
        encoding="utf-8",
    )


beat()
pid_path.write_text(str(os.getpid()), encoding="utf-8")
while time.monotonic() - started < 300:
    if not witnessed and returned_path.exists():
        witnessed = 1
    beat()
    # Short enough that the window between the gate returning and this descendant
    # noticing cannot be mistaken for it having died first.
    time.sleep(0.05)
PY
    wait "$!"
    ;;
  quota_mutate)
    printf '\nmutated-by-primary\n' >>"$diff_file"
    printf '{"mode":"%s","status":"inconclusive","reason":"quota","reason_code":"quota","fallback_eligible":true,"next_action":"fallback"}\n' "$mode"
    exit 2 ;;
  auth)
    if [ "$host_attempted" = 1 ]; then
      printf '{"mode":"%s","status":"inconclusive","reason":"auth after host retry","reason_code":"auth_unavailable_after_host_retry","fallback_eligible":true,"next_action":"fallback"}\n' "$mode"
    else
      printf '{"mode":"%s","status":"inconclusive","reason":"auth path","reason_code":"auth_path_unavailable","fallback_eligible":false,"next_action":"host_retry"}\n' "$mode"
    fi
    exit 2 ;;
  legacy) printf '{"mode":"%s","status":"inconclusive","reason":"legacy result"}\n' "$mode"; exit 2 ;;
esac
exit 2
CLAUDE_STUB
chmod +x "$WORK/harness/scripts/claude_review.sh"

cat >"$WORK/harness/scripts/candidate_stub.sh" <<'CLIENT_STUB'
#!/usr/bin/env bash
set -u
state="$REVIEW_GATE_TEST_STATE"
# Same process-group record as the claude stub; the fallback clients run the same
# TERM-immune hang behaviors and leak the same way.
review_pgid="$(ps -o pgid= -p $$ 2>/dev/null | tr -d ' ')"
case "$review_pgid" in
  ''|*[!0-9]*) : ;;
  *)
    mkdir -p "$state/pgids" 2>/dev/null &&
      ps -o lstart= -p "$review_pgid" 2>/dev/null >"$state/pgids/$review_pgid" 2>/dev/null
    ;;
esac
client="$(basename "$0" _review.sh)"
mode=review
diff_file=""
profile_file=""
skill_registry_root=""
review_skills=""
host_attempted=0
implementer=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --mode) mode="$2"; shift 2 ;;
    --diff-file) diff_file="$2"; shift 2 ;;
    --review-profile-file) profile_file="$2"; shift 2 ;;
    --skill-registry-root) skill_registry_root="$2"; shift 2 ;;
    --review-skill) review_skills="${review_skills}${review_skills:+ }$2"; shift 2 ;;
    --timeout) printf '%s\n' "$2" >"$state/${client}_timeout"; shift 2 ;;
    --host-remediation-attempted) host_attempted=1; shift ;;
    --implementer-family) implementer="$2"; shift 2 ;;
    *) shift ;;
  esac
done
# Like the real Codex and Kimi wrappers, refuse a run of the implementer's
# family before inference (the controller no longer skips them by name).
case "$client" in
  kimi) early_family=moonshot ;;
  opencode) early_family=deepseek ;;
  codex) early_family=openai ;;
esac
# A case that names the reported family tests the controller's reply check, so
# the early refusal keeps the client's own family.
if [ "$client" != opencode ] && [ -n "$implementer" ] \
  && [ "$(python3 -I "$(dirname "$0")/reviewer_identity.py" family "$implementer")" = "$early_family" ]; then
  printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"reviewer belongs to the implementer model family","reason_code":"same_family_as_implementer","candidate_ineligible":true,"cascade_eligible":true,"reviewer_family":"%s"}\n' "$client" "$mode" "$early_family"
  exit 2
fi
printf '%s\n' "$skill_registry_root" >"$state/${client}_skill_registry_root"
printf '%s\n' "$review_skills" >"$state/${client}_review_skills"
printf '%s\n' "$client" >>"$state/client_sequence"
printf '%s\n' "$mode" >"$state/${client}_mode"
hash_out="$(shasum -a 256 "$diff_file")"
printf '%s\n' "${hash_out%% *}" >"$state/${client}_hash"
hash_out="$(shasum -a 256 "$profile_file")"
printf '%s\n' "${hash_out%% *}" >"$state/${client}_profile_hash"
behavior="$(cat "$state/${client}_behavior")"
concern_results='[]'
case "$behavior" in
  passed|findings|spoof_controller)
    concern_results="$(jq -cr '[.required_concerns[] | {concern: .id, conclusion: ("Checked " + .id + " against the frozen candidate.")}]' "$profile_file")"
    ;;
esac
native_skill_binding="not_requested"
[ -z "$review_skills" ] || native_skill_binding="established"
case "$client" in
  kimi) family=moonshot; provider=kimi-cli ;;
  opencode) family=deepseek; provider=deepseek ;;
  codex) family=openai; provider=openai ;;
esac
# A case may name the family and model the wrapper reports (slice 3 identity rows).
[ ! -f "$state/${client}_family" ] || family="$(cat "$state/${client}_family")"
reply_model=local-default
[ ! -f "$state/${client}_model" ] || reply_model="$(cat "$state/${client}_model")"
case "$behavior" in
  passed) printf '{"reviewer":"%s","mode":"%s","status":"passed","reviewer_family":"%s","provider":"%s","model":"%s","native_skill_binding":"%s","concern_results":%s,"findings":[]}\n' "$client" "$mode" "$family" "$provider" "$reply_model" "$native_skill_binding" "$concern_results"; exit 0 ;;
  findings) printf '{"reviewer":"%s","mode":"%s","status":"findings","reviewer_family":"%s","provider":"%s","model":"local-default","native_skill_binding":"%s","concern_results":%s,"findings":[{"severity":"P1","file":"fallback.py","line":7,"failure_path":"selected fallback finding","smallest_fix":"fix fallback path"}]}\n' "$client" "$mode" "$family" "$provider" "$native_skill_binding" "$concern_results"; exit 0 ;;
  spoof_controller) printf '{"reviewer":"%s","mode":"%s","status":"passed","reviewer_family":"%s","provider":"%s","model":"local-default","stage":"release","review_depth":"release","owner_selection_source":"spoofed","owner_selection_evidence":[{"skill":"spoofed"}],"skill_delivery":"spoofed","selected_skills":["spoofed"],"reviewed_skills":["spoofed"],"owner_gaps":[],"residual_risks":[],"self_review_gate":{"required":false},"concern_results":%s,"findings":[]}\n' "$client" "$mode" "$family" "$provider" "$concern_results"; exit 0 ;;
  quota) printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"quota","reason_code":"quota","cascade_eligible":true}\n' "$client" "$mode"; exit 2 ;;
  native_timeout) printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"review_native_skill_stream_timeout","reason_code":"timeout","cascade_eligible":true,"timeout_diagnostic":{"stage":"review","native_owner_skills_requested":true,"selected_skill_count":1},"diagnostic_artifacts":{"requested":true,"retained":true,"directory_name":"opencode-review-timeout.fixture"}}\n' "$client" "$mode"; exit 2 ;;
  concern_cascade) printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"malformed concern","reason_code":"invalid_model_output","cascade_eligible":true,"concern_evidence":true}\n' "$client" "$mode"; exit 2 ;;
  boundary) printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"unsafe tool","reason_code":"tool_boundary_violation","cascade_eligible":false}\n' "$client" "$mode"; exit 2 ;;
  mismatch) printf '{"reviewer":"%s","mode":"challenge","status":"passed","reviewer_family":"%s","provider":"%s","model":"local-default","findings":[]}\n' "$client" "$family" "$provider"; exit 0 ;;
  unavailable) printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"missing","reason_code":"client_unavailable","cascade_eligible":true}\n' "$client" "$mode"; exit 2 ;;
  oversize_inline) printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"packet_too_large_for_inline","reason_code":"capability_missing","cascade_eligible":true}\n' "$client" "$mode"; exit 2 ;;
  hang)
    trap '' TERM
    printf '%s\n' "$$" >"$state/${client}_hang_started"
    # Bounded for the same reason as the claude stub's hang: an abort that removes
    # the controller leaves this TERM-immune process with no other reaper.
    hang_left="${REVIEW_GATE_TEST_HANG_SECONDS:-300}"
    hang_bound="$hang_left"
    while [ "$hang_left" -gt 0 ]; do sleep 1; hang_left=$((hang_left-1)); done
    # Same bound-reached record as the claude stub, per client: the abort probe points
    # its two jobs at different stubs, so each stub must be able to say for itself that
    # its own bound is what ended it.
    printf '%s\n' "$hang_bound" >"$state/${client}_hang_bound_reached"
    ;;
  auth)
    if [ "$host_attempted" = 1 ]; then
      printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"auth after host retry","reason_code":"auth_unavailable_after_host_retry","cascade_eligible":true,"next_action":"fallback"}\n' "$client" "$mode"
    else
      printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"auth path","reason_code":"auth_path_unavailable","cascade_eligible":false,"next_action":"host_retry"}\n' "$client" "$mode"
    fi
    exit 2 ;;
  host_path)
    if [ "$host_attempted" = 1 ]; then
      printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"host path after retry","reason_code":"host_path_unavailable_after_host_retry","cascade_eligible":true}\n' "$client" "$mode"
    else
      printf '{"reviewer":"%s","mode":"%s","status":"inconclusive","reason":"host path","reason_code":"host_path_unavailable","cascade_eligible":false}\n' "$client" "$mode"
    fi
    exit 2 ;;
esac
exit 2
CLIENT_STUB
chmod +x "$WORK/harness/scripts/candidate_stub.sh"
for client in kimi opencode; do
  cp "$WORK/harness/scripts/candidate_stub.sh" "$WORK/harness/scripts/${client}_review.sh"
done

printf 'diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n' >"$WORK/diff.patch"
printf 'diff --git a/c b/c\n--- a/c\n+++ b/c\n@@ -1 +1 @@\n-x\n+aws_key = "AKIAIOSFODNN7EXAMPLE"\n' >"$WORK/secret-diff.patch"
awk 'BEGIN { for (i = 0; i < 180000; i++) printf "x" }' >"$WORK/large-diff.patch"
printf 'diff --git a/x b/x\0binary-tail' >"$WORK/nul-diff.patch"
cat >"$WORK/review-plan.json" <<'JSON'
{
  "intent": "Preserve the review gate safety contract while adding staged review.",
  "acceptance": ["The selected stage controls the common review focus."],
  "self_review": [
    {"concern": "correctness", "conclusion": "The candidate preserves current correctness invariants.", "evidence_refs": ["e1"]},
    {"concern": "safety", "conclusion": "The candidate preserves packet, tool, and egress boundaries.", "evidence_refs": ["e1"]},
    {"concern": "failure_paths", "conclusion": "Invalid and inconclusive paths remain fail closed.", "evidence_refs": ["e1"]},
    {"concern": "tests_evidence", "conclusion": "Focused deterministic contract tests cover the change.", "evidence_refs": ["e1"]},
    {"concern": "compatibility", "conclusion": "Existing provider routing remains backward compatible.", "evidence_refs": ["e1"]},
    {"concern": "rollout_rollback", "conclusion": "The local CLI change has a direct revert path.", "evidence_refs": ["e1"]},
    {"concern": "observability_operations", "conclusion": "The JSON envelope exposes stage and depth for diagnosis.", "evidence_refs": ["e1"]},
    {"concern": "claim_strength", "conclusion": "Each claim is scoped to the fixture it was observed on.", "evidence_refs": ["e1"]}
  ],
  "evidence": [
    {"id": "e1", "result": "Deterministic fake-wrapper contract fixture."}
  ]
}
JSON
python3 - "$WORK/review-plan.json" "$WORK/owner-review-plan.json" <<'PY'
import json
from pathlib import Path
import sys

plan = json.loads(Path(sys.argv[1]).read_text())
for row in plan["self_review"]:
    row["skill"] = (
        "testing-strategy" if row["concern"] == "tests_evidence" else "code-review"
    )
Path(sys.argv[2]).write_text(json.dumps(plan, separators=(",", ":")))
PY
sed 's/testing-strategy/python-service-dev/' \
  "$WORK/owner-review-plan.json" >"$WORK/python-owner-review-plan.json"
sed 's/testing-strategy/terminal-cli-dev/' \
  "$WORK/owner-review-plan.json" >"$WORK/shell-owner-review-plan.json"
python3 - "$WORK/owner-review-plan.json" "$WORK/language-owner-review-plan.json" <<'PY'
import json
from pathlib import Path
import sys

plan = json.loads(Path(sys.argv[1]).read_text())
for row in plan["self_review"]:
    row["skill"] = "code-review"
for row, skill in zip(
    plan["self_review"],
    ("app-cross-platform-dev", "go-microservice-dev", "typescript-dev", "web-react-dev"),
):
    row["skill"] = skill
Path(sys.argv[2]).write_text(json.dumps(plan, separators=(",", ":")))
for row in plan["self_review"]:
    if row["skill"] == "typescript-dev":
        row["skill"] = "code-review"
Path(sys.argv[2]).with_name("no-typescript-owner-review-plan.json").write_text(
    json.dumps(plan, separators=(",", ":"))
)
PY
sed 's/testing-strategy/missing-owner/' \
  "$WORK/owner-review-plan.json" >"$WORK/missing-owner-review-plan.json"
mkdir -p "$WORK/missing-entrypoint-owner"
sed 's/testing-strategy/missing-entrypoint-owner/' \
  "$WORK/owner-review-plan.json" >"$WORK/missing-entrypoint-owner-review-plan.json"
printf '%s\n' 'not a skill package' >"$WORK/file-owner"
sed 's/testing-strategy/file-owner/' \
  "$WORK/owner-review-plan.json" >"$WORK/file-owner-review-plan.json"
sed 's/testing-strategy/testing_strategy/' \
  "$WORK/owner-review-plan.json" >"$WORK/invalid-owner-review-plan.json"
python3 - "$WORK/owner-review-plan.json" \
  "$WORK/non-string-owner-review-plan.json" \
  "$WORK/empty-owner-review-plan.json" <<'PY'
import json
from pathlib import Path
import sys

source = json.loads(Path(sys.argv[1]).read_text())
for value, target in ((None, sys.argv[2]), ("", sys.argv[3])):
    plan = json.loads(json.dumps(source))
    plan["self_review"][0]["skill"] = value
    Path(target).write_text(json.dumps(plan, separators=(",", ":")))
PY
mkdir -p "$WORK/linked-owner-real"
printf '%s\n' '# Linked Owner Target' >"$WORK/linked-owner-real/SKILL.md"
ln -s "$WORK/linked-owner-real" "$WORK/linked-owner"
sed 's/testing-strategy/linked-owner/' \
  "$WORK/owner-review-plan.json" >"$WORK/linked-owner-review-plan.json"
sed 's/Preserve the review gate safety contract while adding staged review\./Preserve the review gate safety contract while changing staged review evidence./' \
  "$WORK/review-plan.json" >"$WORK/changed-review-plan.json"
sed 's/The selected stage controls the common review focus\./The selected stage controls a changed completion contract./' \
  "$WORK/review-plan.json" >"$WORK/changed-acceptance-plan.json"
cat >"$WORK/incomplete-plan.json" <<'JSON'
{"intent":"Add stages","acceptance":["Stage is recorded"],"self_review":[],"evidence":[]}
JSON
cat >"$WORK/placeholder-plan.json" <<'JSON'
{
  "intent": "Reject self-review filler before invoking a provider.",
  "acceptance": ["Every self-review conclusion carries concern-specific reasoning."],
  "self_review": [
    {"concern": "correctness", "conclusion": "Verified.", "evidence_refs": ["e1"]},
    {"concern": "safety", "conclusion": "Packet and tool boundaries remain fail closed.", "evidence_refs": ["e1"]},
    {"concern": "failure_paths", "conclusion": "Invalid and inconclusive paths remain terminal.", "evidence_refs": ["e1"]},
    {"concern": "tests_evidence", "conclusion": "A focused regression proves filler is rejected.", "evidence_refs": ["e1"]},
    {"concern": "compatibility", "conclusion": "Existing provider routing remains compatible.", "evidence_refs": ["e1"]},
    {"concern": "claim_strength", "conclusion": "No claim reaches past the filler-rejection fixture.", "evidence_refs": ["e1"]}
  ],
  "evidence": [{"id": "e1", "result": "Deterministic placeholder-validation fixture."}]
}
JSON
sed 's/Deterministic fake-wrapper contract fixture\./Verified./' \
  "$WORK/review-plan.json" >"$WORK/placeholder-evidence-plan.json"
sed 's/The candidate preserves current correctness invariants\./No problems found./' \
  "$WORK/review-plan.json" >"$WORK/low-information-self-review-plan.json"
sed 's/Deterministic fake-wrapper contract fixture\./Checks all passed./' \
  "$WORK/review-plan.json" >"$WORK/low-information-evidence-plan.json"
sed 's/Deterministic fake-wrapper contract fixture\./Live token AKIAIOSFODNN7EXAMPLE captured during setup./' \
  "$WORK/review-plan.json" >"$WORK/secret-plan.json"
cat >"$WORK/high-risk-plan.json" <<'JSON'
{
  "intent": "Preserve a shared gate while changing its staged review contract.",
  "acceptance": ["High-risk routing raises review depth and checks bypass paths."],
  "self_review": [
    {"concern": "correctness", "conclusion": "The gate still selects a valid independent result.", "evidence_refs": ["e1"]},
    {"concern": "safety", "conclusion": "Packet, tool, and egress boundaries remain fail closed.", "evidence_refs": ["e1"]},
    {"concern": "failure_paths", "conclusion": "Invalid and inconclusive paths remain terminal.", "evidence_refs": ["e1"]},
    {"concern": "tests_evidence", "conclusion": "Deterministic contract tests cover the risky path.", "evidence_refs": ["e1"]},
    {"concern": "compatibility", "conclusion": "Existing provider routing remains compatible.", "evidence_refs": ["e1"]},
    {"concern": "rollout_rollback", "conclusion": "The local contract change has a direct revert path.", "evidence_refs": ["e1"]},
    {"concern": "observability_operations", "conclusion": "The result exposes depth and risk tags for diagnosis.", "evidence_refs": ["e1"]},
    {"concern": "claim_strength", "conclusion": "Each claim is scoped to the high-risk fixture it was observed on.", "evidence_refs": ["e1"]},
    {"concern": "high_risk_boundary", "conclusion": "Bypass attempts cannot remove controller-required concerns.", "evidence_refs": ["e1"]}
  ],
  "evidence": [{"id": "e1", "result": "Deterministic high-risk gate fixture."}]
}
JSON
large_intent="$(awk 'BEGIN { for (i = 0; i < 3900; i++) printf "i" }')"
large_acceptance="$(awk 'BEGIN { for (i = 0; i < 990; i++) printf "a" }')"
large_conclusion="$(awk 'BEGIN { for (i = 0; i < 1900; i++) printf "c" }')"
large_evidence="$(awk 'BEGIN { for (i = 0; i < 1900; i++) printf "e" }')"
cat >"$WORK/near-limit-plan.json" <<JSON
{
  "intent": "$large_intent",
  "acceptance": [
    "$large_acceptance", "$large_acceptance", "$large_acceptance", "$large_acceptance",
    "$large_acceptance", "$large_acceptance", "$large_acceptance", "$large_acceptance",
    "$large_acceptance", "$large_acceptance", "$large_acceptance", "$large_acceptance",
    "$large_acceptance", "$large_acceptance", "$large_acceptance"
  ],
  "self_review": [
    {"concern": "correctness", "conclusion": "$large_conclusion", "evidence_refs": ["e1"]},
    {"concern": "safety", "conclusion": "$large_conclusion", "evidence_refs": ["e1"]},
    {"concern": "failure_paths", "conclusion": "$large_conclusion", "evidence_refs": ["e1"]},
    {"concern": "tests_evidence", "conclusion": "$large_conclusion", "evidence_refs": ["e1"]},
    {"concern": "compatibility", "conclusion": "$large_conclusion", "evidence_refs": ["e1"]},
    {"concern": "claim_strength", "conclusion": "Scoped to this size fixture.", "evidence_refs": ["e1"]}
  ],
  "evidence": [{"id": "e1", "result": "$large_evidence"}]
}
JSON

reset_case() {
  # Files only: the process-group record is a directory and must survive case resets —
  # a wrapper still running from the previous case would otherwise lose the only handle
  # the suite has on its group.
  local state_entry
  for state_entry in "$WORK/state"/*; do
    if [ -f "$state_entry" ] || [ -L "$state_entry" ]; then
      rm -f "$state_entry"
    fi
  done
  # Drop records whose group has no live member. A group id is a recycled number, so a
  # record kept past its group's life can eventually name a stranger's group — and this
  # suite signals groups. Pruning between cases bounds that staleness to a single case,
  # a window in which the OS cannot plausibly have recycled the number, while a record
  # whose wrapper is still running (the leak this all exists for) is kept.
  prune_dead_pgid_records
  printf '%s' "$1" >"$WORK/state/claude_behavior"
  printf '%s' "$2" >"$WORK/state/kimi_behavior"
  printf '%s' "$3" >"$WORK/state/opencode_behavior"
  printf '%s' "${4:-unavailable}" >"$WORK/state/codex_behavior"
}

run_gate_from() {
  entrypoint="$1"
  shift
  REVIEW_GATE_TEST_STATE="$WORK/state" "$entrypoint" \
    --mode review --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
    --implementer-family openai --review-plan-file "$WORK/review-plan.json" "$@"
}

run_gate() {
  run_gate_from "$WORK/harness/scripts/review_gate.sh" "$@"
}

run_challenge_gate() {
  REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
    --mode challenge --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
    --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
    --challenge-budget 1 --challenge-index 1 "$@"
}

run_completion_gate() {
  REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
    --mode complete --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
    --implementer-family openai --review-plan-file "$WORK/review-plan.json" "$@"
}

run_base_gate() {
  REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
    --mode review --cwd "$WORK/repo" --base HEAD --implementer-family openai \
    --review-plan-file "$WORK/review-plan.json" "$@"
}

check() {
  if eval "$2"; then echo "ok   - $1"; else echo "FAIL - $1"; fails=$((fails+1)); fi
}

json_fields() {
  local payload="$1"
  shift
  # -s plus the length check keeps json.loads parity: stdout must hold exactly
  # one JSON document, so a trailing second verdict cannot satisfy the check.
  jq -s -e '
    if length != 1 then false else
    .[0] as $root |
    reduce $ARGS.positional[] as $spec (true;
      . and (
        ($spec | index("=")) as $eq |
        if $eq == null then false else
        ($spec[0:$eq]) as $path |
        ($spec[($eq + 1):] | ascii_downcase) as $want |
        (reduce ($path | split("."))[] as $seg (
          {ok: true, val: $root};
          if (.ok | not) then .
          elif (.val | type) == "array" then
            if ($seg | test("^[0-9]+$")) and (($seg | tonumber) < (.val | length)) then
              {ok: true, val: .val[($seg | tonumber)]}
            else {ok: false, val: null} end
          elif (.val | type) == "object" and (.val | has($seg)) then
            {ok: true, val: .val[$seg]}
          else {ok: false, val: null} end
        )) as $res |
        $res.ok and (
          (if $res.val == null then "none" else ($res.val | tostring | ascii_downcase) end) == $want
        )
        end
      )
    )
    end
  ' --args "$@" <<<"$payload" >/dev/null 2>&1
}

json_lacks() {
  local payload="$1" field="$2"
  jq -s -e --arg f "$field" 'length == 1 and (.[0] | (type == "object") and (has($f) | not))' <<<"$payload" >/dev/null 2>&1
}

# Direct unit coverage for the egress secret-scan tripwire: precision (no false
# positive on ordinary code or placeholders) and recall (catches representative
# credential shapes). Locks in the security-sensitive behavior independently of
# the end-to-end egress tests below.
scan_out="$(REVIEW_GATE_DIR="$DIR" python3 - <<'PY' 2>&1
import os, sys
sys.path.insert(0, os.environ["REVIEW_GATE_DIR"])
from review_gate import scan_egress_secrets as s
cases = [
    (b"def handler():\n    return get_password(user)\n", []),
    (b"-a\n+b\n", []),
    (b'password = "changeme"\n', []),
    (b'token = "${VAULT_TOKEN}"\n', []),
    (b'api_key: "<your-api-key-here>"\n', []),
    (b'+aws_key = "AKIAIOSFODNN7EXAMPLE"\n', ["aws_access_key_id"]),
    (b"-----BEGIN RSA PRIVATE KEY-----\n", ["private_key"]),
    (b"gh_token = ghp_" + b"a" * 36 + b"\n", ["github_token"]),
    (b"pat = github_pat_" + b"a" * 22 + b"\n", ["github_token"]),
    (b"OPENAI_API_KEY=sk-proj-" + b"a" * 24 + b"\n", ["openai_api_key"]),
    (b"legacy = sk-" + b"a" * 24 + b"\n", ["openai_api_key"]),
    (b"slug = sk-" + b"this-is-an-ordinary-config-name\n", []),
    (b'password = "s3cr3t-value-here"\n', ["secret_assignment"]),
    (b'url = "https://user:hunter2@db.' + b'internal/x"\n', ["credentialed_url"]),
]
bad = [(p, want, s(p)) for p, want in cases if s(p) != want]
if bad:
    for entry in bad:
        print("MISMATCH", entry)
    sys.exit(1)
print("scanner_ok")
PY
)"
check "egress secret scanner: precision and recall on representative inputs" \
  '[ "$scan_out" = "scanner_ok" ]'

reset_case passed unavailable unavailable
out="$(run_gate --allow-fallback-egress)"; rc=$?
profile="$(cat "$WORK/state/claude_profile" 2>/dev/null || true)"
check "Claude pass stops before other clients" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/client_sequence")" = claude ] && json_fields "$profile" owner_selection_source=implementer-declared selected_skills.0.name=code-review && [ "$(printf "%s" "$profile" | python3 -c "import json,sys; print(len(json.load(sys.stdin).get(\"selected_skills\", [])))")" = 1 ] && json_fields "$out" selected_client=claude owner_selection_source=implementer-declared selected_skills.0=code-review fallback_attempt_count=0 completion_gated=true next_action=deep_self_review_before_completion autonomous_review_budget=1 autonomous_review_index=1 autonomous_reviews_remaining=0 autonomous_review_allowed=false human_decision_required=false review_state=reviewed self_review_gate.required=true self_review_gate.required_triggers.0=before_completion_claim self_review_gate.satisfied_triggers.0=before_external_review self_review_gate.blocks.0=completion_claim && [ "$(printf "%s" "$out" | python3 -c "import json,sys; print(len(json.load(sys.stdin).get(\"selected_skills\", [])))")" = 1 ] && json_lacks "$out" delivery && json_lacks "$out" owner_gaps && json_lacks "$out" residual_risks && json_lacks "$out" decision && json_lacks "$out" skill_gap_candidates'

printf '%s\n' "$out" >"$WORK/completion-review.json"
reset_case passed unavailable unavailable
out="$(run_completion_gate --completion-review-result-file "$WORK/completion-review.json")"; rc=$?
check "completion claim requires a separate exact-candidate deep-self-review checkpoint" \
  '[ "$rc" = 0 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" mode=complete status=passed completion_gated=false next_action=complete review_state=self_reviewed self_review_gate.required=false self_review_gate.satisfied_triggers.0=before_completion_claim completion_review_result_sha256='"$(shasum -a 256 "$WORK/completion-review.json" | awk '{print $1}')"''

reset_case passed unavailable unavailable
out="$(run_completion_gate --review-plan-file "$WORK/changed-review-plan.json" --completion-review-result-file "$WORK/completion-review.json")"; rc=$?
check "an untracked completion checkpoint rejects changed intent" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=completion_checkpoint_invalid completion_gated=true'

printf 'diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-b\n+c\n' >"$WORK/diff.patch"
reset_case passed unavailable unavailable
out="$(run_completion_gate --completion-review-result-file "$WORK/completion-review.json")"; rc=$?
check "a completion checkpoint rejects a review result for an older candidate" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=completion_checkpoint_invalid completion_gated=true next_action=run_external_review_for_current_candidate self_review_gate.required=true self_review_gate.required_triggers.0=material_candidate_change self_review_gate.blocks.0=completion_claim'
printf 'diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n' >"$WORK/diff.patch"

reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/owner-review-plan.json" --allow-fallback-egress)"; rc=$?
profile="$(cat "$WORK/state/claude_profile" 2>/dev/null || true)"
check "owner-guided self-review passes installed skill names without copying owner bodies" \
  '[ "$rc" = 0 ] && json_fields "$profile" owner_selection_source=implementer-declared selected_skills.0.name=code-review selected_skills.1.name=testing-strategy self_review.3.skill=testing-strategy skill_delivery=native-installed && json_lacks "$profile" owner_context && ! grep -q "# Testing Strategy" <<<"$profile" && [ "$(cat "$WORK/state/claude_skill_registry_root")" = "$WORK_REAL" ] && [ "$(cat "$WORK/state/claude_review_skills")" = testing-strategy ] && json_fields "$out" owner_selection_source=implementer-declared selected_skills.0=code-review selected_skills.1=testing-strategy reviewed_skills.0=testing-strategy skill_usage_evidence.mode=native-explicit-invocation skill_usage_evidence.observed=false skill_usage_evidence.source=claude-wrapper && [ "$(printf "%s" "$out" | python3 -c "import json,sys; p=json.load(sys.stdin); print(len(p.get(\"selected_skills\", [])), len(p.get(\"reviewed_skills\", [])), len(p.get(\"observed_skill_usage\", [])))")" = "2 1 0" ]'

reset_case missing_binding unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/owner-review-plan.json" --allow-fallback-egress)"; rc=$?
check "owner-aware success without a wrapper binding receipt fails closed" \
  '[ "$rc" = 2 ] && json_fields "$out" reason_code=binding_mismatch next_action=stop_reviewer_lane && [ "$(printf "%s" "$out" | python3 -c "import json,sys; print(len(json.load(sys.stdin).get(\"reviewed_skills\", [])))")" = 0 ]'

# Owner count is independent of concern count: a cross-skill candidate can have
# more owners than the eight known concerns without changing the review scope.
python3 - "$WORK" <<'PY'
import copy
import json
from pathlib import Path
import sys

work = Path(sys.argv[1])
owners = (
    "requirement-scope", "product-rd-workflow", "platform-service-connectivity",
    "platform-observability", "skill-extraction-workflow", "python-service-dev",
    "web-react-dev", "testing-strategy", "terminal-cli-dev",
)
plan = json.loads((work / "review-plan.json").read_text())
patches = []
for owner in owners:
    root = work / owner
    root.mkdir(exist_ok=True)
    entrypoint = root / "SKILL.md"
    if not entrypoint.exists():
        entrypoint.write_text(f"# Synthetic {owner} owner\n")
    plan["self_review"].append({
        "concern": "correctness", "skill": owner,
        "conclusion": f"The {owner} boundary preserves its stated acceptance behavior.",
        "evidence_refs": ["e1"],
    })
    path = f"skills/{owner}/SKILL.md"
    patches.append(f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n-old\n+new\n")
(work / "many-owner-diff.patch").write_text("".join(patches))
plans = {"many-owner": plan}
missing_owner = copy.deepcopy(plan)
missing_owner["self_review"].pop()
plans["many-owner-missing-owner"] = missing_owner
missing_concern = copy.deepcopy(plan)
missing_concern["self_review"] = [row for row in missing_concern["self_review"] if row["concern"] != "safety"]
plans["many-owner-missing-concern"] = missing_concern
duplicate = copy.deepcopy(plan)
duplicate["self_review"].append(copy.deepcopy(duplicate["self_review"][-1]))
plans["many-owner-duplicate"] = duplicate
default_duplicate = copy.deepcopy(plan)
default_duplicate["self_review"].append({**default_duplicate["self_review"][0], "skill": "code-review"})
plans["many-owner-default-duplicate"] = default_duplicate
for name, value in plans.items():
    (work / f"{name}-plan.json").write_text(json.dumps(value))
PY

reset_case passed unavailable unavailable
out="$(run_gate --diff-file "$WORK/many-owner-diff.patch" --review-plan-file "$WORK/many-owner-plan.json")"; rc=$?
check "nine derived owners can assess shared concerns in one explicit plan" \
  '[ "$rc" = 0 ] && json_fields "$out" status=passed review_plan_source=implementer-supplied owner_selection_source=controller-derived+implementer-declared && [ "$(printf %s "$out" | python3 -c "import json,sys; p=json.load(sys.stdin); print(len(p[\"selected_skills\"]), len(p[\"reviewed_skills\"]))")" = "10 9" ]'
printf '%s\n' "$out" >"$WORK/many-owner-review.json"

reset_case passed unavailable unavailable
out="$(run_completion_gate --diff-file "$WORK/many-owner-diff.patch" --review-plan-file "$WORK/many-owner-plan.json" --completion-review-result-file "$WORK/many-owner-review.json")"; rc=$?
check "nine-owner explicit self-review closes the exact-candidate completion checkpoint" \
  '[ "$rc" = 0 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" mode=complete status=passed completion_gated=false next_action=complete'

for invalid_plan in missing-owner missing-concern duplicate default-duplicate; do
  reset_case passed unavailable unavailable
  out="$(run_gate --diff-file "$WORK/many-owner-diff.patch" --review-plan-file "$WORK/many-owner-$invalid_plan-plan.json")"; rc=$?
  check "shared-concern owner plans reject $invalid_plan before provider execution" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=self_review_incomplete next_action=deep_self_review'
done

printf 'diff --git a/skills/testing-strategy/SKILL.md b/skills/testing-strategy/SKILL.md\n--- a/skills/testing-strategy/SKILL.md\n+++ b/skills/testing-strategy/SKILL.md\n@@ -1 +1 @@\n-old\n+new\n' >"$WORK/diff.patch"
reset_case passed unavailable unavailable
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "a path-derived owner missing from self-review fails before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=self_review_incomplete next_action=deep_self_review'

reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/owner-review-plan.json" --allow-fallback-egress)"; rc=$?
profile="$(cat "$WORK/state/claude_profile" 2>/dev/null || true)"
check "a changed skill path routes its owner into the frozen reviewer profile" \
  '[ "$rc" = 0 ] && json_fields "$profile" owner_selection_source=controller-derived+implementer-declared owner_selection_evidence.0.skill=testing-strategy owner_selection_evidence.0.source=changed-skill-path skill_delivery=native-installed && [ "$(cat "$WORK/state/claude_review_skills")" = testing-strategy ] && json_fields "$out" owner_selection_source=controller-derived+implementer-declared reviewed_skills.0=testing-strategy'

printf 'diff --git a/src/service.py b/src/service.py\n--- a/src/service.py\n+++ b/src/service.py\n@@ -1 +1 @@\n-old\n+new\n' >"$WORK/diff.patch"
reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/python-owner-review-plan.json" --allow-fallback-egress)"; rc=$?
profile="$(cat "$WORK/state/claude_profile" 2>/dev/null || true)"
check "a Python candidate routes the registered Python implementation owner" \
  '[ "$rc" = 0 ] && json_fields "$profile" owner_selection_evidence.0.skill=python-service-dev owner_selection_evidence.0.source=file-type:.py skill_delivery=native-installed && [ "$(cat "$WORK/state/claude_review_skills")" = python-service-dev ] && json_fields "$out" reviewed_skills.0=python-service-dev'

printf 'diff --git a/scripts/review.sh b/scripts/review.sh\n--- a/scripts/review.sh\n+++ b/scripts/review.sh\n@@ -1 +1 @@\n-old\n+new\n' >"$WORK/diff.patch"
reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/shell-owner-review-plan.json" --allow-fallback-egress)"; rc=$?
profile="$(cat "$WORK/state/claude_profile" 2>/dev/null || true)"
check "a shell candidate routes the terminal CLI owner" \
  '[ "$rc" = 0 ] && json_fields "$profile" owner_selection_evidence.0.skill=terminal-cli-dev owner_selection_evidence.0.source=file-type:.sh skill_delivery=native-installed && [ "$(cat "$WORK/state/claude_review_skills")" = terminal-cli-dev ] && json_fields "$out" reviewed_skills.0=terminal-cli-dev'

printf 'diff --git a/cmd/service.go b/cmd/service.go\n--- a/cmd/service.go\n+++ b/cmd/service.go\n@@ -1 +1 @@\n-old\n+new\ndiff --git a/web/api.ts b/web/api.ts\n--- a/web/api.ts\n+++ b/web/api.ts\n@@ -1 +1 @@\n-old\n+new\ndiff --git a/web/view.tsx b/web/view.tsx\n--- a/web/view.tsx\n+++ b/web/view.tsx\n@@ -1 +1 @@\n-old\n+new\ndiff --git a/lib/screen.dart b/lib/screen.dart\n--- a/lib/screen.dart\n+++ b/lib/screen.dart\n@@ -1 +1 @@\n-old\n+new\n' >"$WORK/diff.patch"
reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/language-owner-review-plan.json" --allow-fallback-egress)"; rc=$?
profile="$(cat "$WORK/state/claude_profile" 2>/dev/null || true)"
check "Go, TypeScript, TSX, and Dart candidates route all registered implementation owners" \
  '[ "$rc" = 0 ] && json_fields "$profile" owner_selection_evidence.0.skill=app-cross-platform-dev owner_selection_evidence.1.skill=go-microservice-dev owner_selection_evidence.2.skill=typescript-dev owner_selection_evidence.2.source=file-type:.ts owner_selection_evidence.2.path=web/api.ts owner_selection_evidence.3.skill=typescript-dev owner_selection_evidence.3.source=file-type:.tsx owner_selection_evidence.4.skill=web-react-dev owner_selection_evidence.4.path=web/view.tsx && [ "$(cat "$WORK/state/claude_review_skills")" = "app-cross-platform-dev go-microservice-dev typescript-dev web-react-dev" ] && json_fields "$out" reviewed_skills.0=app-cross-platform-dev reviewed_skills.1=go-microservice-dev reviewed_skills.2=typescript-dev reviewed_skills.3=web-react-dev'

reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/no-typescript-owner-review-plan.json" --allow-fallback-egress)"; rc=$?
check "a TypeScript candidate whose self-review omits typescript-dev fails before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=self_review_incomplete next_action=deep_self_review'

printf 'diff --git a/src/service.py b/src/service.py\n--- a/src/service.py\n+++ b/src/service.py\n@@ -1 +1 @@\n-old\n+new\n' >"$WORK/diff.patch"
reset_case quota passed unavailable
out="$(run_gate --review-plan-file "$WORK/python-owner-review-plan.json" --allow-fallback-egress)"; rc=$?
check "fallback reviewers receive the same native owner-skill binding" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/claude_review_skills")" = python-service-dev ] && [ "$(cat "$WORK/state/kimi_review_skills")" = python-service-dev ] && [ "$(cat "$WORK/state/claude_skill_registry_root")" = "$(cat "$WORK/state/kimi_skill_registry_root")" ] && json_fields "$out" selected_client=kimi reviewed_skills.0=python-service-dev'
printf 'diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n' >"$WORK/diff.patch"

mkdir -p "$WORK/alternate-registry"
ln -s "$WORK/harness" "$WORK/alternate-registry/linked-harness"
reset_case passed unavailable unavailable
out="$(run_gate_from "$WORK/alternate-registry/linked-harness/scripts/review_gate.sh" \
  --review-plan-file "$WORK/owner-review-plan.json" --allow-fallback-egress)"; rc=$?
profile="$(cat "$WORK/state/claude_profile" 2>/dev/null || true)"
check "a symlinked baseline resolves owners from the canonical source registry" \
  '[ "$rc" = 0 ] && json_fields "$profile" selected_skills.0.name=code-review selected_skills.1.name=testing-strategy && json_fields "$out" selected_skills.0=code-review selected_skills.1=testing-strategy'

reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/missing-owner-review-plan.json")"; rc=$?
check "an explicit owner outside the complete sibling registry fails before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=self_review_incomplete fallback_eligible=false next_action=deep_self_review self_review_gate.required=true self_review_gate.required_triggers.0=before_external_review'

reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/missing-entrypoint-owner-review-plan.json")"; rc=$?
check "an explicit owner directory without SKILL.md is incomplete and terminal" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=self_review_incomplete fallback_eligible=false next_action=deep_self_review self_review_gate.required=true'

reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/file-owner-review-plan.json")"; rc=$?
check "a regular file cannot occupy an explicit owner package name" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=local_tool_failure fallback_eligible=false next_action=stop_reviewer_lane'

reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/invalid-owner-review-plan.json")"; rc=$?
check "an out-of-contract owner name fails before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=self_review_incomplete fallback_eligible=false next_action=deep_self_review self_review_gate.required=true'

for malformed_plan in non-string-owner-review-plan empty-owner-review-plan; do
  reset_case passed unavailable unavailable
  out="$(run_gate --review-plan-file "$WORK/$malformed_plan.json")"; rc=$?
  check "a malformed owner value is incomplete self-review and remains terminal ($malformed_plan)" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=self_review_incomplete fallback_eligible=false next_action=deep_self_review self_review_gate.required=true'
done

# The claim-strength walk is a required concern, so it is owed BEFORE round 1 --
# the one point in a round where correcting an overstated claim costs nothing. The
# class it covers (absolutes, universals, causal and exhaustiveness claims the cited
# evidence does not carry) otherwise keeps arriving as a LATE correction, after the
# receipts are bound, where any candidate edit voids them.
python3 - "$WORK/review-plan.json" "$WORK/no-claim-strength-review-plan.json" <<'PLAN'
import json, sys
from pathlib import Path
plan = json.loads(Path(sys.argv[1]).read_text())
plan["self_review"] = [row for row in plan["self_review"] if row["concern"] != "claim_strength"]
Path(sys.argv[2]).write_text(json.dumps(plan))
PLAN
reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/no-claim-strength-review-plan.json")"; rc=$?
check "a plan that skips the claim-strength walk fails before any provider runs" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=self_review_incomplete fallback_eligible=false next_action=deep_self_review self_review_gate.required=true self_review_gate.required_triggers.0=before_external_review'

reset_case passed unavailable unavailable
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "the build reviewer is asked to check claim strength" \
  '[ "$rc" = 0 ] && json_fields "$out" reviewed_concerns.5=claim_strength'

# The exported list is only worth deriving from if it IS the enforced one. Build a
# plan covering exactly what the controller prints, and then drop each printed
# concern in turn: acceptance proves the print covers everything the gate demands,
# and every single-drop rejection proves nothing printed is decorative. Without
# both directions a caller could derive from a list that had quietly diverged --
# which is the drift this export exists to remove.
# The exit status is asserted too. This suite runs without errexit, so a command
# substitution silently discards it: a printer that emits the right concerns and then
# fails would satisfy a non-empty check and report agreement it never reached.
printed_rc=0
printed_concerns="$("$DIR/review_gate.sh" --print-required-concerns --stage build)" || printed_rc=$?
check "the controller can print the concern set a plan owes, and succeeds doing it" \
  '[ -n "$printed_concerns" ] && [ "$printed_rc" = 0 ]'
# Proving agreement at ONE depth leaves the other branch free to diverge with every
# test green -- and release/high-risk is the branch that carries the most concerns.
# Assert the depth-raising branch answers what the gate itself derives for it.
# Parity includes what each side REFUSES. A printer that answers for tags the enforcer
# rejects reintroduces the divergence this export removes: a caller deriving from a
# malformed tag would get a list where the real round fails closed.
for bad_tag in "a b" "" "$(printf 'x%.0s' $(seq 81))"; do
  # rc captured without touching shell options: this suite runs under `set -uo pipefail`
  # and enabling errexit here would abort every later case at its first non-zero command.
  bad_tag_rc=0
  "$DIR/review_gate.sh" --print-required-concerns --stage build --risk-tag "$bad_tag" >/dev/null 2>&1 || bad_tag_rc=$?
  # Parity is a claim about TWO sides, so both are exercised: asserting only the
  # printer would keep these checks green if the enforcer's own rejection were
  # removed, which is the half this pair exists to tie together.
  enforcer_tag_rc=0
  run_gate --risk-tag "$bad_tag" >/dev/null 2>&1 || enforcer_tag_rc=$?
  check "printer and enforcer both refuse the same malformed risk tag (${#bad_tag} chars)" \
    '[ "$bad_tag_rc" != 0 ] && [ "$enforcer_tag_rc" != 0 ]'
done
printed_release_rc=0
printed_release="$("$DIR/review_gate.sh" --print-required-concerns --stage explore --risk-tag shared-gate)" || printed_release_rc=$?
check "the raised-depth print succeeds" '[ "$printed_release_rc" = 0 ]'
# Hoisted for the same reason as the calls above: nested inside the comparison, this
# printer call's exit status was discarded, so a regression failing only for explicit
# release depth would have compared equal and passed. Every printer invocation in this
# suite now has its status asserted.
printed_plain_release_rc=0
printed_plain_release="$("$DIR/review_gate.sh" --print-required-concerns --stage release)" || printed_plain_release_rc=$?
check "the plain release print succeeds" '[ "$printed_plain_release_rc" = 0 ]'
check "a high-risk tag raises the printed set to release depth and adds the boundary concern" \
  '[ "$(printf %s "$printed_release" | tr "\n" " ")" = "$(printf "%s\nhigh_risk_boundary" "$printed_plain_release" | tr "\n" " ")" ]'
python3 - "$WORK/review-plan.json" "$WORK/printed-plan.json" $printed_concerns <<'PLAN'
import json, sys
from pathlib import Path
source = json.loads(Path(sys.argv[1]).read_text())
printed = sys.argv[3:]
by_concern = {row["concern"]: row for row in source["self_review"]}
source["self_review"] = [
    by_concern.get(concern, {"concern": concern,
                             "conclusion": f"The fixture covers {concern}.",
                             "evidence_refs": ["e1"]})
    for concern in printed
]
Path(sys.argv[2]).write_text(json.dumps(source))
PLAN
reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/printed-plan.json" --allow-fallback-egress)"; rc=$?
check "a plan built from the printed set satisfies the gate" '[ "$rc" = 0 ]'
printed_drop_failures=0
for dropped in $printed_concerns; do
  python3 - "$WORK/printed-plan.json" "$WORK/printed-plan-minus.json" "$dropped" <<'PLAN'
import json, sys
from pathlib import Path
plan = json.loads(Path(sys.argv[1]).read_text())
plan["self_review"] = [row for row in plan["self_review"] if row["concern"] != sys.argv[3]]
Path(sys.argv[2]).write_text(json.dumps(plan))
PLAN
  reset_case passed unavailable unavailable
  out="$(run_gate --review-plan-file "$WORK/printed-plan-minus.json")"; rc=$?
  if [ "$rc" = 2 ] && json_fields "$out" reason_code=self_review_incomplete; then
    printed_drop_failures=$((printed_drop_failures+1))
  fi
done
check "every printed concern is one the gate actually demands" \
  '[ "$printed_drop_failures" = "$(printf %s "$printed_concerns" | wc -w | tr -d " ")" ]'

# The same two directions at the OTHER depth. A printer that agreed with the gate at
# build and diverged at release/high-risk would keep every test above green, and
# release is the branch carrying the most concerns.
python3 - "$WORK/high-risk-plan.json" "$WORK/printed-release-plan.json" $printed_release <<'PLAN'
import json, sys
from pathlib import Path
source = json.loads(Path(sys.argv[1]).read_text())
by_concern = {row["concern"]: row for row in source["self_review"]}
source["self_review"] = [
    by_concern.get(concern, {"concern": concern,
                             "conclusion": f"The high-risk fixture covers {concern}.",
                             "evidence_refs": ["e1"]})
    for concern in sys.argv[3:]
]
Path(sys.argv[2]).write_text(json.dumps(source))
PLAN
reset_case passed unavailable unavailable
out="$(run_gate --stage explore --risk-tag shared-gate --review-plan-file "$WORK/printed-release-plan.json" --review-chain-id printed-release --autonomous-review-index 1 --allow-fallback-egress)"; rc=$?
check "a plan built from the printed release set satisfies the raised-depth gate" '[ "$rc" = 0 ]'
printed_release_drop_failures=0
for dropped in $printed_release; do
  python3 - "$WORK/printed-release-plan.json" "$WORK/printed-release-minus.json" "$dropped" <<'PLAN'
import json, sys
from pathlib import Path
plan = json.loads(Path(sys.argv[1]).read_text())
plan["self_review"] = [row for row in plan["self_review"] if row["concern"] != sys.argv[3]]
Path(sys.argv[2]).write_text(json.dumps(plan))
PLAN
  reset_case passed unavailable unavailable
  out="$(run_gate --stage explore --risk-tag shared-gate --review-plan-file "$WORK/printed-release-minus.json" --review-chain-id printed-release-minus --autonomous-review-index 1)"; rc=$?
  if [ "$rc" = 2 ] && json_fields "$out" reason_code=self_review_incomplete; then
    printed_release_drop_failures=$((printed_release_drop_failures+1))
  fi
done
check "every printed release concern is one the raised-depth gate actually demands" \
  '[ "$printed_release_drop_failures" = "$(printf %s "$printed_release" | wc -w | tr -d " ")" ]'

owner_lstat_classification="$(python3 - "$DIR/review_gate.py" <<'PY'
import errno
import importlib.util
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("review_gate_under_test", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
results = []
for error_number in (errno.ENOENT, errno.EACCES, errno.ENOTDIR):
    with patch.object(Path, "lstat", side_effect=OSError(error_number, "test")):
        try:
            module._hash_skill_package(Path("/registry/testing-strategy"), "testing-strategy")
        except module.GateError as exc:
            results.append(exc.reason_code)
with tempfile.TemporaryDirectory() as directory:
    skill_root = Path(directory) / "testing-strategy"
    skill_root.mkdir()
    (skill_root / "SKILL.md").write_text("# Testing Strategy\n")
    (skill_root / "references").mkdir()
    original_lstat = Path.lstat
    for target in (skill_root / "SKILL.md", skill_root / "references"):
        def selective_lstat(self, target=target):
            if self == target:
                raise OSError(errno.EACCES, "test")
            return original_lstat(self)

        with patch.object(Path, "lstat", selective_lstat):
            try:
                module._hash_skill_package(skill_root, "testing-strategy")
            except module.GateError as exc:
                results.append(exc.reason_code)
print(" ".join(results))
PY
)"
check "owner root inspection distinguishes absence from local access failure" \
  '[ "$owner_lstat_classification" = "self_review_incomplete local_tool_failure local_tool_failure local_tool_failure local_tool_failure" ]'

reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/linked-owner-review-plan.json")"; rc=$?
check "a linked owner package is a terminal local registry-integrity failure" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=local_tool_failure fallback_eligible=false next_action=stop_reviewer_lane'

printf '%s\n' '# Linked owner reference target' >"$WORK/owner-reference-target.md"
ln -s "$WORK/owner-reference-target.md" \
  "$WORK/testing-strategy/references/linked.md"
reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/owner-review-plan.json")"; rc=$?
check "a linked Markdown reference in an explicit owner package is terminal" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=local_tool_failure fallback_eligible=false next_action=stop_reviewer_lane'
unlink "$WORK/testing-strategy/references/linked.md"

mv "$WORK/testing-strategy/references" "$WORK/testing-strategy/references-real"
ln -s "$WORK/testing-strategy/references-real" \
  "$WORK/testing-strategy/references"
reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/owner-review-plan.json")"; rc=$?
check "a linked references root in an explicit owner package is terminal" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=local_tool_failure fallback_eligible=false next_action=stop_reviewer_lane'
unlink "$WORK/testing-strategy/references"
mv "$WORK/testing-strategy/references-real" "$WORK/testing-strategy/references"

mv "$WORK/testing-strategy/SKILL.md" "$WORK/testing-strategy/SKILL.md.real"
mkdir "$WORK/testing-strategy/SKILL.md"
reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/owner-review-plan.json")"; rc=$?
check "a non-regular entrypoint in an explicit owner package is terminal" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=local_tool_failure fallback_eligible=false next_action=stop_reviewer_lane'
rmdir "$WORK/testing-strategy/SKILL.md"
mv "$WORK/testing-strategy/SKILL.md.real" "$WORK/testing-strategy/SKILL.md"

python3 - "$WORK/harness/scripts/oversized-runtime.py" <<'PY'
import os
import sys

path = sys.argv[1]
open(path, "wb").close()
os.truncate(path, 1_048_577)
PY
reset_case passed unavailable unavailable
out="$(run_gate)"; rc=$?
check "an oversized controller-runtime file fails before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=local_tool_failure'
rm -f "$WORK/harness/scripts/oversized-runtime.py"

mkdir -p "$WORK/harness/scripts/runtime-aggregate"
python3 - "$WORK/harness/scripts/runtime-aggregate" <<'PY'
import os
import sys
from pathlib import Path

root = Path(sys.argv[1])
for index in range(9):
    path = root / f"part-{index}.py"
    path.touch()
    os.truncate(path, 1_000_000)
PY
reset_case passed unavailable unavailable
out="$(run_gate)"; rc=$?
check "an oversized controller-runtime aggregate fails before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=local_tool_failure'
rm -rf "$WORK/harness/scripts/runtime-aggregate"

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --cwd "$WORK/repo" --diff-file "$WORK/large-diff.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json")"; rc=$?
check "a bounded 180 KB candidate remains reviewable as one frozen packet" \
  '[ "$rc" = 0 ] && [ "$(wc -c <"$WORK/state/claude_packet" | tr -d "[:space:]")" = 180000 ] && json_fields "$out" selected_client=claude'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --cwd "$WORK/repo" --diff-file "$WORK/nul-diff.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json")"; rc=$?
check "a NUL-bearing candidate fails before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input completion_gated=true'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
  --implementer-family openai --review-plan-file "$WORK/near-limit-plan.json")"; rc=$?
check "a valid plan near the documented 32 KB input limit can render its profile" \
  '[ "$(wc -c <"$WORK/near-limit-plan.json")" -le 32000 ] && [ "$rc" = 0 ] && [ "$(cat "$WORK/state/client_sequence")" = claude ]'

ln -s "$WORK/review-plan.json" "$WORK/symlink-review-plan.json"
reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/symlink-review-plan.json")"; rc=$?
check "a symlinked review plan fails before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input'
unlink "$WORK/symlink-review-plan.json"

cp "$WORK/review-plan.json" "$WORK/hardlink-review-plan.json"
ln "$WORK/hardlink-review-plan.json" "$WORK/hardlink-review-plan-alias.json"
reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/hardlink-review-plan.json")"; rc=$?
check "a hardlinked review plan fails before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input'
unlink "$WORK/hardlink-review-plan-alias.json"
unlink "$WORK/hardlink-review-plan.json"

mkfifo "$WORK/fifo-review-plan.json"
reset_case passed unavailable unavailable
fifo_probe="$(python3 - \
  "$WORK/harness/scripts/review_gate.py" \
  "$WORK/repo" \
  "$WORK/diff.patch" \
  "$WORK/fifo-review-plan.json" \
  "$WORK/state" <<'PY'
import json
import os
import subprocess
import sys

gate, cwd, diff, plan, state = sys.argv[1:]
environment = os.environ.copy()
environment["REVIEW_GATE_TEST_STATE"] = state
try:
    completed = subprocess.run(
        [
            sys.executable,
            gate,
            "--mode", "review",
            "--cwd", cwd,
            "--diff-file", diff,
            "--implementer-family", "openai",
            "--review-plan-file", plan,
        ],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=1,
        env=environment,
        check=False,
    )
except subprocess.TimeoutExpired as exc:
    raise AssertionError("FIFO review-plan open blocked") from exc
assert completed.returncode == 2, (completed.returncode, completed.stdout, completed.stderr)
payload = json.loads(completed.stdout)
assert payload["reason_code"] == "invalid_input", payload
assert "Traceback" not in completed.stderr, completed.stderr
print("ok")
PY
)"
fifo_probe_rc=$?
check "a FIFO review plan fails quickly before provider execution" \
  '[ "$fifo_probe_rc" = 0 ] && [ "$fifo_probe" = ok ] && [ ! -e "$WORK/state/client_sequence" ]'

python3 - "$WORK/review-plan.json" "$WORK/surrogate-review-plan.json" <<'PY'
import json
import sys
from pathlib import Path

source, target = map(Path, sys.argv[1:])
plan = json.loads(source.read_text(encoding="utf-8"))
plan["intent"] = "Reject this escaped lone surrogate: \ud800"
target.write_text(json.dumps(plan, ensure_ascii=True), encoding="utf-8")
PY
reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/surrogate-review-plan.json" 2>&1)"; rc=$?
check "an escaped lone surrogate is a stable rc2 before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input completion_gated=true'

python3 - "$WORK/oversized-review-plan.json" <<'PY'
import sys
from pathlib import Path

Path(sys.argv[1]).write_bytes(b"x" * 32001)
PY
reset_case passed unavailable unavailable
out="$(run_gate --review-plan-file "$WORK/oversized-review-plan.json")"; rc=$?
check "an oversized review plan fails before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input'

# The path checks for diff/prior/completion inputs must bind the bytes to one
# already-open descriptor.  Simulate the old check-then-open race by replacing a
# regular path with a symlink immediately after Path.is_symlink() reports clean.
# A secure open-once implementation never calls that pathname predicate, so it
# either reads the original inode or rejects the input; it can never consume the
# alternate bytes behind the replacement link.
file_input_race_probe="$(PYTHONPATH="$WORK/harness/scripts" python3 - "$WORK" <<'PY' 2>&1
import contextlib
import ast
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import time

import review_gate


@contextlib.contextmanager
def replace_after_symlink_check(source: Path, alternate: Path):
    original_is_symlink = Path.is_symlink
    backup = source.with_name(source.name + ".before-link-swap")
    swapped = False

    def injecting_is_symlink(path: Path) -> bool:
        nonlocal swapped
        result = original_is_symlink(path)
        if path == source and not swapped:
            source.rename(backup)
            source.symlink_to(alternate)
            swapped = True
        return result

    Path.is_symlink = injecting_is_symlink
    try:
        yield
    finally:
        Path.is_symlink = original_is_symlink
        if swapped:
            source.unlink()
            backup.rename(source)


@contextlib.contextmanager
def replace_after_first_fstat(source: Path, alternate: Path):
    """Replace the pathname after the reader has already opened its inode."""

    original_fstat = os.fstat
    original_inode = source.stat().st_ino
    backup = source.with_name(source.name + ".after-open-link-swap")
    swapped = False

    def injecting_fstat(fd: int):
        nonlocal swapped
        metadata = original_fstat(fd)
        if metadata.st_ino == original_inode and not swapped:
            source.rename(backup)
            source.symlink_to(alternate)
            swapped = True
        return metadata

    os.fstat = injecting_fstat
    try:
        yield
    finally:
        os.fstat = original_fstat
        if swapped:
            source.unlink()
            backup.rename(source)


root = Path(sys.argv[1]) / "file-input-race"
root.mkdir()

original_diff = (
    b"diff --git a/safe b/safe\n--- a/safe\n+++ b/safe\n"
    b"@@ -1 +1 @@\n-old\n+safe\n"
)
alternate_diff = (
    b"diff --git a/other b/other\n--- a/other\n+++ b/other\n"
    b"@@ -1 +1 @@\n-old\n+alternate\n"
)
diff_source = root / "candidate.patch"
diff_alternate = root / "alternate.patch"
diff_source.write_bytes(original_diff)
diff_alternate.write_bytes(alternate_diff)
with replace_after_symlink_check(diff_source, diff_alternate):
    packet_path, digest, _candidate, _n, _, _, _ = review_gate.freeze_packet(
        SimpleNamespace(
            cwd=str(root), diff_file=str(diff_source), base=None, paths=[]
        ),
        time.monotonic() + 5,
    )
try:
    assert packet_path.read_bytes() == original_diff
    assert digest == hashlib.sha256(original_diff).hexdigest()
finally:
    packet_path.unlink()

# Both --prior-review-result-file and --completion-review-result-file consume
# this loader.  Exercise two independent path replacements so neither call site
# can regress to check-then-open behavior under a later refactor.
for label in ("prior", "completion"):
    source = root / f"{label}.json"
    alternate = root / f"{label}-alternate.json"
    original_bytes = json.dumps({"source": label}).encode()
    alternate.write_text(json.dumps({"source": "alternate"}), encoding="utf-8")
    source.write_bytes(original_bytes)
    with replace_after_symlink_check(source, alternate):
        payload, digest = review_gate._load_prior_review_result(str(source), 1)
    assert payload == {"source": label}
    assert digest == hashlib.sha256(original_bytes).hexdigest()

# Opening once prevents following an attacker-selected replacement, but the
# gate also needs to reject that the pathname stopped naming the opened inode.
# Otherwise a successful result can be attributed to bytes that are no longer
# the candidate at the point the freeze returns.
swap_source = root / "opened-then-swapped.patch"
swap_alternate = root / "opened-then-swapped-alternate.patch"
swap_source.write_bytes(original_diff)
swap_alternate.write_bytes(alternate_diff)
with replace_after_first_fstat(swap_source, swap_alternate):
    try:
        review_gate.freeze_packet(
            SimpleNamespace(
                cwd=str(root), diff_file=str(swap_source), base=None, paths=[]
            ),
            time.monotonic() + 5,
        )
    except review_gate.GateError as exc:
        assert "changed" in exc.reason, exc.reason
    else:
        raise AssertionError("a pathname replaced after open was accepted")

# Frozen packet/profile verification and owner/controller hashing used to
# reopen by pathname as well. Keep a structural assertion beside the live race
# probes so a new Path.read_bytes() call cannot silently recreate that class.
# The controller parts run in the controller's namespace, so they are held to
# the same rule.
# The part list comes from CONTROLLER_PARTS, so a new part cannot escape it.
controller_dir = Path(review_gate.__file__).parent
for controller_file in (
    Path(review_gate.__file__),
    *(controller_dir / part for part in review_gate.CONTROLLER_PARTS),
):
    tree = ast.parse(controller_file.read_text(encoding="utf-8"))
    path_reads = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in {"read_bytes", "read_text"}
    ]
    assert not path_reads, (
        controller_file.name,
        [(node.func.attr, node.lineno) for node in path_reads],
    )

# Resource bounds are checked from fstat before reading. A sparse oversized
# owner file must fail closed instead of allocating its declared size, and an
# individually valid set must still respect the package aggregate ceiling.
oversized_skill = root / "oversized-skill"
oversized_skill.mkdir()
(oversized_skill / "SKILL.md").touch()
os.truncate(oversized_skill / "SKILL.md", review_gate.MAX_SELECTED_SKILL_PACKAGE_BYTES + 1)
try:
    review_gate._hash_skill_package(oversized_skill, "oversized-skill")
except review_gate.GateError as exc:
    assert exc.reason_code == "local_tool_failure", exc.reason_code
else:
    raise AssertionError("an oversized selected-skill file was hashed")

# An append-only ledger grows without bound, so one file may pass the size that
# bounds other inputs; the package ceiling is what stops the read.
ledger_skill = root / "ledger-skill"
(ledger_skill / "references").mkdir(parents=True)
(ledger_skill / "SKILL.md").write_text("# ledger\n", encoding="utf-8")
ledger = ledger_skill / "references" / "ledger.md"
ledger.touch()
os.truncate(ledger, 1_048_577)
first = review_gate._hash_skill_package(ledger_skill, "ledger-skill")
with open(ledger, "r+b") as handle:
    handle.seek(1_048_576)
    handle.write(b"x")
assert first != review_gate._hash_skill_package(ledger_skill, "ledger-skill"), (
    "a byte past the first mebibyte of a selected-skill file must change the digest"
)

# Each read is capped at what the package ceiling still leaves, so a package is
# rejected before a read that would pass the ceiling. A package of exactly the
# ceiling is accepted, an empty file after that still is, and one more byte is not.
ceiling = review_gate.MAX_SELECTED_SKILL_PACKAGE_BYTES
exact_skill = root / "exact-skill"
(exact_skill / "references").mkdir(parents=True)
(exact_skill / "SKILL.md").write_text("# exact\n", encoding="utf-8")
entry_bytes = (exact_skill / "SKILL.md").stat().st_size
filler = exact_skill / "references" / "a-filler.md"
filler.touch()
os.truncate(filler, ceiling - entry_bytes)
tail = exact_skill / "references" / "b-tail.md"
tail.touch()
real_read = review_gate.read_bounded_regular_file
budgets = []
def recording_read(path_value, **kwargs):
    budgets.append(kwargs["maximum"])
    return real_read(path_value, **kwargs)
review_gate.read_bounded_regular_file = recording_read
try:
    review_gate._hash_skill_package(exact_skill, "exact-skill")
    assert budgets == [ceiling, ceiling - entry_bytes, 0], budgets
    tail.write_bytes(b"x")
    try:
        review_gate._hash_skill_package(exact_skill, "exact-skill")
    except review_gate.GateError as exc:
        assert exc.reason_code == "local_tool_failure", exc.reason_code
    else:
        raise AssertionError("a package one byte over the ceiling was hashed")
finally:
    review_gate.read_bounded_regular_file = real_read

aggregate_skill = root / "aggregate-skill"
(aggregate_skill / "references").mkdir(parents=True)
(aggregate_skill / "SKILL.md").write_text("# aggregate\n", encoding="utf-8")
for index in range(9):
    part = aggregate_skill / "references" / f"part-{index}.md"
    part.touch()
    os.truncate(part, 1_000_000)
try:
    review_gate._hash_skill_package(aggregate_skill, "aggregate-skill")
except review_gate.GateError as exc:
    assert exc.reason_code == "local_tool_failure", exc.reason_code
else:
    raise AssertionError("an oversized selected-skill package was hashed")

print("open_once_file_inputs_ok")
PY
)"
file_input_race_rc=$?
check "diff, prior, and completion inputs are read once from a bounded opened descriptor" \
  '[ "$file_input_race_rc" = 0 ] && [ "$file_input_race_probe" = open_once_file_inputs_ok ]'

# The controller is split into parts that run in its own namespace
# (specs/wp4b-script-modularization/plan.md). Each moved name lives only
# in its part: a copy pasted back into review_gate.py would shadow the part, or
# be shadowed by it, and every behavior test would still pass.
controller_parts_probe="$(PYTHONPATH="$WORK/harness/scripts" python3 - <<'PY' 2>&1
import ast
from pathlib import Path

import review_gate

EXPECTED_PARTS = {
    "review_gate_egress.py": {
        "EGRESS_SECRET_PATTERNS",
        "_SECRET_ASSIGNMENT",
        "_SECRET_ASSIGNMENT_PLACEHOLDER_PREFIXES",
        "_SECRET_ASSIGNMENT_PLACEHOLDERS",
        "scan_egress_secrets",
    },
    "review_gate_packet.py": {
        "decode_git_c_path",
        "candidate_paths_from_packet",
        "_validate_untracked_path_text",
        "render_untracked_file",
        "untracked_packet",
        "base_derived_candidate",
        "repository_contract_section",
        "freeze_packet",
        "verify_packet",
    },
    "review_gate_clients.py": {
        "SUPPORTED_CLIENTS",
        "WRAPPERS_WITHOUT_MODEL",
        "CANDIDATE_LOCAL_CODES",
        "CONTROLLER_OWNED_FIELDS",
        "MAX_CONCERN_ID_LENGTH",
        "ALPHANUMERIC_UNICODE_CATEGORIES",
        "NON_TEXT_UNICODE_CATEGORIES",
        "normalize_family",
        "default_client_family",
        "client_order",
        "decode_wrapper",
        "claude_status",
        "normalize_concern_results",
        "record_attempt",
        "record_skip",
        "wrapper_command",
        "CODEX_PROMPT_LIMIT",
        "CODEX_READING",
        "_CODEX_FINDINGS_SCHEMA",
        "CODEX_SCHEMA",
        "CODEX_KEPT_DIAGNOSTIC",
        "CODEX_UNKEPT_DIAGNOSTIC",
        "CODEX_EXIT_INTERRUPTS",
        "codex_payload",
        "codex_packet_prompt",
        "codex_invalid",
        "codex_contract",
        "codex_keep_streams",
        "codex_concerns",
        "codex_judge",
        "codex_packet_attempt",
    },
    "review_gate_process.py": {
        "signal_reviewer_process_group",
        "run",
        "remaining_gate_seconds",
        "invocation_timeout_seconds",
        "invocation_count_for_mode",
        "reviewer_lane_timeout_seconds",
        "remaining_preflight_seconds",
        "apply_gate_timeout",
        "emit_with_gate_deadline",
    },
}
moved = set().union(*EXPECTED_PARTS.values())


def store_names(node):
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return {node.name}
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return {(alias.asname or alias.name).split(".")[0] for alias in node.names}
    found = set()
    if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
        found.add(node.id)
    if isinstance(node, ast.Lambda):
        return found
    for child in ast.iter_child_nodes(node):
        found |= store_names(child)
    return found


def bound_names(path):
    """Every name a file binds in module scope, including through `global`."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in tree.body:
        names |= store_names(node)
    for node in ast.walk(tree):
        if isinstance(node, ast.Global):
            names.update(node.names)
    return tree, names


controller = Path(review_gate.__file__)
assert {name: set(names) for name, names in review_gate.CONTROLLER_PARTS.items()} == EXPECTED_PARTS, (
    review_gate.CONTROLLER_PARTS
)
controller_tree, controller_names = bound_names(controller)
assert not controller_names & moved, sorted(controller_names & moved)
# The parts run in the controller's namespace, so a part docstring would
# replace the controller's own, which is the --help description.
assert review_gate.__doc__ == ast.get_docstring(controller_tree, clean=False), review_gate.__doc__
assert review_gate.build_parser().description == review_gate.__doc__
for part_name, expected in EXPECTED_PARTS.items():
    assert not part_name.startswith("test_"), part_name
    tree, part_names = bound_names(controller.parent / part_name)
    assert ast.get_docstring(tree) is None, part_name
    # The one import a part may have is the annotations future import, and it
    # is the only thing allowed to bind `annotations`.
    imports = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))]
    assert [ast.dump(node) for node in imports] == [
        ast.dump(ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0))
    ], (part_name, [ast.dump(node) for node in imports])
    assigned = set().union(
        *(store_names(node) for node in tree.body if node not in imports)
    ) | {name for node in ast.walk(tree) if isinstance(node, ast.Global) for name in node.names}
    assert assigned == expected, (part_name, sorted(assigned ^ expected))
    assert part_names == expected | {"annotations"}, (part_name, sorted(part_names))
    for name in expected:
        value = getattr(review_gate, name)
        code = getattr(value, "__code__", None)
        if code is not None:
            assert Path(code.co_filename).name == part_name, (name, code.co_filename)
            assert value.__globals__ is vars(review_gate), name
print("controller_parts_ok")
PY
)"
controller_parts_rc=$?
check "each moved controller name is defined only in its part and bound from there" \
  '[ "$controller_parts_rc" = 0 ] && [ "$controller_parts_probe" = controller_parts_ok ]'

# A partial or broken install fails the gate as a structured result, never a
# traceback (exit 1) or a run without the moved code. A part that binds a name
# it does not own (a docstring replaces __doc__) is broken too. review_diff.py
# reads the egress patterns from review_gate.py, so it must fail, not redact
# nothing.
controller_part_install_probe="$(python3 - "$WORK/harness/scripts" "$DIR" "$WORK" <<'PY' 2>&1
import ast
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

harness, source_dir, work = (Path(value) for value in sys.argv[1:])
# Every part in CONTROLLER_PARTS, read without running the controller; the
# split-boundary probe pins that table to its own literal list.
controller_tree = ast.parse((harness / "review_gate.py").read_text(encoding="utf-8"))
(controller_parts,) = [
    ast.literal_eval(node.value)
    for node in controller_tree.body
    if isinstance(node, ast.AnnAssign)
    and isinstance(node.target, ast.Name)
    and node.target.id == "CONTROLLER_PARTS"
]
assert controller_parts, controller_tree
for part in controller_parts:
    faults = (
        "missing", "empty", "fifo", "symlink", "docstring", "foreign-name",
        "system-exit", "gate-error", "shadow-system-exit", "oversized",
    )
    for fault in faults:
        copy = work / f"partial-install-{part}-{fault}"
        shutil.rmtree(copy, ignore_errors=True)
        shutil.copytree(harness, copy)
        target = copy / part
        original = target.read_bytes()
        target.unlink()
        if fault == "empty":
            target.write_bytes(b"")
        elif fault == "docstring":
            target.write_bytes(b'"""A part docstring."""\n' + original)
        elif fault == "foreign-name":
            target.write_bytes(original + b"\nMAX_PACKET_BYTES = 1\n")
        elif fault == "system-exit":
            # A part run as __main__ would take a direct-execution guard.
            target.write_bytes(original + b'\nif __name__ == "__main__":\n    raise SystemExit(1)\n')
        elif fault == "gate-error":
            target.write_bytes(original + b'\nraise GateError("refused", "binding_mismatch")\n')
        elif fault == "shadow-system-exit":
            # The loader's handlers must not look the name up after the part ran.
            target.write_bytes(original + b"\nSystemExit = 1\n")
        elif fault == "oversized":
            target.write_bytes(original)
            os.truncate(target, 1_048_576 + 1)
        elif fault == "fifo":
            os.mkfifo(target)
        elif fault == "symlink":
            shutil.copy(harness / part, copy / f"{part}.real")
            target.symlink_to(copy / f"{part}.real")
        proc = subprocess.run(
            [sys.executable, "-I", str(copy / "review_gate.py"), "--mode", "review"],
            capture_output=True, text=True, timeout=60,
        )
        assert proc.returncode == 2, (part, fault, proc.returncode, proc.stdout, proc.stderr)
        result = json.loads(proc.stdout)
        assert result["reason_code"] == "local_tool_failure", (part, fault, result)
        assert part in result["reason"], (part, fault, result["reason"])
        assert "Traceback" not in proc.stderr, (part, fault, proc.stderr)

driver = (
    "import importlib.util, sys\n"
    "spec = importlib.util.spec_from_file_location('review_diff_under_test', sys.argv[1])\n"
    "module = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(module)\n"
    "try:\n"
    "    text, changed = module.redact('password = \"hunter2hunter2\"')\n"
    "except AttributeError as exc:\n"
    "    print('redact_failed', exc)\n"
    "else:\n"
    "    print('redacted' if changed else 'passed_through', text)\n"
)
# Loading is all or nothing. A rejected egress part has already defined its
# patterns before the ownership check refuses it, and a good egress part loads
# before the packet part is found missing or fails while running; the
# controller keeps none of them.
for fault in ("missing", "foreign-name", "packet-missing", "packet-raises"):
    copy = work / f"partial-install-review-diff-{fault}"
    shutil.rmtree(copy, ignore_errors=True)
    shutil.copytree(harness, copy)
    for name in ("review_diff.py", "review_diff_clients.py"):
        shutil.copy(source_dir / name, copy / name)
    egress = copy / "review_gate_egress.py"
    if fault == "missing":
        egress.unlink()
    elif fault == "foreign-name":
        egress.write_bytes(egress.read_bytes() + b"\nMAX_PACKET_BYTES = 1\n")
    elif fault == "packet-missing":
        (copy / "review_gate_packet.py").unlink()
    else:
        packet = copy / "review_gate_packet.py"
        packet.write_bytes(packet.read_bytes() + b'\nraise GateError("refused", "binding_mismatch")\n')
    proc = subprocess.run(
        [sys.executable, "-I", "-c", driver, str(copy / "review_diff.py")],
        capture_output=True, text=True, timeout=60,
    )
    assert proc.stdout.startswith("redact_failed"), (fault, proc.returncode, proc.stdout, proc.stderr)

# The last part to load fails while running: an importer must find none of the
# names any part defines, not only the egress patterns, and the stored failure
# must name that part. The marker proves the part's body ran after every earlier
# part had bound its names, so a loader that refuses the part before running it
# cannot pass this check.
last_part = list(controller_parts)[-1]
earlier_names = sorted(
    {name for part, names in controller_parts.items() if part != last_part for name in names}
)
copy = work / "partial-install-last-part-raises"
shutil.rmtree(copy, ignore_errors=True)
shutil.copytree(harness, copy)
target = copy / last_part
target.write_bytes(
    target.read_bytes()
    + f"\nif all(name in globals() for name in {earlier_names!r}):\n".encode()
    + b'    print("last_part_ran_after_earlier_parts")\n'
    + b'raise GateError("refused", "binding_mismatch")\n'
)
moved_names = sorted({name for names in controller_parts.values() for name in names})
namespace_check = (
    "import importlib.util, json, sys\n"
    "spec = importlib.util.spec_from_file_location('review_gate_under_test', sys.argv[1])\n"
    "module = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(module)\n"
    "error = module._CONTROLLER_PART_ERROR\n"
    "print(json.dumps({\n"
    "    'bound': [name for name in json.loads(sys.argv[2]) if hasattr(module, name)],\n"
    "    'error': None if error is None else [error.reason_code, error.reason],\n"
    "}))\n"
)
proc = subprocess.run(
    [sys.executable, "-I", "-B", "-c", namespace_check, str(copy / "review_gate.py"), json.dumps(moved_names)],
    capture_output=True, text=True, timeout=60,
)
assert proc.returncode == 0, (last_part, proc.returncode, proc.stdout, proc.stderr)
lines = proc.stdout.splitlines()
assert lines[:1] == ["last_part_ran_after_earlier_parts"] and len(lines) == 2, (last_part, proc.stdout)
loaded = json.loads(lines[1])
assert loaded["bound"] == [], (last_part, loaded)
assert loaded["error"] is not None and loaded["error"][0] == "local_tool_failure", (last_part, loaded)
assert last_part in loaded["error"][1], (last_part, loaded)
print("controller_part_install_ok")
PY
)"
controller_part_install_rc=$?
check "a missing, empty, FIFO, symlinked or foreign-binding controller part is a local_tool_failure result" \
  '[ "$controller_part_install_rc" = 0 ] && [ "$controller_part_install_probe" = controller_part_install_ok ]'

# The reviewer's packet and the landing candidate are two objects. A widened
# packet exists so a reviewer can judge a claim against code outside the diff;
# the candidate exists so a caller can compare a receipt with what actually
# lands. Aliasing them made the two mutually exclusive: widening produced a
# receipt whose candidate no landing could match. These assert the split and the one
# invariant that replaces the equality -- the candidate appears in the packet
# verbatim, so nothing lands that its reviewer did not read.
subject_packet_probe="$(
PYTHONPATH="$WORK/harness/scripts" python3 - "$WORK" <<'PY'
import hashlib
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import review_gate

root = Path(sys.argv[1]) / "subject-vs-packet"
root.mkdir()
# Packet files live OUTSIDE the repository on purpose: the base-derived
# candidate includes untracked files, so a packet written into the worktree
# would become part of the very candidate it has to contain.
outside = Path(sys.argv[1]) / "subject-vs-packet-packets"
outside.mkdir()


def git(*args):
    subprocess.run(
        ["git", "-C", str(root), *args],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


shutil.copytree(Path(sys.argv[1]) / "git-template-repo" / ".git", root / ".git")
(root / "landing.txt").write_text("old\n", encoding="utf-8")
(root / "context.txt").write_text("context-base\n", encoding="utf-8")
git("add", "landing.txt", "context.txt")
git("commit", "-qm", "base")
base = subprocess.run(
    ["git", "-C", str(root), "rev-parse", "HEAD"],
    check=True,
    capture_output=True,
    text=True,
).stdout.strip()
(root / "landing.txt").write_text("new\n", encoding="utf-8")


def freeze(*, diff_file=None, paths=(), base_ref=base, wording=None):
    return review_gate.freeze_packet(
        SimpleNamespace(
            cwd=str(root),
            diff_file=str(diff_file) if diff_file else None,
            base=base_ref,
            paths=list(paths),
            wording_only_proof_file=wording,
        ),
        time.monotonic() + 30,
    )


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def expect_refused(label, **kwargs):
    try:
        result = freeze(**kwargs)
    except review_gate.GateError as exc:
        return exc
    result[0].unlink()
    raise AssertionError(label)


# The base-derived subject: exactly what the landing binder recomputes.
subject_path, subject_hash, subject_candidate_hash, subject_n, subject_paths, _, _ = freeze()
subject_bytes = subject_path.read_bytes()
subject_path.unlink()
assert subject_hash == digest(subject_bytes)
assert subject_candidate_hash == subject_hash
assert subject_n == len(subject_bytes)
assert subject_paths == ["landing.txt"], subject_paths

# A7 -- with no --diff-file the two hashes are the same value, as they are today.
plain_path, plain_packet_hash, plain_candidate_hash, _plain_n, plain_paths, _, _ = freeze()
plain_path.unlink()
assert plain_packet_hash == subject_hash
assert plain_candidate_hash == subject_hash
assert plain_paths == ["landing.txt"], plain_paths

# A1/A2/A3 -- a widened packet carries the whole subject plus context the
# reviewer needs. The packet hash is the widened bytes; the candidate hash is
# still the base-derived subject the binder will recompute.
context = (
    b"\n--- context: skills/code-review/SKILL.md (unchanged, for judgment) ---\n"
    b"the sibling clause the changed lines must not contradict\n"
)
widened = outside / "widened.patch"
widened.write_bytes(subject_bytes + context)
wide_path, wide_packet_hash, wide_candidate_hash, wide_n, wide_paths, _, _ = freeze(
    diff_file=widened
)
try:
    assert wide_packet_hash == digest(subject_bytes + context)
    assert wide_candidate_hash == subject_hash
    assert wide_packet_hash != wide_candidate_hash
    # The reviewer is told where the candidate ends; without that, appended
    # hunks that continue or appear to revert the diff are indistinguishable
    # from candidate content in a packet-bounded read.
    assert wide_n == len(subject_bytes), wide_n
    # A10 -- candidate paths follow the subject, not the packet, so owner
    # selection and the wording-only changed-file comparison stay bound to what
    # lands rather than to whatever context was appended.
    assert wide_paths == ["landing.txt"], wide_paths
finally:
    wide_path.unlink()

# A5 -- a packet missing part of the candidate is refused. This is the property
# the equality used to provide for free.
truncated = outside / "truncated.patch"
truncated.write_bytes(subject_bytes[: len(subject_bytes) // 2] + context)
exc = expect_refused(
    "a packet missing part of the candidate was accepted", diff_file=truncated
)
assert "BEGIN" in str(exc), str(exc)

# A6 -- context appended passes; context spliced into the middle of the
# candidate does not, because then the candidate is no longer in the packet
# verbatim and no cheap check can tell a splice from a silent edit.
split = len(subject_bytes) // 2
interleaved = outside / "interleaved.patch"
interleaved.write_bytes(subject_bytes[:split] + context + subject_bytes[split:])
expect_refused(
    "a packet interleaving context inside the candidate was accepted",
    diff_file=interleaved,
)

# A11 -- context BEFORE the candidate is refused even though the candidate is
# present verbatim. A bare containment test accepts this, and an adversarial
# round showed what it buys: a sanitized decoy diff read as the change while the
# real candidate reads as trailing context.
prepended = outside / "prepended.patch"
prepended.write_bytes(context + subject_bytes)
exc = expect_refused(
    "a packet preceding the candidate with other content was accepted",
    diff_file=prepended,
)
assert "BEGIN" in str(exc), str(exc)

# A4 -- a packet with no relation to the candidate is refused.
unrelated = outside / "unrelated.patch"
unrelated.write_bytes(b"diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n")
expect_refused("an unrelated packet was accepted", diff_file=unrelated)

# A8 -- --diff-file alone keeps today's meaning: no base, so no subject, and
# the candidate hash stays the packet's own hash.
alone_path, alone_packet_hash, alone_candidate_hash, _n, _, _, _ = freeze(
    diff_file=widened, base_ref=None
)
alone_path.unlink()
assert alone_packet_hash == digest(subject_bytes + context)
assert alone_candidate_hash == alone_packet_hash

# A9 -- the wording-only proof is a machine check over a full-context
# base-derived diff and has no meaning over an author-assembled packet.
proof = outside / "wording-only.json"
proof.write_text("{}", encoding="utf-8")
expect_refused(
    "a wording-only proof was accepted over an author-assembled packet",
    diff_file=widened,
    wording=str(proof),
)
# ... in the COMBINED form. Bare --diff-file with a wording-only proof stays
# accepted, which the cases above this block exercise throughout; the boundary
# is where a base-derived candidate and author-assembled bytes would both be in
# play with nothing saying which one the proof's scope describes.
result = freeze(diff_file=widened, base_ref=None, wording=str(proof))
result[0].unlink()

# A12 -- an empty base-derived candidate is refused rather than trivially
# satisfying the prefix check, which every packet does for empty bytes.
empty_repo = Path(sys.argv[1]) / "empty-candidate"
empty_repo.mkdir()
shutil.copytree(Path(sys.argv[1]) / "git-template-repo" / ".git", empty_repo / ".git")
(empty_repo / "kept.txt").write_text("unchanged\n", encoding="utf-8")
subprocess.run(
    ["git", "-C", str(empty_repo), "add", "kept.txt"],
    check=True,
    stdout=subprocess.DEVNULL,
)
subprocess.run(
    ["git", "-C", str(empty_repo), "commit", "-qm", "base"],
    check=True,
    stdout=subprocess.DEVNULL,
)
empty_base = subprocess.run(
    ["git", "-C", str(empty_repo), "rev-parse", "HEAD"],
    check=True,
    capture_output=True,
    text=True,
).stdout.strip()
try:
    review_gate.freeze_packet(
        SimpleNamespace(
            cwd=str(empty_repo),
            diff_file=str(widened),
            base=empty_base,
            paths=[],
            wording_only_proof_file=None,
        ),
        time.monotonic() + 30,
    )
except review_gate.GateError as exc:
    assert exc.reason_code == "empty_diff", exc.reason_code
else:
    raise AssertionError("an empty base-derived candidate was accepted")

print("subject_packet_split_ok")
PY
)"
subject_packet_rc=$?
check "a widened packet keeps the base-derived candidate and must contain it verbatim" \
  '[ "$subject_packet_rc" = 0 ] && [ "$subject_packet_probe" = subject_packet_split_ok ]'

reset_case missing_coverage passed unavailable
out="$(run_gate --diff-file "$WORK/secret-diff.patch")"; rc=$?
check "missing coverage cannot widen egress for a secret-bearing diff without approval" \
  '[ "$rc" = 2 ] && [ "$(cat "$WORK/state/client_sequence")" = claude ] && [ ! -e "$WORK/state/kimi_profile_hash" ] && json_fields "$out" reason_code=egress_denied egress.secret_scan.0=aws_access_key_id'

reset_case missing_coverage passed unavailable
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "a clean reply without per-concern conclusions cannot satisfy the gate" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi " ] && json_fields "$out" selected_client=kimi skipped_clients.0.reason_code=invalid_model_output'

# The wire, not its ends: builds_synthetic_slot and normalize_concern_results are
# each asserted directly, but only a run through the gate proves the flag is
# returned by freeze_review_profile and forwarded by main. Drop the forwarding and
# the challenge case below stops accepting.
#
# The review case does NOT cover the opposite mistake. Every review profile has
# several concerns, so a flag forwarded unconditionally would still be refused for
# failing the single-slot count rather than the flag — no end-to-end review case
# can distinguish the two. That direction is covered directly instead, by
# builds_synthetic_slot returning False for non-challenge modes and by
# normalize_concern_results refusing a renamed result when the flag is absent.
# What the review case does prove is that a renamed id is not accepted there.
reset_case renamed_concern passed unavailable
out="$(run_challenge_gate --focus "the release path under cancellation")"; rc=$?
check "challenge accepts a renamed concern id through the whole gate" \
  '[ "$rc" = 0 ] && json_fields "$out" selected_client=claude status=passed reviewed_concerns.0=challenge_focus attempts.0.concern_results.0.concern=a_focus_shaped_slug'

reset_case renamed_concern passed unavailable
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "review refuses the same renamed concern id" \
  '[ "$rc" = 2 ] && json_fields "$out" status=inconclusive attempts.0.status=inconclusive'

# What the id bound does and does not do. It decides what may be ACCEPTED: an
# oversized id cannot become a recorded conclusion. It does not keep the raw
# string out of the attempt record, because record_attempt runs before
# normalize_concern_results and copies the payload verbatim — an earlier comment
# here claimed the opposite ordering and a review round caught it. That is the
# design, not a leak to plug: attempt records are evidence of what a reviewer
# actually returned, and every field in them is unbounded the same way, so
# truncating one would forge the evidence while fixing nothing. Both halves are
# pinned so neither can be quietly changed into the other.
reset_case oversized_concern_id passed unavailable
out="$(run_challenge_gate --focus "the release path under cancellation")"; rc=$?
check "an oversized concern id is refused while the raw reply stays readable" \
  '[ "$rc" = 2 ] && json_fields "$out" status=inconclusive reason_code=invalid_model_output && [ "$(printf %s "$out" | python3 -c "import json,sys; print(len(json.load(sys.stdin)[\"attempts\"][0][\"concern_results\"][0][\"concern\"]))")" = 600 ]'

reset_case partial_coverage passed unavailable
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "partial concern conclusions are terminal and cannot be laundered by fallback" \
  '[ "$rc" = 2 ] && [ "$(cat "$WORK/state/client_sequence")" = claude ] && json_fields "$out" reason_code=invalid_model_output attempts.0.concern_evidence=true'

reset_case extra_coverage passed unavailable
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "extra concern conclusions are terminal and cannot expand controller scope" \
  '[ "$rc" = 2 ] && [ "$(cat "$WORK/state/client_sequence")" = claude ] && json_fields "$out" reason_code=invalid_model_output attempts.0.concern_evidence=true'

reset_case placeholder_coverage passed unavailable
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "complete but placeholder concern conclusions cannot false-green" \
  '[ "$rc" = 2 ] && [ "$(cat "$WORK/state/client_sequence")" = claude ] && json_fields "$out" reason_code=invalid_model_output attempts.0.concern_evidence=true'

reset_case findings unavailable unavailable
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "Claude findings remain findings" \
  '[ "$rc" = 0 ] && json_fields "$out" status=findings selected_client=claude next_action=triage_findings_and_continue_independent_work autonomous_review_budget=1 autonomous_review_index=1 autonomous_review_allowed=false human_decision_required=true review_state=post_review_budget findings_require_implementer_self_review=true self_review_gate.required=true self_review_gate.required_triggers.0=findings_returned self_review_gate.required_triggers.1=post_review_budget_checkpoint self_review_gate.satisfied_triggers.0=before_external_review self_review_gate.blocks.0=external_review self_review_gate.blocks.1=completion_claim self_review_gate.allowed_next_actions.0=deep_self_review self_review_gate.allowed_next_actions.1=continue_implementation self_review_gate.allowed_next_actions.2=continue_independent_work && ! grep -q recurring_findings_design_check <<<"$out"'

reset_case quota passed unavailable
out="$(run_gate --allow-fallback-egress)"; rc=$?
# With the default implementer (openai), Codex runs and refuses itself as the
# same family before inference, so it is one recorded attempt here.
check "candidate-local Claude failure uses Kimi next" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi " ] && json_fields "$out" selected_client=kimi fallback_attempt_count=2 attempts.1.client=codex attempts.1.reason_code=same_family_as_implementer'

reset_case quota findings unavailable
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "selected fallback findings are promoted to the stable result contract" \
  '[ "$rc" = 0 ] && json_fields "$out" status=findings selected_client=kimi selected_attempt_index=2 findings.0.severity=P1 findings.0.file=fallback.py primary.status=inconclusive fallbacks.0.client=codex fallbacks.1.status=findings'

reset_case quota quota passed
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "candidate-local Kimi failure continues to OpenCode" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi opencode " ] && json_fields "$out" selected_client=opencode fallback_attempt_count=3'
claude_hash="$(cat "$WORK/state/claude_hash")"
check "all attempted clients receive the same frozen packet" \
  '[ "$claude_hash" = "$(cat "$WORK/state/kimi_hash")" ] && [ "$claude_hash" = "$(cat "$WORK/state/opencode_hash")" ] && json_fields "$out" packet_sha256="$claude_hash"'
claude_profile_hash="$(cat "$WORK/state/claude_profile_hash")"
check "all attempted clients receive the same staged review profile" \
  '[ "$claude_profile_hash" = "$(cat "$WORK/state/kimi_profile_hash")" ] && [ "$claude_profile_hash" = "$(cat "$WORK/state/opencode_profile_hash")" ] && json_fields "$out" review_profile_sha256="$claude_profile_hash" stage=build review_depth=build challenge_budget=0 reviewed_concerns.0=correctness'

reset_case quota quota native_timeout passed
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "native owner-skill timeout receipt remains fail-closed and cascade-eligible through the gate" \
  '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi opencode " ] && json_fields "$out" status=inconclusive reason_code=timeout attempts.3.status=inconclusive attempts.3.reason=review_native_skill_stream_timeout attempts.3.reason_code=timeout attempts.3.cascade_eligible=true attempts.3.timeout_diagnostic.native_owner_skills_requested=true attempts.3.diagnostic_artifacts.retained=true'

# A reviewer-local input ceiling is a client capability failure, not a candidate
# defect. It must cascade; dropping capability_missing from the allowed set
# would turn a routine transport limit into a lane-fatal result.
reset_case quota oversize_inline passed
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "a client-local input ceiling cascades instead of stopping the lane" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi opencode " ] && json_fields "$out" selected_client=opencode attempts.2.reason_code=capability_missing'

reset_case quota concern_cascade passed
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "gate never cascades past explicit concern evidence" \
  '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi " ] && json_fields "$out" reason_code=invalid_model_output attempts.2.concern_evidence=true'

reset_case quota_mutate passed passed
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "packet mutation fails before another client" \
  '[ "$rc" = 2 ] && [ "$(cat "$WORK/state/client_sequence")" = claude ] && json_fields "$out" reason_code=binding_mismatch client_order.0=claude attempts.0.client=claude attempts.0.reason_code=binding_mismatch'

reset_case quota boundary passed
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "tool-boundary failure is terminal" \
  '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi " ] && json_fields "$out" reason_code=tool_boundary_violation'

reset_case quota unavailable mismatch
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "mode attribution mismatch is terminal" \
  '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi opencode " ] && json_fields "$out" reason_code=binding_mismatch'

reset_case quota passed passed
out="$(run_gate --diff-file "$WORK/secret-diff.patch")"; rc=$?
check "secret-bearing non-Claude egress is denied unless approved" \
  '[ "$rc" = 2 ] && [ "$(cat "$WORK/state/client_sequence")" = claude ] && json_fields "$out" reason_code=egress_denied egress.allowed=false egress.secret_scan.0=aws_access_key_id'

reset_case quota passed passed
out="$(run_gate)"; rc=$?
check "a clean (secret-free) diff egresses to a non-Claude reviewer without the approval flag" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi " ] && json_fields "$out" selected_client=kimi egress.allowed=true egress.approval_flag=false'

reset_case quota passed passed
out="$(run_gate --review-plan-file "$WORK/secret-plan.json")"; rc=$?
check "a secret in the review plan (which egresses in the profile) blocks non-Claude egress without approval" \
  '[ "$rc" = 2 ] && [ "$(cat "$WORK/state/client_sequence")" = claude ] && json_fields "$out" reason_code=egress_denied egress.secret_scan.0=aws_access_key_id'

reset_case quota passed passed
out="$(run_gate --diff-file "$WORK/secret-diff.patch" --allow-fallback-egress)"; rc=$?
check "a secret-bearing diff egresses when the approval flag is passed" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi " ] && json_fields "$out" selected_client=kimi egress.allowed=true egress.approval_flag=true egress.secret_scan.0=aws_access_key_id'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
  --implementer-family openai)"; rc=$?
check "review runs without a --review-plan-file and marks the plan derived-default" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/client_sequence")" = claude ] && json_fields "$out" review_plan_source=derived-default'

# The derived default has no intent to quote the requester in; --focus carries
# their words to the reviewer instead.
reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
  --implementer-family openai --focus "Requester: record the differences only")"; rc=$?
profile="$(cat "$WORK/state/claude_profile" 2>/dev/null || true)"
check "a derived-default review carries the --focus words in the reviewer profile" \
  '[ "$rc" = 0 ] && json_fields "$out" review_plan_source=derived-default && json_fields "$profile" "challenge_focus=Requester: record the differences only"'

# Every client gets the same frozen profile file, so a fallback reviewer sees
# the words too; a credential-shaped value in them blocks non-Claude egress.
reset_case quota passed passed
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
  --implementer-family openai --focus "Requester: record the differences only")"; rc=$?
profile="$(cat "$WORK/state/claude_profile" 2>/dev/null || true)"
check "a fallback reviewer gets the same profile, --focus words included" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi " ] && [ "$(cat "$WORK/state/kimi_profile_hash")" = "$(cat "$WORK/state/claude_profile_hash")" ] && json_fields "$profile" "challenge_focus=Requester: record the differences only"'

reset_case quota passed passed
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
  --implementer-family openai --focus "Requester: use the key AKIAIOSFODNN7EXAMPLE")"; rc=$?
check "a credential-shaped --focus value blocks non-Claude egress without approval" \
  '[ "$rc" = 2 ] && [ "$(cat "$WORK/state/client_sequence")" = claude ] && json_fields "$out" reason_code=egress_denied egress.secret_scan.0=aws_access_key_id'

# The extraction lane needs a skill-extraction-workflow file in the candidate; a
# delta pass without one is refused before any reviewer runs, and the refusal
# names where the delta-pass recipe for that case lives.
reset_case passed unavailable unavailable
out="$(run_gate --review-lane extraction --challenge-budget 0)"; rc=$?
check "the extraction lane refuses a candidate it does not own and points at the delta-pass recipe" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input && printf "%s" "$out" | grep -q "dual-track-review-gate.md, delta pass"'

reset_case passed unavailable unavailable
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "a supplied review plan is marked implementer-supplied" \
  '[ "$rc" = 0 ] && json_fields "$out" review_plan_source=implementer-supplied'

out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode complete --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
  --implementer-family openai --completion-review-result-file "$WORK/completion-review.json")"; rc=$?
check "complete mode still requires an explicit --review-plan-file" \
  '[ "$rc" = 2 ] && json_fields "$out" reason_code=completion_checkpoint_invalid'

reset_case auth passed passed
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "Claude auth-path failure requests host retry first" \
  '[ "$rc" = 2 ] && [ "$(cat "$WORK/state/client_sequence")" = claude ] && json_fields "$out" next_action=host_retry'

reset_case quota auth passed
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "Kimi auth-path failure requests the same bounded host retry" \
  '[ "$rc" = 2 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi " ] && json_fields "$out" reason_code=auth_path_unavailable next_action=host_retry'

reset_case quota auth passed
out="$(run_gate --host-remediation-attempted --allow-fallback-egress)"; rc=$?
check "Kimi auth failure after host retry may use the next client" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi opencode " ]'

reset_case auth passed unavailable
out="$(run_gate --host-remediation-attempted --allow-fallback-egress)"; rc=$?
check "auth failure after host retry may use the next client" \
  '[ "$rc" = 0 ] && [ "$(tr "\n" " " < "$WORK/state/client_sequence")" = "claude kimi " ]'

reset_case unavailable unavailable unavailable host_path
out="$(CODE_REVIEW_CLIENT_ORDER=codex run_gate --implementer-family anthropic --allow-fallback-egress)"; rc=$?
check "Codex sandbox host-path failure requests one host retry" \
  '[ "$rc" = 2 ] && [ "$(cat "$WORK/state/client_sequence")" = codex ] && json_fields "$out" reason_code=host_path_unavailable next_action=host_retry'

reset_case unavailable unavailable unavailable host_path
out="$(CODE_REVIEW_CLIENT_ORDER=codex run_gate --implementer-family anthropic --host-remediation-attempted --allow-fallback-egress)"; rc=$?
check "Codex repeated host-path failure becomes fallback-eligible only after retry" \
  '[ "$rc" = 2 ] && json_fields "$out" reason_code=host_path_unavailable_after_host_retry'

# The gate's own fail-closed floor: when the configured order contains no
# cross-family client, every candidate is skipped in preflight and the loop
# exhausts without ever setting a per-client reason. The initial
# `no_independent_reviewer_available` must survive to the terminal envelope --
# an independent review that never ran must not read as a clean lane.
reset_case unavailable unavailable unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=claude run_gate --implementer-family anthropic)"; rc=$?
# client_sequence is appended only after the fake wrapper's argument loop, so on
# its own it cannot tell "never spawned" from "spawned and died early". The
# wrapper records ${client}_timeout inside that loop, strictly earlier, so
# asserting both is what pins the skip to preflight rather than to a short-lived
# provider process.
check "an order without any cross-family reviewer fails closed instead of reporting a clean lane" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && [ ! -e "$WORK/state/claude_timeout" ] && json_fields "$out" status=inconclusive reason_code=no_independent_reviewer_available next_action=stop_reviewer_lane skipped_clients.0.client=claude skipped_clients.0.stage=preflight skipped_clients.0.reason_code=same_family_as_implementer'

# Precision row for the guard above: skipping a same-family client must cost
# that client only, not the lane. A tightening that turned the skip into a
# terminal outcome would pass the case above and fail here.
reset_case unavailable passed unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=claude,kimi run_gate --implementer-family anthropic)"; rc=$?
check "a same-family skip still leaves a cross-family reviewer usable" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/client_sequence")" = kimi ] && json_fields "$out" selected_client=kimi skipped_clients.0.reason_code=same_family_as_implementer'

# Slice 3: the controller reads families through reviewer_identity.py, the same
# table as the diff-first runner. A name the runner accepts is accepted here.
reset_case passed unavailable unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=claude run_gate --implementer-family gpt)"; rc=$?
check "identity: gpt names the OpenAI family, as in the diff-first runner" \
  '[ "$rc" = 0 ] && json_fields "$out" selected_client=claude'

# For provider/model only the model part counts: a Claude model behind an
# OpenAI-compatible provider is the Claude family, so Claude is skipped.
reset_case passed passed unavailable
out="$(CODE_REVIEW_CLIENT_ORDER=claude,kimi run_gate --implementer-family openai/claude-opus)"; rc=$?
check "identity: the implementer's provider part does not decide its family" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/client_sequence")" = kimi ] && json_fields "$out" selected_client=kimi skipped_clients.0.client=claude skipped_clients.0.reason_code=same_family_as_implementer'

# The same rule on the reviewer side: a reply naming a Claude model behind an
# OpenAI-compatible provider is not independent of a Claude implementer.
reset_case unavailable passed unavailable
printf 'openai/claude-x' >"$WORK/state/kimi_family"
out="$(CODE_REVIEW_CLIENT_ORDER=claude,kimi run_gate --implementer-family claude)"; rc=$?
check "identity: a reviewer reply's provider part does not decide its family" \
  '[ "$rc" = 2 ] && json_fields "$out" status=inconclusive reason_code=same_family_as_implementer'

# A reply whose model contradicts the family it declares is unattributed: a
# Claude family declared over a GPT model cannot pass an OpenAI implementer.
reset_case unavailable passed unavailable
printf 'claude' >"$WORK/state/kimi_family"
printf 'gpt-5' >"$WORK/state/kimi_model"
out="$(CODE_REVIEW_CLIENT_ORDER=kimi run_gate --implementer-family openai)"; rc=$?
check "identity: a reply whose model contradicts its declared family is not credited" \
  '[ "$rc" = 2 ] && json_fields "$out" status=inconclusive reason_code=missing_or_unmapped_reviewer_family'

# The Claude wrapper inherits ANTHROPIC_MODEL: a Claude CLI pointed at a Kimi
# model is the Kimi family, so it is skipped for a Kimi implementer.
reset_case passed unavailable unavailable
out="$(ANTHROPIC_MODEL=kimi-k2 CODE_REVIEW_CLIENT_ORDER=claude run_gate --implementer-family kimi)"; rc=$?
check "identity: the Claude wrapper is classified by ANTHROPIC_MODEL" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" skipped_clients.0.client=claude skipped_clients.0.stage=preflight skipped_clients.0.reason_code=same_family_as_implementer'

# The egress tripwire spares only a Claude client running a Claude model: a
# Claude CLI pointed at GPT is a non-Claude egress for a secret-bearing packet.
reset_case passed unavailable unavailable
out="$(ANTHROPIC_MODEL=gpt-5 CODE_REVIEW_CLIENT_ORDER=claude run_gate --implementer-family claude --diff-file "$WORK/secret-diff.patch")"; rc=$?
check "identity: a Claude CLI on another family's model gets the egress tripwire" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" skipped_clients.0.client=claude skipped_clients.0.reason_code=egress_denied'

# A Claude CLI whose model is of unknown family (an alias redirected to GPT)
# is skipped before launch, so the next reviewer still runs.
reset_case passed passed unavailable
out="$(ANTHROPIC_MODEL=sonnet ANTHROPIC_DEFAULT_SONNET_MODEL=gpt-5 CODE_REVIEW_CLIENT_ORDER=claude,kimi run_gate --implementer-family claude)"; rc=$?
check "identity: a Claude of unknown family is skipped before launch and the next reviewer runs" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/client_sequence")" = kimi ] && json_fields "$out" selected_client=kimi skipped_clients.0.client=claude skipped_clients.0.stage=preflight skipped_clients.0.reason_code=missing_or_unmapped_reviewer_family'

# A partial install without the identity module is a structured local failure.
reset_case passed unavailable unavailable
mv "$WORK/harness/scripts/reviewer_identity.py" "$WORK/reviewer_identity.py.aside"
out="$(run_gate)"; rc=$?
mv "$WORK/reviewer_identity.py.aside" "$WORK/harness/scripts/reviewer_identity.py"
check "identity: a missing reviewer_identity.py is a local_tool_failure, never exit 1" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=local_tool_failure'

# Slice 6, A8: the same for the receipt module, with the identity module present.
reset_case passed unavailable unavailable
receipt_aside=0
mv "$WORK/harness/scripts/review_receipt.py" "$WORK/review_receipt.py.aside" && receipt_aside=1
out="$(run_gate)"; rc=$?
[ "$receipt_aside" = 1 ] && mv "$WORK/review_receipt.py.aside" "$WORK/harness/scripts/review_receipt.py"
check "receipt: a missing review_receipt.py is a local_tool_failure, never exit 1" \
  '[ "$receipt_aside" = 1 ] && [ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=local_tool_failure'

# Slice 7: the controller drives Codex through its adapter; Codex is the fake
# CLI from test_codex_packet.py on PATH, Kimi the stub wrapper.
run_codex_kimi() {
  CODE_REVIEW_CLIENT_ORDER=codex,kimi run_gate --implementer-family anthropic --allow-fallback-egress "$@"
}
codex_sequence() { tr "\n" " " <"$WORK/state/client_sequence" 2>/dev/null; }

reset_case unavailable passed unavailable passed
out="$(run_codex_kimi)"; rc=$?
check "slice 7 A16: a passing Codex attempt keeps the wrapper's payload fields" \
  '[ "$rc" = 0 ] && [ "$(codex_sequence)" = "codex " ] && json_fields "$out" status=passed selected_client=codex attempts.0.reviewer=codex attempts.0.reviewer_family=openai attempts.0.model=gpt-test attempts.0.provider=openai attempts.0.native_skill_binding=not_requested attempts.0.wrapper_exit_code=0 reviewed_concerns.0=correctness'

for concern_case in concern_cascade finding_then_clean_failure; do
  reset_case unavailable passed unavailable "$concern_case"
  out="$(run_codex_kimi)"; rc=$?
  check "slice 7 A8: a Codex answer with concern evidence ($concern_case) stops the lane" \
    '[ "$rc" = 2 ] && [ "$(codex_sequence)" = "codex " ] && json_fields "$out" reason_code=invalid_model_output next_action=stop_reviewer_lane attempts.0.concern_evidence=true attempts.0.wrapper_exit_code=2'
done

reset_case unavailable passed unavailable no_concerns
out="$(run_codex_kimi)"; rc=$?
check "slice 7 A9: a Codex answer without per-concern conclusions is a coverage failure the next client follows" \
  '[ "$rc" = 0 ] && [ "$(codex_sequence)" = "codex kimi " ] && json_fields "$out" selected_client=kimi attempts.0.reason_code=invalid_model_output attempts.0.concern_evidence=false'

for terminal_case in tool_command stream_gap no_turn_completed eperm_after_event replace_auth; do
  reset_case unavailable passed unavailable "$terminal_case"
  out="$(run_codex_kimi)"; rc=$?
  check "slice 7 A6/A7/A10b: Codex $terminal_case is terminal and Kimi never runs" \
    '[ "$rc" = 2 ] && [ "$(codex_sequence)" = "codex " ] && json_fields "$out" status=inconclusive next_action=stop_reviewer_lane attempts.0.cascade_eligible=false'
done

for cascade_case in quota quota_turn_failed unavailable; do
  reset_case unavailable passed unavailable "$cascade_case"
  out="$(run_codex_kimi)"; rc=$?
  check "slice 7 A10/A3: Codex $cascade_case moves to the next client" \
    '[ "$rc" = 0 ] && [ "$(codex_sequence)" = "codex kimi " ] && json_fields "$out" selected_client=kimi attempts.0.cascade_eligible=true'
done

reset_case unavailable passed unavailable hang
codex_started=$SECONDS
out="$(FAKE_CODEX_HANG=90 CODE_REVIEW_CLIENT_ORDER=codex run_gate --implementer-family anthropic --allow-fallback-egress --timeout 600 --total-timeout 30)"; rc=$?
codex_elapsed=$((SECONDS - codex_started))
codex_hang_pid="$(cat "$WORK/state/codex_hang_pid" 2>/dev/null || true)"
codex_hang_gone=0
if [ -n "$codex_hang_pid" ] && ! kill -0 "$codex_hang_pid" 2>/dev/null; then codex_hang_gone=1; fi
check "slice 7 A13: a hanging Codex is killed inside the gate's total deadline" \
  '[ "$rc" = 2 ] && [ "$codex_elapsed" -le 32 ] && [ "$codex_hang_gone" = 1 ] && json_fields "$out" status=inconclusive attempts.0.reason=codex_timeout'

for adapter_part in review_diff_clients.py review_diff_acp.py concern_excerpt.py; do
  reset_case unavailable passed unavailable passed
  part_aside=0
  mv "$WORK/harness/scripts/$adapter_part" "$WORK/$adapter_part.aside" && part_aside=1
  out="$(run_codex_kimi)"; rc=$?
  [ "$part_aside" = 1 ] && mv "$WORK/$adapter_part.aside" "$WORK/harness/scripts/$adapter_part"
  reset_case unavailable passed unavailable passed
  control_out="$(run_codex_kimi)"; control_rc=$?
  check "slice 7 A19: a missing $adapter_part is a local_tool_failure; the full tree passes" \
    '[ "$part_aside" = 1 ] && [ "$rc" = 2 ] && json_fields "$out" reason_code=local_tool_failure && [ "$control_rc" = 0 ] && json_fields "$control_out" status=passed'
done

# An older reviewer_identity.py without a function the controller calls is the
# same structured failure, not an AttributeError later.
reset_case passed unavailable unavailable
cp "$WORK/harness/scripts/reviewer_identity.py" "$WORK/reviewer_identity.py.aside"
sed -i.bak 's/^def claude_env_family(/def renamed_claude_env_family(/' "$WORK/harness/scripts/reviewer_identity.py"
rm -f "$WORK/harness/scripts/reviewer_identity.py.bak"
out="$(run_gate)"; rc=$?
mv "$WORK/reviewer_identity.py.aside" "$WORK/harness/scripts/reviewer_identity.py"
check "identity: an older reviewer_identity.py is a local_tool_failure, never a crash" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=local_tool_failure'

printf '' >"$WORK/empty-diff.patch"
reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --cwd "$WORK/repo" --diff-file "$WORK/empty-diff.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json")"; rc=$?
# No ${client}_timeout assertion here: freeze_packet raises before the client
# loop exists, so no wrapper is ever spawned on this path and the clause would
# be unreachable decoration. reason_code plus the absent client_sequence is the
# whole reachable surface.
check "an empty candidate fails before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" status=inconclusive reason_code=empty_diff fallback_eligible=false next_action=stop_reviewer_lane'

# --challenge-index is derived, not defaulted: in each shape exactly one value is
# legal, so an omitted flag resolves to that value instead of to a constant that
# is illegal in the mode the flag exists for. Explicit values keep their old
# validation, which is what the last three rows here pin.
challenge_gate_no_index() {
  REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
    --mode challenge --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
    --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
    --challenge-budget 1 --focus fallback-contract "$@"
}

reset_case quota passed unavailable
out="$(challenge_gate_no_index --allow-fallback-egress)"; rc=$?
check "an untracked challenge without --challenge-index resolves to its only legal index" \
  '[ "$rc" = 0 ] && json_fields "$out" mode=challenge challenge_index=1'

reset_case quota passed unavailable
out="$(challenge_gate_no_index --allow-fallback-egress --challenge-index 0)"; rc=$?
check "an explicit --challenge-index 0 is still rejected in challenge mode" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input'

# Budget 2 on purpose: with budget 1 an index of 2 is caught by the range check
# first, so it would never reach the tracked-chain requirement this row pins.
reset_case quota passed unavailable
out="$(challenge_gate_no_index --allow-fallback-egress --challenge-budget 2 --challenge-index 2)"; rc=$?
check "an explicit later untracked challenge index still demands a tracked chain" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_required'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --challenge-index 1)"; rc=$?
check "--challenge-index outside challenge mode is still rejected" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input'

# The guard reads `challenge_index != 0`, so it rejects a nonzero index outside
# challenge mode and an explicit 0 keeps running. Pinned because the resolver now
# makes explicit-0 and omitted distinguishable, so a later presence-sensitive
# tightening would be a silent CLI break rather than a caught one.
reset_case passed unavailable unavailable
out="$(run_gate --challenge-index 0)"; rc=$?
check "an explicit --challenge-index 0 outside challenge mode is not rejected on the index" \
  '[ "$rc" = 0 ] && json_fields "$out" mode=review challenge_index=0'

reset_case passed unavailable unavailable
out="$(run_gate)"; rc=$?
check "review mode without --challenge-index still carries index 0" \
  '[ "$rc" = 0 ] && json_fields "$out" mode=review challenge_index=0'

# An orphan --autonomous-review-index (no --review-chain-id) is rejected before
# the derivation could matter. Pinned so that if that guard ever moves, the
# resolver is already keyed off chain presence rather than silently deriving a
# tracked value for an untracked invocation.
reset_case passed unavailable unavailable
out="$(challenge_gate_no_index --challenge-budget 2 --autonomous-review-index 3)"; rc=$?
check "an untracked challenge carrying an orphan Agent review index is rejected before derivation" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid'

reset_case passed unavailable unavailable
out="$(run_completion_gate --completion-review-result-file "$WORK/completion-review.json")"; rc=$?
check "complete mode without --challenge-index still carries index 0" \
  '[ "$rc" = 0 ] && json_fields "$out" mode=complete challenge_index=0'

reset_case legacy passed passed
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "legacy inconclusive without machine fields fails closed" \
  '[ "$rc" = 2 ] && [ "$(cat "$WORK/state/client_sequence")" = claude ]'

reset_case quota passed unavailable
out="$(run_challenge_gate --allow-fallback-egress --focus fallback-contract)"; rc=$?
check "challenge mode remains challenge across clients" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/claude_mode")" = challenge ] && [ "$(cat "$WORK/state/kimi_mode")" = challenge ] && json_fields "$out" mode=challenge challenge_budget=1 challenge_index=1 challenge_focus=fallback-contract challenge_rounds_remaining=0 autonomous_review_budget=2 autonomous_review_index=2 autonomous_reviews_remaining=0 autonomous_review_allowed=false human_decision_required=false review_state=reviewed next_action=deep_self_review_before_completion completion_gated=true reviewed_concerns.0=challenge_focus self_review_gate.required=true self_review_gate.required_triggers.0=before_completion_claim && ! grep -q challenges_used <<<"$out"'

printf '%s\n' "$out" >"$WORK/untracked-challenge.json"
reset_case passed unavailable unavailable
out="$(run_completion_gate --challenge-budget 1 --completion-review-result-file "$WORK/untracked-challenge.json")"; rc=$?
check "an untracked standalone challenge cannot become Agent completion evidence" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=completion_checkpoint_invalid completion_gated=true'

reset_case passed unavailable unavailable
out="$(run_challenge_gate --challenge-budget 2 --challenge-index 2 --focus missing-chain-history)"; rc=$?
check "a later challenge requires the single tracked Agent review chain" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_required'

reset_case passed unavailable unavailable
out="$(run_challenge_gate)"; rc=$?
check "every challenge requires an explicit focus before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input'

reset_case passed unavailable unavailable
out="$(run_challenge_gate --stage explore --risk-tag shared-gate --review-plan-file "$WORK/high-risk-plan.json" --focus trust-boundary)"; rc=$?
check "high-risk challenge keeps its focus plus the high-risk boundary only" \
  '[ "$rc" = 0 ] && json_fields "$out" reviewed_concerns.0=challenge_focus reviewed_concerns.1=high_risk_boundary && ! grep -q correctness <<<"$out"'

reset_case passed unavailable unavailable
out="$(run_challenge_gate --challenge-budget 2 --challenge-index 1 --focus trust-boundary)"; rc=$?
check "a clean challenge may stop before exhausting its maximum budget" \
  '[ "$rc" = 0 ] && json_fields "$out" mode=challenge challenge_budget=2 challenge_index=1 challenge_rounds_remaining=1 autonomous_review_budget=3 autonomous_review_index=2 autonomous_reviews_remaining=1 autonomous_review_allowed=true next_action=orchestrator_verify_history'

for stage in explore build release; do
  reset_case passed unavailable unavailable
  if [ "$stage" = release ]; then
    out="$(run_gate --stage "$stage" --review-chain-id release-task --autonomous-review-index 1)"; rc=$?
  else
    out="$(run_gate --stage "$stage")"; rc=$?
  fi
  check "stage $stage selects and records its minimum review depth" \
    '[ "$rc" = 0 ] && json_fields "$out" stage='"$stage"' review_depth='"$stage"''
done

reset_case passed unavailable unavailable
out="$(run_gate --challenge-budget 2)"; rc=$?
check "an initial review with challenge capacity requires a tracked Agent chain" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_required next_action=stop_reviewer_lane'

reset_case passed unavailable unavailable
out="$(run_gate --stage explore --risk-tag shared-gate --review-plan-file "$WORK/high-risk-plan.json" --review-chain-id high-risk-task --autonomous-review-index 1)"; rc=$?
check "high-risk tags raise explore to release depth and default one challenge" \
  '[ "$rc" = 0 ] && json_fields "$out" stage=explore stage_source=caller-declared review_depth=release risk_tags_source=caller-declared challenge_budget=1 challenge_rounds_remaining=1 review_chain_tracked=true review_chain_id=high-risk-task autonomous_review_budget=2 autonomous_review_index=1 autonomous_reviews_remaining=1 autonomous_review_allowed=true next_action=run_challenge completion_gated=true risk_tags.0=shared-gate reviewed_concerns.8=high_risk_boundary self_review_gate.required=false self_review_gate.satisfied_triggers.0=before_external_review self_review_gate.satisfied_triggers.1=risk_or_scope_escalation'

# Release/high-risk normally requires a challenge. The only single-review
# exception is a candidate-bound deterministic wording-only proof whose result
# the controller can reproduce from the frozen canonical unified packet.
mkdir -p "$WORK/wording-reviewed-repo/skills/code-review/references"
printf '%s\n' '# Code Review' \
  >"$WORK/wording-reviewed-repo/skills/code-review/SKILL.md"
for target in \
  fenced-backtick.md \
  fenced-tilde.md \
  fenced-unclosed.md \
  fenced-list-bullet.md \
  fenced-list-ordered.md \
  fenced-list-indented.md \
  indented-space.md \
  indented-tab.md \
  indented-list.md \
  html-pre.md \
  html-code.md \
  inline-code.md \
  link-destination.md \
  heading-structure.md \
  list-structure.md \
  table-structure.md \
  after-closed-fence.md \
  after-closed-list-fence.md \
  ordinary-list-punctuation.md \
  numeric-merge.md \
  fenced-token.md \
  question-mark.md; do
  printf '%s\n' '# Existing Markdown fixture' \
    >"$WORK/wording-reviewed-repo/skills/code-review/references/$target"
done
mkdir -p "$WORK/repo/skills/code-review/references"
printf '%s\n' '# Reviewed Code Review' >"$WORK/repo/skills/code-review/SKILL.md"
for target in \
  punctuation.md \
  'café file.md' \
  typo.md \
  normative.md \
  zero-width.md \
  bidi-control.md \
  emoji-symbol.md \
  currency-symbol.md \
  decomposed-boundary.md \
  zwj-boundary.md; do
  printf '%s\n' '# Existing Markdown fixture' \
    >"$WORK/repo/skills/code-review/references/$target"
done
mkdir -p "$WORK/wording-missing-package-repo"
mkdir -p "$WORK/wording-repo-only/skills/repo-only/references"
printf '%s\n' '# Repo Only' \
  >"$WORK/wording-repo-only/skills/repo-only/SKILL.md"
printf '%s\n' '# Existing Markdown fixture' \
  >"$WORK/wording-repo-only/skills/repo-only/references/punctuation.md"
mkdir -p "$WORK/wording-linked-package-repo/skills"
ln -s "$WORK/wording-reviewed-repo/skills/code-review" \
  "$WORK/wording-linked-package-repo/skills/code-review"
mkdir -p "$WORK/wording-hardlinked-package-repo/skills/code-review"
printf '%s\n' '# Hardlinked Code Review' \
  >"$WORK/wording-hardlinked-package-repo/skills/code-review/SKILL.md"
ln "$WORK/wording-hardlinked-package-repo/skills/code-review/SKILL.md" \
  "$WORK/wording-hardlinked-package-repo/skills/code-review/SKILL.alias"
mkdir -p "$WORK/wording-nonregular-package-repo/skills/code-review/SKILL.md"
mkdir -p "$WORK/wording-oversized-package-repo/skills/code-review"
python3 - "$WORK/wording-oversized-package-repo/skills/code-review/SKILL.md" <<'PY'
import os
from pathlib import Path
import sys

path = Path(sys.argv[1])
path.touch()
os.truncate(path, 1_048_577)
PY
for unsafe_target in missing linked hardlinked nonregular oversized; do
  mkdir -p \
    "$WORK/wording-$unsafe_target-target-repo/skills/code-review/references"
  printf '%s\n' '# Code Review' \
    >"$WORK/wording-$unsafe_target-target-repo/skills/code-review/SKILL.md"
done
ln -s "$WORK/repo/skills/code-review/references/punctuation.md" \
  "$WORK/wording-linked-target-repo/skills/code-review/references/punctuation.md"
printf '%s\n' '# Hardlinked Markdown fixture' \
  >"$WORK/wording-hardlinked-target-repo/skills/code-review/references/punctuation.md"
ln "$WORK/wording-hardlinked-target-repo/skills/code-review/references/punctuation.md" \
  "$WORK/wording-hardlinked-target-repo/skills/code-review/references/punctuation.alias"
mkdir \
  "$WORK/wording-nonregular-target-repo/skills/code-review/references/punctuation.md"
python3 - "$WORK/wording-oversized-target-repo/skills/code-review/references/punctuation.md" <<'PY'
import os
from pathlib import Path
import sys

path = Path(sys.argv[1])
path.touch()
os.truncate(path, 1_048_577)
PY
cat >"$WORK/wording-punctuation.patch" <<'DIFF'
diff --git a/skills/code-review/references/punctuation.md b/skills/code-review/references/punctuation.md
index 1111111..2222222 100644
--- a/skills/code-review/references/punctuation.md
+++ b/skills/code-review/references/punctuation.md
@@ -1 +1 @@
-Review remains exact.
+Review remains exact!
DIFF
cat >"$WORK/repo-only-wording.patch" <<'DIFF'
diff --git a/skills/repo-only/references/punctuation.md b/skills/repo-only/references/punctuation.md
index 1111111..2222222 100644
--- a/skills/repo-only/references/punctuation.md
+++ b/skills/repo-only/references/punctuation.md
@@ -1 +1 @@
-Review remains exact.
+Review remains exact!
DIFF
cat >"$WORK/fenced-backtick-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/fenced-backtick.md b/skills/code-review/references/fenced-backtick.md
index 1111111..2222222 100644
--- a/skills/code-review/references/fenced-backtick.md
+++ b/skills/code-review/references/fenced-backtick.md
@@ -1,3 +1,3 @@
 ```bash
-command;;
+command;
 ```
DIFF
cat >"$WORK/fenced-tilde-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/fenced-tilde.md b/skills/code-review/references/fenced-tilde.md
index 1111111..2222222 100644
--- a/skills/code-review/references/fenced-tilde.md
+++ b/skills/code-review/references/fenced-tilde.md
@@ -1,3 +1,3 @@
 ~~~sh
-command;;
+command;
 ~~~
DIFF
cat >"$WORK/after-closed-fence-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/after-closed-fence.md b/skills/code-review/references/after-closed-fence.md
index 1111111..2222222 100644
--- a/skills/code-review/references/after-closed-fence.md
+++ b/skills/code-review/references/after-closed-fence.md
@@ -1,4 +1,4 @@
 ```shell
 command stays unchanged
 ```
-Review remains exact.
+Review remains exact!
DIFF
cat >"$WORK/fenced-unclosed-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/fenced-unclosed.md b/skills/code-review/references/fenced-unclosed.md
index 1111111..2222222 100644
--- a/skills/code-review/references/fenced-unclosed.md
+++ b/skills/code-review/references/fenced-unclosed.md
@@ -1,2 +1,2 @@
 ```bash
-command;;
+command;
DIFF
cat >"$WORK/fenced-list-bullet-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/fenced-list-bullet.md b/skills/code-review/references/fenced-list-bullet.md
index 1111111..2222222 100644
--- a/skills/code-review/references/fenced-list-bullet.md
+++ b/skills/code-review/references/fenced-list-bullet.md
@@ -1,3 +1,3 @@
 - ```bash
-  command;;
+  command;
   ```
DIFF
cat >"$WORK/fenced-list-ordered-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/fenced-list-ordered.md b/skills/code-review/references/fenced-list-ordered.md
index 1111111..2222222 100644
--- a/skills/code-review/references/fenced-list-ordered.md
+++ b/skills/code-review/references/fenced-list-ordered.md
@@ -1,3 +1,3 @@
 10. ~~~sh
-    command;;
+    command;
     ~~~
DIFF
python3 - "$WORK/fenced-list-indented-wording.patch" <<'PY'
from pathlib import Path
import sys

Path(sys.argv[1]).write_text(
    "diff --git a/skills/code-review/references/fenced-list-indented.md "
    "b/skills/code-review/references/fenced-list-indented.md\n"
    "index 1111111..2222222 100644\n"
    "--- a/skills/code-review/references/fenced-list-indented.md\n"
    "+++ b/skills/code-review/references/fenced-list-indented.md\n"
    "@@ -1,5 +1,5 @@\n"
    " - shell example\n"
    " \n"
    "     ```sh\n"
    "-    command;;\n"
    "+    command;\n"
    "     ```\n",
    encoding="utf-8",
)
PY
cat >"$WORK/indented-space-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/indented-space.md b/skills/code-review/references/indented-space.md
index 1111111..2222222 100644
--- a/skills/code-review/references/indented-space.md
+++ b/skills/code-review/references/indented-space.md
@@ -1 +1 @@
-    command;;
+    command;
DIFF
python3 - "$WORK/indented-tab-wording.patch" <<'PY'
from pathlib import Path
import sys

Path(sys.argv[1]).write_text(
    "diff --git a/skills/code-review/references/indented-tab.md "
    "b/skills/code-review/references/indented-tab.md\n"
    "index 1111111..2222222 100644\n"
    "--- a/skills/code-review/references/indented-tab.md\n"
    "+++ b/skills/code-review/references/indented-tab.md\n"
    "@@ -1 +1 @@\n"
    "-\tcommand;;\n"
    "+\tcommand;\n",
    encoding="utf-8",
)
PY
cat >"$WORK/indented-list-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/indented-list.md b/skills/code-review/references/indented-list.md
index 1111111..2222222 100644
--- a/skills/code-review/references/indented-list.md
+++ b/skills/code-review/references/indented-list.md
@@ -1,2 +1,2 @@
 - item
-      command;;
+      command;
DIFF
cat >"$WORK/html-pre-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/html-pre.md b/skills/code-review/references/html-pre.md
index 1111111..2222222 100644
--- a/skills/code-review/references/html-pre.md
+++ b/skills/code-review/references/html-pre.md
@@ -1,3 +1,3 @@
 <pre>
-command;;
+command;
 </pre>
DIFF
cat >"$WORK/html-code-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/html-code.md b/skills/code-review/references/html-code.md
index 1111111..2222222 100644
--- a/skills/code-review/references/html-code.md
+++ b/skills/code-review/references/html-code.md
@@ -1,3 +1,3 @@
 <code>
-command;;
+command;
 </code>
DIFF
cat >"$WORK/inline-code-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/inline-code.md b/skills/code-review/references/inline-code.md
index 1111111..2222222 100644
--- a/skills/code-review/references/inline-code.md
+++ b/skills/code-review/references/inline-code.md
@@ -1 +1 @@
-`command;;`
+`command;`
DIFF
cat >"$WORK/link-destination-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/link-destination.md b/skills/code-review/references/link-destination.md
index 1111111..2222222 100644
--- a/skills/code-review/references/link-destination.md
+++ b/skills/code-review/references/link-destination.md
@@ -1 +1 @@
-[docs](#)
+[docs](/)
DIFF
cat >"$WORK/heading-structure-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/heading-structure.md b/skills/code-review/references/heading-structure.md
index 1111111..2222222 100644
--- a/skills/code-review/references/heading-structure.md
+++ b/skills/code-review/references/heading-structure.md
@@ -1 +1 @@
-# Review remains exact.
+## Review remains exact.
DIFF
cat >"$WORK/list-structure-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/list-structure.md b/skills/code-review/references/list-structure.md
index 1111111..2222222 100644
--- a/skills/code-review/references/list-structure.md
+++ b/skills/code-review/references/list-structure.md
@@ -1 +1 @@
-- Review remains exact.
+* Review remains exact.
DIFF
cat >"$WORK/table-structure-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/table-structure.md b/skills/code-review/references/table-structure.md
index 1111111..2222222 100644
--- a/skills/code-review/references/table-structure.md
+++ b/skills/code-review/references/table-structure.md
@@ -1 +1 @@
-| Review remains exact |
+| Review remains exact: |
DIFF
cat >"$WORK/after-closed-list-fence-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/after-closed-list-fence.md b/skills/code-review/references/after-closed-list-fence.md
index 1111111..2222222 100644
--- a/skills/code-review/references/after-closed-list-fence.md
+++ b/skills/code-review/references/after-closed-list-fence.md
@@ -1,4 +1,4 @@
 - ```shell
   command stays unchanged
   ```
-Review remains exact.
+Review remains exact!
DIFF
cat >"$WORK/ordinary-list-punctuation-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/ordinary-list-punctuation.md b/skills/code-review/references/ordinary-list-punctuation.md
index 1111111..2222222 100644
--- a/skills/code-review/references/ordinary-list-punctuation.md
+++ b/skills/code-review/references/ordinary-list-punctuation.md
@@ -1 +1 @@
-- Review remains exact.
+- Review remains exact!
DIFF
cat >"$WORK/numeric-merge-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/numeric-merge.md b/skills/code-review/references/numeric-merge.md
index 1111111..2222222 100644
--- a/skills/code-review/references/numeric-merge.md
+++ b/skills/code-review/references/numeric-merge.md
@@ -1 +1 @@
-Retries wait 5.5 seconds in total.
+Retries wait 55 seconds in total.
DIFF
cat >"$WORK/question-mark-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/question-mark.md b/skills/code-review/references/question-mark.md
index 1111111..2222222 100644
--- a/skills/code-review/references/question-mark.md
+++ b/skills/code-review/references/question-mark.md
@@ -1 +1 @@
-Agents must reject unsafe input.
+Agents must reject unsafe input?
DIFF
cat >"$WORK/fenced-token-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/fenced-token.md b/skills/code-review/references/fenced-token.md
index 1111111..2222222 100644
--- a/skills/code-review/references/fenced-token.md
+++ b/skills/code-review/references/fenced-token.md
@@ -1,3 +1,3 @@
 ```shell
-This teh command stays quoted.
+This the command stays quoted.
 ```
DIFF
cat >"$WORK/wording-token.patch" <<'DIFF'
diff --git a/skills/code-review/references/typo.md b/skills/code-review/references/typo.md
index 1111111..2222222 100644
--- a/skills/code-review/references/typo.md
+++ b/skills/code-review/references/typo.md
@@ -1 +1 @@
-This teh rule stays otherwise byte-identical.
+This the rule stays otherwise byte-identical.
DIFF
cat >"$WORK/wording-normative-token.patch" <<'DIFF'
diff --git a/skills/code-review/references/normative.md b/skills/code-review/references/normative.md
index 1111111..2222222 100644
--- a/skills/code-review/references/normative.md
+++ b/skills/code-review/references/normative.md
@@ -1 +1 @@
-Agents must reject unsafe input.
+Agents may reject unsafe input.
DIFF
cat >"$WORK/quoted-unicode-wording.patch" <<'DIFF'
diff --git "a/skills/code-review/references/café file.md" "b/skills/code-review/references/café file.md"
index 1111111..2222222 100644
--- "a/skills/code-review/references/café file.md"
+++ "b/skills/code-review/references/café file.md"
@@ -1 +1 @@
-Review remains exact.
+Review remains exact!
DIFF
cat >"$WORK/non-wording-punctuation.patch" <<'DIFF'
diff --git a/skills/demo/scripts/runtime.py b/skills/demo/scripts/runtime.py
index 1111111..2222222 100644
--- a/skills/demo/scripts/runtime.py
+++ b/skills/demo/scripts/runtime.py
@@ -1 +1 @@
-.
+!
DIFF
cat >"$WORK/multi-skill-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/one.md b/skills/code-review/references/one.md
index 1111111..2222222 100644
--- a/skills/code-review/references/one.md
+++ b/skills/code-review/references/one.md
@@ -1 +1,2 @@
 First package.
+***
diff --git a/skills/testing-strategy/references/two.md b/skills/testing-strategy/references/two.md
index 1111111..2222222 100644
--- a/skills/testing-strategy/references/two.md
+++ b/skills/testing-strategy/references/two.md
@@ -1 +1,2 @@
 Second package.
+***
DIFF
cat >"$WORK/truncated-context-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/deep.md b/skills/code-review/references/deep.md
index 1111111..2222222 100644
--- a/skills/code-review/references/deep.md
+++ b/skills/code-review/references/deep.md
@@ -8 +8 @@
-This teh rule is below omitted context.
+This the rule is below omitted context.
DIFF
cat >"$WORK/symlink-mode-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/link.md b/skills/code-review/references/link.md
index 1111111..2222222 120000
--- a/skills/code-review/references/link.md
+++ b/skills/code-review/references/link.md
@@ -1 +1 @@
-targets/teh
+targets/the
DIFF
cat >"$WORK/frontmatter-shift-insert-wording.patch" <<'DIFF'
diff --git a/skills/code-review/SKILL.md b/skills/code-review/SKILL.md
index 1111111..2222222 100644
--- a/skills/code-review/SKILL.md
+++ b/skills/code-review/SKILL.md
@@ -1,3 +1,4 @@
+#
 ---
 description: Canonical routing metadata.
 ---
DIFF
cat >"$WORK/frontmatter-shift-delete-wording.patch" <<'DIFF'
diff --git a/skills/code-review/SKILL.md b/skills/code-review/SKILL.md
index 1111111..2222222 100644
--- a/skills/code-review/SKILL.md
+++ b/skills/code-review/SKILL.md
@@ -1,4 +1,3 @@
-#
 ---
 description: Canonical routing metadata.
 ---
DIFF
cat >"$WORK/no-final-newline-wording.patch" <<'DIFF'
diff --git a/skills/code-review/references/no-newline.md b/skills/code-review/references/no-newline.md
index 1111111..2222222 100644
--- a/skills/code-review/references/no-newline.md
+++ b/skills/code-review/references/no-newline.md
@@ -1 +1 @@
-This teh token has no final newline.
\ No newline at end of file
+This the token has no final newline.
\ No newline at end of file
DIFF
cat >"$WORK/invalid-octal-wording.patch" <<'DIFF'
diff --git "a/skills/code-review/references/bad\777.md" "b/skills/code-review/references/bad\777.md"
index 1111111..2222222 100644
--- "a/skills/code-review/references/bad\777.md"
+++ "b/skills/code-review/references/bad\777.md"
@@ -1 +1,2 @@
 Plain context.
+***
DIFF
python3 - "$WORK/huge-hunk-number-wording.patch" <<'PY'
from pathlib import Path
import sys

Path(sys.argv[1]).write_text(
    "diff --git a/skills/code-review/references/huge.md b/skills/code-review/references/huge.md\n"
    "index 1111111..2222222 100644\n"
    "--- a/skills/code-review/references/huge.md\n"
    "+++ b/skills/code-review/references/huge.md\n"
    f"@@ -{'9' * 5001} +1 @@\n"
    "-*\n"
    "+!\n",
    encoding="utf-8",
)
PY
python3 - "$WORK" <<'PY'
from pathlib import Path
import sys

root = Path(sys.argv[1])
for slug, value in (
    ("zero-width", "\u200b"),
    ("bidi-control", "\u202e"),
    ("emoji-symbol", "\U0001f6a8"),
    ("currency-symbol", "$$"),
):
    (root / f"{slug}-wording.patch").write_text(
        f"diff --git a/skills/code-review/references/{slug}.md b/skills/code-review/references/{slug}.md\n"
        "index 1111111..2222222 100644\n"
        f"--- a/skills/code-review/references/{slug}.md\n"
        f"+++ b/skills/code-review/references/{slug}.md\n"
        "@@ -1 +1,2 @@\n"
        " Plain context.\n"
        f"+{value}\n",
        encoding="utf-8",
    )
PY
python3 - "$WORK" <<'PY'
from pathlib import Path
import sys

root = Path(sys.argv[1])
for slug, old_line, new_line in (
    (
        "decomposed-boundary",
        "Context cafe\u0301 token.",
        "Context coffee\u0301 token.",
    ),
    (
        "zwj-boundary",
        "Context admin\u200distrator token.",
        "Context root\u200distrator token.",
    ),
):
    (root / f"{slug}-wording.patch").write_text(
        f"diff --git a/skills/code-review/references/{slug}.md b/skills/code-review/references/{slug}.md\n"
        "index 1111111..2222222 100644\n"
        f"--- a/skills/code-review/references/{slug}.md\n"
        f"+++ b/skills/code-review/references/{slug}.md\n"
        "@@ -1 +1 @@\n"
        f"-{old_line}\n"
        f"+{new_line}\n",
        encoding="utf-8",
    )
PY

init_git_from_template "$WORK/wording-base-repo"
mkdir -p "$WORK/wording-base-repo/skills/code-review/references"
printf '%s\n' '# Code Review' \
  >"$WORK/wording-base-repo/skills/code-review/SKILL.md"
cat >"$WORK/wording-base-repo/skills/code-review/references/long.md" <<'MARKDOWN'
---
title: Bounded example
---
# Review contract

Context line one.
Context line two.
Context line three.
This teh token is below frontmatter and ordinary context.
Context line four.
MARKDOWN
git -C "$WORK/wording-base-repo" add skills/code-review
git -C "$WORK/wording-base-repo" commit -q -m base
cat >"$WORK/wording-base-repo/skills/code-review/references/long.md" <<'MARKDOWN'
---
title: Bounded example
---
# Review contract

Context line one.
Context line two.
Context line three.
This the token is below frontmatter and ordinary context.
Context line four.
MARKDOWN
git -C "$WORK/wording-base-repo" diff --no-color --no-ext-diff --no-textconv \
  --unified=1000000 HEAD >"$WORK/wording-base.patch"

write_wording_proof_batch() { # stdin lines: <packet>|<proof>|<kind>[|<old>|<new>|<count>]
  python3 -c '
import hashlib
import json
from pathlib import Path
import sys

work = Path(sys.argv[1])
written = 0
for raw in sys.stdin:
    line = raw.strip()
    if not line:
        continue
    parts = line.split("|")
    packet_name, proof_name, kind = parts[0], parts[1], parts[2]
    packet = (work / packet_name).read_bytes()
    candidate_sha = hashlib.sha256(packet).hexdigest()
    if kind == "markdown-punctuation-only":
        check = {"kind": kind}
    elif kind == "markdown-token-replacement":
        old, new, count_text = parts[3], parts[4], parts[5]
        check = {
            "kind": kind,
            "old_token": old,
            "new_token": new,
            "expected_count": int(count_text),
        }
    else:
        raise AssertionError(kind)
    proof = {
        "schema_version": 1,
        "candidate_sha256": candidate_sha,
        "check": check,
    }
    (work / proof_name).write_text(
        json.dumps(proof, sort_keys=True, separators=(",", ":")), encoding="utf-8"
    )
    written += 1
assert written > 0, "write_wording_proof_batch received no proof specs"
' "$WORK"
}

write_wording_proof_batch <<'PROOF_SPECS'
wording-punctuation.patch|wording-punctuation-proof.json|markdown-punctuation-only
repo-only-wording.patch|repo-only-wording-proof.json|markdown-punctuation-only
fenced-backtick-wording.patch|fenced-backtick-wording-proof.json|markdown-punctuation-only
fenced-tilde-wording.patch|fenced-tilde-wording-proof.json|markdown-punctuation-only
fenced-unclosed-wording.patch|fenced-unclosed-wording-proof.json|markdown-punctuation-only
fenced-list-bullet-wording.patch|fenced-list-bullet-wording-proof.json|markdown-punctuation-only
fenced-list-ordered-wording.patch|fenced-list-ordered-wording-proof.json|markdown-punctuation-only
fenced-list-indented-wording.patch|fenced-list-indented-wording-proof.json|markdown-punctuation-only
indented-space-wording.patch|indented-space-wording-proof.json|markdown-punctuation-only
indented-tab-wording.patch|indented-tab-wording-proof.json|markdown-punctuation-only
indented-list-wording.patch|indented-list-wording-proof.json|markdown-punctuation-only
html-pre-wording.patch|html-pre-wording-proof.json|markdown-punctuation-only
html-code-wording.patch|html-code-wording-proof.json|markdown-punctuation-only
inline-code-wording.patch|inline-code-wording-proof.json|markdown-punctuation-only
link-destination-wording.patch|link-destination-wording-proof.json|markdown-punctuation-only
heading-structure-wording.patch|heading-structure-wording-proof.json|markdown-punctuation-only
list-structure-wording.patch|list-structure-wording-proof.json|markdown-punctuation-only
table-structure-wording.patch|table-structure-wording-proof.json|markdown-punctuation-only
ordinary-list-punctuation-wording.patch|ordinary-list-punctuation-wording-proof.json|markdown-punctuation-only
numeric-merge-wording.patch|numeric-merge-wording-proof.json|markdown-punctuation-only
question-mark-wording.patch|question-mark-wording-proof.json|markdown-punctuation-only
fenced-token-wording.patch|fenced-token-wording-proof.json|markdown-token-replacement|teh|the|1
after-closed-fence-wording.patch|after-closed-fence-wording-proof.json|markdown-punctuation-only
after-closed-list-fence-wording.patch|after-closed-list-fence-wording-proof.json|markdown-punctuation-only
wording-token.patch|wording-token-proof.json|markdown-token-replacement|teh|the|1
wording-normative-token.patch|wording-normative-token-proof.json|markdown-token-replacement|must|may|1
quoted-unicode-wording.patch|quoted-unicode-wording-proof.json|markdown-punctuation-only
non-wording-punctuation.patch|non-wording-proof.json|markdown-punctuation-only
multi-skill-wording.patch|multi-skill-wording-proof.json|markdown-punctuation-only
truncated-context-wording.patch|truncated-context-wording-proof.json|markdown-token-replacement|teh|the|1
symlink-mode-wording.patch|symlink-mode-wording-proof.json|markdown-token-replacement|teh|the|1
frontmatter-shift-insert-wording.patch|frontmatter-shift-insert-wording-proof.json|markdown-punctuation-only
frontmatter-shift-delete-wording.patch|frontmatter-shift-delete-wording-proof.json|markdown-punctuation-only
no-final-newline-wording.patch|no-final-newline-wording-proof.json|markdown-token-replacement|teh|the|1
invalid-octal-wording.patch|invalid-octal-wording-proof.json|markdown-punctuation-only
huge-hunk-number-wording.patch|huge-hunk-number-wording-proof.json|markdown-punctuation-only
zero-width-wording.patch|zero-width-wording-proof.json|markdown-punctuation-only
bidi-control-wording.patch|bidi-control-wording-proof.json|markdown-punctuation-only
emoji-symbol-wording.patch|emoji-symbol-wording-proof.json|markdown-punctuation-only
currency-symbol-wording.patch|currency-symbol-wording-proof.json|markdown-punctuation-only
decomposed-boundary-wording.patch|decomposed-boundary-wording-proof.json|markdown-token-replacement|cafe|coffee|1
zwj-boundary-wording.patch|zwj-boundary-wording-proof.json|markdown-token-replacement|admin|root|1
wording-base.patch|wording-base-proof.json|markdown-token-replacement|teh|the|1
PROOF_SPECS

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage release --challenge-budget 0 \
  --cwd "$WORK/wording-missing-package-repo" \
  --diff-file "$WORK/wording-punctuation.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --wording-only-proof-file "$WORK/wording-punctuation-proof.json")"; rc=$?
check "wording proof cannot borrow a missing candidate package from the controller tree" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=wording_only_proof_invalid'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage release --challenge-budget 0 \
  --cwd "$WORK/wording-repo-only" \
  --diff-file "$WORK/repo-only-wording.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --wording-only-proof-file "$WORK/repo-only-wording-proof.json")"; rc=$?
check "wording proof accepts a candidate-only package absent from the controller tree" \
  '[ "$rc" = 0 ] && json_fields "$out" wording_only_scope.status=passed wording_only_scope.changed_files.0=skills/repo-only/references/punctuation.md'

for unsafe_package in linked hardlinked nonregular oversized; do
  reset_case passed unavailable unavailable
  out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
    --mode review --stage release --challenge-budget 0 \
    --cwd "$WORK/wording-$unsafe_package-package-repo" \
    --diff-file "$WORK/wording-punctuation.patch" \
    --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
    --wording-only-proof-file "$WORK/wording-punctuation-proof.json")"; rc=$?
  check "wording proof rejects a $unsafe_package candidate package entrypoint" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=wording_only_proof_invalid'
done

for unsafe_target in missing linked hardlinked nonregular oversized; do
  reset_case passed unavailable unavailable
  out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
    --mode review --stage release --challenge-budget 0 \
    --cwd "$WORK/wording-$unsafe_target-target-repo" \
    --diff-file "$WORK/wording-punctuation.patch" \
    --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
    --wording-only-proof-file "$WORK/wording-punctuation-proof.json")"; rc=$?
  check "wording proof rejects a $unsafe_target changed Markdown target" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=wording_only_proof_invalid'
done

for fenced_scope in \
  fenced-backtick \
  fenced-tilde \
  fenced-unclosed \
  fenced-list-bullet \
  fenced-list-ordered \
  fenced-list-indented; do
  reset_case passed unavailable unavailable
  out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
    --mode review --stage release --challenge-budget 0 \
    --cwd "$WORK/wording-reviewed-repo" \
    --diff-file "$WORK/$fenced_scope-wording.patch" \
    --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
    --wording-only-proof-file "$WORK/$fenced_scope-wording-proof.json")"; rc=$?
  check "$fenced_scope cannot use the punctuation-only release waiver" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=wording_only_proof_invalid'
done

for rejected_punctuation_scope in \
  indented-space \
  indented-tab \
  indented-list \
  html-pre \
  html-code \
  inline-code \
  link-destination \
  heading-structure \
  list-structure \
  table-structure \
  ordinary-list-punctuation \
  numeric-merge \
  question-mark; do
  reset_case passed unavailable unavailable
  out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
    --mode review --stage release --challenge-budget 0 \
    --cwd "$WORK/wording-reviewed-repo" \
    --diff-file "$WORK/$rejected_punctuation_scope-wording.patch" \
    --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
    --wording-only-proof-file "$WORK/$rejected_punctuation_scope-wording-proof.json")"; rc=$?
  check "$rejected_punctuation_scope cannot use the punctuation-only release waiver" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=wording_only_proof_invalid'
done

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage release --challenge-budget 0 \
  --cwd "$WORK/wording-reviewed-repo" \
  --diff-file "$WORK/fenced-token-wording.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --wording-only-proof-file "$WORK/fenced-token-wording-proof.json")"; rc=$?
check "token replacement inside a code container cannot use the wording-only scope" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=wording_only_proof_invalid'

# An in-tree .gitattributes `-diff` entry must not collapse a changed file to a
# binary marker: the frozen packet has to carry the exact changed lines.
init_git_from_template "$WORK/attr-diff-repo"
printf 'notes.md -diff\n' >"$WORK/attr-diff-repo/.gitattributes"
printf 'stable baseline line\n' >"$WORK/attr-diff-repo/notes.md"
git -C "$WORK/attr-diff-repo" add .gitattributes notes.md
git -C "$WORK/attr-diff-repo" commit -q -m 'baseline'
printf 'stable baseline line\nhidden shared-gate rule change\n' >"$WORK/attr-diff-repo/notes.md"
reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage build --challenge-budget 0 \
  --cwd "$WORK/attr-diff-repo" --base HEAD \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json")"; rc=$?
check "a -diff attribute cannot hide changed lines from the frozen packet" \
  '[ "$rc" = 0 ] && grep -q "hidden shared-gate rule change" "$WORK/state/claude_packet" && ! grep -q "Binary files" "$WORK/state/claude_packet"'


for eligible_scope in \
  after-closed-fence \
  after-closed-list-fence; do
  reset_case passed unavailable unavailable
  out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
    --mode review --stage release --challenge-budget 0 \
    --cwd "$WORK/wording-reviewed-repo" \
    --diff-file "$WORK/$eligible_scope-wording.patch" \
    --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
    --wording-only-proof-file "$WORK/$eligible_scope-wording-proof.json")"; rc=$?
  check "$eligible_scope remains eligible for punctuation-only proof" \
    '[ "$rc" = 0 ] && json_fields "$out" wording_only_scope.status=passed wording_only_scope.check_kind=markdown-punctuation-only'
done

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage release --challenge-budget 0 \
  --cwd "$WORK/repo" --diff-file "$WORK/wording-punctuation.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --wording-only-proof-file "$WORK/wording-punctuation-proof.json")"; rc=$?
punctuation_proof_hash="$(shasum -a 256 "$WORK/wording-punctuation-proof.json" | awk '{print $1}')"
check "release wording-only punctuation scope can take one proof-bound review" \
  '[ "$rc" = 0 ] && json_fields "$out" challenge_budget=0 review_chain_tracked=false wording_only_scope.status=passed wording_only_scope.check_kind=markdown-punctuation-only wording_only_proof_sha256="$punctuation_proof_hash" reviewed_concerns.8=wording_only_boundary'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage build --challenge-budget 0 \
  --cwd "$WORK/repo" --diff-file "$WORK/wording-punctuation.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --wording-only-proof-file "$WORK/wording-punctuation-proof.json")"; rc=$?
check "build wording-only review records the same controller-bound proof" \
  '[ "$rc" = 0 ] && json_fields "$out" review_depth=build challenge_budget=0 wording_only_scope.check_kind=markdown-punctuation-only reviewed_concerns.6=wording_only_boundary'
printf '%s\n' "$out" >"$WORK/wording-punctuation-review.json"
reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode complete --stage build --challenge-budget 0 \
  --cwd "$WORK/repo" --diff-file "$WORK/wording-punctuation.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --completion-review-result-file "$WORK/wording-punctuation-review.json")"; rc=$?
check "a wording-only single review cannot become a complete checkpoint" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=completion_checkpoint_invalid'

python3 - "$WORK/wording-punctuation-review.json" "$WORK/wording-punctuation-review-without-proof-keys.json" <<'PY'
import json
import sys
from pathlib import Path

source, target = map(Path, sys.argv[1:])
payload = json.loads(source.read_text(encoding="utf-8"))
payload.pop("wording_only_proof_sha256")
payload.pop("wording_only_scope")
target.write_text(json.dumps(payload), encoding="utf-8")
PY
reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode complete --stage build --challenge-budget 0 \
  --cwd "$WORK/repo" --diff-file "$WORK/wording-punctuation.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --completion-review-result-file "$WORK/wording-punctuation-review-without-proof-keys.json")"; rc=$?
check "a receipt cannot hide wording-only proof by dropping controller-owned keys" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=completion_checkpoint_invalid'

python3 - "$WORK/wording-punctuation-review.json" "$WORK/wording-punctuation-review-with-null-proof.json" <<'PY'
import json
import sys
from pathlib import Path

source, target = map(Path, sys.argv[1:])
payload = json.loads(source.read_text(encoding="utf-8"))
payload["wording_only_proof_sha256"] = None
payload["wording_only_scope"] = None
target.write_text(json.dumps(payload), encoding="utf-8")
PY
reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode complete --stage build --challenge-budget 0 \
  --cwd "$WORK/repo" --diff-file "$WORK/wording-punctuation.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --completion-review-result-file "$WORK/wording-punctuation-review-with-null-proof.json")"; rc=$?
check "a receipt cannot hide wording-only proof by replacing it with null" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=completion_checkpoint_invalid'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage build --challenge-budget 0 \
  --cwd "$WORK/repo" --diff-file "$WORK/quoted-unicode-wording.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --wording-only-proof-file "$WORK/quoted-unicode-wording-proof.json")"; rc=$?
check "wording proof binds Git-quoted literal Unicode and space paths" \
  '[ "$rc" = 0 ] && json_fields "$out" wording_only_scope.changed_files.0="skills/code-review/references/café file.md"'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage build --challenge-budget 1 \
  --cwd "$WORK/repo" --diff-file "$WORK/wording-punctuation.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --wording-only-proof-file "$WORK/wording-punctuation-proof.json")"; rc=$?
check "wording-only proof cannot open positive autonomous review capacity" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=wording_only_proof_invalid'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage build --challenge-budget 0 \
  --cwd "$WORK/repo" --diff-file "$WORK/wording-token.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --wording-only-proof-file "$WORK/wording-token-proof.json")"; rc=$?
check "build exact typo replacement can take one proof-bound review" \
  '[ "$rc" = 0 ] && json_fields "$out" review_depth=build challenge_budget=0 wording_only_scope.check_kind=markdown-token-replacement wording_only_scope.old_token=teh wording_only_scope.new_token=the wording_only_scope.expected_count=1 wording_only_scope.replacement_count=1 reviewed_concerns.6=wording_only_boundary'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage release --challenge-budget 0 \
  --cwd "$WORK/repo" --diff-file "$WORK/wording-normative-token.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --wording-only-proof-file "$WORK/wording-normative-token-proof.json")"; rc=$?
check "release token replacement cannot waive its required challenge" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=wording_only_proof_invalid'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage explore --risk-tag shared-gate --challenge-budget 0 \
  --cwd "$WORK/repo" --diff-file "$WORK/wording-normative-token.patch" \
  --implementer-family openai --review-plan-file "$WORK/high-risk-plan.json" \
  --wording-only-proof-file "$WORK/wording-normative-token-proof.json")"; rc=$?
check "high-risk token replacement cannot waive its required challenge" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=wording_only_proof_invalid'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage build --challenge-budget 0 \
  --cwd "$WORK/wording-base-repo" --base HEAD \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --wording-only-proof-file "$WORK/wording-base-proof.json")"; rc=$?
check "base-mode build wording proof freezes full context from line one" \
  '[ "$rc" = 0 ] && json_fields "$out" review_depth=build wording_only_scope.check_kind=markdown-token-replacement wording_only_scope.replacement_count=1 reviewed_concerns.6=wording_only_boundary'

for rejected_scope in multi-skill-wording truncated-context-wording symlink-mode-wording frontmatter-shift-insert-wording frontmatter-shift-delete-wording no-final-newline-wording invalid-octal-wording huge-hunk-number-wording zero-width-wording bidi-control-wording emoji-symbol-wording currency-symbol-wording decomposed-boundary-wording zwj-boundary-wording; do
  reset_case passed unavailable unavailable
  packet="$WORK/$rejected_scope.patch"
  proof="$WORK/$rejected_scope-proof.json"
  out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
    --mode review --stage release --challenge-budget 0 \
    --cwd "$WORK/repo" --diff-file "$packet" \
    --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
    --wording-only-proof-file "$proof")"; rc=$?
  check "$rejected_scope cannot waive the release challenge" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=wording_only_proof_invalid'
done

reset_case missing_wording_boundary unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage release --challenge-budget 0 \
  --cwd "$WORK/repo" --diff-file "$WORK/wording-punctuation.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --wording-only-proof-file "$WORK/wording-punctuation-proof.json")"; rc=$?
check "wording-only proof still requires independent semantic-boundary review" \
  '[ "$rc" = 2 ] && json_fields "$out" status=inconclusive reason_code=invalid_model_output'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage release --challenge-budget 0 \
  --cwd "$WORK/repo" --diff-file "$WORK/wording-punctuation.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --review-chain-id wording-chain --autonomous-review-index 1 \
  --wording-only-proof-file "$WORK/wording-punctuation-proof.json")"; rc=$?
check "wording-only single review cannot open a tracked review chain" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=wording_only_proof_invalid'

python3 - "$WORK/wording-punctuation-proof.json" \
  "$WORK/stale-wording-proof.json" "$WORK/extra-result-wording-proof.json" \
  "$WORK/noninteger-schema-wording-proof.json" \
  "$WORK/extra-check-wording-proof.json" \
  "$WORK/duplicate-top-wording-proof.json" \
  "$WORK/duplicate-check-wording-proof.json" <<'PY'
import json
from pathlib import Path
import sys

source = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
stale = json.loads(json.dumps(source))
stale["candidate_sha256"] = "0" * 64
Path(sys.argv[2]).write_text(json.dumps(stale), encoding="utf-8")
extra_result = json.loads(json.dumps(source))
extra_result["scope_result"] = {"status": "passed"}
Path(sys.argv[3]).write_text(json.dumps(extra_result), encoding="utf-8")
noninteger = json.loads(json.dumps(source))
noninteger["schema_version"] = 1.0
Path(sys.argv[4]).write_text(json.dumps(noninteger), encoding="utf-8")
extra_check = json.loads(json.dumps(source))
extra_check["check"]["result"] = "passed"
Path(sys.argv[5]).write_text(json.dumps(extra_check), encoding="utf-8")
source_text = json.dumps(source, sort_keys=True, separators=(",", ":"))
candidate_field = (
    '"candidate_sha256":' + json.dumps(source["candidate_sha256"])
)
Path(sys.argv[6]).write_text(
    source_text.replace(candidate_field, candidate_field + "," + candidate_field, 1),
    encoding="utf-8",
)
kind_field = '"kind":"markdown-punctuation-only"'
Path(sys.argv[7]).write_text(
    source_text.replace(kind_field, kind_field + "," + kind_field, 1),
    encoding="utf-8",
)
PY

for invalid_proof in stale-wording-proof extra-result-wording-proof noninteger-schema-wording-proof extra-check-wording-proof duplicate-top-wording-proof duplicate-check-wording-proof non-wording-proof; do
  reset_case passed unavailable unavailable
  packet="$WORK/wording-punctuation.patch"
  [ "$invalid_proof" != non-wording-proof ] || packet="$WORK/non-wording-punctuation.patch"
  out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
    --mode review --stage release --challenge-budget 0 \
    --cwd "$WORK/repo" --diff-file "$packet" \
    --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
    --wording-only-proof-file "$WORK/$invalid_proof.json")"; rc=$?
  check "$invalid_proof cannot waive release challenge" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=wording_only_proof_invalid'
done

python3 - "$WORK/wording-token-proof.json" "$WORK/surrogate-token-wording-proof.json" <<'PY'
import json
from pathlib import Path
import sys

proof = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
proof["check"]["old_token"] = "\ud800"
Path(sys.argv[2]).write_text(json.dumps(proof), encoding="utf-8")
PY
reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage release --challenge-budget 0 \
  --cwd "$WORK/repo" --diff-file "$WORK/wording-token.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --wording-only-proof-file "$WORK/surrogate-token-wording-proof.json" 2>/dev/null)"; rc=$?
check "a non-UTF-8 token proof fails as a structured gate result" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=wording_only_proof_invalid'

ln -s "$WORK/wording-punctuation-proof.json" "$WORK/linked-wording-proof.json"
reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage release --challenge-budget 0 \
  --cwd "$WORK/repo" --diff-file "$WORK/wording-punctuation.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --wording-only-proof-file "$WORK/linked-wording-proof.json")"; rc=$?
check "a linked wording-only proof cannot waive release challenge" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=wording_only_proof_invalid'
unlink "$WORK/linked-wording-proof.json"

python3 - "$WORK/oversized-wording-proof.json" <<'PY'
import os
from pathlib import Path
import sys

path = Path(sys.argv[1])
path.touch()
os.truncate(path, 16_001)
PY
reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --stage release --challenge-budget 0 \
  --cwd "$WORK/repo" --diff-file "$WORK/wording-punctuation.patch" \
  --implementer-family openai --review-plan-file "$WORK/review-plan.json" \
  --wording-only-proof-file "$WORK/oversized-wording-proof.json")"; rc=$?
check "an oversized wording-only proof cannot waive release challenge" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=wording_only_proof_invalid'

reset_case passed unavailable unavailable
out="$(run_gate --stage release --challenge-budget 0)"; rc=$?
check "release review without wording-only proof cannot waive its first challenge" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input next_action=stop_reviewer_lane'

reset_case passed unavailable unavailable
out="$(run_gate --stage explore --risk-tag shared-gate --review-plan-file "$WORK/high-risk-plan.json" --challenge-budget 0)"; rc=$?
check "high-risk depth without wording-only proof cannot waive its first challenge" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input next_action=stop_reviewer_lane'

reset_case findings unavailable unavailable
chain_round_one="$(run_gate --challenge-budget 2 --review-chain-id long-task --autonomous-review-index 1)"; chain_round_one_rc=$?
printf '%s\n' "$chain_round_one" >"$WORK/chain-round-one.json"
printf 'diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-b\n+c\n' >"$WORK/diff.patch"
python3 - "$WORK/chain-round-one.json" \
  "$WORK/chain-round-one-forged-controller.json" \
  "$WORK/chain-round-one-forged-skills.json" \
  "$WORK/chain-round-one-forged-skills-hash.json" <<'PY'
import json
from pathlib import Path
import sys

source = json.loads(Path(sys.argv[1]).read_text())
mutations = (
    ("review_controller_sha256", "0" * 64),
    ("selected_skills", ["testing-strategy"]),
    ("selected_skills_sha256", "0" * 64),
)
for target, (field, value) in zip(sys.argv[2:], mutations):
    result = json.loads(json.dumps(source))
    result[field] = value
    Path(target).write_text(json.dumps(result, separators=(",", ":")))
PY
for forged_case in controller skills skills-hash; do
  reset_case passed unavailable unavailable
  forged_file="$WORK/chain-round-one-forged-${forged_case}.json"
  out="$(run_challenge_gate --challenge-budget 2 --challenge-index 1 --focus "forged-${forged_case}" --review-chain-id long-task --autonomous-review-index 2 --prior-review-result-file "$forged_file")"; rc=$?
  check "a tracked round rejects forged prior ${forged_case} binding before provider execution" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid'
done
reset_case passed unavailable unavailable
chain_round_two="$(run_challenge_gate --challenge-budget 2 --challenge-index 1 --focus corrected-path --review-chain-id long-task --autonomous-review-index 2 --prior-review-result-file "$WORK/chain-round-one.json")"; chain_round_two_rc=$?
printf '%s\n' "$chain_round_two" >"$WORK/chain-round-two.json"
check "a finding-bearing older candidate remains consumed in the same Agent review chain" \
  '[ "$chain_round_one_rc" = 0 ] && [ "$chain_round_two_rc" = 0 ] && json_fields "$chain_round_two" review_chain_tracked=true review_chain_id=long-task autonomous_review_index=2 autonomous_reviews_remaining=1 prior_review_result_sha256.0='"$(shasum -a 256 "$WORK/chain-round-one.json" | awk '{print $1}')"' self_review_gate.satisfied_triggers.0=before_external_review self_review_gate.satisfied_triggers.1=material_candidate_change'

reset_case passed unavailable unavailable
out="$(run_completion_gate --challenge-budget 2 --completion-review-result-file "$WORK/chain-round-two.json")"; rc=$?
check "a clean tracked challenge may close before exhausting its maximum review budget" \
  '[ "$rc" = 0 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" mode=complete status=passed review_chain_tracked=true review_chain_id=long-task autonomous_review_budget=3 autonomous_review_index=2 autonomous_reviews_remaining=1 autonomous_review_allowed=false completion_gated=false'

python3 - "$WORK/chain-round-two.json" \
  "$WORK/chain-round-two-forged-controller.json" \
  "$WORK/chain-round-two-forged-skills.json" \
  "$WORK/chain-round-two-forged-skills-hash.json" \
  "$WORK/chain-round-two-forged-selection-source.json" <<'PY'
import json
from pathlib import Path
import sys

source = json.loads(Path(sys.argv[1]).read_text())
mutations = (
    ("review_controller_sha256", "0" * 64),
    ("selected_skills", ["testing-strategy"]),
    ("selected_skills_sha256", "0" * 64),
    ("owner_selection_source", "spoofed-source"),
)
for target, (field, value) in zip(sys.argv[2:], mutations):
    result = json.loads(json.dumps(source))
    result[field] = value
    Path(target).write_text(json.dumps(result, separators=(",", ":")))
PY
for forged_case in controller skills skills-hash selection-source; do
  reset_case passed unavailable unavailable
  out="$(run_completion_gate --challenge-budget 2 --completion-review-result-file "$WORK/chain-round-two-forged-${forged_case}.json")"; rc=$?
  check "the completion checkpoint rejects a forged ${forged_case} binding" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=completion_checkpoint_invalid completion_gated=true'
done

reset_case passed unavailable unavailable
out="$(run_completion_gate --review-plan-file "$WORK/changed-acceptance-plan.json" --challenge-budget 2 --completion-review-result-file "$WORK/chain-round-two.json")"; rc=$?
check "a tracked completion checkpoint rejects changed acceptance" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=completion_checkpoint_invalid completion_gated=true'

reset_case passed unavailable unavailable
out="$(run_challenge_gate --review-plan-file "$WORK/changed-review-plan.json" --challenge-budget 2 --challenge-index 1 --focus changed-scope --review-chain-id long-task --autonomous-review-index 2 --prior-review-result-file "$WORK/chain-round-one.json")"; rc=$?
check "tracked scope escalation requires deep self-review and a task reframe before another external review" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_scope_changed next_action=deep_self_review_and_request_task_reframe self_review_gate.required=true self_review_gate.required_triggers.0=risk_or_scope_escalation self_review_gate.blocks.0=external_review self_review_gate.allowed_next_actions.2=request_human_decision'

reset_case passed unavailable unavailable
passed_round_one="$(run_gate --challenge-budget 2 --review-chain-id passed-task --autonomous-review-index 1)"; passed_round_one_rc=$?
printf '%s\n' "$passed_round_one" >"$WORK/passed-round-one.json"
check "a passed first tracked round still owes its challenge before completion" \
  '[ "$passed_round_one_rc" = 0 ] && json_fields "$passed_round_one" status=passed autonomous_review_index=1 autonomous_reviews_remaining=2 autonomous_review_allowed=true next_action=run_challenge completion_gated=true'

# Control leg for the recurrence trigger: same shape, first findings round. Without it a
# probe that fires for an unrelated reason would read as the recurrence being detected.
reset_case findings unavailable unavailable
out="$(run_challenge_gate --challenge-budget 2 --challenge-index 1 --focus passed-prior-findings --review-chain-id passed-task --autonomous-review-index 2 --prior-review-result-file "$WORK/passed-round-one.json")"; rc=$?
check "findings after a clean prior round stay a first findings round" \
  '[ "$rc" = 0 ] && json_fields "$out" status=findings self_review_gate.required_triggers.0=findings_returned && ! grep -q recurring_findings_design_check <<<"$out"'

# Chain succession. A fix that touches the owner package moves selected_skills_sha256
# and ends the chain by design, so the post-fix candidate can never be challenged
# inside it. Succession opens ONE new chain whose first Agent round is a challenge,
# inheriting the ended chain's terminal receipt. The owner-binding move is the
# expected difference; every other binding must still hold, and a succession whose
# candidate did not actually move is a repeat round, not a succession.
succession_saved_diff="$(cat "$WORK/diff.patch")"
printf 'diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-pre\n+fix-pending\n' >"$WORK/diff.patch"
reset_case findings unavailable unavailable
succ_one="$(run_gate --challenge-budget 1 --review-chain-id succ-phase-one --autonomous-review-index 1)"; succ_one_rc=$?
printf '%s\n' "$succ_one" >"$WORK/succ-round-one.json"
reset_case findings unavailable unavailable
succ_two="$(run_challenge_gate --focus phase-one-surface --review-chain-id succ-phase-one --autonomous-review-index 2 --prior-review-result-file "$WORK/succ-round-one.json")"; succ_two_rc=$?
printf '%s\n' "$succ_two" >"$WORK/succ-round-two.json"
check "the succession fixture builds a terminal budget-one phase-one chain" \
  '[ "$succ_one_rc" = 0 ] && [ "$succ_two_rc" = 0 ] && json_fields "$succ_two" autonomous_review_index=2 autonomous_reviews_remaining=0'

# The fix batch lands: the candidate moves and the owner package hash moves with it.
printf 'diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-pre\n+fix-applied\n' >"$WORK/diff.patch"
python3 - "$WORK/succ-round-two.json" \
  "$WORK/succ-predecessor-owner-moved.json" \
  "$WORK/succ-predecessor-forged-controller.json" \
  "$WORK/succ-predecessor-foreign-scope.json" \
  "$WORK/succ-predecessor-forged-terminal.json" \
  "$WORK/succ-predecessor-complete-mode.json" <<'PY'
import json
from pathlib import Path
import sys

source = json.loads(Path(sys.argv[1]).read_text())
# The owner package legitimately moved: the fix edited the reviewed skill itself.
owner_moved = json.loads(json.dumps(source))
owner_moved["selected_skills_sha256"] = "a" * 64
Path(sys.argv[2]).write_text(json.dumps(owner_moved, separators=(",", ":")))
# The controller itself must not move under a succession.
forged = json.loads(json.dumps(source))
forged["review_controller_sha256"] = "0" * 64
Path(sys.argv[3]).write_text(json.dumps(forged, separators=(",", ":")))
# A predecessor from a differently-scoped chain is not this candidate's history.
foreign = json.loads(json.dumps(source))
foreign["review_scope"] = dict(foreign["review_scope"], stage="explore")
foreign["stage"] = "explore"
Path(sys.argv[4]).write_text(json.dumps(foreign, separators=(",", ":")))
# A terminal index with non-terminal arithmetic: the index alone cannot establish
# that the succeeded chain actually ended.
forged_terminal = json.loads(json.dumps(source))
forged_terminal["challenge_index"] = 0
forged_terminal["autonomous_reviews_remaining"] = 1
forged_terminal["autonomous_review_allowed"] = True
Path(sys.argv[5]).write_text(json.dumps(forged_terminal, separators=(",", ":")))
# Neither lane: a completion checkpoint is not a round the succession may carry.
complete_mode = json.loads(json.dumps(source))
complete_mode["mode"] = "complete"
Path(sys.argv[6]).write_text(json.dumps(complete_mode, separators=(",", ":")))
PY

reset_case passed unavailable unavailable
succ_phase_two="$(run_challenge_gate --focus post-fix-batch --review-chain-id succ-phase-two --autonomous-review-index 1 --predecessor-chain-result-file "$WORK/succ-round-two.json")"; succ_phase_two_rc=$?
check "a succession chain opens its first Agent round as a challenge on the moved candidate" \
  '[ "$succ_phase_two_rc" = 0 ] && json_fields "$succ_phase_two" mode=challenge review_chain_tracked=true review_chain_id=succ-phase-two autonomous_review_index=1 predecessor_chain_id=succ-phase-one predecessor_result_sha256='"$(shasum -a 256 "$WORK/succ-round-two.json" | awk '{print $1}')"''

reset_case passed unavailable unavailable
out="$(run_challenge_gate --focus owner-moved --review-chain-id succ-owner-moved --autonomous-review-index 1 --predecessor-chain-result-file "$WORK/succ-predecessor-owner-moved.json")"; rc=$?
check "a succession accepts the owner-package hash move that ended the prior chain" \
  '[ "$rc" = 0 ] && json_fields "$out" mode=challenge predecessor_chain_id=succ-phase-one'

# Budget is one review plus one challenge, so a fix ends the chain and the SECOND
# findings round usually lands in the SUCCEEDING chain. Counting only in-chain rounds
# would therefore never see the recurrence the trigger exists for.
reset_case findings unavailable unavailable
out="$(run_challenge_gate --focus recurring-findings --review-chain-id succ-recurrence --autonomous-review-index 1 --predecessor-chain-result-file "$WORK/succ-round-two.json")"; rc=$?
check "findings after a predecessor chain that also returned findings raise the design check" \
  '[ "$rc" = 0 ] && json_fields "$out" status=findings self_review_gate.required_triggers.0=findings_returned && grep -q recurring_findings_design_check <<<"$out"'

reset_case passed unavailable unavailable
out="$(run_challenge_gate --focus no-predecessor --review-chain-id succ-orphan --autonomous-review-index 1)"; rc=$?
check "a tracked challenge cannot open a chain without a predecessor receipt" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid && case "$out" in *"chain succession"*) false;; *) true;; esac'

# A fix applied straight after the REVIEW ends the chain exactly as a fix after the
# challenge does -- the owner digest moves either way -- so the ended chain's terminal
# receipt is its review. Requiring a challenge receipt here forced that challenge to be
# spent on a candidate the author had already decided to change, and bought no evidence
# about the candidate that lands: the succession challenge covers it either way. What is
# exempted is exactly one class -- a challenge on a candidate that will never land.
reset_case passed unavailable unavailable
out="$(run_challenge_gate --focus review-predecessor --review-chain-id succ-review-predecessor --autonomous-review-index 1 --predecessor-chain-result-file "$WORK/succ-round-one.json")"; rc=$?
check "a succession may carry a chain whose terminal receipt is its review" \
  '[ "$rc" = 0 ] && json_fields "$out" mode=challenge review_chain_tracked=true review_chain_id=succ-review-predecessor autonomous_review_index=1 predecessor_chain_id=succ-phase-one'

# The exemption is bounded by the receipt's own arithmetic. This is a FORGERY guard and
# is asserted as one: the fixture below is a shape the controller never emits, because a
# genuine round-1 review reads the same whether its chain later ran a challenge or not.
# A caller who spent the challenge and presents only the review is accepted here -- the
# stateless controller cannot see omitted history -- so no test claims otherwise.
python3 - "$WORK/succ-round-one.json" "$WORK/succ-predecessor-spent-review.json" <<'PLAN'
import json, sys
from pathlib import Path
source = json.loads(Path(sys.argv[1]).read_text())
spent = json.loads(json.dumps(source))
spent["autonomous_reviews_remaining"] = 0
spent["autonomous_review_allowed"] = False
Path(sys.argv[2]).write_text(json.dumps(spent, separators=(",", ":")))
PLAN
reset_case passed unavailable unavailable
out="$(run_challenge_gate --focus spent-review --review-chain-id succ-spent-review --autonomous-review-index 1 --predecessor-chain-result-file "$WORK/succ-predecessor-spent-review.json")"; rc=$?
check "a succession rejects a forged review receipt whose own arithmetic says its chain is spent" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid && case "$out" in *"chain succession predecessor is not its chain'"'"'s terminal round"*) true;; *) false;; esac'

reset_case passed unavailable unavailable
out="$(run_challenge_gate --focus complete-predecessor --review-chain-id succ-complete-predecessor --autonomous-review-index 1 --predecessor-chain-result-file "$WORK/succ-predecessor-complete-mode.json")"; rc=$?
check "a succession rejects a predecessor that is neither a review nor a challenge round" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid && case "$out" in *"chain succession predecessor is not a tracked review or challenge receipt"*) true;; *) false;; esac'

# A mid-chain challenge is a live chain, not an ended one: succeeding it would
# silently retire rounds the wrapper still owes. chain-round-two above is round 2
# of a three-round budget, so it is a challenge that is NOT its chain's terminal.
reset_case passed unavailable unavailable
out="$(run_challenge_gate --challenge-budget 2 --focus non-terminal --review-chain-id succ-non-terminal --autonomous-review-index 1 --predecessor-chain-result-file "$WORK/chain-round-two.json")"; rc=$?
check "a succession rejects a predecessor that is not its chain's terminal round" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid && case "$out" in *"chain succession predecessor is not its chain"*) true;; *) false;; esac'

reset_case passed unavailable unavailable
printf '%s\n' "$(cat "$WORK/succ-round-two.json")" >/dev/null
printf 'diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-pre\n+fix-pending\n' >"$WORK/diff.patch"
out="$(run_challenge_gate --focus unmoved-candidate --review-chain-id succ-unmoved --autonomous-review-index 1 --predecessor-chain-result-file "$WORK/succ-round-two.json")"; rc=$?
check "a succession whose candidate did not move is a repeat round, not a succession" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid && case "$out" in *"chain succession candidate has not moved"*) true;; *) false;; esac'
printf 'diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-pre\n+fix-applied\n' >"$WORK/diff.patch"

# A succession opens a second chain, so the chain it opens cannot be the chain it
# succeeds. The closeout validator already refuses this shape, but only for a lane
# it reads whole: the controller mints receipts one at a time, and a caller that
# never closes a ledger never reaches that check. Refusing at mint keeps the rule
# where the receipt is made rather than where it is later audited.
reset_case passed unavailable unavailable
out="$(run_challenge_gate --focus self-succession --review-chain-id succ-phase-one --autonomous-review-index 1 --predecessor-chain-result-file "$WORK/succ-round-two.json")"; rc=$?
check "a succession may not carry the chain id of the chain it succeeds" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid && case "$out" in *"chain succession may not succeed its own chain"*) true;; *) false;; esac'

for succession_case in forged-controller foreign-scope forged-terminal; do
  reset_case passed unavailable unavailable
  out="$(run_challenge_gate --focus "succ-${succession_case}" --review-chain-id "succ-${succession_case}" --autonomous-review-index 1 --predecessor-chain-result-file "$WORK/succ-predecessor-${succession_case}.json")"; rc=$?
  check "a succession rejects a ${succession_case} predecessor" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid && case "$out" in *"chain succession"*) true;; *) false;; esac'
done
# Succession is one-shot. If a succession receipt could be continued in-chain, or
# could itself be the next succession's predecessor, the relaxation would daisy-chain
# into unbounded autonomous rounds -- the exact bypass it must not become.
printf '%s\n' "$succ_phase_two" >"$WORK/succ-phase-two.json"
reset_case passed unavailable unavailable
out="$(run_challenge_gate --focus chained-succession --review-chain-id succ-phase-three --autonomous-review-index 1 --predecessor-chain-result-file "$WORK/succ-phase-two.json")"; rc=$?
check "a succession round cannot be the predecessor of another succession" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid && case "$out" in *"succession does not compose"*) true;; *) false;; esac'

reset_case passed unavailable unavailable
out="$(run_challenge_gate --focus continued-succession --review-chain-id succ-phase-two --autonomous-review-index 2 --prior-review-result-file "$WORK/succ-phase-two.json")"; rc=$?
check "a succession round cannot be continued in its own chain" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid && case "$out" in *"succession round, which is one-shot"*) true;; *) false;; esac'

# The completion checkpoint has to accept the succession round it will actually be
# handed: a chain-index-1 challenge. Without this the ledger's terminal step is
# unproven for exactly the chain shape the third round produces.
reset_case passed unavailable unavailable
out="$(run_completion_gate --challenge-budget 1 --completion-review-result-file "$WORK/succ-phase-two.json")"; rc=$?
check "the completion checkpoint closes on a succession round" \
  '[ "$rc" = 0 ] && json_fields "$out" mode=complete status=passed review_chain_tracked=true review_chain_id=succ-phase-two autonomous_review_index=1 autonomous_review_allowed=false completion_gated=false'

printf '%s\n' "$succession_saved_diff" >"$WORK/diff.patch"

python3 - "$WORK/passed-round-one.json" "$WORK/chain-round-two.json" \
  "$WORK/round-one-forged-final-shape.json" \
  "$WORK/round-two-forged-final-shape.json" <<'PY'
import json
from pathlib import Path
import sys

final_gate = {
    "required": True,
    "required_triggers": ["before_completion_claim"],
    "blocks": ["completion_claim"],
    "allowed_next_actions": ["deep_self_review", "continue_implementation"],
}
for source_path, target_path in zip(sys.argv[1:3], sys.argv[3:5]):
    source = json.loads(Path(source_path).read_text())
    result = json.loads(json.dumps(source))
    result["next_action"] = "deep_self_review_before_completion"
    gate = dict(final_gate)
    gate["satisfied_triggers"] = source["self_review_gate"]["satisfied_triggers"]
    result["self_review_gate"] = gate
    Path(target_path).write_text(json.dumps(result, separators=(",", ":")))
PY
for forged_round in one two; do
  reset_case passed unavailable unavailable
  out="$(run_completion_gate --challenge-budget 2 --completion-review-result-file "$WORK/round-${forged_round}-forged-final-shape.json")"; rc=$?
  check "the completion checkpoint rejects a final-round shape while autonomous reviews remain (round ${forged_round})" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=completion_checkpoint_invalid completion_gated=true'
done

python3 - "$WORK/chain-round-one.json" \
  "$WORK/round-one-forged-scope-depth.json" \
  "$WORK/round-one-forged-scope-tags.json" \
  "$WORK/round-one-forged-scope-stage.json" \
  "$WORK/round-one-forged-scope-budget.json" <<'PY'
import json
from pathlib import Path
import sys

source = json.loads(Path(sys.argv[1]).read_text())
mutations = (
    ("review_depth", "release"),
    ("risk_tags", ["shared-gate"]),
    ("stage", "explore"),
    ("challenge_budget", 5),
)
for target, (field, value) in zip(sys.argv[2:], mutations):
    result = json.loads(json.dumps(source))
    result[field] = value
    Path(target).write_text(json.dumps(result, separators=(",", ":")))
PY
for forged_scope in depth tags stage budget; do
  reset_case passed unavailable unavailable
  out="$(run_challenge_gate --challenge-budget 2 --challenge-index 1 --focus "scope-${forged_scope}" --review-chain-id long-task --autonomous-review-index 2 --prior-review-result-file "$WORK/round-one-forged-scope-${forged_scope}.json")"; rc=$?
  check "a tracked round rejects a prior scope field contradicting the copied scope digest (${forged_scope})" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid'
done

python3 - "$WORK/chain-round-one.json" \
  "$WORK/round-one-forged-inner-intent.json" \
  "$WORK/round-one-forged-inner-acceptance.json" \
  "$WORK/round-one-forged-inner-schema.json" \
  "$WORK/round-one-forged-inner-missing.json" <<'PY'
import json
from pathlib import Path
import sys

source = json.loads(Path(sys.argv[1]).read_text())
mutations = (
    ("intent_sha256", "f" * 64),
    ("acceptance_sha256", "e" * 64),
    ("schema_version", 99),
    (None, None),
)
for target, (field, value) in zip(sys.argv[2:], mutations):
    result = json.loads(json.dumps(source))
    if field is None:
        result.pop("review_scope", None)
    else:
        result["review_scope"][field] = value
    Path(target).write_text(json.dumps(result, separators=(",", ":")))
PY
for forged_inner in intent acceptance schema missing; do
  reset_case passed unavailable unavailable
  out="$(run_challenge_gate --challenge-budget 2 --challenge-index 1 --focus "inner-${forged_inner}" --review-chain-id long-task --autonomous-review-index 2 --prior-review-result-file "$WORK/round-one-forged-inner-${forged_inner}.json")"; rc=$?
  check "a tracked round rejects a prior whose recorded scope does not produce its own digest (${forged_inner})" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid'
done

# Built from chain-round-two, the prior the completion checkpoint otherwise ACCEPTS
# (early-challenge close, remaining=1). Forging a findings-bearing or
# challenge-owing prior instead would be rejected by an unrelated existing check,
# leaving this assertion vacuous.
python3 - "$WORK/chain-round-two.json" "$WORK/round-two-forged-inner-intent.json" <<'PY'
import json
from pathlib import Path
import sys

result = json.loads(Path(sys.argv[1]).read_text())
result["review_scope"]["intent_sha256"] = "f" * 64
Path(sys.argv[2]).write_text(json.dumps(result, separators=(",", ":")))
PY
reset_case passed unavailable unavailable
out="$(run_completion_gate --challenge-budget 2 --completion-review-result-file "$WORK/round-two-forged-inner-intent.json")"; rc=$?
check "the completion checkpoint rejects a prior whose recorded scope does not produce its own digest" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=completion_checkpoint_invalid completion_gated=true'

# Both samples are built from priors the gate otherwise ACCEPTS, so removing the
# guard under test actually turns these red rather than tripping an unrelated check.
python3 - "$WORK/chain-round-two.json" "$WORK/round-two-legacy-envelope.json" <<'PY'
import json
from pathlib import Path
import sys

# A legacy envelope: previous schema version, and no recorded review scope.
two = json.loads(Path(sys.argv[1]).read_text())
two["schema_version"] = 2
two.pop("review_scope", None)
Path(sys.argv[2]).write_text(json.dumps(two, separators=(",", ":")))
PY

# The boolean impersonation only bites when the CURRENT budget is 1 (True == 1),
# so the prior must come from a budget-1 chain; reusing the budget-2 prior would
# change the current scope digest and trip review_scope_changed first, leaving
# the type guard untested.
reset_case passed unavailable unavailable
budget_one_round_one="$(run_gate --challenge-budget 1 --review-chain-id bool-task --autonomous-review-index 1)"; budget_one_rc=$?
printf '%s\n' "$budget_one_round_one" >"$WORK/budget-one-round-one.json"
check "a budget-one first tracked round renders before the boolean probe" \
  '[ "$budget_one_rc" = 0 ] && json_fields "$budget_one_round_one" status=passed challenge_budget=1 autonomous_review_index=1'

python3 - "$WORK/budget-one-round-one.json" "$WORK/budget-one-bool-budget.json" <<'PY'
import json
from pathlib import Path
import sys

# A JSON boolean must not satisfy an integer budget: Python's True == 1. The
# nested canonical scope is left intact so its digest still verifies.
result = json.loads(Path(sys.argv[1]).read_text())
result["challenge_budget"] = True
Path(sys.argv[2]).write_text(json.dumps(result, separators=(",", ":")))
PY
reset_case passed unavailable unavailable
out="$(run_challenge_gate --challenge-budget 1 --challenge-index 1 --focus bool-budget --review-chain-id bool-task --autonomous-review-index 2 --prior-review-result-file "$WORK/budget-one-bool-budget.json")"; rc=$?
check "a JSON boolean cannot impersonate the integer challenge budget of a tracked prior" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid'

reset_case passed unavailable unavailable
out="$(run_completion_gate --challenge-budget 2 --completion-review-result-file "$WORK/round-two-legacy-envelope.json")"; rc=$?
check "a legacy pre-scope envelope is rejected instead of being read as a malformed current result" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=completion_checkpoint_invalid completion_gated=true'

# The per-invocation budget must cover a real reviewer run: measured lane costs
# on this repository's own diffs were roughly 89s, 247s, and 419s, so a default
# below those silently converts a working lane into an inconclusive timeout.
# Intentionally omit both timeout flags: this is the end-to-end default path,
# not only a parser-default assertion.
reset_case passed unavailable unavailable
out="$(run_gate)"; rc=$?
check "the default cumulative budget leaves the default 600-second invocation uncapped" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/claude_timeout")" = 600 ] && json_fields "$out" status=passed selected_client=claude'

reset_case passed unavailable unavailable
out="$(run_gate --timeout 90)"; rc=$?
check "an explicit budget still overrides the default" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/claude_timeout")" = 90 ]'

reset_case passed unavailable unavailable
out="$(run_gate --timeout 1200 --total-timeout 3600)"; rc=$?
check "the generic timeout accepts and forwards the documented 1200-second ceiling" \
  '[ "$rc" = 0 ] && [ "$(cat "$WORK/state/claude_timeout")" = 1200 ] && json_fields "$out" status=passed selected_client=claude'

reset_case passed unavailable unavailable
out="$(run_gate --timeout 1201 --total-timeout 3600)"; rc=$?
check "the generic timeout rejects a value above the documented ceiling before client execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input'

# The gate always passes --timeout, which overrides each wrapper's own default,
# so the assertions above cannot see the direct-invocation defaults at all. Pin
# each declared default separately or three of the four silently regress.
wrapper_defaults_ok=1
wrapper_defaults_seen=0
for wrapper_default in \
  'claude_review.sh:^timeout_s=600$' \
  'kimi_review.sh:^TIMEOUT=600$' \
  'opencode_review.sh:^BASE=.*; TIMEOUT="600"$'; do
  wrapper_file="${wrapper_default%%:*}"
  wrapper_pattern="${wrapper_default#*:}"
  if grep -qE "$wrapper_pattern" "$DIR/$wrapper_file"; then
    wrapper_defaults_seen=$((wrapper_defaults_seen + 1))
  else
    wrapper_defaults_ok=0
    printf 'wrapper default drift: %s does not declare %s\n' "$wrapper_file" "$wrapper_pattern" >&2
  fi
done
check "every wrapper declares the same direct-invocation budget as the gate default" \
  '[ "$wrapper_defaults_ok" = 1 ] && [ "$wrapper_defaults_seen" = 3 ]'

# Direct wrapper invocations share one decimal-string normalizer. Exercise the
# boundary itself rather than grepping arithmetic fragments: shell integer
# overflow used to make a 50-digit timeout bypass Claude's clamp and fail the
# other three clients as invalid input.
# shellcheck source=normalize_review_timeout.sh
. "$DIR/normalize_review_timeout.sh"
wrapper_timeout_inputs_match=1
while IFS='|' read -r input expected; do
  actual="$(normalize_review_timeout "$input")" || actual="invalid"
  if [ "$actual" != "$expected" ]; then
    wrapper_timeout_inputs_match=0
    printf 'wrapper timeout normalization drift: %s -> %s, want %s\n' \
      "$input" "$actual" "$expected" >&2
  fi
done <<'EOF'
4|invalid
5|5
1200|1200
1201|1200
99999999999999999999999999999999999999999999999999|1200
EOF
wrapper_timeout_bindings_match=1
wrapper_timeout_bindings_seen=0
for wrapper_file in claude_review.sh kimi_review.sh opencode_review.sh; do
  if grep -qF 'normalize_review_timeout "$' "$DIR/$wrapper_file"; then
    wrapper_timeout_bindings_seen=$((wrapper_timeout_bindings_seen + 1))
  else
    wrapper_timeout_bindings_match=0
    printf 'wrapper timeout binding drift: %s does not call the shared normalizer\n' \
      "$wrapper_file" >&2
  fi
done
check "every wrapper accepts and clamps the full decimal-string timeout domain" \
  '[ "$wrapper_timeout_inputs_match" = 1 ] && [ "$wrapper_timeout_bindings_match" = 1 ] && [ "$wrapper_timeout_bindings_seen" = 3 ]'

parser_total_timeout="$(python3 - "$DIR/review_gate.py" "$WORK" <<'PY'
import importlib.util
from pathlib import Path
import sys
import time

spec = importlib.util.spec_from_file_location("review_gate", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
real_monotonic = module.time.monotonic
args = module.build_parser().parse_args([
    "--mode", "review",
    "--cwd", "/tmp",
    "--implementer-family", "openai",
    "--review-plan-file", "/tmp/plan.json",
])
print(args.total_timeout)
module.time.monotonic = lambda: 95.9
print(module.remaining_gate_seconds(100.0))
print(
    module.invocation_timeout_seconds(600, 90, "review"),
    module.invocation_timeout_seconds(600, 90, "challenge"),
    module.invocation_timeout_seconds(600, 20, "review"),
    module.invocation_timeout_seconds(600, 19, "review"),
)
print(
    module.reviewer_lane_timeout_seconds(5, 50, "review"),
    module.reviewer_lane_timeout_seconds(600, 90, "review"),
)
captured_git_timeout = []
real_run = module.run
module.run = lambda command, **kwargs: (
    captured_git_timeout.append(kwargs.get("timeout_seconds"))
    or module.subprocess.CompletedProcess(command, 0, b"ok", b"")
)
assert module.git_output(Path(sys.argv[2]), ["status"], deadline=100.0) == b"ok"
assert captured_git_timeout == [4]
module.time.monotonic = lambda: 100.0
try:
    module.remaining_preflight_seconds(100.0)
except module.GateError as exc:
    assert exc.reason_code == "gate_timeout"
else:
    raise AssertionError("expired preflight budget was accepted")
module.run = real_run
module.time.monotonic = real_monotonic
print("preflight_deadline_ok")

real_freeze_packet = module.freeze_packet
real_emit = module.emit

def expired_freeze(*args, **kwargs):
    raise module.GateError(
        "review gate exhausted its total wall-clock budget", "gate_timeout"
    )

module.freeze_packet = expired_freeze
module.emit = lambda payload, exit_code: (payload, exit_code)
preflight_expired, preflight_expired_code = module.main([
    "--mode", "review",
    "--cwd", "/tmp",
    "--diff-file", "/tmp/diff.patch",
    "--implementer-family", "openai",
    "--review-plan-file", "/tmp/plan.json",
])
assert preflight_expired_code == 2
assert preflight_expired["reason_code"] == "gate_timeout"
assert preflight_expired["review_state"] == "self_reviewing"
assert preflight_expired["completion_gated"] is True
assert preflight_expired["self_review_gate"]["required_triggers"] == [
    "post_review_budget_checkpoint"
]
assert preflight_expired["self_review_gate"]["blocks"] == [
    "external_review",
    "completion_claim",
]
module.freeze_packet = real_freeze_packet
module.emit = real_emit
print("preflight_envelope_ok")

tree_pid_file = Path(sys.argv[2]) / "state" / "fallback_tree_child_pid"
tree_process = module.subprocess.Popen(
    [
        sys.executable,
        "-c",
        """
import os
import signal
import sys

signal.signal(signal.SIGTERM, signal.SIG_IGN)
child_pid = os.fork()
if child_pid == 0:
    with open(sys.argv[1], "w", encoding="utf-8") as pid_file:
        pid_file.write(str(os.getpid()))
    while True:
        signal.pause()
while True:
    signal.pause()
""",
        str(tree_pid_file),
    ],
    stdout=module.subprocess.PIPE,
    stderr=module.subprocess.PIPE,
    start_new_session=True,
)
tree_child_text = ""
for _ in range(100):
    if tree_pid_file.exists():
        tree_child_text = tree_pid_file.read_text().strip()
        if tree_child_text:
            break
    time.sleep(0.01)
assert tree_child_text
tree_child_pid = int(tree_child_text)
real_killpg = module.os.killpg
killpg_calls = 0

def transient_killpg(pgid, signal_value):
    global killpg_calls
    killpg_calls += 1
    if killpg_calls <= 2:
        raise PermissionError()
    real_killpg(pgid, signal_value)

module.os.killpg = transient_killpg
module.signal_reviewer_process_group(
    tree_process, module.signal.SIGKILL, tree_process.pid
)
tree_process.communicate(timeout=2)
tree_child_gone = False
# The killed grandchild is reparented to PID 1. Where PID 1 never reaps
# orphans (some containers), it stays a zombie that still answers signal 0,
# so a zombie counts as gone: it has exited and holds no pipe or lock.
def exited(pid):
    try:
        module.os.kill(pid, 0)
    except ProcessLookupError:
        return True
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as stat:
            return stat.read().rsplit(")", 1)[1].split()[0] == "Z"
    except FileNotFoundError:
        # procfs may be absent (macOS), or the PID may have exited between
        # probes. Only a second failed liveness check proves the latter.
        try:
            module.os.kill(pid, 0)
        except ProcessLookupError:
            return True
        return False
    except OSError:
        return False
from unittest.mock import patch, mock_open
# Negative control: a live PID must remain live even on hosts without procfs.
assert not exited(module.os.getpid())
with patch("builtins.open", side_effect=FileNotFoundError):
    assert not exited(module.os.getpid()), "missing procfs is not process-exit evidence"
with patch.object(module.os, "kill", side_effect=ProcessLookupError):
    assert exited(42), "a missing PID must count as exited without relying on PID reuse timing"
with patch.object(module.os, "kill"), patch("builtins.open", mock_open(read_data="42 (worker) Z 1")):
    assert exited(42), "a Linux zombie has exited even when signal 0 succeeds"
for _ in range(100):
    if exited(tree_child_pid):
        tree_child_gone = True
        break
    time.sleep(0.01)
assert tree_child_gone
print("tree_fallback_ok")

class TimedOutProcess:
    pid = 12345
    returncode = None
    terminated = False
    killed = False
    polled = False
    waited = False
    communicate_calls = 0

    class Pipe:
        closed = False

        def close(self):
            self.closed = True

    stdout = Pipe()
    stderr = Pipe()

    def communicate(self, timeout):
        self.communicate_calls += 1
        if self.communicate_calls == 1:
            raise module.subprocess.TimeoutExpired(["reviewer"], timeout)
        raise OSError("cleanup pipe race")

    def terminate(self):
        self.terminated = True

    def kill(self):
        self.killed = True

    def poll(self):
        self.polled = True
        return -9

    def wait(self, timeout):
        self.waited = True
        raise module.subprocess.TimeoutExpired(["reviewer"], timeout)

timed_out_process = TimedOutProcess()
module.subprocess.Popen = lambda *args, **kwargs: timed_out_process
module.os.killpg = lambda *args, **kwargs: (_ for _ in ()).throw(PermissionError())
try:
    module.run(["reviewer"], timeout_seconds=5)
except module.GateError as exc:
    print(exc.reason_code)
print(
    timed_out_process.terminated,
    timed_out_process.killed,
    timed_out_process.waited,
    timed_out_process.polled,
    timed_out_process.stdout.closed,
    timed_out_process.stderr.closed,
)

class PostLaunchIoErrorProcess:
    pid = 12346
    returncode = None
    stdout = None
    stderr = None

    def communicate(self, timeout):
        raise OSError("reviewer pipe failed")

module.subprocess.Popen = lambda *args, **kwargs: PostLaunchIoErrorProcess()
try:
    module.run(["reviewer"], timeout_seconds=5)
except module.GateError as exc:
    assert exc.reason_code == "local_process_io_failure"
    assert "subprocess I/O failed after starting" in exc.reason
else:
    raise AssertionError("post-launch reviewer I/O failure was accepted")
print("post_launch_io_ok")

class TermGraceProcess:
    pid = 12347
    returncode = None
    stdout = None
    stderr = None
    communicate_calls = 0

    def communicate(self, timeout):
        self.communicate_calls += 1
        if self.communicate_calls == 1:
            raise module.subprocess.TimeoutExpired(["reviewer"], timeout)
        return b"", b""

term_grace_process = TermGraceProcess()
signals = []
module.subprocess.Popen = lambda *args, **kwargs: term_grace_process
module.signal_reviewer_process_group = (
    lambda process, signal_value, recorded_pgid=None: signals.append(signal_value)
)
try:
    module.run(["reviewer"], timeout_seconds=5)
except module.GateError as exc:
    assert exc.reason_code == "gate_timeout"
else:
    raise AssertionError("timed-out reviewer was accepted")
assert signals == [module.signal.SIGTERM, module.signal.SIGKILL]
print("kill_after_term_grace_ok")

module.time.monotonic = lambda: 101.0
module.emit = lambda payload, exit_code: (payload, exit_code)
expired, expired_code = module.emit_with_gate_deadline(
    {
        "status": "findings",
        "selected_client": "claude",
        "selected_reviewer": "claude",
        "selected_attempt_index": 0,
        "findings": [{"severity": "P1"}],
        "concern_results": [{"concern": "correctness"}],
        "reviewed_concerns": ["correctness"],
        "reviewed_skills": ["code-review"],
        "findings_require_implementer_self_review": True,
        "human_decision_required": True,
        "review_state": "reviewed",
        "completion_gated": False,
    },
    0,
    100.0,
)
assert expired_code == 2
assert expired["status"] == "inconclusive"
assert expired["reason_code"] == "gate_timeout"
assert expired["fallback_eligible"] is False
assert expired["selected_client"] is None
assert expired["findings"] == []
assert expired["unbound_findings"] == [{"severity": "P1"}]
assert expired["concern_results"] == []
assert expired["findings_require_implementer_self_review"] is False
assert expired["human_decision_required"] is False
assert expired["review_state"] == "self_reviewing"
assert expired["completion_gated"] is True
assert expired["self_review_gate"]["required"] is True
assert expired["self_review_gate"]["required_triggers"] == [
    "post_review_budget_checkpoint"
]
assert expired["self_review_gate"]["blocks"] == [
    "external_review",
    "completion_claim",
]
module.time.monotonic = lambda: 99.1
near_deadline, near_deadline_code = module.emit_with_gate_deadline(
    {"status": "passed"}, 0, 100.0
)
assert near_deadline_code == 0
assert near_deadline["status"] == "passed"
print("post_deadline_ok")
PY
)"
check "the gate declares a finite cumulative default and floors the remaining budget" \
  '[ "$parser_total_timeout" = "2400
4
40 80 5 4
20 90
preflight_deadline_ok
preflight_envelope_ok
tree_fallback_ok
gate_timeout
True True True True True True
post_launch_io_ok
kill_after_term_grace_ok
post_deadline_ok" ]'

check "the staged contract declares the current result schema" \
  'grep -q "current result envelope is schema 3" "$DIR/../references/staged-review-contract.md"'

# The merge-side ledger binder was retired; a contract that still says a script
# recomputes the candidate at merge time promises a check nothing performs.
check "the staged contract promises no retired merge-side binder" \
  '! grep -q "review_ledger_binding" "$DIR/../references/staged-review-contract.md"'

reset_case passed unavailable unavailable
out="$(run_gate --timeout 600 --total-timeout 90)"; rc=$?
claude_timeout="$(cat "$WORK/state/claude_timeout" 2>/dev/null || true)"
check "the remaining total budget caps the wrapper timeout" \
  '[ "$rc" = 0 ] && [ "$claude_timeout" -ge 5 ] && [ "$claude_timeout" -le 40 ]'

reset_case quota_slow passed unavailable unavailable
out="$(run_gate --allow-fallback-egress --total-timeout 25)"; rc=$?
kimi_timeout="$(cat "$WORK/state/kimi_timeout" 2>/dev/null || true)"
check "a fallback receives only the remaining cumulative budget" \
  '[ "$rc" = 0 ] && [ "$kimi_timeout" -ge 5 ] && [ "$kimi_timeout" -lt 12 ] && json_fields "$out" selected_client=kimi'

reset_case quota_slow hang unavailable unavailable
out="$(run_gate --allow-fallback-egress --total-timeout 25)"; rc=$?
kimi_timeout="$(cat "$WORK/state/kimi_timeout" 2>/dev/null || true)"
check "a started fallback that exhausts the remaining budget cannot starve a later lane" \
  '[ "$rc" = 2 ] && [ "$kimi_timeout" -ge 5 ] && [ "$kimi_timeout" -lt 12 ] && [ ! -e "$WORK/state/opencode_timeout" ] && json_fields "$out" status=inconclusive fallback_eligible=false reason_code=gate_timeout next_action=stop_reviewer_lane'

reset_case quota_slow passed unavailable unavailable
out="$(run_gate --allow-fallback-egress --total-timeout 5)"; rc=$?
check "the gate does not start a fallback with less than the wrapper minimum remaining" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/kimi_timeout" ] && json_fields "$out" status=inconclusive fallback_eligible=false reason_code=gate_timeout review_state=self_reviewing completion_gated=true self_review_gate.required=true self_review_gate.required_triggers.0=post_review_budget_checkpoint self_review_gate.blocks.0=external_review self_review_gate.blocks.1=completion_claim next_action=stop_reviewer_lane'

reset_case quota_slow passed unavailable unavailable
out="$(run_gate --allow-fallback-egress --total-timeout 22)"; rc=$?
check "a primary may consume the usable budget without starting a doomed fallback" \
  '[ "$rc" = 2 ] && [ -e "$WORK/state/claude_timeout" ] && [ ! -e "$WORK/state/kimi_timeout" ] && json_fields "$out" status=inconclusive fallback_eligible=false reason_code=gate_timeout next_action=stop_reviewer_lane'

reset_case hang passed unavailable unavailable
out="$(run_gate --diff-file "$WORK/secret-diff.patch" --timeout 5 --total-timeout 50)"; rc=$?
hang_child_pid="$(cat "$WORK/state/hang_child_pid" 2>/dev/null || true)"
hang_child_gone=0
if [ -n "$hang_child_pid" ]; then
  if ! kill -0 "$hang_child_pid" 2>/dev/null; then
    hang_child_gone=1
  elif ps -o stat= -p "$hang_child_pid" 2>/dev/null | grep -q '^Z'; then
    hang_child_gone=1
  fi
fi
check "a timed-out primary cannot bypass fallback egress authorization" \
  '[ "$rc" = 2 ] && [ "$hang_child_gone" = 1 ] && [ ! -e "$WORK/state/kimi_timeout" ] && [ ! -e "$WORK/state/opencode_timeout" ] && json_fields "$out" status=inconclusive reason_code=egress_denied next_action=stop_reviewer_lane'

reset_case hang passed unavailable unavailable
out="$(run_gate --allow-fallback-egress --timeout 5 --total-timeout 50)"; rc=$?
hang_child_pid="$(cat "$WORK/state/hang_child_pid" 2>/dev/null || true)"
hang_child_gone=0
if [ -n "$hang_child_pid" ]; then
  if ! kill -0 "$hang_child_pid" 2>/dev/null; then
    hang_child_gone=1
  elif ps -o stat= -p "$hang_child_pid" 2>/dev/null | grep -q '^Z'; then
    hang_child_gone=1
  fi
fi
check "a timed-out primary lane leaves total budget for an independent fallback" \
  '[ "$rc" = 0 ] && [ "$hang_child_gone" = 1 ] && [ -e "$WORK/state/kimi_timeout" ] && json_fields "$out" status=passed selected_client=kimi && [ "$(printf "%s" "$out" | python3 -c "import json,sys; value=json.load(sys.stdin); print(len(value[\"attempts\"]), sum(item.get(\"reason_code\") == \"timeout\" for item in value[\"skipped_clients\"]))")" = "3 1" ]'

reset_case hang passed unavailable unavailable
out="$(run_challenge_gate --allow-fallback-egress --focus process-group-timeout --total-timeout 16)"; rc=$?
hang_child_pid="$(cat "$WORK/state/hang_child_pid" 2>/dev/null || true)"
hang_child_gone=0
if [ -n "$hang_child_pid" ]; then
  if ! kill -0 "$hang_child_pid" 2>/dev/null; then
    hang_child_gone=1
  elif ps -o stat= -p "$hang_child_pid" 2>/dev/null | grep -q '^Z'; then
    hang_child_gone=1
  fi
fi
hang_envelope_ok=0
if json_fields "$out" status=inconclusive fallback_eligible=false reason_code=gate_timeout next_action=stop_reviewer_lane; then
  hang_envelope_ok=1
fi
if [ "$rc" != 2 ] || [ "$hang_child_gone" != 1 ] || [ -e "$WORK/state/kimi_timeout" ] || [ "$hang_envelope_ok" != 1 ]; then
  printf 'hang diagnostic: rc=%s child_pid=%s child_gone=%s kimi_started=%s envelope_ok=%s out=%s\n' \
    "$rc" "$hang_child_pid" "$hang_child_gone" "$([ -e "$WORK/state/kimi_timeout" ] && printf yes || printf no)" "$hang_envelope_ok" "$out" >&2
fi
check "the controller terminates an over-budget wrapper process group" \
  '[ "$rc" = 2 ] && [ "$hang_child_gone" = 1 ] && [ ! -e "$WORK/state/kimi_timeout" ] && [ "$hang_envelope_ok" = 1 ]'

reset_case escaped_hang passed unavailable unavailable
escaped_started_at="$(date +%s)"
# Run the gate asynchronously under a watchdog independent of it: a regressed
# envelope that waits for the descendant's pipes would otherwise park this case
# for that descendant's whole lifetime before any elapsed check could fail.
escaped_out_file="$WORK/escaped-out.json"
run_challenge_gate --allow-fallback-egress --focus escaped-pipe-timeout --total-timeout 16 >"$escaped_out_file" 2>/dev/null &
escaped_gate_pid=$!
escaped_gate_deadline="$(( escaped_started_at + 120 ))"
escaped_watchdog_fired=0
while kill -0 "$escaped_gate_pid" 2>/dev/null; do
  if [ "$(date +%s)" -ge "$escaped_gate_deadline" ]; then
    escaped_watchdog_fired=1
    kill -KILL "$escaped_gate_pid" 2>/dev/null || true
    break
  fi
  sleep 1
done
wait "$escaped_gate_pid"; rc=$?
escaped_returned_at="$(date +%s)"
# Drop the marker the descendant is watching for BEFORE anything else, so what it
# witnesses is the gate's return and not this test's bookkeeping.
: >"$WORK/state/escaped_gate_returned"
out="$(cat "$escaped_out_file" 2>/dev/null || true)"
escaped_elapsed="$(( $(date +%s) - escaped_started_at ))"
escaped_child_pid="$(cat "$WORK/state/escaped_hang_child_pid" 2>/dev/null || true)"
escaped_child_trap_pid="$escaped_child_pid"
# Audit copy, in a directory neither this case nor reset_case clears: the working pid
# file below is removed as part of this case's own cleanup, so a mutation that disables
# the kill while leaving the removal in place would erase the only handle the exit
# assertion could have used.
mkdir -p "$WORK/state/audit" 2>/dev/null || true
printf '%s %s\n' "$escaped_child_pid" \
  "$(ps -o lstart= -p "$escaped_child_pid" 2>/dev/null || true)" \
  >"$WORK/state/audit/escaped_pid" 2>/dev/null || true
# Read the beat BEFORE the liveness probe so a descendant that dies between the two
# still reports how far it got; empty means it never reached its own setsid.
# Wait for the descendant to TESTIFY, not for time to pass: a live holder stamps
# the witness within one beat interval, so this loop ends immediately on a healthy
# run and only burns its bound when there is nothing alive to answer — which is
# itself the failure this case must report.
escaped_witness_deadline="$(( $(date +%s) + 5 ))"
while :; do
  escaped_child_beat="$(tr -d '\n' <"$WORK/state/escaped_hang_child_beat" 2>/dev/null || true)"
  case "$escaped_child_beat" in *witnessed=1*) break ;; esac
  [ "$(date +%s)" -ge "$escaped_witness_deadline" ] && break
  sleep 1
done
escaped_test_sid="$(ps -o sess= -p $$ 2>/dev/null | tr -d ' ' || true)"
escaped_wrapper_pid="$(cat "$WORK/state/escaped_hang_wrapper_pid" 2>/dev/null || true)"
# What this case must prove is that the terminal envelope did not WAIT for the
# escaped descendant to release the reviewer pipes, and two facts already prove it
# without asking anything of the runner's timing: the descendant really escaped its
# wrapper's session (so it still held those pipes), and the gate came back on its
# own — watchdog_fired=0 means it returned inside 120s while the descendant's own
# lifetime is 300s, so a gate that waited on the pipes could not have produced this
# run. Detachment is read structurally from the beat the descendant wrote after its
# own setsid: its session id equals its pid exactly when setsid took effect.
#
# The two oracles this replaces both asserted things no runner owes us. Probing
# liveness *now* assumes nothing reaps a detached process between the gate's return
# and this line — a host that reaps promptly then fails a gate that behaved
# correctly (observed in CI: child gone, wrapper gone, envelope correct). Comparing
# the last beat's clock against the return instant fails for a subtler reason: the
# beat lags by up to its interval, so at one-second resolution a healthy run and a
# descendant killed with its wrapper are indistinguishable — both land one second
# before the return (measured: control at=...987 vs return ...988; mutant at=...817
# vs return ...818). Sub-second stamps would only narrow that gap, not close it.
escaped_child_beat_pid="${escaped_child_beat##* pid=}"
escaped_child_beat_pid="${escaped_child_beat_pid%% *}"
escaped_child_beat_sid="${escaped_child_beat##* sid=}"
escaped_child_beat_sid="${escaped_child_beat_sid%% *}"
escaped_child_detached=0
case "$escaped_child_beat_pid$escaped_child_beat_sid" in
  ''|*[!0-9]*) : ;;
  *) [ "$escaped_child_beat_sid" = "$escaped_child_beat_pid" ] && escaped_child_detached=1 ;;
esac
# Detachment alone would let the case pass without exercising itself: a controller
# that kills the detached descendant and only THEN waits for the reviewer pipes
# gets EOF immediately, returns well inside the watchdog, and satisfies every other
# condition here — the exact waiting defect this case exists to catch, wearing a
# green badge. The witness is what makes the pipes provably still held at return.
escaped_child_witnessed=0
case "$escaped_child_beat" in *witnessed=1*) escaped_child_witnessed=1 ;; esac
escaped_child_alive=0
escaped_child_stat=""
if [ -n "$escaped_child_pid" ] && kill -0 "$escaped_child_pid" 2>/dev/null; then
  escaped_child_stat="$(ps -o stat= -p "$escaped_child_pid" 2>/dev/null || true)"
  case "$escaped_child_stat" in
    ""|*Z*) : ;;
    *) escaped_child_alive=1 ;;
  esac
fi
# The controller signals the wrapper's process group, but reaping the corpse is
# the OS's business and lags on a loaded runner: an unreaped zombie still answers
# kill -0, so treat it as gone and give the reap a bounded grace period. Both stay
# far below the descendant lifetime, so a wrapper the controller never killed
# (it would outlive this loop) is still a hard failure.
escaped_wrapper_gone=0
escaped_wrapper_stat=""
if [ -n "$escaped_wrapper_pid" ]; then
  escaped_wrapper_deadline="$(( $(date +%s) + 15 ))"
  while :; do
    if ! kill -0 "$escaped_wrapper_pid" 2>/dev/null; then
      escaped_wrapper_gone=1
      break
    fi
    escaped_wrapper_stat="$(ps -o stat= -p "$escaped_wrapper_pid" 2>/dev/null || true)"
    case "$escaped_wrapper_stat" in
      *Z*) escaped_wrapper_gone=1; break ;;
    esac
    [ "$(date +%s)" -ge "$escaped_wrapper_deadline" ] && break
    sleep 1
  done
fi
# Release the descendant only after that poll: while it runs the descendant must
# still hold the reviewer pipes, or the wrapper would exit on its own and a
# controller that never killed it would read as gone. Clearing the trap handle
# right after keeps a much later EXIT from killing whatever inherited this pid.
[ -z "$escaped_child_pid" ] || kill -KILL "$escaped_child_pid" 2>/dev/null || true
escaped_child_trap_pid=""
rm -f "$WORK/state/escaped_hang_child_pid" "$WORK/state/escaped_hang_child_beat" "$WORK/state/escaped_gate_returned"
escaped_envelope_ok=0
if json_fields "$out" status=inconclusive fallback_eligible=false reason_code=gate_timeout next_action=stop_reviewer_lane; then
  escaped_envelope_ok=1
fi
if [ "$rc" != 2 ] || [ "$escaped_child_detached" != 1 ] || [ "$escaped_child_witnessed" != 1 ] || [ "$escaped_watchdog_fired" != 0 ] || [ "$escaped_wrapper_gone" != 1 ] || [ -e "$WORK/state/kimi_timeout" ] || [ "$escaped_envelope_ok" != 1 ]; then
  printf 'escaped diagnostic: rc=%s elapsed=%s watchdog_fired=%s child_pid=%s child_alive=%s child_detached=%s child_witnessed=%s returned_at=%s child_stat=%s child_beat=%s test_sid=%s wrapper_pid=%s wrapper_gone=%s wrapper_stat=%s kimi_started=%s envelope_ok=%s out=%s\n' \
    "$rc" "$escaped_elapsed" "$escaped_watchdog_fired" "$escaped_child_pid" "$escaped_child_alive" "$escaped_child_detached" "$escaped_child_witnessed" "$escaped_returned_at" "[$escaped_child_stat]" "[$escaped_child_beat]" "$escaped_test_sid" "$escaped_wrapper_pid" "$escaped_wrapper_gone" "[$escaped_wrapper_stat]" \
    "$([ -e "$WORK/state/kimi_timeout" ] && printf yes || printf no)" "$escaped_envelope_ok" "$out" >&2
fi
check "an escaped descendant holding reviewer pipes cannot block the terminal envelope" \
  '[ "$rc" = 2 ] && [ "$escaped_child_detached" = 1 ] && [ "$escaped_child_witnessed" = 1 ] && [ "$escaped_watchdog_fired" = 0 ] && [ "$escaped_wrapper_gone" = 1 ] && [ ! -e "$WORK/state/kimi_timeout" ] && [ "$escaped_envelope_ok" = 1 ]'

reset_case passed_slow passed unavailable unavailable
out="$(run_challenge_gate --allow-fallback-egress --focus deadline-edge-verdict --total-timeout 16)"; rc=$?
check "controller headroom preserves a valid challenge verdict near the inner deadline" \
  '[ "$rc" = 0 ] && json_fields "$out" status=passed selected_client=claude'

reset_case passed unavailable unavailable
out="$(run_gate --total-timeout 4)"; rc=$?
check "an out-of-range cumulative budget fails before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input'

printf 'diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-c\n+d\n' >"$WORK/diff.patch"
reset_case passed unavailable unavailable
out="$(run_challenge_gate --challenge-budget 2 --challenge-index 2 --focus final-surface --review-chain-id long-task --autonomous-review-index 3 --prior-review-result-file "$WORK/chain-round-one.json" --prior-review-result-file "$WORK/chain-round-two.json")"; rc=$?
check "a changed third candidate reaches the last Agent round without resetting budget" \
  '[ "$rc" = 0 ] && json_fields "$out" review_chain_tracked=true review_chain_id=long-task autonomous_review_index=3 autonomous_reviews_remaining=0 autonomous_review_allowed=false prior_challenge_focuses.0=corrected-path'
printf '%s\n' "$out" >"$WORK/chain-final.json"

reset_case passed unavailable unavailable
out="$(run_completion_gate --challenge-budget 2 --completion-review-result-file "$WORK/chain-final.json")"; rc=$?
check "completion preserves the verified tracked review-chain evidence" \
  '[ "$rc" = 0 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" mode=complete status=passed review_chain_tracked=true review_chain_id=long-task autonomous_review_budget=3 autonomous_review_index=3 autonomous_reviews_remaining=0 autonomous_review_allowed=false prior_challenge_focuses.0=corrected-path completion_gated=false'

reset_case findings unavailable unavailable
out="$(run_challenge_gate --challenge-budget 2 --challenge-index 2 --focus final-findings --review-chain-id long-task --autonomous-review-index 3 --prior-review-result-file "$WORK/chain-round-one.json" --prior-review-result-file "$WORK/chain-round-two.json")"; rc=$?
check "findings in the last tracked Agent round return to a post-budget checkpoint" \
  '[ "$rc" = 0 ] && json_fields "$out" status=findings review_chain_tracked=true autonomous_review_index=3 autonomous_reviews_remaining=0 autonomous_review_allowed=false human_decision_required=true review_state=post_review_budget findings_require_implementer_self_review=true next_action=triage_findings_and_continue_independent_work self_review_gate.required=true self_review_gate.required_triggers.0=findings_returned self_review_gate.required_triggers.1=post_review_budget_checkpoint self_review_gate.blocks.0=external_review self_review_gate.allowed_next_actions.2=continue_independent_work'
# Round 1 of this chain also returned findings, so this is the second one: the rule the
# trigger carries is about the RECURRENCE, and the agent reads it here rather than in a
# skill it never loads while inside the chain.
check "a second findings round in one chain raises the design check" \
  '[ "$rc" = 0 ] && json_fields "$out" self_review_gate.required_triggers.2=recurring_findings_design_check && grep -q decide_keep_delete_narrow_replace <<<"$out"'

reset_case passed unavailable unavailable
out="$(run_challenge_gate --challenge-budget 2 --challenge-index 1 --focus missing-history --review-chain-id long-task --autonomous-review-index 2)"; rc=$?
check "a tracked Agent round rejects omitted prior results before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid'

# In a tracked chain the challenge index is not free: the chain requires
# autonomous_review_index == challenge_index + 1, so an omitted flag has exactly
# one legal value to resolve to, and a chain declared as Agent round 1 still has
# none.
reset_case passed unavailable unavailable
out="$(challenge_gate_no_index --challenge-budget 2 --focus derived-tracked --review-chain-id long-task --autonomous-review-index 2 --prior-review-result-file "$WORK/chain-round-one.json")"; rc=$?
check "a tracked challenge derives its index from the Agent review index" \
  '[ "$rc" = 0 ] && json_fields "$out" review_chain_tracked=true autonomous_review_index=2 challenge_index=1'

reset_case passed unavailable unavailable
out="$(challenge_gate_no_index --challenge-budget 2 --focus derived-tracked-last --review-chain-id long-task --autonomous-review-index 3 --prior-review-result-file "$WORK/chain-round-one.json" --prior-review-result-file "$WORK/chain-round-two.json")"; rc=$?
check "the derived tracked index follows the Agent review index past the first challenge" \
  '[ "$rc" = 0 ] && json_fields "$out" autonomous_review_index=3 challenge_index=2'

reset_case passed unavailable unavailable
out="$(challenge_gate_no_index --challenge-budget 2 --focus derived-round-one --review-chain-id long-task --autonomous-review-index 1)"; rc=$?
check "a tracked challenge declared as Agent round 1 still fails on the derived index" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input'

reset_case passed unavailable unavailable
out="$(run_challenge_gate --challenge-budget 2 --challenge-index 1 --focus changed-chain --review-chain-id renamed-task --autonomous-review-index 2 --prior-review-result-file "$WORK/chain-round-one.json")"; rc=$?
check "renaming the review chain cannot reset a consumed Agent round" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid'

reset_case passed unavailable unavailable
out="$(run_challenge_gate --challenge-budget 2 --challenge-index 2 --focus fourth-round --review-chain-id long-task --autonomous-review-index 4 --prior-review-result-file "$WORK/chain-round-one.json" --prior-review-result-file "$WORK/chain-round-two.json")"; rc=$?
check "an Agent review beyond its configured chain budget is rejected" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid'

reset_case passed unavailable unavailable
max_five_round_one="$(run_gate --challenge-budget 4 --review-chain-id max-five-task --autonomous-review-index 1)"; max_five_round_one_rc=$?
printf '%s\n' "$max_five_round_one" >"$WORK/max-five-round-one.json"
check "a caller may configure four challenges after the initial Agent review" \
  '[ "$max_five_round_one_rc" = 0 ] && json_fields "$max_five_round_one" autonomous_review_budget=5 autonomous_review_index=1 autonomous_reviews_remaining=4 autonomous_review_allowed=true'

reset_case passed unavailable unavailable
out="$(run_gate --challenge-budget 1 --review-chain-id per-budget-bound --autonomous-review-index 5)"; rc=$?
check "the tracked index is bounded by this invocation's challenge budget" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && [ "$(printf "%s" "$out" | python3 -c "import json,sys; print(json.load(sys.stdin).get(\"reason\"))")" = "a tracked Agent review requires --autonomous-review-index between 1 and 2" ] && json_fields "$out" reason_code=review_chain_invalid'

reset_case passed unavailable unavailable
max_five_round_two="$(run_challenge_gate --challenge-budget 4 --challenge-index 1 --focus max-five-one --review-chain-id max-five-task --autonomous-review-index 2 --prior-review-result-file "$WORK/max-five-round-one.json")"; max_five_round_two_rc=$?
printf '%s\n' "$max_five_round_two" >"$WORK/max-five-round-two.json"
reset_case passed unavailable unavailable
max_five_round_three="$(run_challenge_gate --challenge-budget 4 --challenge-index 2 --focus max-five-two --review-chain-id max-five-task --autonomous-review-index 3 --prior-review-result-file "$WORK/max-five-round-one.json" --prior-review-result-file "$WORK/max-five-round-two.json")"; max_five_round_three_rc=$?
printf '%s\n' "$max_five_round_three" >"$WORK/max-five-round-three.json"
reset_case passed unavailable unavailable
max_five_round_four="$(run_challenge_gate --challenge-budget 4 --challenge-index 3 --focus max-five-three --review-chain-id max-five-task --autonomous-review-index 4 --prior-review-result-file "$WORK/max-five-round-one.json" --prior-review-result-file "$WORK/max-five-round-two.json" --prior-review-result-file "$WORK/max-five-round-three.json")"; max_five_round_four_rc=$?
printf '%s\n' "$max_five_round_four" >"$WORK/max-five-round-four.json"
reset_case passed unavailable unavailable
max_five_round_five="$(run_challenge_gate --challenge-budget 4 --challenge-index 4 --focus max-five-four --review-chain-id max-five-task --autonomous-review-index 5 --prior-review-result-file "$WORK/max-five-round-one.json" --prior-review-result-file "$WORK/max-five-round-two.json" --prior-review-result-file "$WORK/max-five-round-three.json" --prior-review-result-file "$WORK/max-five-round-four.json")"; max_five_round_five_rc=$?
printf '%s\n' "$max_five_round_five" >"$WORK/max-five-round-five.json"
if [ "$max_five_round_two_rc" != 0 ] || [ "$max_five_round_three_rc" != 0 ] || [ "$max_five_round_four_rc" != 0 ] || [ "$max_five_round_five_rc" != 0 ]; then
  printf 'max-five diagnostic: rc=%s/%s/%s/%s round2=%s round3=%s round4=%s round5=%s\n' \
    "$max_five_round_two_rc" "$max_five_round_three_rc" "$max_five_round_four_rc" "$max_five_round_five_rc" \
    "$max_five_round_two" "$max_five_round_three" "$max_five_round_four" "$max_five_round_five" >&2
fi
check "one tracked Agent chain reaches five total external review rounds" \
  '[ "$max_five_round_two_rc" = 0 ] && [ "$max_five_round_three_rc" = 0 ] && [ "$max_five_round_four_rc" = 0 ] && [ "$max_five_round_five_rc" = 0 ] && json_fields "$max_five_round_five" autonomous_review_budget=5 autonomous_review_index=5 autonomous_reviews_remaining=0 autonomous_review_allowed=false prior_challenge_focuses.2=max-five-three next_action=deep_self_review_before_completion'

reset_case passed unavailable unavailable
out="$(run_completion_gate --challenge-budget 4 --completion-review-result-file "$WORK/max-five-round-five.json")"; rc=$?
check "completion accepts the fifth exact-candidate Agent round" \
  '[ "$rc" = 0 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" mode=complete status=passed autonomous_review_budget=5 autonomous_review_index=5 autonomous_reviews_remaining=0 completion_gated=false'

reset_case passed unavailable unavailable
out="$(run_challenge_gate --challenge-budget 4 --challenge-index 5 --focus max-five-overflow --review-chain-id max-five-task --autonomous-review-index 6 --prior-review-result-file "$WORK/max-five-round-one.json" --prior-review-result-file "$WORK/max-five-round-two.json" --prior-review-result-file "$WORK/max-five-round-three.json" --prior-review-result-file "$WORK/max-five-round-four.json" --prior-review-result-file "$WORK/max-five-round-five.json")"; rc=$?
check "a sixth Agent review is rejected before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=review_chain_invalid'

printf 'diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n' >"$WORK/diff.patch"

reset_case passed unavailable unavailable
out="$(run_gate --challenge-budget 5)"; rc=$?
check "Agent challenge budget above four fails closed before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
  --implementer-family openai --review-plan-file "$WORK/incomplete-plan.json")"; rc=$?
check "incomplete owner-guided self-review fails before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=self_review_incomplete self_review_gate.required=true self_review_gate.required_triggers.0=before_external_review self_review_gate.blocks.0=external_review self_review_gate.blocks.1=completion_claim self_review_gate.allowed_next_actions.0=deep_self_review self_review_gate.allowed_next_actions.1=continue_implementation'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
  --implementer-family openai --review-plan-file "$WORK/placeholder-plan.json")"; rc=$?
check "placeholder self-review conclusions fail before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=self_review_incomplete'

reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
  --implementer-family openai --review-plan-file "$WORK/placeholder-evidence-plan.json")"; rc=$?
check "placeholder evidence results fail before provider execution" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=self_review_incomplete'

for low_information_plan in low-information-self-review-plan low-information-evidence-plan; do
  reset_case passed unavailable unavailable
  out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
    --mode review --cwd "$WORK/repo" --diff-file "$WORK/diff.patch" \
    --implementer-family openai --review-plan-file "$WORK/$low_information_plan.json")"; rc=$?
  check "$low_information_plan fails before provider execution" \
    '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=self_review_incomplete'
done

reset_case quota spoof_controller unavailable
out="$(run_gate --allow-fallback-egress)"; rc=$?
check "reviewer cannot self-report controller-owned stage or coverage fields" \
  '[ "$rc" = 0 ] && json_fields "$out" stage=build review_depth=build owner_selection_source=implementer-declared selected_skills.0=code-review self_review_gate.required=true self_review_gate.required_triggers.0=before_completion_claim && [ "$(printf "%s" "$out" | python3 -c "import json,sys; print(len(json.load(sys.stdin).get(\"reviewed_skills\", [])))")" = 0 ] && ! grep -q spoofed <<<"$out"'

rm -rf "$WORK/repo/skills"
init_git_from_template "$WORK/repo"
(
  cd "$WORK/repo"
  printf 'before\n' >tracked.txt
  git add tracked.txt
  git commit -q -m initial
  printf 'after\n' >tracked.txt
  printf 'new\n' >untracked.txt
)
reset_case passed unavailable unavailable
out="$(run_base_gate --allow-fallback-egress)"; rc=$?
check "base packet freezes tracked and untracked changes once" \
  '[ "$rc" = 0 ] && grep -q tracked.txt "$WORK/state/claude_packet" && grep -q untracked.txt "$WORK/state/claude_packet" && grep -q "Untracked files" "$WORK/state/claude_packet"'

# A review quotes the repository's own contract files after the candidate: the
# tracked AGENTS.override.md-or-AGENTS.md, CLAUDE.md and .claude/CLAUDE.md of
# every directory from the root down to a changed path, root first. Untracked
# and CLAUDE.local.md files are personal and never quoted; a file off every
# changed path is not quoted; a linked file is omitted, not followed.
contract_repo="$WORK/contract-repo"
rm -rf "$contract_repo"
init_git_from_template "$contract_repo"
mkdir -p "$contract_repo/sub/deep" "$contract_repo/other" "$contract_repo/.claude" \
  "$contract_repo/linked" "$contract_repo/big"
(
  cd "$contract_repo"
  printf 'root agents rule\n' >AGENTS.md
  printf 'root claude rule\n' >.claude/CLAUDE.md
  printf 'personal note must not egress\n' >CLAUDE.local.md
  printf 'sub override rule\n' >sub/AGENTS.override.md
  printf 'sub shadowed rule\n' >sub/AGENTS.md
  printf 'sub claude rule\n' >sub/CLAUDE.md
  printf 'other rule\n' >other/AGENTS.md
  ln -s ../AGENTS.md linked/AGENTS.md
  python3 -c 'print("x" * 40000)' >big/AGENTS.md
  for dir in sub/deep other linked big; do printf 'before\n' >"$dir/code.txt"; done
  printf 'before\n' >.claude/notes.txt
  git add -A
  git commit -q -m initial
  printf 'untracked rule\n' >sub/deep/CLAUDE.md
  printf 'after\n' >sub/deep/code.txt
)
run_contract_gate() {
  REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
    --cwd "$contract_repo" --base HEAD --implementer-family openai \
    --review-plan-file "$WORK/review-plan.json" --allow-fallback-egress "$@"
}
contract_packet_check() { # <result json> <expected quoted paths, comma-joined> <coverage>
  JSON_PAYLOAD="$1" python3 - "$WORK/state/claude_packet" "$WORK/state/claude_profile" "$2" "$3" <<'PY' 2>&1
import hashlib, json, os, re, sys
result = json.loads(os.environ["JSON_PAYLOAD"])
packet = open(sys.argv[1], "rb").read()
profile = json.load(open(sys.argv[2], encoding="utf-8"))
expected = [item for item in sys.argv[3].split(",") if item]
quoted = re.findall(rb"^CCL_REPOSITORY_CONTRACT_[0-9a-f]{24}_BEGIN (.+)$", packet, re.M)
assert [item.decode() for item in quoted] == expected, quoted
assert b"personal note must not egress" not in packet
assert hashlib.sha256(packet[: profile["candidate_bytes"]]).hexdigest() == result["candidate_sha256"]
assert result["packet_sha256"] != result["candidate_sha256"]
assert b"CCL_REPOSITORY_CONTRACT_" not in packet[: profile["candidate_bytes"]]
concerns = [item["id"] for item in profile["required_concerns"]]
assert "repository_contract" in concerns, concerns
contract = result["repository_contract"]
assert contract["coverage"] == sys.argv[4], contract
assert [item["path"] for item in contract["files"]] == expected, contract
print("contract_packet_ok")
PY
}
reset_case passed unavailable unavailable
out="$(run_contract_gate --mode review)"; rc=$?
check "review quotes the tracked contract files governing the changed path, root first" \
  '[ "$rc" = 0 ] && contract_packet_check "$out" "AGENTS.md,.claude/CLAUDE.md,sub/AGENTS.override.md,sub/CLAUDE.md" complete | grep -qx contract_packet_ok'
# A reviewer given only the implementer's restatement checks that reading of the
# goal; the compatibility lens asks for scope against the requester's own words,
# and does not ask to drop a pre-existing-risk fix the request covers.
check "the compatibility concern checks scope against the requester's own words" \
  'python3 -c "import json,sys; p=json.load(open(sys.argv[1])); d={c[\"id\"]: c[\"description\"] for c in p[\"required_concerns\"]}; assert \"own words\" in d[\"compatibility\"] and \"does not need\" in d[\"compatibility\"] and \"request does not cover and the change does not expose or worsen\" in d[\"compatibility\"], d[\"compatibility\"]" "$WORK/state/claude_profile"'

printf 'after\n' >"$contract_repo/linked/code.txt"
printf 'after\n' >"$contract_repo/big/code.txt"
# A change under .claude/ reaches .claude/CLAUDE.md twice (root and .claude/);
# the expected list below admits it once.
printf 'after\n' >"$contract_repo/.claude/notes.txt"
reset_case passed unavailable unavailable
out="$(run_contract_gate --mode review)"; rc=$?
check "a linked or oversized contract file is omitted and reported, never followed or failed on" \
  '[ "$rc" = 0 ] && contract_packet_check "$out" "AGENTS.md,.claude/CLAUDE.md,sub/AGENTS.override.md,sub/CLAUDE.md" partial | grep -qx contract_packet_ok && json_fields "$out" repository_contract.omitted.0.path=big/AGENTS.md repository_contract.omitted.0.reason=size_budget repository_contract.omitted.1.path=linked/AGENTS.md repository_contract.omitted.1.reason=unreadable'

reset_case passed unavailable unavailable
out="$(run_contract_gate --mode challenge --challenge-budget 1 --challenge-index 1 --focus "contract rules")"; rc=$?
check "a challenge keeps its focus: no contract section and no contract concern" \
  '[ "$rc" = 0 ] && ! grep -q CCL_REPOSITORY_CONTRACT_ "$WORK/state/claude_packet" && python3 -c "import json,sys; p=json.load(open(sys.argv[1])); assert p[\"repository_contract\"] is None and all(c[\"id\"] != \"repository_contract\" for c in p[\"required_concerns\"])" "$WORK/state/claude_profile" && json_fields "$out" repository_contract=None'

receipt_file="$contract_repo/.git/ccl-code-review/last-review.json"
check "a conclusive run leaves a local receipt of the HEAD it reviewed, outside the tree" \
  '[ "$rc" = 0 ] && [ -f "$receipt_file" ] && [ "$(jq -r .head "$receipt_file")" = "$(git -C "$contract_repo" rev-parse HEAD)" ] && [ "$(jq -r .worktree_clean "$receipt_file")" = false ] && [ "$(jq -r .mode "$receipt_file")" = challenge ]'

cp "$receipt_file" "$WORK/receipt-before"
reset_case passed unavailable unavailable
out="$(run_contract_gate --mode challenge --challenge-budget 1 --challenge-index 1)"; rc=$?
check "an inconclusive run leaves the last receipt untouched" \
  '[ "$rc" = 2 ] && cmp -s "$receipt_file" "$WORK/receipt-before"'

# Slice 6, A3 (D2): a stop that may hide a finding replaces a passed receipt
# for the same HEAD with an inconclusive one, and the count is carried. Both
# concern-evidence returns: malformed per-concern conclusions (Claude) and an
# explicit concern_evidence flag (Kimi, after Claude's quota).
contract_head="$(git -C "$contract_repo" rev-parse HEAD)"
for concern_case in "partial_coverage passed unavailable" "quota concern_cascade passed"; do
  printf '{"mode":"review","status":"passed","head":"%s","worktree_clean":false,"conclusive_runs":4}\n' \
    "$contract_head" >"$receipt_file"
  # shellcheck disable=SC2086 # the case names three behaviors
  reset_case $concern_case
  out="$(run_contract_gate --mode review)"; rc=$?
  check "a concern stop ($concern_case) replaces a passed receipt with an inconclusive one" \
    '[ "$rc" = 2 ] && json_fields "$out" reason_code=invalid_model_output && [ "$(jq -r .status "$receipt_file")" = inconclusive ] && [ "$(jq -r .conclusive_runs "$receipt_file")" = 4 ] && [ "$(jq -r .head "$receipt_file")" = "$contract_head" ]'
done

# Slice 6, A3 (D2): validated findings that arrive after the gate's deadline
# are reported as gate_timeout with unbound_findings; they replace a passed
# receipt too. The controller's clock jumps past the deadline once the
# reviewer has run, so the late branch is taken deterministically.
printf '{"mode":"review","status":"passed","head":"%s","worktree_clean":false,"conclusive_runs":4}\n' \
  "$contract_head" >"$receipt_file"
reset_case findings unavailable unavailable
late_out="$(REVIEW_GATE_TEST_STATE="$WORK/state" python3 - "$WORK/harness/scripts/review_gate.py" \
  --mode review --cwd "$contract_repo" --base HEAD --implementer-family openai \
  --review-plan-file "$WORK/review-plan.json" --allow-fallback-egress <<'PY' 2>/dev/null
import importlib.util, os, sys, time
path = sys.argv[1]
spec = importlib.util.spec_from_file_location("ccl_late_gate", path)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
ran = os.path.join(os.environ["REVIEW_GATE_TEST_STATE"], "client_sequence")
class Clock:
    def __getattr__(self, name):
        return getattr(time, name)
    @staticmethod
    def monotonic():
        return time.monotonic() + (10 ** 6 if os.path.exists(ran) else 0)
gate.time = Clock()
sys.exit(gate.main(sys.argv[2:]))
PY
)"; rc=$?
check "late findings at the gate deadline replace a passed receipt with an inconclusive one" \
  '[ "$rc" = 2 ] && json_fields "$late_out" reason_code=gate_timeout unbound_findings.0.severity=P1 && [ "$(jq -r .status "$receipt_file")" = inconclusive ] && [ "$(jq -r .conclusive_runs "$receipt_file")" = 4 ]'

# The receipt directory swapped for a link: the write is refused, never followed.
mkdir -p "$WORK/receipt-target"
rm -rf "$contract_repo/.git/ccl-code-review"
ln -s "$WORK/receipt-target" "$contract_repo/.git/ccl-code-review"
reset_case passed unavailable unavailable
out="$(run_contract_gate --mode challenge --challenge-budget 1 --challenge-index 1 --focus "contract rules")"; rc=$?
check "a linked receipt directory is never written through" \
  '[ "$rc" = 0 ] && [ -L "$contract_repo/.git/ccl-code-review" ] && [ -z "$(ls -A "$WORK/receipt-target")" ]'
rm -f "$contract_repo/.git/ccl-code-review"

anchor_out="$(PYTHONPATH="$WORK/harness/scripts" python3 - <<'PY' 2>&1
import review_gate
a = {"git_dir": "/g", "head": "a" * 40, "worktree_clean": True}
b = dict(a, head="b" * 40)
c = dict(a, worktree_clean=False)
assert review_gate.stable_review_anchor(a, dict(a)) == a
assert review_gate.stable_review_anchor(a, b) is None
assert review_gate.stable_review_anchor(a, c) is None
assert review_gate.stable_review_anchor(None, a) is None
print("anchor_stability_ok")
PY
)"
check "a freeze that straddles a HEAD or cleanliness change records nothing" \
  '[ "$anchor_out" = anchor_stability_ok ]'

# A bare --diff-file packet may cover less than HEAD, so it records no receipt.
git -C "$contract_repo" diff HEAD >"$WORK/contract.patch"
rm -rf "$contract_repo/.git/ccl-code-review"
reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --cwd "$contract_repo" --diff-file "$WORK/contract.patch" --implementer-family openai \
  --review-plan-file "$WORK/review-plan.json" --allow-fallback-egress)"; rc=$?
check "a bare --diff-file review records no receipt" \
  '[ "$rc" = 0 ] && json_fields "$out" status=passed && [ ! -e "$contract_repo/.git/ccl-code-review" ]'

# The continuation checkpoint is counted, not remembered: the receipt carries the
# worktree's conclusive review runs, and the sixth (the first review plus five
# renewed runs) brings the checkpoint into the gate's own output.
counting_out="$(PYTHONPATH="$WORK/harness/scripts" python3 - "$WORK" <<'PY' 2>&1
import json, os, sys, review_gate
root = os.path.realpath(os.path.join(sys.argv[1], "run-count"))
gd = os.path.join(root, "gitdir")
os.makedirs(gd)
st = os.stat(gd)
anchor = {"git_dir": gd, "git_dir_identity": [st.st_dev, st.st_ino], "head": "a" * 40, "worktree_clean": True}
receipt_path = os.path.join(gd, "ccl-code-review", "last-review.json")
runs = [review_gate.record_local_review(anchor, {"mode": mode, "status": "findings"})["conclusive_runs"]
        for mode in ["review", "challenge", "review", "complete", "review", "review", "challenge"]]
assert runs == [1, 2, 3, 3, 4, 5, 6], runs
first = json.load(open(receipt_path))["first_recorded_at"]
assert review_gate.continuation_checkpoint(5, first) is None
assert review_gate.continuation_checkpoint(True, first) is None
cp = review_gate.continuation_checkpoint(6, first)
assert cp["conclusive_review_runs"] == 6 and cp["first_review_recorded_at"] == first, cp
assert any("narrowed or removed" in step for step in cp["before_next_run"]), cp
assert any("own words" in step for step in cp["before_next_run"]), cp
# A receipt written before the count existed still proves one run.
json.dump({"mode": "review", "recorded_at": "2026-01-01T00:00:00Z"}, open(receipt_path, "w"))
receipt = review_gate.record_local_review(anchor, {"mode": "review"})
assert receipt["conclusive_runs"] == 2 and receipt["first_recorded_at"] == "2026-01-01T00:00:00Z", receipt
# Corrupt or hostile prior values restart the count; they never cost the new receipt.
for bad in ["not json", json.dumps({"conclusive_runs": True, "mode": "complete"}),
            json.dumps({"conclusive_runs": -3}), json.dumps([1]), "x" * 70000]:
    open(receipt_path, "w").write(bad)
    receipt = review_gate.record_local_review(anchor, {"mode": "review"})
    assert receipt is not None and receipt["conclusive_runs"] == 1, (bad[:20], receipt)
# A prior receipt that is a link is never read through, and the write replaces the link.
target = os.path.join(root, "elsewhere.json")
json.dump({"conclusive_runs": 40, "mode": "review"}, open(target, "w"))
os.unlink(receipt_path)
os.symlink(target, receipt_path)
receipt = review_gate.record_local_review(anchor, {"mode": "review"})
assert receipt is not None and receipt["conclusive_runs"] == 1 and not os.path.islink(receipt_path), receipt
assert json.load(open(target))["conclusive_runs"] == 40
# A prior receipt the parser cannot finish (nesting too deep) is invalid, never fatal.
real_loads = review_gate.json.loads
def too_deep(*args, **kwargs):
    raise RecursionError("maximum recursion depth exceeded")
review_gate.json.loads = too_deep
open(receipt_path, "w").write("[" * 30000 + "]" * 30000)
receipt = review_gate.record_local_review(anchor, {"mode": "review"})
review_gate.json.loads = real_loads
assert receipt is not None and receipt["conclusive_runs"] == 1, receipt
# Overlapping completions cannot lose an increment because the whole
# read-increment-replace runs under an exclusive lock on the receipt directory.
# Checked where it matters, not by racing writers: when the controller opens the
# prior receipt and when it replaces it, a second open of that directory cannot
# take even a shared lock, and no lock call falls between the two, so the lock
# is never released or changed in between.
import fcntl
receipt_dir = os.path.join(gd, "ccl-code-review")
# The controller writes through review_receipt.py; its os and fcntl are the
# process-wide modules, so the watchers below see its calls.
receipts = review_gate.load_review_receipt()
real_open, real_replace, real_flock = receipts.os.open, receipts.os.replace, receipts.fcntl.flock
def exclusively_locked():
    probe = real_open(receipt_dir, os.O_RDONLY | os.O_DIRECTORY)
    try:
        real_flock(probe, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    finally:
        os.close(probe)
    return False
seen = []
def watched_open(path, flags, *args, **kwargs):
    if path == receipts.FILE and not flags & (os.O_WRONLY | os.O_RDWR):
        seen.append(("read", exclusively_locked()))
    return real_open(path, flags, *args, **kwargs)
def watched_replace(src, dst, *args, **kwargs):
    if dst == receipts.FILE:
        seen.append(("replace", exclusively_locked()))
    return real_replace(src, dst, *args, **kwargs)
def watched_flock(fd, operation):
    seen.append(("flock", operation))
    return real_flock(fd, operation)
with open(receipt_path, "w") as handle:
    json.dump({"mode": "review", "conclusive_runs": 40, "first_recorded_at": "2026-01-01T00:00:00Z"}, handle)
receipts.os.open, receipts.os.replace, receipts.fcntl.flock = watched_open, watched_replace, watched_flock
try:
    receipt = review_gate.record_local_review(anchor, {"mode": "challenge"})
finally:
    receipts.os.open, receipts.os.replace, receipts.fcntl.flock = real_open, real_replace, real_flock
kinds = [kind for kind, _ in seen]
assert kinds.count("read") == 1 and kinds.count("replace") == 1, seen
read_at, replace_at = kinds.index("read"), kinds.index("replace")
assert read_at < replace_at and seen[read_at][1] and seen[replace_at][1], seen
assert "flock" not in kinds[read_at:replace_at], seen
stored = json.load(open(receipt_path))
assert stored == receipt and stored["conclusive_runs"] == 41, (stored, receipt)
assert stored["first_recorded_at"] == "2026-01-01T00:00:00Z", stored
print("run_count_ok")
PY
)"
check "conclusive review runs are counted per worktree; the checkpoint starts at the sixth" \
  '[ "$counting_out" = run_count_ok ]'

mkdir -p "$contract_repo/.git/ccl-code-review"
printf '{"mode":"review","conclusive_runs":5,"first_recorded_at":"2026-01-01T00:00:00Z"}\n' >"$receipt_file"
reset_case passed unavailable unavailable
out="$(run_contract_gate --mode review)"; rc=$?
check "the sixth conclusive run carries the continuation checkpoint in the gate output" \
  '[ "$rc" = 0 ] && json_fields "$out" continuation_checkpoint.conclusive_review_runs=6 continuation_checkpoint.first_review_recorded_at=2026-01-01T00:00:00Z && [ "$(jq -r .conclusive_runs "$receipt_file")" = 6 ]'
printf '{"mode":"review","conclusive_runs":3}\n' >"$receipt_file"
reset_case passed unavailable unavailable
out="$(run_contract_gate --mode review)"; rc=$?
check "an earlier run carries no checkpoint" \
  '[ "$rc" = 0 ] && json_lacks "$out" continuation_checkpoint && [ "$(jq -r .conclusive_runs "$receipt_file")" = 4 ]'
rm -rf "$contract_repo/.git/ccl-code-review"

# The completion checkpoint is what the pull-request reminder reads as disposed:
# on the same whole-worktree candidate it replaces the review's receipt with a
# passed one; a checkpoint that fails leaves the receipt as it was.
reset_case passed unavailable unavailable
out="$(run_contract_gate --mode review)"; rc=$?
printf '%s\n' "$out" >"$WORK/contract-completion-review.json"
check "the review before a completion checkpoint records its own receipt" \
  '[ "$rc" = 0 ] && [ "$(jq -r .mode "$receipt_file")" = review ]'
reset_case passed unavailable unavailable
out="$(run_contract_gate --mode complete --completion-review-result-file "$WORK/contract-completion-review.json")"; rc=$?
check "a successful completion checkpoint records a passed receipt for the HEAD it bound" \
  '[ "$rc" = 0 ] && json_fields "$out" mode=complete status=passed && [ "$(jq -r .mode "$receipt_file")" = complete ] && [ "$(jq -r .status "$receipt_file")" = passed ] && [ "$(jq -r .head "$receipt_file")" = "$(git -C "$contract_repo" rev-parse HEAD)" ]'
cp "$receipt_file" "$WORK/receipt-before-failed-completion"
reset_case passed unavailable unavailable
out="$(run_contract_gate --mode complete --review-plan-file "$WORK/changed-review-plan.json" --completion-review-result-file "$WORK/contract-completion-review.json")"; rc=$?
check "a failed completion checkpoint leaves the receipt untouched" \
  '[ "$rc" = 2 ] && cmp -s "$receipt_file" "$WORK/receipt-before-failed-completion"'

swap_out="$(PYTHONPATH="$WORK/harness/scripts" python3 - "$WORK" <<'PY' 2>&1
import os, sys, review_gate
root = os.path.realpath(os.path.join(sys.argv[1], "gitdir-swap"))
os.makedirs(root)
def anchor_for(path):
    st = os.stat(path)
    return {"git_dir": path, "git_dir_identity": [st.st_dev, st.st_ino], "head": "a" * 40, "worktree_clean": True}
def receipt_under(path):
    return os.path.exists(os.path.join(path, "ccl-code-review", "last-review.json"))
result = {"mode": "review", "status": "passed"}
# A different directory swapped in under the anchored path.
git_dir, other = os.path.join(root, "gitdir"), os.path.join(root, "other")
os.mkdir(git_dir)
anchor = anchor_for(git_dir)
os.rename(git_dir, os.path.join(root, "moved"))
os.mkdir(other)
os.symlink(other, git_dir)
review_gate.record_local_review(anchor, result)
assert not receipt_under(other), "wrote through a swapped git directory"
# The same directory relocated into a tree, its old path now a link to it.
original = os.path.join(root, "original")
os.mkdir(original)
anchor = anchor_for(original)
tree = os.path.join(root, "worktree")
os.mkdir(tree)
os.rename(original, os.path.join(tree, "relocated"))
os.symlink(os.path.join(tree, "relocated"), original)
review_gate.record_local_review(anchor, result)
assert not receipt_under(os.path.join(tree, "relocated")), "followed a link to the relocated git directory"
# A parent component swapped for a link while the directory keeps its inode.
parent = os.path.join(root, "parent")
os.makedirs(os.path.join(parent, "gd"))
anchor = anchor_for(os.path.join(parent, "gd"))
os.rename(parent, os.path.join(root, "parent-moved"))
os.symlink(os.path.join(root, "parent-moved"), parent)
review_gate.record_local_review(anchor, result)
assert not receipt_under(os.path.join(root, "parent-moved", "gd")), "followed a linked parent"
# Control: an unchanged directory is written.
control = os.path.join(root, "control")
os.mkdir(control)
review_gate.record_local_review(anchor_for(control), result)
assert receipt_under(control), "control write missing"
print("gitdir_swap_ok")
PY
)"
check "a git directory swapped during the review is never written into" \
  '[ "$swap_out" = gitdir_swap_ok ]'

# Repeated failed rooted reads (a linked ancestor, a missing file) must not
# leave directory descriptors behind: every omitted contract file is one.
fd_out="$(PYTHONPATH="$WORK/harness/scripts" python3 - "$WORK" <<'PY' 2>&1
import os, sys, review_gate
root = os.path.realpath(os.path.join(sys.argv[1], "fd-leak"))
os.makedirs(os.path.join(root, "a", "b"))
os.makedirs(os.path.join(root, "target"))
os.symlink(os.path.join(root, "target"), os.path.join(root, "a", "linked"))
def attempt(relative):
    try:
        review_gate.read_bounded_regular_file(relative, root=root, label="probe", maximum=10,
                                              regular_error="irregular", oversized_error="big")
    except review_gate.GateError:
        pass
before = len(os.listdir("/dev/fd"))
for _ in range(50):
    attempt("a/b/missing.md")
    attempt("a/linked/AGENTS.md")
after = len(os.listdir("/dev/fd"))
assert after == before, (before, after)
print("fd_release_ok")
PY
)"
check "failed rooted reads release every directory descriptor" \
  '[ "$fd_out" = fd_release_ok ]'

# A tracked contract file whose ancestor became a link is omitted, and the
# linked target's text never reaches the packet.
(
  cd "$contract_repo"
  git add -A && git commit -q -m "settle earlier cases"
  mkdir anc hl && printf 'anc rule\n' >anc/AGENTS.md && printf 'before\n' >anc/code.txt
  printf 'hl rule\n' >hl/AGENTS.md && printf 'before\n' >hl/code.txt
  git add -A && git commit -q -m "add anc"
  ln hl/AGENTS.md "$WORK/hl-second-name.md" && printf 'after\n' >hl/code.txt
  mkdir -p "$WORK/outside-anc" && printf 'outside secret rule\n' >"$WORK/outside-anc/AGENTS.md"
  printf 'after\n' >"$WORK/outside-anc/code.txt"
  rm -rf anc && ln -s "$WORK/outside-anc" anc
)
# Base mode refuses an untracked link as a candidate outright, so the transient
# state is reached through a --diff-file packet that names the anc/ paths.
git -C "$contract_repo" diff HEAD -- anc hl >"$WORK/anc.patch"
reset_case passed unavailable unavailable
out="$(REVIEW_GATE_TEST_STATE="$WORK/state" "$WORK/harness/scripts/review_gate.sh" \
  --mode review --cwd "$contract_repo" --diff-file "$WORK/anc.patch" --implementer-family openai \
  --review-plan-file "$WORK/review-plan.json" --allow-fallback-egress)"; rc=$?
check "a contract file behind a linked ancestor or with a second hard link is omitted and never quoted" \
  '[ "$rc" = 0 ] && ! grep -q "outside secret rule" "$WORK/state/claude_packet" && printf "%s" "$out" | python3 -c "import json,sys; d=json.load(sys.stdin)[\"repository_contract\"]; assert {\"path\": \"anc/AGENTS.md\", \"reason\": \"unreadable\"} in d[\"omitted\"] and {\"path\": \"hl/AGENTS.md\", \"reason\": \"unreadable\"} in d[\"omitted\"], d" && ! grep -q "hl rule" "$WORK/state/claude_packet"'

# The explicit cwd is the only repository identity. Ambient Git variables must
# not redirect discovery, objects, refs, index, or worktree to a clean decoy.
git clone -q "$WORK/repo" "$WORK/git-env-decoy"
git -C "$WORK/git-env-decoy" config core.worktree "$WORK/git-env-decoy"
: >"$WORK/empty-grafts"
: >"$WORK/empty-shallow"

reset_case passed unavailable unavailable
out="$(GIT_DIR="$WORK/git-env-decoy/.git" run_base_gate --allow-fallback-egress)"; rc=$?
check "ambient GIT_DIR cannot redirect the base-mode packet to a clean decoy" \
  '[ "$rc" = 0 ] && grep -q tracked.txt "$WORK/state/claude_packet" && grep -q -- "+after" "$WORK/state/claude_packet"'

reset_case passed unavailable unavailable
out="$( \
  GIT_DIR="$WORK/git-env-decoy/.git" \
  GIT_WORK_TREE="$WORK/git-env-decoy" \
  GIT_IMPLICIT_WORK_TREE=1 \
  GIT_INDEX_FILE="$WORK/git-env-decoy/.git/index" \
  GIT_COMMON_DIR="$WORK/git-env-decoy/.git" \
  GIT_NAMESPACE=synthetic-clean \
  GIT_OBJECT_DIRECTORY="$WORK/git-env-decoy/.git/objects" \
  GIT_ALTERNATE_OBJECT_DIRECTORIES="$WORK/git-env-decoy/.git/objects" \
  GIT_CEILING_DIRECTORIES="$WORK/git-env-decoy" \
  GIT_DISCOVERY_ACROSS_FILESYSTEM=0 \
  GIT_GRAFT_FILE="$WORK/empty-grafts" \
  GIT_SHALLOW_FILE="$WORK/empty-shallow" \
  GIT_REPLACE_REF_BASE=refs/synthetic-replace \
  GIT_PREFIX=synthetic-prefix \
  GIT_QUARANTINE_PATH="$WORK/git-env-decoy/.git/objects" \
  run_base_gate --allow-fallback-egress
)"; rc=$?
check "ambient Git routing matrix cannot replace the requested repository" \
  '[ "$rc" = 0 ] && grep -q tracked.txt "$WORK/state/claude_packet" && grep -q -- "+after" "$WORK/state/claude_packet" && ! grep -q "$WORK/git-env-decoy" "$WORK/state/claude_packet"'

git_config_env_probe="$(
  GIT_CONFIG="$WORK/attacker.cfg" \
  GIT_CONFIG_GLOBAL="$WORK/attacker-global.cfg" \
  GIT_CONFIG_SYSTEM="$WORK/attacker-system.cfg" \
  GIT_CONFIG_NOSYSTEM=1 \
  GIT_CONFIG_COUNT=2 \
  GIT_CONFIG_PARAMETERS="'core.fsmonitor=$WORK/fake-fsmonitor.sh'" \
  GIT_CONFIG_KEY_0=core.worktree \
  GIT_CONFIG_VALUE_0="$WORK/git-env-decoy" \
  GIT_CONFIG_KEY_custom=include.path \
  GIT_CONFIG_VALUE_custom="$WORK/attacker-include.cfg" \
  GIT_TEMPLATE_DIR="$WORK/attacker-templates" \
  GIT_NO_REPLACE_OBJECTS=1 \
  GIT_GLOB_PATHSPECS=1 \
  GIT_NOGLOB_PATHSPECS=1 \
  GIT_LITERAL_PATHSPECS=1 \
  GIT_ICASE_PATHSPECS=1 \
  PYTHONPATH="$WORK/harness/scripts" python3 - <<'PY' 2>&1
import os

import review_gate

environment = review_gate.git_environment()
for key in (
    "GIT_CONFIG",
    "GIT_CONFIG_COUNT",
    "GIT_CONFIG_PARAMETERS",
    "GIT_CONFIG_KEY_0",
    "GIT_CONFIG_VALUE_0",
    "GIT_CONFIG_KEY_custom",
    "GIT_CONFIG_VALUE_custom",
    "GIT_TEMPLATE_DIR",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_GLOB_PATHSPECS",
    "GIT_NOGLOB_PATHSPECS",
    "GIT_LITERAL_PATHSPECS",
    "GIT_ICASE_PATHSPECS",
):
    assert key not in environment, (key, environment[key])
assert environment["GIT_CONFIG_GLOBAL"] == os.devnull
assert environment["GIT_CONFIG_SYSTEM"] == os.devnull
assert environment["GIT_CONFIG_NOSYSTEM"] == "1"
print("git_config_environment_clean")
PY
)"; git_config_env_rc=$?
check "base-mode Git environment removes fixed and indexed config injection variables" \
  '[ "$git_config_env_rc" = 0 ] && [ "$git_config_env_probe" = git_config_environment_clean ]'

cat >"$WORK/fake-fsmonitor.sh" <<'SH'
#!/bin/sh
: >"$REVIEW_FSMONITOR_MARKER"
printf '\n'
SH
chmod +x "$WORK/fake-fsmonitor.sh"
printf '[core]\n\tworktree = %s\n\tfsmonitor = %s\n' \
  "$WORK/git-env-decoy" "$WORK/fake-fsmonitor.sh" \
  >"$WORK/attacker-include.cfg"
printf '[include]\n\tpath = %s\n' "$WORK/attacker-include.cfg" \
  >"$WORK/attacker-root.cfg"

for config_env in GIT_CONFIG_GLOBAL GIT_CONFIG_SYSTEM; do
  rm -f "$WORK/fsmonitor-marker"
  reset_case passed unavailable unavailable
  out="$(
    export "$config_env=$WORK/attacker-root.cfg"
    REVIEW_FSMONITOR_MARKER="$WORK/fsmonitor-marker" \
      run_base_gate --allow-fallback-egress
  )"; rc=$?
  check "ambient $config_env include cannot route the worktree or execute fsmonitor" \
    '[ "$rc" = 0 ] && [ ! -e "$WORK/fsmonitor-marker" ] && grep -q -- "+after" "$WORK/state/claude_packet"'
done

for config_route in indexed parameters; do
  rm -f "$WORK/fsmonitor-marker"
  reset_case passed unavailable unavailable
  if [ "$config_route" = indexed ]; then
    out="$( \
      REVIEW_FSMONITOR_MARKER="$WORK/fsmonitor-marker" \
      GIT_CONFIG_COUNT=1 \
      GIT_CONFIG_KEY_0=include.path \
      GIT_CONFIG_VALUE_0="$WORK/attacker-include.cfg" \
      run_base_gate --allow-fallback-egress
    )"; rc=$?
  else
    out="$( \
      REVIEW_FSMONITOR_MARKER="$WORK/fsmonitor-marker" \
      GIT_CONFIG_PARAMETERS="'include.path=$WORK/attacker-include.cfg'" \
      run_base_gate --allow-fallback-egress
    )"; rc=$?
  fi
  check "ambient $config_route config cannot load executable Git configuration" \
    '[ "$rc" = 0 ] && [ ! -e "$WORK/fsmonitor-marker" ] && grep -q -- "+after" "$WORK/state/claude_packet"'
done

git -C "$WORK/repo" config include.path "$WORK/attacker-include.cfg"
rm -f "$WORK/fsmonitor-marker"
reset_case passed unavailable unavailable
out="$(REVIEW_FSMONITOR_MARKER="$WORK/fsmonitor-marker" \
  run_base_gate --allow-fallback-egress)"; rc=$?
check "repository-local include cannot execute fsmonitor during packet construction" \
  '[ "$rc" = 0 ] && [ ! -e "$WORK/fsmonitor-marker" ] && grep -q -- "+after" "$WORK/state/claude_packet"'
git -C "$WORK/repo" config --unset-all include.path

# Neither an ambient external-diff helper nor a repository-configured textconv
# may execute or replace the bytes in the tracked packet.
cat >"$WORK/fake-external-diff.sh" <<'SH'
#!/bin/sh
: >"$REVIEW_EXTERNAL_DIFF_MARKER"
exit 0
SH
chmod +x "$WORK/fake-external-diff.sh"
rm -f "$WORK/external-diff-marker"
reset_case passed unavailable unavailable
out="$( \
  REVIEW_EXTERNAL_DIFF_MARKER="$WORK/external-diff-marker" \
  GIT_EXTERNAL_DIFF="$WORK/fake-external-diff.sh" \
  GIT_DIFF_OPTS=--unified=0 \
  run_base_gate --allow-fallback-egress
)"; rc=$?
check "tracked packet disables ambient external diff execution and spoofing" \
  '[ "$rc" = 0 ] && [ ! -e "$WORK/external-diff-marker" ] && grep -q -- "-before" "$WORK/state/claude_packet" && grep -q -- "+after" "$WORK/state/claude_packet"'

printf '%s\n' 'tracked.txt diff=review-spoof' >"$WORK/repo/.gitattributes"
git -C "$WORK/repo" add .gitattributes
git -C "$WORK/repo" commit -q -m 'add synthetic diff driver fixture' -- .gitattributes
cat >"$WORK/fake-textconv.sh" <<'SH'
#!/bin/sh
: >"$REVIEW_TEXTCONV_MARKER"
printf '%s\n' normalized
SH
chmod +x "$WORK/fake-textconv.sh"
git -C "$WORK/repo" config diff.review-spoof.textconv "$WORK/fake-textconv.sh"
rm -f "$WORK/textconv-marker"
reset_case passed unavailable unavailable
out="$(REVIEW_TEXTCONV_MARKER="$WORK/textconv-marker" run_base_gate --allow-fallback-egress)"; rc=$?
check "tracked packet disables configured textconv execution and clean spoofing" \
  '[ "$rc" = 0 ] && [ ! -e "$WORK/textconv-marker" ] && grep -q -- "-before" "$WORK/state/claude_packet" && grep -q -- "+after" "$WORK/state/claude_packet"'
git -C "$WORK/repo" config --unset diff.review-spoof.textconv

ln -s tracked.txt "$WORK/repo/untracked-link.txt"
reset_case passed unavailable unavailable
out="$(run_base_gate --allow-fallback-egress)"; rc=$?
check "base mode rejects an untracked symlink instead of reviewing a non-exact placeholder" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input'
unlink "$WORK/repo/untracked-link.txt"

ln "$WORK/repo/tracked.txt" "$WORK/repo/untracked-hardlink.txt"
reset_case passed unavailable unavailable
out="$(run_base_gate --allow-fallback-egress)"; rc=$?
check "base mode rejects an untracked hardlink instead of omitting it" \
  '[ "$rc" = 2 ] && [ ! -e "$WORK/state/client_sequence" ] && json_fields "$out" reason_code=invalid_input'
unlink "$WORK/repo/untracked-hardlink.txt"

: >"$WORK/repo/empty-untracked.txt"
reset_case passed unavailable unavailable
out="$(run_base_gate --allow-fallback-egress)"; rc=$?
check "base mode binds an empty untracked file without a skipped placeholder" \
  '[ "$rc" = 0 ] && grep -q empty-untracked.txt "$WORK/state/claude_packet" && ! grep -qE "skipped|not shown as text diff" "$WORK/state/claude_packet"'
unlink "$WORK/repo/empty-untracked.txt"

untracked_exact_probe="$(PYTHONPATH="$WORK/harness/scripts" python3 - "$WORK" <<'PY' 2>&1
import os
import time
from pathlib import Path
import sys

import review_gate


root = Path(sys.argv[1]) / "untracked-exact-probe"
repo = root / "repo"
outside = root / "outside"
repo.mkdir(parents=True)
outside.mkdir()


def expect_rejected(fake_git_output, label):
    original = review_gate.git_output
    review_gate.git_output = fake_git_output
    try:
        try:
            review_gate.untracked_packet(repo, [], time.monotonic() + 5)
        except review_gate.GateError as exc:
            assert exc.reason_code == "invalid_input", (label, exc.reason_code)
            return exc
        raise AssertionError(f"{label} produced a placeholder instead of failing closed")
    finally:
        review_gate.git_output = original


gone = repo / "gone.txt"
gone.write_text("gone\n", encoding="utf-8")


def disappear_after_listing(repo_path, args, *unused, **kwargs):
    assert args[0] == "ls-files", args
    gone.unlink()
    return b"gone.txt\0"


expect_rejected(disappear_after_listing, "disappeared untracked path")

(outside / "escaped.txt").write_text("outside\n", encoding="utf-8")
(repo / "linked-parent").symlink_to(outside, target_is_directory=True)


def parent_symlink_listing(repo_path, args, *unused, **kwargs):
    assert args[0] == "ls-files", args
    return b"linked-parent/escaped.txt\0"


expect_rejected(parent_symlink_listing, "symlinked untracked parent")

fifo = repo / "fifo"
os.mkfifo(fifo)


def fifo_listing(repo_path, args, *unused, **kwargs):
    assert args[0] == "ls-files", args
    return b"fifo\0"


expect_rejected(fifo_listing, "untracked FIFO")
fifo.unlink()

nul = repo / "nul.bin"
nul.write_bytes(b"safe\0unsafe")


def nul_listing(repo_path, args, *unused, **kwargs):
    assert args[0] == "ls-files", args
    return b"nul.bin\0"


error = expect_rejected(nul_listing, "NUL-bearing untracked file")
assert "NUL-bearing" in error.reason, error.reason
nul.unlink()

non_utf8 = repo / "non-utf8.bin"
non_utf8.write_bytes(b"\xff")


def non_utf8_listing(repo_path, args, *unused, **kwargs):
    assert args[0] == "ls-files", args
    return b"non-utf8.bin\0"


error = expect_rejected(non_utf8_listing, "non-UTF-8 untracked file")
assert "non-UTF-8" in error.reason, error.reason
non_utf8.unlink()

accepted_control_paths = []
for label, relative in (
    ("tab", "tab\tname.txt"),
    ("newline", "line\nname.txt"),
    ("carriage-return", "carriage\rname.txt"),
    ("C0", "unit\x01name.txt"),
    ("DEL", "delete\x7fname.txt"),
    ("C1-NEL", "next\u0085line.txt"),
    ("line-separator", "line\u2028separator.txt"),
    ("paragraph-separator", "paragraph\u2029separator.txt"),
):
    control_path = repo / relative
    control_path.write_text("control path\n", encoding="utf-8")
    encoded_path = relative.encode("utf-8")

    def control_listing(repo_path, args, *unused, **kwargs):
        assert args[0] == "ls-files", args
        return encoded_path + b"\0"

    try:
        error = expect_rejected(control_listing, f"{label} untracked path")
    except AssertionError:
        accepted_control_paths.append(label)
    else:
        assert "control-character" in error.reason, error.reason
    finally:
        control_path.unlink()
assert not accepted_control_paths, accepted_control_paths

oversized = repo / "oversized.txt"
with oversized.open("wb") as handle:
    handle.truncate(review_gate.MAX_PACKET_BYTES + 1)


def oversized_listing(repo_path, args, *unused, **kwargs):
    assert args[0] == "ls-files", args
    return b"oversized.txt\0"


error = expect_rejected(oversized_listing, "oversized untracked file")
assert "exceeds" in error.reason, error.reason
oversized.unlink()

aggregate_a = repo / "aggregate-a.txt"
aggregate_b = repo / "aggregate-b.txt"
aggregate_a.write_bytes(b"a" * (review_gate.MAX_PACKET_BYTES // 2))
aggregate_b.write_bytes(b"b" * (review_gate.MAX_PACKET_BYTES // 2))


def aggregate_listing(repo_path, args, *unused, **kwargs):
    assert args[0] == "ls-files", args
    return b"aggregate-a.txt\0aggregate-b.txt\0"


error = expect_rejected(aggregate_listing, "aggregate untracked packet overflow")
assert "untracked review packet exceeds" in error.reason, error.reason
aggregate_a.unlink()
aggregate_b.unlink()

raced = repo / "raced.txt"
alternate = root / "alternate.txt"
backup = repo / "raced.before-swap"
raced.write_text("original-safe-bytes\n", encoding="utf-8")
alternate.write_text("alternate-link-bytes\n", encoding="utf-8")
calls = 0


def replace_before_old_diff(repo_path, args, *unused, **kwargs):
    global calls
    calls += 1
    if args[0] == "ls-files":
        return b"raced.txt\0"
    raced.rename(backup)
    raced.symlink_to(alternate)
    return b"diff --git a/raced.txt b/raced.txt\n+alternate-link-bytes\n"


original = review_gate.git_output
review_gate.git_output = replace_before_old_diff
try:
    packet = review_gate.untracked_packet(repo, [], time.monotonic() + 5)
finally:
    review_gate.git_output = original
    if raced.is_symlink():
        raced.unlink()
        backup.rename(raced)
assert b"original-safe-bytes" in packet, packet
assert b"alternate-link-bytes" not in packet, packet
assert calls == 1, "untracked bytes were reopened by git diff"

print("untracked_exact_inputs_ok")
PY
)"
untracked_exact_rc=$?
check "untracked unsafe types, bytes, sizes, races, and parent links fail closed" \
  '[ "$untracked_exact_rc" = 0 ] && [ "$untracked_exact_probe" = untracked_exact_inputs_ok ]'

check "owner selection source has one controller-owned definition" \
  '[ "$(grep -c '\''"implementer-declared"'\'' "$DIR/review_gate.py")" = 1 ]'

# The acceptance object for wrapper cleanup is a clean process table, not a green
# case: every case above can pass while a wrapper the controller failed to reap is
# still running. Read the ledger last, so a wrapper any case abandoned is named here
# instead of surviving the run silently.
# Settle first: the last cases' wrappers may still be tearing down when this line is
# reached, and flagging a process that is already exiting makes this check flaky
# rather than load-bearing (measured: one pid reported, already gone by the time the
# diagnostic below ran). The bound stays far under the fixture's own 300s hang bound,
# so a wrapper nobody reaped still fails here.
leaked_settle_deadline="$(( $(date +%s) + 10 ))"
while :; do
  leaked_wrappers="$(review_harness_pids_alive | tr '\n' ' ')"
  [ -z "$leaked_wrappers" ] && break
  [ "$(date +%s)" -ge "$leaked_settle_deadline" ] && break
  sleep 1
done
[ -z "$leaked_wrappers" ] || {
  printf 'leaked reviewer wrappers: %s\n' "$leaked_wrappers" >&2
  # One `ps` per pid: a space-separated list after a single -p relies on BSD operand
  # parsing and does not carry across ps implementations. Redirection ORDER is
  # load-bearing: `2>/dev/null >&2` points fd2 at /dev/null and then duplicates fd1 onto
  # THAT, sending the diagnostic to /dev/null — measured, three times, as a failure that
  # named pids it could not describe.
  for leaked_pid in $leaked_wrappers; do
    ps -o pid=,ppid=,etime=,stat=,command= -p "$leaked_pid" >&2 2>/dev/null || true
  done
}
check "the suite leaves no reviewer wrapper running" '[ -z "$leaked_wrappers" ]'

printf '%s\n' '----'
if [ "$fails" -eq 0 ]; then
  echo review_gate_tests_ok
else
  echo "$fails FAILURES"
  exit 1
fi
