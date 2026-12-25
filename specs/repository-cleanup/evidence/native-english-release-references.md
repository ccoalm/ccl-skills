# Checks of the release, risk and terminal references

The change covers the files in `references/` of `release-doc-writer` (3 files), `release-coordination` (8) and `terminal-cli-dev` (3), compared with commit `8a4cb37a`. They had not changed on `main` up to `2b1500ba`, the newest `main` that is merged into this change. The main pages of the three skills are not part of it.

## Rules

Each changed sentence was compared with its old version. Nothing was moved to another file, and no rule was meant to change. The files have 584, 1,981 and 4,370 words instead of 473, 1,570 and 3,308. They grew because long chains of conditions became lists with verbs. One heading changed: "The version pointer is just as immutable, one step earlier". No file pointed at its old wording. The other headings, labels such as `read-back`, and the phrases that the source register points at are unchanged. The Chinese words in the page about merge authorization quote what a user may type, and stay.

The page about side channels now explains two words that it had used without explanation: chrome and generation.

## Situations

These are answers of a model, not of people. Gemini got the files of one topic at a time and answered 58 situations, twice with the old files and twice with the new ones. One answer set of each kind was compared line by line, and the decisions were the same. The last corrections of single sentences came after these answers.

There were no real sessions for this change. These files are read at one step of a task, and the situations touch each of the three skills.

## Wording

Gemini also read the files without knowing whether they were old or new, and marked what a native speaker would not write or had to read twice:

| Files | Old | New, first version | New, second version |
| --- | --- | --- | --- |
| Release documents and release coordination | 52, 35 | 59, 56 | 22, 34 |
| Terminal input | 26, 29 | 27, 34 | 13, 17 |
| Streaming output | 30, 31 | 27, 25 | 18, 19 |
| Terminal side channels | 42, 64 | 48, 44 | 37, 40 |

The first version was not better than the old text, and for the release files it was worse. It had replaced ordinary compounds such as "config changes" with phrases such as "changes of config". The second version took many of the wordings that the same reader had suggested, where the rule stays the same. Its lower counts therefore partly show that the reader agrees with itself.

A rewrite of `security-review-gate.md` in `feature-risk-router` was part of this change at first. The reader marked 28 and 35 places in the old text and 30 and 29 in the new one. Because that shows no improvement, the rewrite was withdrawn, and the file is the same as on `main`.

## Reviews

The answers and the readings above came before the corrections from the reviews and were not repeated.

Gemini reviewed commit `abf4aec0` and had ten findings: one P1, five P2 and four P3. The P1 was about the register row of `feature-risk-router`, see below. In the other nine places, plainer wording had narrowed, weakened or strengthened a rule, or this record was inexact. For example, only "ID, SHA or status" was asked for where all of them are required, the output of a watcher only had to be included in the report instead of reconciled with it, and a preference had become an order. All nine are corrected.

Gemini then attacked commit `e634a8e4`, which has these corrections, and had four findings: one P1, one P2 and two P3. The P1 repeated the finding about the register row of `feature-risk-router`: it recorded a failure that the rewrite did not improve. The rewrite and its row are withdrawn. The rule about commands that stay in the foreground had become unclear about what the user must ask for; its old terms are back. The other two are corrected as well.

A last review by Gemini of these corrections, on `main` `0969b3f1`, had no findings. After it, the diagnosis references and `main` `2b1500ba` were merged in; `native-english-diagnosis-references.md` in this directory covers them. A short review by Gemini of the whole, commit `cae9e935`, had two P3 findings about sentences in the two records. They are corrected; no reference file changed after that review.
