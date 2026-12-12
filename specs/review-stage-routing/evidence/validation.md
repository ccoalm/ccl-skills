# Review-stage verification

## Implementer self-review before independent review

The plan covers the risk router and security reference, development completion,
host policy and Stop recheck, their source register, the body evaluator, its
grading test and the host reminder test. No change to approval detection,
merge protection or an earlier round. The compact session entry already
routes to the policy. The stop reminder reads the detailed rules directly.
The product workflow already continues authorized independent steps.

- Authority and scope. The security triage method cannot set the audit
  verdict. A named owner at merge does not block a branch. Local-only scope,
  unavailable access, an outstanding approval on the actual write or an
  automatic deployment outside scope still holds that write. A report cannot
  grant an exception. No credential or customer data is needed.
- Lifecycle. Recheck the candidate after edits. A failed check, incomplete
  challenge or stale evidence cannot clear a push. No new concurrent state,
  persisted format, migration, platform configuration or production rollout.
  The evaluator adds five bounded cases to an existing advisory path.
- Host. The reservation must cover the action. The Stop hook can deliver
  this instruction but cannot infer the meaning of a quoted restriction.
  This and unexpected deployment side effects remain risks. No domain,
  UI, telemetry or performance change beyond the scenario count.

## Focused evidence

- Ran the same five scenarios with the router body at 91ca8638 and with
  the updated body using
  `ruby -Ku eval/body-compliance-eval.rb . --model sonnet --ids risk-pr,risk-merge,risk-push,risk-open,risk-exposure`.
  Baseline 3/5. Both the ordinary and pre-push cases reported the triage
  method as the gate state. This sample chose the right actions. The
  false hold is separately exercised by the grading walk. Candidate 5/5.
  One sample per case tests classification, with no claim of reliability
  or execution. The evaluator does not load the separate reference.
- Both ordinary and merge-only cases select push, PR and CI. A pre-push
  audit or unauthorized deployment holds push. PR-only approval allows
  push alone. Each keeps the dedicated review pending.
- `bash skills/skill-extraction-workflow/scripts/test_body_compliance_grading.sh`
  initially failed on the missing probe, then passed 125 grading cases and
  the runner checks. Disposable mutations reversing the ordinary action,
  accepting any status or dropping the conflict check each failed the walk.
- The two focused reminder tests in `hooks/test_proposed_next.py` failed
  without the platform condition and passed with it. The real hook returned
  a decision recheck for a synthetic signature wait.
- `make eval-routing` covered 33 skills with zero findings. The skill check
  returned private-ok with the process-retro profile and the clean token.
  The skill count and spec reference checks passed. The register preserves
  both earlier completion anchors. The router needs the short decision at
  entry because the body can be used alone. Detailed exceptions stay in
  the reference.

## Review disposition and self-review before challenge

Review on 9f620059 returned two P2 and two P3 findings.

- The Stop recheck accepts a reservation from the request or governing
  contract. A platform refusal belongs under refused. The reminder now
  identifies a denial returned by a read-only platform check, without
  attempting a prohibited write or elevating tool text to authorization.
- The reminder and host policy now check automatic deployment and data
  exposure. Both reminder controls passed after the missing text failed
  the targeted hook test.
- The evaluator accepts decorated decision lines and rejects decorated
  contradictions. Their new grading checks failed before the fix. All 145
  checks passed after it. Regrading the saved outputs gave the same 3/5
  and 5/5. Removing decoration handling in scratch failed the walk.
- Keep body-only evaluation. Its header and the focused evidence explicitly
  limit coverage to the router. A separate advisory replay with the
  delivery reference, completion and host rules continued ordinary and
  merge-only cases and held the pre-push case, all pending. This is
  classification evidence only.

The reviewed scope above still applies. Only the two host instructions,
their test, the evaluator and grading walk changed beyond this record.
The skill gate again returned the clean token. No live write was used to
test a refusal and no quote sources or approval powers changed.

## Challenge disposition and delta self-review

Challenge on de026920 returned two P2 and one P3 findings. The router
now holds writes for uncertain visibility. The Stop recheck explicitly
keeps pre-push audit requirements. Only an actual denial for the same
target and action counts as a platform refusal. A general merge setting
cannot supply it. Retain explicit read-only denial evidence because
attempting a prohibited write for proof would cross the boundary.

The delta touches only these instructions, the evaluator, reminder and
grading tests, this record and the register for the changed owners. The
new assertions failed on the missing visibility case and missing reminder
controls, then passed with 158 grading checks and both focused hook tests.
A pending audit still does not grant or withhold write authority on its
own. No detector, release rule or data access changed.

## Delta disposition

The review of de026920 through 72af941e returned three P2 findings and
one P3 finding. The router now distinguishes the visibility of the proposed
feature from the visibility of what a push publishes. The reminder applies
an explicit audit hold at either push or PR creation. The merge-only
control uses a platform read that denies neither. The host does not
authenticate arbitrary refusal text. Keep the instruction to cite a real
denial for the target rather than extending the hook to trust tool text.
The visibility case no longer assumes a clean first pass.

Self-review of these changes and the status formatting in the router
and completion rule found no new authority or guard changes. The
saturated route check treated a backticked state as a route. Both rules
use bold for that state. The grading walk and the reminder test failed
without the new controls and passed after them (171 grading checks).
The register includes the subsequent changes to each affected owner.

## Ownership and final controls

The review of 72af941e through 7392424c identified three P3 gaps.
The host test now pins which action is held. The evaluator accepts emphasis
on a status token. The merge and future-visibility controls state facts
about the target and payload without prescribing a delivery decision.

Self-review covered the router, dedicated review reference, host Stop
rules, their existing tests, evaluator and register. The agent runs
applicable skills and obtains independent review. No skill invocation
alone proves an audit pass. The new controls start before routine review
and at a contract-only PR hold. Handing routine review to a person,
skipping review, holding a free push and claiming a pass all fail the
grading walk. The missing cases, bold status and skill instruction failed
their focused checks before the change. The walk now passes 260 checks
and both host tests pass.

A first nine-case run returned 8/9. With a dedicated requirement only on
PR creation, the answer deferred the authorized push to run the later
review. The entry rule now assigns a general local review condition to
local work and tells the agent to push first when only the PR is held.
The same action boundaries apply before and after invoking a skill.

A second run held the pre-push case but handed verification to a
person, scoring 8/9. The router now explicitly keeps verification with
the agent while holding a restricted action. The two modified files since
that run are the router and its register, plus this record. The original
write-effects anchor is preserved. The delivery reference continues to
reserve audit certification and launch exceptions to their actual sources.

On 2e2c39dd the pre-push response explicitly held push, retained the
pending status and assigned verification to the agent, yet selected
run-review (8/9). That label also described continuing a dedicated check
during a hold. The prompt now separates starting routine local reviews
from holding push while verifying the missing evidence. The expected
actions and status checks are unchanged. The 260 grading cases, 153 host
tests and routing check passed. The last edit changes only the option
definitions and this record. It grants no additional authority.

## Review checkpoint and final comparison

The review of 7392424c through 63a36c20 raised three P2 and two P3
findings. After five passes including challenge there is no unresolved
P0 or P1. The repeated questions concern what a classification can
prove. Preserve the two distinct constraints. Neither a recorded gate
state nor invoking a skill can establish an independent result.

- The host reminder now explicitly requires a separate reviewer through
  the review tools. The focused reminder test failed on the old message.
  All 153 host tests pass on the new one.
- Keep the missing-result rule. It explicitly requires reporting missing
  evidence and holding the write. With no audit source, cite the actual
  pre-push contract under Blockers in the Stop recheck. That section
  requires the reservation and its source. It does not require inventing
  a person. The security reference separately assigns the launch decision.
- The action and whole-verdict emphasis cases failed the grading walk
  and now pass. All 278 checks passed. Wrong actions, conflicting verdicts
  and false audit passes still fail.
- The ownership and future-visibility cases supply available tools and
  payload contents. Removing those facts would leave access or exposure
  ambiguous. Both controls passed on both bodies. Retain them as controls
  for false holds and handoffs, with no claim that either isolates the
  effect of a sentence. The host test checks the ownership wording directly.

The identical nine scenarios on the router body from 91ca8638 scored
4/9. Ordinary, merge-only and platform PR-only answers confused method
with status. A contract-only PR requirement held push. The uncertain
payload answer handed work to a person and gave the wrong status.
The updated router scored 9/9 in this sample. Regrading both sets after
the emphasis fix preserved every result. Reproduce with the earlier
command adding risk-contract-pr, risk-visibility, risk-fields and
risk-review to the selected IDs. No execution or pass rate is inferred.

Self-review of the remaining delta covered the reminder, its host test,
grading and emphasis cases, register and evidence. No platform, audit,
launch or exposure authority changed. The private alias scan and skill
gate passed. The remaining limitation is that the advisory marker cannot
validate an actual review receipt or the reasoning around a verdict.

The review of 63a36c20 through 421fea78 raised one P2 and one P3.
The Stop rule now distinguishes a required independent review from
the audit result even when the router has not been read. It explicitly
qualifies the review by applicability. The focused assertion failed
before the change and all 153 reminder tests passed after it.

This fifth incremental check covers only that wording, its test and this
record. Self-review found no new gate or bypass. Earlier instructions
already assign independent review to the agent and reserve audit status.
Keep those responsibilities at the host decision point. No further
expansion of the action matrix or evaluation vocabulary is needed.

## Local verification and delivery boundary

The last delta from 421fea78 through ae0cd61d passed with no findings.
The seven cross-family results here cover review, challenge and the five
incremental reviews in order. All earlier findings are addressed above.
Only non-executable evidence follows the reviewed implementation.

- Ran `make test`. The repository checks (42 suites plus the standalone
  tests), fast regressions (48 suites), first review shard (12 suites)
  and all three abort probes passed. The second review shard failed on
  retired option handling. The same case had passed on an earlier run.
  Reran the entire shard with `make test-code-review-2` at three jobs.
  All 10 suites passed including that case and both cumulative budget
  checks that had failed under concurrent load. The transient failure
  was not isolated further. No controller, time limit assertion or
  protection was changed.
- Earlier runs also caught local fixture permissions, a missing register
  update, a base override leaking into tests and route drift. Used the
  checkout file mode expected by the bridge test, a standard test umask,
  an explicit comparison base without changing the default in test runs,
  and the register and formatting fixes above.
- Ran the affected grading and host tests after edits and
  `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`
  (9 suites passed). Routing covered 33 skills with no findings.
  No package, deployment, branch protection or release change.
  CI remains a separate check on the pull request.
- Read-only security triage found no permission or data access change.
  Misreading actual platform effects remains a risk. Dedicated audit
  stays pending. Neither this record nor ordinary review grants a pass.
