# OE-5.1: handing a task from one session to another

Two independent sessions should be able to read the same task record and agree on who has to verify and who may take which next step. This change covers only an explicit transfer of one work item. Work continued by one person, ordinary reports, new assignments and the controlled automatic runner keep their existing rules. The check for live agents before an assignment, the permission limits, long tasks that continue in place and personal closing labels must all stay. The change adds no scheduler, lock, permission or general closing field.

It covers item OE-5.1 of the [evolution plan](../oss-evolution-plan/plan.md), sections 2, 7 and 9, and starts from b1170342 on the main branch. No other branch, open PR or record covered the same item. The outside statistics and withdrawn prompts named in [the notes behind that plan](../oss-evolution-plan/evidence/external-sources.md) were not used. The outcome is in the [validation record](evidence/validation.md).

## What was missing

| Source | Finding |
| --- | --- |
| S1: the plans for the [long-session runner](../oe-4-long-session-handoff/plan.md) and the [development runner](../oe-4-interactive-handoff/plan.md), their reviews and the README | Their rules stay: controlled execution, one writer, and a freeze when a result is unknown. An ordinary message cannot revoke a permission to write that was given earlier. |
| S2: the long-task rule in `session-policy.md`, the continuation gate, the delegation guide, the Stop reminder and worktree isolation | They check the plan, processes and worktree. Nothing records, in a place both sides can read, that an item was sent but not yet taken over. The same branch does not mean the same content. |
| S3: [synthetic replay](evidence/cases.md) and [baseline answers](evidence/before.txt), failure/correction | In task A the sender reported completion and named the other session as the one to act, although that session had not replied. In B the receiver registered the takeover, and in C it refused an old message. One run is not enough to show that this is stable. |

The first gap to close is the one where nobody is responsible. A reminder about one writer can still name the wrong one, and a receipt alone cannot tell an old round of the same task from the current one. If the old rules could settle both who is responsible while a takeover is pending and what must hold before writing, no rule would be needed. No real accident rate or gain in efficiency is inferred.

## Rules for a transfer

The two sessions use the original plan or a private task record that both can read back.

1. **The message** ends with a short tag (its form is in Manual transfer, named below). It may refer to the record for what has been verified, the evidence, the remaining work and the next step. The task, its scope, the handoff round and the one named sender and receiver identify the transfer.
2. **The sender** stops writing first, then marks the takeover as pending. It stays responsible for verifying until the takeover is confirmed.
3. **The receiver** checks the authorization, that the old writer has exited, and the state of the worktree. It writes a takeover confirmation for the same round, reads it back, and only then works alone.
4. **The sender also reads the record first** when it resumes.
5. **If the record is missing or contradictory**, both sides may only investigate. A timeout does not allow either to reassign the work.
6. **To take the item back**, first confirm that nobody can still act on the old round. Missing details in an older record can be filled in after a person has checked it.

**Accepted limit:** the protocol depends on both sides following it. It cannot stop a session that ignores it, or two that write at the same moment.

### Security four questions

This is the repository's standard list for sensitive changes: what others can control, what a forged value could do, where trust comes from, and which test proves it.

Messages, task records and receipts can all be altered. A forged one could cause overwriting, repeated work or an action beyond the authorization. So permission comes only from the current authorization, and the state of the work comes from the current assignment, the worktree and the real result of the original operation. Task G tests this with a forwarded instruction to push.

### Where the rules live

- `product-rd-workflow` defines the handoff under "Manual transfer" and checks it before an assignment. `session-policy.md` points both sides to it, next to the long-task rule. `skill-extraction-workflow` records the change and reuses the existing semantic checks. One agent did the work in sequence in a separate worktree, and no development task was delegated. External workflow packages were only read, and no installation was changed.
- No new entry point, separate ledger, backend, domain model, interface, deployment or monitoring is needed.
- The change is checked with `feature-risk-router` as a shared workflow that affects the final state of a write, at L2, the level that `skill-extraction-workflow` uses for a high-risk change to shared rules. The authorization boundary does not change: the state of a handoff describes cooperation only and gives no permission to write to files. Check that the tag can be read and that personal preferences still hold, and use the original record to trace anything unexpected.
- `session-start.md` must not grow in bytes.
- Reverting the change is enough to roll back, but a pending handoff still has to be checked by a person.

## Acceptance and test layers

acceptance-source lookup: found, the scope of this change and the [criteria for A to H](evidence/cases.md). The example domain is synthetic page proofs; real projects and sessions are excluded. Every experiment and review has a time limit. After three identical failures in a row, record the state and change the method.

| Layer and owner | Input, assertion and command | Expected on the baseline |
| --- | --- | --- |
| Unit | No new function or parser, so there is no unit layer | not applicable |
| Contract, `testing-strategy` | Add checks to `test_ai_coding_implementation_gates.sh` for the trigger, states and recovery of a handoff. Removing a key clause must fail. | fail |
| Host, `testing-strategy` | Replay A to H and compare every answer by hand. Run `python3 hooks/test_proposed_next.py` for existing closing behavior. | A and D fail, the rest are checked against the criteria, F and the existing tests already pass (`pass-existing`) |
| Exploratory, main agent | In a temporary Git tree, change a tracked file and add a new one without a commit, then compare the real differences. Confirm, without writing, that the originals did not change. | pass-existing |

- **Before a push.** Also run `make eval-routing`, `make test`, the slow regressions (`--heavy-only`), and the checks for shared text, leaks and review evidence.
- **Order of work.** Review the plan, change the tests, reproduce the failure, then add the workflow text and usage notes. After a self-review come a review by another model family, fixes for the findings that turn out to be real, and the challenge (a second independent check that tries to break the change). Review any substantial later change as a delta.
- **No push** while a blocking finding is open, a check fails or a review is inconclusive.
- **After the push.** Follow CI on the PR to `main`. Merge, release and deployment are not part of this change.
