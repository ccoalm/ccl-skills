# Checks of the pages about command-line tools and interface design

The pages are the `SKILL.md` files of `terminal-cli-dev` and `product-ui-ux-design`, compared with commit `9fe7d81e`. The YAML blocks with the descriptions and trigger phrases are identical byte for byte.

## Rules

Each page was compared with its old version rule by rule. A script compared the commands, file names, status names and links. Two names are gone on purpose: `write(2)`, which only named the origin of an error (`EPIPE` and `BrokenPipeError` are still there), and "spec 006", a number that told the reader nothing. The comparison missed some rules that shorter wording had narrowed. The review found them, and they are corrected; see "Reviews".

`test_uiux_delivery_contract.sh` and `test_routing_pointer_integrity.sh` require some sentences word for word, for example the one about `client_entry`. They are unchanged. `test_uiux_loading_budget.sh` limits how many bytes a design task has to load. The design page stays within that limit.

## Situations

These are answers of a model, not of people. Gemini got one page at a time and answered situations about it: 14 for `terminal-cli-dev` and 15 for `product-ui-ux-design`. It answered twice for the old page and twice for the new one, before the corrections from the reviews. The answers led to the same decisions. So the test shows that these rules still reach the reader. It does not show that the new text is better.

A real Claude Code session also got the plugin from this branch, in a small test repository. The request was a question before a command deletes files, with a flag to skip it. The session loaded the new `terminal-cli-dev` page and then the design record it points to. It proposed prompts, streams and exit codes, treated deletion as high-risk, and asked for a full design brief, a note about the rule and the test command, and a test in a real terminal before the first code change.

## Wording

Gemini also read each page without knowing whether it was old or new, and marked what a native speaker would not write or had to read twice.

| Page | Old page | New page, before the reviews |
| --- | --- | --- |
| `terminal-cli-dev` | 49 and 49 places | 38 and 33 places |
| `product-ui-ux-design` | 69 and 69 places | 55 and 59 places |

Many of the marks that remain are in sentences that the tests require word for word. Marks that asked for another status name or another rule were not followed.

## Reviews

Gemini reviewed commit `69f247c3` against `9fe7d81e` and reported 17 findings: three P1, ten P2 and four P3. All were right and were corrected:

- Three triggers and rules on the terminal page had become narrower (P1): when to load the page about input state, when to load the page about side channels, and the rule to strip or visibly escape control and invisible characters in streamed text.
- Shorter wording had narrowed other rules on both pages, for example which sources count as reference-only, permission states, `durability` in the choice of where an error is shown, environments without a terminal, and the rule about file writes that can leave a corrupt file.
- This record had claimed more than the check showed, and had called a measurement from before the corrections the final one.

A challenge by Gemini on the corrected commit `3e81b3b4` reported four more findings, one of them P1. All four were right and were corrected:

- On the terminal page, two places no longer named delay and polling commands, backgrounding, and the shortcuts that send a session to the background as separate reasons to load the page about side channels.
- On the design page, grep or static analysis had become sufficient for text and source defects. Now it is allowed for them, as before.
- This section was missing.

A last review by Gemini of these corrections, commit `0e44f019`, had one finding (P2): in one of the two places, automatic backgrounding read like a part of delay and polling commands. The two are separate again, as in the heading and the rules of `terminal-side-channels.md`. No reviewer has read that last phrase. It was compared with that page.

After these passes, a test failed that compares a saved list of 1,240 older obligations with the current pages. The list is `obligation-mapping.jsonl` in `specs/065-uiux-evidence-delivery/`. 122 of its rows quoted sentences of these two pages, and now quote the new ones. The comparison showed four sentences on the design page that had become softer than their obligation: on the product category and component libraries, optimistic updates, high-risk flows, and defects that need rendering to detect. They are firm again.

Gemini reviewed this step, commit `524aeb0f`, and had five findings, four P2 and one P3. All were right and were corrected:

- The terminal page no longer said that product design judgment is out of scope.
- The design page no longer said that what a source leaves unspecified remains design freedom.
- Four rows of the list, among them the one for that second sentence, named a sentence that did not carry the whole obligation.

To stay within the limit of `test_uiux_loading_budget.sh`, five sentences near the restored one are shorter. No reviewer has read these last corrections. The two tests and the test of the list pass.

The results of all four passes are in the files `native-english-terminal-and-design-review.json`, `-challenge.json`, `-delta-review.json` and `-ledger-delta-review.json` next to this one. After the reviews, the commits were combined on a newer `main`.
