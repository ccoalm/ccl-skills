# Stop decisions and worktree lifetime

## Scope and failure analysis

Gate design and implementation, L2 shared-gate. Base 029835c4.
Acceptance-source lookup: found in the repair scope below. Preserve approval,
stop and status limits, bounded retries and safe teardown. No new authority,
host configuration, background removal or session launcher.

A synthetic sorter repair exposes two failures. A matching quote can turn
an instruction into a reservation. Closing with only an edit can omit a
requested check. Separately, moving a Git subprocess leaves the host dependent
on its original directory. Removing it can prevent any later hook from starting.
The tests pinned the old exemption and exercised quote provenance without
checking the meaning of positive instructions. They did not run a subsequent
hook. These are recurring, interacting contract, state and lifecycle gaps.

On the baseline a direct local test request quoted as a reservation ended
silently. An absent quote drew a correction. A bare permission claim and an
edit-only close were silent. A labelled claim got a decision reminder, then
a re-stop without tools, but only a formatting hint after an unrelated read.
The same shell hook started in an existing directory and failed before launch
with errno 2 in a missing one. This does not identify a specific historical hook.

## Design and owners

- Use the existing Stop reader, user records and atomic turn claims. Check
  provenance and require evidence of a limit or reserved decision in the
  quote. A quality issue can hold a dependent operation without assigning
  its resolution to a human. Route doubtful quotes to a decision recheck.
- For a direct request to run tests in the current Codex turn, compare
  the final report with the requested check. Recheck missing results and
  unsupported permission claims even without delivery history. Tell the
  agent to inspect actual results first, preserve real refusals, and do only
  authorized, outstanding work. A reported result is not proof of execution.
  Reuse the existing retry for unresolved cases even after unrelated tools.
  No new claim type, permission check, command execution or model call.
- Keep worktree-isolation authoritative for teardown. Stop cannot prove
  release from reported paths. Always withhold removal commands and
  require retention while occupied or uncertain. The owner must move the persistent host
  and verify subsequent execution outside, or retain responsibility in a
  private task record outside the tree until release. At recovery read
  the existing plan or accepted handoff with path, branch, tip, owner
  and release condition. Without acceptance the original owner retains
  the pending item. Recheck identity,
  integration, occupants, locks, dirt and ignored outputs before removal.
  Check branch and registration afterwards. PostToolUse and startup guidance
  must agree. A timer, a child cd and a last-turn promise prove no release.
- Python owns parsing, the continuation workflow and agent context own
  feedback, testing-strategy owns replay, and code-review checks both gates.
  No change to the model, shell interface, permission guards or CI workflow.
  A generic task parser or autonomous deletion would exceed the evidence.
  The hook does no removal or process scans. Timeout proves nothing.
  If integration is uncertain or safe branch deletion refuses, retain
  and report the remainder. Never force. No new storage schema. Roll back the coupled scripts and rules together.

## Safety and quality

1. Users control requests, generated text may misstate a limit, and path
   names, reported cwd and transcript entries can be stale.
2. Mistakes can stall work, repeat side effects or lose a live directory.
3. Only actual instructions and platform state establish authority. Use
   host and process state and fresh Git and platform evidence for cleanup.
4. A quoted tool result cannot grant authority. A different command cwd
   must not release the host cwd. Exercise both controls.

No business data or rendered client changes. Observe Stop JSON and real
process exits with synthetic input. Never echo prompts. Check bounded reads,
one claim per stage and the existing five-second timeout. Preserve real
refusals, retry recovery and explicit scope limits. Wrongly allowing a
close or recommending removal while occupied blocks delivery.

## Case register and sequencing

Use the synthetic shell and Git fixtures in hooks/test_proposed_next.py.
Run the cases before implementation, fix, then rerun the complete module.

| ID | Layer and input | Expected verdict | Baseline |
| --- | --- | --- | --- |
| A | Unit and shell, positive quote or generic quality gate | decision recheck | fail |
| B | Shell, direct tests and edit-only close or unsupported wait | recheck without new authority | fail |
| C | Integration, unresolved claim after unrelated read then repeated stop | one retry then quiet | fail |
| D | Controls, true reservation, stop, status, successful test record, separate turn | quiet for satisfied cases | pass-existing |
| E | Shell, missing turn or unsafe claim state | nonblocking advisory on first claim failure | pass-existing |
| B2 | Codex report of passing tests without execution | recheck | fail |
| F2 | Missing or stale cwd, child cd, final-step promise, PostToolUse and startup | require verified host release | fail |
| F | Git and hook, occupied path or descendant | retain and name owner and release condition | fail |
| G | Process smoke, read back task, release then integrated non-squash removal | hook runs outside, tree and local branch gone | gap |

Run python3 hooks/test_proposed_next.py, the affected shell parity tests,
python3 scripts/check-spec-references.py ., make eval-routing, make test,
the heavy regression lane and the shared-skill, evidence and Git checks.
Use disposable files for mutation and exploratory timing. No live workspace
deletion. The host smoke covers hook execution, not model compliance.
Review this design before edits. Self-review and independent cross-family
review precede challenge on the corrected candidate. Review later fixes
as a delta. Track results in this round's evidence. Follow PR CI separately.
No release or deployment.

Design self-review covers A–G in this plan only. The spec reference check
passed. Baseline shell replay and the cwd pair above establish the failure
before new automated cases. Narrow matching can miss paraphrases or
overreact to quoted content. Preserve unknowns and cap reminders.

Design review disposition at 2a0fd37a. Both high-priority gaps are covered
by the unconditional release rule and private recovery path above. E, F2,
B2 and G specify timeout, parity and branch outcomes. Scope direct test
detection to Codex rollout evidence. Other hosts share quote and teardown
rules while retaining their own turn and retry behavior.
