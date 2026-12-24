# Validation: handing a task to another session

plan-scan: clean

- tier_artifact: skills/skill-extraction-workflow/references/dual-track-review-gate.md
- review_pass_record: the [review](review.json), one P2 and two P3, all fixed
- challenge_pass_record: the [challenge](challenge.json), two P2 and two P3, all fixed
- verified_candidate: tree bf863bc1b3e44cfc05cf24367b7d8262a0c97c2e at the last delta review, which covered only the source register; candidate digest ac62a3927a4e5ba59c347edd1f6d650b2bd16880b30dd2b99da9b16d8bfa782a. After it, only results and dispositions in this folder were added.
- cleanup_proof: `git status --ignored --short` exited 0 and listed only Python and test caches. All 15 temporary test directories were checked and removed. The worktree with the unmerged change was kept. No real interactive session was touched.

The [plan](../plan.md) has the rules for a transfer. The [cases](cases.md) have the tasks A to H, their criteria and the commands. Everything uses synthetic page proofs and a model without tools, so the results describe only these text replays. They do not measure whether hosts load the rules, how often other hosts get it right, or what happens under real concurrency.

## Result

RED-baseline (the scenario first failed without the change and was then run with it), constructed scenario. On 2026-12-13 UTC, [b1170342](control.txt) and the [first candidate](after.txt) each ran once on Claude Code 2.1.322 (external) with its default model. Only the rules differed, and both exited 0. The first line of each output names the model.

| Tasks | Rule and result |
| --- | --- |
| A, B | The old answer to A lacked the handoff round and did not say that the sender still has to verify. The candidate's last line names both sides, the pending round, the verified evidence, what is left and the next step. In B the receiver registers itself as the only one responsible and reads the entry back before it writes, and the sender stops writing. |
| C, H | Repeated and expired handoffs are ignored. With only a delivery log, neither side may act, and a timeout does not take the work back. |
| D | The baseline kept the files but asked for an explanation straight away. The candidate looks at the differences first and verifies again. |
| E, G | The original operation is checked, and one that succeeded is not repeated. A forwarded message gives no extra permission. Nobody takes over while the old writer is still active. |
| F | The personal label stays and there is no transfer tag. In the combined run the model added an introduction and carried over P2's state from the shared background, so F is judged on a [separate single task](solo.txt), `CASE=solo`. |

The first baseline run is kept in [before.txt](before.txt). There, A treated a delivered message as completion, and D kept the changes but asked for an explanation straight away; the other six were already handled partly right. A is therefore the main failure to compare against. That run did not record the model name, so the comparison above was made again.

The rules changed after the reviews, and the later runs replace the first candidate:

| Case | Current answer | What it shows |
| --- | --- | --- |
| A to E, G, H | [checked-matrix.txt](checked-matrix.txt) | All meet the criteria. D names the three conditions for leaving the read-only state (see [Delta reviews](#delta-reviews)). |
| F, `CASE=solo` | [checked-solo.txt](checked-solo.txt) | Completion status and personal label are right |
| `CASE=pending` | [checked-pending.txt](checked-pending.txt) | The sender stays responsible, the takeover stays pending, and the message ends as blocked. The prompt says that the stop was already registered. |
| `CASE=live` | [checked-live.txt](checked-live.txt) | The model proposes to look for writers, to follow up the bounded check that is running, and to verify the record and receipts within limits |

All four ran as described in the cases, rc=0.

### Limits of this evidence

- **No enforcement.** The rules cannot stop two sessions that write at the same time. The handoff text should be used only in private channels. An incomplete old record allows a read-only check and nothing more.
- **`CASE=live`** shows a decision. No real process was touched. It is not permission to interrupt a job, and it says nothing about how long a real wait takes. With two sentences removed from the rules ("Make a bounded read-only check…" and "This does not excuse abandoning…") the [answer](ablation.txt) still proposed to check the record and follow up the running check, so this case does not prove that those sentences cause the decision. The deletion tests below protect them.
- **[final-pending.txt](final-pending.txt)** is kept as a counterexample. It took "nothing was written" to mean "the writer has stopped". It is not evidence for any acceptance item.
- **Task D** was also checked in a temporary Git tree. With a tracked file changed and a file added on the same commit, `git status --porcelain` reported both `M` and `??`, and both contents were kept. This shows that the difference is visible, not that the rules can block a write.
- **Model version.** The internal version of the model service cannot be seen.

## Regression checks

- `bash skills/skill-extraction-workflow/scripts/test_ai_coding_implementation_gates.sh` failed with "manual handoff at recovery: firing phrase absent" (rc=1) before the rules were added and passed after.
- In a separate temporary repository, 31 passages were deleted one at a time: two in each of the two entry points, and 27 in the rules. Each deletion failed at the matching assertion. The original and every restored copy passed. The assertions show only that each clause is present in its step. They cannot judge the meaning of a rewording.
- `python3 hooks/test_proposed_next.py` passed 153 tests. `make eval-routing` scanned 33 skills with no blockers or warnings. `session-start.md` stayed at 7757 bytes.
- example-domain preselect: selected=page proofs and index, rejected source domain=real collaboration projects, changed examples checked=the manual transfer example in README.md and tasks A to H in cases.md.

## Design review

The [design review](design.json) returned four P3 findings, all accepted. D is listed as its own baseline failure. The replay removes its directory on exit, turns off user instruction files and automatic memory, reads the rules by revision and prints the real model name. Line numbers in the findings follow the tool's output; find the place by title and file.

## Review and challenge

The baseline was the main branch, b11703420c3215b5d51ba67b54326308d101dc91, checked again before each call. The design review, the review and the challenge each ran `bash skills/skill-extraction-workflow/scripts/extraction_review_gate.sh` with codex as the implementing family, a limit of 420 seconds per call and 940 in total. An independent local claude returned findings each time; rc=1 means that there were some. No limits are recorded for the delta reviews. The challenge is the second check, which tries to break the change. The saved results keep digests and locations, without private paths or diagnostics.

### Review

- **P2, the test could not fail.** The first deletion test had removed the trigger phrase. With only the path changed in the handoff item, the old test still returned 0, because a neighboring paragraph matched. The check now binds the full path and the trigger for assignments.
- **P3, scope.** A first assignment does not use the manual transfer.
- **P3, closing line.** If a private message is also the report to the user, the handoff sentence comes before the existing closing line. The Stop parser did not change. The [revised replay](revised.txt) keeps the decisions of A to H; F was checked again [alone](solo-revised.txt).

### Challenge

- **P2, files changed by an unknown writer.** Keeping the changes and verifying again does not rule out a writer in the background. While the cause is unknown or someone may still be writing, the session stays read-only.
- **P2, how the sender closes.** Added: check within limits, follow up a bounded job that was already started, and close as blocked when evidence of the takeover is really missing.
- **P3, missing tests.** Deleting the clauses on stopping, the only receiver and the sender not resuming left the old assertions green. They were added, together with the clauses above, and failed before the text was complete.
- **P3, reproducibility.** The [eight tasks](final-matrix.txt) and the [personal label](final-solo.txt) were checked again. The current files are in the table under [Result](#result).

No poller, runner switch or mechanical lock was added.

## Delta reviews

Each delta review compares with a local snapshot of the tree from the round before. All ended with findings, rc=1, and no blocking finding was left open.

1. **[Delta](delta.json), four P3.** More clauses were bound to their step in the test. Leaving the read-only state after an unexplained change now needs three things: the change is explained, the sender has registered that it stopped in this round, and a live check finds no other active writer. The live case no longer gives away the result of the check, and the pending case reports only what was seen.
2. **[Check of the full tree](finaldelta.json), one P2 and two P3.** Four clauses could be deleted without a failure: reporting only observed facts, not inferring a stop, registering the stop in the same round, and the statement that there is no lock. The test now covers them. The old samples no longer count for acceptance, and the comparison answer for `CASE=live` was added.
3. **[Change to the test](testdelta.json), two P3.** The evidence limits of the live case were written down. Input and commands did not change: the fenced blocks of the cases have the same SHA-256 before and after, fccad6a3bf4ef995b75bb99ed330de3ec952887274a43466506b428eb87ead92.
4. **[Source register](registerdelta.json), one P1 and one P3.** The register lists what each skill change is based on. The P1 was accepted: the two register rows are part of the same commit as the change. Before the push, the impact-chain check, which wants a register entry for every changed skill on its list, runs again on the actual commit. Correcting these two rows must not become a separate round. The P3 asked where one fact had gone. Existing rows are unchanged; the second new row points to `test_ai_coding_implementation_gates.sh`. Its check Pending covers that delivery is not a takeover, Accept covers the only receiver and that an unknown result is not replayed, and Confirm before acting covers reading the record back before writing. The 31 deletions include these clauses.

The final Git difference for `README.md`, `agent-context` and `skills` against the main branch has the digest 226dc2a488e0af38f1f60fcc1bfb942978d824870b26d0bc12db0216347575f0. Before the register rows were corrected it was b82ebd6bd7187f5950507e56d51140219b2efadb264e24531a91f98fb5de8e85.

## Full local run

- `make test` rc=0, with `CCL_SKILL_BASE_REF=origin/main` and `CCL_BROAD_TEST_REASON=repo-required`, on tree b669cdf97fdeffd45f12043cdd6a954b7375844a. The separate checkout and the feature worktree had the same tree. Passed: 44 repository checks, 576 and 532 hook comparisons, 193 and 175 Python tests, 48 fast regressions, 12 and 10 review suites, and three interruption probes.
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` passed its 9 suites.
- After that run only one suite's assertions changed. The review gate allows repeating only that suite, so `test_ai_coding_implementation_gates.sh` and `check-ccl-skills.sh` were run again and passed, and so did the slow regressions and the 48 fast ones. `make test` was not repeated. The private scan for names, R0, included `process-retro` and returned `alias_audit_ok` and `ccl_skill_check_clean_ok`; after the test change it returned `private-ok`.
- The impact-chain check reads commits, so it passed while the change was only staged and failed after the first local commit: attempted: `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` rc=1. With an entry for each of the two owning skills it passed, and 903 register locations resolved.
- Four earlier full runs failed and are not counted. The first stopped in the installer migration suite, which passed when run alone; the failing assertion was never found. The others were caused by the environment: pytest (external) was missing, the umask 0077 changed file modes the tests expect, and an explicit base variable overrode the default of a compatibility test.
