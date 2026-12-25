# Checks of the algorithm guides

The pages are `docs/algorithm-service-launch-handbook.md`, `docs/algorithm-service-launch-with-skills.md` and `docs/llm-algorithm-handbook.md`, compared with commit `7c0bae33`. Nobody else has changed them since. They were correct English that still followed Chinese sentence patterns. The rewrite changes how they say things, and corrects statements that did not match the launch procedure.

## Rules

Each page was compared with its old version rule by rule, twice, and each changed sentence with the skill, template or launch procedure that defines it.

These statements did not match the launch procedure. The first five are in the launch handbook:

- **Experiment or gradual rollout.** The steps named only the gradual rollout. The procedure accepts either.
- **Veto items.** The procedure says that "in principle" any one of them stops the launch. The page now says so too.
- **Data that needs a compliance confirmation.** The page now names the four cases of the veto items: customer files, private user data, sensitive industry data, and a third-party AI service. Before, it named only large models as the AI service and only financial data as sensitive industry data.
- **Held-out set.** A set that was used for writing manual rules cannot be the fixed benchmark either. The launch execution spec says so, and the page had left it out.
- **Combined chain.** The table had one row for each kind of change, as if you had to choose. A combined chain has to prove its own points in addition to those of a new capability or an iteration.
- **The example in the LLM page.** It froze the thresholds and added the alerts after the service was built and rolled out. Both come earlier now.

`test_uiux_delivery_contract.sh` matches fixed sentences in the LLM page. It passes, and so does the link check.

## Readers who saw only the new page

Gemini read each page without the old text and without other files. It quoted what sounded translated or had to be read twice, and said what it would do in several situations. Its answers followed the pages in every situation.

| Page | Passages quoted | Now worded differently |
| --- | --- | --- |
| Launching an algorithm service | 56 | 38 |
| Using CCL Skills for an algorithm launch | 44 | 32 |
| Integrating and launching an LLM or algorithm | 32 | 20 |

What stays is mostly names of skills and fields, terms of the launch procedure, and sentences that the test above matches.

## Independent review

Gemini reviewed the pages and tried to break them, both on commit `f582a035`, and then checked the corrections.

| Pass | Reviewed commit | Findings | Result |
| --- | --- | --- | --- |
| [Review](native-english-algorithm-review.json) | `f582a035` | 9 (6 P2, 3 P3) | All corrected in `7979e4e2` |
| [Challenge](native-english-algorithm-challenge.json) | `f582a035` | 3 P2, one of them also in the review | All corrected in `7979e4e2` |
| [Check of the corrections](native-english-algorithm-delta.json) | `7979e4e2` | 1 P2 | Corrected afterwards |

The last finding was about the example in the LLM page. It could be read as if a full launch may follow directly after the offline evaluation. The page now says that an experiment or a gradual rollout comes first, as sections 8 and 16 of the launch procedure require. This one sentence was compared with both sections and not reviewed again.
