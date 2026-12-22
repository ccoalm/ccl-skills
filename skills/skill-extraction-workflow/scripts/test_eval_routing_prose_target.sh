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

# (8) A backticked target outside a Skip section that is not installed blocks,
# and a bare one is reported, wrapped or not, exactly as inside a Skip section.
# Skill names carry a hyphen; a backticked single word there is a command.
lead "$TMP/gone" one "alpha / beta → do it。gamma → （\`gone-skill\`）。"
run_lead "$TMP/gone"
[ "$lead_rc" -eq 1 ] || fail "a dangling backticked pointer outside Skip must block (rc=$lead_rc)\n$lead_out"
grep -q '"type": "dangling_redirect"' "$TMP/gone/out.json" || fail "the dangling pointer is not named\n$lead_out"
lead "$TMP/bare" one "alpha / beta → do it。gamma → gone-skill。"
run_lead "$TMP/bare"
[ "$lead_rc" -eq 0 ] || fail "a bare unknown target is advisory only (rc=$lead_rc)\n$lead_out"
grep -q 'bare redirect to gone-skill' "$TMP/bare/out.json" || fail "a bare unknown target outside Skip must be reported\n$lead_out"

lead "$TMP/cmd" one "alpha / beta → \`pytest\` runs the tests."
run_lead "$TMP/cmd"
[ "$lead_rc" -eq 0 ] || fail "a command after an arrow is not a pointer (rc=$lead_rc)\n$lead_out"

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
lead "$TMP/prose" one "Build services using Go / Redis / Kafka for billing."
lead "$TMP/prose" two "Monitor infrastructure using MySQL / Redis / MongoDB for operations."
run_lead "$TMP/prose"
[ "$lead_rc" -eq 0 ] || fail "an English sentence with slashes is not a trigger list (rc=$lead_rc)\n$lead_out"

# (10) An unquoted Use-when sentence does not switch the leading list off.
lead "$TMP/mixed" one "alpha / shared phrase / beta → do work. Use when needed."
lead "$TMP/mixed" two "gamma / shared phrase / delta → other work."
run_lead "$TMP/mixed"
[ "$lead_rc" -eq 1 ] || fail "a Use-when sentence without quoted triggers must not hide the list (rc=$lead_rc)\n$lead_out"

echo "test_eval_routing_prose_target: ok"
