# Checks of the two style samples

The samples are `docs/testing-handbook.md` and `skills/requirement-scope/SKILL.md`, compared with commit `397de2c1`.

## Rules

Both pages were compared with their old version rule by rule. Every field name, status value, command and link of the old pages is in the new ones, and the description of the skill is unchanged. The comparison found four sentences that had changed a rule, all corrected:

- A limit counts when it already applies, not only when the user set it.
- The appetite may be `not-applicable` only when there is no investment to decide.
- `human-decision` marks the core of P0, not every decision that belongs to a person.
- A host smoke test that has to run keeps the work from being complete. The draft said that it blocks the release.

## Readers who saw only the new page

Gemini read each page twice, before and after corrections, without the old text. It listed the sentences that sounded translated and answered five situations per page. All answers followed the rules. Its notes led to these changes:

- The handbook now explains host, producer, client member and binding, and says when each final state applies.
- It no longer says that a test whose expected value shares a source with the code "detects change". Such a test stays green.
- It separates writing down a test case from running its test.
- The skill now says what the closure table is.

Labels that the other requirement skills also use, such as "Affected objects" and "Security four questions", stay until those skills are rewritten.

## Tests

`eval/body-compliance-eval.rb` asks an agent questions that touch the rules of a skill and checks the answers with patterns. The four questions about this skill were asked five times each, with the old and with the new text, on Opus and on Sonnet.

The old patterns failed correct answers: three of the four questions accepted only Chinese wording, and the answers were in English. Two of them, `scope-p0` and `scope-appetite`, now accept English too. The third, `scope-appetite-na`, is about a task that has no budget. It needed another solution, because its patterns had to judge whole English sentences and every correction let one more wrong answer through or refused one more correct answer. The question now asks for the value of the field on the last line, and the check reads that line. It does not tell the agent which values exist.

| Text | Model | Three unchanged questions, old patterns | The same answers, final patterns | Changed question |
| --- | --- | --- | --- | --- |
| Old | Opus | 5 of 15 | 15 of 15 | 5 of 5 |
| Old | Sonnet | 5 of 15 | 15 of 15 | 5 of 5 |
| New | Opus | 5 of 15 | 15 of 15 | 5 of 5 |
| New | Sonnet | 4 of 15 | 14 of 15 | 5 of 5 |

- The one miss is real: an answer about deleting old tickets never named the security four questions. Sonnet answered that question ten more times with each text, and all twenty answers passed, so the miss does not point at the new text.
- All 170 saved answers to the three unchanged questions, from every draft of the skill, were graded with the final patterns: 169 pass, and the miss is the one above.
- The changed question can fail. With the rule about `not-applicable` replaced by its opposite, all ten answers ended with `appetite: open` and failed.
- The older check of `scope-appetite-na` also failed any answer that says "blocked" after "Appetite". That is gone, because it refused correct answers such as "no budget is planned, so nothing is blocked". An answer that gives the right value for a wrong reason can therefore pass now. In the 30 answers to the changed question, the value always followed the reason.

`test_body_compliance_grading.sh` has 43 new cases (G19 to G21): correct answers that must pass and wrong answers that must fail. To check the cases, 29 parts of the new patterns were removed or loosened one at a time, and a case failed every time. Variants of a word inside one pattern, such as "is", "stays" and "remains", were not removed one by one.

The answers to both texts were graded with the same patterns. These questions cannot show that the new text is better, only that the four rules still hold. For the three unchanged questions the patterns look for the words of a rule, so an answer phrased in an unforeseen way can still be graded wrongly.

Real sessions on Opus loaded the skill as a plugin, for two requests: deleting old tickets in bulk, and a short scope table with a two-week limit. Both requests ran on the old text, on an earlier draft and on the final text. In all six sessions the agent chose this skill, read `security-four-questions.md` and `requirement-closure-contract.md`, and left the open decision to the user.

## Independent review

Gemini reviewed the change, then tried to break it, then checked each round of corrections. The first three commits named here are drafts. They were combined into `2358981d` before the pull request.

| Pass | Reviewed commit | Findings | Result |
| --- | --- | --- | --- |
| [Review](native-english-samples-review.json) | `3a277e72` | 7 (2 P1, 3 P2, 2 P3) | All corrected in `60d20741` |
| [Challenge](native-english-samples-challenge.json) | `60d20741` | 5 (1 P1, 4 P2) | All corrected in `c5eaf59a` |
| [First check of the corrections](native-english-samples-delta.json) | `c5eaf59a` | 7 (7 P2) | All corrected in `2358981d`. Each example became a case |
| [Second check](native-english-samples-delta-2.json) | `2358981d` | 5 (5 P2) | All corrected in the commit after it |
| [Third check](native-english-samples-delta-3.json) | `b1a3b228`, a draft of the commit after `2358981d` | 1 (1 P1) | Corrected in that commit |
| [Fourth check](native-english-samples-delta-4.json) | `ee37514c`, only the correction of the third check | 0 | Nothing to correct |
| [Fifth check](native-english-samples-delta-5.json) | `dee6a280`, the merge of main | 0 | Nothing to correct |

Main had meanwhile rewritten the explanation (`why`) of every question in `eval/body-compliance-eval.rb` in English, and this change had rewritten the patterns of three of them. The merge keeps the explanations from main and the question text and patterns from this change. The fifth check covers that combination. All 336 cases passed again, and all 29 removals were caught again.

The four P1 findings:

- The handbook asked only whether retry is disabled when it should be. The old page asked for the disabled state and for retry. Fixed: it asks for both again.
- `scope-appetite-na` accepted an English answer that refuses the value. Fixed, in the end by reading the last line.
- `scope-appetite` did not accept "undecided" without the word "open". Fixed, and covered by cases.
- The draft changed a row of the source register that was already committed, although that file only takes new rows. `make test-affected` failed for the same reason. Fixed: the row is back as it was, and a new row describes the later change.

The first four passes all found sentences that the patterns of `scope-appetite-na` judged wrongly. After the fourth the patterns were replaced instead of corrected again, as described under Tests. The second check also found two false statements in this record, about which patterns had been tested and how many answers had been graded. Both are corrected above.

In the file of the third check, one citation names two lines of this record (`:51,58`), a form that `scripts/check-spec-references.py` cannot read. The two backticks around it are written as `\u0060`, so the parsed text is the same as the review output.
