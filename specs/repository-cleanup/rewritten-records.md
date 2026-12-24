# Rewriting the records that stay

## Goal

Anyone who follows a link into `specs/`, `eval/` or an old page in `docs/` can read in plain English what was decided, why, and how it turned out. Nothing that serves as evidence changes.

This is the second half of the work on old records. [The first half](old-records.md) removed the five folders under `specs/` that nothing used any more, and explains why the other 213 stay.

## Decision

- **Rewritten:** plans, decisions, validation notes, comments in scripts, and two closed records in `docs/`. They are rewritten in English from the underlying facts, following [the writing standard](../english-first/writing-standard.md). A finished record keeps its decision, reasons, results, rejected options, accepted risks and open items. It does not retell every step.
- **Left as they are:** model output, prompts, test inputs, saved results, quoted rule text, and any file whose hash is recorded somewhere. Changing them would falsify the evidence.
- **Criteria that were frozen before a measurement** are rewritten only if no hash is recorded for them. Every condition and threshold stays, and the page says where Git history has the original.
- **Scripts:** only comments and docstrings change. Printed messages stay, because saved results contain them. The one exception is `eval/body-compliance-eval.rb`: most explanations of its cases are in English too. Twelve stay in Chinese: three that saved results contain, and nine that are also part of a prompt.
- **Evidence folders that are frozen after landing:** their `AGENTS.md` forbids edits that improve a conclusion. In specs 042, 125 and the architecture merger, only the language changes; results and verdicts stay the same. Two folders whose contract forbids any edit, `eval/evidence/placement-face-2026-08-28` and `eval/evidence/zh-doc-borrow-2026-08-27`, are left in Chinese.
- **Statements that are no longer true:** a record describes its own time. Where a later change replaced what it says, the page says so, and names the later record where there is one.
- **Chinese that other files point to stays findable.** Some source-register rows and evidence pages with recorded hashes cite a section by its Chinese heading or a Chinese phrase. Those rows and pages cannot be edited, so the new page repeats the phrase once and says why.
- **Rows of the source register are not touched.** Their paths still resolve.

Leaving the records in Chinese was rejected because the plans explain rules and settings that are still in force, and many contributors cannot read them. Translating them sentence by sentence was rejected because it would keep the length and the structure that make them hard to read.

## Pull requests

Each group is one pull request, which shows the exact files. No file is in two groups. This page describes the result once all of them are merged, so the pull request that adds it goes last.

| Group | Pull request | Content |
| --- | --- | --- |
| Shrinking the skills | [#394](https://github.com/ccoalm/ccl-skills/pull/394) | `specs/` 039, 041 and 042 |
| Sessions and authorization | [#396](https://github.com/ccoalm/ccl-skills/pull/396) | Records on when agents may stop, ask or merge, how they write commits and pull requests, how they clean up worktrees and branches, and which checks run locally; also the records on redesigning the UI/UX skill (065), on support for the Antigravity host, and on a batch of fixes to hooks and checks |
| Evaluation | [#397](https://github.com/ccoalm/ccl-skills/pull/397) | Scripts and notes in `eval/`, and records between 023 and 125 on evaluations and on comparisons with other projects |
| Architecture and platform | [#398](https://github.com/ccoalm/ccl-skills/pull/398) | The architecture merger, the TypeScript skill, the plan for developing this repository further (`oss-evolution-plan`) and its batch 1a, a plan on the size limit for skill files that the review script reads, and a plan on false alarms from checks and reminders |
| Checks and CI | [#391](https://github.com/ccoalm/ccl-skills/pull/391) | npm distribution (011) and the records on CI and the repository checks between 019 and 046 |
| Skill effectiveness | [#392](https://github.com/ccoalm/ccl-skills/pull/392) | Evidence pages of the effectiveness work, and four plans on faster hooks and checks and a smaller npm package |
| Review limits and session handoffs | [#393](https://github.com/ccoalm/ccl-skills/pull/393) | Eleven folders that were first going to be removed: rounds 084, 085, 107 and 112, which built a check on reviews, and seven folders on handing over work and waiting for background tasks. [The record of the first half](old-records.md) says why they stay |
| Documents | the one that adds this page | `docs/skill-taxonomy-optimization-plan.md`, `docs/reviewer-lane-bootstrap-hijack.md`, this page, and the pointers to it in `AGENTS.md` and two plans |

`specs/skill-effectiveness-optimization/plan.md` is still in Chinese. Another open pull request, [#387](https://github.com/ccoalm/ccl-skills/pull/387), changes it, so it is left until that is merged.

## Test cases

No behavior changes, so the cases check the text.

| Case | How | Expected |
| --- | --- | --- |
| A decision, rule, number or open item is lost | Someone who did not write the page compares it with the Chinese version, item by item | None is missing or changed |
| Code changes along with a comment | Python syntax tree without docstrings, Ruby tokens without comments, and shell lines without comments, before and after | Identical, except for the explanations in `eval/body-compliance-eval.rb` |
| A cited path or phrase disappears | `check-spec-references.py`, `check-markdown-links.py`, and the source-register checks in `check-ccl-skills.sh` | Pass |
| A phrase that another file quotes disappears | For each rewritten file, search the repository for lines that name it and also quote Chinese text from it. The scripts above check only paths and register anchors | Every quoted heading or phrase is still on the page |
| Evidence with a recorded hash changes | Search the repository for the SHA-256 and the Git blob ID that each changed file had before | No hit |
| A sentence still sounds translated | A reader who sees only the English | No finding left open |

## Quality checks

User experience is the point of the change and is covered by the last case. Domain model, observability and performance are not affected: no state, request path or running cost changes. The change does not touch identity, money, permissions or stored data.
