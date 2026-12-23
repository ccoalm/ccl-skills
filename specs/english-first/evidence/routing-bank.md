# Routing with the old and new descriptions

Measured on 2026-12-23. The old wording is commit `92cfa8ed`. While this change was open, `main` added two wiki triggers to `tighten-doc` and four questions about them (commit `482441b5`). Rows marked "main" use that commit as the old wording. The model is Claude Opus 5.6 (`claude-opus-5-6`) on Claude Code 2.1.354, called through `eval-routing-bank.rb`. Personal settings, hooks, other plugins and MCP servers were off. Questions ran in ten parallel parts, so the question-file fingerprints in the tool's own reports cover a part, not the whole file. No call failed.

## Results on the final wording

| Questions | Text the model saw | Old wording | New wording |
| --- | --- | ---: | ---: |
| `eval/routing-tasks.jsonl`, 177 questions, 3 times | Full descriptions | 516/519 on the 173 older questions | 528/531 on all 177 |
| Same 177 questions, once | First 100 characters | 169/177 (main) | 174/177 |
| The four new wiki questions and `wiki-probes.jsonl`, 12 in total, 10 times | Full descriptions | 110/120 (main) | 120/120 |
| `english-probes.jsonl`, 34 questions | Full descriptions | 34/34 (once) | 102/102 (3 times) |
| `dropped-wording-probes.jsonl`, 15 questions, 10 times | Full descriptions | 150/150 | 150/150 |

- The only miss with full descriptions is `p3-spec-then-tc`, 0 of 3 on both sides. It failed before this change and was left alone.
- On `main` the wiki misses are all one question, about adding results to a shared report.
- The 100-character rows ran once. They help find weak wording and do not show that the new wording is better.
- The question set scores the same with full and with cut descriptions in an earlier measurement, so it shows no loss, not an improvement.
- The English, dropped-wording and wiki probe questions were written for this change by the author of the descriptions. They are easier than real requests.

`routing-bank.jsonl` has every answer.

## A regression found and fixed

A draft scored 2 of 3 on `p3-iteration-coordinate`, a request to coordinate one iteration across frontend, backend and testing. Repeated 40 times per side:

| Wording | Reached `product-rd-workflow` |
| --- | ---: |
| Old | 40/40 |
| Draft | 29/40 (11 chose no skill) |
| Final | 40/40 |

The old text named cross-team coordination in its Chinese explanation, not in its trigger phrases, and the draft dropped the explanation. The final wording has it as a trigger. Comparing the old and new text of all 33 skills turned up more subjects lost the same way. Six descriptions changed for that reason, and `dropped-wording-probes.jsonl` asks about such subjects. The coordination question ran on the wording with that trigger in place; two later additions, `TypeScript` for `software-architecture` and components for `miniapp-product-dev`, are covered by the table above.

## Order of the trigger phrases

Adding the wiki triggers first pushed other phrases of `tighten-doc` past the first 100 characters. Moving phrases, without adding any, gave these results with descriptions cut to 100 characters:

| Question | main | Before reordering | Final |
| --- | ---: | ---: | ---: |
| A diagram that looks wrong (`route-figure-craft-unease`) | 0/5 | 0/5 | 5/5 |
| Layering of a Python service (`new-py-arch`) | 20/20 | 16/20 | 20/20 |
| Is this change worth making (`route-change-worth-fixing-verdict`) | 0/20 | not measured | 1/20 |

With full descriptions all three pass every time.

## What hosts and directories show

- `npx skills add <checkout> --list` finds 33 skills, and every description opens in English.
- In the maintainer's Claude Code, which lists 90 skills, all 33 descriptions appear in full, with the old and the new wording.
- The descriptions total 5,500 characters. The old ones totaled 5,419 and the limit is 5,500.
