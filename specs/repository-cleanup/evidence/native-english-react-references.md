# Checks of the React references

The change covers dense passages in 6 files in the `references/` directory of `web-react-dev`, compared with `main` `b686f8c3`. The main page of the skill is not part of it.

## Rules

Only wording that was hard to read was changed: sentences without a verb, sentences with several rules, and chains of nouns. Nothing was moved to another file, and no rule was meant to change. Headings, code, links and the phrases that the source register or tests point at are unchanged.

Gemini compared the old and the new text of each file, rule by rule, and listed every difference in meaning. In earlier versions it named 9 and 19 differences, for example "correct rendering" for "device-pixel-ratio correctness". The true ones are corrected. In a last comparison it found none in any of the six files.

There were no real sessions for this change, and no test tasks. It does not show that agents work better with the new text.

## Wording

Gemini saw up to 14 changed passages of each file in the old and the new version, in random order and without knowing which was which. For each passage it chose the one that a native speaker would rather have written and would understand at the first reading:

| Skill | File | Words | New preferred | Old preferred | Same |
| --- | --- | --- | --- | --- | --- |
| `web-react-dev` | `complex-workspace-patterns.md` | 787 → 900 | 13 | 1 | 0 |
| `web-react-dev` | `embedded-h5-in-host.md` | 2,312 → 2,543 | 14 | 0 | 0 |
| `web-react-dev` | `react-architecture.md` | 8,536 → 8,770 | 14 | 0 | 0 |
| `web-react-dev` | `source-evidence-map.md` | 1,167 → 1,429 | 14 | 0 | 0 |
| `web-react-dev` | `web-quality-release.md` | 9,217 → 9,437 | 14 | 0 | 0 |
| `web-react-dev` | `web-ui-quality.md` | 2,994 → 3,066 | 9 | 1 | 0 |
| All | | 25,013 → 26,145 | 78 | 2 | 0 |

To see whether this comparison only rewards longer sentences, Gemini also got a rewrite that had been withdrawn because it was worse: three references of `nodejs-service-dev`, in which nearly every compound had been taken apart. There it preferred the old text in 36 of 42 passages.

The two passages in which the old text was preferred went back to the old text.
