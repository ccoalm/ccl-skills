#!/usr/bin/env bash
# PostToolUse reminder — post-merge worktree/branch cleanup (Bash tool only).
#
# WHY: worktree-isolation teardown requires cleaning the source worktree + local
# branch + remote branch immediately after an AUTHORIZED merge. That rule was
# prose-only and recurrently skipped — stale worktrees/branches pile up locally
# and someone has to sweep them later. The content already exists in the skill;
# what was missing is a FIRING mechanism at the moment cleanup becomes due. This
# hook is that mechanism: right after a platform merge command it injects an
# advisory reminder + the current worktree list + the exact cleanup commands.
#
# NON-BLOCKING by design: PostToolUse runs AFTER the tool (the merge already
# happened, so there is nothing to deny), and a hard block would wrongly trip on
# a permanent/integration source branch (a dev→main promotion source must NOT be
# deleted). So this only reminds; it never fails the command.
#
# NOT a security boundary: obfuscated merges (eval/subshell/interpreter -e) are
# out of scope, the same declared class as guard-merge-authorization.sh. This
# catches the ROUTINE direct spellings — which is all an advisory needs.
#
# ACCEPTED best-effort residuals (risk-owner accepted; do NOT chase these with
# more string heuristics — inferring "a real, completed merge" from an open-ended
# command + freeform tool output is structurally non-convergent). The reminder's
# own TEXT is the real safety net: it leads with "confirm that the merge has really completed; a
# merge that was only authorized/queued/failed does NOT count", so a stray fire
# is a no-op for a correctly-behaving agent, not a destructive action.
#   - MISS: raw REST / GraphQL / curl merges are not detected (only the CLI
#     subcommands are). The CLI is the near-universal agent merge path.
#   - MISS: squash-merge cleanup is surfaced by the reminder text's integration check,
#     not auto-detected (consistent with the skill's squash-conservative stance).
#   - FALSE FIRE (rare): a non-merge command that literally spells an unquoted
#     `glab mr merge` / `gh pr merge` (e.g. `echo glab mr merge`, `true # gh pr
#     merge`) — a command-word parser would be needed to kill these and that is
#     the non-convergent path we are avoiding.
#   - FALSE FIRE (rare): a failed CLI merge whose result carries no recognized
#     failure signal (no nonzero exit code / is_error, and unrecognized error
#     text) — mitigated by the verify-first reminder text.
#
# Degrade semantics (per hooks/AGENTS.md): jq missing → emit nothing (exit 0);
# any internal issue → stay silent rather than disrupt the session. The reminder
# is a helpful nudge, never load-bearing enforcement, so silent degrade is safe.

set -f
input=$(cat)

# jq absent: cannot safely parse/emit — degrade to no reminder (never break Bash).
command -v jq >/dev/null 2>&1 || exit 0

unset fields fields_read hf_cmd hf_fail hf_resp hf_cwd
fields=$(printf '%s' "$input" 2>/dev/null | jq -rs '
  def trim_nl($n): if endswith("\n") then (if $n == 0 then null else .[:-1] | trim_nl($n - 1) end) else . end;
  def fail_flag($r):
    if ($r | type) == "object" then
      ((($r.exit_code // $r.returncode // $r.exitCode // 0) | tostring) as $ec
       | if (($ec | test("^-?[0-9]+$")) and $ec != "0") or ($r.is_error == true) or ($r.interrupted == true)
         then "fail" else "" end)
    else "" end;
  def bounded_resp($v):
    ($v // "")
    | if type == "string" then (if length <= 65536 then . else null end)
      elif (type == "number" or type == "boolean") then tostring
      else (tostring | if length <= 65536 then . else null end) end;
  select(length == 1) | .[0] | select(type == "object")
  | [(.tool_input.command // ""), fail_flag(.tool_response // {}), bounded_resp(.tool_response), (.cwd // "")]
  | select(all(.[]; type == "string" and length <= 65536
      and (split("\u0000") | length) < 2))
  | map(trim_nl(16)) | select(all(.[]; type == "string"))
  | "hf_cmd=\(.[0] | @sh) hf_fail=\(.[1] | @sh) hf_resp=\(.[2] | @sh) hf_cwd=\(.[3] | @sh) fields_read=1"' 2>/dev/null)
fields_read=""
case "$fields" in *' fields_read=1') eval "$fields" ;; esac

if [ -n "$fields_read" ]; then cmd=$hf_cmd; else
  cmd=$(printf '%s' "$input" | jq -r '.tool_input.command // empty' 2>/dev/null)
fi
[ -z "$cmd" ] && exit 0

# Mask quoted prose spans (commit messages / MR titles) so a mere MENTION like
# `git commit -m "revert glab mr merge"` cannot trigger the reminder. Same
# two-step unwrap-then-mask as guard-merge-authorization.sh (single-word quoted
# values keep their content; whitespace-bearing prose becomes QUOTED).
masked=$(printf '%s' "$cmd" | sed -E \
  -e 's/"([^"[:space:];|&<>()]*)"/\1/g' \
  -e "s/'([^'[:space:];|&<>()]*)'/\\1/g" \
  -e 's/"[^"]*"/QUOTED/g' \
  -e "s/'[^']*'/QUOTED/g")

# Detect ONLY the high-confidence CLI merge subcommands: `glab mr merge/accept`
# and `gh pr merge`, matched on the MASKED command (quoted prose is QUOTED, so a
# commit-message mention like `git commit -m "revert glab mr merge"` can't trip;
# global flags between tool and subcommand — `gh -R owner/repo pr merge`,
# `glab --hostname h mr accept` — are tolerated via the [^&|;]* intra-segment
# span). We deliberately DO NOT match raw REST paths (merge_requests|pulls/<n>/
# merge), GraphQL mutation names, or curl: matching those tokens anywhere in an
# open-ended command recurrently false-fired on non-merge commands (issue-body
# `-f body=` values, echoed docs, `git log --grep`), and an advisory that cries
# wolf gets ignored. Raw-API / GraphQL / curl merges are an ACCEPTED best-effort
# NON-fire — `glab mr merge` / `gh pr merge` is the near-universal agent merge
# path, and the human-readable cleanup rule in worktree-isolation
# references/merge-and-teardown.md + bootstrap covers EVERY merge path
# regardless of this reminder.
# `gh help pr merge` / `glab help mr merge` print help (the merge guard's help
# denial points there). Remove only those literal invocations, never a prefix,
# so a real merge before or after them in the same command still matches.
masked=$(printf '%s' "$masked" | sed -E \
  's/(glab|gh)[[:space:]]+help[[:space:]]+(mr|pr)[[:space:]]+(merge|accept)([[:space:]]|$)/ /g')
printf '%s' "$masked" | grep -Eq \
  'glab[[:space:]]([^&|;]*[[:space:]])?mr[[:space:]]+(merge|accept)([[:space:]]|$)|gh[[:space:]]([^&|;]*[[:space:]])?pr[[:space:]]+merge([[:space:]]|$)' \
  || exit 0

# `... merge --help` / `-h` shows help, it does not merge.
printf '%s' "$masked" | grep -Eq -- '(^|[[:space:]])(-h|--help)([[:space:]]|$)' && exit 0

# Suppress unless the merge actually COMPLETED now — the reminder recommends a
# destructive `git push origin --delete` (NOT refused for an un-integrated
# branch), so a premature fire (scheduled auto-merge, or a failed merge) must not
# nudge cleanup of un-merged work. Best-effort defense-in-depth; the reminder
# TEXT is the primary safety (it leads with "confirm that the merge has really completed; a merge
# that was only authorized/queued/failed does NOT count").

# (1) Structured failure signal from the tool result, when the host provides one
#     (exit code / is_error / interrupted). Harmless no-op when absent.
if [ -n "$fields_read" ]; then fail_struct=$hf_fail; else
  fail_struct=$(printf '%s' "$input" | jq -r '
    (.tool_response // {}) as $r
    | if ($r|type)=="object"
      then ( (($r.exit_code // $r.returncode // $r.exitCode // 0)|tostring) as $ec
             | if (($ec|test("^-?[0-9]+$")) and $ec!="0") or ($r.is_error==true) or ($r.interrupted==true)
               then "fail" else "" end )
      else "" end' 2>/dev/null)
fi
[ "$fail_struct" = "fail" ] && exit 0

if [ -n "$fields_read" ]; then resp=$hf_resp; else
  resp=$(printf '%s' "$input" | jq -r '(.tool_response // "") | tostring' 2>/dev/null)
fi

# (2) Scheduled / queued auto-merge (flags or response phrasing). Explicit
#     immediate override (--auto-merge=false) does NOT match the flag branch.
printf '%s' "$masked" | grep -Eq -- \
  '(--auto([[:space:]]|=true|$)|--auto-merge([[:space:]]|=true|$)|--when-pipeline-succeeds|--merge-when-pipeline-succeeds)' \
  && exit 0
printf '%s' "$resp" | grep -Eqi \
  'will be automatically merged|set to (be )?(auto-?)?merge|to be merged when|when the pipeline succeeds|when pipeline succeeds|scheduled to (be )?merge|auto-merge (is )?enabled|enabled auto-merge' \
  && exit 0

# (3) Failure phrases in freeform text (secondary; the structured signal above is
#     preferred and more reliable).
printf '%s' "$resp" | grep -Eqi \
  'CONFLICT|is not mergeable|cannot be merged|merge failed|not authorized|unauthorized|forbidden|permission denied|[^a-z]denied|not accessible|could not resolve|no such|not found|does not exist|HTTP [45][0-9][0-9]|exit (status|code) [1-9]|operation canceled|rate limit' \
  && exit 0

if [ -n "$fields_read" ]; then cwd=$hf_cwd; else
  cwd=$(printf '%s' "$input" | jq -r '.cwd // empty' 2>/dev/null)
fi
[ -n "$cwd" ] && [ -d "$cwd" ] || cwd=$(pwd)

# Best-effort worktree inventory so the reminder is actionable (agent sees the
# candidate paths/branches). Never fail if git is missing or cwd is not a repo.
wt=""
if command -v git >/dev/null 2>&1 && git -C "$cwd" rev-parse --git-dir >/dev/null 2>&1; then
  wt=$(git -C "$cwd" worktree list 2>/dev/null)
fi

# The text points at the canonical teardown section and carries the guards that
# must not be lost at this moment; a digest that drops any of them would
# out-vote the canonical rule the agent loaded earlier.
reminder="🧹 You ran a merge command, so the pull request's worktree and branch may need cleaning up. First confirm that the merge **has really completed**, using the criteria in the teardown section of worktree-isolation/references/merge-and-teardown.md: the platform shows the pull request merged at the current head SHA. A merge that was only authorized, only queued for auto-merge, or that failed does not count. Once it is confirmed, handle the remote copy of a temporary branch as authorized. If another session or process still uses the worktree, keep the local worktree and branch. The worktree this session works in does not count as in use; clean it up yourself. Then run the cleanup that applies:
  git -C <path> status --ignored -s  # run this before removing a worktree; it must exit 0. If it lists files, judge them by the cost of recreating them and move costly ones to the main checkout first
  <skills root>/worktree-isolation/scripts/worktree-self-cleanup.sh <path>  # the worktree this session works in: under Orca, run it right after the merge, and it closes this pane and removes the workspace 3 minutes after everything is done; on other hosts, make it the last command of this turn
  git worktree remove <path>        # other worktrees: without --force (a refusal for a dirty or unmerged worktree is the safety net)
  git branch -d <branch>            # not -D (a refusal for an unmerged branch is the safety net)
  git push origin --delete <branch> # the remote source branch: this cannot be undone, so confirm the merge first
  git worktree prune && git worktree list && git branch   # verify that all three are gone
Do not delete a source branch that stays in use after the merge (such as dev when dev is merged into main); judge by use, not by name. A squash merge leaves no ancestor to test, so keep the branch until the merge is confirmed. If a task that affects other systems (a migration, a deploy) is still running in the worktree, wait for it to finish before cleaning up."
if [ -n "$wt" ]; then
  reminder="${reminder}
Current worktrees (pick the source worktree that was just merged):
${wt}"
fi

# PostToolUse output contract: additionalContext feeds the reminder into the
# model's context (so the agent acts on it); systemMessage surfaces a short note
# to the user. Mirrors the plugin's existing hookSpecificOutput usage.
jq -nc --arg r "$reminder" \
  '{hookSpecificOutput:{hookEventName:"PostToolUse",additionalContext:$r},systemMessage:"🧹 Added a reminder to clean up after the merge."}'
exit 0
