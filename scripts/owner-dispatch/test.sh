#!/usr/bin/env bash
# RED -> GREEN behavioral + adversarial suite for the owner-dispatch firing gate.
# Each case proves: WITHOUT the rule the action proceeds silently (baseline);
# WITH it the gate fires; and the safety invariants (fail-open, symlink-safe,
# per-session, no-trap, CI anti-bypass) hold.
set -u
ENGINE="$(cd "$(dirname "$0")" && pwd)/owner-dispatch.sh"
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %s\n     %s\n' "$1" "${2:-}"; }

WORK=$(mktemp -d) || { echo "FATAL: mktemp -d failed (no writable TMPDIR)"; exit 1; }
trap 'rm -rf "$WORK"' EXIT
REPO="$WORK/prod"; mkdir -p "$REPO/src"
git -C "$REPO" init -q
git -C "$REPO" config user.email t@t; git -C "$REPO" config user.name t
echo "package x" > "$REPO/src/foo.go"; echo "# readme" > "$REPO/README.md"
git -C "$REPO" add -A; git -C "$REPO" commit -qm init
BDIR="$(git -C "$REPO" rev-parse --absolute-git-dir)/owner-dispatch"

edit() { printf '{"tool_name":"Edit","tool_input":{"file_path":"%s"},"session_id":"%s"}' "$1" "${2:-S0}"; }
bashj(){ printf '{"tool_name":"Bash","tool_input":{"command":"%s"}}' "$1"; }
bashjs(){ printf '{"tool_name":"Bash","tool_input":{"command":"%s"},"session_id":"%s"}' "$1" "$2"; }
stopj(){ printf '{"session_id":"%s"}' "${1:-}"; }
# opt-in now requires the config to be TRACKED at the git top-level, so commit it.
config(){ cat > "$REPO/.owner-dispatch.json"; ( cd "$REPO" && git add .owner-dispatch.json && git commit -q -m cfg -- .owner-dispatch.json ) >/dev/null 2>&1 || true; }
decision(){ jq -r '.hookSpecificOutput.permissionDecision // "allow"' 2>/dev/null; }
sdecision(){ local o; o=$(cat); [ -z "$o" ] && { echo stop; return; }; printf '%s' "$o" | jq -r '.decision // "stop"' 2>/dev/null; }

echo "owner-dispatch suite"

# 1. RED baseline: no config => silent allow.
out=$(edit "$REPO/src/foo.go" | bash "$ENGINE" pretool)
[ -z "$out" ] && ok "baseline: no config => silent allow" || bad "baseline" "got:$out"

config <<'JSON'
{ "enabled": true, "strict": false, "gate_bash": true,
  "product_globs": ["src/**"], "exclude_globs": ["**/*_test.*"],
  "owner_hint": "product-rd-workflow + the stack *-dev owner" }
JSON

# 2. GREEN gated edit, no boundary => ask.
[ "$(edit "$REPO/src/foo.go" S1 | bash "$ENGINE" pretool | decision)" = ask ] && ok "gated edit, no boundary => ask" || bad "expected ask"
# 3. excluded test file => allow.
echo x > "$REPO/src/foo_test.go"
[ -z "$(edit "$REPO/src/foo_test.go" | bash "$ENGINE" pretool)" ] && ok "excluded *_test.* => allow" || bad "excluded"
# 4. non-product => allow.
[ -z "$(edit "$REPO/README.md" | bash "$ENGINE" pretool)" ] && ok "non-product README => allow" || bad "README"
# 5. boundary recorded => allow.
( cd "$REPO" && bash "$ENGINE" record --owners "product-rd-workflow,go-dev" >/dev/null )
[ -z "$(edit "$REPO/src/foo.go" | bash "$ENGINE" pretool)" ] && ok "boundary recorded => allow" || bad "boundary allow"
# 5b. boundary SURVIVES a FORWARD HEAD move. Validity requires ancestry, not equality: the gate
#     requires recording before the first gated edit, and a delivery's own commit lands
#     after that edit — so pinning invalidated every committing delivery's own boundary and
#     made Stop report it as "never recorded". This asserts the HEAD-independent lifetime
#     ONLY — it does not assert anything about actor identity, which the gate does not
#     enforce (see the residual note on boundary_valid).
git -C "$REPO" commit -q --allow-empty -m moved
out_v5=$(edit "$REPO/src/foo.go" | bash "$ENGINE" pretool); st_v5=$?
[ "$st_v5" = 0 ] && [ -z "$out_v5" ] \
  && ok "boundary survives HEAD move => allow" || bad "V5: HEAD move must not invalidate a boundary"
# 5b-2. …but only FORWARD. A history discontinuity (switch to an unrelated branch, or a
#       reset onto a divergent commit) is a different piece of work and must re-fire the
#       gate. Equality caught this incidentally; ancestry catches it on purpose.
_orig_branch=$(git -C "$REPO" symbolic-ref --short HEAD); _orig_head=$(git -C "$REPO" rev-parse HEAD)
# Build a genuine SIBLING line (fork from the commit before the current tip, then add its own
# commit). Simply checking out the recorded commit is not a discontinuity — it is the very
# point the boundary was recorded at, so ancestry legitimately still holds there.
git -C "$REPO" branch od-diverge "HEAD~1" >/dev/null 2>&1
git -C "$REPO" checkout -q od-diverge && git -C "$REPO" commit -q --allow-empty -m "divergent work"
git -C "$REPO" checkout -q "$_orig_branch"
( cd "$REPO" && bash "$ENGINE" record --owners "product-rd-workflow,go-dev" >/dev/null )  # record on THIS line
# POSITIVE CONTROL: prove the fresh record is actually valid HERE first. Without it, a
# broken/malformed record would also produce `ask` after the switch and the test would pass
# without demonstrating that the switch is what invalidated it.
[ -z "$(edit "$REPO/src/foo.go" | bash "$ENGINE" pretool)" ] \
  && ok "discontinuity control: fresh record valid on its own line => allow" || bad "V5b control: fresh record must be valid before the switch"
git -C "$REPO" checkout -q od-diverge                       # jump to the unrelated line
[ "$(edit "$REPO/src/foo.go" | bash "$ENGINE" pretool | decision)" = ask ] \
  && ok "boundary does NOT survive a history discontinuity => ask" || bad "V5b: divergent history must re-fire the gate"
# …and it is the discontinuity specifically, not a generic invalidation: the state must be
# reported as `discontinuous`, never collapsed into "never recorded".
( cd "$REPO" && bash "$ENGINE" status ) 2>/dev/null | grep -q "^boundary: discontinuous" \
  && ok "status: divergent-line boundary reported as discontinuous" || bad "V5b: must report discontinuous, not absent"
# 5b-4. A `git replace --graft` must NOT be able to manufacture the missing ancestry.
#       merge-base honours replacement refs by default, so without GIT_NO_REPLACE_OBJECTS a
#       graft turns this same divergent state back into "valid". Assert the real-object answer.
_rec_head=$(jq -r '.head' "$BDIR/boundary.json" 2>/dev/null)
if git -C "$REPO" replace --graft "$(git -C "$REPO" rev-parse HEAD)" "$_rec_head" >/dev/null 2>&1; then
  [ "$(edit "$REPO/src/foo.go" | bash "$ENGINE" pretool | decision)" = ask ] \
    && ok "graft cannot fake ancestry (replacement refs ignored)" || bad "V5d: replace --graft bypassed the continuity check"
  git -C "$REPO" replace -d "$(git -C "$REPO" rev-parse HEAD)" >/dev/null 2>&1
else
  ok "graft fixture unavailable on this git => skipped (not a pass for the graft path)"
fi
# 5b-5. …and the LEGACY graft path too. GIT_NO_REPLACE_OBJECTS does not disable
#       `.git/info/grafts` (verified on git 2.50) — only GIT_GRAFT_FILE does, so both are
#       load-bearing and this fixture is what keeps the second one from being dropped.
_gitdir=$(git -C "$REPO" rev-parse --absolute-git-dir)
mkdir -p "$_gitdir/info"
printf '%s %s\n' "$(git -C "$REPO" rev-parse HEAD)" "$_rec_head" > "$_gitdir/info/grafts"
[ "$(edit "$REPO/src/foo.go" | bash "$ENGINE" pretool | decision)" = ask ] \
  && ok "legacy info/grafts cannot fake ancestry either" || bad "V5e: info/grafts bypassed the continuity check"
rm -f "$_gitdir/info/grafts"
git -C "$REPO" checkout -q "$_orig_branch" && git -C "$REPO" reset -q --hard "$_orig_head"
git -C "$REPO" branch -qD od-diverge 2>/dev/null
# 5b-3. The ancestry probe must FAIL CLOSED on every unusable recorded head — a gc'd or
#       shallow-clone-missing object, a malformed value, or a missing field must re-fire the
#       gate, never silently satisfy it. (merge-base exits non-zero for both "not an
#       ancestor" and "bad object"; both must land on ask.)
( cd "$REPO" && bash "$ENGINE" record --owners "product-rd-workflow,go-dev" >/dev/null )
for _bad in '"0000000000000000000000000000000000000000"' '"not-a-sha"' '""' 'null'; do
  jq ".head = $_bad" "$BDIR/boundary.json" > "$BDIR/b.tmp" && mv "$BDIR/b.tmp" "$BDIR/boundary.json"
  [ "$(edit "$REPO/src/foo.go" | bash "$ENGINE" pretool | decision)" = ask ] \
    || { bad "V5c: unusable recorded head ($_bad) must fail closed"; _v5c_bad=1; }
done
[ -n "${_v5c_bad:-}" ] || ok "unusable recorded head fails closed (bad/malformed/empty/null)"
# 5c-2. …and it must be labelled `absent`, NOT `discontinuous`. A well-formed but nonexistent
#       sha (all-zero, gc'd, shallow-clone-missing) is an unusable record — reporting "a
#       branch switch moved HEAD off it" would be exactly the false diagnosis this change
#       set exists to remove, just relocated to a new state.
jq '.head = "0000000000000000000000000000000000000000"' "$BDIR/boundary.json" > "$BDIR/b.tmp" && mv "$BDIR/b.tmp" "$BDIR/boundary.json"
( cd "$REPO" && bash "$ENGINE" status ) 2>/dev/null | grep -q "^boundary: absent" \
  && ok "status: nonexistent recorded commit => absent, not discontinuous" || bad "V5c2: nonexistent sha must not claim discontinuity"
# 5c-3. UNBORN repo fails closed. This is a deliberate change from the old equality rule,
#       which ALLOWED here: unborn `rev-parse HEAD` prints "HEAD" on stdout and fails, so the
#       old helper produced "HEAD\nNO_HEAD" on both sides and they compared equal. An unborn
#       repo has no line of work to be continuous with, and orphan-branch switches must not
#       satisfy the gate. Uses its own throwaway repo so the shared fixture is untouched.
UB=$(mktemp -d); git init -q "$UB"; git -C "$UB" config user.email t@t; git -C "$UB" config user.name t
mkdir -p "$UB/src"; echo "package main" > "$UB/src/foo.go"
printf '%s' '{ "enabled": true, "product_globs": ["src/**"] }' > "$UB/.owner-dispatch.json"
git -C "$UB" add .owner-dispatch.json >/dev/null 2>&1      # tracked-in-index, never committed
( cd "$UB" && bash "$ENGINE" record --owners "product-rd-workflow" >/dev/null 2>&1 )
[ "$(edit "$UB/src/foo.go" | ( cd "$UB" && bash "$ENGINE" pretool ) | decision)" = ask ] \
  && ok "unborn repo fails closed even after record (was allow under equality)" || bad "V5c3: unborn repo must fail closed"
rm -rf "$UB"
# 5c. expired boundary (TTL) => ask. TTL is now the only bound on boundary reuse at the
#     PreToolUse layer, so it carries its own assertion. Leaves an INVALID boundary behind
#     on purpose — case 6 (strict => deny) depends on that state.
( cd "$REPO" && bash "$ENGINE" record --owners "product-rd-workflow,go-dev" --ttl 0 >/dev/null )
[ "$(edit "$REPO/src/foo.go" | bash "$ENGINE" pretool | decision)" = ask ] && ok "boundary expired (TTL) => ask" || bad "V3: expired boundary must ask"
# 5d. `status` reports the real state, not a valid/not-valid collapse. It is the command an
#     agent runs to diagnose a block, so it must separate expired from never-recorded.
( cd "$REPO" && bash "$ENGINE" status ) 2>/dev/null | grep -q "^boundary: expired" \
  && ok "status: expired boundary reported as expired" || bad "status must report expired"
rm -f "$BDIR/boundary.json"
( cd "$REPO" && bash "$ENGINE" status ) 2>/dev/null | grep -q "^boundary: absent" \
  && ok "status: no boundary reported as absent" || bad "status must report absent"
# 5e. a malformed/non-integer expiry is NOT "expired" — it is an unparseable record, so the
#     label must stay on the conservative side rather than implying a usable record existed.
( cd "$REPO" && bash "$ENGINE" record --owners "x" >/dev/null )
jq '.expires_at = true' "$BDIR/boundary.json" > "$BDIR/b.tmp" && mv "$BDIR/b.tmp" "$BDIR/boundary.json"
( cd "$REPO" && bash "$ENGINE" status ) 2>/dev/null | grep -q "^boundary: absent" \
  && ok "status: non-integer expires_at => absent, not expired" || bad "malformed expiry must not report expired"
[ "$(edit "$REPO/src/foo.go" | bash "$ENGINE" pretool | decision)" = ask ] \
  && ok "malformed expiry: gate fails closed (ask, never allow)" || bad "malformed expiry must ask"
rm -f "$BDIR/boundary.json"
( cd "$REPO" && bash "$ENGINE" record --owners "product-rd-workflow,go-dev" --ttl 0 >/dev/null )

# 6. strict => deny.
config <<'JSON'
{ "enabled": true, "strict": true, "product_globs": ["src/**"] }
JSON
[ "$(edit "$REPO/src/foo.go" | bash "$ENGINE" pretool | decision)" = deny ] && ok "strict => deny" || bad "strict deny"
# 6b. strict downgrades to ask when state dir is unsafe (symlinked).
rm -rf "$BDIR"; ln -s /nonexistent-target "$BDIR"
[ "$(edit "$REPO/src/foo.go" | bash "$ENGINE" pretool | decision)" = ask ] && ok "strict + unsafe state dir => downgrade to ask (no brick)" || bad "strict downgrade"
rm -f "$BDIR"
# 6c. strict deny has an escape: a per-session waiver lets a narrow exempt edit proceed.
mkdir -p "$BDIR"; touch "$BDIR/s.SX.waiver"
[ -z "$(edit "$REPO/src/foo.go" SX | bash "$ENGINE" pretool)" ] && ok "strict + per-session waiver => allow (escape, no brick)" || bad "strict waiver escape"
rm -rf "$BDIR"

# 7. Bash write-heuristic is RECORD-ONLY: it records the .bashwrite activity marker
#    and ALLOWS SILENTLY (no user `ask` popup); the Stop hook + ci are the gates.
config <<'JSON'
{ "enabled": true, "product_globs": ["src/**"], "gate_bash": true }
JSON
rm -rf "$BDIR"
[ -z "$( cd "$REPO" && bashjs "echo hi >> src/foo.go" S7 | bash "$ENGINE" pretool )" ] \
  && ok "bash write-heuristic => allow silently (no popup)" || bad "bash heuristic still prompts"
[ -r "$BDIR/s.S7.bashwrite" ] && ok "bash write-heuristic still records .bashwrite (Stop backstop)" || bad "bash heuristic did not record"
[ -z "$( cd "$REPO" && bashj "cat src/foo.go" | bash "$ENGINE" pretool )" ] && ok "bash read-only => allow" || bad "bash read"
rm -rf "$BDIR"

# 8. Stop per-session cap + cross-session isolation. Stop blocks only when this
#    session actually CHANGED a gated path vs the baseline captured at first touch
#    (PreToolUse fires BEFORE the edit, so: capture baseline THEN apply the edit).
rm -rf "$BDIR"
edit "$REPO/src/foo.go" S1 | bash "$ENGINE" pretool >/dev/null   # baseline (foo.go clean)
echo "// real gated edit" >> "$REPO/src/foo.go"                  # the edit applies => dirty
d1=$( cd "$REPO" && stopj S1 | bash "$ENGINE" stop | sdecision )
d2=$( cd "$REPO" && stopj S1 | bash "$ENGINE" stop | sdecision )
{ [ "$d1" = block ] && [ "$d2" = stop ]; } && ok "main Stop blocks once per session (cap)" || bad "stop cap" "$d1/$d2"
d3=$( cd "$REPO" && stopj S2 | bash "$ENGINE" stop | sdecision )
[ "$d3" = stop ] && ok "fresh session not starved by another session's marker" || bad "cross-session" "$d3"
git -C "$REPO" checkout -q -- . 2>/dev/null
# 8b. No session id => fail-open (never trap).
d=$( cd "$REPO" && stopj "" | bash "$ENGINE" stop | sdecision )
[ "$d" = stop ] && ok "no session id => stop fail-open" || bad "no-session stop" "$d"
# 8c. session-scoped waiver => allow (even with a real changed gated file).
rm -rf "$BDIR"
edit "$REPO/src/foo.go" S3 | bash "$ENGINE" pretool >/dev/null; echo "// e" >> "$REPO/src/foo.go"
touch "$BDIR/s.S3.waiver"
[ "$( cd "$REPO" && stopj S3 | bash "$ENGINE" stop | sdecision )" = stop ] && ok "session-scoped waiver => allow" || bad "waiver"
git -C "$REPO" checkout -q -- . 2>/dev/null; rm -rf "$BDIR"
# 8d. after record, a boundary supersedes markers => gated edit ALLOWED (pretool).
edit "$REPO/src/foo.go" S4 | bash "$ENGINE" pretool >/dev/null
( cd "$REPO" && bash "$ENGINE" record --owners "product-rd-workflow" >/dev/null )
[ -z "$(edit "$REPO/src/foo.go" S4 | bash "$ENGINE" pretool)" ] && ok "record boundary supersedes markers => allow" || bad "record supersede"
rm -rf "$BDIR"
# 8e. OVER-FIRE FIX: read-only/dispatch-only session (heuristic match, CLEAN tree)
#     records only the .bashwrite sentinel and must NOT block.
git -C "$REPO" checkout -q -- . 2>/dev/null; git -C "$REPO" clean -fdq 2>/dev/null
( cd "$REPO" && bashjs "cat src/foo.go | python3 -c 'print(1)'" S5 | bash "$ENGINE" pretool ) >/dev/null 2>&1
[ -r "$BDIR/s.S5.bashwrite" ] && [ ! -e "$BDIR/s.S5.touched" ] \
  && ok "read-only heuristic match records .bashwrite sentinel only" || bad "heuristic wrote wrong marker"
[ "$( cd "$REPO" && stopj S5 | bash "$ENGINE" stop | sdecision )" = stop ] \
  && ok "stop: read-only heuristic match + clean tree => allow (over-fire fix)" || bad "over-fire: clean tree blocked"
# 8f. heuristic session that DOES change a gated file => block.
echo "// real" >> "$REPO/src/foo.go"
[ "$( cd "$REPO" && stopj S5 | bash "$ENGINE" stop | sdecision )" = block ] \
  && ok "stop: heuristic session + changed gated path => block" || bad "true-positive lost"
git -C "$REPO" checkout -q -- . 2>/dev/null; rm -rf "$BDIR"
# 8g. config-shrink anti-bypass: a real gated edit still blocks even after the config
#     is shrunk to de-classify it (baseline globs are unioned with current globs).
edit "$REPO/src/foo.go" SG | bash "$ENGINE" pretool >/dev/null    # baseline globs incl. src/**
echo "// real gated edit" >> "$REPO/src/foo.go"
config <<'JSON'
{ "enabled": true, "product_globs": ["other/**"], "gate_bash": true }
JSON
[ "$( cd "$REPO" && stopj SG | bash "$ENGINE" stop | sdecision )" = block ] \
  && ok "stop: gated edit + config shrink => still block (baseline-glob union)" || bad "shrink false-negative"
git -C "$REPO" checkout -q -- . 2>/dev/null; rm -rf "$BDIR"
config <<'JSON'
{ "enabled": true, "strict": false, "gate_bash": true,
  "product_globs": ["src/**"], "owner_hint": "product-rd-workflow + the stack *-dev owner" }
JSON
# 8h. committed-in-session gated edit (clean tree) STILL blocks (baseline HEAD diff
#     sees the commit because `git diff <baseline-head>` compares to the work tree).
rm -rf "$BDIR"
edit "$REPO/src/foo.go" SH | bash "$ENGINE" pretool >/dev/null    # baseline = pre-edit HEAD
echo "// committed gated edit" >> "$REPO/src/foo.go"
git -C "$REPO" add -A; git -C "$REPO" commit -qm "committed in-session"   # tree clean, HEAD moved
[ "$( cd "$REPO" && stopj SH | bash "$ENGINE" stop | sdecision )" = block ] \
  && ok "stop: committed gated edit (clean tree) => still block (baseline HEAD diff)" || bad "commit false-pass"
rm -rf "$BDIR"
# 8h-2. Stop WORDING splits absent vs expired. Both still block; the message must not tell
#       an actor that recorded a boundary it "never recorded" one — that wording sent
#       diagnosis looking for a missing record when the record existed and had lapsed.
edit "$REPO/src/foo.go" SH2 | bash "$ENGINE" pretool >/dev/null
echo "// gated edit, no boundary at all" >> "$REPO/src/foo.go"
out_sh2=$( cd "$REPO" && stopj SH2 | bash "$ENGINE" stop 2>&1 )
# Assert the DECISION as well as the wording: grepping message text alone would pass on an
# allow response that happened to contain the same words.
[ "$(printf '%s' "$out_sh2" | sdecision)" = block ] \
  && printf '%s' "$out_sh2" | grep -q "never recorded an owner-dispatch boundary" \
  && ok "stop: absent boundary => block + 'never recorded' wording" || bad "S4 wording"
rm -rf "$BDIR"
edit "$REPO/src/foo.go" SH3 | bash "$ENGINE" pretool >/dev/null
echo "// gated edit, boundary recorded then expired" >> "$REPO/src/foo.go"
( cd "$REPO" && bash "$ENGINE" record --owners "product-rd-workflow" --ttl 0 >/dev/null )
out_sh3=$( cd "$REPO" && stopj SH3 | bash "$ENGINE" stop 2>&1 )
[ "$(printf '%s' "$out_sh3" | sdecision)" = block ] \
  && printf '%s' "$out_sh3" | grep -q "expired before this actor finished" \
  && ! printf '%s' "$out_sh3" | grep -q "never recorded an owner-dispatch boundary" \
  && ok "stop: expired boundary => block + 'expired' wording, not 'never recorded'" || bad "S5 wording"
rm -rf "$BDIR"
git -C "$REPO" checkout -q -- . 2>/dev/null
# 8i. rejected/undone edit => allow. PreToolUse records the marker+baseline, but the
#     edit never applies (tree stays at baseline) => no new gated change => no false block.
edit "$REPO/src/foo.go" SI | bash "$ENGINE" pretool >/dev/null    # marker+baseline; edit NOT applied
[ "$( cd "$REPO" && stopj SI | bash "$ENGINE" stop | sdecision )" = stop ] \
  && ok "stop: rejected/undone edit (tree at baseline) => allow (no false block)" || bad "rejected-edit false-block"
rm -rf "$BDIR"
# 8j. PRE-EXISTING dirty gated file (dirty BEFORE the session) + a heuristic match =>
#     allow: the baseline records it as pre-existing, not this session's work.
echo "// pre-existing dirt" >> "$REPO/src/foo.go"                 # dirty BEFORE any touch
( cd "$REPO" && bashjs "cat src/foo.go | python3 -c 'print(1)'" SJ | bash "$ENGINE" pretool ) >/dev/null 2>&1
[ "$( cd "$REPO" && stopj SJ | bash "$ENGINE" stop | sdecision )" = stop ] \
  && ok "stop: pre-existing dirty gated file + heuristic => allow (baseline excludes it)" || bad "pre-existing-dirty false-block"
git -C "$REPO" checkout -q -- . 2>/dev/null; rm -rf "$BDIR"
# 8k. edit reverted/stashed back to baseline => allow (nothing landed).
edit "$REPO/src/foo.go" SK | bash "$ENGINE" pretool >/dev/null
echo "// will be reverted" >> "$REPO/src/foo.go"
git -C "$REPO" checkout -q -- "src/foo.go"                        # revert to baseline content
[ "$( cd "$REPO" && stopj SK | bash "$ENGINE" stop | sdecision )" = stop ] \
  && ok "stop: edit reverted to baseline => allow (nothing landed)" || bad "revert false-block"
rm -rf "$BDIR"
# 8l. pre-existing dirty gated file that is FURTHER edited this session => block
#     (baseline records its content hash, so a re-edit is distinguishable from dirt).
echo "// pre-existing dirt" >> "$REPO/src/foo.go"                 # dirty BEFORE the session
edit "$REPO/src/foo.go" SL | bash "$ENGINE" pretool >/dev/null    # baseline hashes foo.go as-is
echo "// further session edit" >> "$REPO/src/foo.go"              # content now differs from baseline
[ "$( cd "$REPO" && stopj SL | bash "$ENGINE" stop | sdecision )" = block ] \
  && ok "stop: pre-existing dirty file FURTHER edited => block (content-hash baseline)" || bad "pre-existing re-edit false-pass"
git -C "$REPO" checkout -q -- . 2>/dev/null; rm -rf "$BDIR"
# 8m. exclude-widen anti-bypass: adding an exclude that covers the edited file after
#     the first touch still blocks (baseline classification is honored).
edit "$REPO/src/foo.go" SM | bash "$ENGINE" pretool >/dev/null    # baseline: src/** gated, no excl
echo "// real gated edit" >> "$REPO/src/foo.go"
config <<'JSON'
{ "enabled": true, "product_globs": ["src/**"], "exclude_globs": ["src/**"], "gate_bash": true }
JSON
[ "$( cd "$REPO" && stopj SM | bash "$ENGINE" stop | sdecision )" = block ] \
  && ok "stop: gated edit + exclude-widen => still block (baseline classification)" || bad "exclude-widen false-pass"
git -C "$REPO" checkout -q -- . 2>/dev/null; rm -rf "$BDIR"
config <<'JSON'
{ "enabled": true, "strict": false, "gate_bash": true,
  "product_globs": ["src/**"], "owner_hint": "product-rd-workflow + the stack *-dev owner" }
JSON

# 9. Symlink-safe: a planted symlink state file must NOT clobber its target.
rm -rf "$BDIR"; mkdir -p "$BDIR"
SENT="$WORK/sentinel"; echo "PRECIOUS" > "$SENT"
ln -s "$SENT" "$BDIR/boundary.json"
( cd "$REPO" && bash "$ENGINE" record --owners "x" >/dev/null )
[ "$(cat "$SENT")" = "PRECIOUS" ] && ok "symlink-safe: record did not clobber symlink target" || bad "symlink clobber" "sentinel=$(cat "$SENT")"
[ ! -L "$BDIR/boundary.json" ] && ok "symlink-safe: planted symlink replaced with real file" || bad "symlink not replaced"
rm -rf "$BDIR"

# 9b. A leading **/ glob means "zero or more directories" and MUST gate a
#     TOP-LEVEL (repo-root) product file too. bash `case` is not globstar-aware,
#     so **/*.go alone only matches paths WITH a slash — a repo whose product
#     code is top-level + ["**/*.go"] config silently gates NOTHING (observed:
#     a real adapter repo was a complete no-op until the glob was fixed).
config <<'JSON'
{ "enabled": true, "strict": false, "gate_bash": true,
  "product_globs": ["**/*.go"], "exclude_globs": ["**/*_test.go"] }
JSON
echo "package x" > "$REPO/root.go"
[ "$(edit "$REPO/root.go" S9 | bash "$ENGINE" pretool | decision)" = ask ] && ok "**/ glob gates top-level root.go (zero-or-more dirs)" || bad "top-level **/*.go NOT gated" "the no-op trap: a repo-root product file is ungated"
echo "package x" > "$REPO/root_test.go"
[ -z "$(edit "$REPO/root_test.go" | bash "$ENGINE" pretool)" ] && ok "**/ exclude still excludes top-level root_test.go" || bad "top-level **/*_test.go not excluded"
[ "$(edit "$REPO/src/foo.go" S9 | bash "$ENGINE" pretool | decision)" = ask ] && ok "**/ glob still gates subdir src/foo.go (no regression)" || bad "subdir regression under **/ glob"
rm -rf "$BDIR"

# ---- 10. No CI backstop: the gate is in-session only. ----
# A committed per-change map made parallel merge requests conflict and proved only that
# the file changed. The engine has no `ci` subcommand; an existing config that still
# carries `ci_artifact` keeps gating exactly as before.
git -C "$REPO" add -A; git -C "$REPO" commit -q -m "settle fixtures" >/dev/null 2>&1 || true
rm -rf "$BDIR"
ci_rc=0; ci_out=$( cd "$REPO" && bash "$ENGINE" ci --base HEAD 2>&1 ) || ci_rc=$?
[ "$ci_rc" = 2 ] && ok "ci: not a subcommand => usage error (2)" || bad "ci still dispatched" "rc=$ci_rc out=$ci_out"
case "$ci_out" in *"ci ["*|*"|ci"*) bad "usage still advertises ci" "$ci_out" ;; *) ok "usage no longer advertises ci" ;; esac
case "$ci_out" in *"ci subcommand was removed"*"delete the CI job"*) ok "ci: names the removal and the repair" ;; *) bad "ci: no actionable removal message" "$ci_out" ;; esac
config <<'JSON'
{ "enabled": true, "strict": false, "gate_bash": true,
  "product_globs": ["src/**"], "ci_artifact": "design/owner-dispatch-map.md" }
JSON
[ "$(edit "$REPO/src/foo.go" S10 | bash "$ENGINE" pretool | decision)" = ask ] \
  && ok "legacy ci_artifact key: config still gates" || bad "legacy ci_artifact key disabled the gate"
s10_reason=$(edit "$REPO/src/foo.go" S10 | bash "$ENGINE" pretool | jq -r '.hookSpecificOutput.permissionDecisionReason // ""')
case "$s10_reason" in *"owner-dispatch map"*) bad "ask still tells the agent to build a map" "$s10_reason" ;; *record*) ok "ask asks only for the owner load and record" ;; *) bad "ask reason missing" "$s10_reason" ;; esac
echo "// s10 gated edit" >> "$REPO/src/foo.go"
[ "$( cd "$REPO" && printf '{"session_id":"S10"}' | bash "$ENGINE" stop | sdecision )" = block ] \
  && ok "legacy ci_artifact key: Stop still blocks an unrecorded gated edit" || bad "legacy ci_artifact key: Stop no longer blocks"
git -C "$REPO" checkout -q -- src/foo.go
rm -rf "$BDIR"

# ---- 11. SubagentStop: agent_id-scoped enforcement (the same engine handles Stop +
#         SubagentStop; agent_id is present only for the latter and scopes markers/cap). ----
rm -rf "$BDIR"
config <<'JSON'
{ "enabled": true, "strict": false, "gate_bash": true,
  "product_globs": ["src/**"], "owner_hint": "product-rd-workflow + the stack *-dev owner" }
JSON
# pretool/stop input variants that carry agent_id (subagent context).
edita() { printf '{"tool_name":"Edit","tool_input":{"file_path":"%s"},"session_id":"%s","agent_id":"%s"}' "$1" "$2" "$3"; }
stopa() { printf '{"session_id":"%s","agent_id":"%s"}' "$1" "$2"; }
# Mirror the engine's injective agent_id key (jq @base64 of the raw value, base64url-ized).
akey() { jq -nr --arg a "$1" '$a | @base64' | tr '+/' '-_'; }

# 11a. RED baseline: WITHOUT the subagent edit there is no per-agent activity => allow.
[ "$( cd "$REPO" && stopa SUB A1 | bash "$ENGINE" stop | sdecision )" = stop ] \
  && ok "SubagentStop baseline: no per-agent activity => allow" || bad "subagent baseline"
# 11b. subagent edits gated code => SubagentStop blocks ONCE for that agent.
edita "$REPO/src/foo.go" SUB A1 | bash "$ENGINE" pretool >/dev/null      # baseline + per-agent .touched
echo "// sub gated edit" >> "$REPO/src/foo.go"
s1=$( cd "$REPO" && stopa SUB A1 | bash "$ENGINE" stop | sdecision )
s2=$( cd "$REPO" && stopa SUB A1 | bash "$ENGINE" stop | sdecision )
{ [ "$s1" = block ] && [ "$s2" = stop ]; } && ok "SubagentStop: subagent gated edit => block once per agent" || bad "subagent cap" "$s1/$s2"
# 11c. a read-only sibling subagent (same session, no activity) is NOT starved/blocked.
[ "$( cd "$REPO" && stopa SUB A2 | bash "$ENGINE" stop | sdecision )" = stop ] \
  && ok "SubagentStop: read-only sibling subagent => allow (per-agent activity gate)" || bad "sibling subagent false-block"
# 11d. the MAIN Stop (no agent_id) has an INDEPENDENT cap — a subagent's block does not
#      consume the main session's nudge (markers exist at session scope too).
[ "$( cd "$REPO" && stopj SUB | bash "$ENGINE" stop | sdecision )" = block ] \
  && ok "Stop: main session blocks independently of the subagent's cap" || bad "main cap shared with subagent"
git -C "$REPO" checkout -q -- . 2>/dev/null; rm -rf "$BDIR"
# 11e. per-subagent waiver => allow (even with a real changed gated file).
edita "$REPO/src/foo.go" SUB A3 | bash "$ENGINE" pretool >/dev/null
echo "// gated" >> "$REPO/src/foo.go"
touch "$BDIR/s.SUB.a.$(akey A3).waiver"
[ "$( cd "$REPO" && stopa SUB A3 | bash "$ENGINE" stop | sdecision )" = stop ] \
  && ok "SubagentStop: per-subagent waiver => allow" || bad "subagent waiver"
git -C "$REPO" checkout -q -- . 2>/dev/null; rm -rf "$BDIR"
# 11f. a session-level waiver suppresses a subagent block too (broad escape hatch).
edita "$REPO/src/foo.go" SUB A5 | bash "$ENGINE" pretool >/dev/null
echo "// gated" >> "$REPO/src/foo.go"
touch "$BDIR/s.SUB.waiver"
[ "$( cd "$REPO" && stopa SUB A5 | bash "$ENGINE" stop | sdecision )" = stop ] \
  && ok "SubagentStop: session-level waiver suppresses subagent block" || bad "session waiver vs subagent"
git -C "$REPO" checkout -q -- . 2>/dev/null; rm -rf "$BDIR"
# 11g. PreToolUse still nudges a subagent editing gated code (ask), and records the
#      per-agent marker for the Stop backstop.
[ "$( edita "$REPO/src/foo.go" SUB A6 | bash "$ENGINE" pretool | decision )" = ask ] \
  && ok "PreToolUse: subagent gated edit => ask (fires in subagents)" || bad "subagent pretool ask"
[ -r "$BDIR/s.SUB.a.$(akey A6).touched" ] && ok "PreToolUse: subagent records per-agent .touched marker" || bad "no per-agent marker"
rm -rf "$BDIR"
# 11h. ACTOR-PRECISE attribution (the P1 fix): A1 attempts a gated edit (records a marker)
#      but does NOT change anything; A2 changes a DIFFERENT gated file. A1's SubagentStop
#      must ALLOW (not blamed for A2's change); A2's must BLOCK.
git -C "$REPO" checkout -q -- . 2>/dev/null; git -C "$REPO" clean -fdq 2>/dev/null
echo "package b" > "$REPO/src/b.go"; git -C "$REPO" add -A; git -C "$REPO" commit -qm addb
edita "$REPO/src/foo.go" SUB A1 | bash "$ENGINE" pretool >/dev/null   # A1 marker on foo.go; edit NOT applied
edita "$REPO/src/b.go"   SUB A2 | bash "$ENGINE" pretool >/dev/null   # A2 marker on b.go
echo "// only A2's file changes" >> "$REPO/src/b.go"                  # only b.go is dirty
[ "$( cd "$REPO" && stopa SUB A1 | bash "$ENGINE" stop | sdecision )" = stop ] \
  && ok "SubagentStop: A1 attempted-but-unchanged, sibling A2 changed => A1 allow (no cross-blame)" || bad "cross-agent false-block (P1)"
[ "$( cd "$REPO" && stopa SUB A2 | bash "$ENGINE" stop | sdecision )" = block ] \
  && ok "SubagentStop: A2 actually changed its gated file => A2 block (true positive kept)" || bad "A2 true-positive lost"
git -C "$REPO" checkout -q -- . 2>/dev/null; git -C "$REPO" clean -fdq 2>/dev/null; rm -rf "$BDIR"
# 11i. Bash-only subagent (heuristic sentinel, no .touched path list) is not path-
#      attributable => SubagentStop does NOT block (advisory Bash posture; session Stop/ci
#      remain the backstop). Even with a real gated change present.
echo "// pre" > "$REPO/src/foo.go"; git -C "$REPO" add -A; git -C "$REPO" commit -qm pre
( cd "$REPO" && printf '{"tool_name":"Bash","tool_input":{"command":"echo x >> src/foo.go"},"session_id":"SUB","agent_id":"A7"}' | bash "$ENGINE" pretool ) >/dev/null 2>&1
echo "// real change" >> "$REPO/src/foo.go"
[ -r "$BDIR/s.SUB.a.$(akey A7).bashwrite" ] && [ ! -e "$BDIR/s.SUB.a.$(akey A7).touched" ] \
  && ok "Bash-only subagent records per-agent .bashwrite sentinel only" || bad "bash-only subagent marker shape"
[ "$( cd "$REPO" && stopa SUB A7 | bash "$ENGINE" stop | sdecision )" = stop ] \
  && ok "SubagentStop: Bash-only subagent => allow (not path-attributable, by design)" || bad "bash-only subagent blocked"
git -C "$REPO" checkout -q -- . 2>/dev/null; git -C "$REPO" clean -fdq 2>/dev/null; rm -rf "$BDIR"
# 11j. CHALLENGE FIX: baseline state lost mid-session for a subagent => NOT attributable =>
#      allow. Must NOT fall back to the session-wide check (which would blame a sibling).
echo "// pre" > "$REPO/src/foo.go"; git -C "$REPO" add -A; git -C "$REPO" commit -qm prej
edita "$REPO/src/foo.go" SUB AJ | bash "$ENGINE" pretool >/dev/null    # captures baseline + AJ marker
rm -f "$BDIR/s.SUB.basehead"                                           # simulate lost/rolled state
echo "// a gated change exists" >> "$REPO/src/foo.go"
[ "$( cd "$REPO" && stopa SUB AJ | bash "$ENGINE" stop | sdecision )" = stop ] \
  && ok "SubagentStop: missing baseline => allow (no session-wide contamination fallback)" || bad "basehead-missing fallback contaminates"
git -C "$REPO" checkout -q -- . 2>/dev/null; git -C "$REPO" clean -fdq 2>/dev/null; rm -rf "$BDIR"
# 11k. CHALLENGE FIX: NUL-safe exact attribution — a subagent that touched a newline-
#      containing path is NOT cross-blamed when a sibling file whose name is a line-fragment
#      of it changes (the old grep -Fxq split the multi-line pattern and false-blocked).
nlpath=$'src/a\nb.go'
printf 'package x\n' > "$REPO/$nlpath"; printf 'package a\n' > "$REPO/src/a"
git -C "$REPO" add -A; git -C "$REPO" commit -qm nlfiles
jq -nc --arg fp "$REPO/$nlpath" '{tool_name:"Edit",tool_input:{file_path:$fp},session_id:"SUB",agent_id:"AK"}' \
  | bash "$ENGINE" pretool >/dev/null                                  # AK touched the newline path; not changed
echo "// only the line-fragment sibling changes" >> "$REPO/src/a"      # src/a (a line-fragment) changes
[ "$( cd "$REPO" && stopa SUB AK | bash "$ENGINE" stop | sdecision )" = stop ] \
  && ok "SubagentStop: newline-path touch not cross-blamed for sibling 'src/a' (NUL exact match)" || bad "newline-path line-fragment cross-attribution"
git -C "$REPO" checkout -q -- . 2>/dev/null; git -C "$REPO" clean -fdq 2>/dev/null; rm -rf "$BDIR"
# 11m. CHALLENGE FIX (id collision): two agent_ids that the lossy sid_safe would collapse to
#      the same key ("a/b" and "a:b" -> "a_b") get DISTINCT injective (percent-encoded)
#      markers, so their .touched/.blocked/.waiver never collide.
edita "$REPO/src/foo.go" SUB 'a/b' | bash "$ENGINE" pretool >/dev/null
[ -r "$BDIR/s.SUB.a.$(akey 'a/b').touched" ] && [ ! -e "$BDIR/s.SUB.a.$(akey 'a:b').touched" ] && [ "$(akey 'a/b')" != "$(akey 'a:b')" ] \
  && ok "agent_id key is injective ('a/b' ≠ 'a:b'; no marker collision)" || bad "agent_id key collision (lossy sid_safe)"
git -C "$REPO" checkout -q -- . 2>/dev/null; rm -rf "$BDIR"
# 11n. CHALLENGE FIX (concurrency): O_APPEND per-agent .touched does not lose entries when
#      the same subagent's PreToolUse fires in parallel (model emitting parallel Edits);
#      the old read-copy-rename dropped entries and could silently miss the real changed path.
for i in $(seq 1 20); do echo "package p" > "$REPO/src/c$i.go"; done
git -C "$REPO" add -A; git -C "$REPO" commit -qm cfiles
edita "$REPO/src/c1.go" SUB CC | bash "$ENGINE" pretool >/dev/null      # serial: capture baseline once
for i in $(seq 1 20); do edita "$REPO/src/c$i.go" SUB CC | bash "$ENGINE" pretool >/dev/null & done; wait
n=$(tr -cd '\0' < "$BDIR/s.SUB.a.$(akey CC).touched" 2>/dev/null | wc -c | tr -d ' ')
[ "${n:-0}" -ge 20 ] && ok "concurrent same-agent edits: all touched entries survive ($n, O_APPEND)" || bad "lost touched entries under concurrency: ${n:-0}/20"
git -C "$REPO" checkout -q -- . 2>/dev/null; git -C "$REPO" clean -fdq 2>/dev/null; rm -rf "$BDIR"

# ============================================================================
# INVOCATION EVIDENCE (name != invoke) — cross-check recorded owners against the
# skills actually invoked in the session transcript (backlog gate ⑥).
# ============================================================================
# Synthetic transcript: one JSONL line per invoked skill (matches the real format:
# message.content[] tool_use blocks with name=="Skill", input.skill=="plugin:name").
# One Skill call plus the successful tool_result that proves it loaded (real host shape).
SKN=0
skillev() { # $1 skill
  SKN=$((SKN+1))
  printf '{"type":"assistant","message":{"content":[{"type":"tool_use","id":"sk%s","name":"Skill","input":{"skill":"%s"}}]}}\n' "$SKN" "$1"
  printf '{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"sk%s","content":"loaded"}]}}\n' "$SKN"
}
mktr() { # $1 out-file  rest: skill invocations (plugin:name or bare)
  local out="$1"; shift; : > "$out"
  printf 'malformed leading line not json\n' > "$out"    # BEFORE skills: must not truncate the stream
  local s
  for s in "$@"; do skillev "$s" >> "$out"; done
  # a non-Skill line + a malformed line to prove tolerance
  printf '{"type":"user","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"ls"}}]}}\n' >> "$out"
  printf 'not json at all\n' >> "$out"
}
stopjt(){ printf '{"session_id":"%s","transcript_path":"%s"}' "$1" "$2"; }
stopjat(){
  printf '{"session_id":"%s","agent_id":"%s","transcript_path":"%s","agent_transcript_path":"%s"}' \
    "$1" "$2" "$3" "$4"
}
stopja_legacy(){ printf '{"session_id":"%s","agent_id":"%s","transcript_path":"%s"}' "$1" "$2" "$3"; }

TR="$BDIR.transcript.jsonl"; mkdir -p "$(dirname "$TR")"

# VI-1: subcommand — an invoked skill-shaped owner passes (exit 0).
mktr "$TR" "ccl-skills:testing-strategy" "ccl-skills:worktree-isolation"
bash "$ENGINE" verify-invocations --owners "testing-strategy,worktree-isolation" --transcript "$TR" >/dev/null
[ $? -eq 0 ] && ok "verify-invocations: all invoked => exit 0" || bad "VI-1"

# VI-2: subcommand — a skill-shaped owner never invoked => exit 3 and is named.
out=$(bash "$ENGINE" verify-invocations --owners "testing-strategy,go-microservice-dev" --transcript "$TR"); rc=$?
[ "$rc" = 3 ] && printf '%s' "$out" | grep -q 'go-microservice-dev' \
  && ! printf '%s' "$out" | grep -q 'testing-strategy' \
  && ok "verify-invocations: un-invoked owner flagged (exit 3)" || bad "VI-2" "rc=$rc out=$out"

# VI-3: no transcript => unverifiable => fail-open exit 0.
bash "$ENGINE" verify-invocations --owners "anything" --transcript "$BDIR/nope.jsonl" >/dev/null
[ $? -eq 0 ] && ok "verify-invocations: no transcript => fail-open exit 0" || bad "VI-3"

# VI-4: free-text (non-skill-shaped) owner never flags, even when absent.
out=$(bash "$ENGINE" verify-invocations --owners "then the touched owner" --transcript "$TR"); rc=$?
[ "$rc" = 0 ] && ok "verify-invocations: free-text owner never flags" || bad "VI-4" "rc=$rc out=$out"

# --- Stop-hook wiring: the reliable firing point (transcript_path on stdin) ---
git -C "$REPO" checkout -q -- . 2>/dev/null; git -C "$REPO" clean -fdq 2>/dev/null; rm -rf "$BDIR"
echo "package x" > "$REPO/src/foo.go"; git -C "$REPO" add -A; git -C "$REPO" commit -qm reset

# VI-5: boundary recorded with an owner that was NEVER invoked + activity + transcript => Stop BLOCKS.
rm -f "$BDIR/boundary.json"
edit "$REPO/src/foo.go" SV1 | bash "$ENGINE" pretool >/dev/null          # capture baseline
echo "package x // SV1 change" > "$REPO/src/foo.go"          # real post-baseline gated change
( cd "$REPO" && bash "$ENGINE" record --owners "testing-strategy,go-microservice-dev" >/dev/null )
mktr "$TR" "ccl-skills:testing-strategy"                             # only testing-strategy invoked
d=$( cd "$REPO" && stopjt SV1 "$TR" | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "Stop: recorded owner never invoked => block (name≠invoke)" || bad "VI-5 expected block, got $d"

# VI-6: fresh boundary, transcript shows BOTH owners invoked => Stop allows.
rm -f "$BDIR/boundary.json"
edit "$REPO/src/foo.go" SV2 | bash "$ENGINE" pretool >/dev/null
echo "package x // SV2 change" > "$REPO/src/foo.go"
( cd "$REPO" && bash "$ENGINE" record --owners "testing-strategy,go-microservice-dev" >/dev/null )
mktr "$TR" "ccl-skills:testing-strategy" "ccl-skills:go-microservice-dev"
d=$( cd "$REPO" && stopjt SV2 "$TR" | bash "$ENGINE" stop | sdecision )
[ "$d" = stop ] && ok "Stop: all recorded owners invoked => allow" || bad "VI-6 expected allow, got $d"

# VI-7: boundary recorded, NO transcript_path on stdin => fail-open allow.
rm -f "$BDIR/boundary.json"
edit "$REPO/src/foo.go" SV3 | bash "$ENGINE" pretool >/dev/null
( cd "$REPO" && bash "$ENGINE" record --owners "go-microservice-dev" >/dev/null )
d=$( cd "$REPO" && stopj SV3 | bash "$ENGINE" stop | sdecision )
[ "$d" = stop ] && ok "Stop: boundary recorded but no transcript => fail-open allow" || bad "VI-7 expected allow, got $d"

# VI-8: block fires AT MOST ONCE per actor (same safety as the boundary-missing block).
rm -f "$BDIR/boundary.json"
edit "$REPO/src/foo.go" SV4 | bash "$ENGINE" pretool >/dev/null
echo "package x // SV4 change" > "$REPO/src/foo.go"
( cd "$REPO" && bash "$ENGINE" record --owners "go-microservice-dev" >/dev/null )
mktr "$TR" "ccl-skills:testing-strategy"
d1=$( cd "$REPO" && stopjt SV4 "$TR" | bash "$ENGINE" stop | sdecision )
d2=$( cd "$REPO" && stopjt SV4 "$TR" | bash "$ENGINE" stop | sdecision )
[ "$d1" = block ] && [ "$d2" = stop ] && ok "Stop invocation-block fires at most once per actor" || bad "VI-8 d1=$d1 d2=$d2"
# VI-9: boundary + un-invoked owner but the actor made NO actual gated change this session
#       (edit then revert to baseline) => Stop must NOT block (no-trap safety preserved).
rm -f "$BDIR/boundary.json"
edit "$REPO/src/foo.go" SV5 | bash "$ENGINE" pretool >/dev/null            # .touched activity...
git -C "$REPO" checkout -q -- src/foo.go                                    # ...but reverted (no real change)
( cd "$REPO" && bash "$ENGINE" record --owners "go-microservice-dev" >/dev/null )
mktr "$TR" "ccl-skills:testing-strategy"                                # go-microservice-dev un-invoked
d=$( cd "$REPO" && stopjt SV5 "$TR" | bash "$ENGINE" stop | sdecision )
[ "$d" = stop ] && ok "Stop: un-invoked owner but NO actual gated change => allow (no-trap)" || bad "VI-9 expected allow, got $d"

# VI-10: transcript with NO Skill invocations at all (empty invoked set) => unverifiable =>
#        fail-open, never flag every owner.
: > "$TR"; printf '{"message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"ls"}}]}}\n' > "$TR"
printf 'garbage line\n' >> "$TR"
out=$(bash "$ENGINE" verify-invocations --owners "go-microservice-dev,testing-strategy" --transcript "$TR"); rc=$?
[ "$rc" = 0 ] && ok "verify-invocations: empty invoked set => fail-open (no flags)" || bad "VI-10" "rc=$rc out=$out"

# VI-11 (challenge R1): owner recorded in FULL "ccl-skills:foo" form still matches the
#        invoked base name (prefix normalized on both sides).
mktr "$TR" "ccl-skills:go-microservice-dev"
bash "$ENGINE" verify-invocations --owners "ccl-skills:go-microservice-dev" --transcript "$TR" >/dev/null
[ $? -eq 0 ] && ok "verify-invocations: full ccl-skills:owner matches invoked base" || bad "VI-11"

# VI-12 (challenge R1): a same-named skill from an UNTRUSTED plugin does NOT satisfy a
#        CCL owner (only ccl-skills: prefix is stripped for base matching).
: > "$TR"; skillev "evil-plugin:go-microservice-dev" > "$TR"
out=$(bash "$ENGINE" verify-invocations --owners "go-microservice-dev" --transcript "$TR"); rc=$?
[ "$rc" = 3 ] && printf '%s' "$out" | grep -q 'go-microservice-dev' \
  && ok "verify-invocations: untrusted-plugin same-name does NOT satisfy CCL owner" || bad "VI-12" "rc=$rc out=$out"

# VI-13 (challenge R1): a malformed Skill.input.skill (non-string) BEFORE a valid invocation
#        must not abort the stream — the valid invocation is still found (strings guard).
: > "$TR"
printf '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Skill","input":{"skill":123}}]}}\n' > "$TR"
skillev "ccl-skills:go-microservice-dev" >> "$TR"
bash "$ENGINE" verify-invocations --owners "go-microservice-dev" --transcript "$TR" >/dev/null
[ $? -eq 0 ] && ok "verify-invocations: non-string skill value skipped, later valid one found" || bad "VI-13"

# VI-14 (challenge R2): a Skill tool_use block in a NON-assistant (user-role) event must
#        not count as a real invocation (spoof resistance). A real assistant invocation is
#        present so the set is non-empty (not the fail-open path).
: > "$TR"
skillev "ccl-skills:testing-strategy" > "$TR"
printf '{"type":"user","message":{"role":"user","content":[{"type":"tool_use","id":"spoof1","name":"Skill","input":{"skill":"ccl-skills:go-microservice-dev"}}]}}\n' >> "$TR"
printf '{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"spoof1","content":"loaded"}]}}\n' >> "$TR"
out=$(bash "$ENGINE" verify-invocations --owners "go-microservice-dev,testing-strategy" --transcript "$TR"); rc=$?
[ "$rc" = 3 ] && printf '%s' "$out" | grep -q 'go-microservice-dev' \
  && ! printf '%s' "$out" | grep -q 'testing-strategy' \
  && ok "verify-invocations: non-assistant Skill block does not satisfy owner" || bad "VI-14" "rc=$rc out=$out"

# VI-15 (challenge R2): PROACTIVE record — owners recorded BEFORE any edit, then a real
#        gated change, then Stop with a transcript missing an owner => still BLOCKS (the
#        pretool now captures the activity marker even under a valid boundary).
rm -f "$BDIR/boundary.json"
( cd "$REPO" && bash "$ENGINE" record --owners "go-microservice-dev" >/dev/null )   # record FIRST
edit "$REPO/src/foo.go" SV6 | bash "$ENGINE" pretool >/dev/null                     # THEN edit (marker captured despite valid boundary)
echo "package x // SV6 change" > "$REPO/src/foo.go"                                 # real gated change
mktr "$TR" "ccl-skills:testing-strategy"                                        # go-microservice-dev un-invoked
d=$( cd "$REPO" && stopjt SV6 "$TR" | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "Stop: proactive-record path still caught (marker captured under valid boundary)" || bad "VI-15 expected block, got $d"

# VI-16: SubagentStop must inspect the WORKER transcript. Claude supplies the main
#        session transcript in transcript_path and the worker's own evidence in
#        agent_transcript_path. A skill loaded only by the controller cannot satisfy the worker.
git -C "$REPO" checkout -q -- . 2>/dev/null; git -C "$REPO" clean -fdq 2>/dev/null; rm -rf "$BDIR"
MAIN_TR="$BDIR.main.jsonl"; AGENT_TR="$BDIR.agent.jsonl"
edita "$REPO/src/foo.go" SV7 W7 | bash "$ENGINE" pretool >/dev/null
echo "package x // SV7 worker change" > "$REPO/src/foo.go"
( cd "$REPO" && bash "$ENGINE" record --owners "go-microservice-dev" >/dev/null )
mktr "$MAIN_TR" "ccl-skills:go-microservice-dev"    # controller loaded it
mktr "$AGENT_TR" "ccl-skills:testing-strategy"      # worker did not
d=$( cd "$REPO" && stopjat SV7 W7 "$MAIN_TR" "$AGENT_TR" | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "SubagentStop: worker transcript wins over main transcript" || bad "VI-16 expected block, got $d"

# VI-17: a worker transcript with a verifiable tool-event shape but ZERO Skill invocations is evidence
#        of a cold worker, not transcript-format drift. Continue that worker once.
git -C "$REPO" checkout -q -- . 2>/dev/null; rm -rf "$BDIR"
edita "$REPO/src/foo.go" SV8 W8 | bash "$ENGINE" pretool >/dev/null
echo "package x // SV8 worker change" > "$REPO/src/foo.go"
( cd "$REPO" && bash "$ENGINE" record --owners "go-microservice-dev" >/dev/null )
mktr "$MAIN_TR" "ccl-skills:go-microservice-dev"
printf '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"go test ./..."}}]}}\n' > "$AGENT_TR"
d=$( cd "$REPO" && stopjat SV8 W8 "$MAIN_TR" "$AGENT_TR" | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "SubagentStop: zero worker Skill invocations => block once" || bad "VI-17 expected block, got $d"

# VI-18/19: the standalone verifier exposes the same strict worker mode for host
#          adapters, while malformed-only evidence remains fail-open.
out=$(bash "$ENGINE" verify-invocations --owners "go-microservice-dev" --transcript "$AGENT_TR" --empty-is-missing); rc=$?
[ "$rc" = 3 ] && printf '%s' "$out" | grep -q 'go-microservice-dev' \
  && ok "verify-invocations: strict empty set flags required skill" || bad "VI-18" "rc=$rc out=$out"
printf 'not json\nstill not json\n' > "$AGENT_TR"
out=$(bash "$ENGINE" verify-invocations --owners "go-microservice-dev" --transcript "$AGENT_TR" --empty-is-missing); rc=$?
[ "$rc" = 0 ] && ok "verify-invocations: malformed-only transcript stays fail-open" || bad "VI-19" "rc=$rc out=$out"

# VI-20: valid JSONL is not enough to prove invocation absence. If the host still emits
#        assistant tool_use events but a Skill block's input shape drifted, strict worker
#        verification must fail open rather than falsely claiming every owner was skipped.
git -C "$REPO" checkout -q -- . 2>/dev/null; rm -rf "$BDIR"
edita "$REPO/src/foo.go" SV9 W9 | bash "$ENGINE" pretool >/dev/null
echo "package x // SV9 worker change" > "$REPO/src/foo.go"
( cd "$REPO" && bash "$ENGINE" record --owners "go-microservice-dev" >/dev/null )
printf '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Skill","input":{"arguments":{"skill":"ccl-skills:go-microservice-dev"}}},{"type":"tool_use","name":"Edit","input":{"file_path":"src/foo.go"}}]}}\n' > "$AGENT_TR"
d=$( cd "$REPO" && stopjat SV9 W9 "$MAIN_TR" "$AGENT_TR" | bash "$ENGINE" stop | sdecision )
[ "$d" = stop ] && ok "SubagentStop: drifted Skill event shape stays fail-open" || bad "VI-20 expected allow, got $d"

# VI-21: an older host may omit agent_transcript_path. The main transcript fallback is
#        orientation only and must retain legacy empty-set fail-open behavior; otherwise a
#        controller with no Skill calls is falsely attributed to the worker.
git -C "$REPO" checkout -q -- . 2>/dev/null; rm -rf "$BDIR"
edita "$REPO/src/foo.go" SV10 W10 | bash "$ENGINE" pretool >/dev/null
echo "package x // SV10 worker change" > "$REPO/src/foo.go"
( cd "$REPO" && bash "$ENGINE" record --owners "go-microservice-dev" >/dev/null )
printf '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"git status"}}]}}\n' > "$MAIN_TR"
d=$( cd "$REPO" && stopja_legacy SV10 W10 "$MAIN_TR" | bash "$ENGINE" stop | sdecision )
[ "$d" = stop ] && ok "SubagentStop: legacy main-transcript fallback keeps empty-set fail-open" || bad "VI-21 expected allow, got $d"

git -C "$REPO" checkout -q -- . 2>/dev/null; git -C "$REPO" clean -fdq 2>/dev/null; rm -rf "$BDIR" "$TR" "$MAIN_TR" "$AGENT_TR"

# ---- WORKTREE DIMENSION (issue #5) -------------------------------------------
# Every fixture above builds a PLAIN repo, so none of them can cross the axis where
# this gate actually runs: `worktree-isolation` mandates developing in a linked
# worktree, while the Stop hook resolves its repo from $PWD — which the harness
# routinely resets back to the main checkout. Keying boundary state on
# `--absolute-git-dir` puts the write in `.git/worktrees/<name>/` and the read in
# `.git/`, so the gate reports "never recorded" on the repo's OWN standard workflow
# and then trains everyone to ignore it. These probes pin read/write agreement
# across that boundary; without the fix W1 fails.
echo "--- worktree dimension ---"
WT="$WORK/prod-wt"
if git -C "$REPO" worktree add -q -b od-wt "$WT" >/dev/null 2>&1; then
  # W1: record INSIDE the worktree must be visible FROM the main checkout.
  rm -rf "$BDIR"
  ( cd "$WT" && bash "$ENGINE" record --owners "product-rd-workflow" >/dev/null )
  main_state=$(bash "$ENGINE" boundary-path "$REPO" 2>/dev/null)
  wt_state=$(bash "$ENGINE" boundary-path "$WT" 2>/dev/null)
  [ -n "$main_state" ] && [ "$main_state" = "$wt_state" ] \
    && ok "worktree: boundary path is identical from the worktree and the main checkout" \
    || bad "W1a: boundary path differs across worktrees" "main=$main_state wt=$wt_state"
  [ -r "$main_state/boundary.json" ] \
    && ok "worktree: a boundary recorded in the worktree is readable from the main checkout" \
    || bad "W1: record-in-worktree is invisible from the main checkout (issue #5)" "looked in $main_state"

  # W2: the shared path must be ABSOLUTE. `--git-common-dir` returns a RELATIVE
  #     `.git` when asked from the main checkout, so a naive swap would make the
  #     state dir depend on the caller's cwd — the same class of bug, re-introduced.
  case "$main_state" in
    /*) ok "worktree: boundary path is absolute from the main checkout (cwd-independent)" ;;
    *)  bad "W2: boundary path is relative => cwd-dependent state dir" "got=$main_state" ;;
  esac

  # W3: the gate itself must be satisfied — record in the worktree, Stop in the main
  #     checkout (exactly the shape the standard workflow produces).
  rm -rf "$BDIR"
  edit "$REPO/src/foo.go" SW1 | bash "$ENGINE" pretool >/dev/null
  echo "package x // SW1" > "$REPO/src/foo.go"
  ( cd "$WT" && bash "$ENGINE" record --owners "product-rd-workflow" >/dev/null )
  d=$( cd "$REPO" && stopj SW1 | bash "$ENGINE" stop | sdecision )
  [ "$d" = stop ] && ok "worktree: record-in-worktree satisfies a Stop resolved in the main checkout" \
    || bad "W3: Stop still blocks after a worktree record (issue #5 end-to-end)" "got $d"

  # W6: OLD GIT. `--path-format=absolute` needs git >= 2.31; without it the fallback
  #     builds the path itself, and that branch answers a LOGICAL path while git answers
  #     a PHYSICAL one. On a symlinked root (macOS /var -> /private/var, i.e. mktemp)
  #     the two disagree and the split returns — on exactly the hosts that cannot take
  #     the fast path. Shim git to reject the flag so the fallback is what runs.
  REALGIT=$(command -v git)
  SHIM="$WORK/shim"; mkdir -p "$SHIM"
  cat > "$SHIM/git" <<SH
#!/bin/sh
for a in "\$@"; do
  [ "\$a" = "--path-format=absolute" ] && { echo "error: unknown option \\\`path-format=absolute'" >&2; exit 129; }
done
exec "$REALGIT" "\$@"
SH
  chmod +x "$SHIM/git"
  old_main=$(PATH="$SHIM:$PATH" bash "$ENGINE" boundary-path "$REPO" 2>/dev/null)
  old_wt=$(PATH="$SHIM:$PATH" bash "$ENGINE" boundary-path "$WT" 2>/dev/null)
  [ -n "$old_main" ] && [ "$old_main" = "$old_wt" ] \
    && ok "worktree: path agrees across worktrees on git without --path-format (>=2.31 fallback)" \
    || bad "W6: fallback path differs across worktrees on old git" "main=$old_main wt=$old_wt"
  case "$old_main" in
    /*) ok "worktree: fallback path is absolute too" ;;
    *)  bad "W6b: fallback produced a relative path" "got=$old_main" ;;
  esac
  rm -rf "$SHIM"

  # W4: the recording worktree is REMOVED — the normal end of a delivery, since
  #     worktree-isolation says clean up the moment it is integrated. A boundary keyed
  #     on the worktree PATH cannot survive this (the path is gone and `git -C` on it
  #     fails), which is why identity is keyed on the common git dir instead.
  rm -rf "$BDIR"
  ( cd "$WT" && bash "$ENGINE" record --owners "product-rd-workflow" >/dev/null )
  git -C "$REPO" worktree remove --force "$WT" >/dev/null 2>&1
  [ -d "$WT" ] && bad "W4 fixture: worktree not actually removed" "$WT still exists"
  [ "$(cd "$REPO" && bash "$ENGINE" status | sed -n 's/^boundary: *//p')" = valid ] \
    && ok "worktree: boundary survives cleanup of the worktree that recorded it" \
    || bad "W4: boundary lost once the recording worktree was removed" "status=$(cd "$REPO" && bash "$ENGINE" status | sed -n 's/^boundary: *//p')"

  # W5: NEGATIVE — repository identity still has teeth. The path equality this change
  #     replaced was there to reject a boundary belonging to somewhere else; a boundary
  #     naming a DIFFERENT repo's git dir must still be refused, or the fix would have
  #     been a deletion wearing a replacement's clothes.
  OTHER="$WORK/other"; mkdir -p "$OTHER"
  git -C "$OTHER" init -q; git -C "$OTHER" config user.email t@t; git -C "$OTHER" config user.name t
  git -C "$OTHER" commit -q --allow-empty -m init
  other_gd=$(bash "$ENGINE" boundary-path "$OTHER")
  jq --arg gd "$other_gd" '.repo_git_dir=$gd' "$BDIR/boundary.json" > "$BDIR/boundary.json.tmp" \
    && mv "$BDIR/boundary.json.tmp" "$BDIR/boundary.json"
  [ "$(cd "$REPO" && bash "$ENGINE" status | sed -n 's/^boundary: *//p')" = absent ] \
    && ok "worktree: a boundary naming another repository is still refused" \
    || bad "W5: foreign-repo boundary accepted — identity check lost its teeth" "status=$(cd "$REPO" && bash "$ENGINE" status | sed -n 's/^boundary: *//p')"
  rm -rf "$OTHER"

  git -C "$REPO" checkout -q -- . 2>/dev/null
  git -C "$REPO" branch -qD od-wt >/dev/null 2>&1
  rm -rf "$BDIR"
else
  bad "W0: could not create a linked worktree — the worktree dimension went untested" "git worktree add failed"
fi

# ---- 12. A fast-forward to the upstream is not the session's work. ----
# A checkout synced to its upstream mid-session (`git pull`, `git merge --ff-only @{u}`)
# moved HEAD past the first-touch baseline, so upstream commits read as this session's
# gated changes and a read-only turn was blocked. The baseline now advances across
# fast-forwards onto remote-tracking history; the session's own commits still block.
FFB="$WORK/ff.git"; FFW="$WORK/ff-writer"; FF="$WORK/ff"
git init -q --bare "$FFB"
git clone -q "$FFB" "$FFW" 2>/dev/null
git -C "$FFW" config user.email upstream@t; git -C "$FFW" config user.name upstream
mkdir -p "$FFW/src"; echo "package x" > "$FFW/src/foo.go"
printf '%s' '{ "enabled": true, "strict": false, "gate_bash": true, "product_globs": ["src/**"] }' > "$FFW/.owner-dispatch.json"
git -C "$FFW" add -A; git -C "$FFW" commit -qm init; git -C "$FFW" push -q origin HEAD 2>/dev/null
git clone -q "$FFB" "$FF"
git -C "$FF" config user.email t@t; git -C "$FF" config user.name t
FFD="$(git -C "$FF" rev-parse --absolute-git-dir)/owner-dispatch"
ffstop() { ( cd "$FF" && stopj "$1" | bash "$ENGINE" stop | sdecision ); }
# Publish one upstream gated commit and fetch it; each case starts at a fresh HEAD.
upstream() { echo "// upstream $1" >> "$FFW/src/foo.go"; git -C "$FFW" commit -qam "upstream $1"
  git -C "$FFW" push -q origin HEAD 2>/dev/null; git -C "$FF" fetch -q; }
sync_ff() { git -C "$FF" merge -q --ff-only '@{u}' >/dev/null; }
readonly_touch() { ( cd "$FF" && bashjs "cat src/foo.go | python3 -c 'print(1)'" "$1" | bash "$ENGINE" pretool ) >/dev/null 2>&1; }

# 12a. RED: read-only turn (Bash heuristic sentinel), then a merge fast-forward.
upstream a0; sync_ff
readonly_touch F1
[ -r "$FFD/s.F1.basehead" ] && [ ! -e "$FFD/s.F1.touched" ] \
  && ok "ff: read-only turn captured a baseline (sentinel only)" || bad "ff: fixture lost its baseline"
upstream a1; sync_ff
[ "$(ffstop F1)" = stop ] && ok "ff: upstream merge fast-forward after the baseline => allow" \
  || bad "ff: upstream commits counted as the session's gated change"
# 12b. Edit-touched session; two upstream syncs, `git pull --ff-only` then merge form.
upstream b0; sync_ff
edit "$FF/src/foo.go" F2 | bash "$ENGINE" pretool >/dev/null
upstream b1; git -C "$FF" pull -q --ff-only >/dev/null 2>&1
upstream b2; sync_ff
[ "$(ffstop F2)" = stop ] && ok "ff: pull and merge fast-forwards in a row => allow" \
  || bad "ff: chained upstream fast-forwards blocked"
# 12c. Upstream fast-forward, then the session dirties a gated file => block.
upstream c0; sync_ff
edit "$FF/src/foo.go" F3 | bash "$ENGINE" pretool >/dev/null
upstream c1; sync_ff
echo "// session edit" >> "$FF/src/foo.go"
[ "$(ffstop F3)" = block ] && ok "ff: gated edit after an upstream fast-forward => block" \
  || bad "ff: dirty gated edit excused by the fast-forward"
git -C "$FF" checkout -q -- .
# 12d. The session commits its gated change => block (control for 12a).
upstream d0; sync_ff
edit "$FF/src/foo.go" F4 | bash "$ENGINE" pretool >/dev/null
echo "// session commit" >> "$FF/src/foo.go"; git -C "$FF" commit -qam "session commit"
[ "$(ffstop F4)" = block ] && ok "ff: session's own commit => block" || bad "ff: own commit excused"
git -C "$FF" reset -q --hard '@{u}'
# 12e. Commit, push, reset back to the baseline, fast-forward onto the pushed commit => block.
upstream e0; sync_ff
edit "$FF/src/foo.go" F5 | bash "$ENGINE" pretool >/dev/null
e_base=$(git -C "$FF" rev-parse HEAD)
echo "// pushed session commit" >> "$FF/src/foo.go"; git -C "$FF" commit -qam "pushed session commit"
git -C "$FF" push -q origin HEAD 2>/dev/null
git -C "$FF" reset -q --hard "$e_base"; sync_ff
[ "$(git -C "$FF" log -1 --format=%s)" = "pushed session commit" ] \
  && ok "ff: fixture fast-forwarded onto the session's pushed commit" || bad "ff: 12e fixture did not reach its commit"
[ "$(ffstop F5)" = block ] && ok "ff: commit-push-reset-fast-forward => still block" \
  || bad "ff: own pushed commit laundered through a reset and fast-forward"
git -C "$FFW" pull -q --ff-only >/dev/null 2>&1
# 12f. Fast-forward from a local branch that no remote-tracking ref contains => block.
upstream f0; sync_ff
edit "$FF/src/foo.go" F6 | bash "$ENGINE" pretool >/dev/null
git -C "$FF" branch -q od-local
git -C "$FF" worktree add -q "$WORK/ff-side" od-local >/dev/null 2>&1
echo "// local branch work" >> "$WORK/ff-side/src/foo.go"; git -C "$WORK/ff-side" commit -qam "local work"
git -C "$FF" merge -q --ff-only od-local >/dev/null
[ "$(ffstop F6)" = block ] && ok "ff: fast-forward from an unpushed local branch => block" \
  || bad "ff: local-branch fast-forward excused"
git -C "$FF" worktree remove --force "$WORK/ff-side"; git -C "$FF" reset -q --hard '@{u}'
# 12g. SubagentStop: the agent touched the same file (no change kept); upstream changed it.
upstream g0; sync_ff
edita "$FF/src/foo.go" F7 G1 | bash "$ENGINE" pretool >/dev/null
upstream g1; sync_ff
[ "$( cd "$FF" && stopa F7 G1 | bash "$ENGINE" stop | sdecision )" = stop ] \
  && ok "ff: SubagentStop ignores an upstream change to a file the agent touched" \
  || bad "ff: subagent blamed for an upstream commit"
# 12h. The baseline SHA appeared in the reflog before the session: fast-forward A->B, reset
#      back to A, then a clean read-only session at A must not be judged against B.
upstream h0; sync_ff; h_base=$(git -C "$FF" rev-parse HEAD)
upstream h1; sync_ff; git -C "$FF" reset -q --hard "$h_base"
readonly_touch F8
[ "$(ffstop F8)" = stop ] && ok "ff: repeated baseline SHA before the session => allow" \
  || bad "ff: walk started at a reflog position older than the session"
sync_ff
# 12i. A session commit made in this checkout on a local branch, pushed, then merged here
#      => block (this worktree's reflog shows the commit was created here).
upstream i0; sync_ff
edit "$FF/src/foo.go" F9 | bash "$ENGINE" pretool >/dev/null
git -C "$FF" branch -q od-pushed
git -C "$FF" checkout -q od-pushed
echo "// pushed local branch work" >> "$FF/src/foo.go"
git -C "$FF" commit -qam "pushed local work"; git -C "$FF" push -q origin od-pushed 2>/dev/null; git -C "$FF" checkout -q -
[ -n "$(git -C "$FF" for-each-ref --contains od-pushed --format=x refs/remotes)" ] \
  && ok "ff: fixture pushed the local branch tip" || bad "ff: 12i fixture tip not on a remote-tracking ref"
git -C "$FF" merge -q --ff-only od-pushed >/dev/null
[ "$(ffstop F9)" = block ] && ok "ff: merge of a pushed local branch => block" \
  || bad "ff: local-branch merge excused because its tip was pushed"
git -C "$FF" reset -q --hard '@{u}'
# 12i-2. `git pull . <local-branch>` of a pushed session commit => block.
edit "$FF/src/foo.go" F11 | bash "$ENGINE" pretool >/dev/null
git -C "$FF" checkout -q od-pushed
echo "// pushed local branch work 2" >> "$FF/src/foo.go"
git -C "$FF" commit -qam "pushed local work 2"; git -C "$FF" push -q origin od-pushed 2>/dev/null; git -C "$FF" checkout -q -
git -C "$FF" -c pull.ff=only pull -q . od-pushed >/dev/null 2>&1
[ "$(git -C "$FF" log -g -1 --format=%gs HEAD)" = "pull -q . od-pushed: Fast-forward" ] \
  && ok "ff: fixture pulled the local branch from ." || bad "ff: 12i-2 fixture did not pull from ."
[ "$(ffstop F11)" = block ] && ok "ff: pull from . of a pushed local branch => block" \
  || bad "ff: pull from . excused"
git -C "$FF" reset -q --hard '@{u}'
# 12k. 12e after the two oldest reflog entries were dropped => still block (the session's
#      creation entry is newer than the dropped ones and still read).
upstream k0; sync_ff
edit "$FF/src/foo.go" F12 | bash "$ENGINE" pretool >/dev/null
k_base=$(git -C "$FF" rev-parse HEAD)
echo "// pushed session commit k" >> "$FF/src/foo.go"; git -C "$FF" commit -qam "pushed session commit k"
git -C "$FF" push -q origin HEAD 2>/dev/null
git -C "$FF" reset -q --hard "$k_base"; sync_ff
k_n=$(git -C "$FF" log -g --format=%H HEAD | wc -l | tr -d ' ')
git -C "$FF" reflog delete "HEAD@{$((k_n - 1))}"; git -C "$FF" reflog delete "HEAD@{$((k_n - 2))}"
[ "$(ffstop F12)" = block ] && ok "ff: commit-push-reset-ff after reflog expiry => still block" \
  || bad "ff: expired reflog entries shifted the walk window"
git -C "$FFW" pull -q --ff-only >/dev/null 2>&1
# 12l. Implicit pull whose configured upstream is a local branch (remote `.`) of a pushed
#      session commit => block.
upstream l0; sync_ff
l_branch=$(git -C "$FF" symbolic-ref --short HEAD)
edit "$FF/src/foo.go" F13 | bash "$ENGINE" pretool >/dev/null
git -C "$FF" branch -q od-local-up
git -C "$FF" checkout -q od-local-up
echo "// local upstream work" >> "$FF/src/foo.go"
git -C "$FF" commit -qam "local upstream work"; git -C "$FF" push -q origin od-local-up 2>/dev/null; git -C "$FF" checkout -q -
git -C "$FF" config "branch.$l_branch.remote" .
git -C "$FF" config "branch.$l_branch.merge" refs/heads/od-local-up
git -C "$FF" -c pull.ff=only pull -q >/dev/null 2>&1
[ "$(git -C "$FF" log -1 --format=%s)" = "local upstream work" ] \
  && ok "ff: fixture pulled from a configured local upstream" || bad "ff: 12l fixture did not pull"
[ "$(ffstop F13)" = block ] && ok "ff: implicit pull from a local upstream => block" \
  || bad "ff: implicit pull from a local upstream excused"
git -C "$FF" config "branch.$l_branch.remote" origin
git -C "$FF" config "branch.$l_branch.merge" "refs/heads/$l_branch"
git -C "$FF" reset -q --hard '@{u}'
# 12m. Explicit pull from the same repository by path, of a pushed local commit => block.
upstream m0; sync_ff
edit "$FF/src/foo.go" F14 | bash "$ENGINE" pretool >/dev/null
git -C "$FF" branch -q od-path
git -C "$FF" checkout -q od-path
echo "// path pull work" >> "$FF/src/foo.go"
git -C "$FF" commit -qam "path pull work"; git -C "$FF" push -q origin od-path 2>/dev/null; git -C "$FF" checkout -q -
git -C "$FF" -c pull.ff=only pull -q "$FF" od-path >/dev/null 2>&1
[ "$(git -C "$FF" log -1 --format=%s)" = "path pull work" ] \
  && ok "ff: fixture pulled from the same repository by path" || bad "ff: 12m fixture did not pull"
[ "$(ffstop F14)" = block ] && ok "ff: pull from the same repository by path => block" \
  || bad "ff: same-repository path pull excused"
git -C "$FF" branch -q -D od-path
git -C "$FF" reset -q --hard '@{u}'
# 12m-2. Merge of a pushed local branch that is deleted before Stop => block.
upstream m1; sync_ff
edit "$FF/src/foo.go" F15 | bash "$ENGINE" pretool >/dev/null
git -C "$FF" branch -q od-gone
git -C "$FF" checkout -q od-gone
echo "// deleted branch work" >> "$FF/src/foo.go"
git -C "$FF" commit -qam "deleted branch work"; git -C "$FF" push -q origin od-gone 2>/dev/null; git -C "$FF" checkout -q -
git -C "$FF" merge -q --ff-only od-gone >/dev/null
git -C "$FF" branch -q -D od-gone
[ "$(ffstop F15)" = block ] && ok "ff: merged local branch deleted before Stop => block" \
  || bad "ff: deleted local branch merge excused"
git -C "$FF" reset -q --hard '@{u}'
# 12n. Explicit pull on a branch with no configured upstream => allow.
upstream n0; sync_ff
n_branch=$(git -C "$FF" symbolic-ref --short HEAD)
git -C "$FF" branch -q --unset-upstream
readonly_touch F16
upstream n1
git -C "$FF" -c pull.ff=only pull -q origin "$n_branch" >/dev/null 2>&1
[ "$(ffstop F16)" = stop ] && ok "ff: explicit pull without a configured upstream => allow" \
  || bad "ff: explicit upstream pull blocked"
git -C "$FF" branch -q --set-upstream-to="origin/$n_branch"
# 12o. An upstream commit under the local identity made after the first touch by another
#      session of the same person => allow (it was not created in this checkout).
upstream o0; sync_ff
readonly_touch F17
git -C "$FFW" config user.email t@t
upstream o1; sync_ff
git -C "$FFW" config user.email upstream@t
[ "$(ffstop F17)" = stop ] && ok "ff: same-identity upstream commit from another session => allow" \
  || bad "ff: another session's commit blamed on this one"

# 12p. A teammate's commit that no remote-tracking ref contains (pulled straight from
#      their clone) => block: unpublished code is not an upstream sync.
upstream p0; sync_ff
readonly_touch F18
echo "// unpublished teammate work" >> "$FFW/src/foo.go"; git -C "$FFW" commit -qam "unpublished teammate work"
git -C "$FF" -c pull.ff=only pull -q "$FFW" HEAD >/dev/null 2>&1
[ "$(git -C "$FF" log -1 --format=%s)" = "unpublished teammate work" ] \
  && ok "ff: fixture pulled an unpublished commit" || bad "ff: 12p fixture did not pull"
[ "$(ffstop F18)" = block ] && ok "ff: commit on no remote-tracking ref => block" \
  || bad "ff: unpublished commit excused"
git -C "$FF" reset -q --hard '@{u}'; git -C "$FFW" reset -q --hard '@{u}'
# 12q. The local identity's own commit, pushed before the session and synced during it => allow.
upstream q0; sync_ff; q_base=$(git -C "$FF" rev-parse HEAD)
echo "// earlier own work" >> "$FF/src/foo.go"; git -C "$FF" commit -qam "earlier own work"
git -C "$FF" push -q origin HEAD 2>/dev/null; git -C "$FF" reset -q --hard "$q_base"
sleep 1
readonly_touch F19
sync_ff
[ "$(git -C "$FF" log -1 --format=%s)" = "earlier own work" ] \
  && ok "ff: fixture synced an own commit made before the session" || bad "ff: 12q fixture did not sync"
[ "$(ffstop F19)" = stop ] && ok "ff: own commit from before the first touch, synced => allow" \
  || bad "ff: pre-session own commit blamed on the session"
git -C "$FFW" pull -q --ff-only >/dev/null 2>&1
# 12s. Reset onto a published teammate branch that does not descend from the baseline =>
#      block: only forward syncs move the baseline.
upstream s0; sync_ff
git -C "$FFW" checkout -q -b od-diverged HEAD~1
echo "// diverged teammate work" >> "$FFW/src/foo.go"; git -C "$FFW" commit -qam "diverged teammate work"
git -C "$FFW" push -q origin od-diverged 2>/dev/null; git -C "$FFW" checkout -q -
git -C "$FF" fetch -q
readonly_touch F21
git -C "$FF" reset -q --hard origin/od-diverged
[ "$(ffstop F21)" = block ] && ok "ff: reset onto a diverged published branch => block" \
  || bad "ff: diverged published branch excused"
git -C "$FF" reset -q --hard '@{u}'

# 12t. Reset forward onto a teammate's published commit => allow: someone else's published
#      work is not this session's change, however HEAD reached it.
upstream t0; sync_ff
readonly_touch F22
upstream t1
git -C "$FF" reset -q --hard origin/HEAD
[ "$(ffstop F22)" = stop ] && ok "ff: reset forward onto a published teammate commit => allow" \
  || bad "ff: published teammate commit blamed on the session"
# 12v. The reflog read returns its newest entry (a sync) and its oldest (before the first
#      touch), hiding the session commit in between, and then fails => block (a short read must
#      not look like "nothing was created here"). Control: the same output with a zero exit, in
#      a session touched at the same point, is excused — only the exit status differs.
upstream v0; sync_ff
edit "$FF/src/foo.go" F24 | bash "$ENGINE" pretool >/dev/null
readonly_touch F33
echo "// own work v" >> "$FF/src/foo.go"; git -C "$FF" commit -qam "own work v"
git -C "$FF" push -q origin HEAD 2>/dev/null; git -C "$FFW" pull -q --ff-only >/dev/null 2>&1
upstream v1; sync_ff
SHIM="$WORK/git-shim"; mkdir -p "$SHIM"; REAL_GIT=$(command -v git)
cat > "$SHIM/git" <<SHIMEOF
#!/usr/bin/env bash
for a in "\$@"; do
  if [ "\$a" = "--format=%H %gd %gs" ]; then
    out=\$("$REAL_GIT" "\$@"); printf '%s\\n' "\$out" | head -n 1; printf '%s\\n' "\$out" | tail -n 1
    exit "\${SHIM_RC:-1}"
  fi
done
exec "$REAL_GIT" "\$@"
SHIMEOF
chmod +x "$SHIM/git"
[ "$( cd "$FF" && stopj F24 | PATH="$SHIM:$PATH" bash "$ENGINE" stop | sdecision )" = block ] \
  && ok "ff: failed reflog read => block" || bad "ff: failed reflog read excused the commit"
[ "$( cd "$FF" && stopj F33 | SHIM_RC=0 PATH="$SHIM:$PATH" bash "$ENGINE" stop | sdecision )" = stop ] \
  && ok "ff: the same short output with a zero exit is excused (12v control)" \
  || bad "ff: 12v control blocked — the shim output does not isolate the exit-status check"
git -C "$FFW" pull -q --ff-only >/dev/null 2>&1
# 12w. Residual: a commit created in ANOTHER worktree, pushed, then fast-forwarded here =>
#      allow (cross-worktree work is outside this Stop; that worktree's own gate sees it).
upstream w0; sync_ff
readonly_touch F25
git -C "$FF" branch -q od-elsewhere
git -C "$FF" worktree add -q "$WORK/ff-elsewhere" od-elsewhere >/dev/null 2>&1
echo "// other worktree work" >> "$WORK/ff-elsewhere/src/foo.go"
git -C "$WORK/ff-elsewhere" commit -qam "other worktree work"; git -C "$WORK/ff-elsewhere" push -q origin od-elsewhere 2>/dev/null
git -C "$FF" merge -q --ff-only od-elsewhere >/dev/null
[ "$(ffstop F25)" = stop ] && ok "ff: commit from another worktree, fast-forwarded here => allow (residual)" \
  || bad "ff: other-worktree commit blamed on this checkout"
git -C "$FF" worktree remove --force "$WORK/ff-elsewhere"; git -C "$FF" reset -q --hard '@{u}'
# 12x. `git pull --rebase` with nothing local to replay => allow; with a session commit
#      replayed on top => block.
upstream x0; sync_ff
readonly_touch F26
upstream x1; git -C "$FF" pull -q --rebase >/dev/null 2>&1
[ "$(ffstop F26)" = stop ] && ok "ff: pull --rebase with nothing to replay => allow" \
  || bad "ff: pull --rebase sync blamed on the session"
upstream x2; sync_ff
edit "$FF/src/foo.go" F27 | bash "$ENGINE" pretool >/dev/null
echo "package x // rebased session work" > "$FF/src/session.go"; git -C "$FF" add src/session.go
git -C "$FF" commit -qm "rebased session work"
upstream x3; git -C "$FF" pull -q --rebase >/dev/null 2>&1; git -C "$FF" push -q origin HEAD 2>/dev/null
[ "$(git -C "$FF" log -1 --format=%s)" = "rebased session work" ] \
  && ok "ff: fixture replayed and pushed the session commit" || bad "ff: 12x fixture did not rebase"
[ "$(ffstop F27)" = block ] && ok "ff: pull --rebase replaying a session commit => block" \
  || bad "ff: rebased session commit excused"
git -C "$FFW" pull -q --ff-only >/dev/null 2>&1
# 12y. HEAD moved without a reflog entry (written directly) => block: the reflog no longer
#      describes HEAD.
upstream y0; sync_ff
readonly_touch F28
upstream y1; git -C "$FF" fetch -q
y_ref=$(git -C "$FF" symbolic-ref HEAD)
printf '%s\n' "$(git -C "$FF" rev-parse '@{u}')" > "$(git -C "$FF" rev-parse --absolute-git-dir)/$y_ref"
git -C "$FF" read-tree --reset -u HEAD
[ "$(ffstop F28)" = block ] && ok "ff: HEAD moved without a reflog entry => block" \
  || bad "ff: unlogged HEAD move excused"
# 12z. A session commit whose subject imitates a fast-forward message => block (the move-only
#      messages are anchored at the start of the reflog entry).
upstream z0; sync_ff
edit "$FF/src/foo.go" F29 | bash "$ENGINE" pretool >/dev/null
echo "// imitation" >> "$FF/src/foo.go"; git -C "$FF" commit -qam "merge sync: Fast-forward"
git -C "$FF" push -q origin HEAD 2>/dev/null
[ "$(ffstop F29)" = block ] && ok "ff: commit subject imitating a fast-forward => block" \
  || bad "ff: imitation subject read as a HEAD move"
git -C "$FFW" pull -q --ff-only >/dev/null 2>&1
# 12aa. First-touch time unreadable (stat fails) => block: without it nothing is attributable.
upstream aa0; sync_ff
readonly_touch F30; readonly_touch F32
upstream aa1; sync_ff
STATSHIM="$WORK/stat-shim"; mkdir -p "$STATSHIM"
printf '#!/bin/sh\nexit 1\n' > "$STATSHIM/stat"; chmod +x "$STATSHIM/stat"
[ "$( cd "$FF" && stopj F30 | PATH="$STATSHIM:$PATH" bash "$ENGINE" stop | sdecision )" = block ] \
  && ok "ff: unreadable first-touch time => block" || bad "ff: advanced without a first-touch time"
# Control in its own session: a Stop that already blocked once would allow on repeat.
[ "$(ffstop F32)" = stop ] && ok "ff: same sync with a readable first-touch time => allow" \
  || bad "ff: 12aa control blocked"

# 12ab. Reflog retention dropped every entry up to and including the session's commit, and
#       the later reset and fast-forward are still there => block: the reflog no longer
#       reaches the first touch, so it cannot show what was created here.
upstream ab0; sync_ff
edit "$FF/src/foo.go" F31 | bash "$ENGINE" pretool >/dev/null
sleep 1
ab_base=$(git -C "$FF" rev-parse HEAD)
echo "// pushed session commit ab" >> "$FF/src/foo.go"; git -C "$FF" commit -qam "pushed session commit ab"
git -C "$FF" push -q origin HEAD 2>/dev/null
git -C "$FF" reset -q --hard "$ab_base"; sync_ff
while [ "$(git -C "$FF" log -g --format=%H HEAD | wc -l | tr -d ' ')" -gt 2 ]; do
  git -C "$FF" reflog delete 'HEAD@{2}'
done
[ "$(git -C "$FF" log -g --format=%gs HEAD | sed 's/:.*//' | tr '\n' '|')" = "merge @{u}|reset|" ] \
  && ok "ff: fixture kept only the reset and fast-forward entries" || bad "ff: 12ab fixture reflog unexpected"
[ "$(ffstop F31)" = block ] && ok "ff: creation entry expired, fast-forward still visible => block" \
  || bad "ff: reflog that starts after the first touch excused the session's commit"
git -C "$FFW" pull -q --ff-only >/dev/null 2>&1

# 12ac. Unreachable-entry expiry dropped the entry that created a published commit: commit,
#       amend, push the amended commit, commit on top, reset to the baseline, fast-forward to the
#       published commit, then `git reflog expire` with gc.reflogExpireUnreachable=now. Every
#       entry with an unreachable end is gone, an entry from before the first touch survives =>
#       block: the first touch is not later than the retention cutoff.
upstream ac0; sync_ff
edit "$FF/src/foo.go" F34 | bash "$ENGINE" pretool >/dev/null
ac_base=$(git -C "$FF" rev-parse HEAD)
echo "// amended session work" >> "$FF/src/foo.go"; git -C "$FF" commit -qam "session work ac"
echo "// amended" >> "$FF/src/foo.go"; git -C "$FF" commit -qa --amend -m "amended session work ac"
git -C "$FF" push -q origin HEAD 2>/dev/null
echo "// unpublished on top" >> "$FF/src/foo.go"; git -C "$FF" commit -qam "unpublished on top"
git -C "$FF" reset -q --hard "$ac_base"; sync_ff
git -C "$FF" config gc.reflogExpireUnreachable now
git -C "$FF" reflog expire --all
[ "$(git -C "$FF" log -1 --format=%s)" = "amended session work ac" ] \
  && [ -z "$(git -C "$FF" log -g --format=%gs HEAD | grep -E '^commit')" ] \
  && [ "$(git -C "$FF" log -g -1 --format=%gs HEAD)" = "merge @{u}: Fast-forward" ] \
  && ok "ff: fixture expired every creation entry and kept the fast-forward" \
  || bad "ff: 12ac fixture reflog unexpected"
[ "$(ffstop F34)" = block ] && ok "ff: creation entry pruned by unreachable expiry => block" \
  || bad "ff: retention-pruned creation entry excused the session's commit"
git -C "$FF" config --unset gc.reflogExpireUnreachable
git -C "$FFW" pull -q --ff-only >/dev/null 2>&1
# 12ad. Pull from the remote by URL (the reflog message carries the URL's colon) => allow.
upstream ad0; sync_ff
ad_branch=$(git -C "$FF" symbolic-ref --short HEAD)
readonly_touch F35
upstream ad1
git -C "$FF" -c pull.ff=only pull -q "file://$FFB" "$ad_branch" >/dev/null 2>&1
[ "$(git -C "$FF" log -g -1 --format=%gs HEAD)" = "pull -q file://$FFB $ad_branch: Fast-forward" ] \
  && ok "ff: fixture pulled by URL" || bad "ff: 12ad fixture did not pull by URL"
[ "$(ffstop F35)" = stop ] && ok "ff: fast-forward pull from a URL => allow" \
  || bad "ff: URL pull read as a creation"
# 12ae. A sync across 501 published commits => allow (no size cap on the synced range).
upstream ae0; sync_ff
readonly_touch F36
for i in $(seq 1 500); do git -C "$FFW" commit -q --allow-empty -m "bulk $i"; done
upstream ae1
sync_ff
[ "$(git -C "$FF" rev-list --count "HEAD@{1}..HEAD")" = 501 ] \
  && ok "ff: fixture synced 501 commits" || bad "ff: 12ae fixture did not sync 501 commits"
[ "$(ffstop F36)" = stop ] && ok "ff: sync across 501 published commits => allow" \
  || bad "ff: large published sync blamed on the session"

# 12ag. A commit made and then discarded in the session, followed by a sync => allow: the
#       created commit is not reachable from HEAD, and the gated change is gone.
upstream ag0; sync_ff
edit "$FF/src/foo.go" F37 | bash "$ENGINE" pretool >/dev/null
echo "// discarded session work" >> "$FF/src/foo.go"; git -C "$FF" commit -qam "discarded session work"
git -C "$FF" reset -q --hard '@{u}'
upstream ag1; sync_ff
[ "$(ffstop F37)" = stop ] && ok "ff: discarded session commit, then a sync => allow" \
  || bad "ff: a discarded commit still blocked the sync"
# 12ah. The commit that became the baseline was made in the first-touch second => allow after
#       a sync: it is already in the baseline. The first-touch time is set to that entry's second
#       so the case does not depend on timing.
upstream ah0; sync_ff
echo "// pre-touch work" >> "$FF/src/foo.go"; git -C "$FF" commit -qam "pre-touch work"
git -C "$FF" push -q origin HEAD 2>/dev/null; git -C "$FFW" pull -q --ff-only >/dev/null 2>&1
readonly_touch F38
ah_ts=$(git -C "$FF" log -g -1 --date=unix --format=%gd HEAD); ah_ts=${ah_ts##*@\{}; ah_ts=${ah_ts%\}}
touch -d "@$ah_ts" "$FFD/s.F38.basehead"
upstream ah1; sync_ff
[ "$(ffstop F38)" = stop ] && ok "ff: baseline commit made in the first-touch second, then a sync => allow" \
  || bad "ff: the baseline's own creation entry counted as the session's"
# 12aj. A session commit whose subject is "Fast-forward", replayed by `pull --rebase` and
#       pushed => block: the replay entry is a creation, not a fast-forward.
upstream aj0; sync_ff
edit "$FF/src/foo.go" F40 | bash "$ENGINE" pretool >/dev/null
echo "package x // fast-forward subject" > "$FF/src/subject.go"; git -C "$FF" add src/subject.go
git -C "$FF" commit -qm "Fast-forward"
upstream aj1; git -C "$FF" pull -q --rebase >/dev/null 2>&1; git -C "$FF" push -q origin HEAD 2>/dev/null
git -C "$FF" log -g --format=%gs HEAD | grep -qx 'pull -q --rebase (pick): Fast-forward' \
  && ok "ff: fixture replayed a commit titled Fast-forward" || bad "ff: 12aj fixture did not replay"
[ "$(ffstop F40)" = block ] && ok "ff: replayed commit titled Fast-forward => block" \
  || bad "ff: replay entry read as a fast-forward"
git -C "$FFW" pull -q --ff-only >/dev/null 2>&1
# 12ak. Residual on the blocking side: an own published commit created in the first-touch second
#       before the touch, then synced => block (the order within that second is not recorded).
upstream ak0; sync_ff; ak_base=$(git -C "$FF" rev-parse HEAD)
echo "// same-second own work" >> "$FF/src/foo.go"; git -C "$FF" commit -qam "same-second own work"
ak_ts=$(git -C "$FF" log -g -1 --date=unix --format=%gd HEAD); ak_ts=${ak_ts##*@\{}; ak_ts=${ak_ts%\}}
git -C "$FF" push -q origin HEAD 2>/dev/null; git -C "$FF" reset -q --hard "$ak_base"
readonly_touch F41
touch -d "@$ak_ts" "$FFD/s.F41.basehead"
sync_ff
[ "$(ffstop F41)" = block ] && ok "ff: own commit in the first-touch second before the touch => block (residual)" \
  || bad "ff: same-second creation no longer counted — update the residual record"
git -C "$FFW" pull -q --ff-only >/dev/null 2>&1
# 12al. The clock went back after a session commit: the reset and the fast-forward are dated
#       before the first touch, the creation after it => block.
upstream al0; sync_ff; al_base=$(git -C "$FF" rev-parse HEAD)
edit "$FF/src/foo.go" F42 | bash "$ENGINE" pretool >/dev/null
al_t=$(stat -c %Y "$FFD/s.F42.basehead")
echo "// before the clock jump" >> "$FF/src/foo.go"; git -C "$FF" commit -qam "before the clock jump"
git -C "$FF" push -q origin HEAD 2>/dev/null
GIT_COMMITTER_DATE="@$((al_t - 100)) +0000" git -C "$FF" reset -q --hard "$al_base"
GIT_COMMITTER_DATE="@$((al_t - 100)) +0000" git -C "$FF" merge -q --ff-only '@{u}' >/dev/null
[ "$(git -C "$FF" log -1 --format=%s)" = "before the clock jump" ] \
  && ok "ff: fixture fast-forwarded with a clock set back" || bad "ff: 12al fixture did not reach its commit"
[ "$(ffstop F42)" = block ] && ok "ff: clock set back after a session commit => block" \
  || bad "ff: entries dated before the first touch hid a session commit"
git -C "$FFW" pull -q --ff-only >/dev/null 2>&1
# The backdated entries stay in the reflog: later sessions must start in a later second than
# 12al's commit, or the clock check would (correctly) see that commit dated at their touch.
sleep 1
# 12am. Fast-forward to a published branch whose name has parentheses => allow.
upstream am0; sync_ff
readonly_touch F43
git -C "$FFW" checkout -q -b 'release(v2)'
echo "// release work" >> "$FFW/src/foo.go"; git -C "$FFW" commit -qam "release work"
git -C "$FFW" push -q origin 'release(v2)' 2>/dev/null; git -C "$FFW" checkout -q -
git -C "$FF" fetch -q
git -C "$FF" merge -q --ff-only 'origin/release(v2)' >/dev/null
[ "$(git -C "$FF" log -g -1 --format=%gs HEAD)" = "merge origin/release(v2): Fast-forward" ] \
  && ok "ff: fixture fast-forwarded to a parenthesized branch" || bad "ff: 12am fixture did not fast-forward"
[ "$(ffstop F43)" = stop ] && ok "ff: fast-forward to a parenthesized branch name => allow" \
  || bad "ff: parentheses in a ref name read as a replay"
git -C "$FF" reset -q --hard '@{u}'
# 12af. Retention cutoff: git's 30-day default, explicit values, "never", a HEAD-matching
#       pattern, a pattern for another ref, "now", and an invalid value.
RCR="$WORK/rc"; git init -q "$RCR"
eval "$(sed -n '/^retention_values() {/,/^}/p; /^reflog_retention_cutoff() {/,/^}/p' "$ENGINE")"
near() { [ -n "$1" ] && [ $(( $1 - $2 )) -le 5 ] && [ $(( $2 - $1 )) -le 5 ]; }
rc_now=$(date +%s)
near "$(reflog_retention_cutoff "$RCR")" $((rc_now - 30 * 86400)) \
  && ok "retention: unset keys use the 30-day unreachable default" || bad "retention: default cutoff wrong"
git -C "$RCR" config gc.reflogExpire never; git -C "$RCR" config gc.reflogExpireUnreachable never
[ "$(reflog_retention_cutoff "$RCR")" = 0 ] && ok "retention: never => nothing expires" \
  || bad "retention: never not honoured"
git -C "$RCR" config gc.reflogExpire 1.day.ago
near "$(reflog_retention_cutoff "$RCR")" $((rc_now - 86400)) \
  && ok "retention: explicit gc.reflogExpire" || bad "retention: explicit value ignored"
git -C "$RCR" config gc.refs/stash.reflogExpireUnreachable now
near "$(reflog_retention_cutoff "$RCR")" $((rc_now - 86400)) \
  && ok "retention: a pattern for another ref is ignored" || bad "retention: refs/stash pattern applied to HEAD"
git -C "$RCR" config 'gc.*.reflogExpireUnreachable' now
near "$(reflog_retention_cutoff "$RCR")" "$(date +%s)" \
  && ok "retention: a pattern matching HEAD set to now => cutoff is now" \
  || bad "retention: HEAD-matching pattern or now ignored"
git -C "$RCR" config --unset 'gc.*.reflogExpireUnreachable'
git -C "$RCR" config --unset gc.refs/stash.reflogExpireUnreachable
git -C "$RCR" config user.email t@t; git -C "$RCR" config user.name t
git -C "$RCR" commit -q --allow-empty -m init
git -C "$RCR" worktree add -q "$WORK/rc-linked" -b rc-linked >/dev/null 2>&1
git -C "$RCR" config extensions.worktreeConfig true
git -C "$RCR" config --worktree gc.reflogExpireUnreachable now
near "$(reflog_retention_cutoff "$WORK/rc-linked")" "$(date +%s)" \
  && ok "retention: another worktree's config.worktree counts" \
  || bad "retention: another worktree's stricter retention ignored"
git -C "$RCR" config --worktree --unset gc.reflogExpireUnreachable
git -C "$RCR" config gc.reflogExpireUnreachable now
git -C "$WORK/rc-linked" config --worktree gc.reflogExpireUnreachable never
near "$(reflog_retention_cutoff "$WORK/rc-linked")" "$(date +%s)" \
  && ok "retention: a shared value overridden only in this worktree still counts" \
  || bad "retention: this worktree's override hid the value other worktrees inherit"
git -C "$WORK/rc-linked" config --worktree --unset gc.reflogExpireUnreachable
git -C "$RCR" config --unset gc.reflogExpireUnreachable
git -C "$RCR" config --unset gc.reflogExpire
git -C "$WORK/rc-linked" config --worktree gc.reflogExpireUnreachable never
git -C "$WORK/rc-linked" config --worktree gc.reflogExpire never
near "$(reflog_retention_cutoff "$WORK/rc-linked")" $(( $(date +%s) - 30 * 86400 )) \
  && ok "retention: other worktrees' 30-day default still counts over this worktree's never" \
  || bad "retention: this worktree's never hid the default other worktrees use"
git -C "$WORK/rc-linked" config --worktree --unset gc.reflogExpireUnreachable
git -C "$WORK/rc-linked" config --worktree --unset gc.reflogExpire
printf '[gc]\n\treflogExpireUnreachable = now\n' > "$WORK/rc-included"
git -C "$RCR" config --worktree include.path "$WORK/rc-included"
near "$(reflog_retention_cutoff "$WORK/rc-linked")" "$(date +%s)" \
  && ok "retention: another worktree's included file counts" \
  || bad "retention: an include in another worktree's config was not followed"
git -C "$RCR" config --worktree --unset include.path
git -C "$RCR" config gc.reflogExpire bogus
reflog_retention_cutoff "$RCR" >/dev/null && bad "retention: invalid value accepted" \
  || ok "retention: invalid value => failure (baseline kept)"

# ============================================================================
# Vendored-install regressions: each case below failed against the engine as
# shipped by install-gates into a product repo (one fresh repo per case group).
# ============================================================================
echo "--- vendored-install regressions ---"
fresh_repo() { # $1 dir  $2 config-json  (config committed => opted in)
  rm -rf "$1"; mkdir -p "$1"; git -C "$1" init -q
  git -C "$1" config user.email t@t; git -C "$1" config user.name t
  mkdir -p "$1/src" "$1/pkg/store" "$1/prompts"
  echo "package x" > "$1/src/foo.go"; echo "package store" > "$1/pkg/store/store.go"
  echo "rules" > "$1/prompts/rules.md"
  printf '%s\n' "$2" > "$1/.owner-dispatch.json"
  git -C "$1" add -A; git -C "$1" commit -qm init
}
sdir() { printf '%s/owner-dispatch' "$(git -C "$1" rev-parse --path-format=absolute --git-common-dir)"; }
# A PATH with every tool this host has except Python (jq/git may live outside /usr/bin).
NOPY="$WORK/nopy"; mkdir -p "$NOPY"
IFS=: read -r -a _pathdirs <<< "$PATH"
for _d in "${_pathdirs[@]}"; do
  for f in "$_d"/*; do
    case "${f##*/}" in python*) continue ;; esac
    [ -x "$f" ] && [ ! -e "$NOPY/${f##*/}" ] && ln -s "$f" "$NOPY/${f##*/}" 2>/dev/null
  done
done

# R1: a root-level glob (`**/*.go`) has no literal prefix before its first `*`. The Bash
#     heuristic used to drop such globs, so a shell write to a Go file left no activity
#     marker and Stop never looked at the session.
RV="$WORK/rv-glob"
fresh_repo "$RV" '{ "enabled": true, "gate_bash": true, "product_globs": ["**/*.go"] }'
( cd "$RV" && bashjs "sed -i s/store/st/ pkg/store/store.go" RG1 | bash "$ENGINE" pretool ) >/dev/null
[ -r "$(sdir "$RV")/s.RG1.bashwrite" ] \
  && ok "Bash write to a file matched only by a root-level glob records .bashwrite" \
  || bad "R1: \`**/*.go\` Bash write left no activity marker"
printf 'package st\n' > "$RV/pkg/store/store.go"
d=$( cd "$RV" && stopj RG1 | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "Stop blocks the unrecorded \`**/*.go\` shell write" || bad "R1b: Stop expected block, got $d"
# R1c: a glob that is all wildcards gates every path; a write must still be noted.
fresh_repo "$RV" '{ "enabled": true, "gate_bash": true, "product_globs": ["**"] }'
( cd "$RV" && bashjs "echo x >> anything.txt" RG2 | bash "$ENGINE" pretool ) >/dev/null
[ -r "$(sdir "$RV")/s.RG2.bashwrite" ] && ok "Bash write under an all-wildcard glob records .bashwrite" \
  || bad "R1c: \`**\` glob Bash write left no activity marker"
# R1e: a root-level filename glob (`**/go.mod`) must match a write to the root file.
fresh_repo "$RV" '{ "enabled": true, "gate_bash": true, "product_globs": ["**/go.mod"] }'
( cd "$RV" && bashjs "echo x >> go.mod" RG4 | bash "$ENGINE" pretool ) >/dev/null
[ -r "$(sdir "$RV")/s.RG4.bashwrite" ] && ok "Bash write to a root file matched by \`**/go.mod\` records .bashwrite" \
  || bad "R1e: \`**/go.mod\` root write left no activity marker"
# R1d (control): a write naming no product path still records nothing.
fresh_repo "$RV" '{ "enabled": true, "gate_bash": true, "product_globs": ["src/**"] }'
( cd "$RV" && bashjs "echo x >> notes.txt" RG3 | bash "$ENGINE" pretool ) >/dev/null
[ ! -e "$(sdir "$RV")/s.RG3.bashwrite" ] && ok "control: Bash write outside product globs records nothing" \
  || bad "R1d: unrelated Bash write recorded a marker"

# R2: an explicit false for gate_bash must disable the Bash heuristic (jq's `//` used to
#     treat false as missing and fall back to the default true).
RF="$WORK/rv-false"
fresh_repo "$RF" '{ "enabled": true, "gate_bash": false, "product_globs": ["src/**"] }'
( cd "$RF" && bashjs "echo x >> src/foo.go" RB1 | bash "$ENGINE" pretool ) >/dev/null
[ ! -e "$(sdir "$RF")/s.RB1.bashwrite" ] && ok "gate_bash:false disables the Bash heuristic" \
  || bad "R2: gate_bash:false still recorded a Bash marker"
[ "$( cd "$RF" && bash "$ENGINE" status | sed -n 's/^strict: *//p')" = false ] \
  && ok "status reports strict:false for an absent strict key" || bad "R2b: strict default changed"
fresh_repo "$RF" '{ "enabled": true, "strict": false, "product_globs": ["src/**"] }'
[ "$(edit "$RF/src/foo.go" RB2 | bash "$ENGINE" pretool | decision)" = ask ] \
  && ok "strict:false keeps the advisory ask" || bad "R2c: strict:false no longer asks"

# R3: a Bash write made AFTER recording a boundary must still leave the activity marker,
#     or Stop never verifies that the recorded owners were actually loaded.
RB="$WORK/rv-bound"
fresh_repo "$RB" '{ "enabled": true, "gate_bash": true, "product_globs": ["src/**"] }'
( cd "$RB" && bash "$ENGINE" record --owners "go-microservice-dev" >/dev/null )
( cd "$RB" && bashjs "echo x >> src/foo.go" RB3 | bash "$ENGINE" pretool ) >/dev/null
[ -r "$(sdir "$RB")/s.RB3.bashwrite" ] && ok "Bash write under a valid boundary records .bashwrite" \
  || bad "R3: valid boundary suppressed the Bash activity marker"
echo "package x // RB3" > "$RB/src/foo.go"
TRB="$WORK/rv-bound.jsonl"; mktr "$TRB" "ccl-skills:testing-strategy"
d=$( cd "$RB" && stopjt RB3 "$TRB" | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "Stop checks recorded owners after a Bash-only change" || bad "R3b: Stop expected block, got $d"

# R4: a Skill call whose tool_result is an error did not load the skill and must not count.
TRE="$WORK/rv-err.jsonl"
{ printf '{"type":"assistant","message":{"content":[{"type":"tool_use","id":"tu1","name":"Skill","input":{"skill":"ccl-skills:go-microservice-dev"}}]}}\n'
  printf '{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"tu1","is_error":true,"content":"Unknown skill"}]}}\n'
  printf '{"type":"assistant","message":{"content":[{"type":"tool_use","id":"tu2","name":"Skill","input":{"skill":"ccl-skills:testing-strategy"}}]}}\n'
  printf '{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"tu2","content":"loaded"}]}}\n'
} > "$TRE"
out=$(bash "$ENGINE" verify-invocations --owners "go-microservice-dev" --transcript "$TRE"); rc=$?
[ "$rc" = 3 ] && ok "verify-invocations: an errored Skill load does not count as invoked" \
  || bad "R4: failed Skill load counted as invoked" "rc=$rc out=$out"
out=$(bash "$ENGINE" verify-invocations --owners "testing-strategy" --transcript "$TRE"); rc=$?
[ "$rc" = 0 ] && ok "verify-invocations: a successful Skill load still counts" || bad "R4b" "rc=$rc out=$out"
# R4c: when every load failed, the empty set is evidence, not missing evidence: an owner
#      that was never even requested must still be reported.
TRF="$WORK/rv-onlyfail.jsonl"; head -n 2 "$TRE" > "$TRF"
out=$(bash "$ENGINE" verify-invocations --owners "go-microservice-dev,testing-strategy" --transcript "$TRF"); rc=$?
[ "$rc" = 3 ] && printf '%s' "$out" | grep -q testing-strategy && printf '%s' "$out" | grep -q go-microservice-dev \
  && ok "verify-invocations: all loads failed => every owner reported" || bad "R4c" "rc=$rc out=$out"
# R4d: the jq fallback (no Python) applies the same rule and does not error.
out=$(PATH="$NOPY" bash "$ENGINE" verify-invocations --owners "go-microservice-dev" --transcript "$TRE"); rc=$?
[ "$rc" = 3 ] && ok "verify-invocations without Python: errored load does not count" || bad "R4d" "rc=$rc out=$out"
out=$(PATH="$NOPY" bash "$ENGINE" verify-invocations --owners "testing-strategy" --transcript "$TRE"); rc=$?
[ "$rc" = 0 ] && ok "verify-invocations without Python: successful load counts" || bad "R4e" "rc=$rc out=$out"
# R4f: a worker's Skill request with no id or no result yet is not a failed load; strict
#      worker verification must not report it as never invoked.
TRN="$WORK/rv-noid.jsonl"
{ printf '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Skill","input":{"skill":"ccl-skills:go-microservice-dev"}}]}}\n'
  printf '{"type":"assistant","message":{"content":[{"type":"tool_use","id":"e1","name":"Edit","input":{"file_path":"src/foo.go"}}]}}\n'
} > "$TRN"
out=$(bash "$ENGINE" verify-invocations --owners "go-microservice-dev" --transcript "$TRN" --empty-is-missing); rc=$?
[ "$rc" = 0 ] && ok "verify-invocations: Skill request without a result is not a failed load" || bad "R4f" "rc=$rc out=$out"

# R5: edits made in a linked worktree, Stop resolved from the main checkout (the harness
#     resets cwd). The shared marker said "this session worked", but the diff examined the
#     clean main checkout and allowed.
RW="$WORK/rv-wt"; RWT="$WORK/rv-wt-linked"
fresh_repo "$RW" '{ "enabled": true, "product_globs": ["src/**"] }'
if git -C "$RW" worktree add -q -b rv-wt "$RWT" >/dev/null 2>&1; then
  edit "$RWT/src/foo.go" RW1 | bash "$ENGINE" pretool >/dev/null
  echo "package x // RW1" > "$RWT/src/foo.go"
  d=$( cd "$RW" && stopj RW1 | bash "$ENGINE" stop | sdecision )
  [ "$d" = block ] && ok "Stop from the main checkout sees gated edits left in the linked worktree" \
    || bad "R5: worktree edit invisible to Stop from the main checkout" "got $d"
  # R5b: the same shape with the edit reverted must not be blocked.
  edit "$RWT/src/foo.go" RW2 | bash "$ENGINE" pretool >/dev/null
  git -C "$RWT" checkout -q -- src/foo.go
  d=$( cd "$RW" && stopj RW2 | bash "$ENGINE" stop | sdecision )
  [ "$d" = stop ] && ok "reverted worktree edit => Stop allows from the main checkout" || bad "R5b: got $d"
  # R5d: a session touches worktree A (reverts), then edits worktree B; Stop from B must
  #      still judge B, not only the worktree the baseline was taken in.
  RWB="$WORK/rv-wt-b"
  git -C "$RW" worktree add -q -b rv-wt-b "$RWB" >/dev/null 2>&1
  edit "$RWT/src/foo.go" RW4 | bash "$ENGINE" pretool >/dev/null
  edit "$RWB/src/foo.go" RW4 | bash "$ENGINE" pretool >/dev/null
  echo "package x // RW4" > "$RWB/src/foo.go"
  d=$( cd "$RWB" && stopj RW4 | bash "$ENGINE" stop | sdecision )
  [ "$d" = block ] && ok "Stop from worktree B sees B's edit after A held the baseline" || bad "R5d: got $d"
  git -C "$RWB" checkout -q -- src/foo.go
  # R5c: the recording worktree was removed before Stop: the cwd checkout is judged.
  edit "$RWT/src/foo.go" RW3 | bash "$ENGINE" pretool >/dev/null
  git -C "$RW" worktree remove --force "$RWT" >/dev/null 2>&1
  [ ! -d "$RWT" ] && ok "fixture: recorded worktree removed" || bad "R5c fixture: worktree still present"
  echo "package x // RW3 main" > "$RW/src/foo.go"
  d=$( cd "$RW" && stopj RW3 | bash "$ENGINE" stop | sdecision )
  [ "$d" = block ] && ok "removed worktree => Stop judges the cwd checkout" || bad "R5c: got $d"
  git -C "$RW" checkout -q -- src/foo.go
  # R5e: the main checkout still carries a disabled config, the feature worktree enabled
  #      it on its branch; Stop from the main checkout must judge the worktree.
  RWE="$WORK/rv-wt-e"
  git -C "$RW" checkout -q -b rv-main-off
  printf '{ "enabled": false, "product_globs": ["src/**"] }\n' > "$RW/.owner-dispatch.json"
  git -C "$RW" commit -qam disable
  git -C "$RW" worktree add -q -b rv-wt-e "$RWE" "$(git -C "$RW" rev-parse HEAD~1)" >/dev/null 2>&1
  edit "$RWE/src/foo.go" RW5 | bash "$ENGINE" pretool >/dev/null
  echo "package x // RW5" > "$RWE/src/foo.go"
  d=$( cd "$RW" && stopj RW5 | bash "$ENGINE" stop | sdecision )
  [ "$d" = block ] && ok "Stop from a disabled main checkout judges the enabled worktree" || bad "R5e: got $d"
else
  bad "R5 fixture: git worktree add failed"
fi

# R6: apply_patch with no Python normalizer must not hard-deny outside an opted-in,
#     enabled, strict repository.
patchj() { jq -nc --arg p "$1" '{tool_name:"apply_patch",tool_input:{command:$p},session_id:"RP1"}'; }
PATCH=$'*** Begin Patch\n*** Update File: docs/x.md\n@@\n-a\n+b\n*** End Patch'
RP="$WORK/rv-patch"
rm -rf "$RP"; mkdir -p "$RP"; git -C "$RP" init -q
out=$( cd "$RP" && patchj "$PATCH" | PATH="$NOPY" bash "$ENGINE" pretool )
[ -z "$out" ] && ok "apply_patch without Python: not opted in => allow" \
  || bad "R6: apply_patch hard-denied outside an opted-in repo" "$out"
fresh_repo "$RP" '{ "enabled": false, "product_globs": ["src/**"] }'
out=$( cd "$RP" && patchj "$PATCH" | PATH="$NOPY" bash "$ENGINE" pretool )
[ -z "$out" ] && ok "apply_patch without Python: enabled:false => allow" || bad "R6b: enabled:false denied" "$out"
fresh_repo "$RP" '{ "enabled": true, "strict": false, "product_globs": ["src/**"] }'
out=$( cd "$RP" && patchj "$PATCH" | PATH="$NOPY" bash "$ENGINE" pretool )
{ [ "$(printf '%s' "$out" | decision)" = allow ] \
  && printf '%s' "$out" | jq -e '.hookSpecificOutput.additionalContext | test("normalizer unavailable")' >/dev/null; } \
  && ok "apply_patch without Python: non-strict => advisory context, no deny" || bad "R6c: expected advisory, got $out"
fresh_repo "$RP" '{ "enabled": true, "strict": true, "product_globs": ["src/**"] }'
d=$( cd "$RP" && patchj "$PATCH" | PATH="$NOPY" bash "$ENGINE" pretool | decision )
[ "$d" = deny ] && ok "apply_patch without Python: strict => deny (fail-closed kept)" || bad "R6d: expected deny, got $d"
fresh_repo "$RP" '{ "enabled": true, "strict": false, "product_globs": ["src/**"] }'
( cd "$RP" && patchj "$PATCH" | PATH="$NOPY" bash "$ENGINE" pretool ) >/dev/null
[ -r "$(sdir "$RP")/s.RP1.bashwrite" ] && ok "apply_patch without Python: advisory path leaves an activity marker" \
  || bad "R6e: unread patch left no activity marker for Stop"

# R7: status must report opt-in with the same validation enforcement uses.
RS="$WORK/rv-status"
rm -rf "$RS"; mkdir -p "$RS"; git -C "$RS" init -q
printf '{ "enabled": true, "product_globs": ["src/**"] }\n' > "$RS/.owner-dispatch.json"   # untracked
( cd "$RS" && bash "$ENGINE" status ) | grep -q '^opted-in: yes' \
  && bad "R7: status says opted-in for an untracked config enforcement ignores" \
  || ok "status: untracked config is not reported as opted in"
fresh_repo "$RS" '{ "enabled": true, "product_globs": ["src/**"] }'
( cd "$RS" && bash "$ENGINE" status ) | grep -q '^opted-in: yes' \
  && ok "status: tracked enabled config reports opted in" || bad "R7b: tracked config not opted in"

# R8: a value-taking option given without its value must fail, not loop forever.
for argv in "record --owners" "record --owners a --ttl" "record --artifact" \
            "verify-invocations --owners" "verify-invocations --owners a --transcript"; do
  # shellcheck disable=SC2086
  ( cd "$RS" && timeout 5 bash "$ENGINE" $argv >/dev/null 2>&1 ); rc=$?
  [ "$rc" = 2 ] && ok "'$argv' with a missing value exits 2" \
    || bad "R8: '$argv' rc=$rc (expected 2; 124 = hang)"
done

# R9: Markdown that code reads as input can be gated by opting in with gate_markdown;
#     without it, Markdown stays excluded as before.
RM="$WORK/rv-md"
fresh_repo "$RM" '{ "enabled": true, "product_globs": ["prompts/**", "src/**"] }'
[ -z "$(edit "$RM/prompts/rules.md" RM1 | bash "$ENGINE" pretool)" ] \
  && ok "Markdown stays excluded by default" || bad "R9: default Markdown exclusion changed"
fresh_repo "$RM" '{ "enabled": true, "gate_markdown": true, "product_globs": ["prompts/**"] }'
[ "$(edit "$RM/prompts/rules.md" RM2 | bash "$ENGINE" pretool | decision)" = ask ] \
  && ok "gate_markdown:true gates a Markdown file matched by product_globs" \
  || bad "R9b: gate_markdown:true did not gate prompts/rules.md"
fresh_repo "$RM" '{ "enabled": true, "gate_markdown": true, "product_globs": ["prompts/**"], "exclude_globs": ["**/README.md"] }'
echo "# r" > "$RM/prompts/README.md"
[ -z "$(edit "$RM/prompts/README.md" RM3 | bash "$ENGINE" pretool)" ] \
  && ok "gate_markdown:true still honours exclude_globs" || bad "R9c: exclude_globs ignored"
edit "$RM/prompts/rules.md" RM4 | bash "$ENGINE" pretool >/dev/null
echo "changed" > "$RM/prompts/rules.md"
d=$( cd "$RM" && stopj RM4 | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "gate_markdown:true: Stop blocks an unrecorded Markdown change" || bad "R9d: got $d"

# ----------------------------------------------------------------------------
# Per-checkout baselines: every checkout a session touches is judged against its own
# baseline, and the boundary must cover the checkout that changed.
# ----------------------------------------------------------------------------
echo "--- per-checkout baselines ---"
PC="$WORK/pc"; PCW="$WORK/pc-wt"
pc_reset() { # fresh main + one linked worktree, enabled everywhere
  rm -rf "$PC" "$PCW"
  fresh_repo "$PC" '{ "enabled": true, "gate_bash": true, "product_globs": ["**/*.go", "src/**"] }'
  git -C "$PC" worktree add -q -b pc-wt "$PCW" >/dev/null 2>&1
}
# P1: Bash in main captured the session baseline first; a later Edit in the worktree must
#     get its own baseline, and Stop from the clean main checkout must see it.
pc_reset
( cd "$PC" && bashjs "cat src/foo.go > /dev/null" PB1 | bash "$ENGINE" pretool ) >/dev/null
edit "$PCW/src/foo.go" PB1 | bash "$ENGINE" pretool >/dev/null
echo "package x // PB1" > "$PCW/src/foo.go"
d=$( cd "$PC" && stopj PB1 | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "worktree edit after a main-checkout baseline is still judged" || bad "PB1: got $d"
# P2: each checkout is compared with its own HEAD and content. The worktree's branch has
#     version 2 committed; touching it must not hide main reaching version 2 by an edit.
pc_reset
echo "package x // v2" > "$PCW/src/foo.go"; git -C "$PCW" commit -qam v2
edit "$PCW/src/foo.go" PB2 | bash "$ENGINE" pretool >/dev/null      # attempted, nothing changed
edit "$PC/src/foo.go" PB2 | bash "$ENGINE" pretool >/dev/null
echo "package x // v2" > "$PC/src/foo.go"
d=$( cd "$PC" && stopj PB2 | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "main checkout judged against its own baseline, not the worktree's" || bad "PB2: got $d"
# P3: the boundary must be valid for the checkout that changed. Recorded on main's newer
#     commit; the worktree sits on a divergent line; owners loaded; Stop from main.
pc_reset
git -C "$PC" commit -q --allow-empty -m main-only
( cd "$PC" && bash "$ENGINE" record --owners "go-microservice-dev" >/dev/null )
git -C "$PCW" commit -q --allow-empty -m wt-only
edit "$PCW/src/foo.go" PB3 | bash "$ENGINE" pretool >/dev/null
echo "package x // PB3" > "$PCW/src/foo.go"
TRP="$WORK/pc.jsonl"; mktr "$TRP" "ccl-skills:go-microservice-dev"
d=$( cd "$PC" && stopjt PB3 "$TRP" | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "boundary from another line of history does not cover the worktree's change" || bad "PB3: got $d"
# P3b (control): a fresh session whose boundary is recorded inside the worktree is satisfied.
( cd "$PCW" && bash "$ENGINE" record --owners "go-microservice-dev" >/dev/null )
edit "$PCW/src/foo.go" PB3C | bash "$ENGINE" pretool >/dev/null
echo "package x // PB3C" > "$PCW/src/foo.go"
d=$( cd "$PC" && stopjt PB3C "$TRP" | bash "$ENGINE" stop | sdecision )
[ "$d" = stop ] && ok "control: a boundary recorded in the changed worktree satisfies Stop" || bad "PB3b: got $d"
# P3c: both checkouts changed; the boundary covers only main's line. Stop must block.
pc_reset
git -C "$PCW" commit -q --allow-empty -m wt-only
git -C "$PC" commit -q --allow-empty -m main-only
( cd "$PC" && bash "$ENGINE" record --owners "go-microservice-dev" >/dev/null )
edit "$PC/src/foo.go" PB3D | bash "$ENGINE" pretool >/dev/null
edit "$PCW/src/foo.go" PB3D | bash "$ENGINE" pretool >/dev/null
echo "package x // main" > "$PC/src/foo.go"; echo "package x // wt" > "$PCW/src/foo.go"
d=$( cd "$PC" && stopjt PB3D "$TRP" | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "a boundary covering only one of two changed checkouts does not satisfy Stop" || bad "PB3D: got $d"
# P4: a subagent is judged on paths it touched in the checkout where it touched them.
pc_reset
editaj(){ printf '{"tool_name":"Edit","tool_input":{"file_path":"%s"},"session_id":"%s","agent_id":"%s"}' "$1" "$2" "$3"; }
editaj "$PCW/src/foo.go" PB4 W1 | bash "$ENGINE" pretool >/dev/null
echo "package x // W1" > "$PCW/src/foo.go"
editaj "$PC/src/foo.go" PB4 W2 | bash "$ENGINE" pretool >/dev/null   # rejected: no change in main
d=$( cd "$PC" && printf '{"session_id":"PB4","agent_id":"W2"}' | bash "$ENGINE" stop | sdecision )
[ "$d" = stop ] && ok "sibling's change in another checkout does not block this subagent" || bad "PB4: got $d"
d=$( cd "$PC" && printf '{"session_id":"PB4","agent_id":"W1"}' | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "the worker that changed the worktree is still blocked" || bad "PB4b: got $d"
# D1: worktree names that sanitize alike (`a+b`, `a_b`) keep separate baselines.
pc_reset
WA="$WORK/pcn/feat+a"; WB="$WORK/pcn/feat_a"; mkdir -p "$WORK/pcn"
git -C "$PC" worktree add -q -b feat-plus "$WA" >/dev/null 2>&1
git -C "$PC" worktree add -q -b feat-under "$WB" >/dev/null 2>&1
edit "$WA/src/foo.go" PD1 | bash "$ENGINE" pretool >/dev/null          # touched, unchanged
edit "$WB/src/foo.go" PD1 | bash "$ENGINE" pretool >/dev/null
echo "package x // PD1" > "$WB/src/foo.go"
d=$( cd "$PC" && stopj PD1 | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "worktrees named a+b and a_b keep separate baselines" || bad "PD1: got $d"
# D2: a worktree moved after its baseline is still judged at its new path.
pc_reset
edit "$PCW/src/foo.go" PD2 | bash "$ENGINE" pretool >/dev/null
git -C "$PC" worktree move "$PCW" "$WORK/pc-moved" >/dev/null 2>&1
edit "$WORK/pc-moved/src/foo.go" PD2 | bash "$ENGINE" pretool >/dev/null
echo "package x // PD2" > "$WORK/pc-moved/src/foo.go"
d=$( cd "$PC" && stopj PD2 | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "moved worktree judged at its new path" || bad "PD2: got $d"
git -C "$PC" worktree remove --force "$WORK/pc-moved" >/dev/null 2>&1
# D3: a worktree path containing a tab survives enumeration.
pc_reset
WT3="$WORK/pc"$'\t'"tab"
git -C "$PC" worktree add -q -b pc-tab "$WT3" >/dev/null 2>&1
jq -nc --arg f "$WT3/src/foo.go" '{tool_name:"Edit",tool_input:{file_path:$f},session_id:"PD3"}' | bash "$ENGINE" pretool >/dev/null
echo "package x // PD3" > "$WT3/src/foo.go"
d=$( cd "$PC" && stopj PD3 | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "worktree path with a tab is judged" || bad "PD3: got $d"
git -C "$PC" worktree remove --force "$WT3" >/dev/null 2>&1
# D4: a main checkout with a separate git dir keeps a committed change visible.
SG="$WORK/sepgit"; rm -rf "$SG" "$WORK/sepgit.git"; mkdir -p "$SG/src"
git init -q --separate-git-dir "$WORK/sepgit.git" "$SG"
git -C "$SG" config user.email t@t; git -C "$SG" config user.name t
echo "package x" > "$SG/src/foo.go"
printf '{ "enabled": true, "product_globs": ["src/**"] }\n' > "$SG/.owner-dispatch.json"
git -C "$SG" add -A; git -C "$SG" commit -qm init
edit "$SG/src/foo.go" PD4 | bash "$ENGINE" pretool >/dev/null
echo "package x // PD4" > "$SG/src/foo.go"; git -C "$SG" commit -qam change
d=$( cd "$SG" && stopj PD4 | bash "$ENGINE" stop | sdecision )
[ "$d" = block ] && ok "separate git dir: committed change in main still judged" || bad "PD4: got $d"
# D5: a normalizer that exits 0 with no output is treated as unavailable.
EMPTYPY="$WORK/emptypy"; mkdir -p "$EMPTYPY"; printf '#!/bin/sh\nexit 0\n' > "$EMPTYPY/python3"; chmod +x "$EMPTYPY/python3"
out=$( cd "$WORK" && patchj "$PATCH" | PATH="$EMPTYPY:$PATH" bash "$ENGINE" pretool )
[ -z "$out" ] && ok "silent normalizer outside an opted-in repo => allow" || bad "PD5: $out"
# D6: a symlinked payload cwd is resolved physically before opt-in discovery.
fresh_repo "$RP" '{ "enabled": true, "strict": true, "product_globs": ["src/**"] }'
ln -sfn "$RP/src" "$WORK/link-src"
d=$( cd "$WORK" && jq -nc --arg p "$PATCH" --arg c "$WORK/link-src" '{tool_name:"apply_patch",tool_input:{command:$p},session_id:"RP3",cwd:$c}' \
     | PATH="$NOPY" bash "$ENGINE" pretool | decision )
[ "$d" = deny ] && ok "symlinked payload cwd resolves to the strict repo" || bad "PD6: got $d"
# D7: an extglob alternative with wildcards still records the write.
fresh_repo "$RV" '{ "enabled": true, "gate_bash": true, "product_globs": ["@(lib/*.c|src/*.h)"] }'
( cd "$RV" && bashjs "echo x >> lib/a.c" RG6 | bash "$ENGINE" pretool ) >/dev/null
[ -r "$(sdir "$RV")/s.RG6.bashwrite" ] && ok "extglob alternatives record the write" || bad "PD7: extglob literal"
# P5: evidence that cannot be read (no writable temp dir) fails open instead of reporting
#     a loaded owner as missing.
pc_reset
( cd "$PC" && bash "$ENGINE" record --owners "go-microservice-dev" >/dev/null )
edit "$PC/src/foo.go" PB5 | bash "$ENGINE" pretool >/dev/null
echo "package x // PB5" > "$PC/src/foo.go"
d=$( cd "$PC" && stopjt PB5 "$TRP" | TMPDIR="$WORK/no-such-dir" bash "$ENGINE" stop | sdecision )
[ "$d" = stop ] && ok "unwritable temp dir => owner evidence unverifiable => allow" || bad "PB5: got $d"
# P6: character-class and extglob globs still yield a usable literal.
fresh_repo "$RV" '{ "enabled": true, "gate_bash": true, "product_globs": ["**/*.[ch]"] }'
( cd "$RV" && bashjs "echo x >> src/main.c" RG5 | bash "$ENGINE" pretool ) >/dev/null
[ -r "$(sdir "$RV")/s.RG5.bashwrite" ] && ok "Bash write matched by \`**/*.[ch]\` records .bashwrite" || bad "PB6: [ch] glob"
# P7: the patch fallback resolves the repository from the payload's cwd.
fresh_repo "$RP" '{ "enabled": true, "strict": true, "product_globs": ["src/**"] }'
d=$( cd "$WORK" && jq -nc --arg p "$PATCH" --arg c "$RP" '{tool_name:"apply_patch",tool_input:{command:$p},session_id:"RP2",cwd:$c}' \
     | PATH="$NOPY" bash "$ENGINE" pretool | decision )
[ "$d" = deny ] && ok "patch fallback judges the payload cwd's strict repo" || bad "PB7: got $d"
# P8: a normalizer that fails to start is treated like a missing one.
BADPY="$WORK/badpy"; mkdir -p "$BADPY"; printf '#!/bin/sh\nexit 1\n' > "$BADPY/python3"; chmod +x "$BADPY/python3"
out=$( cd "$WORK" && patchj "$PATCH" | PATH="$BADPY:$PATH" bash "$ENGINE" pretool )
[ -z "$out" ] && ok "failing normalizer outside an opted-in repo => allow" || bad "PB8: $out"
# P9: an option value that is itself an option is refused.
( cd "$RS" && bash "$ENGINE" verify-invocations --owners --transcript "$TRE" >/dev/null 2>&1 ); rc=$?
[ "$rc" = 2 ] && ok "verify-invocations --owners --transcript => exit 2" || bad "PB9: rc=$rc"
( cd "$RS" && bash "$ENGINE" record --owners --ttl 60 >/dev/null 2>&1 ); rc=$?
[ "$rc" = 2 ] && ok "record --owners --ttl => exit 2" || bad "PB9b: rc=$rc"

echo "---"; echo "PASS=$PASS FAIL=$FAIL"; [ "$FAIL" -eq 0 ]
