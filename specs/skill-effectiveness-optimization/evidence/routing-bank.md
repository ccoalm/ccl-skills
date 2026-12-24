# S1: routing task bank and the host's skill list

S1 shortened the description of every skill. This page measures whether a model still picks the right skill and how much of each description a host shows. Measured on 2026-12-22 against the baseline `86fe9727`, with Claude Opus 5.6 (`claude-opus-5-6`) in Claude Code 2.1.354.

## Routing task bank

`eval-routing-bank.rb` ran all 173 tasks of `eval/routing-tasks.jsonl`. To run in parallel, the bank was split by line into 8 parts and the results were merged, so the bank fingerprint in each report is not that of the whole bank. The process under test loaded no local hooks, MCP tools or other plugins.

| Group | Descriptions the model sees | Runs per task | Correct |
| --- | --- | ---: | ---: |
| Before, in full | The whole baseline description | 3 | 516/519 |
| Before, as shown | The text the host's list actually shows; 9 descriptions have only 9–20 characters left | 3 | 516/519 |
| After, as shown (final wording) | The final descriptions as the host's list actually shows them | 3 | 516/519 |
| After, first 100 characters | The first 100 characters of the final descriptions | 1 | 168/173 |

The source register finds this table by the original text of its third row: "最终说明在宿主列表里实际显示的文字".

- In all three groups with 3 runs, the only misses are on `p3-spec-then-tc`: 0/3 each, with `requirement-doc-writer` chosen every time. The problem existed before, and this slice did not touch it.
- No task had fewer correct answers than before, so no extra runs were needed.
- The bank does not separate "in full" from "as shown" before the change, so it is not sensitive to this kind of truncation. It can show that the new text is not worse. It cannot show that it is better.
- The group with the first 100 characters ran once, only to find wording problems. Do not read it as a hit rate. Two earlier drafts were measured the same way: 516/519 in the groups with 3 runs, and 166/173 and 169/173 in this one.
- The catalog fingerprint of that group cannot be reproduced with `--desc-budget-chars 100`. The group was cut first and then written to files, which drops a trailing space at the cut; the option keeps it.

Results per task are in `routing-bank.jsonl`.

## The host's skill list

In the maintainer's environment with about 100 skills, only the `ccl-skills` descriptions were replaced. The host was started once per size:

| All descriptions together (characters) | Shortest description shown (characters) |
| ---: | ---: |
| 15,833 (before) | 9 |
| 7,000 | 51 |
| 6,000 | 85 |
| 5,500 (the limit) | 85 |
| 5,320 (the draft before review) | 107 |
| 5,419 (after) | 86 |

The sizes 7,000, 6,000 and 5,500 were made by padding the first draft evenly. The text shown for each skill before and after is in `host-listing.json`.

## Did truncation make agents miss a skill?

There is no evidence that it did.

- Of 1,673 sessions with a skill list in the last 21 days, 17 changed React files. None of them loaded `web-react-dev`, although 16 could see its description. 16 of the 17 loaded `app-cross-platform-dev`, and import statements confirm React Native in 7 of those. The other session loaded only an Orca tool.
- A keyword search of more than 7,800 user messages from the same period found no request that belonged to one of the unloaded skills. The control words "合并" (merge) and "清理" (clean up) matched 564 and 704 messages, so the search works.
