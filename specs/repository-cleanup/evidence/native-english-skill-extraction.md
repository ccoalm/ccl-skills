# Checks of the page about turning experience into skills

The page is the `SKILL.md` file of `skill-extraction-workflow`, compared with commit `e2d6d407`. It had not changed on `main` up to `8b8f67b2`, on which this change is based. The YAML block with the description and trigger phrases is identical byte for byte.

## Rules

The page was compared with its old version rule by rule. The sections, their order and the step numbers are unchanged. The change is meant to be one of wording: usual words instead of names that only the authors know, and full sentences instead of chains of nouns. Four things go further:

- Two rules about the independent review and the adversarial challenge covered the same two passes. They are now one rule. The table below shows where each part went.
- The rule about interface design gave a shortened version of six obligations and named the reference with the full text only at the end. It now says first that this text must be loaded, and its short version leaves out some examples, such as who owns which part of a mini-program lesson. The reference has them.
- The list of what to discard when rules conflict repeated part of the section about what not to extract. It now points to that section, which got the one case it lacked, a deprecated tool.
- The rule about corrections that concern tests was one long sentence. It is now a list with one line for each case.

| Part of the two old rules | Where it is now |
| --- | --- |
| Non-wording work needs one independent review and one adversarial challenge, each a single run of the review script | First sentence of the merged rule |
| The cases: deep extraction, several skills, a new shared skill, operational or architectural rules | In parentheses in the same sentence |
| What the review looks for, and what the challenge looks for | (a) and (b) |
| A further pass on later changes, except evidence records that nothing executes | Third sentence |
| Necessary passes need no new permission; repeated rounds go through the checkpoint | Fourth sentence |
| Where to read about the baseline, mutation walks, waivers and passes without a result | Last sentence |
| The six blind spots to check before the challenge | Still the bullet under this rule |

Rows of the source register cite 18 sentences of this page, and all of them stand on it word for word. The repository also keeps a list of 1,240 older obligations; for each one that is not retired, it quotes a sentence of a current page, and a check requires that the page still has the quote. One of its rows quoted a sentence of this page about the charter, and now quotes the new one.

## Situations

These are answers of a model, not of people. Gemini got one page at a time and answered 24 situations about it, twice with the old page and twice with the new one. The answers led to the same decisions. This covers only the rules that the situations touch, and it does not show that the new text is better.

A real Claude Code session also got the plugin from this branch, in a small test repository with a made-up skill for release notes and a made-up note about a release that went wrong twice. It was asked what to change in the skill and what it needs first. The session loaded the new page without being told to. It named a cause wider than the last incident, asked whether the skill had been used at all and for the changes of both releases, so that the new rule can be seen to fail before and pass after, and said that the change needs an independent review and a challenge. It also said which steps it had not done. It changed no files.

## Wording

Gemini also read each page without knowing whether it was old or new, and marked what a native speaker would not write or had to read twice: 109 and 120 places on the old page, 72 and 80 on the new one. Many of the marks that remain are about sentences that the register cites, or ask for an explanation of a term of this workflow. Marks that asked for another status name or another rule were not followed.

## Reviews

The answers, the session and the readings above came before the corrections from the reviews.

Gemini reviewed commit `93727514` and had eleven findings: one P1, eight P2 and two P3. Ten led to a correction:

- **A test would have failed:** `test_extraction_review_gate.sh` requires that the page names the review script close to the words "non-wording". It passes now, and it belongs to the checks that are run for this change.
- **Wrong:** the page said that the ordinary success line of the check means that the private audit has not run. The line also appears when that audit has passed. A missing mechanism needed a search hit as its proof, where the proof is a search without hits.
- **Weaker or narrower:** the pass over later changes had lost its "must", and the pointer to the paths of a correction its instruction to read; a correction about tests went to the testing skill whenever nothing was called deferred; only review lanes could not be called unavailable without an attempt; two entries in the list of references had lost the cases in which they are required.
- **Moved by accident:** the six blind spots stood under the wrong rule.
- **This record** had not named one change to the rules, and had no table for the two merged rules.

One finding was not followed. It asked for another kind of evidence in the source register, because the model's answers had not changed. What failed on the old page is that it was hard to read. That is measured on both pages, and the row and this record say no more than that.

Gemini then attacked commit `7a348b06`, which has these corrections, and had four findings: three P2 and one P3. All were right and were corrected:

- The new explanation of a verdict called a mechanism covered if it is only named. It is covered only if the page has a decision point for it.
- A review counted as soon as it could show which tools it had. It must show that its tools were restricted.
- Two pointers to references had lost topics. The one to `references/firing-point-placement.md` now names output shapes, option sets and the fields that name an owner. The one to `references/rule-consolidation.md` now says that old register rows stay as they are and that removed rules stay traceable.

To stay within the limit of 5,000 words, a few other sentences became shorter without a change in what they require: the pointer to the reference list, the sentence about several causes of real failures, the one about external packs, and the one about reviews that do not count.

Gemini read these corrections in commit `e06e4c24` and had three findings, two P2 and one P3. All were right and were corrected. The pointer to `references/firing-point-placement.md` had become a closed list and spoke of comparing fields; it now has an open list again and names the invoke bar, the rule that naming an owner in a field does not count until its skill is loaded. The third finding was about this record. No reviewer has read these last corrections.
