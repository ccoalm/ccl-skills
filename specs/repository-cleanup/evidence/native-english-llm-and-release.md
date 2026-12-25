# Checks of the pages about LLM features and safe rollouts

The pages are the `SKILL.md` files of `llm-inference-integration` and `platform-release-engineering`, compared with commit `e2d6d407`. They had not changed on `main` up to `8b8f67b2`, on which this change is based. The YAML blocks with the descriptions and trigger phrases are identical byte for byte.

## Rules

Each page was compared with its old version rule by rule. A script compared the commands, file names, status names and links. The LLM page has the same ones. The release page lost three code spans that were only notation for a commit and a version, and a pointer to `product-rd-workflow` that said that skill refers back to this page.

Both pages stated many rules twice, and most pairs are now one rule:

- The LLM page described each reference about agent runtimes in a long list and listed it again in a workflow step. Now one table says which reference to read for which concern.
- The release page gave thirteen numbered rules and then repeated most of them as phases. Now the workflow points to the rules. Their numbers are unchanged, because references use them.

The repository also keeps a list of 1,240 older obligations. For each one that is not retired, it quotes the text of a current page that carries it, and a check requires that the page still has this quote. Four rows quoted sentences of the LLM page: when to load the delivery contract (three rows), and that generated content shows its review state and where it comes from (one row). They now quote the new text. The check found this after the reviews of this branch. The review of the combined branches read the four rows and found that the last one quoted only the first of the two new sentences, so the second could have been deleted without a failure. It now quotes both.

## Situations

These are answers of a model, not of people. Gemini got one page at a time and answered 16 situations about each, twice with the old page and twice with the new one. The answers led to the same decisions. This covers only the rules that the situations touch: the review below found others that had become weaker, and no answer had shown it. It also does not show that the new text is better.

A real Claude Code session also got the plugin from this branch, in a small test repository. The question was what has to be true before a cheaper fallback model for contract advice is turned on, and before it goes from 1% to 100%. The session loaded both new pages without being told to, together with `feature-risk-router`. It asked for approval of the data that leaves, a frozen test set with pass marks written before the run, refusal instead of silent truncation, a switch to turn the fallback off, and evidence at each step of the rollout instead of elapsed time. It wrote no code.

## Wording

Gemini also read each page without knowing whether it was old or new, and marked what a native speaker would not write or had to read twice.

| Page | Old page | New page |
| --- | --- | --- |
| `llm-inference-integration` | 53 and 46 places | 32 and 26 places |
| `platform-release-engineering` | 46 and 40 places | 23 and 24 places |

Many of the marks that remain ask for a synonym, or for an explanation of a term that engineers know. Marks that asked for another status name or another rule were not followed.

## Reviews

Gemini reviewed commit `9712b458` and had 17 findings: five P1, ten P2 and two P3. Sixteen were right and were corrected. In most of them the new sentence was easier to read but weaker or narrower than the old one:

- **LLM page:** cached tokens counted instead of tokens read from the cache; a cause to be found before a gate may act, instead of a comparison with a control group; the exception for a provider that does not expose a generation, which had come to cover self-hosted models; error classes checked once instead of locked by tests; a trace only of a resume after a failure; topics missing in the table of references; and an instruction to read a reference turned into a description of it, in two places.
- **Release page:** approval that no longer had to come from a person; an init container or a sidecar as the only way to inject secrets; the evidence for stuck jobs mixed with the one for orphaned jobs; the Go page named for every language; the search for internal names moved out of the final check; and instructions to load a reference turned into descriptions, with an unclear split with `testing-strategy`.
- **This record:** it claimed more for the situations than they can show.

One finding was declined. It said that the two new rows in the source register should not name an old rule as the place where they take effect. The check for that field asks for a rule that stands on a line which the change adds, and both do. The rows do not claim that this rule is new.

Gemini then attacked commit `84b9a99f`, which has these corrections, and had six findings: four P2 and two P3. All were right and were corrected:

- **LLM page:** a pause of the rollout "at once", which contradicts the hysteresis in the same sentence; topics missing in the table of references, about turns of an agent and about approval of commands; the check of the whole chain, which had come to hold only for the eight parts that it names; and a rule about replayed messages that read like a description.
- **Release page:** the condition for reading the reference about CLI installers, which had come to cover only packed files.

Gemini then reviewed only the corrections made after the attack, against `84b9a99f`, and had four findings: one P1 and three P2. All were right. One correction had dropped the comparison with a control group that the first review had restored. The check of the whole chain still named eight parts as if there were no others. The table of references tied "the one place that resolves the policy" to commands instead of to the sandbox. So this record had claimed too much. The page now has all three, and the changed sentences were compared with the old page and with the references that they name.

The readings in the table above were made before the reviews.
