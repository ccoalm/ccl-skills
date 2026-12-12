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
parts=(merge-guard-scan.sh merge-guard-grant.sh)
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

# --- Release valve: user-directive one-shot sentinel (spec 007) ---
# The UserPromptSubmit hook arms a session-scoped sentinel; the guard
# consumes it (one-shot) and allows PLATFORM merge shapes only. These
# probes pin: consume-on-allow, no release for DENY_GIT shapes, compound
# poisoning, session scoping, staleness, and missing-session fail-closed.
VSID="sess-valve-test"
VAUTH_DIR="$tmp/ccl-skills-merge-auth-$(id -u)"
varm() { # varm [sid] [bound-mr-number]
  mkdir -p "$VAUTH_DIR"; chmod 700 "$VAUTH_DIR"
  printf "armed${2:+ $2}\n" >"$VAUTH_DIR/${1-$VSID}"
}

probe_sid() { # probe_sid <expect deny|allow> <cwd> <sid> <command>
  local expect="$1" cwd="$2" sid="$3" cmd="$4" out got
  out=$(jq -nc --arg c "$cmd" --arg w "$cwd" --arg s "$sid" \
    '{tool_input:{command:$c},cwd:$w,session_id:$s}' | TMPDIR="$tmp" bash "$GUARD")
  got="allow"
  printf '%s' "$out" | grep -q '"permissionDecision":"deny"' && got="deny"
  if [ "$got" = "$expect" ]; then
    pass=$((pass+1))
  else
    fail=$((fail+1)); printf 'FAIL  [valve want=%s got=%s]  %s\n' "$expect" "$got" "$cmd" >&2
  fi
}

sentinel_state() { # sentinel_state <present|absent> <label>
  local want="$1" label="$2"
  if { [ "$want" = present ] && [ -f "$VAUTH_DIR/$VSID" ]; } \
     || { [ "$want" = absent ] && [ ! -f "$VAUTH_DIR/$VSID" ]; }; then
    pass=$((pass+1))
  else
    fail=$((fail+1)); printf 'FAIL  [sentinel want=%s]  %s\n' "$want" "$label" >&2
  fi
}

http_release_consumes() { # http_release_consumes <label> <command>
  local label="$1" cmd="$2"
  varm
  probe_sid allow "$FEAT_CWD" "$VSID" "$cmd"
  sentinel_state absent "$label"
}

# armed -> platform merge (immediate spelling) allowed, sentinel consumed,
# second attempt denied
varm
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 546 --auto-merge=false --yes'
sentinel_state absent 'consumed after allow'
probe_sid deny  "$FEAT_CWD" "$VSID" 'glab mr merge 546 --auto-merge=false --yes'

# armed -> merge REST API + gh pr merge also released (consumed each time)
varm
probe_sid allow "$FEAT_CWD" "$VSID" 'glab api projects/:id/merge_requests/546/merge -X PUT -f should_remove_source_branch=false'
sentinel_state absent 'consumed after api allow'
varm
probe_sid allow "$FEAT_CWD" "$VSID" 'gh pr merge 42 --squash'
sentinel_state absent 'consumed after gh allow'

# Every supported raw-HTTP PUT spelling is releasable by the same one-shot
# valve and consumes exactly one grant.
http_release_consumes 'curl -X PUT consumed' 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
http_release_consumes 'curl -XPUT consumed' 'curl -XPUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
http_release_consumes 'curl --request PUT consumed' 'curl --request PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
http_release_consumes 'curl --request=PUT consumed' 'curl --request=PUT http://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
http_release_consumes 'curl --silent consumed' 'curl -X PUT --silent https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
http_release_consumes 'curl -T consumed' 'curl -T payload.bin https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
http_release_consumes 'curl --upload-file consumed' 'curl --upload-file payload.bin https://git.example.invalid/repos/o/r/pulls/42/merge'
http_release_consumes 'curl --upload-file= consumed' 'curl --upload-file=payload.bin https://git.example.invalid/api/v3/repos/o/r/pulls/42/merge'
http_release_consumes 'wget --method PUT consumed' 'wget --method PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
http_release_consumes 'wget --method=PUT consumed' 'wget --method=PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
http_release_consumes 'wget -H consumed' 'wget --method PUT -H https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
http_release_consumes 'wget -d consumed' 'wget --method PUT -d https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
http_release_consumes 'wget -x consumed' 'wget --method PUT -x https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
http_release_consumes 'one merge among multiple URL operands consumes once' 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge https://git.example.invalid/ordinary'

# Non-merge HTTP traffic must not consume a grant.
varm
probe_sid allow "$FEAT_CWD" "$VSID" 'curl https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
sentinel_state present 'HTTP GET merge path must not consume'
probe_sid allow "$FEAT_CWD" "$VSID" 'curl -X PUT https://git.example.invalid/ordinary'
sentinel_state present 'unrelated HTTP PUT must not consume'
probe_sid allow "$FEAT_CWD" "$VSID" 'curl --request POST https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
sentinel_state present 'HTTP POST merge path must not consume'
probe_sid allow "$FEAT_CWD" "$VSID" 'curl -X PUT https://git.example.invalid/ordinary -H https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
sentinel_state present 'HTTP header URL must not consume'
probe_sid allow "$FEAT_CWD" "$VSID" 'curl -X PUT --doh-url https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge https://git.example.invalid/ordinary'
sentinel_state present 'curl DoH URL must not consume'
varm
probe_sid allow "$FEAT_CWD" "$VSID" 'curl -X PUT --proxy https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge https://git.example.invalid/ordinary'
sentinel_state present 'curl proxy URL must not consume'
varm
probe_sid allow "$FEAT_CWD" "$VSID" 'curl -X PUT --user-agent https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge https://git.example.invalid/ordinary'
sentinel_state present 'curl user-agent text must not consume'
rm -f "$VAUTH_DIR/$VSID"

# Ambiguous/multiple raw-HTTP shapes and a compound hard deny are never
# released and leave the grant intact.
varm
probe_sid deny "$FEAT_CWD" "$VSID" 'curl -X PUT --cacert https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge https://git.example.invalid/ordinary'
sentinel_state present 'unknown option association must not consume'
varm
probe_sid allow "$FEAT_CWD" "$VSID" 'curl -X PUT -X POST https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
sentinel_state present 'last curl method POST must not consume'
probe_sid allow "$FEAT_CWD" "$VSID" 'curl -X POST --request PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
sentinel_state absent 'last curl method PUT consumed'
varm
probe_sid deny "$FEAT_CWD" "$VSID" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge --next https://git.example.invalid/ordinary'
sentinel_state present 'curl --next ambiguity must not consume'
probe_sid deny "$FEAT_CWD" "$VSID" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge https://git.example.invalid/api/v4/projects/1/merge_requests/547/merge'
sentinel_state present 'multiple HTTP merge URLs must not consume'
probe_sid deny "$FEAT_CWD" "$VSID" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge && git push origin main'
sentinel_state present 'HTTP merge plus DENY_GIT must not consume'
rm -f "$VAUTH_DIR/$VSID"

# Number-bound grants use the id extracted from raw HTTP URLs.
varm "$VSID" 546
probe_sid deny "$FEAT_CWD" "$VSID" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/999/merge'
sentinel_state present 'HTTP target mismatch must not consume'
probe_sid allow "$FEAT_CWD" "$VSID" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
sentinel_state absent 'matching HTTP target consumed'

# armed -> DENY_GIT shapes are NEVER released and do not consume the grant
varm
probe_sid deny "$FEAT_CWD" "$VSID" 'git push origin main'
sentinel_state present 'git-push deny must not consume'
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 546 && git push origin main'
sentinel_state present 'compound with DENY_GIT must not consume'
rm -f "$VAUTH_DIR/$VSID"

# no sentinel / other-session sentinel / stale sentinel -> deny (fail-closed)
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 546'
varm other-session
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 546'
probe_sid deny "$FEAT_CWD" "$VSID" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
if [ -f "$VAUTH_DIR/other-session" ]; then
  pass=$((pass+1))
else
  fail=$((fail+1)); echo 'FAIL  wrong-session HTTP deny consumed another session grant' >&2
fi
rm -f "$VAUTH_DIR/other-session"
varm
old_ts=$(date -v-2H +%Y%m%d%H%M 2>/dev/null || date -d '-2 hours' +%Y%m%d%H%M)
touch -m -t "$old_ts" "$VAUTH_DIR/$VSID"
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 546'
probe_sid deny "$FEAT_CWD" "$VSID" 'wget --method=PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
rm -f "$VAUTH_DIR/$VSID"

# review round-1 findings: exactly-one-merge per grant; auto-merge/queued
# spellings are NEVER released (immediate-merge protocol), grant intact
varm
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 1 && glab mr merge 2'
sentinel_state present 'multi-merge compound must not consume'
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 546 --auto-merge'
sentinel_state present 'glab auto-merge must not be released nor consume'
probe_sid deny "$FEAT_CWD" "$VSID" 'gh pr merge 42 --auto --squash'
sentinel_state present 'gh --auto must not be released nor consume'
probe_sid deny "$FEAT_CWD" "$VSID" 'glab api projects/:id/merge_requests/546/merge -X PUT -f merge_when_pipeline_succeeds=true'
sentinel_state present 'REST merge_when_pipeline_succeeds must not be released'
probe_sid deny "$FEAT_CWD" "$VSID" "gh api graphql -f query='mutation { enablePullRequestAutoMerge(input:{pullRequestId:\"x\"}) }'"
sentinel_state present 'GraphQL auto-merge mutation must not be released'
# protocol-recommended immediate-merge spelling IS released
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 546 --auto-merge=false --yes'
sentinel_state absent 'consumed after protocol spelling allow'
# a single GraphQL merge emits ONE verdict (REST+span double-count fixed)
varm
probe_sid allow "$FEAT_CWD" "$VSID" "glab api graphql -f query='mutation { mergeRequestAccept(input:{projectPath:\"g/p\",iid:\"546\"}) }'"
sentinel_state absent 'consumed after single graphql merge'

# challenge round-2: ambiguous spellings are NOT released (glab bare merge
# defaults to auto-merge while a pipeline runs; gh without an explicit
# strategy goes interactive/queue-dependent); --admin bypass never released;
# grant stays intact so the agent can rewrite and retry
varm
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 546 --yes'
sentinel_state present 'bare glab merge (no --auto-merge=false) must not consume'
probe_sid deny "$FEAT_CWD" "$VSID" 'gh pr merge 42'
sentinel_state present 'gh merge without explicit strategy must not consume'
probe_sid deny "$FEAT_CWD" "$VSID" 'gh pr merge 42 --admin --merge'
sentinel_state present 'gh --admin bypass must not be released nor consume'
rm -f "$VAUTH_DIR/$VSID"

# challenge round-2: number-bound grant ("merge !546") releases ONLY that id
varm "$VSID" 546
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 999 --auto-merge=false --yes'
sentinel_state present 'bound grant must not release a different MR'
probe_sid deny "$FEAT_CWD" "$VSID" "glab api graphql -f query='mutation { mergeRequestAccept(input:{projectPath:\"g/p\",iid:\"546\"}) }'"
sentinel_state present 'bound grant must not release an id-unresolvable merge'
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 546 --auto-merge=false --yes'
sentinel_state absent 'bound grant consumed by the matching id'
varm "$VSID" 546
probe_sid allow "$FEAT_CWD" "$VSID" 'glab api projects/:id/merge_requests/546/merge -X PUT'
sentinel_state absent 'bound grant consumed by matching REST merge'

# challenge round-2: a GraphQL mutation string inside a NON-graphql REST body
# is not a merge — segment must not classify, grant must survive
varm
probe_sid allow "$FEAT_CWD" "$VSID" "gh api repos/o/r/issues -f body='mutation { mergePullRequest(input:{pullRequestId:\"x\"}) { pullRequest { merged } } }'"
sentinel_state present 'mutation text in non-graphql REST body must not consume'
rm -f "$VAUTH_DIR/$VSID"

# mktemp degrade path: unwritable TMPDIR -> visible degrade warning, no deny
out=$(jq -nc --arg c 'glab mr merge 546' --arg w "$FEAT_CWD" \
  '{tool_input:{command:$c},cwd:$w}' | TMPDIR="$tmp/nonexistent-tmpdir" bash "$GUARD")
if printf '%s' "$out" | grep -q 'degraded: mktemp failed' \
   && ! printf '%s' "$out" | grep -q '"permissionDecision":"deny"'; then
  pass=$((pass+1))
else
  fail=$((fail+1)); echo "FAIL  mktemp degrade must warn visibly and fail open, got: $out" >&2
fi

# final-review P2: a method-less (default GET) call to a merge REST endpoint
# must not burn the grant — deny without consuming until -X PUT is explicit
varm
probe_sid deny "$FEAT_CWD" "$VSID" 'glab api projects/:id/merge_requests/546/merge'
sentinel_state present 'GET-default REST merge call must not consume'
rm -f "$VAUTH_DIR/$VSID"

# host-compat: Claude Code (CLAUDECODE=1) gets permissionDecision:"allow"
# (no popup); other hosts (codex bridge rejects "allow") get advisory
# systemMessage ONLY — no permissionDecision at all. Both consume the grant.
varm
out=$(jq -nc --arg c 'glab mr merge 546 --auto-merge=false --yes' --arg w "$FEAT_CWD" --arg s "$VSID" --arg t "$HOME/.claude/projects/x/transcript.jsonl" \
  '{tool_input:{command:$c},cwd:$w,session_id:$s,transcript_path:$t}' \
  | TMPDIR="$tmp" CLAUDECODE=1 CODEX_THREAD_ID= CODEX_SANDBOX= CODEX_CI= CODEX_MANAGED_BY_NPM= CODEX_HOME= bash "$GUARD")
if printf '%s' "$out" | grep -q '"permissionDecision":"allow"'; then pass=$((pass+1)); else
  fail=$((fail+1)); echo "FAIL  full claude signals must emit permissionDecision allow, got: $out" >&2
fi
sentinel_state absent 'claude-host allow consumed'
# CLAUDECODE=1 + clean env but NO .claude transcript_path (a stripped-env
# codex-like bridge) -> advisory only: the positive input signal is required
varm
out=$(jq -nc --arg c 'glab mr merge 546 --auto-merge=false --yes' --arg w "$FEAT_CWD" --arg s "$VSID" \
  '{tool_input:{command:$c},cwd:$w,session_id:$s}' \
  | TMPDIR="$tmp" CLAUDECODE=1 CODEX_THREAD_ID= CODEX_SANDBOX= CODEX_CI= CODEX_MANAGED_BY_NPM= CODEX_HOME= bash "$GUARD")
if printf '%s' "$out" | grep -q 'systemMessage' && ! printf '%s' "$out" | grep -q 'permissionDecision'; then
  pass=$((pass+1))
else
  fail=$((fail+1)); echo "FAIL  missing .claude transcript_path must emit advisory only, got: $out" >&2
fi
sentinel_state absent 'no-transcript advisory release still consumed'
# nested host: codex spawned from Claude inherits CLAUDECODE=1 but carries
# codex-positive signals -> advisory only (never the rejected allow field)
varm
out=$(jq -nc --arg c 'glab mr merge 546 --auto-merge=false --yes' --arg w "$FEAT_CWD" --arg s "$VSID" \
  '{tool_input:{command:$c},cwd:$w,session_id:$s}' \
  | TMPDIR="$tmp" CLAUDECODE=1 CODEX_THREAD_ID=t1 bash "$GUARD")
if printf '%s' "$out" | grep -q 'systemMessage' && ! printf '%s' "$out" | grep -q 'permissionDecision'; then
  pass=$((pass+1))
else
  fail=$((fail+1)); echo "FAIL  nested codex host must emit advisory only, got: $out" >&2
fi
sentinel_state absent 'nested-host advisory release still consumed'
varm
out=$(jq -nc --arg c 'glab mr merge 546 --auto-merge=false --yes' --arg w "$FEAT_CWD" --arg s "$VSID" \
  '{tool_input:{command:$c},cwd:$w,session_id:$s}' | TMPDIR="$tmp" CLAUDECODE= bash "$GUARD")
if printf '%s' "$out" | grep -q 'systemMessage' && ! printf '%s' "$out" | grep -q 'permissionDecision'; then
  pass=$((pass+1))
else
  fail=$((fail+1)); echo "FAIL  non-claude host must emit systemMessage only, got: $out" >&2
fi
sentinel_state absent 'non-claude-host advisory release still consumed'

# challenge round-3: `glab mr accept` is the documented merge alias — same
# gate, same valve, same multi-merge accounting
probe deny "$FEAT_CWD" 'glab mr accept 546'
varm
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr accept 546 --auto-merge=false --yes'
sentinel_state absent 'accept alias consumed like merge'
varm
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr accept 1 --auto-merge=false --yes && glab mr merge 2 --auto-merge=false --yes'
sentinel_state present 'accept+merge compound counts as two merges'
rm -f "$VAUTH_DIR/$VSID"

# challenge round-3: inline config and repo retargeting count
probe deny "$FEAT_CWD" 'git -c push.default=matching push origin'
probe deny "$FEAT_CWD" "git --git-dir=$MAIN_CWD/.git merge feature"
probe deny "$FEAT_CWD" "git --work-tree=$MAIN_CWD --git-dir=$MAIN_CWD/.git merge feature"

# challenge round-3: a number-bound grant must not release an explicit
# cross-repo retarget (-R): 546 in another repo is a different MR
varm "$VSID" 546
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 546 -R other/repo --auto-merge=false --yes'
sentinel_state present 'bound grant must not release -R retarget'
probe_sid deny "$FEAT_CWD" "$VSID" 'gh -R other/repo pr merge 546 --squash'
sentinel_state present 'bound grant must not release gh -R retarget'
# value-taking flags before the id must not corrupt id extraction
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge --sha abc123 546 --auto-merge=false --yes'
sentinel_state absent 'value flag before id still resolves the bound id'
varm
probe_sid allow "$FEAT_CWD" "$VSID" 'gh pr merge 42 --match-head-commit deadbeef --squash'
sentinel_state absent 'gh value flag before id still releases'
# DOCUMENTATION PROBE (residual, spec 007): an UNBOUND grant still releases
# an explicit -R retarget — the duty to target the discussed MR stays with
# the agent prose contract. Pins current behavior for reviewability.
varm
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 546 -R other/repo --auto-merge=false --yes'
sentinel_state absent 'unbound grant + -R (pinned residual)'

# armed -> non-merge commands never touch the grant
varm
probe_sid allow "$FEAT_CWD" "$VSID" 'git status'
sentinel_state present 'non-merge command must not consume'
rm -f "$VAUTH_DIR/$VSID"

# no session_id in input (legacy probe path) stays hard-deny even when a
# sentinel file exists for some session
varm
probe deny "$FEAT_CWD" 'glab mr merge 546'
rm -f "$VAUTH_DIR/$VSID"

# --- Batch grant (spec 008): `armed batch N` — one unit per platform merge ---
varm_batch() { # varm_batch <count> [sid]
  mkdir -p "$VAUTH_DIR"; chmod 700 "$VAUTH_DIR"
  printf 'armed batch %s\n' "$1" >"$VAUTH_DIR/${2-$VSID}"
}
sentinel_content() { # sentinel_content <expected-first-line> <label>
  local want="$1" label="$2" got
  got=$(sed -n '1p' "$VAUTH_DIR/$VSID" 2>/dev/null || echo '<absent>')
  if [ "$got" = "$want" ]; then pass=$((pass+1)); else
    fail=$((fail+1)); printf 'FAIL  [sentinel-content want=%s got=%s]  %s\n' "$want" "$got" "$label" >&2
  fi
}

# decrement chain: 3 -> 2 -> 1 -> consumed -> deny
varm_batch 3
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 101 --auto-merge=false --yes'
sentinel_content 'armed batch 2' 'batch decrements to 2'
probe_sid allow "$FEAT_CWD" "$VSID" 'gh pr merge 202 --squash'
sentinel_content 'armed batch 1' 'batch decrements to 1'
probe_sid allow "$FEAT_CWD" "$VSID" 'glab api projects/:id/merge_requests/303/merge -X PUT'
sentinel_state absent 'last batch unit fully consumed'
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 404 --auto-merge=false --yes'

# Raw HTTP merges consume the same batch counter one unit at a time.
varm_batch 2
probe_sid allow "$FEAT_CWD" "$VSID" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/546/merge'
sentinel_content 'armed batch 1' 'HTTP merge decrements batch to 1'
probe_sid allow "$FEAT_CWD" "$VSID" 'wget --method=PUT https://git.example.invalid/repos/o/r/pulls/42/merge'
sentinel_state absent 'last batch unit consumed by HTTP merge'

# batch grant is UNBOUND: different repos/ids release (units still counted)
varm_batch 2
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 546 -R other/repo --auto-merge=false --yes'
sentinel_content 'armed batch 1' 'batch unbound retarget consumed one unit'
rm -f "$VAUTH_DIR/$VSID"

# batch + bad spelling: deny WITHOUT consuming (agent rewrites and retries)
varm_batch 5
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 546 --yes'
sentinel_content 'armed batch 5' 'bad spelling must not burn a batch unit'
# batch + DENY_GIT / auto-merge / multi-merge compound: never released, intact
probe_sid deny "$FEAT_CWD" "$VSID" 'git push origin main'
sentinel_content 'armed batch 5' 'DENY_GIT must not touch batch grant'
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 546 --auto-merge'
sentinel_content 'armed batch 5' 'auto-merge never released under batch'
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 1 --auto-merge=false --yes && glab mr merge 2 --auto-merge=false --yes'
sentinel_content 'armed batch 5' 'multi-merge compound denied under batch (split = one unit each)'
probe_sid deny "$FEAT_CWD" "$VSID" 'curl -X PUT https://git.example.invalid/api/v4/projects/1/merge_requests/1/merge https://git.example.invalid/api/v4/projects/1/merge_requests/2/merge'
sentinel_content 'armed batch 5' 'multi-HTTP merge denied without batch consumption'
probe_sid allow "$FEAT_CWD" "$VSID" 'curl -X PUT --request POST https://git.example.invalid/api/v4/projects/1/merge_requests/1/merge'
sentinel_content 'armed batch 5' 'last curl method POST leaves batch intact'
# non-merge commands never touch batch units
probe_sid allow "$FEAT_CWD" "$VSID" 'git push origin feature'
sentinel_content 'armed batch 5' 'non-merge command must not consume batch unit'
rm -f "$VAUTH_DIR/$VSID"

# batch TTL is 240 min anchored to arming: 3h-old grant still fresh,
# 5h-old grant stale (one-shot stays 60 min — 2h-old one-shot already denies
# above). Decrement must PRESERVE the arming mtime, not refresh it.
varm_batch 2
old_ts=$(date -v-3H +%Y%m%d%H%M 2>/dev/null || date -d '-3 hours' +%Y%m%d%H%M)
touch -m -t "$old_ts" "$VAUTH_DIR/$VSID"
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 546 --auto-merge=false --yes'
sentinel_content 'armed batch 1' '3h-old batch grant still releases'
# mtime preserved through the decrement: file must still be ~3h old
if [ -z "$(find "$VAUTH_DIR/$VSID" -mmin -170 2>/dev/null)" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL  batch decrement must preserve arming mtime (found fresher than 170min)' >&2
fi
rm -f "$VAUTH_DIR/$VSID"
varm_batch 9
old_ts=$(date -v-5H +%Y%m%d%H%M 2>/dev/null || date -d '-5 hours' +%Y%m%d%H%M)
touch -m -t "$old_ts" "$VAUTH_DIR/$VSID"
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 546 --auto-merge=false --yes'
rm -f "$VAUTH_DIR/$VSID"

# malformed batch grants are NO grant (fail-closed): zero, junk, leading zero,
# >999
for bad in 0 abc 007 1000; do
  varm_batch "$bad"
  probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 546 --auto-merge=false --yes'
  rm -f "$VAUTH_DIR/$VSID"
done

# challenge R2 P0: a GraphQL body with multiple aliased merge mutations must
# deny (multi) and NOT consume — one command must not execute several merges
varm_batch 5
probe_sid deny "$FEAT_CWD" "$VSID" "glab api graphql -f query='mutation { a: mergeRequestAccept(input:{projectPath:\"g/p\",iid:\"1\"}){x} b: mergeRequestAccept(input:{projectPath:\"g/p\",iid:\"2\"}){x} }'"
sentinel_content 'armed batch 5' 'multi-alias graphql merge denied, batch intact'
probe_sid deny "$FEAT_CWD" "$VSID" "gh api graphql -f query='mutation { a: mergePullRequest(input:{pullRequestId:\"x\"}){x} b: mergePullRequest(input:{pullRequestId:\"y\"}){x} }'"
sentinel_content 'armed batch 5' 'multi-alias gh graphql merge denied, batch intact'
rm -f "$VAUTH_DIR/$VSID"

# challenge R2 P0: a loop body `for … do glab mr merge …; done` splits to a
# `do glab …` segment — the leading `do` keyword must be stripped so the
# merge is still detected (denied when no grant present)
probe deny "$FEAT_CWD" 'for id in 1 2; do glab mr merge $id --auto-merge=false --yes; done'
probe deny "$FEAT_CWD" 'if true; then glab mr merge 5 --auto-merge=false --yes; fi'

# session lock (review P1): a FRESH lock held by a peer → deny WITHOUT
# consuming (fail-closed; agent retries); a STALE (≥1 min) lock is broken
# and the consume proceeds; the guard releases the lock on exit.
GLOCK="$VAUTH_DIR/$VSID.lock"
varm_batch 3
mkdir "$GLOCK"
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 546 --auto-merge=false --yes'
sentinel_content 'armed batch 3' 'held fresh lock must deny without consuming'
rmdir "$GLOCK" 2>/dev/null
varm_batch 3
mkdir "$GLOCK"
old_ts=$(date -v-5M +%Y%m%d%H%M 2>/dev/null || date -d '-5 minutes' +%Y%m%d%H%M)
touch -t "$old_ts" "$GLOCK"
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 546 --auto-merge=false --yes'
sentinel_content 'armed batch 2' 'stale lock broken, unit consumed'
if [ ! -d "$GLOCK" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL  guard must release the lock on exit' >&2
fi
rm -f "$VAUTH_DIR/$VSID"

# batch release reports remaining units in the visible systemMessage
varm_batch 3
out=$(jq -nc --arg c 'glab mr merge 546 --auto-merge=false --yes' --arg w "$FEAT_CWD" --arg s "$VSID" \
  '{tool_input:{command:$c},cwd:$w,session_id:$s}' | TMPDIR="$tmp" CLAUDECODE= bash "$GUARD")
if printf '%s' "$out" | grep -q '剩余 2 个'; then pass=$((pass+1)); else
  fail=$((fail+1)); echo "FAIL  batch release must report remaining units, got: $out" >&2
fi
rm -f "$VAUTH_DIR/$VSID"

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
reason_has '展开不了'  "$MAIN_CWD" 'git -C "$WT" merge origin/main --no-edit'
reason_has '字面绝对路径' "$MAIN_CWD" 'git -C "$WT" merge origin/main --no-edit'
# …while a REAL default-branch advance keeps the original, more severe reason.
reason_has '!展开不了' "$MAIN_CWD" 'git merge origin/main'
reason_has '直接推进'  "$MAIN_CWD" 'git merge origin/main'

# Target-goal scope is checked through the public prompt-to-guard path.
PROMPT_HOOK="${PROMPT_HOOK:-$SCRIPT_DIR/merge-authorization-prompt.sh}"
git -C "$MAIN_CWD" remote add origin https://forge.example.invalid/team/project.git
goal_prompt() {
  jq -nc --arg p "$1" --arg s "$VSID" --arg w "$FEAT_CWD" '{prompt:$p,session_id:$s,cwd:$w}' | TMPDIR="$tmp" bash "$PROMPT_HOOK"
}
goal_arm() { goal_prompt '完成并合并 PR #123'; }
goal_command='gh pr merge 123 --repo forge.example.invalid/team/project --merge --match-head-commit 0123456789012345678901234567890123456789'
goal_arm
probe_sid allow "$FEAT_CWD" "$VSID" "$goal_command"
sentinel_state absent 'target-goal consumed once'
probe_sid deny "$FEAT_CWD" "$VSID" "$goal_command"
for bad in \
  'gh pr merge 124 --repo forge.example.invalid/team/project --merge' \
  'gh pr merge 123 --repo forge.example.invalid/team/other --merge' \
  'gh pr merge 123 --merge' \
  'gh pr merge 123 --repo forge.example.invalid/team/project --repo forge.example.invalid/team/other --merge' \
  'gh pr merge 123 --repo forge.example.invalid/team/project --merge --squash' \
  'gh pr merge 123 --repo forge.example.invalid/team/project --merge --match-head-commit abc' \
  'gh pr merge 123 --repo forge.example.invalid/team/project --merge --unknown' \
  'gh pr merge 123 --repo forge.example.invalid/team/project --auto' \
  'gh pr merge 123 --repo forge.example.invalid/team/project --merge --admin' \
  'gh api --method PUT repos/team/project/pulls/123/merge' \
  'curl -X PUT https://forge.example.invalid/repos/team/project/pulls/123/merge' \
  'gh pr merge 123 --repo forge.example.invalid/team/project --merge; echo done' \
  'git push origin main'; do
  goal_arm
  probe_sid deny "$FEAT_CWD" "$VSID" "$bad"
  sentinel_state present 'scope or command mismatch must preserve goal grant'
done
goal_arm
goal_prompt '继续'
probe_sid allow "$FEAT_CWD" "$VSID" "$goal_command"
goal_arm
goal_prompt '改成另一个功能'
probe_sid deny "$FEAT_CWD" "$VSID" "$goal_command"
goal_prompt '继续'
probe_sid deny "$FEAT_CWD" "$VSID" "$goal_command"
goal_arm
old_ts=$(date -v-2H +%Y%m%d%H%M 2>/dev/null || date -d '-2 hours' +%Y%m%d%H%M)
touch -t "$old_ts" "$VAUTH_DIR/$VSID"
goal_prompt '状态'
probe_sid deny "$FEAT_CWD" "$VSID" "$goal_command"
goal_prompt '完成并合并 MR !123'
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 123 --repo forge.example.invalid/team/project --auto-merge=false --yes'
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 123 --repo https://forge.example.invalid/team/project --auto-merge=false --yes --sha 0123456789012345678901234567890123456789'

# A corrupted or lost invalidation epoch cannot become a valid goal grant.
goal_arm
printf 'newer-prompt\n' >"$VAUTH_DIR/$VSID.epoch"
probe_sid deny "$FEAT_CWD" "$VSID" "$goal_command"
goal_arm
rm -f "$VAUTH_DIR/$VSID.epoch"
probe_sid deny "$FEAT_CWD" "$VSID" "$goal_command"

# Two concurrent calls share one goal use, not two independent approvals.
goal_arm
for n in 1 2; do
  jq -nc --arg s "$VSID" --arg w "$FEAT_CWD" --arg c "$goal_command" '{session_id:$s,cwd:$w,tool_input:{command:$c}}' \
    | TMPDIR="$tmp" bash "$GUARD" >"$tmp/goal-contender-$n" &
  if [ "$n" = 1 ]; then contender_one=$!; else contender_two=$!; fi
done
wait "$contender_one"; wait "$contender_two"
allowed=0; denied=0
for n in 1 2; do
  if grep -q '"permissionDecision":"deny"' "$tmp/goal-contender-$n"; then denied=$((denied+1))
  elif grep -q 'systemMessage' "$tmp/goal-contender-$n"; then allowed=$((allowed+1)); fi
done
if [ "$allowed" = 1 ] && [ "$denied" = 1 ] && [ ! -f "$VAUTH_DIR/$VSID" ]; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL concurrent consumers must release exactly one goal use' >&2
fi

# Force revoke between consume and rearm. The wrapper only pauses the actual
# filesystem rename of this disposable grant; no platform merge is executed.
mkdir "$tmp/race-bin"
REAL_MV=$(command -v mv)
export REAL_MV
cat >"$tmp/race-bin/mv" <<'RACE_MV'
#!/usr/bin/env bash
"$REAL_MV" "$@" || exit $?
case "${2:-}" in
  "$RACE_SENT".used.*)
    : >"$RACE_REACHED"
    for ((i=0;i<200;i++)); do
      [ -f "$RACE_RESUME" ] && exit 0
      sleep 0.05
    done
    exit 1
    ;;
esac
RACE_MV
chmod +x "$tmp/race-bin/mv"
goal_prompt '批量合并 2'
export RACE_SENT="$VAUTH_DIR/$VSID" RACE_REACHED="$tmp/race-reached" RACE_RESUME="$tmp/race-resume"
jq -nc --arg s "$VSID" --arg w "$FEAT_CWD" '{session_id:$s,cwd:$w,tool_input:{command:"gh pr merge 123 --merge"}}' \
  | PATH="$tmp/race-bin:$PATH" TMPDIR="$tmp" bash "$GUARD" >"$tmp/race-output" &
race_pid=$!
for ((i=0;i<200;i++)); do [ -f "$RACE_REACHED" ] && break; sleep 0.05; done
if [ -f "$RACE_REACHED" ]; then
  goal_prompt '停止'
  : >"$RACE_RESUME"
  wait "$race_pid"
  if grep -q '"permissionDecision":"deny"' "$tmp/race-output" && [ ! -f "$RACE_SENT" ]; then
    pass=$((pass+1))
  else fail=$((fail+1)); echo 'FAIL revoke during consume must deny and prevent batch resurrection' >&2; fi
else
  : >"$RACE_RESUME"; wait "$race_pid"
  fail=$((fail+1)); echo 'FAIL race harness never reached consume' >&2
fi

# Goal grants take the same post-consume invalidation path without batch rearm.
# A revoke or unresolved scope change arriving in that window must deny even
# though the prompt hook sees no sentinel to remove or mark suspended.
for invalidation in '停止' '改成另一个功能'; do
  goal_arm
  epoch_before=$(cat "$RACE_SENT.epoch")
  rm -f "$RACE_REACHED" "$RACE_RESUME"
  jq -nc --arg s "$VSID" --arg w "$FEAT_CWD" --arg c "$goal_command" '{session_id:$s,cwd:$w,tool_input:{command:$c}}' \
    | PATH="$tmp/race-bin:$PATH" TMPDIR="$tmp" bash "$GUARD" >"$tmp/goal-race-output" &
  race_pid=$!
  for ((i=0;i<200;i++)); do [ -f "$RACE_REACHED" ] && break; sleep 0.05; done
  if [ -f "$RACE_REACHED" ]; then
    goal_prompt "$invalidation"
    : >"$RACE_RESUME"
    wait "$race_pid"
    if [ "$epoch_before" != "$(cat "$RACE_SENT.epoch")" ] \
      && grep -q '"permissionDecision":"deny"' "$tmp/goal-race-output" \
      && [ ! -f "$RACE_SENT" ] \
      && ! compgen -G "$RACE_SENT.used.*" >/dev/null; then
      pass=$((pass+1))
    else
      fail=$((fail+1)); printf 'FAIL goal invalidation during consume must deny without residual grant: %s\n' "$invalidation" >&2
    fi
  else
    : >"$RACE_RESUME"; wait "$race_pid"
    fail=$((fail+1)); echo 'FAIL goal race harness never reached consume' >&2
  fi
done

# --- Multi-ID target-goal grants (OE-1.3: TC-SEC-01..03 + Batch 1a edges) ----
goal_cmd_for() {
  printf 'gh pr merge %s --repo forge.example.invalid/team/project --merge --match-head-commit 0123456789012345678901234567890123456789' "$1"
}

# TC-SEC-01 + TC-1A-EDGE-01: arm 123 and 124; consume 123; replay 123 denied;
# unauthorized 125 denied; cross-repo, cross-platform, and unsupported commands
# using unconsumed 124 are all denied without burning 124; valid 124 succeeds
# once and removes the sentinel.
goal_prompt '完成并合并 PR #123 #124'
out_partial=$(jq -nc --arg s "$VSID" --arg w "$FEAT_CWD" --arg c "$(goal_cmd_for 123)" \
  '{session_id:$s,cwd:$w,tool_input:{command:$c}}' | TMPDIR="$tmp" bash "$GUARD")
if ! printf '%s' "$out_partial" | grep -q '"permissionDecision":"deny"' \
  && printf '%s' "$out_partial" | grep -q 'systemMessage' \
  && [ -s "$VAUTH_DIR/$VSID" ] \
  && jq -e '.ids == ["124"] and .state == "active"' "$VAUTH_DIR/$VSID" >/dev/null 2>&1; then
  pass=$((pass+1))
else
  fail=$((fail+1)); echo "FAIL multi-goal first consume 123 must leave 124 active, got: $out_partial / $(cat "$VAUTH_DIR/$VSID" 2>/dev/null)" >&2
fi
probe_sid deny "$FEAT_CWD" "$VSID" "$(goal_cmd_for 123)"
probe_sid deny "$FEAT_CWD" "$VSID" "$(goal_cmd_for 125)"
for edge_bad in \
  'gh pr merge 124 --repo forge.example.invalid/team/other --merge' \
  'glab mr merge 124 --repo https://other-forge.example.invalid/team/project --auto-merge=false --yes' \
  'glab mr merge 124 --repo https://forge.example.invalid/team/project --merge' \
  'gh pr merge 124 --repo forge.example.invalid/team/project --auto-merge=false --yes' \
  'gh api --method PUT repos/team/project/pulls/124/merge' \
  'curl -X PUT https://forge.example.invalid/repos/team/project/pulls/124/merge' \
  'gh pr merge 124 --repo forge.example.invalid/team/project --merge --delete-branch' \
  'gh pr merge 124 --repo forge.example.invalid/team/project --merge; echo done'; do
  probe_sid deny "$FEAT_CWD" "$VSID" "$edge_bad"
  if [ -s "$VAUTH_DIR/$VSID" ] && jq -e '.ids == ["124"] and .state == "active"' "$VAUTH_DIR/$VSID" >/dev/null 2>&1; then
    pass=$((pass+1))
  else
    fail=$((fail+1)); echo "FAIL boundary violation burned or altered unspent 124: $edge_bad" >&2
  fi
done
probe_sid allow "$FEAT_CWD" "$VSID" "$(goal_cmd_for 124)"
sentinel_state absent 'multi-goal deleted after last remaining ID 124 consumed'
probe_sid deny "$FEAT_CWD" "$VSID" "$(goal_cmd_for 124)"

# Short multi-ID directives without PR/MR (and habit-typed PR on a glab repo or
# MR on a gh repo) work with either closed CLI as long as --repo matches origin.
goal_prompt '合并 123 124'
goal_prompt '状态'
probe_sid allow "$FEAT_CWD" "$VSID" "$(goal_cmd_for 123)"
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 124 --repo https://forge.example.invalid/team/project --auto-merge=false --yes'
sentinel_state absent 'short multi-ID without PR/MR consumed across gh/glab for matching origin'

goal_prompt '完成并合并 PR #123 #124'
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 123 --repo https://forge.example.invalid/team/project --auto-merge=false --yes'
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 124 --repo https://forge.example.invalid/team/project --auto-merge=false --yes'
sentinel_state absent 'PR wording does not block glab when origin matches'

# Legacy single-target `merge` and `批量合并 N` remain completely unchanged.
goal_prompt 'merge'
probe_sid allow "$FEAT_CWD" "$VSID" 'gh pr merge 999 --squash'
sentinel_state absent 'legacy bare merge still releases one merge without --repo'
goal_prompt '批量合并 2'
probe_sid allow "$FEAT_CWD" "$VSID" 'gh pr merge 801 --squash'
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 802 --auto-merge=false --yes'
sentinel_state absent 'legacy batch merge 2 still releases two merges without --repo'

# glab multi-MR target-goal path (!123 !124).
goal_prompt '完成并合并 MR !123 !124'
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 124 --repo https://forge.example.invalid/team/project --auto-merge=false --yes'
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 124 --repo https://forge.example.invalid/team/project --auto-merge=false --yes'
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 123 --repo https://forge.example.invalid/team/project --auto-merge=false --yes'
sentinel_state absent 'glab multi-MR consumed out of order and deleted'

# TC-SEC-02 (a): partial consumption preserves original arming mtime (does not
# refresh TTL); neutral prompt keeps remaining IDs and mtime; expiry invalidates
# remaining IDs.
goal_prompt '完成并合并 PR #123 #124'
arm_ts=$(date -v-30M +%Y%m%d%H%M 2>/dev/null || date -d '-30 minutes' +%Y%m%d%H%M)
touch -t "$arm_ts" "$VAUTH_DIR/$VSID"
cp -p "$VAUTH_DIR/$VSID" "$tmp/multi-arm-ref"
probe_sid allow "$FEAT_CWD" "$VSID" "$(goal_cmd_for 123)"
if [ -s "$VAUTH_DIR/$VSID" ] \
  && [ ! "$VAUTH_DIR/$VSID" -nt "$tmp/multi-arm-ref" ] \
  && [ ! "$tmp/multi-arm-ref" -nt "$VAUTH_DIR/$VSID" ]; then
  pass=$((pass+1))
else
  fail=$((fail+1)); echo 'FAIL partial consumption must preserve original arming mtime' >&2
fi
goal_prompt '继续'
if [ -s "$VAUTH_DIR/$VSID" ] \
  && [ ! "$VAUTH_DIR/$VSID" -nt "$tmp/multi-arm-ref" ] \
  && jq -e '.ids == ["124"]' "$VAUTH_DIR/$VSID" >/dev/null 2>&1; then
  pass=$((pass+1))
else
  fail=$((fail+1)); echo 'FAIL neutral prompt after partial consume must keep remaining IDs and mtime' >&2
fi
exp_ts=$(date -v-65M +%Y%m%d%H%M 2>/dev/null || date -d '-65 minutes' +%Y%m%d%H%M)
touch -t "$exp_ts" "$VAUTH_DIR/$VSID"
probe_sid deny "$FEAT_CWD" "$VSID" "$(goal_cmd_for 124)"

# TC-SEC-02 (b): revocation or unknown prompt arriving mid-consume on a grant
# that still has a remainder must deny the in-flight command AND destroy the
# remaining IDs.
for invalidation in '停止' '改成另一个功能'; do
  goal_prompt '完成并合并 PR #123 #124 #125'
  probe_sid allow "$FEAT_CWD" "$VSID" "$(goal_cmd_for 123)"
  epoch_before=$(cat "$RACE_SENT.epoch" 2>/dev/null || true)
  rm -f "$RACE_REACHED" "$RACE_RESUME"
  jq -nc --arg s "$VSID" --arg w "$FEAT_CWD" --arg c "$(goal_cmd_for 124)" '{session_id:$s,cwd:$w,tool_input:{command:$c}}' \
    | PATH="$tmp/race-bin:$PATH" TMPDIR="$tmp" bash "$GUARD" >"$tmp/multi-race-output" &
  race_pid=$!
  for ((i=0;i<200;i++)); do [ -f "$RACE_REACHED" ] && break; sleep 0.05; done
  if [ -f "$RACE_REACHED" ]; then
    goal_prompt "$invalidation"
    : >"$RACE_RESUME"
    wait "$race_pid"
    if [ "$epoch_before" != "$(cat "$RACE_SENT.epoch" 2>/dev/null)" ] \
      && grep -q '"permissionDecision":"deny"' "$tmp/multi-race-output" \
      && [ ! -f "$RACE_SENT" ] \
      && ! compgen -G "$RACE_SENT.used.*" >/dev/null \
      && ! compgen -G "$RACE_SENT.rearm.*" >/dev/null; then
      pass=$((pass+1))
    else
      fail=$((fail+1)); printf 'FAIL multi-goal invalidation during consume must deny and destroy remainder: %s\n' "$invalidation" >&2
    fi
    probe_sid deny "$FEAT_CWD" "$VSID" "$(goal_cmd_for 125)"
  else
    : >"$RACE_RESUME"; wait "$race_pid"
    fail=$((fail+1)); echo 'FAIL multi-goal race harness never reached consume' >&2
  fi
done

# TC-SEC-02 (c): two concurrent requests for the SAME ID (124) on a multi-ID
# grant release 124 at most once while leaving 125 intact.
goal_prompt '完成并合并 PR #124 #125'
for n in 1 2; do
  jq -nc --arg s "$VSID" --arg w "$FEAT_CWD" --arg c "$(goal_cmd_for 124)" '{session_id:$s,cwd:$w,tool_input:{command:$c}}' \
    | TMPDIR="$tmp" bash "$GUARD" >"$tmp/multi-same-$n" &
  if [ "$n" = 1 ]; then c1=$!; else c2=$!; fi
done
wait "$c1"; wait "$c2"
same_allow=0; same_deny=0
for n in 1 2; do
  if grep -q '"permissionDecision":"deny"' "$tmp/multi-same-$n"; then same_deny=$((same_deny+1))
  elif grep -q 'systemMessage' "$tmp/multi-same-$n"; then same_allow=$((same_allow+1)); fi
done
if [ "$same_allow" = 1 ] && [ "$same_deny" = 1 ] \
  && [ -s "$VAUTH_DIR/$VSID" ] \
  && jq -e '.ids == ["125"]' "$VAUTH_DIR/$VSID" >/dev/null 2>&1; then
  pass=$((pass+1))
else
  fail=$((fail+1)); echo "FAIL concurrent same-ID consumers: allow=$same_allow deny=$same_deny sent=$(cat "$VAUTH_DIR/$VSID" 2>/dev/null)" >&2
fi
probe_sid allow "$FEAT_CWD" "$VSID" "$(goal_cmd_for 125)"
sentinel_state absent 'remaining 125 consumed after same-ID race'

# TC-1A-EDGE-02: two concurrent requests for DIFFERENT IDs (124 and 125) on
# ["123","124","125"], deterministically overlapped inside consumer 1's rearm
# window (<=250ms, well within the 1s lock budget), must BOTH succeed and BOTH
# removals must persist (leaving only ["123"]).
mkdir -p "$tmp/conc-bin"
REAL_TOUCH=$(command -v touch)
REAL_FIND=$(command -v find)
export REAL_TOUCH REAL_FIND
cat >"$tmp/conc-bin/touch" <<'CONC_TOUCH'
#!/usr/bin/env bash
if [ "${1:-}" = "-r" ] && [ -n "${CONC_REACHED:-}" ] && [ ! -f "$CONC_REACHED" ]; then
  : >"$CONC_REACHED"
  for ((i=0;i<25;i++)); do
    if [ -f "${CONC_SECOND_AT_GATE:-}" ]; then
      sleep 0.03
      break
    fi
    sleep 0.02
  done
fi
exec "$REAL_TOUCH" "$@"
CONC_TOUCH
cat >"$tmp/conc-bin/find" <<'CONC_FIND'
#!/usr/bin/env bash
if [ -n "${CONC_REACHED:-}" ] && [ -f "$CONC_REACHED" ] && [ -n "${CONC_SECOND_AT_GATE:-}" ] && [ ! -f "$CONC_SECOND_AT_GATE" ]; then
  : >"$CONC_SECOND_AT_GATE"
fi
exec "$REAL_FIND" "$@"
CONC_FIND
chmod +x "$tmp/conc-bin/touch" "$tmp/conc-bin/find"
goal_prompt '完成并合并 PR #123 #124 #125'
rm -f "$tmp/conc-reached" "$tmp/conc-second-at-gate"
export CONC_REACHED="$tmp/conc-reached" CONC_SECOND_AT_GATE="$tmp/conc-second-at-gate"
jq -nc --arg s "$VSID" --arg w "$FEAT_CWD" --arg c "$(goal_cmd_for 124)" '{session_id:$s,cwd:$w,tool_input:{command:$c}}' \
  | PATH="$tmp/conc-bin:$PATH" TMPDIR="$tmp" bash "$GUARD" >"$tmp/conc-diff-124" &
pid124=$!
for ((i=0;i<100;i++)); do [ -f "$CONC_REACHED" ] && break; sleep 0.01; done
jq -nc --arg s "$VSID" --arg w "$FEAT_CWD" --arg c "$(goal_cmd_for 125)" '{session_id:$s,cwd:$w,tool_input:{command:$c}}' \
  | PATH="$tmp/conc-bin:$PATH" TMPDIR="$tmp" bash "$GUARD" >"$tmp/conc-diff-125" &
pid125=$!
wait "$pid124"; wait "$pid125"
unset CONC_REACHED CONC_SECOND_AT_GATE REAL_TOUCH REAL_FIND
if ! grep -q '"permissionDecision":"deny"' "$tmp/conc-diff-124" \
  && grep -q 'systemMessage' "$tmp/conc-diff-124" \
  && ! grep -q '"permissionDecision":"deny"' "$tmp/conc-diff-125" \
  && grep -q 'systemMessage' "$tmp/conc-diff-125" \
  && [ -s "$VAUTH_DIR/$VSID" ] \
  && jq -e '.ids == ["123"]' "$VAUTH_DIR/$VSID" >/dev/null 2>&1; then
  pass=$((pass+1))
else
  fail=$((fail+1))
  echo "FAIL concurrent distinct-ID (124, 125) lost removal or false-denied: 124=$(cat "$tmp/conc-diff-124") 125=$(cat "$tmp/conc-diff-125") sent=$(cat "$VAUTH_DIR/$VSID" 2>/dev/null)" >&2
fi
probe_sid deny "$FEAT_CWD" "$VSID" "$(goal_cmd_for 124)"
probe_sid deny "$FEAT_CWD" "$VSID" "$(goal_cmd_for 125)"
probe_sid allow "$FEAT_CWD" "$VSID" "$(goal_cmd_for 123)"
sentinel_state absent 'remaining 123 consumed after concurrent 124+125'

# TC-SEC-03: default-branch --ff-only <unreviewed_sha> and -h/--help are denied
# before grant consumption, preserving a multi-ID target-goal grant intact.
goal_prompt '完成并合并 PR #123 #124'
probe_sid deny "$MAIN_CWD" "$VSID" 'git merge --ff-only 0123456789012345678901234567890123456789'
probe_sid deny "$FEAT_CWD" "$VSID" 'gh pr merge 123 --repo forge.example.invalid/team/project --merge --help'
probe_sid deny "$FEAT_CWD" "$VSID" 'gh pr merge 124 --repo forge.example.invalid/team/project --merge -h'
if [ -s "$VAUTH_DIR/$VSID" ] && jq -e '.ids == ["123","124"] and .state == "active"' "$VAUTH_DIR/$VSID" >/dev/null 2>&1; then
  pass=$((pass+1))
else
  fail=$((fail+1)); echo 'FAIL TC-SEC-03 checks altered multi-ID grant' >&2
fi
probe_sid allow "$FEAT_CWD" "$VSID" "$(goal_cmd_for 123)"
probe_sid allow "$FEAT_CWD" "$VSID" "$(goal_cmd_for 124)"
sentinel_state absent 'TC-SEC-03 preserved both IDs for subsequent valid merges'

# Closed-schema fail-closed checks on malformed target-goal JSON (both id+ids,
# duplicate ids, empty ids, >10 ids containing 123, trailing newline in sibling
# id or repo — each probed with an otherwise-valid command for 123 and asserting
# DENY_TEXT_MR rather than DENY_TEXT_GOAL so schema rejection is pinned directly).
for bad_json in \
  '{"kind":"target-goal","state":"active","id":"123","ids":["123","124"],"repo":"forge.example.invalid/team/project","family":"gh"}' \
  '{"kind":"target-goal","state":"active","ids":["123","123"],"repo":"forge.example.invalid/team/project","family":"gh"}' \
  '{"kind":"target-goal","state":"active","ids":[],"repo":"forge.example.invalid/team/project","family":"gh"}' \
  '{"kind":"target-goal","state":"active","ids":["123","2","3","4","5","6","7","8","9","10","11"],"repo":"forge.example.invalid/team/project","family":"gh"}' \
  '{"kind":"target-goal","state":"active","ids":["123","124\n"],"repo":"forge.example.invalid/team/project","family":"gh"}' \
  '{"kind":"target-goal","state":"active","id":"123","repo":"forge.example.invalid/team/project\n","family":"gh"}'; do
  goal_arm
  printf '%s\n' "$bad_json" >"$VAUTH_DIR/$VSID"
  out_bad=$(jq -nc --arg s "$VSID" --arg w "$FEAT_CWD" --arg c "$(goal_cmd_for 123)" \
    '{session_id:$s,cwd:$w,tool_input:{command:$c}}' | TMPDIR="$tmp" bash "$GUARD")
  if printf '%s' "$out_bad" | grep -q '"permissionDecision":"deny"' \
    && printf '%s' "$out_bad" | grep -q '没有可核验的有效执行额度'; then
    pass=$((pass+1))
  else
    fail=$((fail+1)); echo "FAIL malformed target-goal JSON must fail schema validation (DENY_TEXT_MR): $bad_json -> $out_bad" >&2
  fi
done

# Partial-rearm failure (touch -r fails): current authorized ID 123 still
# releases once with an explicit rearm-dropped notice, while remaining 124 is
# fail-closed dropped (never published with a fresh timestamp).
mkdir -p "$tmp/fail-touch-bin"
cat >"$tmp/fail-touch-bin/touch" <<'FAIL_TOUCH'
#!/usr/bin/env bash
exit 1
FAIL_TOUCH
chmod +x "$tmp/fail-touch-bin/touch"
goal_prompt '完成并合并 PR #123 #124'
out_rearm_fail=$(jq -nc --arg s "$VSID" --arg w "$FEAT_CWD" --arg c "$(goal_cmd_for 123)" \
  '{session_id:$s,cwd:$w,tool_input:{command:$c}}' | PATH="$tmp/fail-touch-bin:$PATH" TMPDIR="$tmp" bash "$GUARD")
if ! printf '%s' "$out_rearm_fail" | grep -q '"permissionDecision":"deny"' \
  && printf '%s' "$out_rearm_fail" | grep -q '因剩余额度写回失败' \
  && [ ! -f "$VAUTH_DIR/$VSID" ]; then
  pass=$((pass+1))
else
  fail=$((fail+1)); echo "FAIL partial-rearm failure must warn and drop remainder: $out_rearm_fail / $(cat "$VAUTH_DIR/$VSID" 2>/dev/null)" >&2
fi
probe_sid deny "$FEAT_CWD" "$VSID" "$(goal_cmd_for 124)"

unset RACE_SENT RACE_REACHED RACE_RESUME REAL_MV

# A help probe merges nothing, so it must never consume a grant. Observed: an
# agent added --auto-merge=false to `glab mr merge --help` to pass the spelling
# check, the probe consumed the one-shot grant, and the real merge was denied.
# Earlier cases leave epoch files for this session; clear them so each probe
# meets a valid grant rather than an epoch mismatch (which also denies).
rm -f "$VAUTH_DIR/$VSID.epoch" "$VAUTH_DIR/$VSID.grant-epoch"
for help_cmd in 'glab mr merge --help --auto-merge=false' 'glab mr merge 123 -h --auto-merge=false --yes' \
                'gh pr merge 45 --merge --help' 'gh pr merge --squash -h'; do
  varm
  probe_sid deny "$FEAT_CWD" "$VSID" "$help_cmd"
  sentinel_state present "help probe kept the grant: $help_cmd"
done
varm
reason_help=$(jq -nc --arg c 'glab mr merge --help --auto-merge=false' --arg w "$FEAT_CWD" --arg s "$VSID" \
  '{tool_input:{command:$c},cwd:$w,session_id:$s}' | TMPDIR="$tmp" bash "$GUARD")
if printf '%s' "$reason_help" | grep -q 'glab help mr merge'; then pass=$((pass+1)); else
  fail=$((fail+1)); echo 'FAIL help denial must name the non-merge help form' >&2; fi
rm -f "$VAUTH_DIR/$VSID"
# A value-taking flag swallows a following --help: the command still merges.
varm
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 123 -m --help --auto-merge=false --yes'
sentinel_state absent 'a --help message value is a real merge and consumes the grant'
probe allow "$FEAT_CWD" 'glab help mr merge'
probe allow "$FEAT_CWD" 'gh help pr merge'
# A help probe compounded with a real merge denies the whole command and keeps
# the grant; a quoted --help message value is masked and stays a real merge.
varm
probe_sid deny "$FEAT_CWD" "$VSID" 'glab mr merge 123 --auto-merge=false --yes && glab mr merge --help'
sentinel_state present 'help compounded with a merge keeps the grant'
rm -f "$VAUTH_DIR/$VSID"
varm
probe_sid allow "$FEAT_CWD" "$VSID" 'glab mr merge 123 -m "--help" --auto-merge=false --yes'
sentinel_state absent 'a quoted --help message is a real merge and consumes the grant'
# Without any grant a help probe is denied and creates no grant.
rm -f "$VAUTH_DIR/$VSID"
probe_sid deny "$FEAT_CWD" "$VSID" 'gh pr merge 45 --merge --help'
sentinel_state absent 'a help probe without a grant creates nothing'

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
probe_sid deny "$REL_CWD" "rel-sid-1" 'gh pr merge --squash'
probe_sid deny "$REL_CWD" "rel-sid-2" 'curl -X PUT https://api.github.com/repos/acme/demo/pulls/12/merge'
probe_sid deny "$REL_CWD" "rel-sid-3" 'git push origin HEAD:release'
probe_sid deny "$REL_CWD" "rel-sid-4" 'git merge feat'
# `cd` into a sub-repo whose origin/HEAD is unset while hook cwd has origin/HEAD=main
# must keep the sub-repo's unresolved-origin fallback (denying `trunk`).
UNSET_SUB="$tmp/unset-sub"
git init -q -b feat "$UNSET_SUB"
git -C "$UNSET_SUB" config user.email t@example.com
git -C "$UNSET_SUB" config user.name t
git -C "$UNSET_SUB" commit -q --allow-empty -m init
git -C "$UNSET_SUB" remote add origin "$REL_REMOTE"
probe_sid deny "$FEAT_CWD" "rel-sid-5" "cd $UNSET_SUB && git push origin HEAD:trunk"

if [ "$fail" -ne 0 ]; then
  echo "test_guard_merge_authorization: FAIL pass=$pass fail=$fail" >&2
  exit 1
fi
echo "test_guard_merge_authorization_ok pass=$pass"
