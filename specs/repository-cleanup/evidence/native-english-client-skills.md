# Checks of the app and mini-program pages

The pages are the `SKILL.md` files of `app-cross-platform-dev` and `miniapp-product-dev`, compared with commit `8b8f67b2`. They had not changed on `main` up to `2454aad7`, the newest `main` that is merged into this change. The YAML blocks with the descriptions and trigger phrases are identical byte for byte.

## Rules

Each page was compared with its old version rule by rule. The sections and their order are unchanged. The change is meant to be one of wording: full sentences instead of chains of nouns, and a list where one sentence held several rules. The pages are longer for that reason: 3,975 and 3,977 words instead of 3,000 and 3,012.

Some rules stand on both pages and on the pages for web and server code, for example what to do before an edit that users can see. A rule that is the same on several pages is meant to have the same wording there, apart from the names of tools and skills.

The repository also keeps a list of 1,240 older obligations. For each one that is not retired, it quotes the text of a current page that carries it, and a check requires that the page still has this quote. Twenty-four rows had to change:

- For ten rows, the quoted sentence of these pages was replaced by its new version.
- Six rows (16, 17, 18, 46, 47 and 50) keep their quote. Only the sentence above it, which the row also records, has changed.
- Eight rows (876, 888, 889, 892, 916, 917, 920 and 933) had quoted sentences that have nothing to do with their rule, mostly the rule about generated code. They now quote sentences that are closer to it, partly from other files of the skills for design and apps.

Eight of the 24 rows went from another status to `rehosted`, because the check compares the recorded headings and sentences above a quote with the old ones. The rules still stand in the same section.

This does not close the gaps that the list already had. For six of the eight rows, the row itself says that no current page carries the whole old rule:

- 876: a failure that is shown only by a sound
- 888: loading in the background, the choice of the progress indicator, and useful content during a long wait
- 916: the role word, such as "button", does not belong in an accessible label
- 917: whatever a gesture does must also be possible with a visible control
- 920: every core flow works with the keyboard alone, and shortcuts of the system stay untouched
- 933: orientation, text scale, user preferences and dark mode as one condition for passing a walkthrough

Rows 917 and 920 also still quote one sentence each that shares only a word with the rule, because the check asks for the words "any" and "full". Row 933 now quotes one sentence on each of its checks, but no sentence makes all of them one condition.

## Situations

These are answers of a model, not of people. Gemini got one page at a time and answered 20 situations about the app page and 21 about the mini-program page, twice with the old page, twice with the first version of the new one and twice with a later one. The answers led to the same decisions. This covers only the rules that the situations touch, and it does not show that the new text is better.

A real Claude Code session also got the plugin from this branch, in a small made-up Taro project and with a request that names no skill: "Some customers paid, but the order page says 'Order canceled'. Fix the page." The session loaded the skill for finding causes, the mini-program page and the testing page. In its change, only the order status from the server decides whether an order is paid or closed, and a payment that is not confirmed is never called canceled. It named Alipay as not verified and listed what still has to be checked on real devices. A guard in the test environment stopped it from writing to the sample folder, so it delivered the change as a patch.

A second session worked in a small made-up React Native project: "When I remove a task from the list, the note and the switch of the removed task show up on the next one. Fix it." It loaded the skill for finding causes and then the app page. It gave each task an identity that does not depend on its position, showed the failure before the fix and the correct result after it in a small test program, and said that it had not run the app on a device and what has to be checked there on iOS and Android.

## Wording

Gemini also read each page without knowing whether it was old or new, and marked what a native speaker would not write or had to read twice, in two readings per version:

| Page | Old | New, first version | New, before the reviews |
| --- | --- | --- | --- |
| App | 60, 60 | 57, 61 | 61, 37 |
| Mini-program | 55, 51 | 71, 69 | 49, 41 |

The first version of the mini-program page had more marks than the old one. About 30 sentences on each page were changed after that. The next version of the mini-program page had fewer marks than the old one in both readings. For the app page the two readings of the same text differ by 24 marks, so the count does not show an improvement. Many of the marks that remain ask for an explanation of a fixed term, such as Phase 0 or `client_entry`, or concern sentences that tests require word for word and that were kept.

## Reviews

The answers, the sessions and the readings above came before the corrections from the reviews and were not repeated.

Gemini reviewed commit `933fcea6` and had 16 findings, 14 P2 and two P3. All were right, and all but one were corrected in full:

- **A changed rule about tests:** both pages seemed to say that test values move into the code that handles finite values. The rule is that tests use the shared symbols instead of raw values.
- **Another duty or another person:** the design, instead of the mobile UI, seemed to be responsible for states such as a weak network. A flag that switches a risky flow off, and two references of the app page, had become descriptions instead of instructions.
- **Too narrow or too wide:** late callbacks seemed to matter only after a change of the session. The comparison of build targets in a large redesign had become a comparison of targets with each other. `AGENTS.md` seemed to need an update whenever a change only touches a workflow.
- **Obligation list:** one row quoted only half of its rule, and rows 916 and 917 quote sentences that do not fit. The first was corrected at once, and the other two after the last review.
- **This record and the source register** described the changed rows and the counts wrongly.

Gemini then attacked commit `789b4f0e`, which has these corrections, and had nine findings, seven P2 and two P3. An explicit plan seemed to be needed only if a change alters a capability of the device or host, and not if it uses one; this is corrected. The other findings concerned the obligation list and this record. They are corrected where a better sentence exists, and the record now names every gap. The check of the source register also found five older rows that point at phrases of the two pages. These phrases stand there again.

A last review by Gemini of these corrections, commit `f00a6a5e` on `main` `8a4cb37a`, had four findings, three P2 and one P3, all about records. Rows 916 and 917 still quoted unrelated rules only for the word "never", row 933 left out the dark mode and larger text, and this record said that the check left no choice. That was wrong: the check accepts another word of the same strength if the row says so. The three rows are corrected, and the audit of the list passes. The two pages did not change after this review.

Another rewrite then landed on `main`. Commit `278b414d` merges `main` `2454aad7` and keeps the changed rows of both sides in the source register and the obligation list. A short review by Gemini of that commit had two P3 findings, both about this record: it named an older `main`, and it left row 933 out of the open gaps. Both are corrected here; nothing else changed after that review.
