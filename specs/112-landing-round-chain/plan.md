# 112: Let several reviewed rounds land together

**Status:** landed on 2026-09-02 through PR #125 into `dev`, with version 0.14.0; a second set of reviews and fixes followed on 2026-09-03 through PR #126. All of it was removed on 2026-09-11 through PR #156, when [the review lane was simplified](../127-review-lane-simplify/evidence/) (commit 176f19b5). No check at merge compares the hash of a pull request's diff with the hash of the reviewed diff any more, so the reviews of several rounds no longer have to be combined. The rest of this page describes how it worked until then.

**Classification:** implementation of a shared deterministic gate, `skills/skill-extraction-workflow/scripts/review_ledger_binding.py`, which was a required check in CI. The change added a way to be **accepted**, and so changed what acceptance means. The rules require a plan in the repository for that.

[Round 084](../084-review-budget-third-round/plan.md) explains the terms. In short: the **candidate** is the diff that is about to land. For a review it is **frozen** into a file, the **packet**, which the reviewer gets and which may have at most 200,000 bytes. The **controller**, `review_gate.py`, freezes the packet, runs the reviews and prints the result of each, which the author saves as a **receipt**. A **challenge** is a second review, which tries to break the change. A **ledger** records the external reviews of one candidate and its hash. The finished one is the **closeout ledger**, and the **validator**, `validate_extraction_review_state.py`, decides whether it is accepted. A **round** is one reviewed piece of work on its own branch. Two more terms belong to this page:

- A **promotion** is a pull request that brings the rounds collected on `dev` to `main`.
- The **first-parent chain** is the history of `dev` if one follows only the first parent of every merge commit. The first parent (`p1`) is the state of `dev` before the merge. The second parent (`p2`) is the last commit of the branch that was merged.

## The problem

The check at merge accepted two kinds of evidence: one ledger for the whole candidate or, since [round 107](../107-landing-partition-manifest/plan.md), a manifest that splits the candidate by path. Neither fits several rounds that lie on top of each other. That was the case when rounds 108, 109 and 110 waited on `dev`:

- Rounds 108 and 109 had both added rows to the source register, `references/source-register.md`, which is append-only. A split by path puts this file into a single part. The hash of that part matches no review, because no review saw both additions together.
- Every ledger was made against the state of `dev` at its time. The one of round 109 was made against `f156079`, which already contained round 108. The promotion was compared with `54e0f36`, the last commit of `dev` that `main` already contained.

So version 0.13.0 needed three pull requests, #121 to #123, each ending at the merge commit of one round. That was a workaround; the check itself could not handle stacked rounds. Round 107 had solved "one round is too large" but not "several rounds are stacked". A comment in `ci.yml` admitted it: "Binding several queued candidates as one is unsolved".

### What the real history showed

Before anything was changed, the promotion that had failed was examined, from the base `54e0f36` to `fa0a7de`, the last commit of `dev` at the time. Going back along the first parents to the first commit that the base already contains gives three steps, all of them merge commits:

| Commit on `dev` | `p1` | `p2`, the end of the round's branch | Same tree as an automatic merge | Had `dev` moved on since the branch began? | The existing check, run on `p2` with `p1` as the base |
| --- | --- | --- | --- | --- | --- |
| `fa0a7de` (#119, round 110) | `6f91948` | `c2d9551` | yes | yes | passes with the ledger of round 110 |
| `6f91948` (#120, round 109) | `f156079` | `18a94a0` | yes | no | passes with the ledger of round 109 |
| `f156079` (#118, round 108) | `54e0f36` | `fd574b4` | yes | no | passes with the ledger of round 108 |

Every round had already been accepted on **its own** base, and every merge commit was exactly what Git produces by itself. All that was missing was a check that follows this chain.

### Root causes

1. **The design (main cause).** The check knew two shapes: one hash with one ledger, and a split by path. Stacked rounds need a third, a split by history. Round 107 had put this case and the merge queue together under "combining is unsolved". That hid the fact that this case can be solved, because every round already has its evidence.
2. **A missing control.** When a round lands on `dev`, CI has already compared it with its evidence. At the promotion this proof was thrown away, because the check could not walk back through the history.
3. **Late discovery.** Round 107 was accepted on one real input, a single large candidate. Nobody tried several stacked rounds. The difference showed only when 0.13.0 was promoted.
4. **A cheap workaround.** Promoting in three steps worked and cost little, so the gap in the check looked like something one simply works around. The idea for a real fix had been noted down, but nothing started the work.

The remedy is in the code: the check follows the chain, it insists on automatic merges, and the comment in `ci.yml` tells three cases apart. These are one change that is too large (solved in round 107), several rounds on `dev` (solved here) and a merge queue (still unsolved). A reminder to people, such as "do not promote in steps next time", counts neither as the cause nor as the remedy.

## Scope

| # | Change | Kind |
| --- | --- | --- |
| 1 | `review_ledger_binding.py` can accept a candidate round by round along the first-parent chain, if neither a single ledger nor a manifest is accepted | a new way to be accepted |
| 2 | The body of the check becomes a function that can run on any checkout and base, so that every round is judged by the same code | structure; no existing verdict changes |
| 3 | Cases for it in `test_review_ledger_binding.sh`, failing first, and mutations | tests |
| 4 | What the chain means and how to promote, in `dual-track-review-gate.md` and `extraction-quickstart.md` | documentation |
| 5 | The comment in `.github/workflows/ci.yml`: stacked rounds are solved, a merge queue is not | comment |
| 6 | Rows in the source register, which only grows. One was planned, as the last commit; two landed with PR #125 and three with PR #126. Each names `test_review_ledger_binding.sh` as the test that enforces it | record |
| 7 | Version 0.13.0 → 0.14.0 in `packages/ccl-skills-npm/package.json` and `package-lock.json`, three places. A minor version, because the check gained a way to accept | release |

Out of scope:

- A merge queue (`merge_group`), which combines pull requests that are **not merged** yet. They have no merge commits, so the chain has nothing to hold on to.
- New fields in the receipts of `review_gate.py`, and the value of `MAX_PACKET_BYTES`.
- Nested chains, where the branch of a round is itself a chain (see D2).

## Design

### D1: Split by history, not by path

One option was to extend the manifest of round 107 so that several ledgers may cover one file. It was rejected. In a promotion, the diff of a shared append-only file is the sum of what two rounds added, and no round's review contains that sum. No split by path can separate it.

All content of a promotion comes in through the merge commits on the first-parent chain of `dev`. Some of them only bring `main` into `dev` and need no review (D4). In all others the second parent is the end of a reviewed branch, and the ledger of that round is bound to the diff from `merge-base(p1, p2)` to `p2`. This is exactly the candidate that the check computes when it runs on `p2` with `p1` as the base. So the check follows the first parents of HEAD. For each merge commit that brings in a round, it checks out `p2` in a temporary worktree and **runs itself** there with `p1` as the base.

### D2: The same check judges every round, with the tools of the tree that lands

Every round goes through the same code, with a single ledger or a manifest. The controller and the validator come from the **tree that lands (HEAD)**, not from the round's own checkout.

The first draft used the round's own tools, because CI had judged the round with them when it landed on `dev`. The challenge found the hole. A round could replace the validator on its own branch with a hollow one and bring a forged ledger; a later round could then put the real validator back. With the tools of its own time, the forgery would hold forever. With the tools of the landing tree, the real validator refuses it.

This has a cost. If the controller or the validator changed between a round and the promotion, the check may compute another hash than the one in the old ledger, or may no longer accept that ledger. That counts as a refusal, not as a pass.

A round is never judged by following the merge history of its own branch. Each step must be accepted directly, by a single ledger or a manifest. Nested chains are out of scope, so the check cannot call itself without end.

### D3: Every merge must be exactly the automatic merge

For every merge commit on the chain, the tree that `git merge-tree --write-tree p1 p2` produces must equal the tree of the commit. Then the merge commit itself has added nothing to the automatic merge of its two known parents: no resolved conflict and no edit by hand. If `merge-tree` reports a conflict, the check refuses as well. The rule also applies to sync merges (D4).

The whole approach rests on this rule. It means that the content of every step comes either from a round that was accepted or from the target branch.

### D4: Three kinds of commits, of which one needs evidence

The check walks back along the first parents of HEAD until it reaches the first commit that is an ancestor of the **tip of the base** (`git merge-base --is-ancestor`). Everything below that point is already on the target branch. Each commit on the way is one of three kinds:

- **Sync merge.** `p2` is an ancestor of the base tip: an "update branch", or an earlier merge of `main` into `dev`. It needs no evidence, but its tree must still be the automatic merge.
- **Round merge.** Any other merge commit. The check must accept `p2` with `p1` as the base (D2), and the tree must be the automatic merge (D3).
- **Not a merge.** A commit with a single parent, such as a direct push to `dev`. It is **refused**, because no round reviewed its content.

A chain may have at most 64 steps (`MAX_CHAIN_STEPS`). The check also refuses if the walk ends at the first commit of the repository without meeting an ancestor of the base, or if the chain contains no round merge at all.

### D5: Order and messages

The existing ways come first, unchanged: a single ledger, if the whole candidate fits into one packet, then a manifest. The chain is tried only if both fail and `--paths` has its default value (`.`). With narrower paths a chain makes no sense, because each ledger is bound to a whole round; the check then says that it follows the chain only for the default paths.

If the chain is refused, the check prints one line, `rejected chain -> …`, with the first reason it met. That is either a step and what is wrong with it, or something about the whole chain, such as too many steps or a changed file that belongs to no round. The line appears next to the existing lines about refused ledgers and manifests.

### D6: File names as a safety net

If D3 holds, every file that differs between the base and HEAD was changed in one of the rounds. The check compares the names all the same, and refuses and names any changed file that belongs to no round. This is a safety net in case D3 is implemented wrongly. It costs a few calls of `git diff --name-only`.

### D7: The temporary worktree

- It is created with `git worktree add --detach` in the system's temporary folder, outside the repository. Inside the repository it would count as an untracked file in the paths that the check hashes.
- Its removal is verified: the exit code of `git worktree remove` is checked, `git worktree list` is read again to confirm that the entry is gone, and the folder must no longer exist. If the removal fails, the result is an `error`, not a pass.
- The check does not run `git worktree prune`, which works on the whole repository and would also remove entries that this run did not create. The first draft did run it; the review found that.
- If the worktree cannot be created, or if Git does not support `git merge-tree --write-tree` (before 2.38), the result is `review_ledger_binding_error`. That is a fault of the environment, not a verdict on the change. It blocks the merge all the same.
- The check writes no Python bytecode (`sys.dont_write_bytecode`, already in place). Where Git does not ignore `__pycache__`, the files in it would count as untracked files in the tree that is hashed.
- CI already checks out the whole history (`fetch-depth: 0`).

### D8: Limits, stated openly

- The chain proves the same narrow thing as before, now round by round: every byte that lands was in the packet of some external review. It does not prove that the review was honest or that it missed nothing.
- Every round is judged with the controller and validator of the landing tree (D2). A round that hollowed out the validator on its own branch could already have passed CI when it landed on `dev`, because no check inside the repository can judge a candidate that rewrites the validator. At the promotion, the real validator of HEAD judges it again, so the earlier pass does not carry over. If the validator of HEAD itself is hollow, the check still cannot see it. That is left to the people who review changes to the check.
- Pull requests in a merge queue still cannot be combined, because they have no merge commits yet. The comment in `ci.yml` now states exactly this limit.

## Acceptance matrix

The rows of rounds [085](../085-p1-disposition-debt/plan.md) and [107](../107-landing-partition-manifest/plan.md) still hold, except that a change that neither a single ledger nor a manifest covers can now also pass as shown here. New:

| Input | Verdict |
| --- | --- |
| From HEAD back to an ancestor of the base there are only round merges; each round has an accepted ledger or manifest on its own base; each tree is the automatic merge | `pass`. **This is the only new way to be accepted**; the next two rows are variants of it |
| The same, with a sync merge on top that brings the base in ("update branch") | `pass` |
| The same, but `dev` had moved on after a round's branch began, and the merge is still a clean automatic one | `pass` |
| A round has no accepted evidence for `p2` with `p1` as the base | `refuse: round <sha> … no accepted review evidence` |
| A round's ledger is bound to another hash, because something changed after the review | `refuse`, reported when that round is judged, as above |
| The chain contains a commit that is not a merge | `refuse: <sha> is not a merge` |
| The tree of a merge commit differs from `merge-tree --write-tree p1 p2`: a resolved conflict or an edit by hand | `refuse: <sha> tree differs from the automatic merge` |
| `--paths` is narrower, and neither of the first two ways accepts | `refuse`; the message says that the chain is followed only for the default paths |
| More than 64 steps, or the walk reaches the first commit without meeting an ancestor of the base | `refuse` |
| A file that changed between the base and HEAD belongs to no round | `refuse: changed paths outside every bound round` |
| The whole candidate is at most 200 KB and has a single ledger | `pass`, as before; tried before the chain |
| The temporary worktree cannot be created, or `merge-tree` is not supported | `error`: exit code not 0, not a pass |

After a run, `git worktree list` is the same as before, and no byte of the tree that the check hashes has changed; a test case checks this.

## Evidence

**Failing first.** The first version (commit `f2e1485`) added 11 cases for the chain. On the old code ten of them failed. The other one, which checks that a run leaves nothing behind, passed there too, and so did all older cases. With the change all pass.

**Mutations.** On commit `f2e1485`, the check was changed in eight ways, one after the other, and the suite was run each time. The third and the last change each touch two conditions. After each one the file was restored and checked with `git diff --quiet`:

| What was changed | Cases that failed, named by what they expect |
| --- | --- |
| Every merge counts as automatic | 2: an edit by hand in a merge and a conflict resolved by hand are refused |
| A commit that is not a merge is skipped silently | 1: a direct push to the integration branch is refused |
| Every step counts as a sync merge, and a chain without a round is no longer refused | 6, all about evidence or the number of rounds: two rounds pass; a sync merge passes; a merge after `dev` moved on passes; a round without a ledger is refused; an outdated round is refused; the good chain still passes after all the refused ones |
| A round that is not accepted is ignored | 2: a round without a ledger and an outdated round are refused |
| The chain is also followed for narrower paths | 1: narrower paths do not follow the chain |
| The temporary worktree is not deleted | 1: after the run, `worktree list` and the tree that the check hashes are unchanged |
| Only the safety net (D6) is removed | 0. While D3 holds, nothing can reach the net; it is there only in case D3 fails |
| Every merge counts as automatic **and** the safety net is removed | the same 2 as in the first row; the edit by hand is now accepted instead of refused |

The safety net was also tested alone. With D3 switched off, the check was run on a synthetic repository with a file `smuggled.txt` hidden in a merge commit. It answered `rejected chain -> changed paths outside every bound round: smuggled.txt`. So the net still catches a smuggled file when D3 fails.

**The real case.** On a clean checkout of `dev`, the new check accepted the candidate that had caused all this, `54e0f36..fa0a7de` with rounds 108, 109 and 110, in 4.3 seconds: `review_ledger_binding_ok: the first-parent chain binds the landing candidate as 3 rounds`. It listed the ledgers of all three rounds, and the number of worktrees was the same afterwards. Before, this candidate could land only as three pull requests.

## Tests

| Layer | Plan | Command | Why |
| --- | --- | --- | --- |
| Script suite | add and run, failing first | `bash skills/skill-extraction-workflow/scripts/test_review_ledger_binding.sh` (since removed) | One case for each way in which the chain refuses, cases that pass, and the worktree check |
| Mutations | run | change in place, run the suite, restore, confirm with `git diff --quiet` | Switching off a condition that the design rests on must turn the cases for it red, and no others. The safety net (D6) turned out to be the exception: without it nothing turns red |
| Integration | run | `make test` | The check runs in CI, and in the small throwaway repositories of its own test suite, which `make test` includes |
| Heavy suites, which only CI runs | run | `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | `make test` does not include them |
| Privacy and structure | run | `python3 scripts/check-public-sanitization.py .`, `python3 scripts/check-spec-references.py`, `python3 scripts/check-release-version.py` | A new folder in `specs/`, shared documents and the version change |
| Real case | run | the new check on `54e0f36..origin/dev`, where `origin/dev` was `fa0a7de` | Rounds 108, 109 and 110, stacked on `dev`, had caused the work; the check must pass and list their three ledgers |
| End to end, rendering, manual | not applicable | none | Nothing is rendered, and there is nothing to test by hand |

## Risk and boundaries

- **Risk tags:** `shared-gate` and `release-ops`, because a required CI check accepts something new.
- **Security:** the posture did not change. The caller still supplies the evidence. Except for `HEAD`, the new calls to Git name every commit by its ID of 40 hexadecimal digits, never by text from the caller. The temporary worktree lies outside the repository and must be removed (D7). The challenge still had to look for ways around the check, for example a merge that is automatic but brings in content nobody reviewed.
- **Required:** this plan; tests that fail first, the mutations and the real case; `make test` and the heavy suites; one review and one challenge bound to the final diff, with a closeout ledger; all of CI green. The pull request then waits, and the user decides on the merge.
- **Reasons to stop and ask first:** none. There was only one workable solution, it can be undone, and the real history had shown that all three rounds can be accepted.
- **Command line:** no new option. The output words `review_ledger_binding_ok`, `review_ledger_binding_failed`, `review_ledger_binding_error` and `review_ledger_binding_no_change` did not change. After the pass message comes one line for each round, `round <sha12> <- <ledger> -- <output of the validator>`, and one for each sync merge, `sync <sha12> (already on the base)`. Diagnostics go to stderr. No interaction, color or terminal is needed.
- **How the work was done:** by one agent, because it was one script and one suite, with nothing to split. The rules of `python-service-dev` and `testing-strategy` applied. Before the change, at commit `fa0a7de`, the suite and `make test-repo-gates` were run as a baseline. The suite has 60 cases at that commit; the original version of this page said 54.
- **Where the idea came from:** an earlier note said that following the chain was the real fix. It was treated as an assumption. Its three conditions were first reproduced on the real history: every round is accepted on its own, every tree is an automatic merge, and the commit where `dev` and `main` last met can be found. No outside source was used, because this was a gap in the repository's own check.

### Owners

| Skill or file | Result | What changed, or why nothing did |
| --- | --- | --- |
| `skill-extraction-workflow` | changed | the script, its suite, two references and the register rows |
| `.github/workflows/ci.yml` | changed | the comment tells the three cases apart |
| `code-review` | unchanged | how a packet is frozen did not change; the chain only uses it |
| `product-rd-workflow` | unchanged | the round followed its shared-gate classification, which had no gap |
| `testing-strategy` | unchanged | the mutations followed its existing rules |
| `platform-release-engineering` | unchanged | a promotion is one pull request again; how `dev` goes to `main` did not change |
| `worktree-isolation` | unchanged | the temporary worktree is a mechanism of the script, not a place for development |

## Reviews

All reviews were made by `codex`. Fixes were held back until after the challenge. P1 and P2 below are grades of a finding, P1 the more serious; they are not the parents `p1` and `p2`.

### First set of reviews

- **[Review](evidence/ledger-round1-review.json)** on candidate `c3aac761…`: two findings.
  - P1: the exit code of `worktree remove` was ignored, `worktree prune` could remove entries that this run had not created, and deleting the folder could leave a dangling entry while the check still reported success.
  - P2: with exactly 64 steps, the loop ended before it had checked the last commit, so a valid chain was reported as too long.
- **[Challenge](evidence/ledger-round2-challenge.json)** on the same candidate, trying to get accepted through the chain: three findings. P1: the hollow validator with a forged ledger described in D2. P2: the 64 steps again, found independently. P2: a failed removal of the worktree that is ignored, the same kind as the P1 of the review.
- **All of them were fixed together.** Rounds are judged with the tools of the landing tree. The removal of the temporary worktree is verified as in D7, without `prune`. The walk checks for an ancestor before it checks the limit. Four cases were added. Three of them failed on the check as it was before the fixes; the fourth, a chain of 65 steps that must be refused as too long, was refused there too. With the fixes all 75 cases pass, and the real case with three rounds still passes with the tools of the landing tree.
- **[The challenge on the fixed candidate](evidence/ledger-round3-succession-challenge.json)**, `e18fd73a…`: two findings.
  - P1: a round may be refused if the way a packet is frozen changed between the round and the promotion. It was settled as `accepted_tradeoff`, a known cost that is accepted and not fixed: D2 had already stated it. The refusal is the price of closing the hole that a hollow validator opens, and it errs on the safe side. [The disposition](evidence/disposition-landing-tools-drift-refuses-old-round-1.json) says how to recover: promote the collected rounds before such a change, promote the change on its own, or get a new ledger for the whole candidate.
  - P2: if `git worktree add` fails after it has already registered the worktree, only the folder was deleted, not the entry. Left open.
- **End:** [`continuation_authorization_required`](evidence/closeout.json): the last review that the budget allowed still had findings, and only the user could authorize more. On the user's instruction, PR #125 was merged into `dev` (`0d30526`).

### Second set of reviews

The user authorized further reviews, with `0d30526` as the base. Their files start with `lane2-` and lie in the same evidence folder. The ledger of the first set was not changed; the second set has its own, bound to the candidate that landed through PR #126.

- **The open point was fixed.** If `worktree add` fails, the same verified removal runs, and a failed removal is added to the error message. The case for it lets `worktree add` really create the worktree and then return an error. It failed before the fix and passes with it.
- **One mistake was found before the review.** If `worktree add` failed *without* registering anything, the new code reported a failed removal and left behind the folder that this run had created. Now an entry that is still registered is an error, and an unregistered folder is deleted; only if that fails is it reported. A second case covers this harmless variant.
- **[Review](evidence/lane2-ledger-round1-review.json)** on candidate `5b4ede7f…`: one P1. The packet contained no results of the test runs, and the author's own review notes said 76 test cases where the evidence said 77. Accepted as `accepted_tradeoff`, as in round 109: receipts and logs are outside the packet by design, because the reviewer reads the frozen diff. The 76 was an outdated sentence; [the disposition](evidence/lane2-disposition-packet-evidence-execution-claims-1.json) corrects it.
- **[Challenge](evidence/lane2-ledger-round2-challenge.json)** on the same candidate: one P2. If the path of the temporary folder contains special characters, the output of `git worktree list --porcelain` may not match the path that the check looks for, so an entry that is still there could be reported as removed. The challenge's example, a tab, did not show the error with Git 2.50. A line break did, because it cuts the line in two. Fixed by reading `--porcelain -z`, which separates the fields with NUL. The case with a line break failed first.
- **[The challenge on the fixed candidate](evidence/lane2-ledger-round3-succession-challenge.json)**, `f3a77a4d…`: one P2, left open. The new case with the line break leaves an outdated worktree entry in the synthetic repository that later cases use as well.
- **End:** [`continuation_authorization_required`](evidence/lane2-closeout.json) again. The change landed through PR #126. The open point was fixed later on the same day, through PR #128 (commit df27fc0b): from then on the case deleted its folder and then ran `git worktree prune` in the synthetic repository, which removes entries whose folder is gone. It also checked that the list of worktrees was the same as before.
