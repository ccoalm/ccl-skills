#!/usr/bin/env bash
# Schedule removal of the worktree this session works in, after the host releases it.
#
# Usage: worktree-self-cleanup.sh [--ignored-reviewed] <worktree-path>
#
# Run it when the session is finished, merged or not; after a merge, right away
# under Orca. There the worker waits for the session's
# final reply with the printed receipt, then three more minutes in which the user
# can still write, closes that pane and asks Orca for safe removal.
# Without Orca refuse Codex cleanup. Other hosts retain the short delay
# (WORKTREE_SELF_CLEANUP_DELAY, default 5 seconds).
# The process then rechecks branch, tip, the ignored list and that
# no file under the tree is newer than a stamp taken before the scans.
# Outside Orca use git worktree remove and git branch -d from the main checkout.
# Both routes log to <git-common-dir>/worktree-self-cleanup.log.
#
# The caller has already confirmed that the session is finished and its work
# integrated or handed over (worktree-isolation
# references/merge-and-teardown.md, Cleanup). This script only refuses what it can
# see: the main checkout, a detached HEAD, the default branch (main, master or
# the one a remote's HEAD names; an unknown default is refused too),
# a locked worktree,
# uncommitted or untracked files, files marked assume-unchanged or skip-worktree,
# a failed ignored scan, unreviewed ignored files
# (pass --ignored-reviewed after rescuing costly ones), and a tip that is
# neither in origin's default branch nor deletable with `git branch -d`.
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
origin_default=
while IFS= read -r remote; do
  prefix="refs/remotes/$remote/"
  if default=$(git -C "$wt" symbolic-ref --quiet "${prefix}HEAD"); then
    case "$default" in
      "$prefix$branch") refuse "default branch: $branch" ;;
      "$prefix"?*) known=1; [ "$remote" != origin ] || origin_default=$default ;;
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

# A tip in origin's default branch is integrated, however old the main checkout is.
# Otherwise the rule of `git branch -d`: the upstream when one resolves, else the
# HEAD of the checkout that runs the delete.
merged_into=
default_name=${origin_default#refs/remotes/}
default_name=${default_name:-the default branch of origin}
if [ -n "$origin_default" ] && git -C "$wt" merge-base --is-ancestor "$tip" "$origin_default" 2>/dev/null; then
  merged_into=$origin_default
elif up=$(git -C "$wt" rev-parse --verify --quiet '@{upstream}' 2>/dev/null) && [ -n "$up" ]; then
  git -C "$wt" merge-base --is-ancestor "$tip" "$up" ||
    refuse "commits of $branch are missing from $default_name and from its upstream (fetch, then integrate or push them)"
else
  git -C "$main" merge-base --is-ancestor "$tip" HEAD ||
    refuse "commits of $branch are in neither $default_name nor the main checkout's HEAD (fetch, then integrate or push them)"
fi

handle=${ORCA_TERMINAL_HANDLE:-}
orca_cli=
if [ -n "$handle" ]; then
  orca_cli=${ORCA_CLI_COMMAND:-$(command -v orca)}
  [ -n "$orca_cli" ] && [ -x "$orca_cli" ] || refuse "ORCA_TERMINAL_HANDLE is set but no Orca CLI is runnable (ORCA_CLI_COMMAND or orca on PATH)"
  helper=$(cd "$(dirname "$0")" && pwd -P)/orca_cleanup.py
  export WT="$wt" BR="$branch" TIP="$tip" MAIN="$main" ORCA_CLI="$orca_cli" STATE="$state" GITDIR="$gitdir"
  python3 -I "$helper" || refuse "Orca cleanup not scheduled; inspect from the main checkout"
  exit 0
fi
[ -z "${ORCA_PANE_KEY:-}${ORCA_WORKTREE_ID:-}${CODEX_THREAD_ID:-}${CODEX_SESSION_ID:-}${CODEX_CI:-}${CODEX_SANDBOX:-}${CODEX_MANAGED_BY_NPM:-}" ] ||
  refuse "no originating terminal; inspect from the main checkout after exit"

# shellcheck disable=SC2016  # expanded by the detached shell
worker='
say() { printf "%s %s\n" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }
keep() { rm -rf "$STATE"; say "kept $WT: $*"; exit 1; }
say "scheduled $WT ($BR @ $TIP)"
sleep "$DELAY" || keep "invalid delay $DELAY"
{ [ "$(git -C "$WT" symbolic-ref --quiet HEAD 2>/dev/null)" = "refs/heads/$BR" ] &&
  [ "$(git -C "$WT" rev-parse HEAD 2>/dev/null)" = "$TIP" ]; } || keep "branch or tip changed since scheduling"
now=$(git -C "$WT" status --ignored -s -uall 2>&1) && [ "$now" = "$(cat "$STATE/ignored")" ] ||
  keep "ignored files changed since scheduling"
newer=$(cd "$WT" && find . -path ./.git -prune -o -newer "$STATE/stamp" -print) || keep "file scan failed"
[ -z "$newer" ] || keep "files changed since scheduling: $(printf "%s" "$newer" | head -1)"
[ -z "$MERGED_INTO" ] || git -C "$MAIN" merge-base --is-ancestor "$TIP" "$MERGED_INTO" ||
  keep "$MERGED_INTO no longer contains the tip"
rm -rf "$STATE"
git -C "$MAIN" worktree remove "$WT" || { say "kept $WT: git worktree remove refused"; exit 1; }
# git branch -d compares with the upstream, else with a main checkout that may be behind.
if [ -n "$MERGED_INTO" ]; then
  remote=$(git -C "$MAIN" config "branch.$BR.remote") || remote=
  merge=$(git -C "$MAIN" config "branch.$BR.merge") || merge=
  git -C "$MAIN" branch -q --set-upstream-to="$MERGED_INTO" "$BR"
fi
git -C "$MAIN" branch -d "$BR" || {
  if [ -n "$MERGED_INTO" ]; then  # the branch stays, so it gets its own upstream back
    git -C "$MAIN" branch -q --unset-upstream "$BR"
    [ -z "$remote" ] || git -C "$MAIN" config "branch.$BR.remote" "$remote"
    [ -z "$merge" ] || git -C "$MAIN" config "branch.$BR.merge" "$merge"
  fi
  say "removed $WT; kept branch $BR: git branch -d refused"; exit 1; }
git -C "$MAIN" worktree prune
say "removed $WT and branch $BR"
'
cd "$main" || refuse "cannot enter $main"
export WT="$wt" BR="$branch" TIP="$tip" MAIN="$main" STATE="$state" MERGED_INTO="$merged_into"
export DELAY="${WORKTREE_SELF_CLEANUP_DELAY:-5}"
if command -v setsid >/dev/null 2>&1; then
  setsid nohup sh -c "$worker" >>"$log" 2>&1 </dev/null &
else
  nohup sh -c "$worker" >>"$log" 2>&1 </dev/null &
fi
echo "scheduled: $wt ($branch) cleanup in ${DELAY}s; log: $log"
echo "Run nothing else in $wt after this."
