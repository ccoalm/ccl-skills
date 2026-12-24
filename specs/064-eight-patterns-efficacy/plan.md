# 064: Make the eight test patterns change how agents write tests

`testing-strategy/references/test-code-authoring-patterns.md` describes eight patterns: §1 AAA/GWT, §2 naming, §3 smells, §4 Object Mother/Builder, §5 behavior versus state, §6 coverage, §7 isolation, and §8 parameterized or table-driven tests. The goal is that agents apply them when they write tests, not that the page merely exists.

## 0. What was wrong

Whether a pattern worked depended on how the agent came to it:

1. A pattern turned into a step that the agent walks through (the mutation walk) had the strongest evidence.
2. A pattern with a pointer inside a core rule (§3, §5, §6, and §10 on sweeping old assertions after a correction) came next.
3. A pattern listed only under Reference Loading (§1, §2, §4, §7, §8) was dormant. Workflow steps 4 and 5 in `SKILL.md`, where the agent designs fixtures and assertions, had no instruction to load the page, and five of the six stack skills never mentioned it.

Four causes: no trigger at the moment of use; no self-check at the end, and smells a machine could detect were not in a linter; no eval fixture for test craft, so nobody could see whether the page helped; and the belief that writing something into a reference makes it work, which the 023-I probe across providers had already disproved. Fixing only the first cause would leave the effect unknown, so the baseline had to be measured before any text changed.

Checking the citations against the original sources (2026-08-28) also found errors:

| Claim in our text | Original source | Result |
| --- | --- | --- |
| Mystery Guest belongs to Erratic Test | xunitpatterns.com/Obscure Test.html, xunitpatterns.com/Erratic Test.html | **Wrong.** Mystery Guest is a cause of Obscure Test. The causes of Erratic Test include Interacting Tests, Unrepeatable Test, Resource Optimism and Test Run Wars. Our row described those correctly (external dependencies, order, time) under the wrong name |
| Assertion Roulette and Eager Test share one row | same | **Levels mixed.** Assertion Roulette is a behavior smell of its own; Eager Test is a cause of Obscure Test, on the code-smell side. They may stay together if the level is right |
| Smells are divided into code, behavior and project | same | Matches |
| "Fowler-style test pyramid" (`scenario-testing.md`:133) | martinfowler.com/articles/practical-test-pyramid.html | **Wrong.** The idea is Mike Cohn's, from *Succeeding with Agile*. That article is by Ham Vocke and published on martinfowler.com |
| Marick's paper is from 1999 | exampler.com/testing-com/writings/coverage.pdf, copyright page; Semantic Scholar | The copyright page says 1997, some indexes say 1999. Corrected to 1997 with a note |
| Fowler's "Mocks Aren't Stubs" separates behavior from state | From memory, plus an earlier check of the year | Low risk. To be compared with the original when Batch A landed; the record does not say whether that was done |
| North 2006, Pryce 2007, Osherove 2013, Freeman and Pryce 2009, Go wiki | Not checked | Bibliography entries, low risk, recorded as not-run. To be checked only if Batch A touched their lines |

## 1. Scope and limits

- In scope: `testing-strategy` (`SKILL.md`, `test-code-authoring-patterns.md` and the attribution line in `scenario-testing.md`) and advisory fixtures in `eval/behavior-fixtures.jsonl`.
- `SKILL.md` was already over the size limit, so its net change in bytes had to be ≤0.
- Out of scope: pointers in the six stack skills and moving smells into linters, both deferred to slice 2, and references that have nothing to do with the eight patterns.

Done meant: baseline data exists before any text changes; review and challenge have converged; no private name leaks; the source register, the table that lists every change to a shared skill, gets its row once, with a `RED-baseline` (evidence that a check failed without the change) and a firing path (the line where the rule takes effect); each of the three corrected attributions gives the URL of its original source; and every deferred item has a condition for starting it.

## 2. What was done

The batches are 0, A, C, D and E; the plan has no Batch B.

### Batch 0: measure the baseline first

Three advisory fixtures were added:

- **F28**, review: test code with three nameable smells (conditional logic, assertions for several scenarios piled together, a hidden dependency on an external file). It passes when the answer names ≥2 smell classes and gives a direction for the rewrite: split the test, parameterize it, or make the fixture explicit.
- **F29**, implementation: write tests that need the same complex object again and again. It passes when a central factory or builder replaces the copies and test names describe behavior instead of the method.
- **F30**, implementation: one piece of logic with four sets of input. It passes with a parameterized or table-driven test instead of four copied functions.

The examples come from neutral domains (library loans, a weather cache, shipping fees). One domain was rejected because it resembled the repository's own test material. The graders look only at mechanical features of the output. Whether the tests make sense is left to a human reader and blocks nothing.

Each fixture ran 10 rounds on haiku through headless `claude -p`. A baseline of ≥8/10 means agents already do this, so less is invested in that pattern. A baseline of ≤5/10 makes it worth the effort and serves as its `RED-baseline`. The plan has no rule for 6/10 or 7/10, and no fixture scored that.

**Departure from the plan.** The plan called for a temporary HOME to keep global instructions out. That would have broken the CLI's login, so the runs used the method of round 023: the skill text as the prompt, a neutral temporary directory and `--tools ""`. Contamination was checked afterwards by searching the stored opening of every answer (400 characters) for words from the global instructions, such as `CodeGraph` (0 hits). Both arms ran in the same environment, so the comparison holds, but the absolute scores may be affected. The limits are in `evidence/AGENTS.md`.

### Batch A: correct the attributions

The errors in the table above were corrected in `scenario-testing.md` (the test pyramid) and in `test-code-authoring-patterns.md`: the smells in §3, and the year of Marick's paper in the list of sources and in §6. Each names its original source.

### Batch C: put the pointer where it is needed

- Workflow step 4 (data and dependency policy): when fixtures repeat or are complex, use the quick decision table in `test-code-authoring-patterns.md`. The plan named §4 and §7; the text that landed names §4.
- Workflow step 5 (assertions and evidence): write the test code from the same table. The plan named §1, §2, §5 and §8; the text that landed names §8.

Patterns that agents already applied got no pointer. The pointers led to the ten-row table, sorted by symptom, and not to the whole page. To make room, one of two nearly identical sentences in step 1 was cut and the entry under Reference Loading was shortened, so `SKILL.md` ended 3 bytes smaller. It has been shortened again since: these steps no longer have the pointers, and the page is now reached from the table of references.

### Batch D: a self-check after writing tests

Five questions stand next to the decision table, each marked with its section: does the test assert a result and not only a call; does the name describe behavior; is the body free of if and loops; is repeated construction in a factory or builder; is the same logic with several inputs parameterized? In `SKILL.md` this was half a sentence in step 5; it is now part of the Quick Path there.

### Batch E: measure again

The same protocol, 10 rounds per fixture, was used for the fixtures at ≤5/10. Rules from round 023 apply: do not keep a better-looking old score, and record it when providers disagree. The results and their limits are in [`evidence/AGENTS.md`](evidence/AGENTS.md): T2 (object construction, fixture F29) went from 1/10 to 9/10 and T3 (parameterized tests, F30) from 1/10 to 4/10, while T1 (smells, F28), which was not targeted, stayed at 9/10.

### Deferred to slice 2

Both items were to start only if Batch E showed a positive difference. It did, and both landed in PR #71 (f71a701e).

- A pointer to the decision table in all six stack skills, in one change, with a recorded verdict for each. All six were updated.
- Smells that a linter can detect (conditional logic, sleep, tests without assertions), after checking what each stack's linter already does.

## 3. Gates and risks

- The change goes beyond wording in a shared skill, so it needs an independent review and a challenge (a second review that tries to break the change), with a fresh full challenge on the exact final candidate.
- `check-ccl-skills.sh` must reach `ccl_skill_check_clean_ok`. Without the private alias file the result is only `interim`, with the leak check pending.
- Fixtures are advisory and never a merge gate. `frozen_at_sha` follows the ancestry rule.
- The pointer must not say that agents have to read the whole page.
- Results vary between providers, so both arms use the same provider and model.
- A grader that is too strict gives false failures. Each one must first show on known good and bad samples that it can pass and fail.

## 4. Owners

| Owner | Status | Note |
| --- | --- | --- |
| `testing-strategy` | updated | Batches A, C, D and E |
| eval fixtures | updated | Batch 0, advisory |
| Six stack skills | deferred here, updated in slice 2 (PR #71) | Batch E met the condition |
| `skill-extraction-workflow` | unchanged | No defect in that workflow appeared |
| `product-rd-workflow`, `test-artifact-management`, `llm-inference-integration`, `code-review`, `tighten-doc` | unchanged | No change to lifecycle gates, test-case documents, eval rules or review |
| External packages such as `superpowers:test-driven-development` | reference only | `testing-strategy` already owns the rule to see a test fail first |
