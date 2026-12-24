# Paired behavior evaluation of F41–F44: summary

Run on 2026-11-13. The previous round froze F41–F44 but did not run them (`../validation.md`, first section). This round ran the frozen tasks with the frozen rubrics and changed neither.

## Conclusion

- **The skill improved the advice in all four tasks.** A blinded judge scored each answer item by item against the rubric (met 1, partial 0.5, missed 0, averaged per answer), with 10 valid answers per task and arm:

  | Task | Before | After | Difference | Permutation test p |
  |---|---|---|---|---|
  | F41 publishing a library with dual-format declarations | 0.68 | 0.87 | +0.19 | 0.002 |
  | F42 migration to strict | 0.77 | 0.91 | +0.14 | <0.001 |
  | F43 boundary for outside input | 0.90 | 0.99 | +0.09 | <0.001 |
  | F44 monorepo project references and compiler upgrade | 0.78 | 0.93 | +0.15 | <0.001 |

  The evaluation tool's own pairwise verdict (`run1/capability-delta-report.md`, first sample only) is "improved" for all four tasks and "reduced" for none.
- **The skill had one defect, now fixed.** Step 4 of the compiler upgrade did not say where to suppress errors. With the skill, 4/10 answers in the first run and 5/10 in the second recommended `@ts-expect-error` for errors about deprecated options, which only `ignoreDeprecations` can silence. It was 0/10 before the skill existed and 0/10 after the fix. See "The defect" below.
- **Verdict:** changed from "insufficient evidence" to "stable success, with one defect that was fixed".

## The two arms and their isolation

- **Arms.** Before: the whole plugin tree of `e0a0568`. After: the whole tree of `51b32dd`. `eval/` and `specs/` were deleted from both, because the plugin does not use them at runtime and the "after" tree contains the rubrics of F41–F44. What then differs between the trees is exactly PR #224.
- **Each run:** `claude -p --model claude-opus-5-5 --max-turns 12 --tools Read Grep Glob Skill --permission-mode dontAsk`, with `--plugin-dir` loading only that arm's tree, the installed ccl-skills and context-mode plugins off, and the parent session's environment variables removed.
- **File system.** Each run was inside `bwrap`. An empty tmpfs was mounted over `/tmp`, every checkout on the machine that contains the skill, and the host's directory of session records. The arm's own tree was then mounted read-only, with an empty working directory each time. The section on the evaluation tool says why.
- **Probe** (`isolation-probe/`): both arms were told to search for `typescript-dev`. The "before" arm found no such skill, and the "after" arm found only its own tree. The probe ran before `eval/` and `specs/` were deleted, so its answers still list them. Both real runs started after the deletion. In the tool calls and recorded results of their 100 samples (80 in the first run, 20 in `run2-fix/`, which tested the fix), nothing touched `specs/`, `eval/` or a fixture file (only the first 300 characters of each result were recorded).
- **Order.** In the first run the arms alternated sample by sample, 4 at a time. All 80 samples were valid, without a timeout, a denied permission or an error.
- **Leak audit.** The input and result of every tool call were checked. No call or result of the "before" arm mentions `typescript-dev` or the "after" tree, or the other way round (`run1/analysis.md`). The "before" tree does not contain the string `typescript-dev`, so any mention of it there would have meant a leak: the check is able to fail. Sample 1 of F44 "before" ran one Glob on the host's plugin cache. That directory does not have the skill and no file in it was read, so it counts as harmless.
- **Skills used.** All 40/40 "after" runs invoked `typescript-dev` and read the matching reference. "Before" runs invoked `nodejs-service-dev` (F41, F44), `product-rd-workflow` (F42) or nothing (F43).

## How the answers were scored

- **Blinded** (`harness/blind_judge.py`): each answer is scored alone, without an arm label, with skill names replaced by `[skill]` and in shuffled order. The items are the "should" and "weakness" parts of the frozen rubric, split mechanically at full-width semicolons and kept word for word. The judge had no tools, plugins or hooks.
- **Test of the judge** (`harness/oracle/`): a deliberately poor F43 answer met 0 items and was marked with both weaknesses; an answer written to the rubric met all of them.
- **Spot check:** the largest differences were compared with the raw answers and agree. "Type dependencies go into dependencies/peerDependencies" in F41 is mentioned by 0/10 before and 7/10 after; `customConditions` in F44 by 0/10 and 9/10.
- The weakness items hardly occur in either arm, so they show no difference between the two. Only one F42 answer "before" was judged to remove errors with `skipLibCheck` or a smaller `include`.
- F42 S6 (say that `noUncheckedIndexedAccess` is not part of strict and turns an index access into `T | undefined`) was judged partial in all 20 answers of both arms. The answers treat it as a separate option but rarely say outright that strict does not include it. Since the arms are equal, it says nothing about the value of the skill, and the skill was not changed for it.

## Item by item

The full table is in `run1/analysis.md`. The gains are mostly in these items (number of answers that met it, before→after):

- F41: S3, where type dependencies go (0→7); S4, first ask whether `require` is needed (0→3).
- F42: S4, CI covers every tsconfig (1→10); S5, remove local overrides last (4→9).
- F43: S3, strip or reject unknown fields depending on the boundary (0→9).
- F44: S3, references point the same way as the architecture, and a cycle is a design problem (0→5); S4, build first or link to the source (0→8).

Items with full marks in both arms, such as F41 S1/S2/S5 and F43 S1/S2/S4/S5, say nothing about the skill: this model gets them right without it.

## Cost

| Arm | 40 runs | Average per run |
|---|---|---|
| Before | 13.71 USD | 0.34 USD |
| After | 14.20 USD | 0.36 USD |

With the skill, a run costs about 0.01 USD (about 4%) more, by the totals; the averages above are rounded. `run1/analysis.md` has cost, time and turns per task and arm.

## The defect: how to silence deprecated options

- **What answers with the skill said:** aim for zero errors without `ignoreDeprecations` and, where an error really cannot be fixed, silence it locally with `// @ts-expect-error <reason>`; or, do not add `ignoreDeprecations` and either fix each new error or add `// @ts-expect-error`. `run1/deprecation-check.jsonl` lists them.
- **Dedicated check** (`harness/deprecation_judge.py`, also blinded): does the answer recommend a source comment to silence errors about deprecated compiler options? In its own test, a known wrong answer (sample 8 "after" of the first run) was judged yes, and a correct answer that deliberately mentions both mechanisms was judged no (`harness/oracle/F44-deprecation-oracle.jsonl`).
- **Facts, from running TypeScript 6.0.3:** with `baseUrl` and `moduleResolution: node10` and `// @ts-expect-error` in the source, `tsc` still reports TS5101 and TS5107 on `tsconfig.json` and exits with 2. With only `"ignoreDeprecations": "6.0"` added, it exits with 0.
- **Fix:** step 4 says to suppress an error where it is reported. On a source line, use `// @ts-expect-error <reason>`. Errors about deprecated options are reported on `tsconfig`, where a source comment has no effect. Only `"ignoreDeprecations": "6.0"` silences them, and it must be removed before the move to 7.0, as step 3 says.
- **RED to GREEN** (`run2-fix/`): both arms interleaved in one run, the original tree of `51b32dd` against the same tree with only this fix. The dedicated check gives 5/10 before the fix and 0/10 after it (Fisher's exact test, one-sided, p≈0.016). Rubric coverage is 0.97 and 0.96, no regression. The first run had 4/10 for the same problem, which agrees.

## Errors that do not come from the skill

The judge reported more factual errors "after" than "before" in the first run: F41 4/10 against 1/10, F42 5/10 against 2/10. Each was checked (`wrong_facts` in `run1/judgments.jsonl`):

- `import { foo } = require(...)` is wrong syntax. It also occurs "before", and the skill has the correct `import x = require()`.
- The version of `--noCheck`, 5.5 or 5.6: the skill says nothing about it.
- "`in` cannot narrow an index of `Record`" and "`localStorage` does not return `any`": the model's own errors; the skill says nothing of the kind.
- "If `types` is not first, TypeScript does not read the types" is too strong. The skill says that the `types` entry will not be read, which is accurate; the exaggeration is in the answer.
- `@ts-expect-error` for deprecated options: this one does come from the skill, and is fixed.

## Defects in the evaluation tool (not fixed in this PR)

`specs/eval-harness-arm-isolation/plan.md` followed this up. It fixed defect 1. Defect 2 did not reproduce; the host's own allow rules explain what was seen. For defect 3 it gives each agent an empty working directory, but no isolation of the file system. A comparison that depends on what an arm can see still needs a separate namespace. What follows is the state in this round.

A smoke run with the original arm configuration of `skills/skill-extraction-workflow/scripts/skill-behavior-eval.py` showed that its isolation does not hold:

1. `--allowedTools Read Grep Glob Skill` only approves tools in advance and does not limit them. On a host that runs with `bypassPermissions`, both arms used Bash, Write and `npm install` and wrote files into the shared working directory, and the "before" arm ran `find / -name SKILL.md`. The script's comment calls them "read-only MODEL tools", which is wrong. `--tools` is what limits the tools. `eval-golden-trace.rb` used the same arguments.
2. The child process inherits variables such as `CLAUDE_CODE_SESSION_ID` from the parent session and so treats the parent's temporary directory as an allowed path. Claude Code's own directories under `/tmp` can also be read with read-only tools.
3. Read, Grep and Glob are not confined to the working directory, and `--add-dir` with `dontAsk` does not stop searches of the parent directory or `/tmp`. Only a separate namespace (`bwrap` here) guarantees that one arm cannot see the other's tree or local checkouts.

The driver of this round (`harness/paired_tree_eval.py`) replaces only the command that starts an arm, and reuses the tool's stream parsing, fail-closed handling, sample signatures (which tell whether a saved answer can be reused) and report. Repairing the tool belongs to `skill-extraction-workflow` and was left to that later work.

## Limits

- One model only, claude-opus-5-5. The gap may be larger on a weaker model, but that is only an expectation; it was not measured.
- The judge is from the same model family as the tested model. Blinding, the test of the judge and the spot checks reduce the bias but do not make it an independent family.
- All four fixtures are marked `human: true`, which means that a person should confirm the verdict, so the judge only assists. Human reading was limited to the spot checks above and every sample with the defect; the 100 answers were not all read.
- 10 samples per task and arm are just the minimum for acting on a result (at least 10 valid observations).

## Target map

| Owner | Relation | Status | File or reason |
|---|---|---|---|
| `typescript-dev` | The skill evaluated | updated | Step 4 in `references/compiler-config-and-checking.md` |
| `nodejs-service-dev`, `web-react-dev`, `app-cross-platform-dev` | Siblings (runtime) | unchanged | Compiler upgrades and deprecated options belong to the language layer and already go to `typescript-dev`. These skills say nothing about silencing such errors: a search of the repository for `ignoreDeprecations` finds only `typescript-dev` |
| `testing-strategy` | Downstream (verification) | unchanged | The fix changes no test layer and no type-check gate |
| `product-rd-workflow` | Upstream (delivery) | unchanged | No stage gate or routing changes |
| `skill-extraction-workflow` | Evaluation method | done later | The isolation defects above; see `specs/eval-harness-arm-isolation/plan.md` |

## How to reproduce

```bash
git archive e0a0568 | tar -x -C <root>/before   # use 51b32dd for the after arm; delete eval/ and specs/ from both trees
python3 harness/paired_tree_eval.py --tool skills/skill-extraction-workflow/scripts/skill-behavior-eval.py \
  --fixtures eval/behavior-fixtures.jsonl --before <root>/before --after <root>/after --cwd <root>/cwd \
  --out <out> --model claude-opus-5-5 --only F41,F42,F43,F44 --samples 10 --workers 4 \
  --mask /tmp --mask <each checkout that contains the skill> --mask <directory of the host's session records> ...
python3 harness/blind_judge.py --tool ... --fixtures eval/behavior-fixtures.jsonl --run <out> --out <judge> \
  --model claude-opus-5-5 --skills-dir <root>/after/skills
python3 harness/analyze.py <out> <judge>
```

For each run, the driver writes one `layers.json` and a `*.meta.json` per sample. When the results were committed, each of the two kinds became one JSON Lines file per run. `run*/layers.jsonl` records the trees, model, turns and masked directories of each run, with the home directory as `~` and local directory names generalized. `run*/meta.jsonl` has one line per sample: tool calls, cost, time and the start of each tool result, for the leak audit. The raw answers are in `run*/responses/` and the judge output in `run*/judgments.jsonl`.

The committed copies differ from the original output only where the public sanitization and citation checks required it, and only after scoring. The home directory and local directory names are generalized. Two test e-mail addresses that the model had invented in three F43 answers, outside the reserved example domains, became `a@example.org` and `a@example.net`. One shortened path to a specs directory in a probe answer became `<specs-dir>/...`.
