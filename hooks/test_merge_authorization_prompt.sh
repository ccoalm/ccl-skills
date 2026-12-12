#!/usr/bin/env bash
# Deterministic behavior suite for hooks/merge-authorization-prompt.sh
# (the merge-authorization release-valve armer). Self-contained: feeds
# constructed UserPromptSubmit JSON with TMPDIR pointed into a throwaway
# dir and asserts sentinel arming/clearing semantics. Registered in the
# Makefile `test` target and the ccl-skills-hooks-tests CI job.
set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
HOOK="${HOOK:-$SCRIPT_DIR/merge-authorization-prompt.sh}"
[ -f "$HOOK" ] || { echo "FAIL: hook not found: $HOOK" >&2; exit 1; }
command -v jq >/dev/null 2>&1 || { echo "FAIL: jq required for this suite" >&2; exit 1; }

tmp="$(mktemp -d "${TMPDIR:-/tmp}/merge-auth-prompt-test.XXXXXX")" || exit 1
trap 'rm -rf "$tmp"' EXIT

SID="sess-prompt-test"
AUTH_DIR="$tmp/ccl-skills-merge-auth-$(id -u)"
SENT="$AUTH_DIR/$SID"

git -C "$tmp" init -q repo
git -C "$tmp/repo" remote add origin https://example.invalid/team/project.git

pass=0; fail=0

send() { # send <prompt> [sid]
  local p="$1" s="${2-$SID}"
  jq -nc --arg p "$p" --arg s "$s" --arg w "$tmp/repo" '{prompt:$p,session_id:$s,cwd:$w}' | TMPDIR="$tmp" bash "$HOOK"
}

expect_armed() { # expect_armed <prompt> [expected sentinel content]
  rm -f "$SENT"
  send "$1"
  if [ -f "$SENT" ] && { [ $# -lt 2 ] || [ "$(cat "$SENT")" = "$2" ]; }; then
    pass=$((pass+1))
  else
    fail=$((fail+1)); printf 'FAIL  [want=armed%s got=%s]  %q\n' \
      "${2:+ ($2)}" "$(cat "$SENT" 2>/dev/null || echo not-armed)" "$1" >&2
  fi
  rm -f "$SENT"
}

expect_not_armed() { # expect_not_armed <prompt>
  rm -f "$SENT"
  send "$1"
  if [ ! -f "$SENT" ]; then pass=$((pass+1)); else
    fail=$((fail+1)); printf 'FAIL  [want=not-armed got=armed]  %q\n' "$1" >&2
  fi
  rm -f "$SENT"
}

# --- standalone explicit merge directives ARM the sentinel ---
expect_armed '合并' 'armed'
expect_armed 'merge' 'armed'
expect_armed 'Merge'
expect_armed 'MERGE'
expect_armed '合并吧'
expect_armed '请直接合并'
expect_armed '直接合并'
expect_armed '可以合并'
expect_armed 'land it'
expect_armed 'merge it'
expect_armed 'merge !546' 'armed 546'
expect_armed 'merge 546' 'armed 546'
expect_armed '合并这个MR'
expect_armed '合并 MR' 'armed'
expect_armed '合并 546' 'armed 546'
expect_armed 'merge the pr'

# --- negations / prose / anything with free text must NOT arm ---
expect_not_armed '合了'   # past-tense ambiguity: deliberately not a directive
expect_not_armed '别合并'
expect_not_armed '不要merge'
expect_not_armed '先不合并'
expect_not_armed '先别合并'
expect_not_armed 'merge conflicts 怎么解决'
expect_not_armed 'merge完成后清理worktree'
expect_not_armed '帮我看看这个 merge 请求'
expect_not_armed 'merged'
expect_not_armed 'merging'
expect_not_armed 'landing page 怎么写'
expect_not_armed '把这个功能做完然后合并到主干再发布'
expect_not_armed ''
expect_not_armed '合并
再清理 worktree'   # multi-line is never a standalone directive

# --- whitespace / punctuation tolerance ---
expect_armed '  合并  '
expect_armed '合并。'
expect_armed 'merge!'

# --- batch directive (spec 008): counted grant `armed batch N` ---
expect_armed '批量合并 30' 'armed batch 30'
expect_armed '批量合并30' 'armed batch 30'
expect_armed '批量合并 30 个' 'armed batch 30'
expect_armed 'batch merge 12' 'armed batch 12'
expect_armed '批量合并 ３０' 'armed batch 30'   # fullwidth digits (challenge R2 P2)
expect_armed '批量合并３０' 'armed batch 30'
expect_armed '批量merge 5' 'armed batch 5'
expect_armed '请批量合并 999' 'armed batch 999'
expect_armed '批量合并 1。' 'armed batch 1'
# count is REQUIRED and well-formed: bare/zero/leading-zero/overflow never arm
expect_not_armed '批量合并'
expect_not_armed 'batch merge'
expect_not_armed '批量合并 0'
expect_not_armed '批量合并 007'
expect_not_armed '批量合并 1000'
# negation / free text must NOT arm
expect_not_armed '别批量合并 30'
expect_not_armed '不要批量合并 30'
expect_not_armed '批量合并 30 然后打 tag'
expect_not_armed '批量合并这30个MR怎么样'
expect_not_armed '批量合并
30'   # multi-line never arms

# --- number binding: a named MR/PR number is recorded in the grant ---
rm -f "$SENT"
send 'merge !546'
if [ "$(cat "$SENT" 2>/dev/null)" = "armed 546" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo "FAIL  'merge !546' must arm bound to 546, got: $(cat "$SENT" 2>/dev/null)" >&2
fi
rm -f "$SENT"
send '合并'
if [ "$(cat "$SENT" 2>/dev/null)" = "armed" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo "FAIL  bare 合并 must arm unbound, got: $(cat "$SENT" 2>/dev/null)" >&2
fi
rm -f "$SENT"

# --- latest-message semantics: a new non-directive prompt CLEARS the grant ---
rm -f "$SENT"
send '合并'
if [ -f "$SENT" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo 'FAIL  arm-before-clear' >&2; fi
send '改一下 README 再说'
if [ ! -f "$SENT" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo 'FAIL  new prompt must clear pending grant' >&2; fi
rm -f "$SENT"

# --- session lock (review P1): arming requires the lock; revocation never
# blocked. A FRESH lock held by a peer suppresses arming (false negative =
# safe); a STALE (≥1 min) lock is a crashed holder and gets broken. ---
LOCK="$AUTH_DIR/$SID.lock"
mkdir -p "$AUTH_DIR"; chmod 700 "$AUTH_DIR"
mkdir "$LOCK"
send '合并'
if [ ! -f "$SENT" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL  held fresh lock must suppress arming' >&2
fi
printf 'armed batch 5\n' >"$SENT"
send '停一下'
if [ ! -f "$SENT" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL  revocation must run even under a held lock' >&2
fi
rmdir "$LOCK" 2>/dev/null
mkdir "$LOCK"
old_ts=$(date -v-5M +%Y%m%d%H%M 2>/dev/null || date -d '-5 minutes' +%Y%m%d%H%M)
touch -t "$old_ts" "$LOCK"
send '合并'
if [ -f "$SENT" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL  stale lock must be broken and arming proceed' >&2
fi
if [ ! -d "$LOCK" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL  hook must release the lock on exit' >&2
fi
rm -f "$SENT"

# --- degrade / hostile inputs: no session_id, path-traversal session_id ---
before_missing_sid=$(ls -A "$AUTH_DIR" 2>/dev/null)
jq -nc '{prompt:"合并"}' | TMPDIR="$tmp" bash "$HOOK"
if [ "$(ls -A "$AUTH_DIR" 2>/dev/null)" = "$before_missing_sid" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL  missing session_id must be a no-op' >&2
fi
send '合并' '../evil'
if [ ! -f "$tmp/evil" ] && [ ! -f "$AUTH_DIR/../evil" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL  path-traversal session_id must be rejected' >&2
fi
out=$(printf 'not-json' | TMPDIR="$tmp" bash "$HOOK")
if [ -z "$out" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL  bad json -> $out" >&2; fi

# Target goals have a closed grammar and retain their original deadline.
expect_goal() {
  rm -f "$SENT"
  send "$1"
  if [ -s "$SENT" ] && jq -e '.kind == "target-goal" and .state == "active" and .id == "123" and .repo == "example.invalid/team/project"' "$SENT" >/dev/null 2>&1; then
    pass=$((pass+1))
  else fail=$((fail+1)); echo "FAIL target goal not armed: $1" >&2; fi
}
expect_goal '完成并合并 PR #123'
expect_goal 'finish and merge PR #123'
for bad in '完成并合并 PR #123？' '不要完成并合并 PR #123' '如果通过，完成并合并 PR #123' '“完成并合并 PR #123”' '完成并合并 PR #123 然后发布' '完成并合并 PR #0123' '发布下个 npm 补丁'; do
  expect_not_armed "$bad"
done
for neutral in '继续' '继续吧' '进度' '状态' 'continue' 'status' 'progress'; do
  rm -f "$SENT"
  send "$neutral"
  if [ ! -f "$SENT" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL neutral created authority: $neutral" >&2; fi
  expect_goal '完成并合并 PR #123'
  old_ts=$(date -v-30M +%Y%m%d%H%M 2>/dev/null || date -d '-30 minutes' +%Y%m%d%H%M)
  touch -t "$old_ts" "$SENT"
  cp -p "$SENT" "$tmp/before-neutral"
  send "$neutral"
  if cmp -s "$SENT" "$tmp/before-neutral" && [ ! "$SENT" -nt "$tmp/before-neutral" ]; then
    pass=$((pass+1))
  else fail=$((fail+1)); echo "FAIL neutral must preserve scope and original expiry: $neutral" >&2; fi
done
expect_goal '完成并合并 PR #123'
send '先改 README'
if sed -n '1p' "$SENT" 2>/dev/null | jq -e '.state == "suspended"' >/dev/null 2>&1; then pass=$((pass+1)); else fail=$((fail+1)); echo 'FAIL unresolved message must suspend goal' >&2; fi
send '继续'
if sed -n '1p' "$SENT" 2>/dev/null | jq -e '.state == "suspended"' >/dev/null 2>&1; then pass=$((pass+1)); else fail=$((fail+1)); echo 'FAIL neutral must not reactivate suspended goal' >&2; fi
for revoke in '停止' '停一下' '不要合并' '撤销合并授权' 'stop' 'pause' 'cancel merge'; do
  expect_goal '完成并合并 PR #123'
  send "$revoke"
  if [ ! -f "$SENT" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL explicit revocation: $revoke" >&2; fi
done
send '批量合并 3'
send '继续'
if [ ! -f "$SENT" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo 'FAIL legacy batch still clears on neutral prompt' >&2; fi

# Multi-target target-goal directives (1..10 distinct IDs, OE-1.3).
expect_multi_goal() { # expect_multi_goal <prompt> <expected_family> <expected_json_ids> [locale]
  local p="$1" fam="$2" want_ids="$3" loc="${4:-}"
  rm -f "$SENT"
  if [ -n "$loc" ]; then
    jq -nc --arg p "$p" --arg s "$SID" --arg w "$tmp/repo" '{prompt:$p,session_id:$s,cwd:$w}' \
      | LC_ALL="$loc" TMPDIR="$tmp" bash "$HOOK"
  else
    send "$p"
  fi
  if [ -s "$SENT" ] && jq -e --arg fam "$fam" --argjson ids "$want_ids" '
    .kind == "target-goal" and .state == "active"
    and (has("id") | not) and .ids == $ids
    and .repo == "example.invalid/team/project" and .family == $fam' "$SENT" >/dev/null 2>&1; then
    pass=$((pass+1))
  else
    fail=$((fail+1))
    printf 'FAIL multi target-goal not armed [want fam=%s ids=%s got=%s]: %s\n' \
      "$fam" "$want_ids" "$(cat "$SENT" 2>/dev/null || echo not-armed)" "$p" >&2
  fi
  rm -f "$SENT"
}
expect_multi_goal '完成并合并 PR #123 #124' gh '["123","124"]'
expect_multi_goal '请完成并合并 PR #123、#124 和 #125。' gh '["123","124","125"]'
expect_multi_goal '完成并合并 PR #123，#124' gh '["123","124"]'
expect_multi_goal '完成并合并 PR #123，#124' gh '["123","124"]' C
expect_multi_goal '完成并合并 PR 123，124' gh '["123","124"]'
expect_multi_goal '完成并合并 PR 123，124' gh '["123","124"]' C
expect_multi_goal '完成并合并 PR 123、124' gh '["123","124"]' C
expect_multi_goal '完成并合并 PR 123, 124' gh '["123","124"]'
expect_multi_goal '完成并合并 PR #123,#124' gh '["123","124"]'
expect_multi_goal '完成并合并 PR #123,#124' gh '["123","124"]' C
expect_multi_goal '完成并合并 PR 123 和 124' gh '["123","124"]'
expect_multi_goal '完成并合并 PR #１２３ #１２４' gh '["123","124"]'
expect_multi_goal 'finish and merge PR #123, #124' gh '["123","124"]'
expect_multi_goal 'finish and merge PRs #123 and #124' gh '["123","124"]'
expect_multi_goal 'finish and merge PRs #123, #124, and #125!' gh '["123","124","125"]'
expect_multi_goal '完成并合并 MR !123 !124' glab '["123","124"]'
expect_multi_goal 'finish and merge MRs !10 !20' glab '["10","20"]'
expect_multi_goal '完成并合并 PR #1 #2 #3 #4 #5 #6 #7 #8 #9 #10' gh '["1","2","3","4","5","6","7","8","9","10"]'
expect_multi_goal '完成并合并 123 124' gh '["123","124"]'
expect_multi_goal '完成并合并 #123 #124' gh '["123","124"]'
expect_multi_goal 'finish and merge 123, 124' gh '["123","124"]'
expect_goal '完成并合并 123'
expect_goal '完成并合并 #123'
expect_goal 'finish and merge #123'

# Short multi-ID directives (2..10 IDs, PR/MR optional) arm target-goal, while
# legacy bare `merge`, `合并`, `merge !546`, `合并 546`, and `批量合并 N` keep
# their original sentinel forms.
expect_multi_goal '合并 123 124' gh '["123","124"]'
expect_multi_goal '合并 123 124 125' gh '["123","124","125"]'
expect_multi_goal '合并 #123 #124' gh '["123","124"]'
expect_multi_goal '合并 !123 !124' gh '["123","124"]'
expect_multi_goal '合并 123、124' gh '["123","124"]'
expect_multi_goal '合并 123，124' gh '["123","124"]' C
expect_multi_goal '合并 123, 124' gh '["123","124"]'
expect_multi_goal '请合并 123 和 124 吧' gh '["123","124"]'
expect_multi_goal 'merge 123 124' gh '["123","124"]'
expect_multi_goal 'merge !123 !124' gh '["123","124"]'
expect_multi_goal 'merge #123, #124' gh '["123","124"]'
expect_multi_goal 'merge 123 and 124' gh '["123","124"]'
expect_multi_goal 'land 123 124' gh '["123","124"]'
expect_multi_goal '合并 PR 123 124' gh '["123","124"]'
expect_multi_goal '合并 MR !123 !124' glab '["123","124"]'

# Legacy single-target and batch directives remain unchanged.
expect_armed '合并' 'armed'
expect_armed 'merge' 'armed'
expect_armed '合并 546' 'armed 546'
expect_armed 'merge !546' 'armed 546'
expect_armed 'merge #42' 'armed 42'
expect_armed '批量合并 3' 'armed batch 3'
expect_armed 'batch merge 5' 'armed batch 5'

for bad_multi in \
  '完成并合并 PR #1 #2 #3 #4 #5 #6 #7 #8 #9 #10 #11' \
  '合并 1 2 3 4 5 6 7 8 9 10 11' \
  '完成并合并 PR #123 #123' \
  '合并 123 123' \
  '完成并合并 PR #123, #124, #123' \
  '完成并合并 PR #12 3' \
  '完成并合并 PR 12 #3' \
  '合并 #12 3' \
  '合并 12 #3' \
  '完成并合并 PR #123 124' \
  'finish and merge PR #1,234' \
  'merge #1,234' \
  '完成并合并 PR 12,345' \
  '合并 12,345' \
  '完成并合并 PR 1,234,567' \
  '完成并合并 PR #123 #0124' \
  '合并 123 0124' \
  '完成并合并 PR #123 #0' \
  '合并 123 0' \
  '完成并合并 PR #123 #1234567' \
  '完成并合并 PR #123-#124' \
  '合并 123-124' \
  '完成并合并 PR #123..#124' \
  '完成并合并 PR #123 MR !124' \
  '别合并 123 124' \
  '不要合并 123 124' \
  '合并 123 124 然后发布' \
  '合并 123 124？' \
  '完成并合并 PR #123 #124 然后发布' \
  '完成并合并 PR #123 #124？'; do
  expect_not_armed "$bad_multi"
  rm -f "$SENT"
  jq -nc --arg p "$bad_multi" --arg s "$SID" --arg w "$tmp/repo" '{prompt:$p,session_id:$s,cwd:$w}' \
    | LC_ALL=C TMPDIR="$tmp" bash "$HOOK"
  if [ ! -f "$SENT" ]; then pass=$((pass+1)); else
    fail=$((fail+1)); printf 'FAIL  [LC_ALL=C want=not-armed got=armed]  %q\n' "$bad_multi" >&2
  fi
  rm -f "$SENT"
done

# A rejected duplicate-ID target-goal is still a new non-neutral user message:
# it must clear a pending batch grant and suspend an active target-goal grant.
send '批量合并 3'
send '完成并合并 PR #123 #123'
if [ ! -f "$SENT" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL duplicate-ID prompt must clear prior counted grant' >&2
fi
expect_goal '完成并合并 PR #123'
send '完成并合并 PR #456 #456'
if [ -s "$SENT" ] && jq -e '.kind == "target-goal" and .state == "suspended" and .id == "123"' "$SENT" >/dev/null 2>&1; then
  pass=$((pass+1))
else
  fail=$((fail+1)); echo 'FAIL duplicate-ID prompt must suspend prior target-goal without overwriting it' >&2
fi
rm -f "$SENT"
send '批量合并 3'
send $'<task-notification>\n<summary>先别合并</summary>\n</task-notification>'
if [ ! -f "$SENT" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo 'FAIL a stop inside notification markup must revoke a counted grant' >&2; fi

# A host task notification reaches this hook with no field that tells it apart
# from typed text, so it is handled as a user message: it revokes single and
# counted grants (a stop typed in its markup must still revoke) and never arms.
note=$'<task-notification>\n<task-id>abc123</task-id>\n<status>completed</status>\n<summary>Background command "wait for CI" completed (exit code 0)</summary>\n</task-notification>'
send '批量合并 3'
send "$note"
if [ ! -f "$SENT" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo 'FAIL a notification must revoke a counted grant' >&2; fi
send '合并'
send $'<task-notification>\n<summary>先别合并</summary>\n</task-notification>'
if [ ! -f "$SENT" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo 'FAIL a stop inside notification markup must revoke' >&2; fi
expect_not_armed $'<task-notification>\n<summary>合并</summary>\n</task-notification>'
git -C "$tmp/repo" remote set-url origin 'https://user:password@example.invalid/team/project.git'
expect_not_armed '完成并合并 PR #123'
git -C "$tmp/repo" remote set-url origin 'git@example.invalid:team/project.git'
expect_goal '完成并合并 PR #123'
git -C "$tmp/repo" remote set-url origin 'ssh://git@example.invalid/team/project.git'
expect_goal '完成并合并 PR #123'
git -C "$tmp/repo" remote set-url origin $'https://example.invalid/team/project.git\nhttps://user:password@example.org/team/other'
expect_not_armed '完成并合并 PR #123'
git -C "$tmp/repo" remote remove origin
expect_not_armed '完成并合并 PR #123'

if [ "$fail" -ne 0 ]; then
  echo "test_merge_authorization_prompt: FAIL pass=$pass fail=$fail" >&2
  exit 1
fi
echo "test_merge_authorization_prompt_ok pass=$pass"
