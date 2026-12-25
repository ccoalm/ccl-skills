# Checks of the app and mini-program references

The change covers dense passages in 14 files in the `references/` directories of `app-cross-platform-dev`, `miniapp-product-dev`, compared with `main` `f5468c49`. The main pages of the skills are not part of it.

## Rules

Only wording that was hard to read was changed: sentences without a verb, sentences with several rules, and chains of nouns. Nothing was moved to another file, and no rule was meant to change. Headings, code, links and the phrases that the source register or tests point at are unchanged.

Gemini compared the old and the new text of each file, rule by rule, and listed every difference in meaning. The differences that it found in the first version are corrected. In a second comparison it found none in 12 of the 14 files, and five places in the other two; for example, two topics of a checklist had become instructions to define them. The old words are back in those places. Those two files were not compared again after that.

No real session has used the new text, and there were no test tasks. Nothing here shows that agents work better with it.

## Wording

Gemini saw changed passages of each file in the old and the new version, in random order and without knowing which was which. Where a block of neighboring changed lines has the same number of lines in both versions, each line is one passage. Otherwise the whole block is one passage, so a file can have fewer passages than changed rules. A file with more than 14 passages is represented by 14 of them, picked at random. One block of more than 9,000 characters was left out at first; it was then cut into one passage per old line and compared in the same way (4 passages in `mobile-quality-release.md`, included in the table). For each passage it chose the one that a native speaker would rather have written and would understand at the first reading:

| Skill | File | Words | New preferred | Old preferred | Same |
| --- | --- | --- | --- | --- | --- |
| `app-cross-platform-dev` | `android-dev.md` | 3,490 → 3,739 | 14 | 0 | 0 |
| `app-cross-platform-dev` | `flutter-dev.md` | 2,900 → 3,056 | 14 | 0 | 0 |
| `app-cross-platform-dev` | `ios-dev.md` | 2,115 → 2,263 | 14 | 0 | 0 |
| `app-cross-platform-dev` | `kotlin-multiplatform.md` | 1,492 → 1,537 | 14 | 0 | 0 |
| `app-cross-platform-dev` | `mobile-platform-boundaries.md` | 5,121 → 5,236 | 13 | 1 | 0 |
| `app-cross-platform-dev` | `mobile-quality-release.md` | 4,050 → 4,145 | 18 | 0 | 0 |
| `app-cross-platform-dev` | `source-evidence-map.md` | 1,324 → 1,393 | 9 | 0 | 0 |
| `miniapp-product-dev` | `contracts-and-state.md` | 2,441 → 2,508 | 13 | 0 | 1 |
| `miniapp-product-dev` | `cross-stack-alignment.md` | 1,919 → 1,970 | 14 | 0 | 0 |
| `miniapp-product-dev` | `framework-choice.md` | 1,418 → 1,449 | 14 | 0 | 0 |
| `miniapp-product-dev` | `platform-capabilities.md` | 2,701 → 2,777 | 14 | 0 | 0 |
| `miniapp-product-dev` | `product-page-checklist.md` | 354 → 369 | 4 | 0 | 0 |
| `miniapp-product-dev` | `qa-release.md` | 3,179 → 3,249 | 13 | 1 | 0 |
| `miniapp-product-dev` | `source-evidence-map.md` | 1,757 → 1,800 | 11 | 0 | 0 |
| All | | 34,261 → 35,491 | 179 | 2 | 1 |

To see whether this comparison only rewards longer sentences, Gemini also got a rewrite that had been withdrawn because it was worse: three references of `nodejs-service-dev`, in which nearly every compound had been taken apart. There it preferred the old text in 36 of 42 passages.

The two passages in which the old text was preferred went back to the old text.
