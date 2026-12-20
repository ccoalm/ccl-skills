#!/usr/bin/env bash
# Schedule removal of the worktree this session works in, after the host releases it.
#
# Usage: worktree-self-cleanup.sh [--ignored-reviewed] <worktree-path>
#
# Under Orca, Codex can report idle before a Stop hook continues the turn.
# Wait for the originating terminal to exit. Never close it or type into it.
# Other Orca sessions wait for tui-idle. Timeout or error keeps the tree.
# Without Orca refuse Codex cleanup. Other hosts retain the short delay
# (WORKTREE_SELF_CLEANUP_DELAY, default 5 seconds).
# The process then rechecks branch, tip, the ignored list and that
# no file under the tree is newer than a stamp taken before the scans, runs
# `git worktree remove` (no --force) and `git branch -d` (not -D) from the main
# checkout, and appends every step to <git-common-dir>/worktree-self-cleanup.log.
#
# The caller has already confirmed integration (worktree-isolation
# references/merge-and-teardown.md, 收尾). This script only refuses what it can
# see: the main checkout, a detached HEAD, the default branch (main, master or
# the one a remote's HEAD names; an unknown default is refused too),
# a locked worktree,
# uncommitted or untracked files, files marked assume-unchanged or skip-worktree,
# a failed ignored scan, unreviewed ignored files
# (pass --ignored-reviewed after rescuing costly ones), and a tip that
# `git branch -d` would refuse.
# Output: the schedule line on stdout, refusals on stderr.
# Exit: 0 scheduled, 2 usage, 3 refused.
set -uo pipefail

reviewed=0
if [ "${1:-}" = "--ignored-reviewed" ]; then reviewed=1; shift; fi
[ $# -eq 1 ] || { echo "usage: $0 [--ignored-reviewed] <worktree-path>" >&2; exit 2; }
state=
refuse() { [ -z "$state" ] || rm -rf "$state"; echo "refused: $*" >&2; exit 3; }

wt=$(cd "$1" 2>/dev/null && pwd -P) || refuse "no such directory: $1"
top=$(git -C "$wt" rev-parse --show-toplevel 2>/dev/null) || refuse "not a git worktree: $wt"
[ "$(cd "$top" && pwd -P)" = "$wt" ] || refuse "not the worktree root: $wt (root is $top)"
[ -z "$(git -C "$wt" rev-parse --show-superproject-working-tree 2>/dev/null)" ] || refuse "submodule"
gitdir=$(cd "$wt" && cd "$(git rev-parse --git-dir)" && pwd -P) || refuse "cannot resolve git dir"
common=$(cd "$wt" && cd "$(git rev-parse --git-common-dir)" && pwd -P) || refuse "cannot resolve common dir"
[ "$gitdir" != "$common" ] || refuse "this is the main checkout"
main=$(git -C "$wt" worktree list --porcelain | sed -n '1s/^worktree //p')
[ -n "$main" ] && [ -d "$main" ] || refuse "main checkout not found in the worktree list"
log="$common/worktree-self-cleanup.log"
{ : >>"$log"; } 2>/dev/null || refuse "cannot write log $log"
# Taken before any scan: a file written from here on is newer than the stamp.
state=$(mktemp -d "$common/worktree-self-cleanup.XXXXXX") || refuse "cannot create a state directory in $common"
touch "$state/stamp" || refuse "cannot create a timestamp in $state"

[ ! -e "$gitdir/locked" ] || refuse "locked worktree"
ref=$(git -C "$wt" symbolic-ref --quiet HEAD) || refuse "detached HEAD"
branch=${ref#refs/heads/}
case "$branch" in main|master) refuse "default branch: $branch" ;; esac
# Read HEAD itself: for-each-ref omits it when the tracking ref is missing.
remotes=$(git -C "$wt" remote) || refuse "cannot list remotes"
unknown="default branch unknown; run git remote set-head <remote> -a, then retry"
known=0
while IFS= read -r remote; do
  prefix="refs/remotes/$remote/"
  if default=$(git -C "$wt" symbolic-ref --quiet "${prefix}HEAD"); then
    case "$default" in
      "$prefix$branch") refuse "default branch: $branch" ;;
      "$prefix"?*) known=1 ;;
      *) refuse "$unknown" ;;
    esac
  else
    # Additional forks often have no HEAD. A configured origin must have one.
    [ "$?" = 1 ] || refuse "cannot read $remote/HEAD"
    [ "$remote" != origin ] || [ -z "$remotes" ] || refuse "$unknown"
  fi
done <<< "${remotes:-origin}"
[ "$known" = 1 ] || [ -z "$remotes" ] || refuse "$unknown"
tip=$(git -C "$wt" rev-parse HEAD) || refuse "cannot read HEAD"

flags=$(git -C "$wt" ls-files -v) || refuse "git ls-files -v failed"
hidden=$(printf '%s\n' "$flags" | LC_ALL=C sed -n '/^[a-zS] /p') || refuse "cannot filter git ls-files -v"
[ -z "$hidden" ] || refuse "files marked assume-unchanged or skip-worktree hide edits:
$hidden"
dirty=$(git -C "$wt" status --porcelain -uall) || refuse "git status failed"
[ -z "$dirty" ] || refuse "uncommitted or untracked files:
$dirty"
ignored=$(git -C "$wt" status --ignored -s -uall) || refuse "ignored scan failed (git status --ignored -s exited non-zero)"
if [ -n "$ignored" ] && [ "$reviewed" -eq 0 ]; then
  refuse "ignored files present; rescue costly ones, then rerun with --ignored-reviewed:
$ignored"
fi
printf '%s\n' "$ignored" > "$state/ignored" || refuse "cannot record the ignored list"

# Same rule as `git branch -d`: the upstream when one resolves, else the HEAD of
# the checkout that runs the delete.
up=$(git -C "$wt" rev-parse --verify --quiet '@{upstream}' 2>/dev/null) || up=
if [ -n "$up" ]; then
  git -C "$wt" merge-base --is-ancestor "$tip" "$up" ||
    refuse "git branch -d would refuse $branch: its upstream does not contain the tip (fetch first)"
else
  git -C "$main" merge-base --is-ancestor "$tip" HEAD ||
    refuse "git branch -d would refuse $branch: the main checkout's HEAD does not contain the tip (update it first)"
fi

handle=${ORCA_TERMINAL_HANDLE:-}
orca_cli=
if [ -n "$handle" ]; then
  orca_cli=${ORCA_CLI_COMMAND:-$(command -v orca)}
  [ -n "$orca_cli" ] && [ -x "$orca_cli" ] || refuse "ORCA_TERMINAL_HANDLE is set but no Orca CLI is runnable (ORCA_CLI_COMMAND or orca on PATH)"
fi

# Codex sets these in its tool processes. A missing handle must never
# silently downgrade a Codex invocation to the fixed-delay path.
wait_exit=0
if [ -n "${CODEX_THREAD_ID:-}${CODEX_SESSION_ID:-}${CODEX_CI:-}${CODEX_SANDBOX:-}${CODEX_MANAGED_BY_NPM:-}" ]; then
  [ -n "$handle" ] && [ -n "${ORCA_PANE_KEY:-}" ] ||
    refuse "Codex needs an Orca terminal exit signal; clean up from the main checkout after exit"
  command -v jq >/dev/null || refuse "jq is needed to verify the Codex terminal"
  "$orca_cli" terminal show --terminal "$handle" --json 2>/dev/null |
    jq -se --arg h "$handle" --arg path "$wt" --arg pane "$ORCA_PANE_KEY" '
      length == 1 and .[0].ok == true and (.[0].result.terminal |
        .handle == $h and .agentIdentity == "codex" and .worktreePath == $path and
        (.tabId + ":" + .leafId) == $pane)' >/dev/null 2>&1 ||
    refuse "cannot verify this Codex pane and worktree; for a separate unused tree, follow teardown step 3"
  wait_exit=1
fi

# shellcheck disable=SC2016  # expanded by the detached shell
worker='
say() { printf "%s %s\n" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }
keep() { rm -rf "$STATE"; say "kept $WT: $*"; exit 1; }
say "scheduled $WT ($BR @ $TIP)"
if [ "$WAIT_EXIT" = 1 ]; then
  reply=$("$ORCA_CLI" terminal wait --terminal "$HANDLE" --for exit --timeout-ms "$TIMEOUT_MS" --json 2>/dev/null) ||
    keep "terminal exit wait failed or timed out (limit ${TIMEOUT_MS}ms)"
  printf "%s\n" "$reply" | jq -se --arg h "$HANDLE" "$EXIT_FILTER" >/dev/null 2>&1 ||
    keep "terminal exit not confirmed"
  # A second pane can start during the wait without writing any files.
  panes=$("$ORCA_CLI" terminal list --worktree "path:$WT" --json 2>/dev/null) ||
    keep "terminal list failed"
  printf "%s\n" "$panes" | jq -se "$PANES_FILTER" >/dev/null 2>&1 ||
    keep "terminal list incomplete or another terminal is active"
elif [ -n "$HANDLE" ]; then
  "$ORCA_CLI" terminal wait --terminal "$HANDLE" --for tui-idle --timeout-ms "$TIMEOUT_MS" >/dev/null 2>&1 ||
    keep "session not idle within ${TIMEOUT_MS}ms or the wait failed"
else
  sleep "$DELAY" || keep "invalid delay $DELAY"
fi
{ [ "$(git -C "$WT" symbolic-ref --quiet HEAD 2>/dev/null)" = "refs/heads/$BR" ] &&
  [ "$(git -C "$WT" rev-parse HEAD 2>/dev/null)" = "$TIP" ]; } || keep "branch or tip changed since scheduling"
now=$(git -C "$WT" status --ignored -s -uall 2>&1) && [ "$now" = "$(cat "$STATE/ignored")" ] ||
  keep "ignored files changed since scheduling"
newer=$(cd "$WT" && find . -path ./.git -prune -o -newer "$STATE/stamp" -print) || keep "file scan failed"
[ -z "$newer" ] || keep "files changed since scheduling: $(printf "%s" "$newer" | head -1)"
rm -rf "$STATE"
git -C "$MAIN" worktree remove "$WT" || { say "kept $WT: git worktree remove refused"; exit 1; }
git -C "$MAIN" branch -d "$BR" || { say "removed $WT; kept branch $BR: git branch -d refused"; exit 1; }
git -C "$MAIN" worktree prune
say "removed $WT and branch $BR"
'
cd "$main" || refuse "cannot enter $main"
export WT="$wt" BR="$branch" TIP="$tip" MAIN="$main" HANDLE="$handle" ORCA_CLI="$orca_cli" STATE="$state"
export WAIT_EXIT="$wait_exit"
export EXIT_FILTER='length == 1 and .[0].ok == true and (.[0].result.wait |
  .handle == $h and .condition == "exit" and .satisfied == true and .status == "exited")'
export PANES_FILTER='length == 1 and .[0].ok == true and .[0].result.truncated == false and
  (.[0].result.terminals | type == "array" and all(.[]; .verdict == "exited"))'
export DELAY="${WORKTREE_SELF_CLEANUP_DELAY:-5}" TIMEOUT_MS="${WORKTREE_SELF_CLEANUP_TIMEOUT_MS:-3600000}"
if command -v setsid >/dev/null 2>&1; then
  setsid nohup sh -c "$worker" >>"$log" 2>&1 </dev/null &
else
  nohup sh -c "$worker" >>"$log" 2>&1 </dev/null &
fi
if [ "$wait_exit" = 1 ]; then when="after this Codex terminal exits (Orca waits ${TIMEOUT_MS}ms, then keeps the tree on timeout)"
elif [ -n "$handle" ]; then when="once this session is idle (orca tui-idle)"; else when="in ${DELAY}s"; fi
echo "scheduled: $wt ($branch) cleanup $when; log: $log"
if [ "$wait_exit" = 1 ]; then
  echo "The worker waits in the background. Close this pane when finished. Quitting Codex alone may leave the shell open."
  echo "If the wait expires, check the log and review the retained worktree from the main checkout."
fi
echo "Run nothing else in $wt after this."
