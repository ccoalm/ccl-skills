#!/usr/bin/env bash
# Regression test for the prose_redirect_target ADVISORY in eval-routing.rb.
#
# A Skip redirect that names an "owner"/"reviewer" but resolves to no backticked
# installed skill is an unresolvable prose dead-end — the exact class that let
# grill-me's "→ the adversarial or delete-code review owner" slip past the gate
# (the arrow regex captured bare "the" and dropped it as generic English). The
# finding is ADVISORY: reported, NEVER blocks.
set -euo pipefail
# Ruby takes its encoding from the locale; under a POSIX/unset locale it reads the UTF-8 skill text as US-ASCII and crashes. Pin UTF-8, as CI runs.
case " ${RUBYOPT:-} " in *" -Ku "*) ;; *) export RUBYOPT="-Ku${RUBYOPT:+ $RUBYOPT}" ;; esac

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
EVAL="$SCRIPT_DIR/eval-routing.rb"
[ -f "$EVAL" ] || { echo "FAIL: eval-routing.rb not found: $EVAL" >&2; exit 1; }
command -v ruby >/dev/null 2>&1 || { echo "test_eval_routing_prose_target: SKIP (ruby unavailable)"; exit 0; }

TMP="$(mktemp -d "${TMPDIR:-/tmp}/proseadv.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT
fail() { echo "FAIL: $*" >&2; exit 1; }

# A resolvable owner: the clause carries a backticked installed skill -> must NOT fire.
mkdir -p "$TMP/skills/resolvable"
cat > "$TMP/skills/resolvable/SKILL.md" <<'EOF'
---
name: resolvable
description: resolvable / aaa — fixture. Skip code review → `dead-end`'s review owner; done.
---
body
EOF

# The dead-end: prose owner, no backticked skill -> MUST fire.
mkdir -p "$TMP/skills/dead-end"
cat > "$TMP/skills/dead-end/SKILL.md" <<'EOF'
---
name: dead-end
description: dead-end / bbb — fixture. Skip code review → the adversarial or delete-code review owner; tests → testing.
---
body
EOF

# A generic non-owner bare redirect (no owner/reviewer noun) -> must NOT fire.
mkdir -p "$TMP/skills/generic"
cat > "$TMP/skills/generic/SKILL.md" <<'EOF'
---
name: generic
description: generic / ccc — fixture. Skip implementation → the relevant stack/dev skill; done.
---
body
EOF

# A CHAINED redirect: a prose owner FOLLOWED by a second arrow to a backticked
# skill. The clause must stop at the second arrow, so the prose dead-end still
# fires (a later backticked skill must not suppress an earlier prose target).
mkdir -p "$TMP/skills/chained"
cat > "$TMP/skills/chained/SKILL.md" <<'EOF'
---
name: chained
description: chained / ddd — fixture. Skip review → the review owner → `dead-end`; done.
---
body
EOF

JSON="$TMP/out.json"
set +e
out="$(ruby "$EVAL" "$TMP" --json "$JSON" 2>&1)"; rc=$?
set -e

# (1) Advisory NEVER blocks.
[ "$rc" -eq 0 ] || fail "prose advisory must not block (rc=$rc)\n$out"
[ -f "$JSON" ] || fail "no JSON report written\n$out"

# (2) Fires for the dead-end skill.
grep -q '"type": "prose_redirect_target"' "$JSON" || fail "expected a prose_redirect_target finding\n$(cat "$JSON")"
grep -q 'dead-end skip redirect' "$JSON" || fail "dead-end skill not named in the finding\n$(cat "$JSON")"

# (3) Fires for the CHAINED prose owner even though a later arrow points at a
# backticked skill (the clause must stop at the second arrow).
grep -q 'chained skip redirect' "$JSON" || fail "chained prose dead-end not flagged (clause spilled past the next arrow?)\n$(cat "$JSON")"

# (4) No false positive on the backticked-resolvable owner or the generic
# non-owner redirect. Grep the whole report for each skill's detail text — in
# pretty JSON "type" and "detail" are on SEPARATE lines, so a naive
# `grep type | grep detail` would be vacuous and always pass.
grep -q '"resolvable skip redirect' "$JSON" && fail "false positive: backticked-resolvable owner flagged\n$(cat "$JSON")"
grep -q '"generic skip redirect' "$JSON" && fail "false positive: generic non-owner redirect flagged\n$(cat "$JSON")"

# ---------------------------------------------------------------------------
# Triggers written as a leading "a / b / c" list are claims too: without this a
# description that uses no "Use when" section contributes nothing to compare.
# ---------------------------------------------------------------------------
lead() { # <root> <name> <description>
  mkdir -p "$1/skills/$2"
  printf '%s\n' '---' "name: $2" "description: \"$3\"" '---' 'body' > "$1/skills/$2/SKILL.md"
}
run_lead() {
  set +e
  lead_out="$(ruby "$EVAL" "$1" --json "$1/out.json" 2>&1)"; lead_rc=$?
  set -e
}

# (5) Two owners leading with the same phrase and no redirect => blocking.
lead "$TMP/clash" one "alpha task / shared phrase / beta → do the first thing."
lead "$TMP/clash" two "gamma task / shared phrase：the second thing. Other work → elsewhere."
run_lead "$TMP/clash"
[ "$lead_rc" -eq 1 ] || fail "a phrase two skills lead with must block (rc=$lead_rc)\n$lead_out"
grep -q '"trigger": "shared phrase"' "$TMP/clash/out.json" || fail "the shared leading phrase is not named\n$lead_out"

# (6) A plain "X → skill" pointer outside a Skip section disambiguates the pair.
lead "$TMP/clear" one "alpha task / shared phrase / beta → do the first thing。gamma → two。"
lead "$TMP/clear" two "gamma task / shared phrase：the second thing."
run_lead "$TMP/clear"
[ "$lead_rc" -eq 0 ] || fail "a pointer between the two owners must disambiguate (rc=$lead_rc)\n$lead_out"

# (7) Slashes inside later prose are not triggers.
lead "$TMP/prose" one "alpha → first thing, for red / blue / green。"
lead "$TMP/prose" two "beta → second thing, for red / blue / green。"
run_lead "$TMP/prose"
[ "$lead_rc" -eq 0 ] || fail "slashes after the leading list must not count as triggers (rc=$lead_rc)\n$lead_out"

# (8) A word with a hyphen after an arrow must be an installed skill, wrapped,
# backticked or bare: a renamed skill must not leave a pointer to nothing. Each
# line is "expected name|description text".
while IFS='|' read -r name pointer; do
  lead "$TMP/gone" one "alpha / beta → do it。${pointer}"
  lead "$TMP/gone" two-skill "delta → do that。"
  run_lead "$TMP/gone"
  [ "$lead_rc" -eq 1 ] || fail "an unknown target must block: ${pointer} (rc=$lead_rc)\n$lead_out"
  grep -qF "redirect to \`${name}\` but" "$TMP/gone/out.json" || fail "the unknown target is not named: ${pointer}\n$lead_out"
done <<'POINTERS'
gone-skill|gamma → gone-skill。
gone-skill|gamma → （`gone-skill`）。
gone-skill|gamma → “gone-skill”。
gone-skill|gamma → **gone-skill**。
gone-skill|gamma →　gone-skill。
gone-skill|gamma → `gone-skill`。
gone-skill|gamma → <gone-skill>。
gone-skill|gamma → 《gone-skill》。
gone-skill|gamma → gone-skill.
gone-skill|gamma → gone-skill, then
gone-skill|gamma → gone-skill(when needed)
gone-skill|gamma → gone-skill做A/B测试
gone--skill|gamma → gone--skill。
3d-gone|gamma → 3d-gone。
123-456|gamma → 123-456。
Gone-skill|gamma → Gone-skill。
./gone-skill|gamma → `./gone-skill`。
--dry-run|gamma → --dry-run。
gone-skill|gamma->one->gone-skill
one+gone-skill|gamma → one+gone-skill。
`one`+gone-skill|gamma → `one`+gone-skill。
one+`gone-skill`|gamma → one+`gone-skill`。
`two-`skill|gamma → `two-`skill。
gone-skill|Skip gamma → gone-skill。
gone|Skip gamma → `gone`。
`gone`+backup|Skip gamma → `gone`+backup。
import-data_v2.csv|gamma → import-data_v2.csv。
my-dir/run|gamma → my-dir/run。
POINTERS

# A word without a hyphen is prose or a command.
while IFS= read -r pointer; do
  lead "$TMP/other" one "alpha / beta → do it。${pointer}"
  run_lead "$TMP/other"
  [ "$lead_rc" -eq 0 ] && ! grep -q 'redirect to' "$TMP/other/out.json" || fail "not a pointer to a skill: ${pointer} (rc=$lead_rc)\n$lead_out"
done <<'POINTERS'
gamma → `pytest` runs the tests.
gamma → pytest。
gamma → 需要 pre-commit 的改动。
Skip gamma → `git status`。
Skip gamma → stack skill。
POINTERS

# A file name does not stand for the installed skill it starts with.
lead "$TMP/file" one "alpha / shared phrase → do it。more → (two-skill.md)。"
lead "$TMP/file" two-skill "beta / shared phrase → do that。"
run_lead "$TMP/file"
[ "$lead_rc" -eq 1 ] && grep -q '"type": "exact_trigger_collision"' "$TMP/file/out.json" &&
  grep -q 'redirect to `two-skill.md` but' "$TMP/file/out.json" ||
  fail "a file name must not count as a pointer to a skill (rc=$lead_rc)\n$lead_out"
# In a chain of ASCII arrows every name counts, without the next arrow's hyphen.
lead "$TMP/chain" one "alpha->two-skill->three-skill"
lead "$TMP/chain" two-skill "beta → do that。"
lead "$TMP/chain" three-skill "gamma → do that。"
run_lead "$TMP/chain"
[ "$lead_rc" -eq 0 ] || fail "a chain of installed skills must pass (rc=$lead_rc)\n$lead_out"
rm -r "$TMP/chain/skills/three-skill"
run_lead "$TMP/chain"
[ "$lead_rc" -eq 1 ] || fail "the second name in a chain must be checked (rc=$lead_rc)\n$lead_out"

# (9) The list ends at an English sentence: neither Skip prose nor the next
# sentence is a trigger.
lead "$TMP/skip" one "Alpha work. Skip red / blue / green → two."
lead "$TMP/skip" two "Beta work. Skip red / blue / green → three."
lead "$TMP/skip" three "Gamma work. Skip red / blue / green → elsewhere."
lead "$TMP/skip" four "Delta work. Covers red / blue / green."
lead "$TMP/skip" five "Epsilon work. Covers red / blue / green."
run_lead "$TMP/skip"
[ "$lead_rc" -eq 0 ] || fail "prose after the first sentence must not count as triggers (rc=$lead_rc)\n$lead_out"

# Slashes inside an English sentence are prose, not a list of triggers.
# Each is paired with a real list that claims the same word, so that either one
# being read as a list is enough to collide.
for prose in "Build services using Go / Redis / Kafka. Details → elsewhere." \
  "Tools:MySQL / Redis / MongoDB → elsewhere."; do
  lead "$TMP/prose" one "$prose"
  lead "$TMP/prose" two "Cache / Redis / Queue → elsewhere."
  run_lead "$TMP/prose"
  [ "$lead_rc" -eq 0 ] || fail "an English sentence with slashes is not a trigger list: $prose (rc=$lead_rc)\n$lead_out"
done

# (10) An unquoted Use-when sentence does not switch the leading list off.
lead "$TMP/mixed" one "alpha / shared phrase / beta → do work. Use when needed."
lead "$TMP/mixed" two "gamma / shared phrase / delta → other work."
run_lead "$TMP/mixed"
[ "$lead_rc" -eq 1 ] || fail "a Use-when sentence without quoted triggers must not hide the list (rc=$lead_rc)\n$lead_out"

# (11) A description that opens with an English purpose lists its triggers after
# the "Triggers:" label. Without reading that label, two owners of one phrase
# pass unnoticed. A dot inside a name (Node.js) does not end the list, and the
# phrase counts as the first, a middle or the last item. Quoted text after "when
# to use" wording must not make the list disappear.
for list in "shared phrase, alpha." "alpha, Shared Phrase, Node.js." "Node.js, alpha, shared phrase." "Node.js, shared phrase. Gamma → elsewhere." \
  "shared phrase, use when \\\"ready\\\"."; do
  lead "$TMP/label" one "Do the first thing. Triggers: $list"
  lead "$TMP/label" two "Do the second thing. Triggers: beta, shared phrase, 中文触发词."
  run_lead "$TMP/label"
  [ "$lead_rc" -eq 1 ] && grep -qi '"trigger": "shared phrase"' "$TMP/label/out.json" ||
    fail "a phrase listed after Triggers: by two skills must block: $list (rc=$lead_rc)\n$lead_out"
done
lead "$TMP/label" one "Do the first thing. Triggers: alpha, shared phrase. Gamma → two."
run_lead "$TMP/label"
[ "$lead_rc" -eq 0 ] || fail "a pointer after the labelled list must disambiguate (rc=$lead_rc)\n$lead_out"
lead "$TMP/label" one "Do shared phrase, beta, and more. Triggers: alpha. Covers shared phrase, beta."
run_lead "$TMP/label"
[ "$lead_rc" -eq 0 ] || fail "prose around the labelled list must not count as triggers (rc=$lead_rc)\n$lead_out"

echo "test_eval_routing_prose_target: ok"
