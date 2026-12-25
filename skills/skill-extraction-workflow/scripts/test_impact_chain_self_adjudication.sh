#!/usr/bin/env bash
# 045: acceptance cases for the mechanical triggers on obligations that the judged party
# used to review itself (the Acceptance matrix in
# specs/045-self-adjudicated-obligation-trigger/plan.md).
#
# When round 044 withdrew overclaims, it turned several obligations into advisory items, and
# five challenges in a row returned the same class: the party that is bound states the entry
# condition itself, and **skipping leaves no absence that can be detected**. This suite pins
# that the absence can now be detected mechanically.
#
# Both triggers key on objective facts of the diff, not on the meaning of prose:
#   A  The routing surface changed (the frontmatter description of a SKILL.md, or
#      eval/routing-tasks.jsonl) => a register row of that owner must carry a bank-evidence
#      locator, or a downscoped token that is recorded.
#   B  An added register row with behavioral-evidence => it must carry a valid result-class.
#
# Every case that expects red must name WHICH refusal. rc alone is a weak oracle: red for an
# unrelated reason (a broken fixture, a broken anchor) is rc=1 too, and would be read as "this
# form is closed".
set -u
# Ruby takes its encoding from the locale; under a POSIX/unset locale it reads the UTF-8 skill text as US-ASCII and crashes. Pin UTF-8, as CI runs.
case " ${RUBYOPT:-} " in *" -Ku "*) ;; *) export RUBYOPT="-Ku${RUBYOPT:+ $RUBYOPT}" ;; esac
ROOT="$(cd "$(dirname "$0")/../../.." && pwd -P)"
GATE="$ROOT/skills/skill-extraction-workflow/scripts/impact-chain-gate.rb"
LEDGER_REL="skills/skill-extraction-workflow/references/source-register.md"
BANK_REL="eval/routing-tasks.jsonl"
PLAN_REL="docs/045-fixture-plan.md"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT INT TERM

REPO="$TMP/repo"
git clone -q "$ROOT" "$REPO"
git -C "$REPO" config user.email test@example.invalid
git -C "$REPO" config user.name "Test User"
# A base WITHOUT the declaration, built by REMOVING it rather than by hoping the
# clone happens not to have it. Once this round is committed, `git clone "$ROOT"`
# carries the declaration, so a fixture that read the clone's HEAD as "before the
# grammar" passed from an uncommitted worktree and failed in CI — green meaning
# "not yet committed", which is the class of false green this suite exists for.
ORIG_HEAD="$(git -C "$REPO" rev-parse HEAD)"
git -C "$REPO" switch -q -C nogrammar-base "$ORIG_HEAD"
python3 - "$REPO/$LEDGER_REL" <<'STRIP'
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
io.open(p, "w", encoding="utf-8").write(
    "".join(l for l in s.splitlines(keepends=True)
            if "result-class: failure|stable-success|insufficient-evidence" not in l))
STRIP
git -C "$REPO" add -A >/dev/null
git -C "$REPO" commit -qm "fixture base predating the 045 declaration"
PRE_GRAMMAR="$(git -C "$REPO" rev-parse HEAD)"
git -C "$REPO" switch -q -C fixture-seed "$ORIG_HEAD"
# Both triggers only fire for a round whose HEAD ledger declares the grammar, so
# the fixture base must carry that declaration. Seeded explicitly rather than
# inherited from the clone: `git clone` copies commits, so relying on the working
# tree would make the suite pass or fail depending on whether the author had
# committed yet — a green that means "not yet judged".
# A dedicated package for the rename case, so A18 does not have to rename a REAL
# owner and drag the whole rename machinery (and its own refusals) into the leg.
mkdir -p "$REPO/skills/fixture-rename-src"
printf -- '---\nname: fixture-rename-src\ndescription: A fixture routing surface that a later case renames and rewords at once.\n---\n\n# Fixture\n\n- Baseline rule present before any case.\n' > "$REPO/skills/fixture-rename-src/SKILL.md"
printf '\n%s\n' 'Fixture grammar declaration: result-class: failure|stable-success|insufficient-evidence' \
  >> "$REPO/$LEDGER_REL"
git -C "$REPO" add -A >/dev/null
git -C "$REPO" commit -qm "seed grammar declaration for the 045 triggers"
git -C "$REPO" branch -f fixture-base HEAD >/dev/null

OWNER="product-rd-workflow"
NON_CURATED_OWNER="terminal-cli-dev"
NON_CURATED_OWNER2="web-react-dev"

new_case() { git -C "$REPO" switch -q -C "$1" fixture-base; }
# The message carries the downscope record of the round, and always a line with
# ordinary words that a bare-token search would hit.
DOWNSCOPE_RECORD=""
# A case may judge its commits against another base than fixture-base.
CASE_BASE=""
commit_case() {
  git -C "$REPO" add -A >/dev/null
  git -C "$REPO" commit -qm "$1" -m "- Bank evidence anchor $1 is an ordinary bullet." \
    ${DOWNSCOPE_RECORD:+-m "$DOWNSCOPE_RECORD"}
  DOWNSCOPE_RECORD=""
}

anchor() { printf 'SELF-ADJUDICATION-FIXTURE-%s' "$1"; }

# A normative list rule the firing path can anchor on. Same shape the attribution
# suite uses: the anchor must land on a CHANGED list line carrying a normative verb.
add_owner_rule() { # <marker>
  printf -- '- Rule %s must be recorded before the round lands.\n' "$(anchor "$1")" \
    >> "$REPO/skills/$OWNER/SKILL.md"
}

# Edit the frontmatter `description` — the routing surface trigger A keys on.
# Appending to the body is NOT this; case A6 pins that distinction.
# The marker written here is deliberately DISTINCT from the rule anchor: the
# firing-path locator requires its anchor to occur exactly once in the file, and
# reusing one token made every A case red on a fixture defect rather than on the
# behaviour under test — a rc=1 that looked like the gate working. A SUFFIX is not
# enough either: the locator counts substring hits, so `…-A1-DESC` still contains
# `…-A1`. The distinguishing part has to come before the shared stem.
edit_description_for_owner() { # <owner> <marker>
  python3 - "$REPO/skills/$1/SKILL.md" "$(anchor "DESC-$2")" <<'PY'
import io, re, sys
path, marker = sys.argv[1], sys.argv[2]
s = io.open(path, encoding="utf-8").read()
m = re.match(r"\A---\s*\n(.*?)\n---\s*\n", s, re.S)
front = m.group(1)
new_front = re.sub(r"(?m)^(description:.*)$", r"\1 " + marker, front, count=1)
io.open(path, "w", encoding="utf-8").write(s[:m.start(1)] + new_front + s[m.end(1):])
PY
}

edit_owner_description() { edit_description_for_owner "$OWNER" "$1"; }

touch_bank() { printf '{"utterance":"fixture %s","expected_owner":"%s"}\n' "$1" "$OWNER" >> "$REPO/$BANK_REL"; }

write_plan() { # <downscope-token or empty>
  mkdir -p "$REPO/$(dirname "$PLAN_REL")"
  {
    printf '# 045 fixture plan\n\n'
    printf -- '- Bank evidence anchor %s must be reachable from the ledger row.\n' "$(anchor BANKEV)"
  } > "$REPO/$PLAN_REL"
  DOWNSCOPE_RECORD="${1:+- Downscope downscoped:$1 is recorded here, so skipping the bank run still leaves an artifact.}"
  return 0
}

# A row that satisfies every PRE-EXISTING requirement, so each case varies only
# the field under test. Extra evidence fragments are appended verbatim.
append_row() { # <marker> <lesson> <extra-behavior-fragments>
  printf '| %s | `downstream-executor` | behavioral-evidence: RED-baseline; observed-failure: yes; firing-path: file:skills/%s/SKILL.md#%s%s | `updated` | `%s/SKILL.md` fixture change |\n' \
    "$2" "$OWNER" "$(anchor "$1")" "$3" "$OWNER" >> "$REPO/$LEDGER_REL"
}

run_gate() {
  set +e
  out="$(env -u ALIAS_AUDIT_CMD CCL_SKILL_BASE_REF="${CASE_BASE:-fixture-base}" ruby "$GATE" "$REPO" 2>&1)"
  rc=$?
  set -e
}

legs_failed=0
report_leg() { # <leg-name> <expected-rc> <form-summary> [expected-token ...]
  local name="$1" want="$2" summary="$3" token
  shift 3
  if [ "$name" = "A13" ] && ! printf '%s' "$summary" | grep -qF '`-`'; then
    echo '  A13: RED (summary lost literal `-`)'
    legs_failed=$((legs_failed + 1))
    return
  fi
  if [ "$rc" != "$want" ]; then
    echo "  $name: RED (rc=$rc, want $want) — $summary"
    printf '%s\n' "$out" | sed 's/^/    | /'
    legs_failed=$((legs_failed + 1))
    return
  fi
  for token in "$@"; do
    if [ -n "$token" ] && ! printf '%s' "$out" | grep -qF "$token"; then
      echo "  $name: RED (rc matched but output is missing '$token') — $summary"
      printf '%s\n' "$out" | sed 's/^/    | /'
      legs_failed=$((legs_failed + 1))
      return
    fi
  done
  echo "  ok   $name — $summary"
}

RC_MISSING="impact_chain_bank_evidence_missing"
RC_CLASS="impact_chain_result_class_missing"

# ---- B: the result class cannot be left out ---------------------------------
# B1 a valid result-class -> passes
new_case case-b1; add_owner_rule B1; write_plan
append_row B1 'A fixture lesson whose row declares its result class' '; result-class: failure'
commit_case "B1"; run_gate
report_leg B1 0 "a row with a valid result-class passes"

# B2 no result-class -> red, and it must be this refusal
new_case case-b2; add_owner_rule B2; write_plan
append_row B2 'A fixture lesson whose row omits its result class' ''
commit_case "B2"; run_gate
report_leg B2 1 "a missing result-class is refused (closes the bypass of leaving the whole field out)" "$RC_CLASS"

# B3 a result-class value outside the list -> red
new_case case-b3; add_owner_rule B3; write_plan
append_row B3 'A fixture lesson whose row invents a result class' '; result-class: probably-fine'
commit_case "B3"; run_gate
report_leg B3 1 "a result-class outside the list is refused" "$RC_CLASS"

# B4 a row without behavioral-evidence, and no owner change -> does not trigger
new_case case-b4; write_plan
printf '| A fixture row that declares nothing | `downstream-executor` | note only | `not-applicable` | supporting note |\n' \
  >> "$REPO/$LEDGER_REL"
commit_case "B4"; run_gate
report_leg B4 0 "a row this gate does not own is not drawn into the result-class obligation (keeps the existing bifurcation)"

# ---- A: a routing-surface change must carry bank evidence -------------------
# A1 the description changed, with a bank-evidence that resolves -> passes
new_case case-a1; add_owner_rule A1; edit_owner_description A1; write_plan
append_row A1 'A fixture lesson whose routing-surface change carries bank evidence' \
  "; result-class: failure; bank-evidence: file:$PLAN_REL#$(anchor BANKEV)"
commit_case "A1"; run_gate
report_leg A1 0 "a description change with bank-evidence passes"

# A2 the description changed, without bank-evidence -> red
new_case case-a2; add_owner_rule A2; edit_owner_description A2; write_plan
append_row A2 'A fixture lesson whose routing-surface change carries no bank evidence' '; result-class: failure'
commit_case "A2"; run_gate
report_leg A2 1 "a description change without bank-evidence is refused (closes 'no run, no artifact')" "$RC_MISSING"

# A3 the task bank changed, without bank-evidence -> red
new_case case-a3; add_owner_rule A3; touch_bank A3; write_plan
append_row A3 'A fixture lesson that edits the task bank without bank evidence' '; result-class: failure'
commit_case "A3"; run_gate
report_leg A3 1 "a task-bank change without bank-evidence is refused" "$RC_MISSING"

# A4 an explicit downscope whose token is recorded in the commit message -> passes
new_case case-a4; add_owner_rule A4; edit_owner_description A4; write_plan "DOWNSCOPE-A4"
append_row A4 'A fixture lesson that downscopes the bank run on the record' \
  '; result-class: failure; bank-evidence: downscoped:DOWNSCOPE-A4'
commit_case "A4"; run_gate
report_leg A4 0 "a downscope with a recorded token passes (a downscope still leaves an artifact)"

# A5 a downscope whose token is in no commit message -> red
new_case case-a5; add_owner_rule A5; edit_owner_description A5; write_plan
append_row A5 'A fixture lesson that downscopes with no recorded reason' \
  '; result-class: failure; bank-evidence: downscoped:DOWNSCOPE-A5'
commit_case "A5"; run_gate
report_leg A5 1 "a downscope token without a trace is refused (otherwise downscoped: is a new way to review yourself)" "$RC_MISSING"

# A6 only the SKILL.md body changed, not the description -> does not trigger
new_case case-a6; add_owner_rule A6; write_plan
append_row A6 'A fixture lesson that edits only the body' '; result-class: failure'
commit_case "A6"; run_gate
report_leg A6 0 "a body-only change does not trigger the bank obligation (keeps body edits out)"

# A7 bank-evidence that points back into the owner's own package -> red
# "The artifact exists" does not mean "the artifact is evidence". If a description-only change
# could use the row it just wrote as its own bank evidence, the gate would only check that
# something self-referential exists. This is the one place where this round tightened the
# predicate, and it is the very form the round set out to remove.
new_case case-a7; add_owner_rule A7; edit_owner_description A7; write_plan
append_row A7 'A fixture lesson citing its own package as bank evidence' \
  "; result-class: failure; bank-evidence: file:skills/$OWNER/SKILL.md#$(anchor A7)"
commit_case "A7"; run_gate
report_leg A7 1 "self-referential bank-evidence is refused (a change is not evidence about itself)" "$RC_MISSING"

# G1 the register at the round's head does not declare the grammar -> not bound retroactively
# This carries the non-retroactivity. Without it, one new required field would retroactively
# refuse all past rounds in any replay (measured: 34 of 64 integration points), and the
# verdict-differential suite would rightly report that as a regression. The test is neither a
# date nor a commit id (those are proxies that drift) but whether the round's own head declared it.
git -C "$REPO" switch -q -C case-g1 "$PRE_GRAMMAR"
add_owner_rule G1; write_plan
append_row G1 'A fixture lesson landing before the grammar was declared' ''
commit_case "G1"
set +e
out="$(env -u ALIAS_AUDIT_CMD CCL_SKILL_BASE_REF="$PRE_GRAMMAR" ruby "$GATE" "$REPO" 2>&1)"; rc=$?
set -e
report_leg G1 0 "a round whose head did not declare the grammar is not bound retroactively (otherwise adding a field condemns every past round)"

# A8 only the task bank changed and no owner -> must still be red
# The first version iterated over owners, so a bank-only change never entered the loop: the
# routing bank could be changed freely without any evidence. A3 did not catch it because it
# happened to change an owner too; the hole hid behind that green case.
new_case case-a8; write_plan; touch_bank A8
printf '| A fixture lesson that moves the routing bank alone | `downstream-executor` | behavioral-evidence: RED-baseline; observed-failure: yes; result-class: failure | `updated` | supporting note only |\n' \
  >> "$REPO/$LEDGER_REL"
commit_case "A8"; run_gate
report_leg A8 1 "a task-bank-only change also owes bank evidence (the hole once hid behind A3 being green)" "$RC_MISSING"

# G2 declared and then deleted -> red (this is not "older than the rule"; it turns the rule off)
new_case case-g2; add_owner_rule G2; write_plan
python3 - "$REPO/$LEDGER_REL" <<'STRIP2'
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
io.open(p, "w", encoding="utf-8").write(
    "".join(l for l in s.splitlines(keepends=True)
            if "result-class: failure|stable-success|insufficient-evidence" not in l))
STRIP2
append_row G2 'A fixture lesson that quietly removes the declaration' '; result-class: failure'
commit_case "G2"; run_gate
report_leg G2 1 "deleting the declaration does not make a round older than the rule; it silently turns the rule off" "impact_chain_grammar_withdrawn"

# A9 only the task bank changed and **no register row added** -> must still be red
# A8 still adds a row, so rows is not empty and the scope exists. The path nobody guarded is
# the one that touches neither an owner nor the register: the outer entry condition and the
# loop grouped by row both let it through. A green case hid the hole it was meant to cover for
# the second time.
new_case case-a9; touch_bank A9
commit_case "A9"; run_gate
report_leg A9 1 "a bank-only change with no register row must be red too (the outer entry condition once missed this path)" "$RC_MISSING"

# A10 two owners change their descriptions and only one has evidence -> must be red, naming the
# one that owes. Every owner that moved its own routing surface carries its own obligation.
# Evaluating per round would let one owner's valid locator mark the whole round as satisfied,
# and the other could leave it out entirely.
OWNER2="testing-strategy"
new_case case-a10; add_owner_rule A10; edit_owner_description A10; write_plan
printf -- '- Rule %s must be recorded before the round lands.\n' "$(anchor A10B)" >> "$REPO/skills/$OWNER2/SKILL.md"
python3 - "$REPO/skills/$OWNER2/SKILL.md" "$(anchor DESC-A10B)" <<'PY2'
import io, re, sys
path, marker = sys.argv[1], sys.argv[2]
s = io.open(path, encoding="utf-8").read()
m = re.match(r"\A---\s*\n(.*?)\n---\s*\n", s, re.S)
front = m.group(1)
new_front = re.sub(r"(?m)^(description:.*)$", r"\1 " + marker, front, count=1)
io.open(path, "w", encoding="utf-8").write(s[:m.start(1)] + new_front + s[m.end(1):])
PY2
append_row A10 'A fixture lesson whose first owner carries the evidence' \
  "; result-class: failure; bank-evidence: file:$PLAN_REL#$(anchor BANKEV)"
printf '| A fixture lesson whose second owner carries none | `downstream-executor` | behavioral-evidence: RED-baseline; observed-failure: yes; result-class: failure; firing-path: file:skills/%s/SKILL.md#%s | `updated` | `%s/SKILL.md` fixture change |\n' \
  "$OWNER2" "$(anchor A10B)" "$OWNER2" >> "$REPO/$LEDGER_REL"
commit_case "A10"; run_gate
report_leg A10 1 "in a round with several owners each owes its own evidence (one locator cannot pay for another)" "$OWNER2"

# A11 the self-referential command: form -> must be red too
# The first ban matched only `file:skills/<owner>/`. A round that also changed a script in its
# own package could write `command:skills/<owner>/scripts/x.sh` and let the change testify for
# itself. Both kinds of locator name a path; the path is banned, not the spelling of the prefix.
new_case case-a11; add_owner_rule A11; edit_owner_description A11; write_plan
printf '#!/usr/bin/env bash\necho fixture\n' > "$REPO/skills/$OWNER/scripts/fixture_a11.sh"
chmod +x "$REPO/skills/$OWNER/scripts/fixture_a11.sh"
append_row A11 'A fixture lesson citing its own package executable as bank evidence' \
  "; result-class: failure; bank-evidence: command:skills/$OWNER/scripts/fixture_a11.sh"
commit_case "A11"; run_gate
report_leg A11 1 "the self-referential command: form is refused too (the path is banned, not the spelling of the prefix)" "$RC_MISSING"

# A12 rounds must not interfere: round 1 changes only the bank and has evidence, round 2 changes
# only an owner's body -> all green. routing_surface_touched once returned true for **any** owner
# when the bank changed, so round 1 demanded a row from round 2's owner: adding an unrelated later
# commit to the range could change the verdict on an earlier round. The bank is its own subject,
# not everyone's.
new_case case-a12; write_plan
touch_bank A12
printf '| A fixture round that moves the bank with evidence | `downstream-executor` | behavioral-evidence: RED-baseline; observed-failure: yes; result-class: failure; bank-evidence: file:%s#%s | `updated` | supporting note only |\n' \
  "$PLAN_REL" "$(anchor BANKEV)" >> "$REPO/$LEDGER_REL"
commit_case "A12 round 1: bank only, evidenced"
add_owner_rule A12
append_row A12 'A later unrelated round that edits only owner body text' '; result-class: failure'
commit_case "A12 round 2: unrelated owner body"
run_gate
report_leg A12 0 "rounds do not interfere (the bank is its own subject, not every owner's)"

# A13 a degenerate downscope token -> must be red
# `\S+` once accepted `-`, and include? matched the hyphen of any bullet line, so `downscoped:-`
# could pay the obligation with a record that said nothing. A downscope is a decision people must
# be able to find; a character that happens to be in the prose is not one.
new_case case-a13; add_owner_rule A13; edit_owner_description A13; write_plan
append_row A13 'A fixture lesson downscoping with a degenerate token' \
  '; result-class: failure; bank-evidence: downscoped:-'
commit_case "A13"; run_gate
report_leg A13 1 'a degenerate token is not a trace (`-` matches the hyphen of any bullet)' "$RC_MISSING"

# B5 in a round that changes only the bank, a declaring row owes a result-class too -> must be red
# B was once narrowed to the changed owners, and a bank-only round has none, so the declaring row
# was never checked and valid bank-evidence let the whole round through. The grammar gate alone
# carries the non-retroactivity; B must not do that job as well.
new_case case-b5; write_plan; touch_bank B5
printf '| A fixture bank-only round whose declaring row omits its class | `downstream-executor` | behavioral-evidence: RED-baseline; observed-failure: yes; bank-evidence: file:%s#%s | `updated` | supporting note only |\n' \
  "$PLAN_REL" "$(anchor BANKEV)" >> "$REPO/$LEDGER_REL"
commit_case "B5"; run_gate
report_leg B5 1 "a declaring row in a bank-only round owes a result-class too (narrowing by owner once skipped it entirely)" "$RC_CLASS"

# A14 self-reference through an equivalent path -> must be red too
# If the ban compares one spelling with a bare start_with?, `./skills/<owner>/…` and a detour
# through `a/../` name the same file and escape. The location is banned, so it must be judged in
# the normal form of the location.
new_case case-a14; add_owner_rule A14; edit_owner_description A14; write_plan
append_row A14 'A fixture lesson citing its own package by an equivalent spelling' \
  "; result-class: failure; bank-evidence: file:./skills/$OWNER/SKILL.md#$(anchor A14)"
commit_case "A14"; run_gate
report_leg A14 1 "self-reference through an equivalent path is refused too (the location is judged in normal form)" "$RC_MISSING"

# A15 the token only happens to appear in another line -> must be red
# A search for the bare token lets a common English word match an unrelated line
# (`downscoped:evidence` hits "Bank evidence anchor …"). The trace must be the declaration itself,
# not that word.
new_case case-a15; add_owner_rule A15; edit_owner_description A15; write_plan
append_row A15 'A fixture lesson downscoping with an incidentally-occurring word' \
  '; result-class: failure; bank-evidence: downscoped:evidence'
commit_case "A15"; run_gate
report_leg A15 1 "a token that appears by chance is not a trace (downscoped:<token> must be recorded verbatim)" "$RC_MISSING"

# A16 the first description of a new skill -> must be red (creation is a routing-surface change too)
# "Must exist on both sides" once excluded creation as well, justified as "conservative". A review
# pointed out that the first description of a new skill decides which requests reach it: it is the
# largest routing-surface change there is, not something to exempt.
new_case case-a16; write_plan
mkdir -p "$REPO/skills/fixture-new-owner"
printf -- '---\nname: fixture-new-owner\ndescription: A brand new routing surface that decides which requests reach this skill.\n---\n\n# Fixture\n\n- Rule %s must be recorded before the round lands.\n' "$(anchor A16)" \
  > "$REPO/skills/fixture-new-owner/SKILL.md"
printf '| A fixture lesson introducing a new routing surface | `downstream-executor` | behavioral-evidence: RED-baseline; observed-failure: yes; result-class: failure; firing-path: file:skills/fixture-new-owner/SKILL.md#%s | `updated` | `fixture-new-owner/SKILL.md` fixture change |\n' \
  "$(anchor A16)" >> "$REPO/$LEDGER_REL"
commit_case "A16"; run_gate
report_leg A16 1 "the first description of a new skill owes bank evidence too (creation is not an exemption)" "$RC_MISSING"

# A17 a prefix collision of downscope tokens -> must be red
# `include?` let `downscoped:TOKENLONGER` in a record satisfy `downscoped:TOKEN` in a row, so someone
# else's token paid this row's debt. The declaration must end at a token boundary.
new_case case-a17; add_owner_rule A17; edit_owner_description A17; write_plan "DOWNSCOPE-A17-LONGER"
append_row A17 'A fixture lesson whose token is a strict prefix of the recorded one' \
  '; result-class: failure; bank-evidence: downscoped:DOWNSCOPE-A17'
commit_case "A17"; run_gate
report_leg A17 1 "a prefix collision is not a trace (the declaration must end at a token boundary)" "$RC_MISSING"

# A17B the token is recorded, but by a commit of another round -> must be red
# A record pays for its own round only. Read over the whole range, one old downscope would pay
# for every later round that reuses its token.
new_case case-a17b; write_plan "DOWNSCOPE-A17B"
touch_bank A17B
printf '| A fixture round that moves the bank with evidence | `downstream-executor` | behavioral-evidence: RED-baseline; observed-failure: yes; result-class: failure; bank-evidence: file:%s#%s | `updated` | supporting note only |\n' \
  "$PLAN_REL" "$(anchor BANKEV)" >> "$REPO/$LEDGER_REL"
commit_case "A17B round 1: records the token for itself"
add_owner_rule A17B; edit_owner_description A17B
append_row A17B 'A fixture lesson whose token an earlier round recorded' \
  '; result-class: failure; bank-evidence: downscoped:DOWNSCOPE-A17B'
commit_case "A17B round 2: reuses the token"; run_gate
report_leg A17B 1 "a record of an earlier round is not a trace of this one" "$RC_MISSING"

# A17C the same round also has a commit whose message is not valid UTF-8 -> passes
new_case case-a17c; write_plan "DOWNSCOPE-A17C"
# `git commit` converts such a message, other tools do not, so the object is written directly.
raw_commit="$({ git -C "$REPO" cat-file commit HEAD | sed '/^$/,$d; /^parent /d' \
  | sed "/^tree /a parent $(git -C "$REPO" rev-parse HEAD)"; printf '\ncaf\351\n'; } \
  | git -C "$REPO" hash-object -t commit -w --stdin)"
git -C "$REPO" reset -q --soft "$raw_commit"
add_owner_rule A17C; edit_owner_description A17C
append_row A17C 'A fixture lesson beside a commit message in another encoding' \
  '; result-class: failure; bank-evidence: downscoped:DOWNSCOPE-A17C'
commit_case "A17C"; run_gate
report_leg A17C 0 "a commit message that is not valid UTF-8 does not stop the gate"

# A17D the token is recorded only on the target branch, which was merged in between two rounds -> must be red
git -C "$REPO" switch -q -C a17d-target fixture-base
git -C "$REPO" commit -q --allow-empty -m "unrelated work" -m "- Downscope downscoped:DOWNSCOPE-A17D is recorded here."
new_case case-a17d
printf '\nA fixture note that opens a round.\n' >> "$REPO/$LEDGER_REL"
commit_case "A17D round 1"
git -C "$REPO" merge -q --no-edit a17d-target
add_owner_rule A17D; edit_owner_description A17D
append_row A17D 'A fixture lesson whose token only the target branch recorded' \
  '; result-class: failure; bank-evidence: downscoped:DOWNSCOPE-A17D'
commit_case "A17D round 2"; CASE_BASE=a17d-target run_gate
report_leg A17D 1 "a record that came in from the target branch is not a trace of this round" "$RC_MISSING"

# G3 the declaring section is deleted but the marker is put into a register row -> must still be
# handled as a withdrawal. With include? over the whole blob, both sides read as "declared", the
# withdrawal check goes silent, and every later round is still judged by a grammar no authority
# states any more. G2 cannot catch it, because G2 deletes every line that contains the marker.
new_case case-g3; add_owner_rule G3; write_plan
python3 - "$REPO/$LEDGER_REL" <<'STRIP3'
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
kept = [l for l in s.splitlines(keepends=True)
        if "result-class: failure|stable-success|insufficient-evidence" not in l]
kept.append("| A row that merely quotes result-class: failure|stable-success|insufficient-evidence | `x` | note | `not-applicable` | quote only |\n")
io.open(p, "w", encoding="utf-8").write("".join(kept))
STRIP3
append_row G3 'A fixture lesson hiding the marker inside a table row' '; result-class: failure'
commit_case "G3"; run_gate
report_leg G3 1 "a marker hidden in a register row is not a declaration (a row quotes a rule, it does not make one)" "impact_chain_grammar_withdrawn"

# A18 a rename plus a description change in one commit -> must be red
# The target path was exempt as "only a rename" and the source path as "no head entry", so the edit
# slipped between the two. The exemption is for "the description did not change", not for "the path
# moved".
new_case case-a18; write_plan
git -C "$REPO" mv skills/fixture-rename-src skills/fixture-rename-dst
python3 - "$REPO/skills/fixture-rename-dst/SKILL.md" "$(anchor A18)" <<'PY3'
import io, re, sys
path, marker = sys.argv[1], sys.argv[2]
s = io.open(path, encoding="utf-8").read()
m = re.match(r"\A---\s*\n(.*?)\n---\s*\n", s, re.S)
front = m.group(1)
new_front = re.sub(r"(?m)^(description:.*)$", r"\1 " + marker, front, count=1)
io.open(path, "w", encoding="utf-8").write(s[:m.start(1)] + new_front + s[m.end(1):])
PY3
printf -- '- Rule %s must be recorded before the round lands.\n' "$(anchor A18B)" >> "$REPO/skills/fixture-rename-dst/SKILL.md"
printf '| A fixture lesson renaming an owner and rewording its description at once | `downstream-executor` | behavioral-evidence: RED-baseline; observed-failure: yes; result-class: failure; firing-path: file:skills/fixture-rename-dst/SKILL.md#%s | `updated` | `fixture-rename-dst/SKILL.md` fixture change |\n' \
  "$(anchor A18B)" >> "$REPO/$LEDGER_REL"
commit_case "A18"; run_gate
report_leg A18 1 "a rename that also changes the description must not slip between the two exemptions" "$RC_MISSING"

# G4 the diagnostic for a withdrawal may name only the remedy this gate really implements
# The previous version said "or carried by a named risk owner", while no code resolves a risk owner
# and exit 1 is unconditional. A promised remedy that cannot be carried out blocks a legitimate,
# intentional withdrawal while pretending there is a way out. This pins that **the diagnostic
# matches the implementation**: no way out may exist in the wording alone.
new_case case-g4; add_owner_rule G4; write_plan
python3 - "$REPO/$LEDGER_REL" <<'STRIP4'
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
io.open(p, "w", encoding="utf-8").write(
    "".join(l for l in s.splitlines(keepends=True)
            if "result-class: failure|stable-success|insufficient-evidence" not in l))
STRIP4
append_row G4 'A fixture lesson withdrawing the declaration on purpose' '; result-class: failure'
commit_case "G4"; run_gate
if printf '%s' "$out" | grep -qi "named risk owner"; then
  echo "  G4: RED — the diagnostic still promises a remedy this gate does not implement (named risk owner)"
  legs_failed=$((legs_failed + 1))
else
  report_leg G4 1 "the withdrawal is refused, and the diagnostic names only the remedy that is really implemented" "no data-side waiver"
fi

# A19 the description entry is deleted in place (the file stays) -> must be red
# "No entry at head" was once always treated as a deletion or a rename. But the file is still there
# and only stops declaring a routing surface. That is as much a routing-surface change as rewriting
# it, and it is the kind that makes the skill vanish from routing altogether.
new_case case-a19; add_owner_rule A19; write_plan
python3 - "$REPO/skills/$OWNER/SKILL.md" <<'PY4'
import io, re, sys
path = sys.argv[1]
s = io.open(path, encoding="utf-8").read()
m = re.match(r"\A---\s*\n(.*?)\n---\s*\n", s, re.S)
front = m.group(1)
kept = [l for l in front.splitlines(keepends=True) if not l.startswith("description:")]
io.open(path, "w", encoding="utf-8").write(s[:m.start(1)] + "".join(kept).rstrip("\n") + s[m.end(1):])
PY4
append_row A19 'A fixture lesson deleting the description entry in place' '; result-class: failure'
commit_case "A19"; run_gate
report_leg A19 1 "deleting the description in place is a routing-surface change too (the file is still there, so it is not a deletion)" "$RC_MISSING"

# A20 a non-curated owner changes its description, with one valid piece of evidence -> must pass
# The routing bank constrains the description of every skill, but that does not promote the skill to
# an impact-chain owner. The row declares no behavioral-evidence, to prove that resolving the bank
# owner and resolving the impact-chain owner are independent of each other.
new_case case-a20; edit_description_for_owner "$NON_CURATED_OWNER" A20; write_plan
printf '| A fixture non-curated routing surface with bank evidence | `downstream-executor` | bank-evidence: file:%s#%s | `updated` | `%s/SKILL.md` fixture change |\n' "$PLAN_REL" "$(anchor BANKEV)" "$NON_CURATED_OWNER" >> "$REPO/$LEDGER_REL"
commit_case "A20"; run_gate
report_leg A20 0 "the only bank evidence of a non-curated owner resolves, but does not enter the impact chain"

# A21 a non-curated owner changes its description with no register row -> must be red
# If the outer entry looked only at curated owners, the register and the bank, this round would never
# run and would pass silently.
new_case case-a21; edit_description_for_owner "$NON_CURATED_OWNER" A21
commit_case "A21"; run_gate
report_leg A21 1 "a non-curated owner that changes its description with no register row still owes bank evidence" \
  "$RC_MISSING" "owes bank evidence: $NON_CURATED_OWNER/SKILL.md"

# A22 one row bound to two non-curated owners -> it cannot pay for either
# The owner must resolve one row to one owner, or one locator would turn the other description change
# of the round green as well.
new_case case-a22
edit_description_for_owner "$NON_CURATED_OWNER" A22A
edit_description_for_owner "$NON_CURATED_OWNER2" A22B
write_plan
printf '| A fixture ambiguous non-curated routing row | `downstream-executor` | bank-evidence: file:%s#%s | `updated` | `%s/SKILL.md` and `%s/SKILL.md` fixture changes |\n' "$PLAN_REL" "$(anchor BANKEV)" "$NON_CURATED_OWNER" "$NON_CURATED_OWNER2" >> "$REPO/$LEDGER_REL"
commit_case "A22"; run_gate
report_leg A22 1 "one row cannot pay the bank evidence of two non-curated owners" \
  "$RC_MISSING" \
  "owes bank evidence: $NON_CURATED_OWNER/SKILL.md" \
  "owes bank evidence: $NON_CURATED_OWNER2/SKILL.md"

# A23 the missing-file gate must refuse an unknown or deleted owner path before the bank resolver
# An independent review suspected that filtering could collapse two paths into a single owner. The
# real call path first checks that every exact `<owner>/SKILL.md` exists at the round's head, so a
# misspelled or stale path never reaches the bank payment.
new_case case-a23; edit_description_for_owner "$NON_CURATED_OWNER" A23; write_plan
printf '| A fixture routing row with a stale owner alias | `downstream-executor` | bank-evidence: file:%s#%s | `updated` | `%s/SKILL.md` and `fixture-stale-owner/SKILL.md` fixture claims |\n' "$PLAN_REL" "$(anchor BANKEV)" "$NON_CURATED_OWNER" >> "$REPO/$LEDGER_REL"
commit_case "A23"; run_gate
report_leg A23 1 "an unknown owner path is refused by the evidence missing-file gate before bank resolution" \
  "impact_chain_evidence_missing_file" "missing: fixture-stale-owner/SKILL.md"

# A24 the description of a Node implementation owner, with external bank evidence -> must be green
SAVED_OWNER="$OWNER"
OWNER="nodejs-service-dev"
new_case case-a20; add_owner_rule A24; edit_owner_description A24; write_plan
append_row A24 'The Node implementation owner carries external bank evidence' \
  "; result-class: failure; bank-evidence: file:$PLAN_REL#$(anchor BANKEV)"
commit_case "A24"; run_gate
report_leg A24 0 "the owner-scoped gate can consume the bank evidence of a Node implementation owner"
OWNER="$SAVED_OWNER"

# A25 an existing non-curated skill changes its description: the obligation exists and bank-only
# resolution can pay it -> must be green. An earlier round limited created-surface pickup to skills
# that do not exist at base, because "the row of a non-curated owner cannot be bound, so the red can
# never be paid". That premise no longer holds since the bank-only resolver was merged. This leg pins
# exactly the half that the debt can be paid; A21 pins the other half, that it exists (no row must be
# red).
new_case case-a21; add_owner_rule A25; write_plan
append_row A25 'A curated owner row rides along while an existing non-curated sibling edits its description' \
  '; result-class: failure'
SAVED_OWNER="$OWNER"
OWNER="web-react-dev"; edit_owner_description A25; OWNER="$SAVED_OWNER"
printf '| A fixture existing non-curated routing surface with bank evidence | `downstream-executor` | bank-evidence: file:%s#%s | `updated` | `web-react-dev/SKILL.md` fixture change |\n' "$PLAN_REL" "$(anchor BANKEV)" >> "$REPO/$LEDGER_REL"
commit_case "A25"; run_gate
report_leg A25 0 'an existing non-curated owner that edits its description owes bank evidence, and a bank-only row can pay it'

echo "impact_chain_self_adjudication: legs_failed=$legs_failed"
if [ "$legs_failed" -ne 0 ]; then
  echo "impact_chain_self_adjudication_failed=$legs_failed" >&2
  exit 1
fi
echo "impact_chain_self_adjudication_ok"
