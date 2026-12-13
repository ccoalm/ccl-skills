# Stop and teardown verification

## Before implementation review

The design pass covered 2a0fd37a. The plan records the responses. The
implementation self-review covers the diff from 029835c4 through the
commit introducing this file. Cases A–G refer to the plan.

| Path through the change | Evidence and boundary |
| --- | --- |
| A, B, B2 | A synthetic sorting task closed on a positive quote, an edit alone or a bare claim of success. With the change, the shell returned a decision check. A genuine wait remained quiet. The response grants no permission. A failed check can block a later operation without assigning its repair to a person. |
| C, D, E | After a no-op read the shell gave one more reminder. Another read with a fresh claim key after that reminder stayed quiet. Real refusals and approvals remain binding. A refusal label alone cannot prove a denial. Missing evidence is reason to inspect results before acting. The hook cannot authorize retries. |
| F, F2 | Both hook paths retain the tree on uncertain release. A command in another checkout cannot move the host. The entry rule, session guidance and canonical teardown now agree. The old register exception is limited to the retired row digest. |
| G | In a disposable Git repository, a child held the linked checkout as its cwd. The Stop shell ran there twice. After child exit the owner read back the outside task record, checked branch, tip, ancestry on a development target, locks and ignored status, removed the clean checkout, deleted its branch with safe deletion and checked both were gone. The hook ran from outside. Launching the same command in the missing cwd failed before execution with errno 2. This fixture had one known occupant. It establishes a failure mechanism, without attributing a historical failure to any specific hook. |

The first six focused cases produced 30 failing assertions before the fix.
Additional negatives caught stale evidence, collection only, a bare denial
and an unrelated restriction. Two more regressions failed before the final
retry correction. The full local command `python3 hooks/test_proposed_next.py`
passed 160 tests. The affected reminder suite passed 68 cases and the
differential suite matched 532 cases with the exact replacement text.

In a disposable copy, five control tests passed. Suppressing quote
classification, missing-check detection, unresolved retry, the release
warning or edit invalidation individually failed the corresponding test.
Synthetic shell startup and decision checks took under one second each
in the paired replay, within the five-second hook budget. This observation
does not bound loaded hosts or long transcripts.

The extra read is capped at 1 MiB. A later request, compaction, complex
shell syntax or unrecognized wording can hide or misclassify work.
The reminder directs a check of prior results first. It neither reruns
commands nor certifies test coverage. No new durable state, user content
in new diagnostics, platform operations or automatic deletion. Host
compliance and persistent relocation need separate live observation.

## Local validation by revision

At 9520c4c5 the full lane ran in parts. The first run overrode the
compatibility default, which broke its test. The next run exposed missing
impact evidence in the same ledger round and a fixture cleanup race with
Git garbage collection. The checkout mask also changed a required file
mode and an intentionally shared directory fixture. The corrected run
used the repository default, the actual comparison base, a process-local
022 mask and disabled automatic Git maintenance only for the test process.

The aggregate attempt `make -j5 test` rc=2 was interrupted for the two
abort targets after repeated 420-second setup timeouts. All other targets
passed in that run, including 44 repository suites, 48 fast suites,
12 and 10 review suites, 576 and 532 field cases, 193 report tests and
175 evaluation tests. The separate run of
`ABORT_LEAK_PROBE_REACH=1400 make -j2 test-code-review-abort-leak`
produced all three success markers. This changed only the time to reach
the fixture. The cleanup and wrapper lifetime assertions were unchanged.
The nine heavy suites passed on the implementation tree at bd4ba473.
The only subsequent change before review was the replay record.

## Review pass

- Reviewed commit 9520c4c5. The independent pass produced four P2 and five P3 findings. R0 evidence was alias_audit_ok.
- P2 1 and 2 fixed. Continuing until completion and withholding action without approval have separate positive and negative controls.
- P2 3 fixed. Both native patch call shapes invalidate older results.
- P2 4 fixed for simple directory changes, redirection, parallel pytest and same-session completion. A pipeline remains inconclusive by design. Its last process can succeed despite a failing test. A control retains the reminder to inspect the result first.
- P3 5 fixed for independent checks after new activity. Preserve the retry cap for the original request.
- P3 6 and 7 fixed with a malformed-line case and a hook-name control.
- P3 8 and 9 fixed with explicit reporting, a documented access check and a failed command with an actual denial.
- The new replay cases produced 16 failing assertions before correction. At ffd53f18 the Stop suite passed 164 tests, the post-merge reminder passed 68 and ten related suites passed. The routing check covered 33 skills with no advisory or blocking findings. The impact-chain and private alias checks passed.

## Challenge pass

- Reviewed commit ffd53f18. Seven P2 and three P3 findings. R0 evidence was alias_audit_ok.
- Gate-fireability applicability is yes. The captured focus argument in challenge-focus.txt asks item 9 about omitted signals and self-adjudication. The independent findings in challenge.json exercise missing labels, indirect edits and bypass through batch cleanup.
- P2 1 and 2 fixed. Waivers and explicit limits suppress the hint. A progress question or a second task within the same rollout turn no longer erases an unfinished check. A distinct turn stays separate.
- P2 3 fixed for literal shell write targets using the existing parser. Dynamic scripts can still hide edits.
- P2 4 and P3 5 addressed for common runners, environment prefixes, timeouts, collection aliases, dry runs and empty test selections. A pipe remains inconclusive for the reason above.
- P2 6 and P3 7 addressed with failed-command denial cases, preservation across edits, a later failed retry and a completed repair about another subject.
- P2 8 fixed for explicit review requests and instructions containing both a continuation and a genuine restriction.
- P2 9 addressed in the mandatory sweep procedure. Check every candidate and withhold batch execution on any uncertainty. The standalone helper cannot attest to host release.
- P3 10 addressed through a task-specific private fallback record and readback at worktree preflight. Persistent recovery depends on the owner resuming or an accepted handoff. No background deletion or automatic takeover.
- Before correction, the new controls produced 24 failing assertions. Three additional failures covered shorter waivers and a failed retry after a refusal. At ef142222, 167 Stop tests, seven related suites, routing, impact, public sanitization and the private alias gate passed.

## Delta pass

Reviewed ef142222 against ffd53f18. The single incremental review
reported one P1, three P2 and three P3 findings. R0 evidence was
alias_audit_ok. The correction tests initially produced 18 failures.

- P1 fixed. A failing assertion that contains a denial is still a failing test. Only a standalone denial can suppress the hint. The new shell test covers four failing outputs and an actual rejection shape.
- P2 2 fixed. Limits on editing tests and exclusions within a larger run do not waive the requested run.
- P2 3 fixed. Common direct claims of missing permission now trigger the access check while a completed repair about a user remains quiet.
- P2 4 fixed for literal file targets. The check uses the project boundary and preserves results after writing a report elsewhere. The shell parser is best effort and does not determine arbitrary script effects.
- P3 5 and 6 fixed. Check collection options in environment prefixes and exclude runner listings and the lint environment.
- P3 7 addressed in batch recovery. The cleanup owner checks the private pending records even after the original task ends. Recovery still needs an authorized owner. A record alone never permits deletion.

## Post-review delta

The final correction at 70169b68 changed the Stop reader, its regression
suite and the batch pickup instructions. The Stop suite passed 170 tests.
The head moved from base 029835c4 to 8bb952db with no overlapping paths.
The binary diffs compared equal and all six range comparisons were equal.

| Role | Reviewed or tested | Same patch on new base |
| --- | --- | --- |
| Design | 2a0fd37a | 14837762 |
| Implementation | bd4ba473 | 00b9b4dd |
| Review | 9520c4c5 | dce19596 |
| Challenge | ffd53f18 | ab429874 |
| Delta | ef142222 | 44b83756 |
| Corrections | 70169b68 | 38a05fee |

The remaining files are review records, the captured challenge focus
and this verification log. CI and host deployment are separate stages.
