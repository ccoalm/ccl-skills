#!/usr/bin/env bash
# PreToolUse reminder — the last code review must cover what the pull request
# carries (Bash tool only).
#
# WHY: code-review's completion walk (references/development-completion.md,
# "Before a pull request or a ready report") requires every implementation change
# made after the last conclusive pass to be covered — by the challenge that
# follows the review, by one delta pass on the post-challenge fixes, or by
# the agent's own disposition with test evidence — never left to a human reviewer. The rule was stated, and an agent still committed a post-review test
# and opened the merge request with the delta unreviewed. What was missing is a
# firing point AT the transition, not more text: this hook fires on the command
# that opens, readies or merges a pull/merge request and compares HEAD with the
# local receipt review_gate.py writes after each conclusive review.
#
# Coverage is not disposition: a review that returned findings covers HEAD as
# well as one that passed. The reminder stays quiet only for a passed receipt
# covering HEAD; a completion checkpoint (`--mode complete`) that disposes the
# findings records a passed receipt. Every reminder names the receipt path it
# read, so results saved elsewhere are not mistaken for that receipt.
#
# NON-BLOCKING by design: the receipt cannot tell an evidence-only commit from a
# code change, and a deny or ask would hand the decision to a human, which the
# walk forbids. The reminder names the unreviewed commits so the agent can run
# the renewed review; it never fails the command.
#
# NOT a security boundary: obfuscated spellings (eval, subshells, raw REST or
# GraphQL calls) are out of scope, the same declared class as the other
# pull-request hooks here. A push to a branch that already has an open pull
# request is not detected either: nothing in the command says one exists.
#
# Degrade semantics (hooks/AGENTS.md): jq or git missing, cwd not a repository,
# unreadable receipt → stay silent, never break Bash.

set -f
input=$(cat)

command -v jq >/dev/null 2>&1 || exit 0
command -v git >/dev/null 2>&1 || exit 0

unset fields fields_read hf_cmd hf_cwd
fields=$(printf '%s' "$input" 2>/dev/null | jq -rs '
  def trim_nl($n): if endswith("\n") then (if $n == 0 then null else .[:-1] | trim_nl($n - 1) end) else . end;
  select(length == 1) | .[0] | select(type == "object")
  | [(.tool_input.command // ""), (.cwd // "")]
  | select(all(.[]; type == "string" and length <= 65536
      and (split("\u0000") | length) < 2))
  | map(trim_nl(16)) | select(all(.[]; type == "string"))
  | "hf_cmd=\(.[0] | @sh) hf_cwd=\(.[1] | @sh) fields_read=1"' 2>/dev/null)
fields_read=""
case "$fields" in *' fields_read=1') eval "$fields" ;; esac

if [ -n "$fields_read" ]; then cmd=$hf_cmd; else
  cmd=$(printf '%s' "$input" | jq -r '.tool_input.command // empty' 2>/dev/null)
fi
[ -z "$cmd" ] && exit 0

# Same unwrap-then-mask as remind-post-merge-cleanup.sh, so a mention inside a
# commit message or a title cannot trigger the reminder.
masked=$(printf '%s' "$cmd" | sed -E \
  -e 's/"([^"[:space:];|&<>()]*)"/\1/g' \
  -e "s/'([^'[:space:];|&<>()]*)'/\\1/g" \
  -e 's/"[^"]*"/QUOTED/g' \
  -e "s/'[^']*'/QUOTED/g")

# Judged per command segment: `gh pr create --help; gh pr create --fill` still
# opens a pull request in its second segment.
pr_op='gh[[:space:]]([^&|;]*[[:space:]])?pr[[:space:]]+(create|ready|merge)([[:space:]]|$)|glab[[:space:]]([^&|;]*[[:space:]])?mr[[:space:]]+(create|new|merge|accept)([[:space:]]|$)|glab[[:space:]]([^&|;]*[[:space:]])?mr[[:space:]]+update([^&|;]*[[:space:]])--ready([[:space:]]|$)'
segments=$(printf '%s\n' "$masked" | tr ';&|' '\n\n\n')
printf '%s\n' "$segments" | grep -E "$pr_op" \
  | grep -Ev -- '(^|[[:space:]])(-h|--help)([[:space:]]|$)' | grep -q . || exit 0

# A segment that moves HEAD before any pull-request operation in the same
# command (commit, rebase, reset...) makes the HEAD this hook sees stale by the
# time that operation runs; a move after the last one does not.
moves_head=$(printf '%s\n' "$segments" | awk \
  -v op="$pr_op" \
  -v mv='git[[:space:]]([^&|;]*[[:space:]])?(commit|merge|rebase|reset|cherry-pick|am|pull|revert|checkout|switch)([[:space:]]|$)' \
  -v help='(^|[[:space:]])(-h|--help)([[:space:]]|$)' \
  '$0 ~ mv { moved = 1 } $0 ~ op && $0 !~ help && moved { m = 1 } END { print m + 0 }')

if [ -n "$fields_read" ]; then cwd=$hf_cwd; else
  cwd=$(printf '%s' "$input" | jq -r '.cwd // empty' 2>/dev/null)
fi
[ -n "$cwd" ] && [ -d "$cwd" ] || cwd=$(pwd)
# The review that counts is the one of the worktree in which the pull-request
# command itself starts. The helper follows `cd`, groups and variables in the text
# of the command and evaluates nothing.
run_dir=$(printf '%s' "$input" |
  python3 "$(dirname "$0")/host-input.py" command-directory "$pr_op" "$cwd" 2>/dev/null)
if [ -n "$run_dir" ]; then
  [ -d "$run_dir" ] && cwd=$run_dir
else
  # No answer: a folder it cannot follow, quotes it cannot read, or no Python.
  # Then a leading `cd <dir> &&` counts, else the folder of the call. A quoted
  # directory is read from the original command, since masking replaced it.
  lead_dir=$(printf '%s' "$cmd" | sed -nE \
    -e 's/^[[:space:]]*cd[[:space:]]+"([^"$`\\]+)"[[:space:]]*&&.*/\1/p' \
    -e "s/^[[:space:]]*cd[[:space:]]+'([^']+)'[[:space:]]*&&.*/\\1/p" | head -n 1)
  [ -n "$lead_dir" ] || lead_dir=$(printf '%s' "$masked" | sed -nE 's/^[[:space:]]*cd[[:space:]]+([^;&|[:space:]]+)[[:space:]]*&&.*/\1/p')
  if [ -n "$lead_dir" ]; then
    case "$lead_dir" in
      /*) [ -d "$lead_dir" ] && cwd="$lead_dir" ;;
      *) [ -d "$cwd/$lead_dir" ] && cwd="$cwd/$lead_dir" ;;
    esac
  fi
fi

# No repository-supplied executable (fsmonitor, pager) runs from this hook.
g() { git -c core.fsmonitor=false --no-pager -C "$cwd" "$@"; }

# True when HEAD differs from the reviewed commit only by integrating the
# target (Gerrit's TRIVIAL_REBASE and MERGE_FIRST_PARENT_UPDATE change kinds,
# narrowed to the path-disjoint case). With the reviewed paths being the files
# the reviewed commit changed since it met the target: the target changed none
# of them since then, HEAD holds exactly the reviewed version of each, and
# every other path in HEAD is exactly the target's. That is what a clean merge
# of the target or a conflict-free rebase onto it produces; a resolved
# conflict, an edit in a merge, an extra commit, another merged branch or a
# relocated edit is not. Only tree entries are compared with plumbing, so no
# file content is read, no index is written and no diff configuration or
# repository program applies. The target is the remote default branch; without
# one, with a promisor remote (a missing tree would be fetched), or on any git
# error nothing is exempt. Whether the integrated result works is CI's
# question, not this review's.
integration_only() {
  local target fork base path
  local -a paths=() others=()
  [ -z "$(g config --get-regexp '^(extensions\.partialclone|remote\..*\.promisor)$' 2>/dev/null)" ] || return 1
  target=$(g symbolic-ref -q refs/remotes/origin/HEAD 2>/dev/null) || return 1
  fork=$(g merge-base "$reviewed" "$target" 2>/dev/null) || return 1
  base=$(g merge-base "$head" "$target" 2>/dev/null) || return 1
  while IFS= read -r -d '' path; do
    paths+=(":(top,literal)$path")
    others+=(":(top,literal,exclude)$path")
  done < <(g diff-tree -r -z --name-only --no-renames "$fork" "$reviewed" 2>/dev/null)
  g diff-tree -r --quiet "$fork" "$base" -- "${paths[@]}" 2>/dev/null || return 1
  g diff-tree -r --quiet "$reviewed" "$head" -- "${paths[@]}" 2>/dev/null || return 1
  g diff-tree -r --quiet "$base" "$head" -- ':(top)' "${others[@]}" 2>/dev/null
}

git_dir=$(g rev-parse --absolute-git-dir 2>/dev/null) || exit 0
head=$(g rev-parse --verify -q 'HEAD^{commit}' 2>/dev/null) || exit 0
receipt="$git_dir/ccl-code-review/last-review.json"

walk='code-review development-completion "Before a pull request or a ready report"'
if [ ! -f "$receipt" ] || [ -L "$receipt" ]; then
  note="⚠️ No finished code review was found for this worktree."
  message="⚠️ No finished code review was found for this worktree (looked in ${receipt}), and this command opens, readies or merges a pull request. A review result saved somewhere else does not count, because it does not show that its findings were dealt with; open it and read status and next_action. If this change touches code or executable tests, run the review yourself first, following ${walk}; do not hand it to a human reviewer. If it really needs no review (for example, documentation only and not a shared-skill change), say why in your report."
else
  unset receipt_fields receipt_read hf_reviewed hf_clean hf_mode hf_status hf_at hf_informal hf_snapshot
  receipt_fields=$(jq -rs '
    def trim_nl($n): if endswith("\n") then (if $n == 0 then null else .[:-1] | trim_nl($n - 1) end) else . end;
    def opt_empty($v): [$v // empty] | if length == 0 then "" elif (.[0] | type) == "boolean" then (.[0] | tostring) else .[0] end;
    def opt_q($v): ($v // "?") | if type == "boolean" then tostring else . end;
    select(length == 1) | .[0] | select(type == "object")
    | [opt_empty(.head), opt_empty(.worktree_clean), opt_q(.mode), opt_q(.status), opt_q(.recorded_at),
       (if .host == "orca" or (.runner == "review_diff" and .host != "local") then "informal" else "" end), (.snapshot == true | tostring)]
    | select(all(.[]; type == "string" and length <= 65536
        and (split("\u0000") | length) < 2))
    | map(trim_nl(16)) | select(all(.[]; type == "string"))
    | "hf_reviewed=\(.[0] | @sh) hf_clean=\(.[1] | @sh) hf_mode=\(.[2] | @sh) hf_status=\(.[3] | @sh) hf_at=\(.[4] | @sh) hf_informal=\(.[5] | @sh) hf_snapshot=\(.[6] | @sh) receipt_read=1"' "$receipt" 2>/dev/null)
  receipt_read=""
  case "$receipt_fields" in *' receipt_read=1') eval "$receipt_fields" ;; esac
  if [ -n "$receipt_read" ]; then
    reviewed=$hf_reviewed
    clean=$hf_clean
    mode=$hf_mode
    status=$hf_status
    at=$hf_at
    informal=$hf_informal
    snapshot=$hf_snapshot
  else
    reviewed=$(jq -r '.head // empty' "$receipt" 2>/dev/null)
    clean=$(jq -r '.worktree_clean // empty' "$receipt" 2>/dev/null)
    mode=$(jq -r '.mode // "?"' "$receipt" 2>/dev/null)
    # The host rides on the status read, so the fallback starts no extra jq.
    status=$(jq -r 'if .host == "orca" or (.runner == "review_diff" and .host != "local") then "informal:" + (.status // "?" | tostring) elif .snapshot == true then "snapshot:" + (.status // "?" | tostring) else .status // "?" end' "$receipt" 2>/dev/null)
    snapshot=false
    informal=""
    case "$status" in informal:*) informal=informal; status=${status#informal:} ;; snapshot:*) snapshot=true; status=${status#snapshot:} ;; esac
    at=$(jq -r '.recorded_at // "?"' "$receipt" 2>/dev/null)
  fi
  printf '%s' "$reviewed" | grep -Eq '^[0-9a-f]{40,64}$' || exit 0
  # A diff-first review not run with --host local (an Orca worker, or a receipt
  # from before the host was recorded) cannot show that the reviewer read the
  # change, so its pass is not a formal one.
  covered=0
  if [ "$moves_head" = 0 ] && [ "$clean" = "true" ]; then
    if [ "$reviewed" = "$head" ]; then
      covered=1
    else
      reviewed_tree=$(g rev-parse -q --verify "${reviewed}^{tree}" 2>/dev/null || true)
      head_tree=$(g rev-parse -q --verify "${head}^{tree}" 2>/dev/null || true)
      if [ -n "$reviewed_tree" ] && [ "$reviewed_tree" = "$head_tree" ]; then covered=1; fi
      if [ "$covered" = 0 ] && integration_only; then covered=1; fi
    fi
  fi
  # A snapshot covers the commit even while its checkout changes. Never
  # run a configured filter, hook or submodule helper to check that checkout.
  snapshot_dirty=0
  if [ "$snapshot" = true ] && [ "$covered" = 1 ]; then
    GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 g config --get-regexp '^filter\.' >/dev/null 2>&1
    filters=$?
    if [ "$filters" != 1 ] ||
       ! changes=$(GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 g -c core.hooksPath=/dev/null --no-optional-locks status --porcelain --untracked-files=all --ignore-submodules=all 2>/dev/null) ||
       [ -n "$changes" ]; then
      covered=0
      snapshot_dirty=1
    fi
  fi
  # Coverage is not disposition: a review that returned findings covers HEAD as
  # well as one that passed. Only a passed receipt stays quiet; a completion
  # checkpoint that disposes the findings records a passed one.
  if [ "$covered" = 1 ] && [ "$status" = "passed" ] && [ -z "$informal" ]; then
    exit 0
  fi
  short_reviewed=$(printf '%.12s' "$reviewed")
  short_head=$(printf '%.12s' "$head")
  if [ "$covered" = 1 ]; then
    note="⚠️ The last code review covers the current HEAD but did not pass."
    if [ -n "$informal" ]; then
      situation="This review was not run with --host local (it ran on the Orca host, or before the host was recorded), so nothing shows that the reviewer read the diff, and it does not count as a formal pass. Run it again with --host local. "
    elif [ "$status" = "findings" ]; then
      situation="The pull request is about to be opened, readied or merged with findings still open. First check each finding against the actual call path. Fix the confirmed ones: the challenge that runs next covers fixes made after the review; for a fix made after the challenge, use a test that fails before it and passes after, or refute the finding from the source. If anything outside the exemptions changed after the challenge (documents that affect behavior count), collect the fixes and run one delta review of those fixes only. If that delta review has already run, do not send its findings back to a reviewer; settle them with a test that fails first and then passes, or refute them from the source. If every finding is refuted from the source, run --mode complete as the code-review staged contract describes; when it succeeds, the review record says passed. "
    else
      situation="The review record does not say how the review ended, so nothing shows that it was finished. Open the review result, read status and next_action, and run the review again if needed. "
    fi
    verdict="but it ended with ${status}, not passed."
    [ -n "$informal" ] && verdict="but it was not run with --host local, so it is not a formal review."
    message="⚠️ Code review check: the last review recorded in ${receipt} (${mode}, ${status}, ${at}) covers the current HEAD ${short_head}, ${verdict}
${situation}Follow ${walk}. While a P0/P1 is still open, do not report the change as ready and do not hand it to a human reviewer."
  elif [ "$moves_head" = 1 ]; then
    detail="This command changes HEAD (commit, rebase, reset or similar) and then opens, readies or merges the pull request, so nothing can show that the new commits were reviewed. Split it: commit first, then have a review cover the new HEAD."
  elif [ "$snapshot_dirty" = 1 ]; then
    detail="The review covers only the commit, and the worktree now has other changes or cannot be confirmed clean. Commit the changes, then review again as the completion procedure describes."
  elif [ "$reviewed" = "$head" ]; then
    detail="The worktree had uncommitted changes during the review, and HEAD has not moved since. Confirm that what you are submitting now is exactly those changes."
  elif g merge-base --is-ancestor "$reviewed" "$head" 2>/dev/null; then
    commits=$(g log --oneline --no-decorate -n 20 "${reviewed}..${head}" 2>/dev/null)
    stat=$(g diff --stat "$reviewed" "$head" 2>/dev/null | tail -n 1)
    detail="These commits were made after the review (up to 20 are listed):
${commits}
${stat}"
    [ "$clean" = "true" ] || detail="${detail}
(The worktree also had uncommitted changes during the review. If these commits are those changes, their content may already have been reviewed; check them one by one.)"
  else
    detail="The current HEAD no longer contains the reviewed commit ${short_reviewed} (after a rebase, an amend or a branch switch), so nothing shows that the current code was reviewed."
  fi
  if [ "$covered" != 1 ]; then
    note="⚠️ The last code review does not cover the current HEAD."
    message="⚠️ Code review check: the last finished review recorded in ${receipt} (${mode}, ${status}, ${at}) covers ${short_reviewed}, but HEAD is now ${short_head}.
${detail}
Follow ${walk}:
- High-risk changes and skill extraction follow their own gates, not the steps below. A change that deletes or migrates data, or touches authentication or billing, is high-risk even without a risk label.
- If implementation code changed after the review and the challenge has not run, run the challenge yourself on the fixed version.
- In everyday development, once the review and the challenge have both run, do not call a reviewer again. Settle each finding yourself: a fix with a test that fails first and then passes, a refutation from the source, or a recorded deferral with its reason.
- If anything changed after the challenge, collect those fixes, whatever their severity, and run one delta review of them, with --base at the commit the challenge reviewed. Documents that affect behavior count; the cases listed at the end of this reminder do not. That review is the last one: mark any P0/P1 that is still open as blocking in the report and the pull request. A deferral with only a reason does not settle a P0/P1.
- Behavior or scope added after the challenge is a new change: run review and challenge again for that part.
- Do not hand the change to a human reviewer, and do not say that HEAD has been reviewed.
You can ignore this reminder when only review record files were added, or when everyday development changed only documents, changelogs or comments that do not affect agent or runtime behavior (skill text, agent instructions, prompts and runbooks do affect it). When everyday development changed only tests, run check_test_delta.py as the completion procedure describes. You can skip another review only if it proves that, between the challenged commit and the current HEAD, the tests still run, were only strengthened, and pass; deleting, skipping or loosening an assertion is not strengthening. If it did not run, failed or could not decide, review again."
  fi
fi

jq -nc --arg r "$message" --arg n "$note" \
  '{hookSpecificOutput:{hookEventName:"PreToolUse",additionalContext:$r},systemMessage:$n}'
exit 0
