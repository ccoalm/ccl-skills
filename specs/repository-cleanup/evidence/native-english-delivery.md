# Checks of the delivery handbooks

The pages are `docs/feature-delivery-handbook.md`, `docs/technical-review-handbook.md`, `docs/project-assessment-handbook.md`, `docs/backend-dev-handbook.md` and `docs/client-dev-handbook.md`, compared with commit `17170fb4`. They were correct English that still followed Chinese sentence patterns. The rewrite changes how they say things, not what they ask for.

## Rules

Each page was compared with its old version rule by rule, and each changed sentence with the skill that defines the rule. The reviews below then found conditions that the rewrite had lost, mostly in small words such as "by default", "low-risk", "must" and "such as". All of them are back.

Two passages say something else than before, on purpose:

- **Backend handbook, contracts between languages.** The old page said that the side whose boundary changes owns the contract. No skill says that. It was a mistranslation of a routing rule from the time when each language had its own architecture skill: use the architecture skill of the side that owns the changed boundary. The sentence is gone, and the page points to `software-architecture`, which decides who owns a contract.
- **Technical review handbook, human sign-off.** The page now also says that local work that can be undone does not have to wait for the sign-off, and where to look when nobody is named as responsible. Both come from `product-rd-workflow` and the session policy.

`test_uiux_delivery_contract.sh` matches fixed sentences in three of these pages. It passes, and so does the link check.

## Readers who saw only the new page

Gemini read each page without the old text and without other files. It quoted what sounded translated or had to be read twice, and said what it would do in several situations.

| Page | Passages quoted | Now worded differently |
| --- | --- | --- |
| Feature delivery | 60 | 35 |
| Technical review | 44 | 37 |
| Project assessment | 25 | 17 |
| Backend | 21 | 12 |
| Client | 29 | 17 |

What stays is mostly names of skills, fields and states, and sentences that the test above matches.

The answers followed the pages with one exception: two answers about the technical review page let coding wait for the human sign-off. The skill says that local work does not have to wait. The technical review page now says so too, and the delivery page now says when the sign-off is due.

## Independent review

Gemini reviewed the change, then tried to break it, then checked each round of corrections.

| Pass | Reviewed commit | Findings | Result |
| --- | --- | --- | --- |
| [Review](native-english-delivery-review.json) | `a06b1845`, a draft of `25e98a1f` | 21 (4 P1, 10 P2, 7 P3) | All corrected in `25e98a1f` |
| [Challenge](native-english-delivery-challenge.json) | `25e98a1f` | 15 (3 P1, 9 P2, 3 P3) | All corrected in `721cab10` |
| [First check of the corrections](native-english-delivery-delta.json) | `721cab10` | 0 | Nothing to correct |
| [Second check](native-english-delivery-delta-2.json) | `90d8de4d` | 1 (1 P1) | Corrected in `6bf1dc49` |
| [Third check](native-english-delivery-delta-3.json) | `6bf1dc49` | 1 (1 P2) | Corrected in `77cc9882` |
| [Fourth check](native-english-delivery-delta-4.json) | `77cc9882` | 1 (1 P2) | Corrected in `1c008baf` |
| [Fifth check](native-english-delivery-delta-5.json) | `1c008baf` | 0 | Nothing to correct |

Main was merged afterwards. It had changed none of these pages.

The eight P1 findings, all fixed:

- Feature delivery: a request for a PRD alone skipped the whole delivery process.
- Feature delivery: a team could write "not applicable" itself, without running the gate.
- Client: the rules for rendering and handover no longer asked for a version that cannot change.
- Technical review: the author's record of their own review did not name its scope.
- Backend: a consumer that nobody can reach was treated like a client whose record is incomplete.
- Feature delivery: `pre-runtime-test-ready` was allowed while any acceptance step was open. Only the run on the real target may be missing.
- Technical review: the page claimed that the author's own check counts for more than a review. No skill says that.
- Technical review: "if nobody is named, that is the person who asked for the work" allowed more than the session policy does.

The second and third checks were both about one sentence that the rewrite had added to sum up the session policy. The page now points to the policy instead. The fourth was about the sentence on who owns a contract, described above.
