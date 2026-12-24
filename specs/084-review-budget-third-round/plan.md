# 084: A third review round when a fix changes what lands

**Status:** landed on 2026-09-01 through PR #104 into `dev`. Most of it is gone. On 2026-09-11 [the review lane was simplified](../127-review-lane-simplify/evidence/) through PR #156 (commit 176f19b5). The limit on review rounds, the third round, the ledger of all reviews and its validator were removed, and a simpler check took the place of the one at merge (see [round 085](../085-p1-disposition-debt/plan.md)). Today every change made after the last review gets a review of just that change, and no hash ties the reviews together. One thing from this page still applies, in `code-review`: the rule for starting a review chain that continues an earlier one. It has changed since, as D3 says. Today's rule for the lane, and why the hashes are no longer compared, are in `skills/skill-extraction-workflow/references/dual-track-review-gate.md`, under "The extraction review lane: one review, one challenge". The rest of this page describes how it worked until then.

**Classification:** risk tags `shared-gate` (the main one), `release-ops` and `api-contract`. No user interface changes. Security review was not required, because the security posture did not change: no trust boundary, untrusted input, sensitive sink, credential or visibility of data is touched. What was relaxed is how many review rounds the agent may run on its own. A person can still authorize more reviews (`continuation_authorization`), and the reviewer still only reads and gets a limited input.

Terms on this page and in rounds 085, 107 and 112:

- An AI agent writes a change and starts its reviews; it is also called the **author**. Another AI model does the reviews. The **user** gives the task and decides on the merge.
- The **lane** is the review path for changes to shared skills: one review, then one **challenge**, a review that tries to break the change. Each of these steps is a **round**. With a number, as in "round 085", a round is a whole piece of work with its own folder in `specs/`. Numbers with # are pull requests.
- The **candidate** is the diff that is about to land. It is **frozen** into one file, the **packet**, which the reviewer gets, and identified by the hash of that packet, `candidate_sha256`.
- A **chain** is a sequence of rounds under one ID, with a fixed number of challenges, its **budget**. A **succession** is a second chain that continues an earlier one. It starts with a challenge.
- The **controller**, `skills/code-review/scripts/review_gate.py`, runs each round and prints the result as JSON: the findings, each graded from P0 (the most serious) to P2, and the hash of the candidate. The author saves it as a file, the **receipt**. The **wrapper**, `extraction_review_gate.sh`, starts the controller with the budget of the lane.
- At the end the author writes a **closeout ledger**, `closeout.json`, which lists the receipts. A **validator** (`validate_extraction_review_state.py`, since removed) checked it.
- The **owner** of a rule is the skill that the rule belongs to. The hash of the **owner's package** covers that skill's `SKILL.md` and `references/`.

## The problem

The gate text, the rules for this lane in `dual-track-review-gate.md`, contradicted itself. It said that every non-trivial fix needs at least one more challenge. It also set the schedule to one review and one challenge, with all fixes held back until after the challenge. Under that schedule the extra challenge could never run. The rule dated from a budget of zero to four challenges. Round 068 cut the budget to one, to stop reviews that never came to an end, and round 077 spelled out that fixes are held back. Neither round reread the list of bad practices, where the old rule stood.

So the fixes made after the challenge landed without any challenge. The validator could not accept a ledger for the code that landed, and the only check left was a person reading the PR. The same text says that a person's review without a challenge does not count.

### Causes, by weight

1. **Main cause: nothing compared what landed with what was reviewed.** The validator was strict inside the ledger, where every receipt that counted as a round had to match the ledger's candidate. But the author supplied that candidate, and nothing tied it to the merged tree. With such a check, this failure would not have happened.
2. **Not a cause, but what exposed it: the outdated rule.** Without it the hole would still be there, only unseen. The most visible symptom was not the root cause.
3. **A second control that failed.** The closeout reported lanes and rounds, not which candidate they covered, so fixes that landed without a challenge never showed up as a failure. The report was kept all the same, as a second control.
4. **Two possible causes, each with a single clue.** Nothing was done about them. A comment in the validator said that a future change of the budget would need an edit in only one place of that file. It expected another number, not a budget that depends on whether the candidate changed. And receipts had recorded `candidate_sha256` all along, but nobody had asked whether it matched what landed.

The fix is a check for this class of failure, not for this one case: the candidate that lands must have been through a challenge, and there must be a way to satisfy that. Without such a way, the check would block every change that needed a fix after its challenge.

### Rejected

- **Delete the rule.** The contradiction would disappear, and the hole would become permanent and invisible.
- **Raise the budget to two.** Of the 14 result files already in the repository, 13 record a budget of one and would become invalid; the other is a run without a verdict. Every change would also pay for one more challenge, the most expensive step, even when nothing had been fixed.

## Scope and evidence

- **In scope:** the gate text, the wrapper, the validator and their two test suites; in `code-review`, the rules for chains (`references/staged-review-contract.md`), the controller and its chain tests; rows in the source register, the table that records the reason and the evidence for changes to shared skills.
- **Out of scope, unchanged:** the general limit of zero to four challenges per chain, the meaning of a person's `continuation_authorization`, and the choice of reviewer clients and what is sent to them. The single review for wording-only changes was to stay as well, but the check that landed asked for a ledger there too (D7).
- **Affected:** the implementation, the tests, the review gate itself, the next agent who reads the schedule, and CI, which reads the receipts but cannot see how they were made. Product intent and user interface are not affected.
- **Kind of result:** it corrects a failure that was really observed.
- **Depth:** `generator/tooling change` and `full workflow extraction`, two of the levels that `skill-extraction-workflow` defines, because this change alters how a gate decides, and the code behind that decision, not only wording.
- **Sources:** the 14 old result files, found with `find specs -path "*/review/*" -name "*.json"` and read for budget, round and number of findings; the code of the controller, the validator and the wrapper; the gate text; and the two register rows that had set and then hardened the budget. No outside source: the change encodes a constraint of this repository and claims nothing about the state of the art. No source that keeps growing either, so there is no `covered-through` mark, which says how far such a source was read.
- **Done when:** every test layer has cases that failed before the change, and removing a condition that protects something makes the right case fail; the old receipts are still valid under the new validator; this change passes the old rule itself; the impact-chain gate, which wants a register row for every changed skill on its list, passes when `CCL_SKILL_BASE_REF` names the base to compare with; the new tests are registered; and all of CI is green.

## Design

### D1: The trigger is a changed candidate, not a label

A third round is required when the candidate that lands has a different `candidate_sha256` from the one the last challenge read.

The other option was "a P0 or P1 finding was marked as fixed". But the author sets that mark, and the gate text itself says that a label which no test can confirm is only the author's judgment of their own work. A hash cannot be changed by editing a label, only by changing the bytes, and it is exactly the property that matters: a challenge has seen what lands. If nothing changed, because every finding was accepted, refuted or older than the change, there is no third round and no extra cost.

### D2: A second chain, not a larger budget

Every round of a chain must have the same budget, and the budget is part of the hash of the review's scope. It cannot be raised halfway: that breaks the chain. A conditional budget is therefore impossible inside one chain.

- **Phase one:** a chain with a budget of one, a review and a challenge, both on candidate A. Its receipts need nothing that the old ones lack, so the old ones stay valid. New ones also carry the fields of D3, left empty.
- **Phase two, only when D1 applies:** a second chain, also with a budget of one. It starts with a **challenge** on candidate B, which is A plus the whole batch of fixes. The receipt of that challenge points to the last receipt of the first chain.

This is not a workaround. A fix to the owner's `SKILL.md` or to Markdown in its `references/` breaks the chain anyway, because the chain is bound to the hash of the owner's package.

One long-standing misreading was corrected on the way: a changed candidate alone does not break a chain. The controller only records it as a reason for the author to check the change again. What breaks the chain is the hash of the owner's package, and that hash leaves out `scripts/`. After a fix that touches only scripts or tests, the same chain can go on, as far as its budget allows.

### D3: When a challenge may open a chain

A chain may start with a challenge only if `--predecessor-chain-result-file` names a receipt that meets all of these conditions:

- It has schema version 3 and the status `passed` or `findings`, and it belongs to a chain that the controller tracked.
- It is the last round of that chain.
- Its review scope equals the current one. If the stage, the depth, the risk tags or the budget of the review differ, the chain is refused. The hash of the owner's package may differ, because a fix changes it.
- Its candidate **differs** from the current one. The same candidate is a repeated round, not a succession, and is refused. Otherwise the mechanism could be used to buy extra budget.

The version that landed also required the same controller and the same choice of owner skills, and it refused a predecessor that was itself a succession. The rule has changed since:

- Round 085 added that a chain cannot continue itself. The controller refuses it (`skills/code-review/scripts/review_gate_plan.py`), but the contract named below does not mention it.
- Since 2026-09-09 (commit 141ea8ed) the reviewer of the earlier round may have been given more to read than the candidate.
- Since 2026-09-10 (commit 7b8c1c8a) the earlier chain may also have ended with its review, as long as the receipt of that review shows the challenge as unused.

The rest of today's rule is in `skills/code-review/references/staged-review-contract.md`, under "Chain succession".

The focus of the new challenge, the question that it is told to examine, must differ from every focus of the first chain. Receipts gained the fields `predecessor_chain_id`, `predecessor_result_sha256` and `predecessor_candidate_sha256`. A fourth, `predecessor_challenge_focuses`, was added during the reviews, because without it the controller's last step, `complete`, refused every succession.

### D4: The wrapper does not change

The first draft wanted the wrapper to let the succession options through and to refuse a third chain. Reading its 22 lines showed that the first was not needed and the second not possible. Its only check on options was a loop that refused `--challenge-b*`, so the new option passed through already. And it keeps no state between rounds, so it cannot count chains. The limits of the lane are therefore all in the validator (D5).

### D5: Two cases in the validator

The wrapper's budget stays at one. Two constants were added, `LANE_MAX_CHAINS = 2` and `LANE_MAX_ROUNDS = 3`, and every number is still derived from the constants. This keeps the earlier rule that the budget is fixed in only two places, the wrapper and the validator.

- **The ledger names the candidate that phase one reviewed.** Nothing was fixed. The old checks apply, each one unchanged. All old receipts belong here.
- **The ledger names a different candidate.** Something was fixed. There must be a phase-two challenge bound to the ledger's candidate, with a valid pointer to phase one. If it is missing, the validator fails. **This is the new refusal.** The old rule, that every receipt that counts matches the ledger's candidate, became: receipts of phase one match candidate A, which the pointer names, and receipts of phase two match candidate B.

An earlier hardening refused a chain with more rounds than the wrapper can produce. It stays, as two limits: at most two rounds per chain, and at most three rounds in at most two chains for one change. Only one new shape is allowed, a third receipt with a valid pointer.

The plan gave the new form of the ledger schema version 4. The ledgers that landed still say 3.

### D6: The gate text

- The schedule has three rounds. The third is marked as conditional, and the condition is named.
- The rule "always do at least one re-challenge after a non-trivial fix" becomes conditional, on the same condition as in D1.
- The description of the validator covers the two cases.
- The count across chains is at most two chains and three rounds. As before, starting over with a new chain does not reset it.
- The sentence that a person's review of the PR does not count stays **word for word**. It was right all along. The gate had silently relied on such a review; now it no longer does.

What the rewritten rule keeps, point by point:

| In the old text | Now |
| --- | --- |
| The reason: fixes from the first round can bring in bugs themselves | Kept, as the reason for the third round |
| Challenge at least once more after a fix | Kept, with a condition: if the candidate that lands differs from the challenged one, challenge once more. It can now be satisfied and checked |
| Do not stop after a single challenge (the heading of that rule) | The plan kept the heading. The version that landed has a new one, "Landing a fix batch no round ever saw" |
| Do not open a new round for every tiny edit | Unchanged. D1 does not contradict it: the third round comes once, for the whole batch of fixes, and only if the candidate changed. The plan also said that a change of wording does not trigger it, but the hash makes no such difference: every changed byte counts |

### D7: A check at merge

This is the part that carries the weight. Before this change, neither the CI workflows nor `check-ccl-skills.sh` looked at the closeout state, the ledger, the receipts or the chains. The agent ran the validator if it chose to, and filled in the candidate itself. A third round alone would have changed nothing that a machine checks; it would have been one more duty in a document. The repository's own rule says that a duty which nothing enforces is a defect of the gate and needs a mechanism.

So a change under `skills/` must carry a valid closeout ledger bound to **the candidate that lands**. A new script, `review_ledger_binding.py` (since removed), checked this in CI. The plan exempted wording-only changes. The version that landed did not, because the check could not tell a real proof of such a change from a file written by hand.

A ledger cannot contain its own hash. If the ledger counted as part of the candidate, the tree that holds it could never match it. So the candidate covers `skills/` only (the version that landed also covered `.github`):

- The last round freezes the diff of those paths, `git diff <merge base> -- skills`.
- The ledger and evidence go into the `evidence/` folder next to the plan, **outside the candidate**, so committing them does not change the hash.
- In a clean checkout, CI computes the SHA-256 of the same diff, requires it to equal the ledger's `candidate_sha256`, and runs the validator on the ledger.

It follows that the last round must run on a **committed, clean tree**. In a dirty one the packet contains uncommitted changes, and CI can never compute the same hash.

The check has limits. A ledger for a packet that the author assembled by hand (`--diff-file`) cannot be recomputed in CI, so it is refused, not waved through. The check cannot detect an author who leaves out earlier rounds or forges a ledger. As before, keeping the ledger complete and genuine is the author's responsibility.

## Does the design hold up in use?

| Question | Answer |
| --- | --- |
| Does it work on its own author? | This change has to pass the new check itself, against the same base that CI uses. Its fixes change the owner's Markdown, so they need phase two, and the change has to close itself with its own mechanism. If that fails, the design is wrong. |
| What does the cheapest routine change pay? | Nothing extra. A change with no findings, or with all findings accepted, costs the same as before. A change with fixes pays for one more challenge, two to five times the tokens of a review. The user accepted this cost explicitly. |
| What does it protect against? | Content that lands without having been challenged. **Not** an author who leaves out history, forges the ledger's candidate or skips the wrapper. |
| Is there evidence that the new refusal works? | Not from old receipts. They all belong to the case without a fix and pass trivially. Fixtures with a landed fix have to be built. |

## Tests

| Layer | What | Expected before the change |
| --- | --- | --- |
| Wrapper, `test_extraction_review_gate.sh` | Refuses `--challenge-b*`, lets the succession option through, refuses a third chain | fail |
| Validator, `test_validate_extraction_review_state.sh` (since removed) | The case without a fix passes; a missing phase two fails; with phase two the ledger is accepted; a false succession on the same candidate fails; over the lane limit fails | fail |
| Controller, `skills/code-review/scripts/test_review_gate.sh` | A first-round challenge needs a valid predecessor; another scope, the same candidate or a repeated focus is refused | fail |
| Old receipts | All valid under the new validator | pass, and must stay so |
| Registration | Every new `test_*.sh` is registered in the regression runner; passing locally does not mean CI runs it | fail until registered |
| Impact chain | `check-ccl-skills.sh` with `CCL_SKILL_BASE_REF` | fail until the register row lands |
| End to end, device, browser | Not applicable: nothing runs on a device or in a browser | none |

Every condition that protects something must be removed once on purpose, as a **mutation**, to prove that a test depends on it. Removing one condition of D3 must turn exactly the assertion for that condition red. Removing the lane limit must turn the over-limit fixture red. A non-zero exit alone does not count.

Two things turned out differently. The wrapper did not change (D4), so its suite did not either. The controller tests went into the existing suite that the table names; the plan had wanted a separate file.

**Register rules for this change.** The plan was to touch the register only once; in this repository even an added comment counts as touching it a second time. In the end eight commits added 13 rows. Each row must carry `behavioral-evidence: RED-baseline` (a test failed before the change), `observed-failure: yes`, `result-class: failure` and a `firing-path:`, the pointer to the new test command. An **anchor**, the phrase in a rule's text that a row points to, must be unique, have at least 16 characters and contain one of the gate's words of obligation, such as "must". The two older rows on the budget are never edited in place; the first new row points at them as superseded.

## This change under its own gate

Here the plan contradicts itself. The table under [Does the design hold up in use?](#does-the-design-hold-up-in-use) expects this change to close itself with the new phase two. This section of the plan required it to pass under the **old** rule: a review and a challenge, every fix held, the challenge bound to the frozen first candidate, and the whole batch of fixes landing afterwards. It forbade reviewing this change with the third round that the change was adding, because that would be circular. In the end the table was right: the fixes changed the candidate, and the change closed with a succession, the third round that it had just added.

## Results

These numbers were taken while the work was still going on. Where the final number is known, it is given as well.

- **Controller:** 257 checks pass, 261 in the final version. The six succession cases failed on the unchanged controller and pass with the change; the existing checks were not affected.
- **Validator:** all pass, including seven succession cases. With the validator put back to the old version, the case with a valid phase two fails with "controller receipt 1 does not bind the ledger candidate", exactly the rule this change replaces.
- **Check at merge:** 11 cases pass, 21 in the version that landed. The check accepts and refuses what it should, does not refuse valid input, and does not disturb the tree that it hashes.
- **Fast regressions:** 41 suites pass, the new ones registered, none unregistered.
- **Repository checks:** rc=0 with `CCL_SKILL_BASE_REF=origin/dev`, including the private-name scan, the impact chain and the table of pinned phrases (`contract-anchors.tsv`).
- **On itself:** without a ledger, the new check refused this very change and named its candidate at that time, `ecdde3a2…`. With the ledger for the final candidate, it passed.
- **Old receipts:** the budget constant did not move, so they stay valid byte for byte. A ledger without a succession takes the old path, check by check.

### Two traps, found and fixed

1. **Tests that passed without the change.** The four refusal cases for succession first checked only `reason_code=review_chain_invalid`. The **old controller returns the same code** for the same options, so they passed before anything was written. They now check the message specific to succession, and the case without a predecessor also checks that this message does **not** appear. An assertion must depend on something the defect changes.
2. **A check that disturbed the tree it hashed.** The check at merge imported the controller, and Python wrote `__pycache__` under the reviewed path. The untracked binary file made it impossible to freeze the input. The script now sets `sys.dont_write_bytecode = True` before any import, and its own suite tests for this kind of defect, a measurement that changes what it measures.

### Where the work left the plan

- **The planned change to the wrapper was dropped** (D4).
- **Order of the tests.** The controller half was written test first. In the validator half the code came first and the cases after. The failing baseline was obtained afterwards, by running the cases against the old version. This is recorded as a deviation and not reported as test first.
- **Register row.** The first draft of the `code-review` row named a path in the `skill-extraction-workflow` package, and the impact-chain gate refused it (`impact_chain_row_ambiguous`). Each row now names one owner's package.
- **An old anchor.** Rewriting the first item of a list in the gate text broke the anchor of an existing register row, and the gate reported `register_firing_path_unresolved`. The duty in the old phrase still held for the first two rounds, so the phrase was kept; no exemption was made.

### Final state

The candidate that landed has the hash `348ac98f…`. Its [ledger](evidence/closeout.json) holds three receipts, the [review](evidence/round1-review.json), the [challenge](evidence/round2-challenge.json) and the [succession](evidence/round3-succession.json), and the validator accepted it with the state `continuation_authorization_required`. The merge was the user's decision.

When this part was written, the candidate was still `57e7b766…`. Four chains had run on this change and returned 21 findings, and two more attempts had been voided, because the base had moved and because the change had touched the controller itself. After that, the succession ran three more times on new candidates and returned 2, 1 and 2 findings. The ledger lists only three of all these rounds: the review, the challenge and the last run of the succession. The validator cannot see the others. Every chain found real defects, since every chain read code that this change had just added. Each batch of fixes changed the candidate and gave the next chain something new. That is the "iterate until there are no findings" that the gate text forbids. It also says where to stop: at the end of the budget, the last step is a decision about each finding, not another chain. When the last round still has findings, the state is `continuation_authorization_required`, and a person gets the change together with the open findings. The ledger lists six open findings, five of them P1. [Round 085](../085-p1-disposition-debt/plan.md) settled three of the points they raise.

### What this change taught

1. **A succession cannot reach across a change to the controller.** The predecessor's receipt records the controller's hash, and the change has moved it. It was tried twice; the refusal was the rule working as intended. The succession in the final ledger was possible because the controller did not change after the review.
2. **All fixes come before the ledger.** The ledger is bound to bytes, and any later fix voids it. The succession round had to be repeated for this reason.
3. **A measurement must not disturb what it measures,** as in the second trap.
4. **An assertion must accept every valid output.** One test compared the last commit with the one before it and accepted only a hash. The commit that added the evidence touched no covered path, so the check rightly answered `no_change`, and the test failed. The succession round had reported this as a P2 a few minutes earlier.
5. **Pinning a phrase in a file outside the skills breaks other suites.** The table `contract-anchors.tsv` lists phrases that must stay in their files. The test suites build small throwaway repositories. When a phrase from `.github/workflows/ci.yml` was added to the table, the check on it failed first in the throwaway repository of another suite, and two unrelated suites went down with it.

## Owners

- **Changed:** `skill-extraction-workflow` (gate text, validator, the new check at merge, their tests, register) and `code-review` (rules for chains, controller, their tests).
- **Checked and unchanged,** because their rules already cover this case: `testing-strategy` for the test layers and mutation evidence, `product-rd-workflow` for the shared-gate classification and the independent review, and `feature-risk-router` for the risk tag and its gates.
- **Not part of this change:** `worktree-isolation`, whose first step was only used; `defect-diagnosis`, since this was not the diagnosis of a single defect; and external skill packages, which own neither the receipt format nor the chain rules.
