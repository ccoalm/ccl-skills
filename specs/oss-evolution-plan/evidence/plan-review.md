# Reviews of the plan and what they changed

The first draft was checked before any external review. Every line was read, and a script checked every repository path and `file:line` citation (all exist, except files the plan would create). Each cited line was opened to confirm that it says what the draft claimed. Title, authors and abstract of the 15 papers were fetched from the arXiv API. The draft was also compared with similar work already in the repository: the entry-shrinking rounds `wp1`, `wp2a`, `wp2b` and `wp3`, `opencode-2-plugin`, and earlier decisions in `multi-agent-delegation`.

Then Codex reviewed the shortened plan and later its section 9, with a review, a challenge and an incremental review each. A challenge is a second review that tries to break the fixed version. All findings of the reviews and challenges were accepted. The findings of the first incremental review became most of "Boundaries each batch must cover"; those of the second are covered in the last section.

| Pass | Candidate | Baseline | Findings |
| --- | --- | --- | --- |
| Check of the first draft | first draft | — | 14: 4 P1, 7 P2, 3 P3 |
| Review of the shortened plan | `5ad28934` | `bc158a94` | 20: 7 P1, 10 P2, 3 P3 |
| Challenge of the fixed version | `25d93b3e` | `bc158a94` | 10: 2 P1, 7 P2, 1 P3 |
| Incremental review | `0b306c5f` | `25d93b3e` | 11: 9 P2, 2 P3 |
| Review of section 9, [review-2.json](review-2.json) | `d3064266` | `0b2a159c` | 8: 5 P2, 3 P3 |
| Challenge of section 9, [challenge-2.json](challenge-2.json) | `4e13dc64` | `0b2a159c` | 5: 4 P2, 1 P3 |
| Incremental review of section 9, [delta-2.json](delta-2.json) | `9f634012` | `4e13dc64` | 8: 6 P2, 2 P3 |

The changes made after each incremental review were not sent out again. Those after the first rest on the source and paper checks below, and those after the review of section 9 on the simpler design that came out of it. Both also rest on `check-spec-references.py`, `check-ccl-skills.sh`, `git diff --check` and a full `make test`.

## What the check of the first draft changed

- **An unverified interface.** OE-1.1 relied on `context.session.context({ sessionID })`, which is not among the APIs tested in OpenCode 2.4.4 (`specs/opencode-2-plugin/plan.md:52-60`); the idle callback receives only `sessionID` (`packages/opencode-plugin/ccl-skills.ts:1258`). A spike, S1, now comes first, with a fallback if no such API exists.
- **A check that had been removed before.** One item of OE-5.1 brought back the mechanical check for `required_skills` without answering why it had been removed (`skills/multi-agent-delegation/SKILL.md:24`). It was withdrawn and is a rejected alternative.
- **Hidden decisions.** One review instead of two in the fast lane, moving `test-code-review` out of the local checks, and English messages by default all change a settled rule or default, but the draft said that no decision was open. They became the open decisions D1 to D3, and today's behavior stays until they are made.
- **A looser reviewer without a measure.** OE-3.2 lets a reviewer leave out a whole class of findings. That loosens the judgment, which calls for the strictest check, and there was no measure of missed defects. Two things were added: a replay of historical findings, and the rule that if any defect is missed, findings may only be downgraded and not suppressed.
- **The size target.** `< 15,000 B` was a hard target without citing the four earlier rounds, which show that the number has no outside basis (`specs/wp2a-client-entrypoints-slim/plan.md:12`), that paired evaluation found no benefit, and that moved text is rarely read. The hard target is now `< 24,000 B`; `< 15,000 B` depends on a paired evaluation.
- **Sources claimed too strongly.** Many numbers cited from papers are not in their abstracts, one paper is about rewards during reinforcement learning and applies to development only by extension, and one had the wrong author ("Qwen Team" is Wang et al.). Every row now has a verification label, and numbers still to be checked are not acceptance thresholds.
- **Numbers without a source.** Internal figures such as 6,600 sessions, 9,506 messages, 27.7×, 87.1% and 1,422 files occur nowhere in the repository. They are marked `[private archive]` and only indicate a direction.
- **Names.** `WP-1..6` collided with the landed `specs/wp1-hazard-cards-and-slim`, `specs/wp2a-client-entrypoints-slim`, `specs/wp2b-doc-release-entrypoints-slim` and `specs/wp3-extraction-entrypoint-slim`, so the items became `OE-*`.
- **Batches.** Merge authorization, a high-risk permission change, shared a PR with OpenCode, the pipe guard and the hazard cards. It is now batch 1a, apart from 1b.
- **Assumed users.** Mechanisms that would only serve open-source users we do not have yet were separated as B-level items, to wait until someone needs them.
- **Long sessions.** A fixed 350k threshold in OE-1.2 never fires in a 200k window, and opening a session automatically is a new autonomous action. The threshold became a share of the window, automatic opening is off by default, and the work opens a new spec instead of "upgrading" an old one.
- **Smaller points.** The statement of the four quality checks was added. "`test-code-review` takes 15 to 18 minutes" has no source in the repository, which gives only the 22-minute median of `make test` (`specs/daily-dev-review-budget/plan.md:59`), so it has to be measured first. The trust model of review receipts cited the wrong file; that passage was dropped later, and B-1 must state it from `skills/code-review/references/staged-review-contract.md:337` if it is built.

Confirmed and kept: 33 skills; `entrypoint_size_debt_count=28`; 10 entries over 24,000 B, 7 of them over 30,000 B, with their sizes; `last_assistant_message: null` in `ccl-skills.ts:982`; no mapping for `nodejs-service-dev` in `hazard_cards.py`; the no-second-review clause in `development-completion.md:28`; the shares of the P0/P1 classes; the 22 minutes and 28.7% of `make test`; the `450k`/`820k` contexts; the `P0|P1|P2` values and the consistency check of status and findings in `review_gate_clients.py`; and every Makefile target and CI job the plan names.

Not covered: the originals of the two engineering blogs (OpenAI and Anthropic), the full text of the papers item by item, and the private-archive numbers, which cannot be checked in the repository.

## What the reviews of the shortened plan changed

**Merge authorization (OE-1.3)**

- The plan now says what trusting `origin/<default>` really means: it is a local tracking ref, and rewriting it counts as deliberate bypass. TC-SEC-03 only preserves current behavior.
- The proposal to allow deleting source branches was dropped, because a local check cannot prove which branch the platform deletes.
- An authorization with several numbers keeps its binding to repository, platform and command, and using a number does not refresh the expiry. TC-SEC-01 gained the three out-of-bounds commands and a number that was never authorized. TC-SEC-02 was added for expiry, for a revocation that interleaves with a use, and for concurrent requests.
- Negative cases start from a valid command and change one field. Otherwise an existing guard refuses them first and the new behavior is never tested.
- Changes to what an authorization means, or to how review evidence is bound to a candidate (OE-3.4), need a security review of their own. Section 5 of the plan gained the label `security-review`, and batches 1a and 2 require that review.

**Reviews (OE-3.2, OE-3.4, B-1)**

- The cap at `P2` covers only findings that assume hostile outside input. Confirmed internal defects keep their severity, and the replay must find 0 real defects among the downgraded findings.
- A snapshot review, which reads a frozen copy of the commit, must be bound to that commit: the receipt, the diff and the checkout must all point to the same frozen commit. A label in its result does not prove what the reviewer read. So the acceptance test changes a marker file in the live tree after freezing, checks that the reviewer saw the old version, and compares the saved patch.
- `--base` is tested on a forked history, because a linear one cannot tell a branch from an explicit SHA.
- In the review tools, only arguments that name a location, such as `--cwd` and `--out`, go through `realpath`. Resolving all of them would break `--paths` and the refusal of symlinks.
- Everything that relies on formal receipts (saved review results) must reject same-family ones, including those with a missing or contradictory mark. The setting that allows same-family review is read only from what is committed at the merge base with the branch the PR really targets.

**Tests, files and evidence**

- OE-2.3 may skip the second review only if it is positively shown that the tests still run and only got stronger, because a test can be weakened without deleting an assertion. TC-SEC-05b gained the "collected but never reached" fixture and a control.
- The hazard cards (hints shown while editing) read `package.json` from the worktree, where it may be a FIFO or a symlink, or be replaced between check and open. TC-SEC-05 was split by batch and extended.
- OE-4.1 gained the obligation ledger, which lists every rule and where it is stated, and the load-order check: a static mapping does not prove that moved rules still load before the decision.
- OE-1.1 gained three end-to-end cases.
- Mechanisms with evidence only outside the repository need evidence in it first. D5 was added. Section 7 lists the full local requirements, with a fetch before the evidence check.
- Two problems were overstated and now match the facts: `--help` is already refused without using up an authorization, and `24,000 B` is a warning threshold that does not truncate reading.

**A paper's numbers.** The numbers from The Verification Horizon had been credited first to a combination with checks outside the sandbox, then to quality judge and monitoring together. The full text (§2.3 and Table 3, arXiv HTML v2) shows that they belong to behavior monitoring alone. `external-sources.md` was corrected.

## Boundaries each batch must cover

Three rounds in a row found the same kind of problem: a negative case not precise enough to catch some wrong implementation. Each gap closed showed the next one. The proposal had begun to do the test design of the batches, which is not its job. It keeps the invariants and the minimum cases, and the following boundaries **must** be covered by the spec of the batch when it starts.

Batch 1a, several numbers in a merge authorization:

- Test the three out-of-bounds commands (repository, platform, command) with `124` while it is still unused. After the refusals, the valid command for `124` is still allowed once.
- When two requests use different numbers at the same time, such as `124` and `125`, both removals are kept. An interleaved read and write must not put back a number that was already allowed.

Batch 2, running reviews and weakened tests:

- Snapshot review: assert that the receipt records the frozen commit A and that its consumers accept it for A. Advance the target branch after freezing and before the reviewer starts, and assert that the review still uses the baseline chosen at freezing.
- If the detector cannot tell whether a test still runs, a review is required. That case does not count as "nothing found".
- The second review may be skipped only if nothing but tests changed and they only got stronger. The strengthened tests must also pass on the current candidate; if they fail, the review is required.

Batch 1b, reading the manifest:

- Between `lstat` and open, replace `package.json` with a symlink to a file outside the repository, and assert that the file is not read. The open itself has to refuse symlinks; a check beforehand is not enough.

B-1, if it is built:

- Take the repository and branch of the merge target from a trusted source, the PR's target on the platform, and do not infer them from the local `origin`. In a fork whose local `origin/main` contains the commit with the setting, it must stay off.
- A receipt that does not name the model family of both the implementer and the reviewer does not count as a review.

## How section 9 lost its claiming protocol

Section 9 first let anyone claim a batch by pushing its branch. The review, the challenge and the incremental review of section 9 each found new holes: claims were not atomic, claims could be invisible in a local worktree or a fork, two people could use different branch names, and giving up, taking over and recording finished batches were undefined. Seven of the last eight findings were about this. Designing a distributed lock in a document was the mistake, so the protocol was removed. The maintainer assigns batches, whoever takes one only checks that no branch, open PR or spec folder for it exists yet, and a batch is complete when its PR is merged into `main`.

The same passes shaped the rules for the OE-3.2 replay data:

- Each finding keeps its text, diff fragment and human judgment, so that a downgrade can be checked.
- The fragments may contain proprietary code, and the R0 audit (the private leak check) does not scan `specs/`. The set therefore stays on the maintainer's host, and the repository holds only the script, the totals and a digest.
- OE-3.2 became its own batch, `2r`, because someone without access would find out only after taking batch 2.
- An independent reviewer with access works on that host, checks the digest first and then samples the downgraded findings.
