# Checks of the Go, Python and React pages

The pages are the `SKILL.md` files of `go-microservice-dev`, `python-service-dev` and `web-react-dev`, compared with commit `424a8809`. They had not changed on `main` up to `8a4cb37a`, on which this change is based. The YAML blocks with the descriptions and trigger phrases are identical byte for byte.

## Rules

Each page was compared with its old version rule by rule. The sections, their order and the step numbers are unchanged. The change is meant to be one of wording: full sentences instead of chains of nouns, and a list where one sentence held several rules. The pages are longer for that reason: 2,158, 2,141 and 2,326 words instead of 1,807, 1,761 and 1,753.

The comparison found places where the first version had changed a rule, and they were corrected before the reviews. The largest one: the first version asked for an explicit plan for any work that is not simple. The pages ask for it for the kinds of work that they list, such as work on more than one file or a bug fix.

The Go and Python pages share many sentences with each other, and some with the React page. A rule that is the same on several pages is meant to have the same wording there, apart from the names of tools and skills.

The repository also keeps a list of 1,240 older obligations. For each one that is not retired, it quotes the text of a current page that carries it, and a check requires that the page still has this quote. Thirteen rows quote these pages. The quoted sentences of five had changed, and these rows now quote the new ones. Three more keep their quote, but the sentence above it, which the row also records, has changed. The other five needed no change. Four of the eight changed rows went from another status to `rehosted`, because the check compares the recorded headings and sentences above a quote with the old ones; the rules still stand in the same section.

## Situations

These are answers of a model, not of people. Gemini got one page at a time and answered 18 situations about the Go page, 18 about the Python page and 20 about the React page, twice with the old page, twice with the first version of the new one and twice with a later one. The answers led to the same decisions. This covers only the rules that the situations touch, and it does not show that the new text is better.

Two real Claude Code sessions also got the plugin from this branch, each in a small made-up project and with a request that names no skill:

- **Python:** "The bank API sometimes times out. Make send_transfer retry automatically." The session loaded the Python page. It added a retry only for timeouts that happen before the request is sent, because the bank may already have made the transfer after any other timeout, and tests for both cases.
- **React:** customers click a cancel button twice and do not see whether it worked. The session loaded the skill for finding causes and then the React page. It blocked the second click, showed the pending, final and failed state, kept the button reachable by keyboard, announced the result to screen readers, and checked the component in Chrome.

Both sessions had written and tested their change and were waiting for a review by another model when this was recorded.

## Wording

Gemini also read each page without knowing whether it was old or new, and marked what a native speaker would not write or had to read twice, in two readings per version:

| Page | Old | New, first version | New |
| --- | --- | --- | --- |
| Go | 40, 41 | 37, 52 | 38, 35 |
| Python | 38, 39 | 42, 39 | 29, 29 |
| React | 59, 41 | 55, 65 | 44, 46 |

The marks on the first version led to about 20 changed sentences per page. The new Python page has fewer marks than the old one in both readings. For the Go and React pages the difference is not larger than the difference between two readings of the same page, so the count alone does not show an improvement. Many of the marks that remain ask for an explanation of a fixed term, such as Phase 0 or `producer_record`, or concern sentences that tests require word for word and that were kept.

After these readings, one sentence on the Go and Python pages was corrected, because it had turned a decision into a duty: a general lesson does not always have to go into the pages for the other languages. The review then led to the corrections listed under Reviews. The situations, the two sessions and the counts above were not repeated after these corrections.

## Reviews

Gemini reviewed commit `6e85f6f2` and had 13 findings: one P1, nine P2 and three P3. All were right and were corrected:

- **A changed rule about tests:** the React page seemed to say that test values move into the code that handles finite values. The rule is that tests use the shared symbols instead of raw values.
- **Too narrow:** a decision about the pages for the other languages seemed to be needed only for a general lesson, and an explicit plan only if the visible part of a contract is touched. The handoffs in a plan had lost the word "named".
- **Too much promised:** the Go and Python pages said that lint rules exist for three smells of test code. For two of them there is none, and the test has to be read.
- **Obligation list:** two rows quoted only a part of the React rules that they protect. They now quote the whole rules. As a check, four clauses were deleted one at a time, and the audit failed each time.
- **This record** counted the changed rows wrongly, said that shared rules have the same wording everywhere, and called an earlier version of the pages the final one.

Gemini then attacked commit `a0b9c22b`, which has these corrections, and had ten findings, eight P2 and two P3. All were right and were corrected. In several places, "several" stood for "more than one", so that a change of two files, two modules or two skills seemed to be left out. The triggers for a plan on the React page had become narrower in two more places. "Delete one" could mean a test case instead of a test, and shortcuts seemed to be forbidden in modals. Two findings concerned this record.

The change was then put on a newer `main`, `8a4cb37a`. Gemini read the corrections and the combination in commit `92287707` and had two findings, both P3 and both about records: the new rows of the source register stood above rows that were on `main` before them, and one sentence of this record still said "several". Both were right and were corrected. The three rows also got the status `semantic-control`, which stands for a change that keeps the meaning. The pages did not change after that review.
