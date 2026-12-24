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

`eval/body-compliance-eval.rb` ran four probes on the skill, five runs each, with the old and the new text on Opus and Sonnet.

The first grading failed correct answers, because three probes accepted only Chinese wording and the answers were in English. The patterns now accept English too. `test_body_compliance_grading.sh` has 45 new cases for them (G19 to G21): correct answers that must pass and wrong answers that must fail. Each branch of the new patterns was removed in turn, and a case failed every time.

| Text | Model | Graded with the Chinese patterns | With the final patterns |
| --- | --- | --- | --- |
| Old | Opus | 9 of 20 | 20 of 20 |
| Old | Sonnet | 7 of 20 | 20 of 20 |
| New, final | Opus | not graded this way | 20 of 20 |
| New, final | Sonnet | not graded this way | 19 of 20 |

The one miss is real: an answer about deleting old tickets never named the security four questions. That probe was repeated ten times on each text, and all twenty answers passed, so the miss does not point at the new text.

The answers to both texts were graded with the same patterns. These probes cannot show that the new text is better, only that the four rules still hold. The patterns look for the words of a rule, so an answer phrased in an unforeseen way can still be graded wrongly.

Real sessions on Opus loaded the skill as a plugin, for two requests: deleting old tickets in bulk, and a short scope table with a two-week limit. Both requests ran on the old text, on an earlier draft and on the final text. In all six sessions the agent chose this skill, read `security-four-questions.md` and `requirement-closure-contract.md`, and left the open decision to the user.

## Independent review

Gemini reviewed the change, then tried to break it, then checked the corrections. The commits named here are drafts; they were combined into one before the pull request.

| Pass | Commit | Findings | Result |
| --- | --- | --- | --- |
| [Review](native-english-samples-review.json) | `3a277e72`, a draft of `60d20741` | 7: two checks missing from the handbook, two conditions lost in the skill, three patterns too loose | All corrected in `60d20741` |
| [Challenge](native-english-samples-challenge.json) | `60d20741` | 5, all about the English patterns | Corrected in `c5eaf59a` |
| [Check of the corrections](native-english-samples-delta.json) | `c5eaf59a` | 7, all about the same patterns and their cases | Each example became a case. 15 of the new cases failed before the patterns were corrected and pass now. Cases that tested something other than their name said were split or replaced |

No review ran on the last correction. It changes only the grading patterns and their cases. The 220 answers saved from the runs above were graded again with it: 219 pass, and the miss is the one described above.
