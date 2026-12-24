# Writing standard for batch 3

Every text in this batch is written for an English-speaking engineer, or for an agent that has to act on it. The Chinese version supplies the facts and rules. It does not supply the sentences.

## How to rewrite a page

1. Read the whole page. List its rules: every must and never, condition, exception, threshold, owner and reason.
2. Put the list in the order a reader needs: what to do, when it applies, how to do it, why.
3. Close the Chinese and write the page from the list. Look up the term the field uses in English; do not coin one.
4. Open the Chinese again and check the list off, rule by rule. Then have someone who did not write the page do the same check.
5. Read only the English. Rewrite any sentence you would not say to a colleague.

Step 3 is what makes the text native. Step 4 is what keeps it correct.

## Rules

| Rule | Instead of | Write | Source |
| --- | --- | --- | --- |
| Make the actor the subject and the action the verb | "Perform verification of the results" | "Check the results" | Williams; Pinkham |
| Drop nouns that only name a category | "the review work", "the cleanup process" | "review", "cleanup" | Pinkham; Espressif |
| Start from what the reader knows and end on the point | "Data loss is what an unlocked migration causes" | "Running a migration without a lock can lose data" | Gopen and Swan |
| Put one idea in a sentence. Turn a chain of clauses into sentences or a list | Five clauses joined by commas, dashes or semicolons | One lead sentence, then parallel items | Google |
| Give an instruction as a command, with its condition first | "It is required that X be done in the case of Y" | "If Y, do X" | Google; Microsoft |
| Keep *must* and *never* for real limits, and give the reason | *Must* in every line | *Must* where breaking the rule causes harm | RFC 2119 |
| Use one term for one thing | "gate", "guard", "check" and "lock" for one hook | The glossary below | Anthropic |
| Leave out what the reader already knows | A definition of unit testing | The rule itself | Anthropic |

Signs that a sentence is still Chinese: a slogan with two balanced halves, a label such as "red line" or "iron rule", a list of near-synonyms joined by slashes, "not X but Y" when nobody claimed X, a dash where a full stop belongs, and a heading that is a sentence fragment with its topic first.

## What stays

- **Strength.** *Must* does not become *should*, and an exception does not become an example. Testing requirements are not softened, shortened or moved.
- **Chinese that does work:** trigger phrases, patterns that recognize Chinese input with their test inputs, and examples for a rule about writing Chinese.
- **Exact strings:** commands, flags, paths, field names, status values, and phrases a script or test matches. If one of those is Chinese and has to change, the script, its tests and every citation change in the same commit.
- **The reply language.** An agent still answers in the user's language.

## Glossary

| Chinese | English |
| --- | --- |
| 闸, 门禁 | gate (a required check); guard (a hook that refuses a command) |
| 落地 | land (a change); put into effect (a decision) |
| 沉淀, 提炼 | extract (a lesson into a skill) |
| 收尾 | cleanup (of a worktree); closeout (of a task) |
| 一手证据 | first-hand evidence |
| 判据 | test, criterion |
| 红线, 硬规则 | hard rule |
| 主检出 | main checkout |
| 挂技能 | load a skill |
| 评审, 对抗评审 | review, adversarial challenge |
| 切片 | slice |
| 台账 | register |
| 兜底 | fallback, backstop |
| 走查 | walkthrough |
| 口径 | definition, how it is counted |
| 合并执行协议 | Merge protocol |
| 安全 4 问 | Security four questions |
| 请求者即唯一负责人 | The requester is the only accountable person |

## Sources

Read on 2026-12-23:

- George Gopen and Judith Swan, [The Science of Scientific Writing](https://www.cs.tufts.edu/~nr/cs257/archive/george-gopen/sci.html), 1990: where readers look for context and for emphasis.
- Google, Technical Writing One: [clear sentences](https://developers.google.com/tech-writing/one/clear-sentences), [short sentences](https://developers.google.com/tech-writing/one/short-sentences), [lists and tables](https://developers.google.com/tech-writing/one/lists-and-tables).
- Microsoft, [Top 10 tips for style and voice](https://learn.microsoft.com/en-us/style-guide/top-10-tips-style-voice).
- Espressif, [Avoid Common Chinglish](https://docs.espressif.com/projects/esp-twg/en/latest/avoid-common-chinglish.html): a hardware company's own list of what goes wrong in engineering documents written by Chinese speakers.
- Anthropic, [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices).
- [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119.txt), section 6: use imperatives sparingly.

Known through secondary summaries only, not read in full: Joseph Williams, *Style: Lessons in Clarity and Grace* ([teaching handout](https://yale-nus.edu.sg/academics/wp-content/uploads/sites/8/2021/12/Grammar-Style-Actions-Characters.pdf)), and Joan Pinkham, *The Translator's Guide to Chinglish* ([summary](https://www.ccjk.com/?p=24951)).
