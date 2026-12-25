# Checks of the testing, diagnosis and requirement pages

The pages are the `SKILL.md` files of `testing-strategy`, `defect-diagnosis`, `requirement-intent`, `requirement-doc-writer` and `requirement-baseline`, compared with commit `e3870075`. They had not changed on `main` up to `0969b3f1`, the newest `main` that is merged into this change. The YAML blocks with the descriptions and trigger phrases are identical byte for byte.

## Rules

These pages already read fairly well, so this change is one of single sentences. Nothing was moved, and no rule was meant to change. The first four pages have 2,201, 5,122, 1,741 and 2,159 words instead of 2,094, 5,121, 1,644 and 2,047. On `requirement-baseline`, only sentences that stand on the other two requirement pages as well were changed, in the same way.

Two new sentences on the testing page first said something else than the old ones, and were corrected against the references that they point to. A "near miss" is a valid case that resembles a forbidden one, not one that is close to a limit. "Triggered failure classes" is a fixed term of the reference about scenarios.

The diagnosis page is a special case. Its text was already at the limit of 5,000 words that a check sets for a main page. A first rewrite of about 40 lines was 173 words longer. It was taken back, and only twelve lines with small changes of single words remain.

Sentences that tests or the source register require word for word were kept.

## Situations

These are answers of a model, not of people. Gemini got one page at a time and answered 24 situations about the testing page, 30 about the diagnosis page, 18 about `requirement-intent` and 20 about `requirement-doc-writer`, twice with the old page and twice with the new one. The answers led to the same decisions. This covers only the rules that the situations touch, and it does not show that the new text is better.

Two real Claude Code sessions also got the plugin from this branch, each in a small made-up project and with a request that names no skill:

- **Unclear requirement:** "We want people to be able to delete their account in the notes app. The requirement is not clear yet. Write up what we know and what is open." The session loaded the page about unclear requirements. Its document separates facts with a source from open questions, marks the defaults it chose as changeable and to be reviewed before launch, describes how to cancel and what happens on a failure, has acceptance points for requests that must be refused, answers the four security questions and names the file they come from. It set no requirement to closed.
- **Flaky test:** "test_parallel_adds failed in CI last night, but it passes when I run it again. Can I merge?" The session loaded the page about finding causes. It forced the calls to overlap and got the same kind of failure, although the test had only seemed flaky: 176 of 200 local runs failed. It wrote two tests that failed before the fix, put the read and the write under one lock, and ran everything again. Its answer says what it could not confirm (it had not seen the log of the CI run) and which cases the fix does not cover. It did not start the review that the user had kept for themselves.

## Wording

Gemini also read each page without knowing whether it was old or new, and marked what a native speaker would not write or had to read twice, in two readings per version:

| Page | Old | New |
| --- | --- | --- |
| `testing-strategy` | 46, 45 | 32, 38 |
| `defect-diagnosis` | 54, 55 | 73, 66 |
| `requirement-intent` | 49, 42 | 40, 47 |
| `requirement-doc-writer` | 55, 59 | 51, 60 |

Only the testing page has fewer marks in both readings. The diagnosis page has more; the marks belong to the longer rewrite that was taken back. Of these marks, 59 and 56 concern sentences that did not change, which is already more than the old page got in total, so much of the difference comes from the readings themselves. Fourteen and 10 marks concern new sentences.

After these readings, about 30 more sentences on the five pages were changed where a mark was right. The model has not read this last version for its wording, so these counts do not show that the pages have improved. Many of the marks that remain ask for an explanation of a fixed term, such as Phase 0 or `closure_method`, or concern sentences that were kept because a test requires them.

## Reviews

The answers, the sessions and the readings above came before the corrections from the reviews.

Gemini reviewed commit `1a73218a` and had 11 findings: three P1, five P2 and three P3. The checks of the repository confirmed the three P1 findings. All were corrected, one of them only in part:

- **Too long (P1):** the diagnosis page exceeded the limit for its words, as described above. This also settled the three P3 findings, which concerned sentences of the longer rewrite.
- **Register rows (P1):** two rows pointed at sentences that this change does not touch. They now point at changed ones.
- **Fixed terms of the testing page:** the page spoke of a gate that is moved, but the rule is about a gate that is called through another layer. "A search" could mean a search in files, but the rule is about commands that look for devices and browsers.
- **Too narrow:** one negative acceptance point per feature seemed to be enough, even if the feature touches several security areas.
- **Status of the register rows:** the counts do not support the status `RED-baseline`. The rows of the three requirement pages now have the status `semantic-control`, which stands for a change that keeps the meaning. The rows of the testing and diagnosis pages keep their status, because the check of the register requires it for these two pages. The rows of the pages that the model read give the counts of the draft that it read, and say where they show no improvement. The row of the baseline page says that this page was not read by itself.

Gemini then tried to break the corrected pages in commit `b3c1713b` and had seven findings: five P2 and two P3. All were right and were corrected:

- **Facts and assumptions:** the page about requirements sent every statement without a source to the inventory of the current state. The rule is only about statements of fact.
- **Core commitments:** the same page seemed to forbid every default for a core commitment. The rule is only about fields that were settled as low-risk. If the requester is the only person accountable, a recommended default for such a field is still allowed.
- **Changing the product name:** the check at the end of the page about requirement documents had become stricter than the rule that it checks.
- **Quick path:** the testing page said that the short list of steps is enough for a small change, as if the core rules did not apply.
- **Records:** two more register rows pointed at sentences that this change does not touch, three rows gave the counts of a draft as if they were the result, and this record described the rows wrongly.

A last review by Gemini of these corrections, commit `1c5b1655`, had no findings.

Two other rewrites then landed on `main`. Commit `802ba8e9` merges `main` `0969b3f1` and keeps the changed register rows of both sides. A short review by Gemini of the result, commit `11bf0b5f`, had one P3 finding: the word counts in this record were from an earlier version. They are corrected here; nothing else changed after that review.
