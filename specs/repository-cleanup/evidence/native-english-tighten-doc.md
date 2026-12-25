# Checks of the page about writing and polishing documents

The page is the `SKILL.md` file of `tighten-doc`, compared with commit `e2d6d407`. It had not changed on `main` up to `8b8f67b2`, on which this change is based. The YAML block with the description and trigger phrases is identical byte for byte.

## Rules

The page was compared with its old version rule by rule. A script compared the commands, file names, status names and links: none is missing. The order of the sections and the numbers of the lists are unchanged. The change is meant to be one of wording: usual words instead of literal translations, and full sentences instead of chains of nouns.

Rows of the source register cite 23 sentences of this page. All of them stand on the new page word for word, although some could be easier to read, because changing them would mean changing a shared check.

## Situations

These are answers of a model, not of people. Gemini got one page at a time and answered 22 situations about it, twice with the old page and twice with the new one. The answers led to the same decisions. This covers only the rules that the situations touch: the review below found others that had changed, and no answer had shown it. It also does not show that the new text is better.

A real Claude Code session also got the plugin from this branch, in a small test repository with a made-up weekly update. It was asked to tighten the update for a product manager who had not been involved. The session loaded the new page without being told to, and then both references that the page requires. The new text put the rollout and the export test that had not been run first, explained the metric, and dropped the filler and the sentence about the document itself. The session listed what it had left out and why, asked about five facts that the notes did not give instead of guessing, and did not change the file.

## Wording

Gemini also read each page without knowing whether it was old or new, and marked what a native speaker would not write or had to read twice: 83 and 69 places on the old page, 57 and 57 on the new one. Many of the marks that remain are about sentences that the register cites, or ask for an explanation of a term that writers and engineers know. Marks that asked for another status name or another rule were not followed.

## Reviews

The answers, the session and the readings above came before the corrections from the reviews.

Gemini reviewed commit `cf52c222` and had sixteen findings: three P1, twelve P2 and one P3. All were right. Two were about claims in this record and in the source register that the other fourteen had made untrue; those claims hold for the corrected page. The fourteen on the page were corrected:

- **Fixed terms of another skill:** what `product-rd-workflow` hands back with a specification, an authority statement and enumeration evidence, had been explained wrongly.
- **Lost limits:** a request to fix only typos no longer limited the last reading; and an external baseline seemed to need an internal gate even where there is none.
- **Too narrow:** comments in parentheses only after a heading; brackets only when nested; findings of a second model, and answers about single sentences, only by the rules of the main page and not of its references; reading back only what was published; checking facts only in text that the same agent wrote; earlier versions only when they are files; the final pass only after several rounds, and not after two; what a reader has to do reduced to a next step; and creative writing reduced to literary effects.
- **Too wide:** summaries named as the first place to look for repetition, where sections that collect from others were meant.

Gemini then attacked commit `50582d13`, which has these corrections, and had nine findings: one P1, six P2 and two P3. All were right and were corrected, most of them with the words of the old page:

- **An exemption became wider:** rounds of trivial edits may skip the final pass only if they are exempt, and not whenever the edits are small.
- **A test became weaker:** a reader must be able to resolve what a sentence refers to, and not only to understand the sentence.
- **Too narrow:** numbers only when internal; new names only since the last message, and not since the start of the round; slashes only in long lists; slogans only as the last line; the order of a text free only for a story or an argument; and references only from other files.
- **A new condition:** the charter had to be agreed, where it only has to be fixed.

Gemini then read these corrections in commit `4110563d` and found nothing more.
