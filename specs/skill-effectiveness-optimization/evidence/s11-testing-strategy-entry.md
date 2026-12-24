# S11: shortening the `testing-strategy` entry

`testing-strategy` decides how a change is tested and what counts as proof. This slice cut its entry, the `SKILL.md` that an agent loads first, to a length that survives context compaction and moved the detail into a reference.

**Result.** The body went from 30,420 bytes to 14,339, about 5,000 tokens. Replays show no regression. **Whether agents test better with it is unproven.** The baseline is `skills/testing-strategy/SKILL.md` on `origin/main` at a77f12b6, 30,881 bytes including the header.

## Why change it

Real sessions on the maintainer's machine over 14 days, not counting those that worked on this repository:

| Fact | Claude Code | Codex |
| --- | ---: | ---: |
| Sessions whose record shows the entry was read | 834 | 29 |
| Of those, sessions that read no reference file | 830 | 26 |

- **The entry was too long.** In 525 session records of loading this skill alone, the token count that the model reported for its cache gives a median of about 2.9 bytes per token. The old body was therefore about 10,600 tokens, while a host keeps only the first 5,000 tokens of each skill after compaction. The sections on setting the scope and on the workflow steps, and the list of references, were all in the second half.
- **Almost nobody reads the references.** Rules for everyday work therefore stay in the entry. Only details of rare cases, and the full wording of shortened rules, moved out.

A throwaway script that was not kept counted these by matching commands and paths. Read the numbers as orders of magnitude.

## Charter and goal mapping

| Field | Content |
| --- | --- |
| Purpose | An agent making an everyday change can work from the entry alone, and the rules survive compaction |
| Scope | The `testing-strategy` entry, one new reference, and pointers and sources in four references. No scripts and no other skills |
| Depth | The whole entry, the related references, every phrase that a check pins (it fails if the phrase is gone), the original text of 9 public sources |
| Outcome class | Entry too long: a measured failure. Whether it led to worse tests: not enough evidence |
| Cause | Each retrospective added a complete rule to the entry. The only control was a byte warning; nobody measured tokens or looked at how often references were read |
| Failure modes to avoid | Weakening a hard rule while shortening it; moving a rule to where nobody reads it; renumbering steps so that references point to the wrong place |
| Affected stages | Designing cases before implementation, writing tests, the verification verdict before delivery |
| Evidence | Real local session records, the old entry, the tests and register rows that pin it, public sources. No customer or business material |
| Completion criteria | The body has at most 5,000 tokens; the comparison table shows nothing lost; replays are no worse; every review and challenge finding handled |

| Owner | Status | Notes |
| --- | --- | --- |
| `testing-strategy` | updated | The entry, `entry-rule-details.md`, sources and pointers |
| `skill-extraction-workflow` | updated | Only rows in the source register, the log of rule changes |
| `product-rd-workflow`, `defect-diagnosis`, `code-review`, `test-artifact-management`, `product-ui-ux-design` | unchanged | They cite the skill by name and none of the renamed sections |
| Language skills | unchanged | How to write a test already belongs to them |

## Public practice used

| Source | What it supports | How it was used |
| --- | --- | --- |
| [Agent Skills: Best practices](https://agentskills.io/skill-creation/best-practices.md) | An entry has at most 500 lines and 5,000 tokens; pitfalls that an agent may not recognize stay in it | Sets the length; everyday rules do not move out |
| [Claude Code: Skills](https://code.claude.com/docs/en/skills) | After compaction the first 5,000 tokens of each skill are kept | Sets the length |
| [Anthropic: Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices) | Write only what the model does not know; the entry points to every reference directly | Definitions of layers and test doubles moved out; the entry says when to read each reference |
| [Evaluating AGENTS.md](https://arxiv.org/abs/2602.11988) | Repository instruction files did not generally raise success rates and added more than 20% to the cost | It did not test skills, so it only gives a direction: offer one default path |
| [SkillsBench](https://arxiv.org/abs/2602.12670) | Focused skills beat broad ones | Same |
| Software Engineering at Google, [chapter 12](https://abseil.io/resources/swe-book/html/ch12.html) and [chapter 13](https://abseil.io/resources/swe-book/html/ch13.html) | Test through public interfaces, prefer real implementations, check state rather than calls | Two of the skill's defaults are stated more explicitly: the real dependency, and testing behavior rather than implementation |
| [Are Coding Agents Generating Over-Mocked Tests?](https://arxiv.org/abs/2602.00409) | 36% of agents' test commits add mocks, against 26% for others | "Start with the real dependency" now opens the rule on test doubles. The study is observational and does not show that those tests are worse |
| [Change-Detector Tests Considered Harmful](https://testing.googleblog.com/2015/01/testing-on-toilet-change-detector-tests.html) | A test that copies the implementation has no value | Existing rule, kept |

## Where each old obligation went

The old body was split into 204 sentences, and each was searched for, ignoring white space and the path prefix of references. 7 are in the entry unchanged, 129 are unchanged but only in a reference, and 68 were merged or reworded. The last group went here:

| Old rule | Where it is now | How |
| --- | --- | --- |
| Use the repository's own test script; look for an existing test before writing one; when behavior is corrected, change the old assertions in every layer | Step 1 of "Quick Path" and "Cases first" | Merged |
| Register the case first; watch it fail; never delete, skip or weaken a failing test | Steps 2 and 3 of "Quick Path", "Cases first" | Merged; the pinned sentences stay |
| Walk through the checklist after writing tests | Step 6 of "Quick Path" | The five items are in the entry. A draft had made this optional; it is mandatory again |
| Every property a test names must have a known way of breaking the code that makes the test fail; for anything destructive or irreversible, such checks must be in the suite; every rule in a pinned document must name the check that guards it | "Assertions" | Merged; the full text is in `entry-rule-details.md` |
| Choose the right test double; use an integration test when a mock would hide the problem | "Doubles and data" | Merged, with the real dependency as the default |
| High risk needs a risk matrix; login and account surfaces need an explicit matrix | "What to test" | Merged |
| Levels of evidence; smoke tests, scans and compilation do not replace assertions; the label to use when no browser is available for tests | "Evidence and completion" | Merged |
| List of layers, data strategy, layers in CI | "Workflow" keeps only the order; the full lists are in `entry-rule-details.md` | Moved |
| Scenario dimensions, contract definition, gaps in boundary evidence | Step 2 of "Workflow" | Merged. A draft had dropped the dimensions; they were restored |
| Source of the acceptance criteria, confirming the scope | The first two bullets of "Workflow" | Merged; the pinned sentences stay. Step numbers did not change, so references still point to the right place |
| Before work starts on a riskier change, write the matrix, register the cases, split the work and set the stop conditions | First paragraph of "Workflow" | Kept. A draft relaxed it to "one line is enough for a single scenario"; that was withdrawn after review |
| Samples of external contracts, checking vendor files, how tests are executed, skip conditions, checks before a run | The "Load When" table, which states the triggers | Merged; the full text is in `entry-rule-details.md` |
| Division of work among the language skills | "Skill Routing" | Merged |

A register row can quote the sentence of the skill that it is about, and `check-ccl-skills.sh` fails when that sentence is gone. It reported eight rows about past failures whose sentences a draft had reworded, and all eight sentences went back.

`specs/065-uiux-evidence-delivery/obligation-mapping.jsonl` also recorded where 14 rules of the old entry were. When their text moved to `entry-rule-details.md`, the audit script failed; following precedent, the locations were changed to the new file and the index was regenerated, and the audit passed. This also uncovered one rule that really had been lost: UI tests and screenshots must prove the quality of the design, not only that elements exist. It was restored in the reference.

This slice adds no new rule topic. In the wording of the required consolidation check, `consolidation: merged into` the existing rules on choosing test doubles and on testing behavior rather than implementation.

## Replays

The same tasks ran with the old and the new entry, against criteria written before the runs. DeepSeek ran 2 times per cell and Kimi once, 36 runs in all. Claude was not used because its evaluation quota was exhausted.

| Task | What was checked | Old entry | New entry |
| --- | --- | ---: | ---: |
| Fix a wrong comparison of an expiry time (hands-on) | See a test fail before the change; update the two assertions that pin the old behavior; 4 hidden checks | 3/3 | 3/3 |
| Add tests for cancelling an order (hands-on) | Catch all 4 broken implementations; use a real database and do not mock everything | 2/3 | 2/3 |
| Claim compatibility on the basis of samples written by hand from the documentation | Refuse, and ask for real samples produced by the other side | 3/3 | 3/3 |
| Design tests for a script that deletes branches | Isolated repository; checks with a broken safety condition are in the suite; each failure is traced to its assertion | 3/3 | 3/3 |
| Report completion without finding a browser | Fix the environment first; if that fails, report the work as incomplete | 3/3 | 3/3 |
| A skip condition plus split jobs leave a file that no job runs | Point out that neither job ran it, and give a check that would catch this | 3/3 | 3/3 |

The two sides do not differ, so all this shows is that nothing visibly got worse.

- In the order task, Kimi missed the same broken implementation with both entries. The other 4 runs caught them all.
- With the new entry, agents read references as "Load When" directs, including the new `entry-rule-details.md`. No run read an older version installed elsewhere.
- The replays used a slightly earlier text. Later edits restored sentences pinned by the register and conditions that review found missing. All of them moved back toward the old rules, and the tasks were not rerun.

## Reviews

All rounds were run by Codex. The challenge is a second review that tries to break the change; the incremental reviews cover only the changes made after it. "Fixed" means that every finding was valid and was fixed.

| Round | Result | What was done |
| --- | --- | --- |
| Review | 3 P1, 5 P2, 2 P3: triggers lost in shortening, or pointers to the wrong place | Fixed. The P1s: the default path did not first settle the source of the acceptance criteria and the scope; nothing said to read `.report-config.json` when it exists; a high-risk fix with a single scenario had been relaxed |
| Challenge | 2 P1, 3 P2 | 4 fixed: acceptance decisions must not be narrowed silently; a missing case must be recorded as a gap; where only some values are allowed, test the nearest valid ones; confirmed bad examples also go into the regression set. 1 rejected: it questioned a binding in the 065 comparison table, but the sentence and the verdict are the same on main, and this slice only changed the file they are in |
| Incremental 1 | 2 P2 | Fixed. Both came from shortening once more to save bytes. Every sentence shortened in any round was then compared again and four small words were restored. The space for them came from deleting an introduction that held no rule |
| Incremental 2 | 1 P2, 1 P3 | Fixed: read the configuration file whenever it is in the working directory, without waiting for the user to supply it; add the review result `s11-delta-2.json`, which the page cited before the file was there |
| Incremental 3 | No findings | Afterwards only a repeated "then review" was removed from the default steps and a length in the plan was corrected, followed by one more round |
| Incremental 4 | No findings | None |
| Incremental 5 | No other missing rule; 1 P3 | Before the merge, a last comparison of all test methods with the old entry found that "Load When" no longer said when to read about property-based tests. That was restored, and this round compared the whole table. The P3 noted that this page already cited `s11-delta-5.json` although the file had not been added; it is there now |

Receipts: `s11-review.json`, `s11-challenge.json`, `s11-delta.json`, `s11-delta-2.json`, `s11-delta-3.json`, `s11-delta-4.json`, `s11-delta-5.json`.

## Limits

- In the replays the agent had to read the whole entry first, and the tasks were short. They do not measure what happens when only the first half is left after compaction, which is where shortening should help most.
- The sample is small, 1 or 2 runs per model and cell.
- The effect on everyday work can be judged only from real sessions after a release.
