# Checks of the page about service architecture

The page is the `SKILL.md` file of `software-architecture`, compared with commit `e2d6d407`. It had not changed on `main` up to `8b8f67b2`, on which this change is based. The YAML block with the description and trigger phrases is identical byte for byte.

## Rules

The page was compared with its old version rule by rule. A script compared the commands, file names, status names and links: none is missing and none is new. The order of the sections and the numbers of the steps are unchanged. The change is meant to be one of wording: short sentences instead of long chains of nouns, and the usual technical terms. Two small things are new: an English example next to a Chinese one, and a corrected sentence about the index, whose stacks are in columns and not in rows.

## Situations

These are answers of a model, not of people. Gemini got one page at a time and answered 16 situations about it, twice with the old page and twice with the new one. The answers led to the same decisions. This covers only the rules that the situations touch: the review below found others that had become narrower, and no answer had shown it. It also does not show that the new text is better.

A real Claude Code session also got the plugin from this branch, in a small test repository. The question was how to split ownership and events when two services write to the same table and a third team wants to consume events. The session loaded the new page without being told to, together with `product-rd-workflow`, and then the reference about events. It gave the table one writer, published the events through an outbox in the same transaction, set the order of the migration, and listed what to check, with security and failure tests. It gave its assumptions instead of asking for a confirmation, and it changed no files.

## Wording

Gemini also read each page without knowing whether it was old or new, and marked what a native speaker would not write or had to read twice: 59 and 44 places on the old page, 40 and 39 on the new one. Many of the marks that remain ask for an explanation of a term that engineers know, such as DAL or outbox. Marks that asked for another status name or another rule were not followed.

## Reviews

The answers, the session and the readings above came before the corrections from the reviews.

Gemini reviewed commit `e9cbfb50` and had eleven findings: three P2 and eight P3. All were right and were corrected. In ten of them the new sentence had become narrower than the old one:

- **When the page applies:** existing services, a request to refactor a whole service that also gives details, a small refactor that is not exactly one file or class, and a decision that only touches the area of another skill.
- **When more is required:** the full decision record for a new contract or for data ownership that is set for the first time; the decision for each stack also in the references; a request context that does not exist at all; markers for debt outside the code; and capabilities that exist only in part.
- **The index:** the references for extracting the rules again could no longer be found by that name.

The eleventh was about this record, which had not named the two small additions.

Gemini then attacked commit `36634552`, which has these corrections, and had six findings: three P2 and three P3. All were right and were corrected:

- **Too wide:** the correction for a missing request context made every read outside a request fail closed, also of values that do not matter for security. Go workers and services seemed to need debug endpoints, although a service without any is just as safe.
- **Too narrow:** safe debug exposure named only endpoints, and not, for example, stack traces in responses; the finality of async work had become the question whether it ends; and the ban on writes to shared tables applied only to the way in which data is read.
- **Ownership:** a contract whose ownership is centralized had become a contract with one owner.

The repository also keeps a list of 1,240 older obligations. For each one that is not retired, it quotes the sentence of a current page that carries it, and a check requires that the page still has this quote. One row quoted the sentence of this page about changing a rule that implementation must obey. It now quotes the beginning of the new sentence.

Gemini then read the corrections and had four findings, all P3 and all right. Two corrected sentences were still too narrow and named only debug information; they now use the old term, safe debug exposure. The ban on writes to shared tables had also hit the one service that owns a table. The fourth was about the paragraph above, which had described the list wrongly. No reviewer has read these four corrections.
