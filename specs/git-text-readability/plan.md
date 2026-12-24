# Readable Git text: five habits that make commits and PRs hard to understand

## Problem

The previous version of the rule ("Write shared Git text for people", `specs/git-surface-readability/`, merged as #336) concentrated on language: commits and PR text had to follow the language the user spoke. The user's feedback was that English is fine. The content is the problem: it is badly written and cannot be understood. On that, the previous rule gave only general advice, such as plain words first and identifiers as supporting details. It did not say which habits make a text hard to understand.

## The habits in the bad examples

The titles and descriptions of #332 and #334 and the bodies of the latest 20 commits on main show five kinds:

1. **An internal name as the subject.** A title or sentence starts with a module, a field, or a name coined during the work, and the reader does not know what it is.
2. **Several things in one title.** Commas join phrases that each need their own context (the title of #334).
3. **Implementation conditions listed file by file.** The description says for each file what happens under which conditions. It does not say what was wrong before or what is different now (the description of #332).
4. **The process in place of the result.** Most of the description is review rounds, review IDs and testing techniques, not what the change does.
5. **Unexplained abbreviations and check names.** Lint rule numbers, internal check codes and names of testing techniques appear without a word of explanation.

The good messages among the same commits give the original problem and its consequence first, then the behavior after the change, and last what did not change.

## Changes

| Place | Change |
| --- | --- |
| `skills/tighten-doc/SKILL.md`, the Git text item | Takes over the readability of commit and PR text. A title states one thing. A description starts with the problem and the behavior after the change. A word the reader does not know is replaced or explained at first use. DELETE 12, the rule against text that makes sense only inside the session, applies except for its classes 2 (references such as "this PR" or "the previous commit") and 3 (telling what changed), which Git text needs. Its class 4 (accounts of how the reviews went) applies everywhere except the review record at the end of a PR description. The text is also checked against the item in `skills/tighten-doc/references/writing-judgments.md` on what stops a reader: internal paths, unexplained internal labels and abbreviations |
| `agent-context/session-policy.md`, "Write shared Git text for people" | Drops the language requirement and the list of the five habits, which an earlier version of this change had added here. Any language will do if it can be understood, and tighten-doc owns readability. What stays is specific to Git: identifiers and commands exactly as they are, with sensitive values redacted; review records at the end of the description with the commit each covered; no review records in commits; fixed formats such as `fixup!` stay as they are; a comment answers the question asked; the repository's other requirements, including a required language |
| `agent-context/session-start.md`, the always-on sentence | "user's language, not history's (repo rule overrides)" becomes "one change per title; reread via tighten-doc Git text first" |
| `skills/code-review/references/development-completion.md`, step 5 | Drops the language requirement. The text first says what was wrong and what is different now, and names files, functions and reviews afterwards, except in fixed forms such as `fixup!`/`squash!`. Before every commit, including the commit made for review in step 3, and before opening or editing a PR, load tighten-doc and reread the text against its Git text item |
| The shared Git text item in `AGENTS.md` | Drops the language requirement. Reread with the Git text item of tighten-doc before writing; `session-policy.md` has what is specific to Git |

This repository's `AGENTS.md` has since required English for its own Git text. The shared rule still accepts any language.

## Not done

- No checking script: no deterministic rule can judge readability.
- No change to routing text, and past PRs are not rewritten.

## Verification

- **Behavior.** The input is invented but like the bad examples: several changes mixed together, many internal names and review IDs, and commits that are all in English. The baseline is the version after #336 (5c6db72d). It and this version ran 2 times each with read access and 2 times each with tools forbidden, to see whether the title and the description avoid the five habits. After readability moved to tighten-doc, the first PR description written for this change served as input to compare tighten-doc before and after: does the agent read the detailed checks, and how much jargon is left? The first comparison used a version from before #336 as its baseline by mistake, so it is only indicative; see `evidence/validation.md`.
- **Local.** `check-ccl-skills.sh` with the private audit for names that must not reach this public repository, `make -k test`, the slow test suites, `check-size-budget.sh`, and the check that every changed skill has a row in the source register, the table of skill changes.
- **Review.** One independent review of plan and implementation together, then a challenge (a second review that tries to break the change), then delta reviews, which look only at later changes.
