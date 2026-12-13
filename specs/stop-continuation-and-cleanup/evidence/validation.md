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
