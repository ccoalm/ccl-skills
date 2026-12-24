# 085: Settling what round 084 left open

**Status:** landed on 2026-09-01 through PR #105 into `dev`. The repository owner's acceptance of the remaining gap (R6) followed on 2026-09-02 through PR #107. The check at merge that most of this page is about was removed on 2026-09-11 through PR #156, when [the review lane was simplified](../127-review-lane-simplify/evidence/) (commit 176f19b5), and with it D1 and R1 to R6. `check_review_evidence_present.py` took its place. It only asks whether a change to `skills/` or `hooks/` records a review result at all, and it says openly that it cannot tell a real result from one written by hand. One thing from this page still applies: `review_gate.py` refuses a chain that names itself as its predecessor (D2). The rest of this page describes how it worked until then.

**Classification:** implementation of shared deterministic gates. Two of the three changes alter what a rule means, so the rules required a plan that is kept in the repository. `review_ledger_binding.py` changed in which paths need review evidence and in what it refuses (a dirty tree). `review_gate.py` gained one refusal.

[Round 084](../084-review-budget-third-round/plan.md) explains the terms, such as *chain*, *challenge* and *succession*. In short: the check at merge, `review_ledger_binding.py`, computed a hash of the diff that was about to land, the **candidate**. It required a committed **ledger** of external reviews that was bound to the same hash. A **receipt** is the saved result of one review. A **validator** checks that a ledger is consistent. As in round 084, a *round* is either a whole piece of work, such as this one, or a single step of a review, such as "the succession round".

## What was left open

Round 084 ended as `continuation_authorization_required`. Its ledger handed six open findings, five of them P1, to a person. They raise five points. Two of these are limits that no check inside the repository can remove. Both were already written down, and this round left them alone:

- `enforcement-step-is-inside-the-candidate`: the CI step that runs the check is part of the change, so a pull request can edit it. The original version of this page pointed to a comment in `.github/workflows/ci.yml` for it, but that comment names other gaps: merge queues and direct pushes. The docstring of `review_ledger_binding.py` states this limit.
- `evidence-is-caller-controlled`: the check reads evidence that the pull request itself supplies, and it runs the pull request's own copy of the validator. This one is in the same docstring.

The other three had been left for the next round that would touch these files, which was this one:

| # | Change | What it alters |
| --- | --- | --- |
| 1 | `.github/workflows/ci.yml`: remove the mention of `merge_group` | what the file claims to cover |
| 2 | `review_ledger_binding.py`: cover all paths, not a short list | scope |
| 3 | `review_gate.py`: compare the chain IDs when a succession is created | what is refused |

Out of scope: how a ledger could be bound to the combined candidate of a merge queue, and the two limits above.

## Item 1: merge queues were never covered

The round began with the assumption that the mention of `merge_group`, the event that GitHub sends for a merge queue, was dead and that no duty was attached to it. The first half was right, the second was not:

- The source register, the append-only table that records the reason and the evidence for changes to shared skills, gave the duty as done (in line 516 at that time). Its reason was that a CI step limited to pull requests is skipped in a merge queue, and a skipped step does not fail its job. So "the step now also runs for `merge_group`", it said.
- But the workflow started only on `pull_request` and `push`. In a merge queue it would not have run at all, so the sentence was not true.
- GitHub reported no required merge queue for `main`, and `dev` was not protected. The repository had no merge queue, so neither the gap nor the code meant to close it had any effect.

Adding `on: merge_group` to make the sentence true was rejected. It would do nothing at present. With a real queue it would refuse valid pull requests, because no ledger can be bound to the combined diff of several pull requests. The system would get worse so that one sentence could be true.

The real risk was in the text. The next person could read that row, believe that merge queues were covered, and switch one on. So the condition for `merge_group`, which could never be met, was deleted from `ci.yml`, and a new register row corrected the statement: merge queues are **not** covered, and before anyone uses one, the binding of combined candidates has to be solved. The duty to cover them was not withdrawn. Only the untrue claim that they already were covered was corrected.

## Design

### D1 (item 2): Cover every path except new review receipts

Until then the check covered a list, `DEFAULT_PATHS = ("skills", ".github")`, and ignored every other tracked path. The `Makefile` in the root was only one example of what it missed. So the list was turned around: every tracked path is covered, minus exceptions.

Something has to stay outside, or no ledger could ever be committed: a ledger or receipt inside the covered paths would change the very hash that it records. How narrow this exception is matters a great deal. R1 to R6 are the points that the reviews raised about D1, and how each was settled.

The cost was accepted openly. From then on, even a pull request that changes only `README.md` needed a ledger. The reason was a rule that the repository already had: for a shared gate, a wrong refusal is cheaper than a miss.

### R1: The candidate must be committed (P1 from the review)

The reviewed input is built from the working tree and includes untracked files. In a dirty tree the check therefore produced a hash that no clean checkout can compute again. The author would record it in the ledger, and at merge the check would find no evidence for the candidate and refuse a valid pull request. This was measured: with the new scope, one untracked file in the root changes the hash; with the old scope it did not. The check now refuses a dirty tree and says so, instead of silently printing a hash. That matches what the repository already held: what merges is the committed tree.

### R2: The exception covers new evidence files, not a whole folder (P1 from the challenge)

The first version excluded all of `specs/`, and with it the history. A pull request could change or delete the plan and receipts of an earlier round, which are the committed review history, and pass without any evidence. So only files that are **new** in the change and lie in a round's own `<round>/evidence/` folder are excluded. Every other change or deletion under `specs/`, and every new file outside an evidence folder, is covered.

One gap remains: new files in the evidence folder of an **earlier** round are excluded too, because the rule looks only at the shape of the path and does not know which round is the current one.

### R3: The exception depends on content, not on the path (P1 from the succession round)

This was the third finding of its kind, after the short list of covered paths (D1) and the excluded `specs/` folder (R2). Any new file in an evidence folder was excluded, even if it was not a receipt: `payload.py`, a binary fixture, or JSON that is bound to no candidate. It could land without evidence. The earlier fixes had only narrowed the path. This finding showed that the path itself was a stand-in: "it is in the evidence folder" had been taken for "it is a receipt".

The repository's rule for a kind of finding that keeps coming back is to stop narrowing, and to test a property that the checking side controls. So a file is excluded only if it is in a round's evidence folder **and** its committed content is a JSON object with a `candidate_sha256` of 64 hexadecimal digits. Scripts, fixtures and all other JSON files are covered.

To prove that the tests depend on this condition, it was made always true for one run. Exactly the three smuggling cases turned red, and nothing else changed. Real ledgers and receipts are still excluded, otherwise no ledger could be committed.

### R4: Broken a fourth time, and deliberately not fixed (P1 from a new chain)

A new chain on the final candidate found the same kind of hole: a JSON file with any 64 hexadecimal digits in a `candidate_sha256` field is taken for a receipt and excluded, whatever else it contains.

**This was not fixed. The rule demands that; the end of the review budget was not the reason.** By the round's own count, the exception had now been broken four times in four rounds. Three versions of it are described on this page: a whole folder (R2), a path (R3) and a field in the content. The ledger adds a file name read as a pattern, although that claim could not be reproduced (R5). Each version only stood in for "this is a real receipt that the controller produced". The candidate supplies the file, so **no condition inside the repository can prove that it is real**. That is the limit `evidence-is-caller-controlled`, which was already recorded and accepted: the check runs the candidate's own validator, and nothing that it reads has been confirmed by anyone else. When the same kind of finding keeps coming back, the rule is to ask whether the ability should exist at all, and to settle the matter with an exact property or by deletion, **not to narrow it a fourth time**.

What had been gained was real. An earlier round's history could no longer be rewritten, and scripts or binaries could no longer be smuggled in. What could still get through is a JSON data file with a false hash, and it has to appear as a new file in the diff, where people see it.

The choice was left to a person: accept this gap and record it as it is, or replace the exception altogether in another round. For example, the ledger could be bound to the tree as it was before the evidence was committed, so that no exception is needed. That would change the shape of the check, not patch it once more.

### R5: An exaggerated finding, cut down to what holds (two P1 from the closing chain)

This chain was meant to close the round, but one more followed. The results of this chain are not in the repository, and neither is the first report of R4. The results of the last chain are, and the diff that it read already contained R4 and R5 as this page describes them.

- **File names read as patterns.** The exceptions are built from the candidate's own file names and handed back to Git. The review claimed that a receipt named `*` would exclude everything, leave an empty candidate and let the check pass silently. **This could not be reproduced.** Each exception carries its full path, so the pattern expands only inside that evidence folder, whose files, the round argued, are receipts anyway. The claim was therefore narrowed to what the evidence shows. The test written for it was **deleted**, because it did not fail on the unfixed code either, and the repository forbids an assertion that can never fail. The fix stayed: every exception is now passed to Git as a literal path (`:(exclude,literal)`). That removes an ability that nobody needs, at no cost.
- **Shell commands in file names.** Refuted. Every subprocess call in `review_ledger_binding.py` passes a list of arguments, without `shell=True`, so no shell ever reads these file names.

### R6: The owner accepts the remaining gap

On 2026-09-02 the repository owner settled the finding from R4 as `accepted_tradeoff`. The decision is bound to exactly one receipt, `0d4ec074…`, and one finding, `be4f285d…`. The full hashes and the reasons are in [the disposition](evidence/disposition-evidence-is-caller-controlled.json).

No rule was added. `dual-track-review-gate.md` already said that a review of a later candidate may rightly report an accepted finding again, and that this alone is not an escalation, but that every candidate has to prove again that the finding has become neither easier to reach nor more severe. A second rule with the same meaning would only add text that drifts apart from the first.

The finding from R4 had been marked `needs_human_decision`, and evidence in a later candidate cannot settle such a finding. Here the owner decided, from outside, about the original finding; no new receipt was used to overwrite an earlier human decision. The other finding that had gone to a person, `residual-stated-in-the-candidate` (see [Reviews and landing](#reviews-and-landing)), was not part of the decision and kept its state.

Only these events reopen the matter:

1. The ledger has to move out of the candidate's working tree for a reason that has nothing to do with this gap. Then check again whether the exception can be replaced or removed.
2. Something is smuggled in for the first time in a real delivery, not in a case that a review made up. Artificial attacks only confirm the accepted limit and do not reopen it on their own, unless the candidate has made the gap easier to reach or more severe.

### D2 (item 3): A chain cannot succeed itself

When a succession is created, `review_gate.py` now refuses a predecessor that has the same chain ID as the new chain.

At the start, the round rated this too high. It did **not** close an open hole. The validator already refused such a ledger with "succeeds its own chain" (`validate_extraction_review_state.py`, line 386), and the register row of round 084 (line 516 at that time) said that the refusal came one layer later, not at creation. What this round adds is the refusal at creation, for anyone who uses only the controller and never closes a ledger. The existing line also confirmed that the two IDs must differ.

## Acceptance matrix

### The check at merge

The possible verdicts did not change. The scope did, and a dirty tree is now refused (R1). For uncommitted changes the script prints `review_ledger_binding_error`, which stops a merge just as a refusal does. In the other new rows, `refuse` assumes that no ledger is bound to the hash of that change.

| Input | Verdict |
| --- | --- |
| The base cannot be resolved: it is empty, does not exist, or is an option such as `--quiet` | Refused with a named message, not a pass: `unevaluated` if the base is empty, otherwise `error` |
| Nothing in the covered paths differs from the fork point | `no-change` |
| Something differs, and the committed evidence holds a ledger bound to the candidate's hash | `pass` |
| Something differs, and no ledger is bound to that hash | `refuse` |
| The evidence has uncommitted changes | `refuse` |
| **New:** the only change is new JSON files with a `candidate_sha256` in a round's evidence folder | `no-change`; the only exception |
| **New:** a new file in an evidence folder that is not a receipt: a script, a fixture, or JSON bound to no candidate | `refuse`; the smuggling path that the succession round found (R3) |
| **New:** a committed plan or receipt under `specs/` is changed or deleted | `refuse`; it was `no-change`, so history could be rewritten, as the challenge found |
| **New:** the covered paths hold uncommitted changes or untracked files | `refuse: uncommitted changes`; before, a hash that nobody could compute again |
| **New:** only paths that used to be ignored change, such as the root `Makefile`, `scripts/` or `README.md` | `refuse`; it was `no-change`. **This is the row that the round set out to change** |

### Creating a succession

| Input | Verdict |
| --- | --- |
| The predecessor is not the last round of its chain, by its index or by the count of rounds | `reject`, as before |
| The predecessor has no chain ID | `reject`, as before |
| The predecessor has the same candidate | `reject`, as before |
| The predecessor's scope, controller or owner differs | `reject`, as before |
| **New:** the predecessor's chain ID equals the new one | `reject: succeeds its own chain`; it was `accept` |
| None of these, and the other conditions of round 084 (D3) are met | `accept`, and the succession is created |

## Tests

| Layer | Plan | Command | Why |
| --- | --- | --- | --- |
| Script suites | add and run, failing first | `bash skills/skill-extraction-workflow/scripts/test_review_ledger_binding.sh` (since removed), `bash skills/code-review/scripts/test_review_gate.sh` | Each of the two changes in meaning needs a case that is red without it and green with it |
| Integration | run | `make test` (`test-repo-gates`, `test-regressions-fast`, `test-code-review`) | The wider scope also affects the small throwaway repositories in which the tests run this check |
| Heavy suites, which only CI runs | run | `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | `make test` does not include them, so a local pass is not a CI pass |
| Privacy and structure | run | `python3 scripts/check-public-sanitization.py .`, `python3 scripts/check-spec-references.py` | Shared skill text changes, and a folder is added to `specs/` |
| End to end, rendering, manual | not applicable | none | Nothing is rendered, and there is nothing to test by hand |

Two rows were added to the source register, `skills/skill-extraction-workflow/references/source-register.md`, one for each changed skill. The first also corrects the statement about merge queues. No existing row was edited.

## Reviews and landing

The change carried the risk tags `shared-gate`, `release-ops` and `security-review`, the last one because item 2 closes a way around a check and item 3 hardens one. That calls for an independent adversarial review bound to the final diff. There was no dedicated security owner, so the security check counts only as a first pass (`security-first-pass-only`) and must not be recorded as a passed audit. The merge was the user's decision.

The first chain returned one P1 in each of its two rounds, the [review](evidence/round1-review.json) (R1) and the [challenge](evidence/round2-challenge.json) (R2). The [succession](evidence/round3-succession.json), a second chain, returned one more (R3). In the last chain, the [review](evidence/ledger-round1-review.json) reported R4 again, and the [challenge](evidence/ledger-round2-challenge.json) returned one more P1: the exception also hid receipts from the check for a dirty tree, so that check did not notice a receipt that had been changed after it was committed. The ledger says that such a change was measured to leave the verdict as it was. In the version that landed, that does not hold for a `pass`: it turns into an error, because the script reads no ledger while the evidence folder has uncommitted changes. A change that was refused before is still refused, and `no-change` stays as it is. The finding went to a person under `residual-stated-in-the-candidate`.

The [ledger](evidence/closeout.json) of this round and the two for the later acceptance ([first](evidence/accepted-tradeoff-landing-closeout.json), [second](evidence/accepted-tradeoff-exact-landing-closeout.json)) ended as `continuation_authorization_required`: the budget was spent, the last review had still returned findings, and a person had to decide whether to go on. When the round landed, its ledger left two findings to a person: the one from R4 and the one under `residual-stated-in-the-candidate`. PR #107 entered the owner's decision on the first (R6), so only the second is still open there. The two later ledgers belong to two versions of PR #107, and in them every finding was settled.
