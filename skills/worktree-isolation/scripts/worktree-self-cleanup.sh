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
# A clone may name its remote anything, so every remote HEAD counts. A fork added
# beside origin may have none; origin, or the only remotes there are, may not.
defaults=$(git -C "$wt" for-each-ref --format='%(refname) %(symref)' refs/remotes | awk '
  $1 ~ /\/HEAD$/ { sub(/HEAD$/, "", $1); if (index($2, $1) == 1) print substr($2, length($1) + 1) }') \
  || refuse "cannot read remote HEADs"
remotes=$(git -C "$wt" remote) || refuse "cannot list remotes"
for default in $defaults; do
  [ "$default" != "$branch" ] || refuse "default branch: $branch"
done
{ [ -n "$defaults" ] || [ -z "$remotes" ]; } &&
  { git -C "$wt" symbolic-ref --quiet refs/remotes/origin/HEAD >/dev/null ||
    ! git -C "$wt" config --get remote.origin.url >/dev/null; } \
  || refuse "default branch unknown; run git remote set-head <remote> -a, then retry"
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

# shellcheck disable=SC2016  # expanded by the detached shell
worker='
say() { printf "%s %s\n" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }
keep() { rm -rf "$STATE"; say "kept $WT: $*"; exit 1; }
say "scheduled $WT ($BR @ $TIP)"
if [ -n "$HANDLE" ]; then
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
export DELAY="${WORKTREE_SELF_CLEANUP_DELAY:-5}" TIMEOUT_MS="${WORKTREE_SELF_CLEANUP_TIMEOUT_MS:-3600000}"
if command -v setsid >/dev/null 2>&1; then
  setsid nohup sh -c "$worker" >>"$log" 2>&1 </dev/null &
else
  nohup sh -c "$worker" >>"$log" 2>&1 </dev/null &
fi
if [ -n "$handle" ]; then when="once this session is idle (orca tui-idle)"; else when="in ${DELAY}s"; fi
echo "scheduled: $wt ($branch) will be removed $when; log: $log"
echo "Run nothing else in $wt after this."
