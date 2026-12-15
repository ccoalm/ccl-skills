#!/usr/bin/env bash
# Schedule removal of the worktree this session works in, after the session goes idle.
#
# Usage: worktree-self-cleanup.sh [--ignored-reviewed] <worktree-path>
#
# All checks run now, in the foreground; only the deletion is left to a detached
# process, so the session's final report and last Stop hook still run inside an
# existing tree. Under Orca (ORCA_TERMINAL_HANDLE set) the process waits for
# `orca terminal wait --for tui-idle` (ORCA_CLI_COMMAND, else orca on PATH); on a
# timeout or error it keeps the tree.
# Elsewhere it sleeps WORKTREE_SELF_CLEANUP_DELAY seconds (default 5); a session
# that a Stop hook sends back to work for longer than that loses its directory.
# The process then rechecks branch, tip, cleanliness and that no file under the
# tree is newer than the scheduling time, runs
# `git worktree remove` (no --force) and `git branch -d` (not -D) from the main
# checkout, and appends every step to <git-common-dir>/worktree-self-cleanup.log.
#
# The caller has already confirmed integration (worktree-isolation
# references/merge-and-teardown.md, 收尾). This script only refuses what it can
# see: the main checkout, a detached HEAD, the default or a permanent branch
# (main, master, dev, develop, trunk), release branches,
# uncommitted or untracked files, files marked assume-unchanged or skip-worktree,
# a failed ignored scan, unreviewed ignored files
# (pass --ignored-reviewed after rescuing costly ones), and a tip that
# `git branch -d` would refuse.
# Output: the schedule line on stdout, refusals on stderr.
# Exit: 0 scheduled, 2 usage, 3 refused.
set -u

reviewed=0
if [ "${1:-}" = "--ignored-reviewed" ]; then reviewed=1; shift; fi
[ $# -eq 1 ] || { echo "usage: $0 [--ignored-reviewed] <worktree-path>" >&2; exit 2; }
refuse() { echo "refused: $*" >&2; exit 3; }

wt=$(cd "$1" 2>/dev/null && pwd -P) || refuse "no such directory: $1"
top=$(git -C "$wt" rev-parse --show-toplevel 2>/dev/null) || refuse "not a git worktree: $wt"
[ "$(cd "$top" && pwd -P)" = "$wt" ] || refuse "not the worktree root: $wt (root is $top)"
[ -z "$(git -C "$wt" rev-parse --show-superproject-working-tree 2>/dev/null)" ] || refuse "submodule"
gitdir=$(cd "$wt" && cd "$(git rev-parse --git-dir)" && pwd -P) || refuse "cannot resolve git dir"
common=$(cd "$wt" && cd "$(git rev-parse --git-common-dir)" && pwd -P) || refuse "cannot resolve common dir"
[ "$gitdir" != "$common" ] || refuse "this is the main checkout"
main=$(git -C "$wt" worktree list --porcelain | sed -n '1s/^worktree //p')
[ -n "$main" ] && [ -d "$main" ] || refuse "main checkout not found in the worktree list"

ref=$(git -C "$wt" symbolic-ref --quiet HEAD) || refuse "detached HEAD"
branch=${ref#refs/heads/}
default=$(git -C "$wt" symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null)
default=${default#origin/}
case "$branch" in main|master|dev|develop|trunk|"$default") refuse "default or permanent branch: $branch" ;; esac
case "$(printf '%s' "$branch" | tr '[:upper:]' '[:lower:]')" in *release*) refuse "release branch: $branch" ;; esac
tip=$(git -C "$wt" rev-parse HEAD) || refuse "cannot read HEAD"

hidden=$(git -C "$wt" ls-files -v | grep -E '^([a-z]|S) ') && refuse "files marked assume-unchanged or skip-worktree hide edits:
$hidden"
dirty=$(git -C "$wt" status --porcelain -uall) || refuse "git status failed"
[ -z "$dirty" ] || refuse "uncommitted or untracked files:
$dirty"
ignored=$(git -C "$wt" status --ignored -s -uall) || refuse "ignored scan failed (git status --ignored -s exited non-zero)"
if [ -n "$ignored" ] && [ "$reviewed" -eq 0 ]; then
  refuse "ignored files present; rescue costly ones, then rerun with --ignored-reviewed:
$ignored"
fi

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

log="$common/worktree-self-cleanup.log"
{ : >>"$log"; } 2>/dev/null || refuse "cannot write log $log"
stamp=$(mktemp "$common/worktree-self-cleanup.XXXXXX") || refuse "cannot create a timestamp in $common"
handle=${ORCA_TERMINAL_HANDLE:-}
orca_cli=
if [ -n "$handle" ]; then
  orca_cli=${ORCA_CLI_COMMAND:-$(command -v orca)}
  [ -n "$orca_cli" ] && [ -x "$orca_cli" ] || refuse "ORCA_TERMINAL_HANDLE is set but no Orca CLI is runnable (ORCA_CLI_COMMAND or orca on PATH)"
fi

# shellcheck disable=SC2016  # expanded by the detached shell
body='
say() { printf "%s %s\n" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }
say "scheduled $WT ($BR @ $TIP)"
if [ -n "$HANDLE" ]; then
  "$ORCA_CLI" terminal wait --terminal "$HANDLE" --for tui-idle --timeout-ms "$TIMEOUT_MS" >/dev/null 2>&1 ||
    { rm -f "$STAMP"; say "kept $WT: session not idle within ${TIMEOUT_MS}ms or the wait failed"; exit 1; }
else
  sleep "$DELAY" || { rm -f "$STAMP"; say "kept $WT: invalid delay $DELAY"; exit 1; }
fi
{ [ "$(git -C "$WT" symbolic-ref --quiet --short HEAD 2>/dev/null)" = "$BR" ] &&
  [ "$(git -C "$WT" rev-parse HEAD 2>/dev/null)" = "$TIP" ]; } ||
  { rm -f "$STAMP"; say "kept $WT: branch or tip changed since scheduling"; exit 1; }
status=$(git -C "$WT" status --porcelain -uall 2>&1) && [ -z "$status" ] ||
  { rm -f "$STAMP"; say "kept $WT: tree changed since scheduling"; exit 1; }
newer=$(find "$WT" -path "$WT/.git" -prune -o -newer "$STAMP" -print 2>&1 | head -1)
rm -f "$STAMP"
[ -z "$newer" ] || { say "kept $WT: files changed since scheduling, e.g. $newer"; exit 1; }
git -C "$MAIN" worktree remove "$WT" || { say "kept $WT: git worktree remove refused"; exit 1; }
git -C "$MAIN" branch -d "$BR" || { say "removed $WT; kept branch $BR: git branch -d refused"; exit 1; }
git -C "$MAIN" worktree prune
say "removed $WT and branch $BR"
'
cd "$main" || refuse "cannot enter $main"
export WT="$wt" BR="$branch" TIP="$tip" MAIN="$main" HANDLE="$handle" ORCA_CLI="$orca_cli" STAMP="$stamp"
export DELAY="${WORKTREE_SELF_CLEANUP_DELAY:-5}" TIMEOUT_MS="${WORKTREE_SELF_CLEANUP_TIMEOUT_MS:-3600000}"
if command -v setsid >/dev/null 2>&1; then
  setsid nohup sh -c "$body" >>"$log" 2>&1 </dev/null &
else
  nohup sh -c "$body" >>"$log" 2>&1 </dev/null &
fi
if [ -n "$handle" ]; then when="once this session is idle (orca tui-idle)"; else when="in ${DELAY}s"; fi
echo "scheduled: $wt ($branch) will be removed $when; log: $log"
echo "Run nothing else in $wt after this."
