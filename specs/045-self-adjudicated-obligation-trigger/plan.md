# 045: Two requirements the gate now checks, because skipping them left no trace

**Classification:** `gate implementation`, risk tags `shared-gate` and `release-ops`. The impact-chain gate (`impact-chain-gate.rb`, run by `check-ccl-skills.sh`) gets new reasons to refuse a change. Trust, credentials and permissions are not affected. Status: done, landed through PR #44.

## The problem

Change 044 (PR #42) withdrew some claims that went too far. At the same time it turned several requirements into advice. Five challenges in a row (a challenge is a review that tries to break the change) then showed how to skip them:

| Requirement | How to skip it |
| --- | --- |
| Measure the routing bank after changing a skill's description. The bank, `eval/routing-tasks.jsonl`, is a list of user requests, each with the skill that should handle it | Change the description, do not run the bank, and send the change to review. **Nothing shows that a step is missing** |
| Record a regression in a neighboring skill as blocking; only an independent review may waive it | If the bank was not run, there is no finding to record |
| Give each result a class, or leave the round `interim` | Leave the class out, and every static check still passes. Or write "stable success" for a correction; the class was not a required field, so a reviewer had nothing to reject. Or write `interim`, which blocks nothing |

All three have the same shape: **the person who is bound by the requirement decides whether it applies, and skipping it leaves no trace.**

## The two triggers

Both look at a fact in the diff. Neither tries to interpret text.

**A. A change to routing needs bank evidence.** If a round changes the `description` of a `SKILL.md`, or `eval/routing-tasks.jsonl`, a row in the source register, the table that must have a row for every change to a shared skill, must contain `bank-evidence: <locator>`. The locator has the same form as `firing-path:`, either `command:` with an executable changed in the round, or `file:` with a changed Markdown file and an anchor in it. Someone who decides not to run the bank writes `bank-evidence: downscoped:<token>`, where the token gives the reason. So that this decision leaves a trace too, exactly the same `downscoped:<token>` must be recorded in the plan, on a line added in the same round to any `.md` file under `specs/`. Without either, the gate refuses with `impact_chain_bank_evidence_missing` and names the owner.

**B. A row with evidence needs a result class.** Every new row that contains `behavioral-evidence:` must also contain `result-class: failure|stable-success|insufficient-evidence`. If it does not, the gate refuses with `impact_chain_result_class_missing`.

Both refusals use the existing form of the `impact_chain_*` messages; no new output channel was added. Each says what is missing and how to fix it. The plan wanted each to name the file and the row as well, but the message for A names only the changed file, and the message for B only the row.

### Rules that go with them

- **A round is judged only by the rules its own register declares.** The gate looks for the declaration of the fields in `source-register.md` at the head of the round. Without this, the new fields would have refused 34 of 64 real merges in the replay (trigger A alone: 5). A cutoff by date or commit was rejected, because it would drift away from the rule change it stands for. Listing the 34 merges as exceptions was rejected too: the replay supports only one message with a fixed list of commits, and 34 entries would have made that guard worthless.
- **The declaration must be ordinary text.** A table row that quotes it does not count.
- **Removing the declaration is refused** (`impact_chain_grammar_withdrawn`). To withdraw the requirement, remove the checks themselves, in a separate change with its own review; the error message names this way. There is no waiver in the data on purpose, and the message must not promise one.
- **Every skill whose description changed needs its own evidence,** within the same round. (The gate calls such a skill the *owner* of the change.) Evidence for the bank file may be in any row of that round.
- **The evidence may not point into the owner's own package,** however the path is written. A change is not evidence about itself.
- **Creating a skill counts as a change to routing;** so does renaming one and rewording its description in one commit, or deleting its description. When a skill is created, renamed or deleted, only two cases do not count: a skill whose file is gone because it was deleted or renamed, and the new name in a rename that Git can prove, if the description stays the same.

### Trigger or removal?

In this repository, some earlier checks were broken again and again because they only approximated what they meant to test, and in the end the ability they protected was removed (`specs/043-evidence-class-source-refuted/frozen-acceptance.md`). These two triggers test the fact itself: did this field change, is this key there. Skipping either step also leaves something that can be detected, a missing locator or a missing key, and that is what the weakened requirements had lacked. That is why adding a check was the right answer here.

## What this does not solve

- **B catches a missing class, not a wrong one.** The author still picks the value. The gain is that a silent omission becomes a visible claim, which a reviewer can reject. Nobody may claim that this ends authors judging their own work.
- **A checks that the evidence exists and can be found, not what it says.** It does not check that the bank ran at least 10 times or that the neighboring cases were included.
- **`interim` still blocks nothing.** It is a reporting status.

## Acceptance matrix

`test_impact_chain_self_adjudication.sh` tests rows A1 to G4; C1 is a mutation run. A case that expects a refusal also checks which refusal it is.

| # | Input | Verdict |
| --- | --- | --- |
| A1 | A description changed; the owner's row has `bank-evidence: command:<changed executable>` | **pass** |
| A2 | The same without `bank-evidence` | **fail**, `impact_chain_bank_evidence_missing`, naming the owner |
| A3 | `eval/routing-tasks.jsonl` and the body of an owner changed, no `bank-evidence` | **fail**, the same |
| A4 | As A2, with `bank-evidence: downscoped:<token>` and the token in this round's plan | **pass** |
| A5 | As A4, but the token is in no plan | **fail** |
| A6 | Only the body of a `SKILL.md` changed | **pass**, not triggered, so that edits to the body do not bring in the bank requirement |
| A7 | The evidence points into the owner's own package | **fail** |
| A8 | Only the bank file changed, no owner, no evidence | **fail** |
| A9 | Only the bank file changed and there is **no register row at all** | **fail** |
| A10 | Two owners changed descriptions, one has evidence | **fail**; each needs its own |
| A11 | A pointer to its own package, written as `command:` | **fail**; the path is forbidden, not one spelling |
| A12 | Round 1 changes only the bank, with evidence; round 2 changes only the body of an owner | **pass**; rounds do not affect each other |
| A13 | `bank-evidence: downscoped:-` | **fail**. A token needs at least 8 characters and starts with a letter or digit; `-` would match any list item |
| A14 | A pointer to its own package, written as `./skills/<owner>/…` | **fail**; paths are normalized first |
| A15 | `downscoped:evidence`, matching the word "evidence" in an unrelated line | **fail**; the plan must contain `downscoped:<token>` exactly |
| A16 | The first description of a new skill, no `bank-evidence` | **fail** |
| A17 | The row's token is only the beginning of the token in the plan | **fail** |
| A18 | A rename and a new description in one commit, no `bank-evidence` | **fail** |
| A19 | The description is deleted, the file stays, no `bank-evidence` | **fail** |
| B1 | A new row with `behavioral-evidence:` and a valid `result-class:` | **pass** |
| B2 | The same without `result-class:` | **fail**, `impact_chain_result_class_missing` |
| B3 | A value that is not on the list | **fail**, naming the valid values |
| B4 | A new row without `behavioral-evidence:` | **pass**, not triggered |
| B5 | A round that changes only the bank, whose row has no `result-class` | **fail**; B looks at all rows, not only those of changed owners |
| G1 | The register at the round head does not declare the fields | **pass** |
| G2 | The base declared them, the head removed the declaration | **fail**, `impact_chain_grammar_withdrawn` |
| G3 | The declaration is removed, but its text appears in a table row | **fail** |
| G4 | The message when a withdrawal is refused | names only remedies that exist |
| C1 | Mutation: remove each refusal | **fail**, and only in the cases that belong to it |

## Verification

- Removing the refusals one at a time turned exactly the matching cases red: 14 for the bank evidence, 3 for the result class, 2 for the declaration. The suite had 26 cases when this was measured; A19 and G4 came later, and the record has no mutation run that includes them.
- The replay of real merges stayed at **64/64** with the same verdict.
- This change's own register row meets trigger B.
- A new `test_*.sh` file has to be registered; `test_regression_runner_registration.sh` checks that.
- Run before and after the change: `check-ccl-skills.sh`, `check-public-sanitization.py`, `check-markdown-links.py`, `check-spec-references.py`, and the whole regression runner with `--full` (26 fast and 7 heavy suites). All four checkers are required because 044 had run only the first one, and CI then failed after 16 seconds on the last one, `check-spec-references.py`.
- On the pull request, all seven CI jobs, including `repository-gates`, had to turn green.

**Run the whole lane.** The first CI run was red although five hand-picked suites had passed locally: `test_check_ccl_impact_chain_refscripts.sh`, with 91 fixture rows, needed the new field too.

**If the gate cannot find the base commit, it must say so and exit 1.** The plan asked for the word UNAVAILABLE; the gate prints `impact_chain_merge_base_missing`. Passing because the diff could not be computed would repeat the original problem. The new checks look only at rows added in the round, since the register is append-only and old rows cannot be rewritten.

## Reviews

The reviews had to ask explicitly whether the two triggers were themselves only approximations, and whether there was a way around them that leaves no trace. That is where 044 had failed to converge in five rounds, so more self-checking was not enough. Merging needed the user's explicit permission.

By `codex`, at least 14 review rounds; the matrix rows A7 to A19, B5 and G1 to G4 came out of the implementation and those reviews. All real findings were fixed. What they taught:

- **A case that expects a refusal must set up only the one condition it tests.** Three times a fixture did something extra and so hid the path it was meant to test. For example, A3 also changed an owner, which concealed that a change to the bank alone was not checked at all.
- **Searching for a substring confuses "is recorded" with "happens to contain".** This came back four times: a token as a prefix, a token as a common word, a path spelled differently, and the declaration quoted in a row.
- **A test that passes only before the commit is wrong.** The case for "rules not declared yet" read the clone's HEAD, and after the commit that HEAD contained the declaration. The fixture now removes it.
- **Do not call a gap a "conservative limit".** The first description of a new skill was described that way until a review pointed out that it is the largest routing change there is.
- **Numbers written into a record go out of date.** The mutation counts were wrong twice after new cases had been added. Measure again after every change.
- **Ask the opposite question.** A challenge that looked only for valid changes being refused found the error message that promised a remedy that did not exist, and case A19 along the way.
- **Split a large review package so that each part can be judged alone.** The package is what the reviewer gets: the diff and its context. This one was 213 KB and the limit is 200 KB. After the first split, all three reviews only said that they had been given one part of the change; the second repeated the implementation in every part and produced two real findings.

Two findings were not faults in the change. One package had no test output, so it was extended. The missing waiver was reported a second time and rejected, because leaving it out is intended.
