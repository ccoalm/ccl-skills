#!/usr/bin/env bash
# Deterministic behavior suite for hooks/guard-merge-authorization.sh.
# Self-contained: builds a throwaway repo (default-branch checkout `main` +
# a linked feature worktree) under mktemp, feeds constructed PreToolUse JSON
# to the guard, and asserts the deny set denies and the allow set passes.
# Registered in the Makefile `test` target; requires jq + git (the guard's
# own dependencies — when they are missing the guard degrades to allow, so
# this suite requires them and fails loudly instead of false-greening).
set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
GUARD="${GUARD:-$SCRIPT_DIR/guard-merge-authorization.sh}"
[ -f "$GUARD" ] || { echo "FAIL: guard not found: $GUARD" >&2; exit 1; }
command -v jq >/dev/null 2>&1 || { echo "FAIL: jq required for this suite" >&2; exit 1; }
command -v git >/dev/null 2>&1 || { echo "FAIL: git required for this suite" >&2; exit 1; }

tmp="$(mktemp -d "${TMPDIR:-/tmp}/guard-merge-authz-test.XXXXXX")" || exit 1
trap 'rm -rf "$tmp"' EXIT

git -C "$tmp" init -qb main repo-main
GITC=(git -C "$tmp/repo-main" -c user.email=test@example.invalid -c user.name=test)
"${GITC[@]}" commit -q --allow-empty -m init
"${GITC[@]}" branch -q feature
"${GITC[@]}" worktree add -q "$tmp/wt-feature" feature

MAIN_CWD="$tmp/repo-main"
FEAT_CWD="$tmp/wt-feature"

# Second repo whose default branch is NOT main/master: trunk, with
# origin/HEAD resolvable (exercises the detected-default path, not the
# hardcoded main|master fallback).
git -C "$tmp" init -qb trunk repo-trunk
GITT=(git -C "$tmp/repo-trunk" -c user.email=test@example.invalid -c user.name=test)
"${GITT[@]}" commit -q --allow-empty -m init
"${GITT[@]}" branch -q feature
"${GITT[@]}" remote add origin "$tmp/repo-trunk"   # any URL; never contacted
trunk_sha=$("${GITT[@]}" rev-parse trunk)
"${GITT[@]}" update-ref refs/remotes/origin/trunk "$trunk_sha"
"${GITT[@]}" symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/trunk
"${GITT[@]}" worktree add -q "$tmp/wt-trunk-feature" feature
TRUNK_CWD="$tmp/repo-trunk"
TRUNK_FEAT_CWD="$tmp/wt-trunk-feature"

# Third repo: origin remote EXISTS but origin/HEAD and init.defaultBranch are
# both unresolvable → the gate narrows to main|master and must WARN visibly.
git -C "$tmp" init -qb trunk repo-nohead
GITN=(git -C "$tmp/repo-nohead" -c user.email=test@example.invalid -c user.name=test)
"${GITN[@]}" commit -q --allow-empty -m init
"${GITN[@]}" remote add origin "$tmp/repo-nohead"
"${GITN[@]}" branch -q feature
"${GITN[@]}" worktree add -q "$tmp/wt-nohead-feature" feature
NOHEAD_FEAT_CWD="$tmp/wt-nohead-feature"

# Fourth repo: non-simple push.default configs that make a refspec-less
# push advance the default branch even from a feature branch.
git -C "$tmp" init -qb main repo-pd
GITP=(git -C "$tmp/repo-pd" -c user.email=test@example.invalid -c user.name=test)
"${GITP[@]}" commit -q --allow-empty -m init
"${GITP[@]}" branch -q feature
"${GITP[@]}" branch -q feature2
"${GITP[@]}" worktree add -q "$tmp/wt-pd-feature" feature
"${GITP[@]}" worktree add -q "$tmp/wt-pd-feature2" feature2
"${GITP[@]}" config branch.feature.merge refs/heads/main   # misconfigured upstream
"${GITP[@]}" config branch.feature2.merge refs/heads/feature2
PD_FEAT_CWD="$tmp/wt-pd-feature"
PD_FEAT2_CWD="$tmp/wt-pd-feature2"

pass=0; fail=0

# Run a copied hook through a relative alias and a linked parent directory.
runtime="$tmp/runtime with spaces"; caller="$tmp/caller"
mkdir "$runtime" "$caller"
entry=guard-merge-authorization.sh
parts=(merge-guard-scan.sh merge-guard-grant.py)
cp "$GUARD" "$runtime/$entry"
for part in "${parts[@]}"; do
  [ ! -f "$(dirname "$GUARD")/$part" ] || cp "$(dirname "$GUARD")/$part" "$runtime/$part"
  printf 'echo unexpected-module >&2\n' >"$caller/$part"
done
ln -s "$runtime" "$tmp/linked-runtime"
ln -s "../linked-runtime/$entry" "$caller/guard"
payload=$(jq -nc --arg cwd "$caller" '{cwd:$cwd,tool_input:{command:"gh pr merge 11 --merge"}}')
runtime_probe() {
  runtime_rc=0
  (cd "$caller" && TMPDIR="$tmp" CDPATH="$tmp" bash "${1:-./guard}" <<<"$payload") \
    >"$tmp/runtime.out" 2>"$tmp/runtime.err" || runtime_rc=$?
}
mkdir -p "$tmp/physical/inner" "$tmp/installed"
ln -s "$runtime" "$tmp/physical/installed"
ln -s "$tmp/physical/inner" "$tmp/linked-inner"
ln -s "../installed/$entry" "$tmp/physical/inner/guard"
for alias in ./guard "$tmp/linked-inner/guard"; do
  runtime_probe "$alias"
  if [ "$runtime_rc" -eq 0 ] && [ ! -s "$tmp/runtime.err" ] \
      && jq -e '.hookSpecificOutput.permissionDecision == "deny"' "$tmp/runtime.out" >/dev/null; then
    pass=$((pass+1))
  else
    fail=$((fail+1)); echo "FAIL linked entrypoint ${alias##*/} must use its physical runtime directory (got $runtime_rc)" >&2
  fi
done
for part in "${parts[@]}"; do
  [ ! -f "$runtime/$part" ] || mv "$runtime/$part" "$tmp/runtime-backup"
  for fault in missing linked empty syntax; do
    # A broken grant program is reported by the decision it fails to give (below).
    [ "$fault:$part" != syntax:merge-guard-grant.py ] || continue
    case "$fault" in
      linked) ln -s "$caller/$part" "$runtime/$part" ;;
      empty) : >"$runtime/$part" ;;
      syntax) printf '(\n' >"$runtime/$part" ;;
    esac
    runtime_probe
    if [ "$runtime_rc" -eq 2 ] && [ ! -s "$tmp/runtime.out" ] \
        && grep -Fq "$part" "$tmp/runtime.err" && ! grep -Fq unexpected-module "$tmp/runtime.err"; then
      pass=$((pass+1))
    else
      fail=$((fail+1)); echo "FAIL $fault runtime module $part: expected exit 2 and no decision (got $runtime_rc)" >&2
    fi
    rm -f "$runtime/$part"
  done
  [ ! -f "$tmp/runtime-backup" ] || mv "$tmp/runtime-backup" "$runtime/$part"
done

# A missing module must not change the pre-existing missing-jq warning.
mkdir "$tmp/no-jq"
ln -s "$(command -v cat)" "$tmp/no-jq/cat"
rm -f "$runtime/${parts[0]}"
runtime_rc=0
bash_bin=$(command -v bash)
PATH="$tmp/no-jq" "$bash_bin" "$runtime/$entry" <<<"$payload" \
  >"$tmp/runtime.out" 2>"$tmp/runtime.err" || runtime_rc=$?
if [ "$runtime_rc" -eq 0 ] && [ ! -s "$tmp/runtime.err" ] \
    && jq -e '.systemMessage | contains("jq not found")' "$tmp/runtime.out" >/dev/null; then
  pass=$((pass+1))
else
  fail=$((fail+1)); echo "FAIL missing jq warning must take precedence over missing module" >&2
fi

probe() { # probe <expect deny|allow> <cwd> <command>
  local expect="$1" cwd="$2" cmd="$3" out got
  out=$(jq -nc --arg c "$cmd" --arg w "$cwd" '{tool_input:{command:$c},cwd:$w}' | bash "$GUARD")
  got="allow"
  printf '%s' "$out" | grep -q '"permissionDecision":"deny"' && got="deny"
  if [ "$got" = "$expect" ]; then
    pass=$((pass+1))
  else
    fail=$((fail+1)); printf 'FAIL  [want=%s got=%s @%s]  %s\n' "$expect" "$got" "$(basename "$cwd")" "$cmd" >&2
  fi
}

# --- DENY set: merge-executing / default-branch-advancing commands ---
probe deny "$FEAT_CWD" 'glab mr merge 123 --yes'
probe deny "$FEAT_CWD" 'glab mr merge 123 --squash --remove-source-branch'
probe deny "$FEAT_CWD" 'gh pr merge 45 --merge'
probe deny "$FEAT_CWD" 'gh pr merge https://github.com/o/r/pull/45 --squash'
probe deny "$FEAT_CWD" 'glab api --method PUT "projects/:id/merge_requests/123/merge" -f sha=abc'
probe deny "$FEAT_CWD" 'git push origin main'
probe deny "$FEAT_CWD" 'git push -u origin main'
probe deny "$FEAT_CWD" 'git push --force origin main'
probe deny "$FEAT_CWD" 'git push origin HEAD:main'
probe deny "$FEAT_CWD" 'git push origin feature:main'
probe deny "$FEAT_CWD" 'git push origin HEAD:refs/heads/main'
probe deny "$FEAT_CWD" 'git push origin refs/heads/main'
probe deny "$FEAT_CWD" 'git push origin +main'
probe deny "$FEAT_CWD" 'git push origin +HEAD:main'
probe deny "$FEAT_CWD" 'git push origin master'
probe deny "$MAIN_CWD" 'git push'
probe deny "$MAIN_CWD" 'git push origin HEAD'
probe deny "$MAIN_CWD" 'git merge feature'
probe deny "$MAIN_CWD" 'git merge --no-ff feature'
probe deny "$MAIN_CWD" 'git pull origin feature'
probe deny "$MAIN_CWD" 'git pull . feature'
probe deny "$MAIN_CWD" 'git pull --rebase origin feature'
probe deny "$FEAT_CWD" 'git commit -m "done" && git push origin main'
probe deny "$FEAT_CWD" 'cd somewhere; glab mr merge 7'
probe deny "$FEAT_CWD" 'env FOO=1 glab mr merge 9'
probe deny "$FEAT_CWD" 'timeout 30 glab mr merge 9'
probe deny "$FEAT_CWD" 'timeout -k 5 30 git push origin main'
probe deny "$FEAT_CWD" 'nice -n 10 gh pr merge 45 --merge'
probe deny "$FEAT_CWD" 'sudo -u deployer git push origin main'
probe deny "$FEAT_CWD" 'env -u PAGER FOO=1 glab mr merge 9'
probe deny "$FEAT_CWD" 'git push --all origin'
probe deny "$FEAT_CWD" 'git push --mirror origin'
probe deny "$FEAT_CWD" 'git push origin --all'

# --- detected-default path (default branch = trunk via origin/HEAD) ---
probe deny "$TRUNK_FEAT_CWD" 'git push origin trunk'
probe deny "$TRUNK_FEAT_CWD" 'git push origin HEAD:trunk'
probe deny "$TRUNK_FEAT_CWD" 'git push origin refs/heads/trunk'
probe deny "$TRUNK_CWD" 'git merge feature'
probe deny "$TRUNK_CWD" 'git push'
probe allow "$TRUNK_CWD" 'git merge --ff-only origin/trunk'
probe allow "$TRUNK_FEAT_CWD" 'git merge origin/trunk'
probe allow "$TRUNK_FEAT_CWD" 'git push origin feature'
# resolved default = trunk → a NON-default branch literally named main is
# ordinary delivery there, not the protected branch (no main|master union).
probe allow "$TRUNK_FEAT_CWD" 'git push origin main'

# --- global flags before subcommand / quoted single-word branch ---
probe deny "$FEAT_CWD" 'gh -R owner/repo pr merge 45 --squash'
probe deny "$FEAT_CWD" 'gh --repo owner/repo pr merge 45 --merge'
probe deny "$FEAT_CWD" 'glab --host gitlab.example.invalid mr merge 7'
probe deny "$FEAT_CWD" 'git push origin "main"'
probe deny "$FEAT_CWD" "git push origin 'main'"
probe deny "$FEAT_CWD" 'git push origin HEAD:"main"'
probe allow "$FEAT_CWD" 'gh -R owner/repo pr view 45'

# --- API merge spellings (both platforms) vs. legit API use ---
probe deny "$FEAT_CWD" 'gh api repos/owner/repo/pulls/123/merge --method PUT'
probe deny "$FEAT_CWD" 'gh api "repos/owner/repo/pulls/123/merge" -X PUT'
probe allow "$FEAT_CWD" 'gh api repos/owner/repo/pulls/123/comments'
probe allow "$FEAT_CWD" 'glab api "projects/:id/merge_requests/123/notes" -f body="see merge_requests/9/merge"'
probe allow "$FEAT_CWD" 'glab api projects/:id/merge_requests/9/notes -f note=see-merge_requests/9/merge'

# --- Raw HTTP merge REST calls share the platform authorization gate ---
probe deny "$FEAT_CWD" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe deny "$FEAT_CWD" 'wget --method=PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe deny "$FEAT_CWD" 'curl --request PUT https://git.example.invalid/api/v3/repos/o/r/pulls/42/merge'
probe deny "$FEAT_CWD" 'curl -XPUT http://git.example.invalid/api/v4/projects/group%2Frepo/merge_requests/546/merge?sha=abc#result'
probe deny "$FEAT_CWD" 'curl --request=PUT HTTPS://GIT.EXAMPLE.INVALID/repos/o/r/pulls/42/merge/'
probe deny "$FEAT_CWD" 'curl -X PUT "https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge?sha=abc&should_remove_source_branch=true"'
probe deny "$FEAT_CWD" "curl --request PUT 'https://git.example.invalid/repos/o/r/pulls/42/merge?mode=fast&confirm=1'"
probe deny "$FEAT_CWD" 'curl -T payload.bin https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe deny "$FEAT_CWD" 'curl --upload-file payload.bin https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe deny "$FEAT_CWD" 'curl --upload-file=payload.bin https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe deny "$FEAT_CWD" 'wget --method PUT https://git.example.invalid/repos/o/r/pulls/42/merge'
probe deny "$FEAT_CWD" 'wget --method PUT -H https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe deny "$FEAT_CWD" 'wget --method PUT -d https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe deny "$FEAT_CWD" 'wget --method PUT -x https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'

# Method, endpoint, and operand negative controls.
probe allow "$FEAT_CWD" 'curl https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'curl --request POST https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'curl --data x=1 https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'curl -X POST -T payload.bin https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'curl -T payload.bin -X POST https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/notes'
probe allow "$FEAT_CWD" 'curl -X PUT https://git.example.invalid/prefix/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/Merge_requests/546/merge'
probe allow "$FEAT_CWD" 'curl -X PUT https://git.example.invalid/api/v4/projects//merge_requests/546/merge'
probe allow "$FEAT_CWD" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/0/merge'
probe allow "$FEAT_CWD" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/%6derge'
probe allow "$FEAT_CWD" 'curl -X PUT https://:443/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'curl -X PUT https://git.example.invalid/ordinary -H https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'curl -X PUT https://git.example.invalid/ordinary -H "https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge?x=1&y=2"'
probe allow "$FEAT_CWD" 'curl -X PUT https://git.example.invalid/ordinary --data https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'curl -X PUT https://git.example.invalid/ordinary -o https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'curl -X PUT --referer https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge https://git.example.invalid/ordinary'
probe allow "$FEAT_CWD" 'curl -X PUT --doh-url https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge https://git.example.invalid/ordinary'
probe allow "$FEAT_CWD" 'curl -X PUT --proxy https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge https://git.example.invalid/ordinary'
probe allow "$FEAT_CWD" 'curl -X PUT --user-agent https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge https://git.example.invalid/ordinary'
probe allow "$FEAT_CWD" 'wget --method PUT https://git.example.invalid/ordinary --header https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'wget --method PUT https://git.example.invalid/ordinary --body-data https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'wget --method PUT https://git.example.invalid/ordinary -O https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'curl --method PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'wget -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'wget -T 30 https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" 'echo curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe allow "$FEAT_CWD" "printf '%s' 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'"
probe allow "$FEAT_CWD" 'true # curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'

# Existing segment normalization, wrappers, and redirection handling apply to
# raw HTTP clients without creating a parallel tokenizer.
probe deny "$FEAT_CWD" 'env FOO=1 curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe deny "$FEAT_CWD" 'timeout 30 wget --method=PUT https://git.example.invalid/repos/o/r/pulls/42/merge'
probe deny "$FEAT_CWD" '/usr/bin/curl --request PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe deny "$FEAT_CWD" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge 2>/dev/null | jq .'
probe deny "$FEAT_CWD" 'echo before && curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge && echo after'

# Multiple URL operands share one transfer method; repeated curl request options
# use the last value, while ambiguous transfer boundaries still deny.
probe deny "$FEAT_CWD" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge https://git.example.invalid/ordinary'
probe deny "$FEAT_CWD" 'curl -X PUT --url https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe deny "$FEAT_CWD" 'curl -X PUT --url=https://git.example.invalid/repos/o/r/pulls/42/merge'
probe allow "$FEAT_CWD" 'curl -X PUT -X POST https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe deny "$FEAT_CWD" 'curl -X POST --request PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
probe deny "$FEAT_CWD" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge --next https://git.example.invalid/ordinary'

# Deliberate-circumvention boundaries stay visible and allowed; the detector
# handles routine direct argv spellings, not a shell interpreter or curl config.
# shellcheck disable=SC2016 # literal $U is the behavior under test
probe allow "$FEAT_CWD" 'U=https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge; curl -X PUT "$U"'
probe allow "$FEAT_CWD" 'curl --config merge-request.conf'
probe allow "$FEAT_CWD" 'wget --config=merge-request.conf'
probe allow "$FEAT_CWD" "eval 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'"
probe allow "$FEAT_CWD" "bash -c 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'"
probe allow "$FEAT_CWD" "printf '%s' https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge | xargs curl -X PUT"

# --- git -C redirection: the acted-on repo decides, not the hook cwd ---
probe deny "$FEAT_CWD" "git -C $MAIN_CWD merge feature"
probe deny "$FEAT_CWD" "git -C $MAIN_CWD push"
probe allow "$MAIN_CWD" "git -C $FEAT_CWD push"
probe allow "$MAIN_CWD" "git -C $FEAT_CWD merge origin/main"

# --- path-prefixed / backslash-escaped command words ---
probe deny "$FEAT_CWD" '/usr/bin/git push origin main'
probe deny "$FEAT_CWD" '\git push origin main'
probe deny "$FEAT_CWD" '/opt/homebrew/bin/glab mr merge 3'
probe allow "$FEAT_CWD" '/usr/bin/git push origin feature'

# --- GraphQL merge mutations via api subcommand ---
probe deny "$FEAT_CWD" "gh api graphql -f query='mutation { mergePullRequest(input: {pullRequestId: \"x\"}) { pullRequest { merged } } }'"
probe deny "$FEAT_CWD" "gh api graphql -f query='mutation { enablePullRequestAutoMerge(input: {pullRequestId: \"x\"}) { pullRequest { id } } }'"
probe deny "$FEAT_CWD" "glab api graphql -f query='mutation { mergeRequestAccept(input: {projectPath: \"a/b\", iid: \"1\"}) { mergeRequest { mergedAt } } }'"
probe allow "$FEAT_CWD" "gh api graphql -f query='query { repository(owner: \"o\", name: \"r\") { pullRequest(number: 1) { title } } }'"
probe allow "$FEAT_CWD" "git commit -m 'add mergePullRequest helper' && gh api graphql -f query='query { viewer { login } }'"

# --- no-origin local repo: narrow fallback (dev/trunk are pushable) ---
probe allow "$FEAT_CWD" 'git push origin develop'
probe allow "$FEAT_CWD" 'git push origin trunk'

# --- cd / checkout / switch tracked across segments ---
probe deny "$FEAT_CWD" "cd $MAIN_CWD && git push"
probe deny "$FEAT_CWD" "cd ../repo-main && git merge feature"
probe deny "$FEAT_CWD" 'git checkout main && git merge feature'
probe deny "$FEAT_CWD" 'git switch main && git push origin HEAD'
probe deny "$MAIN_CWD" 'git checkout -b hotfix main && git checkout main && git merge hotfix'
probe allow "$MAIN_CWD" "cd $FEAT_CWD && git push"
probe allow "$MAIN_CWD" 'git checkout feature && git push origin HEAD'
probe allow "$FEAT_CWD" 'git checkout -b new-feature && git push -u origin new-feature'
probe allow "$FEAT_CWD" 'git checkout -- README.md && git push origin feature'
probe deny "$FEAT_CWD" "pushd $MAIN_CWD && git push"
probe deny "$MAIN_CWD" "pushd $FEAT_CWD && popd && git push"
probe allow "$MAIN_CWD" "pushd $FEAT_CWD && git push"
probe deny "$MAIN_CWD" "cd $FEAT_CWD && cd - && git push"
probe allow "$FEAT_CWD" "cd $MAIN_CWD && cd - && git push"

# --- non-simple push.default: refspec-less push from a feature branch ---
git -C "$PD_FEAT_CWD" config push.default matching
probe deny "$PD_FEAT_CWD" 'git push'
probe allow "$PD_FEAT_CWD" 'git push origin feature'
git -C "$PD_FEAT_CWD" config push.default upstream
probe deny "$PD_FEAT_CWD" 'git push'          # upstream -> refs/heads/main
probe allow "$PD_FEAT2_CWD" 'git push'        # upstream -> its own branch
git -C "$PD_FEAT_CWD" config push.default simple
probe allow "$PD_FEAT_CWD" 'git push'

# --- ALLOW set: routine delivery actions that must not false-positive ---
probe allow "$FEAT_CWD" 'git push origin fix/merge-authorization-gate'
probe allow "$FEAT_CWD" 'git push -u origin feature'
probe allow "$FEAT_CWD" 'git push'
probe allow "$FEAT_CWD" 'git push origin HEAD'
probe allow "$FEAT_CWD" 'git merge origin/main'
probe allow "$FEAT_CWD" 'git merge main'
probe allow "$FEAT_CWD" 'git rebase origin/main'
probe allow "$MAIN_CWD" 'git merge --ff-only origin/main'
probe allow "$MAIN_CWD" 'git pull'
probe allow "$MAIN_CWD" 'git pull origin main'
probe allow "$MAIN_CWD" 'git pull --ff-only origin main'
probe allow "$FEAT_CWD" 'git pull origin main'
probe allow "$MAIN_CWD" 'git status && git log --oneline -5'

# --- redirection tokens: the arg walk must not miscount a redirection ---
# The real defect: 'git pull --ff-only origin main 2>&1 | tail -1' denied,
# because the '&' segment split left '2>' as a bogus third refspec arg.
# allow (fixed): routine stderr/stdout plumbing around the designed sync forms
probe allow "$MAIN_CWD" 'git pull --ff-only origin main 2>&1 | tail -1'
probe allow "$MAIN_CWD" 'git pull origin main 2>/dev/null'
probe allow "$MAIN_CWD" 'git pull --ff-only origin main >/tmp/pull.log 2>&1'
probe allow "$MAIN_CWD" 'git merge --ff-only origin/main 2>&1'
probe allow "$TRUNK_CWD" 'git pull --ff-only origin trunk 2>&1'
probe allow "$FEAT_CWD" 'git pull origin feature 2>&1'
probe allow "$MAIN_CWD" 'git pull --ff-only origin main >|/tmp/log'
probe allow "$FEAT_CWD" 'git push origin feature 2>&1'
# '>|' clobber contains a '|' that the segment split would tear; normalized to
# '>' first, so the sync flags are not stranded and a real advancement is not lost
probe allow "$MAIN_CWD" 'git merge>|/tmp/gx --ff-only origin/main'
probe allow "$MAIN_CWD" 'git merge --ff-only origin/main >|/tmp/gx'
probe deny  "$FEAT_CWD" 'git push origin main >|/tmp/gx'
probe deny  "$FEAT_CWD" 'git push origin main>|/tmp/gx'
# deny preserved: redirection plumbing never launders a real advancement
probe deny "$MAIN_CWD" 'git pull origin feature 2>&1'
probe deny "$MAIN_CWD" 'git pull --rebase origin feature 2>/dev/null'
probe deny "$MAIN_CWD" 'git merge feature 2>&1'
probe deny "$FEAT_CWD" 'git push origin main 2>&1 | tail -1'
probe deny "$FEAT_CWD" 'glab mr merge 123 --yes 2>&1'
# deny preserved: an OPERATOR-led redirection PREFIX (no fd digit) still exposes
# the command word — such tokens are unambiguous redirections, dropped anywhere
probe deny "$MAIN_CWD" '>/tmp/log git push origin main'
probe deny "$FEAT_CWD" '>/tmp/log git push origin main'
probe deny "$MAIN_CWD" '>>/tmp/log git merge feature'
# deny preserved: a QUOTED branch name that merely looks like a redirection
# is an argument, not shell plumbing — masking keeps it as a counted arg
probe deny "$MAIN_CWD" "git pull origin '2>evil'"
probe deny "$MAIN_CWD" 'git merge "2>evil"'
# deny preserved: an escaped/attached redirection keeps 'main' a visible arg,
# so a real advancement is not laundered
probe deny "$MAIN_CWD" 'git push origin feature\> main'
probe deny "$FEAT_CWD" 'git push origin main >/tmp/foo\ bar'
probe deny "$MAIN_CWD" 'git merge feature>/tmp/log'
# deny (fixed): a redirection glued directly onto the default refspec must keep
# 'main'/'HEAD:main' visible — 'main>/log' splits to 'main', not a phantom
# non-default refspec. This also un-false-denies the attached SYNC form.
probe deny "$FEAT_CWD" 'git push origin main>/tmp/log'
probe deny "$FEAT_CWD" 'git push origin main>>/tmp/log'
probe deny "$FEAT_CWD" 'git push origin HEAD:main>/tmp/log'
probe allow "$MAIN_CWD" 'git pull --ff-only origin main>/tmp/log'
# no under-block regression: a quoted single/multi-digit wrapper operand is NOT
# an fd — a digit-led redirect before the tool word is kept so the wrapper walk
# still consumes the duration and reaches git
probe deny "$FEAT_CWD" "timeout '5'>/dev/null git push origin main"
probe deny "$FEAT_CWD" "timeout '30'>/dev/null git push origin main"
probe deny "$FEAT_CWD" "nice -n '5'>/dev/null git push origin main"
probe deny "$FEAT_CWD" 'timeout 5 git push origin main'
# allow preserved: digit-led fd plumbing AFTER the tool word is still stripped,
# incl. multi-digit fds
probe allow "$MAIN_CWD" 'git pull origin main 2>/dev/null'
probe allow "$MAIN_CWD" 'git pull --ff-only origin main 10>/tmp/log'
# deny preserved: an INPUT redirect (`<in`) never launders a real advancement —
# ground-truth: bash still runs `git push origin main`, stdin is unrelated
probe deny "$FEAT_CWD" 'git push origin main <in'
probe deny "$FEAT_CWD" 'git push origin main <in 2>&1'
# no false-deny: a digit-suffixed branch is NOT an fd; the redirect attaches
# to 'main2'/'release10' (not the default branch), so the push is allowed
probe allow "$FEAT_CWD" 'git push origin main2>/tmp/log'
probe allow "$FEAT_CWD" 'git push origin main2>/dev/null'
probe allow "$FEAT_CWD" 'git push origin release10>/tmp/log'
probe allow "$FEAT_CWD" 'git push origin feature>/tmp/log'
# KNOWN best-effort gaps (documented; footgun reminder, not an adversarial
# boundary — see the guard header). Pinned so a future change that DOES start
# catching them is a visible, intentional upgrade rather than a surprise.
probe allow "$FEAT_CWD" '2>&1 git push origin main'         # fd-dup before refspec (&-split)
probe allow "$FEAT_CWD" 'git push 2>&1 origin main'         # fd-dup before refspec (&-split)
probe allow "$FEAT_CWD" 'git push 1>&2 origin main'         # fd-dup before refspec (&-split)
probe allow "$FEAT_CWD" '2>/dev/null git merge feature'     # digit-led prefix
probe allow "$FEAT_CWD" '10>/tmp/log git push origin main'  # multi-digit fd prefix
probe allow "$MAIN_CWD" '>/tmp/foo\ bar git push origin main' # escaped-space prefix
# and the counterpart that IS caught: fd-dup AFTER the complete refspec
probe deny  "$FEAT_CWD" 'git push origin main 2>&1'         # refspec intact before &-split
probe allow "$FEAT_CWD" 'glab mr create --title "x" --description "y"'
probe allow "$FEAT_CWD" 'glab mr view 123'
probe allow "$FEAT_CWD" 'glab api "projects/:id/merge_requests/123/notes" -f body=hi'
probe allow "$FEAT_CWD" 'gh pr create --fill'
probe allow "$FEAT_CWD" 'gh pr view 45'
probe allow "$FEAT_CWD" 'git commit -m "revert glab mr merge guard"'
probe allow "$FEAT_CWD" 'echo "git push origin main"'
probe allow "$FEAT_CWD" 'git push origin --delete old-feature'
probe allow "$FEAT_CWD" 'git push origin main-backup'
probe allow "$FEAT_CWD" 'git fetch origin main'

# --- unresolvable default branch: allow stands, but degrade must be VISIBLE ---
out=$(jq -nc --arg c 'git push origin release-x' --arg w "$NOHEAD_FEAT_CWD" '{tool_input:{command:$c},cwd:$w}' | bash "$GUARD")
if printf '%s' "$out" | grep -q '"permissionDecision":"deny"'; then
  fail=$((fail+1)); echo "FAIL  nohead: push release-x unexpectedly denied (documented narrowing should allow)" >&2
elif printf '%s' "$out" | grep -q 'merge-authorization guard'; then
  pass=$((pass+1))
else
  fail=$((fail+1)); echo "FAIL  nohead: expected visible degrade warning, got: $out" >&2
fi
# fallback union gates the COMMON default names when unresolved
probe deny "$NOHEAD_FEAT_CWD" 'git push origin main'
probe deny "$NOHEAD_FEAT_CWD" 'git push origin trunk'
probe deny "$NOHEAD_FEAT_CWD" 'git push origin develop'
probe deny "$NOHEAD_FEAT_CWD" 'git push origin dev'
# non-push/merge commands must stay quiet (no warning noise)
out=$(jq -nc --arg c 'git status' --arg w "$NOHEAD_FEAT_CWD" '{tool_input:{command:$c},cwd:$w}' | bash "$GUARD")
if [ -z "$out" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL  nohead: git status should be silent, got: $out" >&2; fi

# --- DECLARED OUT-OF-SCOPE (documentation probes, not coverage claims) ---
# The guard does not evaluate shell expansion/substitution or heredoc
# bodies (see the guard header). These probes PIN the current allow
# behavior so a future refactor that starts denying them (over-block) or a
# doc change that silently promises coverage gets a failing, reviewable
# signal here. The prose layer (bootstrap + worktree-isolation) is the
# covering control for these spellings.
probe allow "$FEAT_CWD" 'D=main; git push origin $D'
probe allow "$FEAT_CWD" 'git push origin $(get-target-branch)'

# --- Merge classification without a grant -----------------------------------
# What a registered grant releases is pinned in test_merge_guard_grant.py. These
# probes pin which commands count as a platform merge at all.
probe deny "$FEAT_CWD" 'glab mr accept 546'
probe deny "$FEAT_CWD" 'glab mr merge --sha abc123 546 --auto-merge=false --yes'
probe deny "$FEAT_CWD" 'gh -R other/repo pr merge 546 --squash'
probe deny "$FEAT_CWD" 'glab api projects/:id/merge_requests/546/merge'
probe deny "$FEAT_CWD" "glab api graphql -f query='mutation { mergeRequestAccept(input:{projectPath:\"g/p\",iid:\"546\"}) }'"
probe deny "$FEAT_CWD" "gh api graphql -f query='mutation { a: mergePullRequest(input:{pullRequestId:\"x\"}){x} b: mergePullRequest(input:{pullRequestId:\"y\"}){x} }'"
# A mutation string inside a non-graphql REST body is not a merge.
probe allow "$FEAT_CWD" "gh api repos/o/r/issues -f body='mutation { mergePullRequest(input:{pullRequestId:\"x\"}) { pullRequest { merged } } }'"
# A loop or conditional body still runs the merge.
probe deny "$FEAT_CWD" 'for id in 1 2; do glab mr merge $id --auto-merge=false --yes; done'
probe deny "$FEAT_CWD" 'if true; then glab mr merge 5 --auto-merge=false --yes; fi'
# Inline config and repository retargeting count.
probe deny "$FEAT_CWD" 'git -c push.default=matching push origin'
probe deny "$FEAT_CWD" "git --git-dir=$MAIN_CWD/.git merge feature"
probe deny "$FEAT_CWD" "git --work-tree=$MAIN_CWD --git-dir=$MAIN_CWD/.git merge feature"

# Each shape a grant can never release names its own reason.
text_has() { # text_has <substr> <command>
  local out
  out=$(jq -nc --arg c "$2" --arg w "$FEAT_CWD" '{tool_input:{command:$c},cwd:$w,session_id:"text"}' \
    | TMPDIR="$tmp" bash "$GUARD" | jq -r '.hookSpecificOutput | select(.permissionDecision == "deny") | .permissionDecisionReason')
  case "$out" in
    *"$1"*) pass=$((pass+1)) ;;
    *) fail=$((fail+1)); printf 'FAIL  [want text %s]  %s -> %s\n' "$1" "$2" "$out" >&2 ;;
  esac
}
for auto in 'gh pr merge 7 --auto --squash' 'gh pr merge 7 --admin --merge' \
            'glab mr merge 7 --auto-merge --yes' 'glab mr merge 7 --when-pipeline-succeeds --yes'; do
  text_has 'auto-merge' "$auto"
done
for help_cmd in 'glab mr merge --help --auto-merge=false' 'glab mr merge 123 -h --auto-merge=false --yes' \
                'gh pr merge 45 --merge --help' 'gh pr merge --squash -h' \
                'gh pr merge --help 45 --squash' 'gh pr merge --help --help=false 45 --squash' \
                'gh pr merge --help 2>&1 --help=false 45 --squash' 'gh pr merge --help $ARGS' \
                'gh pr merge --help &>out.txt --help=false 45' 'gh pr merge --help > out.txt --help=false 45' \
                $'gh pr merge --help \\\n --help=false 45 --squash' 'gh pr merge --help "a b" 45' \
                'gh pr merge --help 1>&2' 'gh pr merge --help 3>&4' 'gh pr merge --help >out.txt' \
                $'gh pr merge --help && gh pr \\\nmerge 45 --squash' \
                $'gh pr merge --help; echo it\\\'s; gh pr merge 45; echo it\\\'s' \
                $'gh pr merge --help; true # Bob\'s\ngh pr merge 45 # Bob\'s' \
                $'gh pr merge --help; cat <<E\nBob\'s\nE\ngh pr merge 45\ncat <<E\nBob\'s\nE' \
                $'gh pr merge --help; echo $\'it\\\'s\'; gh pr merge 45 # \'' \
                'gh pr merge --help; echo "$(echo "a b")"' \
                $'gh pr merge --help; x="$(\ngh pr merge 45 --squash\n)"' \
                $'gh pr merge --help; x="`\ngh pr merge 45 --squash\n`"' \
                $'gh pr merge --help; git push origin "HEAD:\\\nmain"' \
                "gh pr merge --help; echo 'open"; do
  text_has 'glab help mr merge' "$help_cmd"
done
# The bare help spelling prints help and merges nothing, alone or inside a command.
for help_only in 'gh pr merge --help' 'gh pr merge "--help"' "glab mr merge '-h'" 'glab mr merge --help' 'gh pr merge -h' 'glab mr accept --help' \
                 'gh pr merge --help 2>&1' 'glab mr merge --help 2>/dev/null' 'glab mr merge --help 2>&1 | head -40' \
                 'gh pr merge --help | grep -n admin' 'gh pr view 7 && gh pr merge --help | grep admin; git status' \
                 'glab mr merge --help;gh pr merge --help' 'x=$(gh pr merge --help)' 'timeout 10 glab mr merge --help' \
                 $'gh pr merge --help\ngit status' 'gh pr merge --help || true' \
                 $'gh pr merge --help; echo "Bob\'s" PR' $'gh pr merge --help | jq \'."a b"\'' \
                 $'gh pr merge --help; echo \'two\nlines\'; x="$(git status)"' $'gh pr merge --help; echo "a \\" b"'; do
  probe allow "$FEAT_CWD" "$help_only"
done
# Reading the help never releases a real merge or push next to it.
for beside_help in 'glab mr merge 123 --auto-merge=false --yes && glab mr merge --help' \
                   'gh pr merge --help && gh pr merge 45 --squash' 'gh pr merge --help; gh pr merge 45 --squash' \
                   'gh pr merge --help | head; gh pr merge 45 --squash' $'gh pr merge --help\ngh pr merge 45 --squash' \
                   'gh pr merge --help & gh pr merge 45 --squash' 'gh pr merge 45 --squash --body gh pr merge --help' \
                   'gh pr merge --help && git push origin main' \
                   $'gh pr merge --help; echo "Bob\'s" PR; gh pr merge 45 --squash; echo "Bob\'s" PR merged' \
                   $'gh pr merge --help; echo "Bob\'s" PR; git push origin main; echo "Bob\'s" PR merged' \
                   $'gh pr merge --help; echo \'a\nb\'; gh pr merge 45 --squash; echo \'x y\'' \
                   $'gh pr merge --help; echo "a \\" b"; gh pr merge 45 --squash; echo "x"' \
                   'gh pr merge --help; gh api -X PUT repos/o/r/pulls/7/merge'; do
  probe deny "$FEAT_CWD" "$beside_help"
done
# A value-taking flag swallows a following --help: the command still merges.
text_has 'could not verify what this command would merge' 'glab mr merge 123 -m --help --auto-merge=false --yes'
probe allow "$FEAT_CWD" 'glab help mr merge'
probe allow "$FEAT_CWD" 'gh help pr merge'
text_has 'this command merges more than once' 'gh pr merge 1 --squash && gh pr merge 2 --squash'
text_has 'API merges are never allowed' 'curl -X PUT --next https://api.github.com/repos/o/r/pulls/1/merge https://api.github.com/repos/o/r/pulls/2/merge'

# A grant program that fails to answer is a deny, never a release.
printf 'raise SystemExit(1)\n' >"$runtime/merge-guard-grant.py"
cp "$(dirname "$GUARD")/merge-guard-scan.sh" "$runtime/merge-guard-scan.sh"
for broken in 'gh pr merge 7 --repo github.com/o/r --squash' 'ccl-merge-grant list'; do
  out=$(jq -nc --arg c "$broken" --arg w "$FEAT_CWD" '{tool_input:{command:$c},cwd:$w,session_id:"broken"}' \
    | TMPDIR="$tmp" bash "$runtime/$entry")
  if printf '%s' "$out" | jq -e '.hookSpecificOutput | .permissionDecision == "deny" and (.permissionDecisionReason | contains("could not be checked"))' >/dev/null; then
    pass=$((pass+1))
  else
    fail=$((fail+1)); echo "FAIL  broken grant program must deny: $broken -> $out" >&2
  fi
done

# mktemp degrade path: unwritable TMPDIR -> visible degrade warning, no deny
out=$(jq -nc --arg c 'glab mr merge 546' --arg w "$FEAT_CWD" \
  '{tool_input:{command:$c},cwd:$w}' | TMPDIR="$tmp/nonexistent-tmpdir" bash "$GUARD")
if printf '%s' "$out" | grep -q 'degraded: mktemp failed' \
   && ! printf '%s' "$out" | grep -q '"permissionDecision":"deny"'; then
  pass=$((pass+1))
else
  fail=$((fail+1)); echo "FAIL  mktemp degrade must warn visibly and fail open, got: $out" >&2
fi

# --- degrade: malformed input must fail-open (allow, no output) ---
out=$(printf '{}' | bash "$GUARD")
if [ -z "$out" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL  empty input -> $out" >&2; fi
out=$(printf 'not-json' | bash "$GUARD")
if [ -z "$out" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL  bad json -> $out" >&2; fi

# --- POSIX reserved words that can prefix a simple command ---------------
# Regression for a class that silently bypassed a gate whose entire job is
# stopping an unauthorized merge. `if <merge>; then …; fi` is an ordinary
# scripted spelling, not the eval/subshell obfuscation the header excludes.
# The stripped set is closed (derived from the POSIX reserved-word list), so
# these pin the whole class, not just the instances that were reported.
probe deny "$FEAT_CWD" 'if glab mr merge 546 --yes; then echo ok; fi'
probe deny "$FEAT_CWD" 'if git push origin main; then echo ok; fi'
probe deny "$FEAT_CWD" 'while glab mr merge 546 --yes; do echo x; done'
probe deny "$FEAT_CWD" 'until glab mr merge 546 --yes; do :; done'
probe deny "$FEAT_CWD" '! git push origin main'
# The words themselves must stay inert in prose.
probe allow "$FEAT_CWD" 'echo if merge and while merge'
probe allow "$FEAT_CWD" 'git push origin feature-if'
# Transparent special builtins are the same bypass class as the reserved words
# above, and were still open after the first pass at this fix.
probe deny "$FEAT_CWD" 'exec git push origin main'
probe deny "$FEAT_CWD" 'exec glab mr merge 546 --yes'
probe deny "$FEAT_CWD" 'builtin git push origin main'
probe allow "$FEAT_CWD" 'exec git push origin feature-x'

# ---- -C target legibility ----------------------------------------------------
# Merging main INTO a feature worktree is an ALLOWED shape, and `git -C <wt> merge
# origin/main` from the main checkout is how it gets written. That works only when the
# target is legible: this guard reads command TEXT, so a variable target cannot be
# expanded and the branch context falls back to the cwd (fail-closed, since the unknown
# path may be the default checkout). Both verdicts are pinned here so neither drifts,
# plus the deny REASON — an accurate reason is the whole point, because a deny that
# blames "advances main" for an unexpandable variable reads as a broken gate and trains
# people to route around it.
probe allow "$MAIN_CWD" "git -C $FEAT_CWD merge origin/main --no-edit"
probe allow "$MAIN_CWD" "git -C $FEAT_CWD merge main"
probe deny  "$MAIN_CWD" 'git -C "$WT" merge origin/main --no-edit'
probe deny  "$MAIN_CWD" 'git -C "$WT" push origin main'
# …and the unresolved fallback must never become an ALLOW: an unknown -C target on a
# genuinely default-advancing shape stays denied even from a feature worktree.
probe deny  "$FEAT_CWD" 'git -C "$SOMEWHERE" push origin main'

reason_has() { # reason_has <want-substring|!want> <cwd> <cmd>
  local want="$1" cwd="$2" cmd="$3" out
  out=$(jq -nc --arg c "$cmd" --arg w "$cwd" '{tool_input:{command:$c},cwd:$w}' | bash "$GUARD")
  case "$want" in
    '!'*) if printf '%s' "$out" | grep -q -- "${want#!}"; then
            fail=$((fail+1)); printf 'FAIL  [reason should NOT mention %s]  %s\n' "${want#!}" "$cmd" >&2
          else pass=$((pass+1)); fi ;;
    *)    if printf '%s' "$out" | grep -q -- "$want"; then pass=$((pass+1))
          else fail=$((fail+1)); printf 'FAIL  [reason missing %s]  %s\n' "$want" "$cmd" >&2; fi ;;
  esac
}
# The unexpandable-target deny explains itself and offers the literal-path escape…
reason_has 'is a shell variable'  "$MAIN_CWD" 'git -C "$WT" merge origin/main --no-edit'
reason_has 'literal absolute path' "$MAIN_CWD" 'git -C "$WT" merge origin/main --no-edit'
# …while a REAL default-branch advance keeps the original, more severe reason.
reason_has '!is a shell variable' "$MAIN_CWD" 'git merge origin/main'
reason_has 'would update main'  "$MAIN_CWD" 'git merge origin/main'

# Lazy git-context loading: ordinary non-landing commands (including git status,
# git diff, git checkout -b, pytest, ls, gh pr view) must spawn ZERO git child
# processes, while git push/merge/pull and unset-origin/HEAD degrade warnings
# still resolve the repo context on demand.
git_shim_dir="$tmp/git-count-shim"
git_count_file="$tmp/git-count.log"
real_git="$(command -v git)"
mkdir -p "$git_shim_dir"
cat > "$git_shim_dir/git" <<EOF
#!/usr/bin/env bash
printf '%s\n' "\$*" >> "$git_count_file"
exec "$real_git" "\$@"
EOF
chmod +x "$git_shim_dir/git"

for quiet_cmd in \
  'ls -la' \
  'pytest -q' \
  'git status --short' \
  'git diff HEAD' \
  'git checkout -b ccoalm/another-branch' \
  'gh pr view 45'; do
  : > "$git_count_file"
  out_q=$(jq -nc --arg c "$quiet_cmd" --arg w "$FEAT_CWD" --arg s "quiet-sid" \
    '{tool_input:{command:$c},cwd:$w,session_id:$s}' | PATH="$git_shim_dir:$PATH" TMPDIR="$tmp" bash "$GUARD")
  cnt_q=$(wc -l < "$git_count_file" | tr -d ' ')
  if [ "$cnt_q" -eq 0 ] && ! printf '%s' "$out_q" | grep -q '"permissionDecision":"deny"'; then
    pass=$((pass+1))
  else
    fail=$((fail+1))
    echo "FAIL lazy git context: '$quiet_cmd' spawned $cnt_q git processes (expected 0), out=$out_q" >&2
  fi
done

: > "$git_count_file"
out_push=$(jq -nc --arg c 'git push origin feat' --arg w "$FEAT_CWD" --arg s "push-sid" \
  '{tool_input:{command:$c},cwd:$w,session_id:$s}' | PATH="$git_shim_dir:$PATH" TMPDIR="$tmp" bash "$GUARD")
cnt_push=$(wc -l < "$git_count_file" | tr -d ' ')
if [ "$cnt_push" -gt 0 ] && ! printf '%s' "$out_push" | grep -q '"permissionDecision":"deny"'; then
  pass=$((pass+1))
else
  fail=$((fail+1))
  echo "FAIL lazy git context: 'git push origin feat' expected >0 git spawns and allow, got cnt=$cnt_push out=$out_push" >&2
fi

# Non-standard default branch (origin/HEAD -> origin/release): gh/HTTP merge forms
# and git push/merge targeting or standing on `release` must all be denied.
REL_REMOTE="$tmp/rel-remote.git"
REL_CWD="$tmp/rel-cwd"
git init -q --bare "$REL_REMOTE"
git init -q -b release "$REL_CWD"
git -C "$REL_CWD" config user.email t@example.com
git -C "$REL_CWD" config user.name t
git -C "$REL_CWD" commit -q --allow-empty -m init
git -C "$REL_CWD" remote add origin "$REL_REMOTE"
git -C "$REL_CWD" push -q -u origin release
git -C "$REL_CWD" symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/release
git -C "$REL_CWD" branch feat
probe deny "$REL_CWD" 'gh pr merge --squash'
probe deny "$REL_CWD" 'curl -X PUT https://api.github.com/repos/acme/demo/pulls/12/merge'
probe deny "$REL_CWD" 'git push origin HEAD:release'
probe deny "$REL_CWD" 'git merge feat'
# `cd` into a sub-repo whose origin/HEAD is unset while hook cwd has origin/HEAD=main
# must keep the sub-repo's unresolved-origin fallback (denying `trunk`).
UNSET_SUB="$tmp/unset-sub"
git init -q -b feat "$UNSET_SUB"
git -C "$UNSET_SUB" config user.email t@example.com
git -C "$UNSET_SUB" config user.name t
git -C "$UNSET_SUB" commit -q --allow-empty -m init
git -C "$UNSET_SUB" remote add origin "$REL_REMOTE"
probe deny "$FEAT_CWD" "cd $UNSET_SUB && git push origin HEAD:trunk"

if [ "$fail" -ne 0 ]; then
  echo "test_guard_merge_authorization: FAIL pass=$pass fail=$fail" >&2
  exit 1
fi
echo "test_guard_merge_authorization_ok pass=$pass"
