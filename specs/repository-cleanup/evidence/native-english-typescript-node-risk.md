# Checks of the TypeScript, Node.js and risk pages

The pages are the `SKILL.md` files of `typescript-dev`, `nodejs-service-dev` and `feature-risk-router`, compared with commit `d60a0633`. The YAML blocks with the descriptions and trigger phrases are identical byte for byte.

## Rules

Each page was compared with its old version rule by rule. A script compared the commands, file names, status names and links: none is lost. The risk page has two new ones, `AGENTS.md` as an example of an agent contract, and the path of the standard for review findings, which the old page mentioned without a path.

The ten simple risk tags are now a table. The six tags with conditions of their own keep a section each.

## Situations

These are answers of a model, not of people. Gemini got one page at a time and answered situations about it: 9 for `typescript-dev`, 11 for `nodejs-service-dev` and 14 for `feature-risk-router`. It did this twice with the old page and twice with each later version. The answers led to the same decisions with all of them. So the test shows that these rules still reach the reader. It does not show that the new text is better.

A real Claude Code session also got the plugin from this branch, in a small test repository. Asked how risky it is to change the script that decides about merges, it loaded the new `feature-risk-router` page and required the `shared-gate` tag, tests, an independent review and a challenge before the merge.

## Wording

Gemini also read each page twice, without knowing whether it was old or new, and marked what a native speaker would not write or had to read twice.

| Page | Old page | First new version | Second version | Final version |
| --- | --- | --- | --- | --- |
| `typescript-dev` | 20, 23 | 25, 27 | 8, 10 | 9, 10 |
| `nodejs-service-dev` | 35, 38 | 43, 45 | 23, 17 | 15, 9 |
| `feature-risk-router` | 65, 57 | 60, not counted | 36, 35 | 37, 36 |

The first new version was worse than the old page for two of the three. It avoided the usual technical terms and described them instead: "let the work in progress finish within a limit" for "drain in-flight work", or "the isolation of tenants" for "tenant isolation". Engineers know these terms, and the descriptions were harder to read. The second version uses the terms. The second reading of the first risk page is not counted, because the page was being corrected at that moment.

The marks that remain mostly ask for a synonym, or for an explanation of a term that engineers know. Marks that asked for a synonym only, for another status name or for another rule were not followed.

The corrections after the reviews, listed below, were made after the last reading and the last answers.

## Reviews

Gemini reviewed commit `77505800` against `d60a0633` and reported ten findings, three of them P1. All ten were right and were corrected:

- The pages of `typescript-dev` and `nodejs-service-dev` had lost the sentence that `test_ai_coding_implementation_gates.sh` requires in every development skill. The test confirmed it: it failed on `nodejs-service-dev`.
- The risk page only described `references/security-review-gate.md`. Now it tells the reader again to load and apply it.
- Shorter wording had narrowed rules: network input to responses, financial finality to payments, user-facing semantics to what users see, the live-data boundary to a list of live data, a requirement for the PR to reviews only, and the review and challenge of a shared gate to a decision about them.
- The steps that prove a write were presented as alternatives. Now the reader works down the list, and only the check is repeated, not the write.
- The register rows said "readers" where a model had read the pages.

A challenge by Gemini on the corrected commit `35f1006b` reported five more findings, one of them P1. All five were right and were corrected:

- The first correction had replaced a sentence on the Node.js page that a row of the source register points to. The old sentence is back.
- On the risk page, the status **pending-dedicated-review** depended on whether a security skill is available. Now it is a sentence of its own again.
- The last step for proving a write could be read as permission to repeat the write. Now it speaks only of the check.
- An agent that decides whether something is allowed counts as `ai-action` again.
- For a shared gate, the review and the challenge must be conclusive, and their findings must be resolved.

A last review by Gemini of these five corrections, commit `65ff3251`, had no findings. The results of all three passes are in the files `native-english-typescript-node-risk-review.json`, `-challenge.json` and `-delta-review.json` next to this one. After the reviews, the commits were combined on a newer `main`. The three pages are the same as in `65ff3251`.
