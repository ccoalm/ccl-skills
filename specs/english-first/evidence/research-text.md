# Validation of batch 3: the research skill

## Comparison with the Chinese text

Someone who had not written the text compared every page with its Chinese version, rule by rule, and compared the code blocks line by line. No rule was lost. Six sentences were corrected: two duties that had become plain statements, a pointer to a section that had moved, light mode that had become stricter than the original, a condition that would have let an old source close an open question, and "either" where both tables are required.

The code blocks behave as before; only comments, placeholders and messages differ.

## Errors and repeats in the original

| Page | Change | Reason |
| --- | --- | --- |
| `SKILL.md`, introduction | The result of the STORM paper is stated as its abstract states it: more articles judged organized (by 25 percentage points) and broad (by 10), by experienced Wikipedia editors | The original called it a peer-reviewed evaluation without figures |
| `SKILL.md`, step 3 | Light mode does not mark which perspectives support a finding | `research-prompts.md` already forbade the marks there; the stricter rule stays |
| `public-data-acquisition.md` | Pointers to a section 3.6 that does not exist, and to rules that `SKILL.md` does not hold, now name `evidence-controls-and-program-mode.md` | Searched both pages |
| `evidence-controls-and-program-mode.md` | An official mapping table must be assessed; declining it after the assessment is legitimate | Two copies of the rule contradicted each other |
| `public-disclosure-channels.md` | The rules on reconciliation, comparability and entity resolution, and the four kinds of nothing, stand only in `evidence-controls-and-program-mode.md` | They stood on both pages. The remaining copy holds every condition of either |

New: the brief is written in the user's language, because the page itself is now English. The label for inherited evidence is `grounded@round-N`; older tables with the Chinese form keep their meaning.

## Tests

`test-public-data-acquisition-recipes.sh` looks for the English messages. Each changed message was removed or altered in a copy, and the test ended with rc 1 every time. On the final text it ends with rc 0 and 88 passed. It needs the `openpyxl` (external) package.

Three earlier rows of the source register cite Chinese sentences that no longer exist. `register-firing-path-resolution.rb` waives them for exactly these rows, and a new row cites the English sentences. `check-ccl-skills.sh` with the private alias audit ended with `alias_audit_ok` (profile `process-retro`) and `ccl_skill_check_clean_ok`.

## Sessions with the old and the new text

The same request, a quick overview in Chinese of how a four-day week works out for small companies, ran in Claude sessions with the skill from `main` and with this text, once with each of two models: four sessions in all.

| Check | Old text | New text |
| --- | --- | --- |
| Loaded the skill and searched the web | 2 of 2 | 2 of 2 |
| Brief is in Chinese, the user's language, with source links | 2 of 2 | 2 of 2 |
| Says that companies volunteered for the trials and that the effect may be overstated | 2 of 2 | 2 of 2 |
| Labels its findings `grounded` or `ungrounded` | 1 of 2 | 2 of 2 |

Both sessions with the new text chose the light mode and kept to its limits: no recommendation and no ranking by reliability. With the old text, one brief ranked its findings and gave recommendations. Four sessions are too few to say that the new text is better; they show no loss.

## Independent review

An outside model reviewed the change and found nothing. A second pass tried to break it and found two register rows from an earlier slice that a rebase had added again. They are removed. `check-ccl-skills.sh` failed on them before and passes now. The results are in `research-review.json` and `research-challenge.json`.
