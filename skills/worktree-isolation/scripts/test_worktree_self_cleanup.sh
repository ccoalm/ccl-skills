#!/usr/bin/env bash
# Behavior suite for worktree-self-cleanup.sh on synthetic repos.
#
# Refusal probes check exit 3 and that nothing was scheduled; each guards one
# predicate, so removing that predicate turns its probe red (the happy path
# would schedule and exit 0). Deferred probes use a fake `orca` on PATH to
# stand in for `orca terminal wait --for tui-idle`.
set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
SELF="${SELF_CLEANUP:-$SCRIPT_DIR/worktree-self-cleanup.sh}"
[ -f "$SELF" ] || { echo "FAIL: script not found: $SELF" >&2; exit 1; }

export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
unset MODE TARGET PANE REPLY_HANDLE SHOW SHOW_AGENT SHOW_HANDLE
unset CODEX_HOME CODEX_CI CODEX_SANDBOX CODEX_MANAGED_BY_NPM
unset CODEX_THREAD_ID CODEX_SESSION_ID ORCA_PANE_KEY WORKTREE_SELF_CLEANUP_TIMEOUT_MS
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR ORCA_TERMINAL_HANDLE ORCA_CLI_COMMAND WORKTREE_SELF_CLEANUP_DELAY

ROOT=$(mktemp -d "${SUITE_TMPDIR:-/tmp}/worktree-self-cleanup-test.XXXXXX") || exit 1
ROOT=$(cd "$ROOT" && pwd -P)
trap 'rm -rf "$ROOT"' EXIT
pass=0; fail=0
check() { if [ "$2" = "$3" ]; then pass=$((pass+1)); else fail=$((fail+1)); printf 'FAIL  %s: got [%s] want [%s]\n' "$1" "$2" "$3" >&2; fi; }

n=0
# mk <branch> — fresh repo; main checkout at $M, a worktree at $W on <branch>
# whose single commit is already merged into main.
mk() {
  n=$((n+1)); M="$ROOT/r$n/main"; W="$ROOT/r$n/wt"
  git init -q -b main "$M" && git -C "$M" commit -q --allow-empty -m c1
  printf 'ignored/\n' > "$M/.gitignore" && git -C "$M" add .gitignore && git -C "$M" commit -q -m ignore
  git -C "$M" worktree add -q -b "$1" "$W" && git -C "$W" commit -q --allow-empty -m work
  git -C "$M" merge -q --ff-only "$1"
}
run() { out=$("$SELF" "$@" 2>&1); rc=$?; }
# settle — wait up to 10s for the detached process to log its outcome.
settle() {
  local log; log="$(dirname "$M")/main/.git/worktree-self-cleanup.log"
  for _ in $(seq 1 50); do grep -qE 'removed|kept' "$log" 2>/dev/null && break; sleep 0.2; done
  cat "$log" 2>/dev/null
}
gone() { [ -d "$W" ] && echo present || echo gone; }
has_branch() { git -C "$M" rev-parse --verify --quiet "refs/heads/$1" >/dev/null && echo yes || echo no; }

# The main checkout sits on a merged feature branch here, so only the
# main-checkout predicate can refuse it.
mk feat/a; git -C "$M" checkout -q -b feat/top; run "$M"; check "main checkout refused" "$rc" 3
case "$out" in *"main checkout"*) check "main checkout reason" ok ok ;; *) check "main checkout reason" "$out" "main checkout" ;; esac
mk feat/b; git -C "$W" checkout -q --detach; run "$W"; check "detached refused" "$rc" 3
mk feat/c; echo x > "$W/new"; run "$W"; check "untracked refused" "$rc" 3
mk feat/d; echo x >> "$W/.gitignore"; run "$W"; check "modified refused" "$rc" 3
mk feat/e; git -C "$W" commit -q --allow-empty -m unmerged; run "$W"; check "unmerged tip refused" "$rc" 3
mk feat/f; mkdir "$W/sub"; run "$W/sub"; check "subdirectory path refused" "$rc" 3
# The default branch is whatever origin/HEAD names, not a fixed word.
mk lts; git -C "$M" update-ref refs/remotes/origin/lts main
git -C "$M" symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/lts
run "$W"; check "origin/HEAD branch refused" "$rc" 3
case "$out" in *"default branch"*) check "origin/HEAD refusal reason" ok ok ;; *) check "origin/HEAD refusal reason" "$out" "default branch" ;; esac
# A tag or branch that shadows the short name must not hide the default branch.
mk lts; git -C "$M" update-ref refs/remotes/origin/lts main
git -C "$M" symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/lts; git -C "$M" branch -q origin/lts main
run "$W"; check "origin/HEAD branch refused despite a shadowing branch" "$rc" 3
# A clone may name its remote anything (git clone -o upstream).
mk lts; git -C "$M" remote add upstream "$M"; git -C "$M" update-ref refs/remotes/upstream/lts main
git -C "$M" symbolic-ref refs/remotes/upstream/HEAD refs/remotes/upstream/lts
run "$W"; check "default branch of another remote refused" "$rc" 3
case "$out" in *"default branch: lts"*) check "other remote reason" ok ok ;; *) check "other remote reason" "$out" "default branch: lts" ;; esac
mk lts; git -C "$M" remote add team/up "$M"; git -C "$M" update-ref refs/remotes/team/up/lts main
git -C "$M" symbolic-ref refs/remotes/team/up/HEAD refs/remotes/team/up/lts
run "$W"; check "default branch of a remote with a slash refused" "$rc" 3
mk develop; git -C "$M" remote add origin "$M"; git -C "$M" remote add upstream "$M"
git -C "$M" update-ref refs/remotes/upstream/main main; git -C "$M" symbolic-ref refs/remotes/upstream/HEAD refs/remotes/upstream/main
run "$W"; check "unknown origin default refused beside a known remote" "$rc" 3
# A dangling HEAD disappears from for-each-ref. Without the branch match,
# the same fixture must reach cleanup, not a different refusal.
mutant="$ROOT/ignore-default.sh"
sed '/"\$prefix\$branch") refuse /d' "$SELF" > "$mutant" || exit 1
bash -n "$mutant" && chmod +x "$mutant" || exit 1
for remote in origin upstream; do
  mk develop
  for r in origin upstream; do
    git -C "$M" remote add "$r" "$M"
    git -C "$M" update-ref "refs/remotes/$r/main" main
    git -C "$M" symbolic-ref "refs/remotes/$r/HEAD" "refs/remotes/$r/main"
  done
  git -C "$M" symbolic-ref "refs/remotes/$remote/HEAD" "refs/remotes/$remote/develop"
  WORKTREE_SELF_CLEANUP_DELAY=0 run "$W"
  check "dangling $remote/HEAD protects develop" "$rc:$out" "3:refused: default branch: develop"
  if [ "$rc" = 0 ]; then settle >/dev/null; continue; fi
  SELF="$mutant" WORKTREE_SELF_CLEANUP_DELAY=0 run "$W"
  settle >/dev/null
  check "only $remote/HEAD protected develop" "$rc:$(gone):$(has_branch develop)" "0:gone:no"
done
mk develop; git -C "$M" remote add origin "$M"; run "$W"; check "unknown default refused" "$rc" 3
case "$out" in *"set-head"*) check "unknown default reason" ok ok ;; *) check "unknown default reason" "$out" set-head ;; esac
mk feat/lock; git -C "$M" worktree lock "$W"; run "$W"; check "locked refused" "$rc" 3
# A filter that fails has not shown that nothing is hidden.
mkdir -p "$ROOT/badsed"; printf '%s\n' '#!/usr/bin/env bash' 'case "$*" in *a-zS*) exit 4 ;; esac' "exec $(command -v sed) \"\$@\"" > "$ROOT/badsed/sed"
chmod +x "$ROOT/badsed/sed"; mk feat/filter; PATH="$ROOT/badsed:$PATH" run "$W"; check "failed index filter refused" "$rc" 3
# Each index flag hides a real edit from git status; the flag must be set and
# the edit invisible before the refusal counts as the guard's.
for flag in assume-unchanged skip-worktree; do
  mk "feat/$flag"; echo edit >> "$W/.gitignore"; git -C "$W" update-index "--$flag" .gitignore
  check "$flag hides the edit" "$(git -C "$W" status --porcelain -uall)" ""
  run "$W"; check "$flag edit refused" "$rc" 3
  case "$out" in *"hide edits"*) check "$flag refusal reason" ok ok ;; *) check "$flag refusal reason" "$out" "hide edits" ;; esac
done
mk feat/g; mkdir -p "$W/ignored"; echo data > "$W/ignored/out.bin"; run "$W"
check "unreviewed ignored refused" "$rc" 3
case "$out" in *ignored/*) check "ignored entries listed" ok ok ;; *) check "ignored entries listed" "$out" listed ;; esac
check "nothing scheduled on refusal" "$(gone)" present
mk feat/g2; mkdir -p "$W/ignored"; echo data > "$W/ignored/out.bin"
git -C "$W" config status.showUntrackedFiles no; run "$W"
check "ignored found despite showUntrackedFiles=no" "$rc" 3
# The main checkout contains the tip but the configured upstream does not:
# `git branch -d` would refuse, so scheduling must refuse too.
mk feat/u; git -C "$M" remote add origin "$M"; git -C "$M" update-ref refs/remotes/origin/feat/u main~1
git -C "$M" update-ref refs/remotes/origin/main main; git -C "$M" symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/main
git -C "$W" branch -q --set-upstream-to=origin/feat/u; run "$W"; check "upstream without tip refused" "$rc" 3

# Non-Orca path: short delay, then remove tree and branch.
mk feat/h; mkdir -p "$W/ignored"; echo cache > "$W/ignored/c"
WORKTREE_SELF_CLEANUP_DELAY=0 run --ignored-reviewed "$W"; check "reviewed ignored scheduled" "$rc" 0
log=$(settle); check "delay path removed tree" "$(gone)" gone
check "delay path removed branch" "$(has_branch feat/h)" no
case "$log" in *"removed $W and branch feat/h"*) check "delay path logged" ok ok ;; *) check "delay path logged" "$log" removed ;; esac
# A branch name never keeps a merged tree.
for name in Hotfix-Release develop; do
  mk "$name"; WORKTREE_SELF_CLEANUP_DELAY=0 run "$W"; check "merged $name scheduled" "$rc" 0
  settle >/dev/null; check "merged $name tree removed" "$(gone)" gone
  check "merged $name branch removed" "$(has_branch "$name")" no
done
mk feat/h2; WORKTREE_SELF_CLEANUP_DELAY=bogus run "$W"
log=$(settle); check "invalid delay kept tree" "$(gone)" present

# Orca path: the wait decides. The fake answers only the exact idle wait on the
# session's own terminal, so a wrong terminal or condition reads as "not idle".
FAKE="$ROOT/bin"; mkdir -p "$FAKE"
fake_orca() {
  printf '#!/bin/sh
[ "$*" = "terminal wait --terminal term_x --for tui-idle --timeout-ms 3600000" ] || exit 99
%s
' "$1" > "$FAKE/orca"
  chmod +x "$FAKE/orca"
}
orca_run() { PATH="$FAKE:$PATH" ORCA_TERMINAL_HANDLE=term_x run "$@"; }

fake_orca 'sleep 1; exit 0'
mk feat/i; orca_run "$W"; check "orca idle scheduled" "$rc" 0
check "orca waits before deleting" "$(gone)" present
case "$out" in *"once this session is idle"*) check "orca idle message" ok ok ;; *) check "orca idle message" "$out" idle ;; esac
settle >/dev/null; check "orca idle removed tree" "$(gone)" gone

mk feat/i2; ORCA_CLI_COMMAND="$FAKE/orca" ORCA_TERMINAL_HANDLE=term_x run "$W"; check "ORCA_CLI_COMMAND used" "$rc" 0
settle >/dev/null; check "ORCA_CLI_COMMAND removed tree" "$(gone)" gone

mk feat/i3; PATH="/usr/bin:/bin" ORCA_TERMINAL_HANDLE=term_x run "$W"; check "handle without CLI refused" "$rc" 3
check "refusal leaves no state" "$(ls "$M/.git" | grep -c '^worktree-self-cleanup\.[^l]')" 0

fake_orca 'exit 1'
mk feat/j; orca_run "$W"; check "orca timeout scheduled" "$rc" 0
log=$(settle); check "orca timeout kept tree" "$(gone)" present
check "orca timeout kept branch" "$(has_branch feat/j)" yes
case "$log" in *"not idle"*) check "orca timeout logged" ok ok ;; *) check "orca timeout logged" "$log" "not idle" ;; esac

# The session kept working and committed before going idle: keep everything.
fake_orca 'git -C "$WT" commit -q --allow-empty -m late; exit 0'
mk feat/k; orca_run "$W"; check "late commit scheduled" "$rc" 0
log=$(settle); check "late commit kept tree" "$(gone)" present
case "$log" in *"tip changed"*) check "late commit logged" ok ok ;; *) check "late commit logged" "$log" "tip changed" ;; esac

# A new ignored file after scheduling: git worktree remove would delete it
# silently, so only the worker's own recheck keeps the tree.
fake_orca 'mkdir -p "$WT/ignored"; echo result > "$WT/ignored/late.bin"; exit 0'
mk feat/l; orca_run "$W"
log=$(settle); check "late ignored file kept tree" "$(gone)" present
case "$log" in *"files changed since scheduling"*) check "late ignored logged" ok ok ;; *) check "late ignored logged" "$log" "files changed" ;; esac

# A reviewed ignored file overwritten with new content keeps the same status
# line; only its timestamp shows the change.
fake_orca 'echo costly > "$WT/ignored/out.bin"; exit 0'
mk feat/l2; mkdir -p "$W/ignored"; echo scratch > "$W/ignored/out.bin"; orca_run --ignored-reviewed "$W"
log=$(settle); check "overwritten ignored file kept tree" "$(gone)" present
case "$log" in *"files changed since scheduling"*) check "overwrite reached the stamp check" ok ok ;; *) check "overwrite reached the stamp check" "$log" "files changed" ;; esac

# A new ignored file copied in with old timestamps (rsync -a style) is still a
# new entry in the ignored list.
fake_orca 'echo report > "$WT/ignored/new.bin"; touch -d 2000-01-01 "$WT/ignored/new.bin" "$WT/ignored"; exit 0'
mk feat/l3; mkdir -p "$W/ignored"; echo scratch > "$W/ignored/out.bin"; orca_run --ignored-reviewed "$W"
log=$(settle); check "old-mtime new file kept tree" "$(gone)" present
case "$log" in *"ignored files changed"*) check "old-mtime new file logged" ok ok ;; *) check "old-mtime new file logged" "$log" "ignored files changed" ;; esac
check "no state left behind" "$(ls "$M/.git" | grep -c '^worktree-self-cleanup\.' )" 1

# Codex can become idle between replies while a Stop hook still needs its cwd.
# Return success for idle immediately. Only a matching exit releases the tree.
cat > "$FAKE/orca" <<'SH'
#!/bin/sh
case "$*" in
  "terminal show --terminal term_x --json")
    jq -n --arg path "$TARGET" --arg pane "${PANE:-leaf}" --arg mode "$SHOW" \
      --arg agent "${SHOW_AGENT:-codex}" --arg h "${SHOW_HANDLE:-term_x}" '
      {ok:($mode!="error"),result:{terminal:{handle:$h,agentIdentity:$agent,
        tabId:"tab",leafId:$pane,worktreePath:$path}}} |
      if $mode=="double" then ., . else . end' ;;
  "terminal wait --terminal term_x --for tui-idle --timeout-ms 3600000") exit 0 ;;
  "terminal list --worktree path:$WT --json")
    jq -n --arg mode "$MODE" '
      {ok:true,result:{truncated:($mode=="truncated"),
       terminals:[{verdict:(if $mode=="busy" then "live" else "exited" end)}]}}' ;;
  "terminal wait --terminal term_x --for exit --timeout-ms 3600000 --json")
    touch "$STATE/waiting"
    case "$MODE" in
      timeout) exit 1 ;;
      idle) echo '{"ok":true,"result":{"wait":{"handle":"term_x","condition":"tui-idle","satisfied":true,"status":"idle"}}}'; exit 0 ;;
      late) echo change >> "$WT/.gitignore" ;;
      hold)
        for _ in $(seq 1 120); do
          [ -f "$STATE/release" ] && break
          sleep 0.05
        done
        [ -f "$STATE/release" ] || exit 2 ;;
    esac
    jq -n --arg h "${REPLY_HANDLE:-term_x}" '
      {ok:true,result:{wait:{handle:$h,condition:"exit",satisfied:true,status:"exited"}}}' ;;
  *) exit 99 ;;
esac
SH
chmod +x "$FAKE/orca"
codex_run() {
  CODEX_THREAD_ID=test ORCA_PANE_KEY=tab:leaf TARGET="${TARGET:-$W}" orca_run "$W"
}
mk feat/stop
MODE=hold codex_run
check "codex schedules" "$rc" 0
case "$out" in *3600000*keep*"Close this pane"*"check the log"*) check "timeout visible" ok ok ;; *) check "timeout visible" missing ok ;; esac
case "$out" in *"terminal exits"*) check "codex exit message" ok ok ;; *) check "codex exit message" "$out" exit ;; esac
for _ in $(seq 1 80); do
  [ -f "$M"/.git/worktree-self-cleanup.*/waiting ] && break
  grep -qE 'removed|kept' "$M/.git/worktree-self-cleanup.log" && break
  sleep 0.05
done
check "a continuation hook still has its cwd" "$(cd "$W" 2>/dev/null && pwd)" "$W"
for state in "$M"/.git/worktree-self-cleanup.*/waiting; do
  [ ! -f "$state" ] || touch "${state%/*}/release"
done
settle >/dev/null
check "exit removes unchanged worktree and branch" "$(gone):$(has_branch feat/stop)" gone:no
mk feat/timeout; MODE=timeout codex_run
log=$(settle); check "exit timeout leaves tree and branch" "$(gone):$(has_branch feat/timeout)" present:yes
case "$log" in *"terminal exit wait failed"*) check "timeout logged" ok ok ;; *) check "timeout logged" "$log" timeout ;; esac
mk feat/reuse; REPLY_HANDLE=term_y codex_run
settle >/dev/null; check "wrong exit handle keeps tree" "$(gone)" present
mk feat/idle; MODE=idle codex_run
log=$(settle); check "idle reply keeps tree" "$(gone)" present
case "$log" in *"exit not confirmed"*) check "idle rejected" yes yes ;; *) check "idle rejected" "$log" unconfirmed ;; esac
for mode in busy truncated; do
  mk "feat/$mode"; MODE="$mode" codex_run
  log=$(settle)
  check "$mode terminal list keeps worktree" "$(gone):$(has_branch "feat/$mode")" present:yes
  case "$log" in *"terminal list"*) check "$mode recheck logged" ok ok ;; *) check "$mode recheck logged" "$log" kept ;; esac
done
mk feat/late; MODE=late codex_run
settle >/dev/null; check "late work keeps tree" "$(gone)" present
mk feat/pane; PANE=other codex_run
check "wrong pane refuses scheduling" "$rc" 3
mk feat/path; TARGET="$M" codex_run
check "wrong worktree refuses scheduling" "$rc" 3
mk feat/nopane; CODEX_THREAD_ID=test orca_run "$W"
check "Codex without pane refused" "$rc" 3
mk feat/marker; CODEX_CI=1 orca_run "$W"
check "Codex without thread ID never uses idle" "$rc" 3
mk feat/custom; WORKTREE_SELF_CLEANUP_TIMEOUT_MS=1200 codex_run
case "$out" in *1200*) check "configured timeout visible" ok ok ;; *) check "configured timeout visible" missing ok ;; esac
settle >/dev/null
# Remove each identity guard in isolation. The same mismatched input must
# then make it all the way to deletion, never to a second, masking refusal.
for guard in pane path reply identity handle success count busy truncated; do
  case "$guard" in
    busy) edit='s/all(.\[\]; .verdict == "exited")/true/' ;;
    truncated) edit='s/.\[0\].result.truncated == false/true/' ;;
    identity) edit='s/.agentIdentity == "codex"/true/' ;;
    handle) edit='s/.handle == $h and .agentIdentity/true and .agentIdentity/' ;;
    success) edit='s/length == 1 and .\[0\].ok == true and (\.\[0\].result.terminal/length == 1 and true and (.[0].result.terminal/' ;;
    count) edit='s/length == 1 and/true and/' ;;
    pane) edit='s/(.tabId + ":" + .leafId) == $pane/true/' ;;
    path) edit='s/.worktreePath == $path/true/' ;;
    reply) edit='s/.handle == $h and .condition/true and .condition/' ;;
  esac
  sed "$edit" "$SELF" > "$mutant" && chmod +x "$mutant" || exit 1
  mk "feat/mutant-$guard"
  bad_terminal() {
    case "$guard" in
      pane) PANE=other codex_run ;;
      path) TARGET="$M" codex_run ;;
      reply) REPLY_HANDLE=term_y codex_run ;;
      identity) SHOW_AGENT=other codex_run ;;
      handle) SHOW_HANDLE=term_y codex_run ;;
      success) SHOW=error codex_run ;;
      count) SHOW=double codex_run ;;
      busy|truncated) MODE="$guard" codex_run ;;
    esac
  }
  if [ "$guard" != reply ] && [ "$guard" != busy ] && [ "$guard" != truncated ]; then
    bad_terminal
    check "reject wrong $guard" "$rc" 3
    if [ "$rc" = 0 ]; then settle >/dev/null; continue; fi
  fi
  SELF="$mutant" bad_terminal
  if [ "$rc" = 0 ]; then settle >/dev/null; fi
  check "only the $guard guard prevented deletion" "$rc:$(gone)" 0:gone
done
mk feat/nohost; CODEX_SESSION_ID=test WORKTREE_SELF_CLEANUP_DELAY=0 run "$W"
check "no Codex exit signal refuses timer" "$rc" 3

run; check "usage error" "$rc" 2

printf 'worktree-self-cleanup: %d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
