# 084: A third review round when a fix changes what lands

**Status:** landed on 2026-09-01 through PR #104 into `dev`. Most of it is gone. On 2026-09-10 [the review lane was simplified](../127-review-lane-simplify/evidence/) (commit 176f19b5): the round budget, the third round, the closeout ledger and its validator, and the check at merge were removed. What stays is the way for a review chain to succeed an earlier one, in `code-review`. Today's rule for the lane, and why the binding was dropped, are in `skills/skill-extraction-workflow/references/dual-track-review-gate.md`, under "The extraction review lane: one review, one challenge". The rest of this page describes the state in September 2026.

**Classification:** risk tags `shared-gate` (the main one), `release-ops` and `api-contract`. No visible interface. Security review was not required, because the security posture did not change: no trust boundary, untrusted input, sensitive sink, credential or visibility of data is touched. What was relaxed is a budget that the agent grants itself. A person's `continuation_authorization` and the read-only reviewer with its limited input stayed as they were.

Terms on this page:

- The **lane** is the review path for changes to shared skills: one review, then one **challenge**, a review that tries to break the change.
- A **chain** is one such sequence under one ID and with a fixed number of challenges, its budget.
- The **controller**, `skills/code-review/scripts/review_gate.py`, runs each round and writes a **receipt**, a JSON result with the hash of the reviewed diff (`candidate_sha256`).
- At the end the author writes a **closeout ledger**, `closeout.json`, which lists the receipts. A **validator** (`validate_extraction_review_state.py`, since removed) checked it.

## The problem

The gate text contradicted itself. It said that every non-trivial fix needs at least one more challenge. It also set the schedule to one review and one challenge, with all fixes held back until after the challenge. Under that schedule the extra challenge could never run. The rule dated from a budget of zero to four challenges, and nobody updated it when the budget became one.

So a batch of fixes left the gate altogether. The validator could not close a ledger for the code that landed, and the only check left was a person reading the PR. The same text says that a person's review without a challenge does not count.

### Causes, by weight

1. **Main cause: nothing compared what landed with what was reviewed.** The validator was strict inside the ledger, where every counted receipt had to match the ledger's candidate. But the author supplied that candidate, and nothing tied it to the merged tree. With such a check, this failure would not have happened.
2. **The outdated rule.** Without it the hole would still be there, only unseen. The contradictory sentence was useful, because it was the only thing that showed the hole. The most visible symptom was not the root cause.
3. **A second control that failed.** The closeout reported lanes and rounds, not which candidate they covered, so a batch of fixes leaving the gate never showed up as a failure.
4. **Possible, on one sign each, and not acted on.** A comment beside the wrapper's budget constant said that a future change of budget would land in exactly one place; it expected another number, not a budget that depends on whether the candidate changed. And receipts had recorded `candidate_sha256` all along; nobody had asked whether it matched what landed.

The fix is a check for this class of failure, not for this one case: the candidate that lands must have been through a challenge, and there must be a way to satisfy that. A check without the way would turn the gate into a deadlock.

### Rejected

- **Delete the rule.** The contradiction would disappear, and the hole would become permanent and invisible.
- **Raise the budget to two.** All 14 receipts already in the repository record a budget of one and would become invalid. Every round would also pay for one more challenge, the most expensive step, even when nothing had been fixed.

## Scope and evidence

- **In scope:** the gate text, the review wrapper, the validator and their two test suites; in `code-review`, the chain contract, the controller and its chain tests; one row in the source register, the table that must have a row for every change to a shared skill.
- **Out of scope, unchanged:** the general limit of zero to four challenges per chain, the meaning of a person's `continuation_authorization`, the single review for wording-only changes, and the choice of reviewer clients and what is sent to them.
- **Affected:** the implementation, the tests, the review gate itself, the next agent who reads the schedule, and CI, which reads the receipts without access to their source. No product intent or interface.
- **Class of result:** a failure that was corrected, with an observed failure.
- **Sources:** the 14 old receipts, found with `find specs -path "*/review/*" -name "*.json"` and read for budget, round and number of findings; the code of the controller, the validator and the wrapper; the gate text; and the two register rows that had set and then hardened the budget. No outside source: the change encodes a constraint of this repository and claims nothing about the state of the art.
- **Done when:** every layer has evidence that failed first, including mutations that were really applied and failed for the right reason; the 14 old receipts are still valid under the new validator; this round passes the old rule itself; the impact-chain gate passes with `CCL_SKILL_BASE_REF`; the new tests are registered; and all of CI is green.

## Design

### D1: The trigger is a changed candidate, not a label

A third round is required when the candidate that lands has a different `candidate_sha256` from the one the last challenge read.

The other option was "a P0 or P1 finding was marked as fixed". But the author sets that mark, and the gate text itself says that a classification with no test that can produce it is a judgment about oneself. A hash cannot be changed by editing a label, only by changing the bytes, and it is exactly the property that matters: a challenge has seen what lands. If nothing changed, because every finding was accepted, already present or refuted, there is no third round and no extra cost.

### D2: A second chain, not a larger budget

Every round of a chain must have the same budget, and the budget is part of the hash of the review's scope. It cannot be raised halfway: that breaks the chain. A conditional budget is therefore impossible inside one chain.

- **Phase one:** a chain with a budget of one, a review and a challenge, both on candidate A. Its receipts have exactly the same form as before, so the 14 old ones stay valid.
- **Phase two, only when D1 applies:** a second chain, also with a budget of one. Its first round is a **challenge**, on candidate B, which is A plus the whole batch of fixes. It carries a pointer to the last receipt of the first chain.

This is not a workaround. A fix to the owner's `SKILL.md` or to Markdown in its `references/` breaks the chain anyway, because the chain is bound to the hash of the owner's package.

One long-standing misreading was corrected on the way: a changed candidate alone does not break a chain. The controller only records it as a reason for a self-review. What breaks the chain is the hash of the owner's package, and that hash leaves out `scripts/`. A fix that touches only scripts or tests can continue in the same chain.

### D3: When a challenge may open a chain

A chain may start with a challenge only if `--predecessor-chain-result-file` names a receipt that meets all of these conditions:

- It has schema version 3, the status `passed` or `findings`, and belongs to a tracked chain.
- It is the last round of that chain.
- Its review scope equals the current one except for the hash of the owner's package. That hash moves because something was fixed. If the stage, depth, risk tags or budget differ, the chain is refused.
- Its candidate **differs** from the current one. The same candidate is a repeated round, not a succession, and is refused. Otherwise the mechanism could be used to buy extra budget.

The focus of the new challenge must differ from every focus of the first chain. Receipts gained three fields: `predecessor_chain_id`, `predecessor_result_sha256` and `predecessor_candidate_sha256`.

### D4: The wrapper does not change

The first draft wanted the wrapper, `extraction_review_gate.sh`, to let the succession options through and to refuse a third chain. Reading its 22 lines showed that neither was needed or possible. Its only check on options was a loop that refused `--challenge-b*`, so the new option passed through already. And it keeps no state between rounds, so it cannot count chains. The limits of the lane, at most two chains and three rounds, are therefore all in the validator.

### D5: Two branches in the validator

The wrapper's budget stays at one, so old receipts stay valid without a change. Two constants were added, `LANE_MAX_CHAINS = 2` and `LANE_MAX_ROUNDS = 3`, and every number is still derived from the constants.

- **The ledger's candidate is the one phase one reviewed.** Nothing was fixed. The old checks apply, each one unchanged. All 14 old receipts are in this branch.
- **It is a different one.** Something was fixed. There must be a phase-two challenge bound to the ledger's candidate, with a valid pointer to phase one. If it is missing, the validator fails. **This is the new failure.** The old rule, that every counted receipt matches the ledger's candidate, became: receipts of phase one match candidate A, which the pointer names, and receipts of phase two match candidate B.

An earlier hardening refused a chain with more rounds than the wrapper can produce. It stays, as two limits: at most two rounds per chain, and at most three rounds in at most two chains per lane. Only one new shape is allowed, a third receipt with a valid pointer.

The plan called this schema version 4. The ledgers that landed still say 3.

### D6: The gate text

- The schedule has three rounds. The third is marked as conditional, with its test.
- The rule "always do at least one re-challenge after a non-trivial fix" becomes conditional, with the same test as D1.
- The description of the validator covers the two branches.
- The count across chains is at most two chains and three rounds. The rule stays that restarting a chain spends the same budget.
- The sentence that a person's review of the PR does not count stays **word for word**. It was right all along, and now nothing depends on it silently.

What the rewritten rule keeps, point by point:

| Duty in the old text | Now |
| --- | --- |
| Fixes from the first round can bring in bugs themselves | Kept, as the reason for the third round |
| Challenge at least once more after a fix | Kept, with a condition: if the candidate that lands differs from the challenged one, challenge once more. It can now be satisfied and checked |
| Do not stop after a single challenge | Unchanged |
| Do not open a new round for every tiny edit | Unchanged. D1 does not contradict it: only a real change of the candidate triggers the third round, a change of wording does not |

### D7: A check at merge

This is the part that carries the weight. Before this change, neither the CI workflows nor `check-ccl-skills.sh` looked at the closeout state, the ledger, the receipts or the chains. The agent ran the validator if it chose to, and filled in the candidate itself. A third round alone would have changed nothing that a machine checks; it would have been one more duty in a document. The repository's rule for extracted lessons says that a rule which never fires is a defect of the gate and needs a mechanism.

So a non-wording change under `skills/` must carry a valid closeout ledger bound to **the candidate that lands**. A new script, `review_ledger_binding.py` (since removed), checked this in CI.

A ledger cannot contain its own hash. If the ledger counted as part of the candidate, the tree that holds it could never match it. So the candidate covers `skills/` only (the version that landed also covered `.github`):

- The last round freezes the diff of those paths, `git diff <merge base> -- skills`.
- The ledger and evidence go into the round's `evidence/` folder, **outside the candidate**, so committing them does not move the hash.
- In a clean checkout, CI computes the SHA-256 of the same diff, requires it to equal the ledger's `candidate_sha256`, and runs the validator on the ledger.

It follows that the last round must run on a **committed, clean tree**. In a dirty one the reviewed input contains uncommitted changes, and CI can never compute the same hash.

The limits are stated and not presented as solved. A ledger for an input the author assembled by hand (`--diff-file`) cannot be recomputed in CI, so it is refused, not waved through. Leaving out history or forging a ledger is still the caller's responsibility, as before.

## Does the design hold up in use?

| Question | Answer |
| --- | --- |
| Does it work on its own author? | This round has to pass the new check itself with CI's base. Its fixes change the owner's Markdown, so they need phase two, and the round has to close itself with its own mechanism. If that fails, the design is wrong. |
| What does the cheapest routine change pay? | Nothing. A change with no findings, or with all findings accepted, costs the same as before. A round with fixes pays for one more challenge, two to five times the tokens of a review. The user accepted this cost explicitly. |
| What does it protect against? | Content that lands without having been challenged. **Not** a caller who leaves out history, forges the ledger's candidate or skips the wrapper. |
| Is there evidence that the new failure works? | Not from old receipts. All 14 belong to the branch without a fix and pass trivially. Fixtures with a landed fix have to be built. |

## Tests

| Layer | What | Expected before the change |
| --- | --- | --- |
| Wrapper, `test_extraction_review_gate.sh` | Refuses `--challenge-b*`, lets the succession option through, refuses a third chain | fail |
| Validator, `test_validate_extraction_review_state.sh` (since removed) | Old branch; missing phase two fails; with phase two ready; a false succession on the same candidate fails; over the lane limit fails | fail |
| Controller, `skills/code-review/scripts/test_review_gate.sh` | A first-round challenge needs a valid predecessor; another scope, the same candidate or a repeated focus is refused | fail |
| Old receipts | All 14 valid under the new validator | pass, and must stay so |
| Registration | Every new `test_*.sh` is registered in the regression runner; passing locally does not mean CI runs it | fail until registered |
| Impact chain | `check-ccl-skills.sh` with `CCL_SKILL_BASE_REF` | fail until the register row lands |
| End to end, device, browser | Not applicable: nothing runs or renders | none |

For each predicate that protects something, a mutation must be applied. Removing one condition of D3 must turn exactly the assertion for that condition red. Removing the lane limit must turn the over-limit fixture red. A non-zero exit alone does not count.

Two rows turned out differently. The wrapper did not change (D4), so its suite did not either. The controller tests were added to the existing suite, not to a separate file as first planned.

**Register rules for this round.** The change adds one row, once: in this repository even a comment added to the register counts as touching it a second time. The row carries `behavioral-evidence: RED-baseline`, `result-class: failure` and a `firing-path:` to the new test command, with a unique anchor of at least 16 characters. The two older rows on the budget are never edited in place; the new row points at them as superseded.

## This round under its own gate

The plan was to pass this round under the **old** rule: a review and a challenge, every fix held, the challenge bound to the frozen first candidate, and the whole batch of fixes landing afterwards. Using the third round to approve the third round would be circular.

## Results

- **Controller:** 257 checks passed, 261 at the end. The six succession cases failed on the unchanged controller and pass with the change; the existing checks were not affected.
- **Validator:** all pass, including seven succession cases. With the validator put back to the old version, the case with a valid phase two fails with "controller receipt 1 does not bind the ledger candidate", exactly the rule this round changes.
- **Check at merge:** 11 cases pass: accepted, refused, precision, and that the check does not disturb the tree it hashes.
- **Fast regressions:** 41 suites pass, the new ones registered, none unregistered.
- **Repository checks:** rc=0 with `CCL_SKILL_BASE_REF=origin/dev`, including the private-name scan, the impact chain and the contract anchors.
- **On itself:** without a ledger, the new check refused this very round and named its candidate, `ecdde3a2…`. With the ledger, it passed.
- **Old receipts:** the budget constant did not move, so all 14 stay valid byte for byte. A ledger without a succession takes the old path, check by check.

### Two traps, found and fixed

1. **Tests that passed without the change.** The four refusal cases for succession first checked only `reason_code=review_chain_invalid`. The **old controller returns the same code** for the same options, so they passed before anything was written. They now check the message specific to succession, and the case without a predecessor also checks that this message does **not** appear. An assertion must depend on something the defect changes.
2. **A check that disturbed the tree it hashed.** The check at merge imported the controller, and Python wrote `__pycache__` under the reviewed path. The untracked binary file made it impossible to freeze the input. The script now sets `sys.dont_write_bytecode = True` before any import, and its own suite tests for this kind of defect, a measurement that changes what it measures.

### Where the work left the plan

- **D4 was withdrawn;** the wrapper did not change.
- **Order of the tests.** The controller half was written test first. In the validator half the code came first and the cases after. The failing baseline was obtained afterwards, by running the cases against the old version. This is recorded as a deviation and not reported as test first.
- **Register row.** The first draft of the `code-review` row named a path in the `skill-extraction-workflow` package, and the impact-chain gate refused it (`impact_chain_row_ambiguous`). Each row now names one owner's package.
- **An old anchor.** Rewriting the first item of a list in the gate text broke the anchor of an existing register row, and the gate reported `register_firing_path_unresolved`. The duty in the old phrase still held for the first two rounds, so the phrase was kept; no exemption was made.

### Final state

The candidate that landed is commit `57e7b766`. Its [ledger](evidence/closeout.json) holds three receipts, the [review](evidence/round1-review.json), the [challenge](evidence/round2-challenge.json) and the [succession](evidence/round3-succession.json), and the validator accepted it with the state `continuation_authorization_required`. The merge was the user's decision.

Four chains ran on this round and returned 21 findings. Two more attempts were voided, one because the base had moved and one because the round had changed the controller itself. Every chain found real defects, since every chain read code written in this round. Each batch of fixes moved the candidate and gave the next chain something new. That is the "iterate until there are no findings" that the gate text forbids. It also says where to stop: at the end of the budget, the last step is a decision about each finding, not another chain. When the last round still has findings, the state is `continuation_authorization_required`, and the open findings go to a person with the change. The ledger lists six open findings, five of them P1. [Round 085](../085-p1-disposition-debt/plan.md) settled three of the points they raise.

### What this round taught

1. **A round that changes the reviewer cannot use succession on itself.** The predecessor's receipt records a controller hash that this very round has moved. It was tried twice; the refusal was the rule working as intended.
2. **All fixes come before the ledger.** The ledger is bound to bytes, and any later fix voids it. The succession round had to be repeated for this reason.
3. **A measurement must not disturb what it measures,** as in the second trap.
4. **An assertion must accept every valid output.** One that accepted only a hash and not `no_change` failed as soon as the evidence was committed. The succession round had reported this as a P2 a few minutes earlier.
5. **An anchor that reaches across packages breaks synthetic fixtures.** Pinning `.github/workflows/ci.yml` in the anchor table made the anchor gate fail first in another suite's synthetic repository, and two unrelated suites went down with it.

## Owners

- **Changed:** `skill-extraction-workflow` (gate text, validator, their tests, register) and `code-review` (chain contract, controller, their tests).
- **Checked and unchanged,** because their rules already cover this case: `testing-strategy` for the test layers and mutation evidence, `product-rd-workflow` for the shared-gate classification and the independent review, and `feature-risk-router` for the risk tag and its gates.
- **Not applicable:** `worktree-isolation`, whose first step was used but not changed; `defect-diagnosis`, since this was not the diagnosis of a single defect; and external skill packages, which own neither the receipt format nor the chain rules.
