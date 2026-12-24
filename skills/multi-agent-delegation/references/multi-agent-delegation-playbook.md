# Multi-Agent Delegation Playbook

`SKILL.md` covers every delegation from start to finish. This file adds three things you need only sometimes: what splitting work costs, how to land a diff that a worker wrote, that others consume or that is high-risk, and the edge cases of handing work to another session. The landing part starts before dispatch, so read it then.

## Is multi-agent worth the cost?

For the same task, several agents in parallel use about 3–10× the tokens of one agent, plus the time to coordinate them and combine their results. These are rough orders of magnitude, not cutoffs: model, context size, retries and tool output all move them.

Splitting pays when the work is broad: many independent questions, more material than one context can hold, or many complex tools and surfaces at once. Each agent explores in its own context and brings back only the findings, so yours stays clear. Building software usually has fewer truly independent parts than research does. When "parallel" tasks share state, contracts or an order, the breadth is not real, and one worker at a time is cheaper and safer.

What the public evidence says. Read every number as a sign of direction, not as a threshold:

- **Start with one agent.** Anthropic ("Building multi-agent systems: when and how to use them", 2026) advises adding agents only for a real constraint and where the results can be checked clearly. Google's agent-scaling study (2025) found that coordination helps little, or hurts, once a single agent already does well, and that every multi-agent setup did tens of percent worse on strictly sequential reasoning.
- **Split by context, not by role.** The same Anthropic guidance found that planner, implementer, tester and reviewer roles on one feature spend more tokens coordinating than working.
- **Actions carry decisions nobody wrote down.** Cognition ("Don't Build Multi-Agents", 2025) shows two workers producing pieces that do not fit, even in separate files, because neither could see what the other had decided.
- **Match effort to the task, and keep a hub.** Claude Code's guidance for agent teams starts at three to five teammates. Early versions of Anthropic's research system started dozens of subagents for simple questions, until its briefs said how much effort each kind of task deserves. In the scaling study, agents working in parallel with nobody checking them multiplied one agent's errors several times more than a hub that checked each return.

## Handoff-Style Delivery Recipe

Use this recipe when a worker wrote the diff, or when the diff touches something others consume: shared or generated artifacts, lockfiles, contracts, migrations. Your own changes stay in their normal workflow; a separate worktree or branch does not by itself bring them here. Your own changes going to a shared branch or MR come here only when `feature-risk-router` classifies the actual diff as high-risk or delegated-like. If the risk is unclear, ask `feature-risk-router`; do not classify it yourself.

Work in sequence unless, before dispatch, you have an ownership manifest with path globs that do not overlap, a list of generated artifacts, and independent verification for each slice. If overlap is possible, work in sequence.

1. **Set the lifecycle gate first.**
   - Before dispatch, name the lifecycle owner, implementation owner skill, test owner, review owner, and the branch or worktree boundary.
   - Create or update a handoff manifest somewhere the landing reviewer can inspect it: a task handoff file in the repository, a source-register row, the MR description, or a commit body. Its fields are `tier_artifact`, `review_pass_record`, `challenge_pass_record`, `verified_candidate` and `cleanup_proof`. A missing required field blocks landing.
   - Record the review tier before dispatch: deterministic checks only, a single independent review, or review plus challenge.
     - The lifecycle or risk owner and the owning review gate make this decision. `tier_artifact` points to what authorizes it, such as a review-table row or an owner skill's recorded decision, never to a bare statement. Do not copy the trigger table here.
     - If no review table covers a code, config or doc handoff, `feature-risk-router` supplies the artifact. If it cannot, keep the strictest tier and report the handoff as interim; do not land it.
     - A single independent review is allowed only when that artifact explicitly authorizes it for the actual diff, after deterministic checks pass. Use the artifact's own criteria for its labels. You cannot lower the tier by calling the slice routine, low-risk or reversible.
     - Shared-skill tiers belong entirely to `skill-extraction-workflow`. Routine local git and worktree cleanup follows `worktree-isolation`, unless the lifecycle or risk owner escalates it.
   - Say where the worker stops, for example "local commit plus report" or "pushed branch plus MR". Never leave it to infer that it may push or merge.
   - For parallel workers that write, list the paths each one owns before dispatch. Shared generated files, lockfiles, indexes, migrations and contract artifacts stay sequential.

2. **Keep workers in isolated scopes.**
   - Give each worker that writes its own worktree or clone and a named branch.
   - Tell it which files or surface it owns, which contracts are read-only, and which commands prove its slice.
   - Ask for a compact report: commit or diff ref, changed files, tests run, checks skipped, and owner skills invoked.
   - Before you integrate parallel work, confirm that each returned diff touches only the paths its worker owns. An undeclared shared or generated artifact forces sequential integration and review.

3. **Keep the review independent and bounded.**
   - The implementing worker's own report is not review evidence.
   - Run deterministic gates before any model review: clean diff and status, expected file scope, generated-artifact checks, tests, freshness against the current target, and whether a pipeline exists and how it stands.
   - Prefer a repeatable review script or wrapper to a broad repository review, so that you can rerun the same review after fixes. If no bounded wrapper is available, the review is inconclusive. Free-form output can advise you, but it is not conclusive evidence for landing.
   - Before you run the reviewer, decide how you will build the pass record:
     - the candidate: for a committed one, the head SHA from `git rev-parse HEAD`; for an uncommitted one, a content hash such as `git diff <base> | git hash-object --stdin`;
     - the changed files: from `git diff --name-only <base>..HEAD`, or the exact command for the uncommitted diff;
     - the exact review command, and a verdict and findings that can be parsed from the wrapper's output.
   - Review the whole landing candidate, not every small fix. Apply all findings in one batch. When both review and challenge are required, rerun both on the updated candidate before landing.
   - A review has passed only when the pass record proves all of these:
     - the command succeeded; an exit code alone is not enough;
     - the recorded SHA equals the committed head being landed, or the recorded diff hash equals the current uncommitted diff;
     - the output matches the wrapper's documented clean-pass token. For `code-review` that is JSON that decodes, with the expected `mode`, the harness-injected `lens_id` and `tool_identity`, and `findings: []`. A wrapper with no documented token is inconclusive;
     - there are no blocking findings;
     - the reviewer's packet held no untrusted outside text beside the diff, such as an issue or a spec from outside; a verdict tainted by such text never passes;
     - the recorded list of changed files, from `git diff --name-only <pinned-base>..<reviewed-sha>` or the exact uncommitted command, matches the candidate, and you check it again before landing.
   - Everything else is not a pass: empty, timed-out, partial, malformed, free-form or continuation-like output, a stale SHA or hash, a verdict other than approval, a missing file, or a diff that changed after the review.
   - If the review gives a spec-compliance verdict, the pass record also names the requirement text the reviewer received and what you verified yourself outside its packet (may be `none`). A run that saw only the diff cannot record a conclusive spec verdict.

4. **Land only reviewed refs.**
   - Do not push or merge until the required review conclusively approves; an inconclusive review leaves the ref unreviewed. If the lifecycle plan requires no review, record that before dispatch instead.
   - Before you push or merge, verify that the branch is based on the current target, or run the worktree freshness gate.
   - After the final conclusive review, record the head SHA of that exact candidate and land that commit. If the platform does the merge, or the merge can change content, record both the guard you used (source SHA or expected old oid) and proof after the merge that the landed tree contains only the reviewed changes: `git range-diff`, or a scoped `git diff` with no unexpected delta. A guard or matching parents alone prove nothing, because resolving a conflict can change content. Without both, the merge stays interim.
   - Check the CI definition separately from the run status. If a pipeline or required check exists, it must pass conclusively before landing.
   - Claiming "no CI" needs a captured platform artifact for this exact ref, such as API JSON or check results that show zero required checks or no pipeline definition. Your reading of path or branch filters is not proof, and neither is a missing local file. Pending, failed, no-runner, unexplained skipped, or human-explained-only skipped states do not count as "no CI". Before merging, the acceptance names the lifecycle or test owner and the verification commands that compensate, with their results.

5. **Clean up after integration.**
   - Once the reviewed ref has landed and is not interim, sync the target checkout. If it landed through a mutable source-branch merge without an atomic reviewed-ref guard, do not clean up yet; the branch is your evidence.
   - Every worktree removal below must run the pre-removal scan that the closeout section (`## Cleanup`) of `worktree-isolation/references/merge-and-teardown.md` requires: `git -C <worktree-path> status --ignored -s` must exit 0, and a failed scan counts as no scan. Copy costly gitignored outputs the worker produced (long-running results, collected data, trained artifacts) into the target checkout before removal and drop regenerable ones (dependencies, build and test outputs, caches, logs); a worktree that `git status` reports clean still loses its gitignored files on `git worktree remove`. Record the scan exit status and each kept or dropped entry in `cleanup_proof`.
   - For local-commit-only handoff, prefer a fast-forward or a merge that keeps the exact reviewed SHA.
     1. Sync or fetch the target checkout.
     2. Prove that the landed content matches the reviewed delta with `git range-diff`, or a scoped `git diff` that shows no unexpected delta, and that `git merge-base --is-ancestor <reviewed-sha> HEAD` passes there.
     3. Only then remove the isolated worktree and delete the local branch from the same checkout with `git branch -d`, not `-D`. There is no remote source branch to prune.
   - For a pushed branch or MR, check the platform's merge mode first. Squash, rebase, cherry-pick or any other rewrite takes the next bullet instead. If the branch has commits made after the review, review them first or keep the branch. Otherwise the reviewed branch tip must equal the recorded SHA and be an ancestor of the target:
     1. Sync the target checkout and verify that it contains the reviewed SHA.
     2. Re-fetch, and verify that the local source branch tip still equals the reviewed SHA.
     3. Remove the isolated worktree, then delete the local branch with `git branch -d` from that checkout.
     4. Confirm that the platform removed the remote source branch, or delete it explicitly.
     5. Run `git fetch --prune` and `git worktree prune`. Verify that `git worktree list` no longer shows the path and that the remote source branch is gone.
   - When a rewrite means ancestry cannot prove integration, get concrete proof before even a partial cleanup: the platform's merge state tied to the reviewed SHA, or a patch comparison (`git range-diff` or a scoped `git diff`) that shows the reviewed hunks on the target with no unexpected differences. By default, nothing is force-deleted: remove only the clean worktree, keep the local branch, and report `branch retained: non-ancestor integration`. Do not claim full cleanup unless `worktree-isolation` explicitly permits it for that merge mode.
   - If `git branch -d` fails, cleanup is unsafe and stops there. Do not force-delete to make it look complete.
   - If you cannot prove cleanup is safe, leave the worktree in place and report exactly what blocks it.

## Session Handoff

- What makes it a handoff is that ownership moves: the receiving session delivers the slice, and this session will not integrate its output. A worker or reviewer started in its own session (for example a review client run in an Orca session) whose result the controller uses stays a leaf worker, whatever launches it.
- A slice already in progress (commits on its branch, or a writer that may still be live) first goes through Manual transfer in `../../product-rd-workflow/references/pre-final-continuation-gate.md`; the receiver's full authority starts once its acceptance is recorded. A step not yet started skips that protocol only when no earlier offer or ownership record for it exists.
- Merging follows the user's authorization for this delivery, exactly as it would in this session: inherited when the user already authorized merge, otherwise left to the user.
- The brief carries the goal, where the plan and evidence are, `required_skills`, and every binding limit verbatim (the user's own words, and developer, repository or platform restrictions this session is under), and nothing more restrictive. A binding restriction that may not be disclosed to the receiving session keeps that slice in this session.
- Do not write "keep the worktree" into a brief to mean "stay in your own tree": the receiver will keep it even after integration. Say which trees it must not touch instead. Cleanup after integration follows `worktree-isolation` (`../../worktree-isolation/references/merge-and-teardown.md`, Cleanup), unless the user's own words keep the tree.

## Product-Agent Owners

The rules in `SKILL.md` are for workers you launch while developing. When a shipped product starts agents of its own, `llm-inference-integration` owns the rules:

- Fail-closed limits on starting agents, and leases with fencing: `../../llm-inference-integration/references/retrieval-agent-safety.md`.
- Which tools an agent sees and may use at runtime: `../../llm-inference-integration/references/agent-tool-dispatch.md`.
- Session state that must survive a restart, resume, fork, or outgrow the context window, and lease recovery: `../../llm-inference-integration/references/agent-session-persistence.md`.
