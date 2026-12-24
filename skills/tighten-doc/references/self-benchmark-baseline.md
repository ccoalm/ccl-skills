# A baseline for judging your own draft: measuring the same genre

This page expands the "judging your own draft" half of the external-baseline rule in `SKILL.md`. The trigger and the hard criteria are in that rule; only the details of how to do it are here. If the two conflict, `SKILL.md` wins.

## When to build it

- **For a long document or a series, build it before the first draft.** Measuring only after you were corrected on a finished text is a **form of rework** that has been observed: the measuring gets done, but the cost has already been paid.
- For words that help people find something (`description`, `keywords`, tags / topics, title words on search surfaces, product positioning nouns), also build it **before you write**. Choosing the word is itself the judgment; measuring afterwards can only overturn a word that is already out.

## The sampling frame: freeze it before you look at your own numbers

- Sample by a **sampling frame and inclusion rules declared in advance**, and freeze them **before you measure the draft under review**. In the reverse order you see your own numbers first and then pick the reference that flatters you.
- Record the **sample size, how things were counted, and the limitations**.
- **Never pick samples that favor you to fill the quota.** "Several documents" is not a sufficient bar in itself.
- **Count Chinese and English samples separately**: merging two sets whose genres are not comparable means nothing.
- **Place** the draft under review in the distribution.
- If you find no reliable public samples, the genre is not comparable, or you decide not to measure because of cost or rate limits, honestly record "not benchmarked + reason" **before** you use the word or make the judgment. The cost of collecting is not an exemption; it only lowers the grade of the conclusion.
- **Trace every popular typography threshold to its first-hand source before you use it; if you cannot, do not use it** (numbers like "at most N bold phrases per screen" mostly circulate as second-hand retellings).

## What a position in the distribution allows you to say

- It allows a **description** ("above / below the distribution of the chosen samples"), **not a verdict**.
- "Suitable" also needs a judgment on **the reader's task and usability**. "Better than others of its kind" **can never be derived from coarse density metrics**.
- Without a baseline, all you may report for that property is "not benchmarked" (the rule for judging yourself without a baseline is in the `SKILL.md` rule and is not repeated here).
- Least of all does an average density show that the draft is well written. Overall quality is still judged on separate axes: the purpose of the document, the reader's task, checked facts and this rubric. **A distribution of presentation does not vouch for correct content.**

## Words for discoverability: what the corpus is, and how to read it

- **The corpus** is how similar products use words on **the same search surface**: the `keywords`, tags and title words of similar results in a registry or repository search.
- **A frequent word is not necessarily the one to choose**: it may be too broad to set your draft apart.
- **Zero occurrences only prove that the chosen samples did not use the word.** That is how **publishers use words**, not a search log of readers. To claim "readers do not search for this" you need evidence from the search side (search volume, query logs, download attribution). By the rule in `SKILL.md` that a claim is only as strong as its evidence, do not write the two in the same tone.
- "I think this word is more accurate" does not even have a sample and is no reason to choose a word. Record an invented word that has not been measured as "not benchmarked".

## Two limits

- **Do not search externally for a name or positioning word that is unreleased or not public.** The query itself sends out non-public information; treat it under the artifact-egress gate of `product-rd-workflow`. Measure how often words occur for similar products that are **already public** instead.
- **The `description` in a skill's frontmatter is outside this rule.** It is a routing surface for agents and belongs to the description-authoring reference of `skill-extraction-workflow` (a 4-part structure, an 80% precision bar, phrases people really say), which requires no corpus measurement. The `description` of a package or repository is the kind of discoverability word meant here.

## How to present external baselines next to internal acceptance gates

- When you cite an external benchmark, an industry threshold or a standard's default (an evaluation target, a performance budget, a reference SLO and so on), give it a column, row or label of its own with a named link to the source. Do not merge it with this system's own acceptance gate or threshold into one number.
- **When this system has its own acceptance gate**, state explicitly that the system's gate decides and the external value is only a reference. (The anti-pattern: using an external baseline directly as the acceptance standard, so that readers take the external number for the launch gate.) **If the document is itself a standard or an evaluation report, or there is no internal gate**, state the source, scope and authority clearly; do not invent an internal gate.
- If you have not measured, record "not benchmarked + reason" **before** using the value. **Cost or rate limits are not an exemption; they only lower the grade of the conclusion.** **Do not search externally for a name or positioning word that is unreleased or not public** (a query sends it out; treat it under the artifact-egress gate of `product-rd-workflow`). **A position in a distribution is only a description, not a verdict**, and your own taste is not a distribution.
