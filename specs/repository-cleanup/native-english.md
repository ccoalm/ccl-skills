# Rewriting the handbooks and skills in native English

Status: the style of the two samples is approved, and [their checks](evidence/native-english-samples.md) are complete. The other handbooks come next, then the skills and the references.

## Charter

| Field | Answer |
| --- | --- |
| Purpose | Handbooks and skills are correct English but still follow Chinese sentence patterns. A native reader has to decode them, and an agent can misread a label that nobody defined |
| Scope | First `docs/testing-handbook.md` and `skills/requirement-scope/SKILL.md`. Then the other handbooks, the `SKILL.md` files and the references, in groups small enough to review. The multi-agent delegation handbook and skill wait until the open change to them is merged |
| Depth | Wording and order only, with no new source and no new rule. Because agents follow the text of a skill, each changed skill is also checked for changed behavior |
| Result classification | Correction: the earlier rewrite kept the meaning but not a natural way of saying it |
| Matching analysis | The earlier rewrites started from the existing sentences, and the reviews compared the page with the old text. A reader who saw both could not tell that the new page was hard to read on its own |
| Failure mode | A smoother page that drops a condition, softens a *must* or loses a trigger phrase |
| Lifecycle impact | Every stage where someone reads a handbook or an agent loads a skill. No stage gains or loses a rule |
| Evidence plan | The current pages, the scripts that match strings in them, the pages that link to them, and the evaluation cases for the skill. No outside source is needed, because no rule changes. Produced artifacts: the rewritten pages and the comparison results |
| Completion standard | Every rule of the old page is found in the new one; the checks that match strings pass; a reader who sees only the new page can say what to do; agents follow the rules at least as well as before |

## Method

1. Read a section, decide what the reader must know or do, and write it fresh.
2. List the rules before and after, and compare the lists.
3. Keep trigger phrases, field names, strings that a script matches, and headings that other pages link to.
4. Give only the new page to a reader who has not seen the old one. Ask which sentences sound translated or unclear, and what they would do in a given situation. Fix what comes back.
5. For a skill, run the same tasks with the old and the new text and compare.
