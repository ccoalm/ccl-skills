# Checks of the page about the product workflow

The page is the `SKILL.md` file of `product-rd-workflow`, compared with commit `b661c83e`. It had not changed on `main` up to `e3870075`, on which this change is based. The YAML block with the description and trigger phrases is identical byte for byte.

## Rules

The page was compared with its old version rule by rule. The sections, their order and the step numbers are unchanged. The change is meant to be one of wording: full sentences instead of chains of nouns, and usual words instead of names that only the authors know.

A test, `test_ai_coding_implementation_gates.sh`, requires 21 rules and table rows of this page as whole lines in a fixed section. Twelve of them were among the hardest sentences of the page. They were changed in the page and in the test together, and the test requires the same number of lines in the same sections as before. To show that it still guards them, an exception was added to each of the twelve lines, one at a time: the test failed twelve times. The skill check, `check-ccl-skills.sh`, requires 23 phrases and headings anywhere on the page. Four of them were changed in the page and in the check together. To show that the check still guards them, one word of each was replaced on the page, one at a time: the check failed four times and named the missing phrase.

`requirement-baseline` was read as well and is not changed. Most marks on it ask for a definition, or for another name for a label that the four requirement skills share.

## Situations

These are answers of a model, not of people. Gemini got one page at a time and answered 21 situations about it, twice with the old page and twice with the new one. The answers led to the same decisions. This covers only the rules that the situations touch, and it does not show that the new text is better.

A real Claude Code session also got the plugin from this branch, in a small test repository with a made-up service for exports. The task was to plan, without code, a limit of five exports per user and day, where starting the same export twice counts once and another team calls the service. The session loaded the new page without being told to, then the reference about plans and design, the skills for architecture, tests and risk, and the reference about high-risk features. It wrote a design with interface, data, failures, rollout and rollback, a table of test cases and an answer to who decides the identity of a user, had the plan reviewed, and gave its assumptions instead of asking for a confirmation. It changed no files in the repository.

## Wording

Gemini also read each page without knowing whether it was old or new, and marked what a native speaker would not write or had to read twice: 74 and 70 places on the old page, 71 and 57 on the new one. The difference is small and the two readings of the same page differ by as much, so the count alone does not show an improvement. Many of the marks that remain ask for an explanation of a fixed term, such as Test Phase 0 or write-finality, or concern sentences that tests require word for word and that were kept. Marks that asked for another status name or another rule were not followed.

## Reviews

The answers, the session and the readings above came before the corrections from the reviews.

Gemini reviewed commit `62259f75` and had nine findings: one P1, six P2 and two P3. All were right and were corrected:

- **The target may have to be fetched in more cases (P1):** the page asked for a fetch only if the target branch has a remote. It now says again that the target counts as remote-backed unless it is proven to be local-only, and it keeps the old sentence about the fetch. `check-ccl-skills.sh` requires that old sentence again.
- **Too wide:** a field that names an owner seemed to count only with a loaded owner, also when the owner is not needed. The rule is about triggered values.
- **Circular or conditional:** the reference about design reviews had to be loaded before merging a change "that needs this review", and the one about short replies only when the meaning seems unclear.
- **Too narrow:** the page about delivery status had to be loaded before saying that something is merged, but not before recommending a merge.
- **A pointer that no longer matched:** another page quotes the first words of the rule about product and spec normalization. The rule begins with them again.
- **This record and the source register** counted the phrases of a check wrongly, described the proof wrongly, and named a script as part of the wrong skill.

A comparison of every changed line after that found one more: the rule about comparing something with a spec had lost requirements that are not a spec.

Gemini then attacked commit `49d90fb9`, which has these corrections, and had three findings, one P2 and two P3. All were right and were corrected. The reference about short replies now has to be loaded for every short reply. The table row about assessments names a project or codebase, so that a question about feasibility does not lead there. The third finding was about the wording of the source register.

Gemini read these corrections in commit `53172a50` and had no findings.

The commits were then combined on a newer `main`, `e3870075`, where seven other main pages had been rewritten and the source register had new rows. The page and the two checks stayed as they were. Gemini read the combination in commit `d78f2204`, looking for lost rows and for rules that contradict the other pages, and had no findings.
