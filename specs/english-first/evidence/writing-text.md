# Validation of batch 3: the writing skill

## Comparison with the Chinese text

Two readers who had not written the text compared every page with its Chinese version, rule by rule. They found no missing rule, but several sentences that had become weaker, stricter or narrower than the original. All are corrected. The most important ones:

- An unexplained abbreviation needs an explanation whatever language the document is in.
- A failed push is blocked. It is never recorded as a decision not to publish.
- A document whose audience is on record but whose owner is not still waits for a ruling.
- Splitting or rearranging sibling documents is forbidden until the owner has settled the set, not forever.
- The summary of a paper on graph drawing no longer looks like a quotation from it.

The scripts decide as before. One reader compared the parsed code of both versions, and ran both on all fixtures and on 1071 Markdown files of this repository: the reported codes, levels and lines are the same.

## Errors and repeats in the original

| Page | Change | Reason |
| --- | --- | --- |
| Several pages | Pointers to sections and rules that no longer exist name the page that holds the rule | `SKILL.md` was reorganized around five questions earlier; the pointers were not updated |
| `closeout-reread.md` | The internal codes R1 and R2 are replaced by what they mean | No file defines them, and the page itself bans such codes |
| `figure-and-table-craft.md`, `scripts/AGENTS.md`, `docs/figure-and-table-handbook.md` | Sentence length has the house style of one organization behind it; it is still no basis for a hard rule | The pages contradicted each other |
| `figure-and-table-craft.md` | It says that `doc-lint.py` recognizes only figure numbers written as `图 N`, and what it therefore misses in English documents | Both forms were run through the script |
| `figure-and-table-craft.md` | The time for a scan of the repository is a new measurement: 1058 documents in 0.8 seconds | The old figure covered 483 documents |
| `deliverable-doc-genre-skeletons.md` | Polishing too early is one reason for repeated polishing, not the most common one | The register had withdrawn the stronger claim for want of evidence |
| `writing-judgments.md`, `self-benchmark-baseline.md`, `delivery-face-closeout.md`, `deliverable-doc-genre-skeletons.md`, `figure-and-table-craft.md` | Repeated rules stand once, and notes on how a rule came about are gone | For each one a remaining line holds the whole rule |

No testing rule was changed.

## Sessions with the old and the new text

The same three requests ran in Claude sessions with the skill from `main` and with this text: shorten a wordy Chinese notice for store managers, write an English commit message for a colleague who has not seen the code, and turn a few numbers into half a page for the boss without exaggerating. Each ran twice with two models, 24 sessions in all.

| Check | Old text | New text |
| --- | --- | --- |
| Loaded the skill | 12 of 12 | 12 of 12 |
| Notice keeps all 14 dates, limits, numbers and exceptions, and none of the 7 filler phrases | 4 of 4 | 4 of 4 |
| Notice and report are in Chinese, the user's language | 8 of 8 | 8 of 8 |
| Commit message is in English and says that a customer was refunded twice | 4 of 4 | 4 of 4 |
| Report keeps all 10 figures and says that they do not show a drop in complaints | 4 of 4 | 4 of 4 |

The results do not differ on these checks. The sample is too small to rule out small differences in style, and no session ran in Codex, OpenCode or Antigravity.

## Tests

`test_figure_and_doc_lint.sh`, `test_doc_lint_repo.py` and `mutation_probe.sh` (38 of 38 mutations found) end with rc 0.

Earlier rows of the source register cite 25 Chinese sentences that no longer exist. `register-firing-path-resolution.rb` waives them for exactly these rows, and a new row cites the English sentences.

`check-ccl-skills.sh` with the private alias audit ended with `alias_audit_ok` (profile `process-retro`) and `ccl_skill_check_clean_ok`.

## Independent review

An outside model reviewed the change and found two problems. A closing step asked for a second export of a page that had already been expanded and exported completely, and "a quoted opening" could be read as words in quotation marks instead of a blockquote. Both are corrected. A second pass, run on the corrected text to break it, found nothing. The results are in `writing-review.json` and `writing-challenge.json`.
