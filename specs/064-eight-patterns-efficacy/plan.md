# 064: Make the eight test patterns change how agents write tests

`testing-strategy/references/test-code-authoring-patterns.md` describes eight patterns: §1 AAA/GWT, §2 naming, §3 smells, §4 Object Mother/Builder, §5 behavior versus state, §6 coverage, §7 isolation, and §8 parameterized or table-driven tests. The goal is that agents apply them when they write tests, not that the page merely exists.

## 0. What was wrong

How a pattern was reached decided whether it worked:

1. A pattern turned into a step that the agent walks through (the mutation walk) had the strongest evidence.
2. A pattern with a pointer inside a core rule (§3, §5, §6, §10) came next.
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
| North 2006, Pryce 2007, Osherove 2013, Freeman and Pryce 2009, Go wiki | Not checked | Bibliography entries, low risk, recorded as not-run |

## 1. Scope and limits

- In scope: `testing-strategy` (`SKILL.md`, `test-code-authoring-patterns.md` and the attribution line in `scenario-testing.md`) and advisory fixtures in `eval/behavior-fixtures.jsonl`.
- `SKILL.md` was already over the size limit, so its net change in bytes had to be ≤0.
- Out of scope, deferred to slice 2: pointers in the six stack skills, and moving smells into linters.

Done meant: baseline data exists before any text changes; review and challenge have converged; no private name leaks; the register row is added once with `RED-baseline` and a firing path; each corrected attribution cites its original source; and every deferred item has a condition for starting it.

## 2. What was done

### Batch 0: measure the baseline first

Three advisory fixtures were added:

- **F28**, review: test code with three nameable smells (conditional logic, assertions for several scenarios piled together, a hidden dependency on an external file). It passes when the answer names ≥2 smell classes and says how to rewrite the code.
- **F29**, implementation: write tests that need the same complex object again and again. It passes when a central factory or builder replaces the copies and test names describe behavior instead of the method.
- **F30**, implementation: one piece of logic with four sets of input. It passes with a parameterized or table-driven test instead of four copied functions.

The examples come from neutral domains (library loans, a weather cache, shipping fees). One domain was refused because it resembled the repository's own test material. The graders look only at mechanical features of the output; judging meaning stays advisory.

Each fixture ran 10 rounds on haiku through headless `claude -p`. A baseline of ≥8/10 means agents already do this, so less is invested in that pattern. A baseline of ≤5/10 makes it worth the effort and serves as its `RED-baseline`.

**Departure from the plan.** The plan called for a temporary HOME to keep global instructions out. That would have broken the CLI's login, so the runs used the method of round 023: the skill text as the prompt, a neutral temporary directory and `--tools ""`. Contamination was checked afterwards by searching the first 400 characters of every answer (0 hits). Both arms ran in the same environment, so the comparison holds, but the absolute scores may be affected. The limits are in `evidence/AGENTS.md`.

### Batch A: correct the attributions

The errors in the table above were corrected in `scenario-testing.md` (the test pyramid) and in `test-code-authoring-patterns.md`: the smells in §3, and the year of Marick's paper in the list of sources and in §6. Each names its original source.

### Batch C: put the pointer where it is needed

- Workflow step 4 (data and dependency policy): when fixtures repeat or are complex, use the quick decision table in `test-code-authoring-patterns.md` to choose §4 or §7.
- Workflow step 5 (assertions and evidence): choose the structure and names of assertions from the same table (§1, §2, §5, §8).

The pointers led to the table, ten rows by symptom, and not to the whole page. The entry has been shortened since and no longer has them in these steps. The bytes were to come from two nearly identical sentences in step 1 and, if needed, from the list under Reference Loading. Patterns that agents already applied got no pointer.

### Batch D: a self-check after writing tests

Five questions stand next to the decision table, each marked with its section: does the test assert a result and not only a call; does the name describe behavior; is the body free of if and loops; is repeated construction in a factory or builder; is the same logic with several inputs parameterized? In `SKILL.md` this was half a sentence in the step 5 pointer; it is now part of the entry's Quick Path.

### Batch E: measure again

The same protocol, 10 rounds per fixture, was used for the fixtures at ≤5/10. Rules from round 023 apply: do not keep a better-looking old score, and record it when providers disagree. The results and their limits are in [`evidence/AGENTS.md`](evidence/AGENTS.md): T2 (object construction) went from 1/10 to 9/10 and T3 (parameterized tests) from 1/10 to 4/10, while T1 (smells), which was not targeted, stayed at 9/10.

### Deferred to slice 2

Both items were to start only if Batch E showed a positive difference. It did, and both landed in PR #71 (f71a701e).

- A pointer to the decision table in all six stack skills, in one change, with an updated or unchanged verdict for each.
- Smells that a linter can detect (conditional logic, sleep, tests without assertions), after checking what each stack's linter already does.

## 3. Gates and risks

- The change goes beyond wording in a shared skill, so it needs an independent review and an adversarial challenge, with a fresh full challenge on the exact final candidate.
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
