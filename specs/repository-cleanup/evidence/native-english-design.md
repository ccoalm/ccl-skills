# Checks of the design and platform handbooks

The pages are `docs/uiux-design-handbook.md`, `docs/platform-infra-handbook.md`, `docs/worktree-isolation-handbook.md` and `docs/skill-extraction-handbook.md`, compared with commit `17170fb4`. They were correct English that still followed Chinese sentence patterns. The rewrite changes how they say things, not what they ask for.

## Rules

Each page was compared with its old version rule by rule, and each changed sentence with the skill that defines the rule. The reviews below then found conditions that the rewrite had lost or turned round. All of them are back.

One passage says something else than before, on purpose. The old platform handbook said that the side whose boundary changes owns a contract between languages. No skill says that. It was a mistranslation of a routing rule from the time when each language had its own architecture skill: use the architecture skill of the side that owns the changed boundary. The sentence is gone, and the page points to `software-architecture`, which decides who owns a contract.

`test_uiux_delivery_contract.sh` matches fixed sentences in the UI/UX page. It passes, and so does the link check.

## Readers who saw only the new page

Gemini read each page without the old text and without other files. It quoted what sounded translated or had to be read twice, and said what it would do in six situations.

| Page | Passages quoted | Now worded differently |
| --- | --- | --- |
| UI/UX design | 63 | 41 |
| Platform | 49 | 42 |
| Worktrees | 34 | 25 |
| Retrospectives | 34 | 27 |

What stays is mostly names of skills, fields and states, commands and paths, and sentences that the test above matches. All 24 answers followed the pages.

## Independent review

Gemini reviewed the change, then tried to break it, then checked each round of corrections.

| Pass | Reviewed commit | Findings | Result |
| --- | --- | --- | --- |
| [Review](native-english-design-review.json) | `65685340` | 19 (2 P1, 10 P2, 7 P3) | All corrected in `0b23fbee` |
| [Challenge](native-english-design-challenge.json) | `0b23fbee` | 5 (3 P2, 2 P3) | All corrected in `b39dda0e` |
| [First check of the corrections](native-english-design-delta.json) | `b39dda0e` | 1 (1 P2) | Corrected in `b57a55a2` |
| [Second check](native-english-design-delta-2.json) | `b57a55a2` | 0 | Nothing to correct |
| [Third check](native-english-design-delta-3.json) | `da97b010` | 1 (1 P2) | Right, but about a page outside this change; see below |
| [Fourth check](native-english-design-delta-4.json) | `c030dabe` | 0 | Nothing to correct |

Main was merged before the third check and after the fourth. It had changed none of these pages.

The two P1 findings, both fixed:

- UI/UX: authors may accept their own work only when it is low-risk. The page asked for low risk in only one of the kinds of change where this is allowed.
- Platform: the page called the watcher of a release a person. It is a read-only check with a time limit.

The third check found that `docs/backend-dev-handbook.md` still has the wrong sentence about who owns a contract. That page is being rewritten in the change to the delivery handbooks, which removes the sentence. It is left alone here so that two changes do not edit the same page.
