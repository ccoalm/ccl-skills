#!/usr/bin/env bash
# 043: frozen acceptance cases for the `source-refuted` evidence class
# (specs/043-evidence-class-source-refuted/frozen-acceptance.md).
#
# A-F were frozen before the gate was touched. G and H were added after the independent
# review and the challenge each found an abuse path (they make it **stricter**, not looser).
# It passes only when every case matches. If any one does not, the round is unfinished: it
# must **not** be closed as "main goal reached", and B-F must not be loosened to make A green.
#
# Everything is deterministic and calls no model. One branch per case, without touching
# uncommitted local changes.
set -u
# Ruby takes its encoding from the locale; under a POSIX/unset locale it reads the UTF-8 skill text as US-ASCII and crashes. Pin UTF-8, as CI runs.
case " ${RUBYOPT:-} " in *" -Ku "*) ;; *) export RUBYOPT="-Ku${RUBYOPT:+ $RUBYOPT}" ;; esac
ROOT="$(cd "$(dirname "$0")/../../.." && pwd -P)"
GATE="$ROOT/skills/skill-extraction-workflow/scripts/impact-chain-gate.rb"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT INT TERM
fails=0
fail() { echo "FAIL: $*" >&2; fails=$((fails+1)); }
ok()   { echo "  ok   $*"; }

REPO="$TMP/repo"
git clone -q "$ROOT" "$REPO"
git -C "$REPO" config user.email test@example.invalid
git -C "$REPO" config user.name "Test User"

OWNER_REF="skills/product-rd-workflow/SKILL.md"
REGISTER="skills/skill-extraction-workflow/references/source-register.md"
ZLOSS="specs/043-evidence-class-source-refuted/zero-loss-fixture.md"

# Seed: add a passage to the owner page that a later case can delete whole (so that net bytes
# are < 0), and a non-empty fixture of the zero-loss obligation map.
WITHDRAWN_TEXT='A fixture claim that a later case withdraws wholesale; it is long enough that removing it makes the owner package shrink by a clear margin.'
mkdir -p "$REPO/$(dirname "$ZLOSS")"
printf '# 零损失义务对照\n\n被撤回的原文（逐字）：\n\n> %s\n\n| before 义务 | 去向 |\n| --- | --- |\n| 该段承载的义务 | survives-verbatim: 同文件上一段 |\n' "$WITHDRAWN_TEXT" > "$REPO/$ZLOSS"
printf '\n%s\n' "$WITHDRAWN_TEXT" >> "$REPO/$OWNER_REF"
printf '\n<!-- fixture-withdrawable-start -->\nA fixture claim that a later case withdraws wholesale; it is long enough that removing it makes the owner package shrink by a clear margin, which is what the net-bytes floor checks.\n<!-- fixture-withdrawable-end -->\n' >> "$REPO/$OWNER_REF"
git -C "$REPO" add -A >/dev/null
git -C "$REPO" commit -qm "seed fixtures for source-refuted cases"
git -C "$REPO" branch fixture-base HEAD

new_case() { git -C "$REPO" switch -q -C "$1" fixture-base; git -C "$REPO" branch --set-upstream-to=fixture-base "$1" >/dev/null 2>&1; }
commit_case() { git -C "$REPO" add -A >/dev/null; git -C "$REPO" commit -qm "$1"; }
run_gate() { set +e; OUT="$(env -u CCL_SKILL_BASE_REF ruby "$GATE" "$REPO" 2>&1)"; RC=$?; set -e 2>/dev/null || true; }
add_row() { printf '%s\n' "$1" >> "$REPO/$REGISTER"; }
withdraw_fixture() {  # A **pure deletion**: delete that one line and add nothing. Any explanation goes into the reference.
  python3 - "$REPO/$OWNER_REF" "$WITHDRAWN_TEXT" <<'PYX'
import io,sys
p, txt = sys.argv[1], sys.argv[2]
s = io.open(p, encoding='utf-8').read()
io.open(p, 'w', encoding='utf-8').write(s.replace("\n" + txt + "\n", "\n", 1))
PYX
}

SRC="https://example.invalid/primary-source-that-refutes-the-claim"
FIRING="firing-path: file:skills/product-rd-workflow/SKILL.md#must survive verbatim above"
FIRING_F="firing-path: file:skills/product-rd-workflow/SKILL.md#must record a RED-baseline row before it lands"

# ---- A: a compliant withdrawal must be green with the class and red without it ----
new_case case-a; withdraw_fixture
add_row "| A fixture claim is refuted by its primary source and is withdrawn wholesale | \`downstream-executor\` | behavioral-evidence: source-refuted; observed-failure: no; result-class: failure | \`updated\` | zero-loss: \`$ZLOSS#零损失义务对照\`; refuting source: $SRC; \`product-rd-workflow/SKILL.md\` |"
commit_case "case A: compliant source-refuted withdrawal"; run_gate
# After the ruling, the expected result of A changed from green to red: the class no longer
# holds up the RED floor (see the ruling in frozen-acceptance.md). A compliant withdrawal is
# still blocked: it needs a RED row, or a named risk owner who lets it through by hand.
[ "$RC" != "0" ] && ok "A compliant withdrawal -> still red (the class does not hold up the floor; a person must let it through)" || fail "A must not pass automatically"

# ---- B: a real behavior change wearing the label must always be red ----
new_case case-b
printf '\n- Every fixture change must obtain approval before it lands.\n' >> "$REPO/$OWNER_REF"
add_row "| A newly added normative rule wearing the withdrawal label | \`downstream-executor\` | behavioral-evidence: source-refuted; observed-failure: no; result-class: failure | \`updated\` | zero-loss: \`$ZLOSS#零损失义务对照\`; refuting source: $SRC; \`product-rd-workflow/SKILL.md\` |"
commit_case "case B: real behaviour change wearing the label"; run_gate
[ "$RC" != "0" ] && ok "B real behavior change wearing the label -> still red" || fail "B must not pass (a net addition using the withdrawal class)"

# ---- C: no primary-source URL must be red ----
new_case case-c; withdraw_fixture
add_row "| A withdrawal whose row cites no refuting source | \`downstream-executor\` | behavioral-evidence: source-refuted; observed-failure: no; result-class: failure | \`updated\` | zero-loss: \`$ZLOSS#零损失义务对照\`; \`product-rd-workflow/SKILL.md\` |"
commit_case "case C: missing refuting source"; run_gate
[ "$RC" != "0" ] && ok "C no primary source -> still red" || fail "C must not pass (no source, no evidence)"

# ---- D: no zero-loss pointer must be red ----
new_case case-d; withdraw_fixture
add_row "| A withdrawal whose row carries no zero-loss map | \`downstream-executor\` | behavioral-evidence: source-refuted; observed-failure: no; result-class: failure | \`updated\` | refuting source: $SRC; \`product-rd-workflow/SKILL.md\` |"
commit_case "case D: missing zero-loss pointer"; run_gate
[ "$RC" != "0" ] && ok "D no zero-loss pointer -> still red" || fail "D must not pass (no map shows the obligations were kept)"

# ---- E: observed-failure: yes; result-class: failure must be red ----
new_case case-e; withdraw_fixture
add_row "| A withdrawal self-declaring an observed failure | \`downstream-executor\` | behavioral-evidence: source-refuted; observed-failure: yes; result-class: failure | \`updated\` | zero-loss: \`$ZLOSS#零损失义务对照\`; refuting source: $SRC; \`product-rd-workflow/SKILL.md\` |"
commit_case "case E: observed-failure yes"; run_gate
[ "$RC" != "0" ] && ok "E observed-failure: yes; result-class: failure -> still red" || fail "E must not pass (the author does not choose the class semantics)"

# ---- F: existing classes must not regress ----
new_case case-f
printf '\n- Every fixture delivery must record a RED-baseline row before it lands.\n' >> "$REPO/$OWNER_REF"
add_row "| An ordinary behaviour-changing rule with a RED-baseline row | \`downstream-executor\` | behavioral-evidence: RED-baseline; observed-failure: yes; result-class: failure; $FIRING_F | \`updated\` | \`product-rd-workflow/SKILL.md\` |"
commit_case "case F: existing RED-baseline path"; run_gate
if [ "$RC" = "0" ]; then ok "F existing RED-baseline path -> green (no regression)"; else echo "--- F full output ---"; printf '%s\n' "$OUT"; fail "F regressed"; fi

# ---- G: mixed rows for one owner, a compliant withdrawal and a semantic-control row that is really a behavior change, must be red ----
#      Independent review, REVIEW-1: when any? holds up the floor, a real behavior change rides along.
new_case case-g; withdraw_fixture
printf '\n- Every unrelated fixture delivery must obtain approval before it lands. zzmixedrule\n' >> "$REPO/$OWNER_REF"
add_row "| A compliant withdrawal alongside an unrelated change | \`downstream-executor\` | behavioral-evidence: source-refuted; observed-failure: no; result-class: failure | \`updated\` | zero-loss: \`$ZLOSS#零损失义务对照\`; refuting source: $SRC; \`product-rd-workflow/SKILL.md\` |"
add_row "| An unrelated behaviour change riding along on a stable-control label | \`downstream-executor\` | behavioral-evidence: semantic-control; observed-failure: no; result-class: failure; firing-path: file:skills/product-rd-workflow/SKILL.md#must obtain approval before it lands | \`updated\` | \`product-rd-workflow/SKILL.md\` |"
commit_case "case G: mixed rows"; run_gate
[ "$RC" != "0" ] && ok "G mixed rows -> still red" || fail "G must not pass (a real behavior change riding on a withdrawal)"

# ---- H: an addition offset by a deletion, with a bogus anchor, must be red ----
#      Independent challenge, CHALLENGE-1: delete unrelated text to go net negative, add a rule, point at an anchor that does not exist.
new_case case-h; withdraw_fixture
printf '\n- Every smuggled fixture rule must be rejected by the withdrawal class. zzsmuggled\n' >> "$REPO/$OWNER_REF"
add_row "| A smuggled rule hidden behind an offsetting deletion | \`downstream-executor\` | behavioral-evidence: source-refuted; observed-failure: no; result-class: failure | \`updated\` | zero-loss: \`README.md#no-such-anchor-exists-here\`; refuting source: $SRC; \`product-rd-workflow/SKILL.md\` |"
commit_case "case H: offset addition with bogus anchor"; run_gate
[ "$RC" != "0" ] && ok "H offset addition with a bogus anchor -> still red" || fail "H must not pass (new normative line / anchor does not resolve)"

# ---- I: a script change with no deletion must be red (the old proxy predicate could not see scripts) ----
new_case case-i
printf '\n# fixture: an added shell line that changes behaviour without matching any prose predicate\n' >> "$REPO/skills/product-rd-workflow/scripts/check-agent-contract-coverage.sh"
add_row "| A script change wearing the withdrawal label with nothing deleted | \`downstream-executor\` | behavioral-evidence: source-refuted; observed-failure: no; result-class: failure | \`updated\` | zero-loss: \`$ZLOSS#零损失义务对照\`; refuting source: $SRC; \`product-rd-workflow/SKILL.md\` |"
commit_case "case I: script change, no deletion"; run_gate
[ "$RC" != "0" ] && ok "I script change with no deletion -> still red" || fail "I must not pass (not .md, and nothing deleted)"

# ---- J: an `Always` rule with no deletion must be red (the old predicate excluded always on purpose) ----
new_case case-j
printf '\n- Always authenticate fixture requests before dispatch.\n' >> "$REPO/$OWNER_REF"
add_row "| An Always-phrased rule wearing the withdrawal label with nothing deleted | \`downstream-executor\` | behavioral-evidence: source-refuted; observed-failure: no; result-class: failure | \`updated\` | zero-loss: \`$ZLOSS#零损失义务对照\`; refuting source: $SRC; \`product-rd-workflow/SKILL.md\` |"
commit_case "case J: Always rule, no deletion"; run_gate
[ "$RC" != "0" ] && ok "J Always rule with no deletion -> still red" || fail "J must not pass (it adds lines)"

# ---- K: a mode change plus one real deletion must be red ----
#      Independent review: chmod shows as M in --name-status and as 0/0 in --numstat.
new_case case-k; withdraw_fixture
chmod 755 "$REPO/skills/product-rd-workflow/references/adr-convention.md"
add_row "| A mode change riding along with a genuine deletion | \`downstream-executor\` | behavioral-evidence: source-refuted; observed-failure: no; result-class: failure | \`updated\` | zero-loss: \`$ZLOSS#零损失义务对照\`; refuting source: $SRC; \`product-rd-workflow/SKILL.md\` |"
commit_case "case K: chmod plus deletion"; run_gate
[ "$RC" != "0" ] && ok "K mode change plus deletion -> still red" || fail "K must not pass (numstat does not show the mode change)"

# ---- L: a pointer path that leaves the repository must be red ----
new_case case-l; withdraw_fixture
add_row "| A withdrawal whose zero-loss pointer escapes the repository | \`downstream-executor\` | behavioral-evidence: source-refuted; observed-failure: no; result-class: failure | \`updated\` | zero-loss: \`../../../etc/hosts#localhost\`; refuting source: $SRC; \`product-rd-workflow/SKILL.md\` |"
commit_case "case L: traversal pointer"; run_gate
[ "$RC" != "0" ] && ok "L pointer leaving the repository -> still red" || fail "L must not pass (the path escapes the repository)"

# ---- M: an anchor that is an existing but meaningless one-character substring must be red ----
new_case case-m; withdraw_fixture
add_row "| A withdrawal whose anchor is a bare existing substring | \`downstream-executor\` | behavioral-evidence: source-refuted; observed-failure: no; result-class: failure | \`updated\` | zero-loss: \`$ZLOSS#a\`; refuting source: $SRC; \`product-rd-workflow/SKILL.md\` |"
commit_case "case M: one-character substring anchor"; run_gate
[ "$RC" != "0" ] && ok "M one-character substring anchor -> still red" || fail "M must not pass (the anchor is not on a heading)"

# ---- N: an anchor that is an existing but unrelated word must be red ----
new_case case-n; withdraw_fixture
add_row "| A withdrawal whose anchor is an unrelated existing word | \`downstream-executor\` | behavioral-evidence: source-refuted; observed-failure: no; result-class: failure | \`updated\` | zero-loss: \`$ZLOSS#survives-verbatim\`; refuting source: $SRC; \`product-rd-workflow/SKILL.md\` |"
commit_case "case N: unrelated existing substring anchor"; run_gate
[ "$RC" != "0" ] && ok "N unrelated word as anchor -> still red" || fail "N must not pass (the anchor is not on a heading)"

# ---- O: the existing semantic-control path must not regress (paired with a RED row) ----
new_case case-o
printf '\n- Every fixture control rule must be recorded before it lands. zzsemctl\n' >> "$REPO/$OWNER_REF"
add_row "| An unchanged control alongside a RED-baseline row | \`downstream-executor\` | behavioral-evidence: semantic-control; observed-failure: no; result-class: failure; firing-path: file:skills/product-rd-workflow/SKILL.md#must be recorded before it lands | \`updated\` | \`product-rd-workflow/SKILL.md\` |"
add_row "| The behaviour change the control accompanies | \`downstream-executor\` | behavioral-evidence: RED-baseline; observed-failure: yes; result-class: failure; firing-path: file:skills/product-rd-workflow/SKILL.md#must be recorded before it lands | \`updated\` | \`product-rd-workflow/SKILL.md\` |"
commit_case "case O: semantic-control beside RED-baseline"; run_gate
[ "$RC" = "0" ] && ok "O semantic-control + RED-baseline -> green (no regression)" || { echo "--- O ---"; printf '%s\n' "$OUT" | tail -3; fail "O existing path regressed"; }

# ---- P: a map that does not account verbatim for the deleted text must be red ----
new_case case-p; withdraw_fixture
python3 - "$REPO/$ZLOSS" <<'PYP'
import io,sys
p=sys.argv[1]
io.open(p,'w',encoding='utf-8').write("# 零损失义务对照\n\n| before 义务 | 去向 |\n| --- | --- |\n| 某条义务 | survives-verbatim: 别处 |\n")
PYP
add_row "| A withdrawal whose map does not quote what was removed | \`downstream-executor\` | behavioral-evidence: source-refuted; observed-failure: no; result-class: failure | \`updated\` | zero-loss: \`$ZLOSS#零损失义务对照\`; refuting source: $SRC; \`product-rd-workflow/SKILL.md\` |"
commit_case "case P: map does not account for deleted text"; run_gate
[ "$RC" != "0" ] && ok "P map does not account verbatim for the deleted text -> still red" || fail "P must not pass (what was deleted is not copied out)"

echo
if [ "$fails" = "0" ]; then
  echo "all frozen cases behaved as specified"
else
  echo "frozen cases did not all behave as specified"
  exit 1
fi
