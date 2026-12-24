# S1: validation of the shorter descriptions

S1 shortened the descriptions of all skills, capped their total length, and updated the checks to read the new form.

## Routing and display

The final wording scores the same on the task bank as before the change: 516/519. The host cuts descriptions when the list is too long; now that they are shorter it cuts less, and the shortest one it shows grew from 9 to 86 characters. Method and results per task are in [`routing-bank.md`](routing-bank.md). The source register, the log of rule changes, points here by the original Chinese sentence, and a check fails if it is missing: "最终措辞在题库上与改前同分：516/519".

## Tests that failed before and pass now

- **Total length check:** the new cases failed before the script changed, because `skill_listing_chars_head` was missing. `test_check_ccl_size_budget.sh` passes with the implementation.
- **Trigger collision check:** the new case failed before the change, because two skills that open with the same phrase were not reported. `test_eval_routing_prose_target.sh` passes with the implementation.
- **Breaking the length check on purpose:** each of these five changes made a case fail, and the unchanged control passed:
  - count bytes
  - raise the limit by 1
  - refuse a total that is over the limit but did not grow
  - let a missing baseline through
  - read only the first line of a description

The existing case f1 used a description of 6,000 words to show that metadata does not count toward the words of the body, which now triggers the length check. Its words moved to another metadata field. The case still fails if metadata is counted as body.

## Rules moved out of the descriptions

After shortening, five routing rules could no longer be found anywhere in the skill files. They were added to the bodies:

- `multi-perspective-research`: a separately installed deep-research skill may serve only as a search tool.
- `multi-perspective-research`: finding a root cause goes to `defect-diagnosis`, and a retrospective to `skill-extraction-workflow`.
- `agents-file-coverage-gate`: the format of an agent's tool calls goes to `llm-inference-integration`.
- `tighten-doc`: the content of release documents goes to `release-doc-writer`.
- `terminal-cli-dev`: only an internal implementation that changes nothing the user sees may go to a language skill alone. Without this rule, `test_uiux_delivery_contract.sh` and `test_obligation_ledger_repo_audit.sh` failed; they pass after it was added and the comparison table in `specs/065-uiux-evidence-delivery/` was updated.

## Reviews

The raw results of the four reviews are in this directory: `plan-review.json`, `review.json`, `challenge.json`, `delta.json`. The challenge is a second independent review that tries to break the change; the incremental review covers only the fixes made after it. All 10 findings of the plan review were accepted; `plan.md` says how each was handled.

**Implementation review** by Codex, 11 P2 and 3 P3:

| Finding | What was done |
| --- | --- |
| Lost: the service boundary when no language skill fits, trigger phrases about redoing work, consulting Claude alone, "pentest review" | Restored in the descriptions |
| Three skills lost a redirect | Added to the bodies, see the previous section |
| Collision check: a redirect to a missing skill outside the Skip part was not reported; items listed in the Skip part counted as triggers; "Use when" without quotes turned the check off | Failing cases first, then fixed |
| In the task bank run with only the first 100 characters of each description, the recorded hash of the descriptions does not match a recomputed one | A trailing space at the cut is the reason; `routing-bank.md` now says so |
| Three statements in the plan went beyond the evidence | Corrected |

**Challenge** by Codex, 6 P2 and 2 P3:

| Finding | What was done |
| --- | --- |
| With the shorter `requirement-doc-writer`, "write the requirement document first, then generate test cases" picks the wrong skill | Rejected: with the full old description this task is also 0/3, so the change did not cause it. Left for a later slice |
| Leading and trailing spaces counted toward the total; hidden directories counted only in the baseline | Failing cases first, then fixed |
| Outside the Skip part, redirects in brackets were missed, and commands in backticks were taken for skills | Failing cases first, then fixed: here only installed names or names with a hyphen count |
| Slashes in English sentences counted as triggers | Failing cases first, then fixed: if the first punctuation mark is an ASCII colon or period, the text is not a list |
| Two statements went beyond the evidence | Corrected |

Undoing any one of these fixes makes its case fail. A slash in a Chinese sentence can still be taken for a list of triggers. That blocks a change only when two skills use the same word, and rewording solves it.

**Incremental review** of these fixes only, by Codex, 3 P2 and 1 P3, all accepted:

| Finding | What was done |
| --- | --- |
| A file name such as `code-review.md` was read as a redirect to `code-review`, which let a real collision through | A name directly followed by an extension or a path is not a redirect |
| Outside the Skip part, a command with a hyphen such as `pre-commit` was refused as a missing skill | Outside the Skip part, an unknown name gives a warning and does not block |
| Without a space after an ASCII colon, a list with slashes still counted as triggers | A colon marks a sentence with or without the space |
| No case covered an arrow after an ASCII period or colon | Added. In the cases, each English description is paired with a real trigger list, so misreading either one fails |

These fixes were undone one at a time in a copy, 7 variants in all. `test_eval_routing_prose_target.sh` failed every time, and the unchanged control passed. The first attempt had missed 4 variants, so the cases were strengthened.

This was the last external review before the PR. Two things changed after it: the fixes in the last table, proven by these cases, and the move of the `terminal-cli-dev` rule, proven by the two suites named above.

## Local tests

- `test_check_ccl_regressions.sh --heavy-only` had one failing suite in its first run, `test_check_ccl_impact_chain_refscripts.sh`. The test appends text to the description line of `product-rd-workflow`; once that description was quoted, the result was not valid YAML. The skill itself was fine. The test now turns the description back into the unquoted form first, and it passed when rerun alone. All other suites passed the first time.
- The repository checks, the fast regressions and the regression tests of the review scripts all finished without a failure.
- The test for processes left behind by an interrupted review did not finish locally. The machine was busy, setting up the scenario took more than 420 seconds, and the test was stopped on purpose. The review scripts did not change in this slice, and CI verifies this item.

## Review comments on the PR

The automatic review on #358 raised a P1: when a description redirects to a skill that no longer exists, the check warns and does not block.

- **Valid.** With `→ missing-skill` (a skill that does not exist) added to a description in a copy, `check-ccl-skills.sh` still returned 0. Redirects in the new descriptions have no backticks, so nothing would notice a renamed skill.
- **Fixed.** If the whole word after an arrow contains a hyphen, it must be exactly the name of an installed skill, or the check blocks. File names, paths and commands are no exception. This reverses what was done for the second finding of the incremental review. A false refusal only costs the author one reworded sentence; a miss sends a request to a skill that does not exist.
- **Reviewed again.** Codex reviewed this change six times and found 3 (`delta-2.json`), 3 (`delta-3.json`), 5 (`delta-4.json`), 7 (`delta-5.json`), 5 (`delta-6.json`) and 4 (`delta-7.json`) problems; the last five rounds each included a P1. Every form that would miss a renamed skill is fixed. The findings about refusing file names no longer apply, because refusing them is now the rule.
- **Why it took so many rounds.** The first versions tried to let file names and paths through, and every exemption opened another gap. In the descriptions of all 33 skills, no arrow is followed by a file name or path, so the exemptions were useless and were all removed. The last change also removed a leftover character filter.
- **One finding rejected.** The second in `delta-7.json` notes that `C:\gone-skill` and `src[1]/gone-skill` are not refused. They are file paths and do not refer to a skill, so they cannot send a request to a missing one.
- **Not reviewed externally again.** Only three things changed after the last review: the check now also finds a name that follows the arrow after a full-width or non-breaking space; it also finds one in angle brackets or Chinese title marks (《》); the assertion of the file-name case is stricter. The cases for the first two failed before the change and pass now.
- **Known limit.** Only the first word after an arrow is checked. In "→ A, B", B is not, as before.
- **Verified.** The old and new parsers agree on all 26 redirects in the real descriptions. `test_eval_routing_prose_target.sh` lists 28 forms that must be refused and 5 that must pass, and all behave as expected. It also fails for each of 10 ways of breaking the check, including turning the refusal back into a warning.
