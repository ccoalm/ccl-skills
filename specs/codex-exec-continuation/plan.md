# Stop recheck on Codex code-mode transcripts

Written before any hook, test or skill edit, after the extraction charter and
target-output map were recorded in per-host scratch. Step 3 and the review
fixes were added before the challenge.

## Problem and evidence

`proposed-next-stop.sh` runs `hooks/host-input.py proposed-next` on `Stop`.
It rechecks a stop when the final message declares a next action, waits on the
user, asks permission after edits, or ends a delivery without a
`proposed-next:` line. Whether a session is a delivery comes from the
transcript summary: a completed `product-rd-workflow` load, an earlier handoff
line, or the continuation contract shown in tool output.

Newer Codex releases run tools in code mode. A tool call is recorded as
`response_item` `custom_tool_call` named `exec`, whose input is a script
(`await tools.apply_patch(...)`, `await tools.exec_command({...})`). The same
transcript also records each finished tool action as `event_msg` with
`payload.type == "item_completed"`:

- `item.type == "FileChange"`: `changes` maps each absolute path to
  `{type, unified_diff, move_path}`; `status` is `completed` only when the patch
  applied.
- `item.type == "CommandExecution"`: `command` is the argv
  (`["/bin/bash", "-lc", "<command>"]`), `cwd` is a `file://` URL,
  `aggregated_output` the command's output, `exit_code`, `status`.

The summary parser reads only top-level `apply_patch` and
`exec_command`/`shell_command` calls, so on a code-mode transcript the edit
paths, completed skill reads and contract visibility are always empty.

Offline replay of four real code-mode stops from one repair session (private
material, not committed): the installed hook and the unchanged repository hook
print nothing for all four, including a final message that asks whether to push and
open the MR after the fix was committed locally. In that session one patch was
denied by a `PreToolUse` hook and one applied; only the applied one has a
`FileChange` event, so the structured events are an exact record of applied
edits. The session completed a chunked read of `defect-diagnosis/SKILL.md`.

Separately, the session stopped because the dispatch prompt ended with an
ambiguous instruction to keep the results local for review. The worker read
`defect-diagnosis` Phase B (fix, test, review, push and MR in the same
delivery) but took the instruction as a no-push limit under the next bullet.

## Change

1. **Structured Codex events** (`summarize`). Read `event_msg`
   `item_completed` records:
   - `FileChange` with `status == "completed"`: every key of `changes` plus
     each non-empty `move_path` joins the edit paths, resolved against the
     current `cwd`.
   - `CommandExecution` with `status == "completed"` and `exit_code == 0`:
     when `command` is `[<shell>, "-lc" | "-c", <string>]` with a known shell,
     the string goes through the existing `skill_reads` check (literal
     `cat`/`sed -n A,Bp` of a `skills/<name>/SKILL.md` byte-identical to the
     hook's own package) with `aggregated_output` as the output body; the same
     line-by-line comparison and coverage bitmap decide completion. Any other
     shape of a command that names `SKILL.md`, a command directory that is
     not a local path, and a successful command whose output is missing or
     truncated stay unverifiable, never completed. The output also feeds
     contract visibility.
   - Edit paths come only from applied patches. A shell command that writes
     files is not an edit path on any Codex path, before or after this change.
   - The `exec` script text is not parsed: the structured events carry the
     executed result, and a script can contain calls that never ran.
2. **Repair deliveries are deliveries** (`delivery_eligible`). A completed
   `defect-diagnosis` load plus at least one edit path inside the session `cwd`
   (never when `cwd` is the filesystem root) makes the stop eligible. Temp
   directories are not excluded: a project may live under one, and scratch
   files outside the project are already outside `cwd`. Edits alone, with no
   delivery owner, stay quiet as today. Eligibility is session-wide, like a
   `product-rd-workflow` load or an earlier handoff line. Every existing guard is unchanged: once per user
   turn, `stop_hook_active`, no granted authority.
3. **What counts as a push limit.** The only precondition for pushing a feature
   branch and opening or updating its MR/PR is passing local verification
   (required reviews conclusive, known defects and review findings handled, the
   repository's required local checks actually passing, results matching the
   candidate). A bare "don't push
   yet" means wait for that, and a condition the user names (their own review,
   a time) is waited for; "keep the results local" or "leave it for review" means
   keep the worktree. Only an explicit no-push-at-all for the task, or
   diagnosis only, stops at local. Merge and direct default-branch pushes stay
   with the user.
   - Canonical text: `agent-context/session-policy.md`, the "you only asked me
     to investigate" clause.
   - Pointers only: the bootstrap Authorization line (`explicit limits`),
     `defect-diagnosis` Phase B (`per session-policy`, "no push at all"),
     `product-rd-workflow` `pre-final-continuation-gate.md`, and `code-review`
     `development-completion.md` (review alone does not meet the push
     precondition).
   - `NOT_BLOCKERS` (shown in every recheck) carries the same reading, since
     that is the surface an agent sees at the stop.
   - `multi-agent-delegation` dispatch step: implementing briefs carry a
     `push_scope` field.

## Known limits

- A code-mode script can read a skill file and drop the result before the
  model sees it; the completed command still carries the output, so the read
  is credited. Correlating each nested result with the script's returned output
  is not attempted. The effect is a reminder that fires, or a first-edit replan
  checkpoint that does not, after a deliberate read-and-discard.
- A session whose `cwd` is one checkout while its edits land in a sibling
  worktree gets no delivery eligibility from those edits. This delivery
  assumes the observed Orca worker shape, where `cwd` is the worktree being
  edited. The decision recheck after edits keeps its existing rule and counts
  edits anywhere.
- "Keep the changes local" and similar wording reads as keeping the worktree,
  not as a push limit; the requester set that reading. A request that states no
  push at all for the task still stops at local.
- Shell-command writes are not edit paths (see step 1).

## Validation

- RED first: new synthetic code-mode cases in `hooks/test_proposed_next.py`
  (unlabelled repair report blocks; push/MR permission ask gets the decision
  recheck; no-edit question answer stays quiet; labelled stop unchanged;
  failed patch and unverifiable read never count).
- Private replay of the four stops: the unlabelled report and the permission
  ask now fire.
- Section 8b pins in `test_ai_coding_implementation_gates.sh` for the
  push-limit texts.
- `make test`, `check-ccl-skills.sh`, `git diff --check`, shared-surface gate.
- Dual-track review and challenge through `extraction_review_gate.sh`;
  results and dispositions in `evidence/validation.md`.
