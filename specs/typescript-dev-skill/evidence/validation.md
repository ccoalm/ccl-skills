# Checks and reviews

## Routing, failing first and then passing

- Command: `ruby skills/skill-extraction-workflow/scripts/eval-routing-bank.rb . --bank <the ten route-typescript-* rows> --model claude-haiku-4-5 --replicas 10 --json <report>`. Ten replicas per case is the minimum sample for acting on a result. A case passes only if every replica chooses the right skill.
- **RED**, on the skills of `origin/main` e0a0568 before the change (report `routing-red.json`, per-case summary `routing-summary.txt`): 4/10 passed and 6 failed. Of the 100 answers, 8 wanted to ask a question first ("clarify") and 8 had low confidence (below 0.5); all replicas chose the same skill in 7 of the 10 cases.
  - All six positive cases failed. Library publishing went to `nodejs-service-dev`. The bundler tsconfig and the Deno type design were judged to have no owner. Project references in a monorepo, the boundary for outside input and the strict migration were split between `nodejs-service-dev`, `product-rd-workflow`, `requirement-scope` and no owner.
  - The four boundary cases passed: Node.js service, React component, locating type errors in CI, test layers.
- **GREEN**, on the changed skills (report `routing-green.json`): 10/10 passed; clarify 0/100, low confidence 0/100, all replicas agreed in 10/10.
- **Behavior tasks F41–F44:** in this round only the tasks and rubrics were frozen. They were not run, and the conclusion stayed "insufficient evidence". The follow-up round at the end of this file ran them.

## `tc.ts` under strict settings

The file is `skills/test-artifact-management/references/tc_helpers/tc.ts`, TypeScript source that the skill ships for projects to copy.

- Environment: typescript 6.0.3, `@types/node` 24, a temporary directory with `"type": "module"`.
- RED (`tc-red.txt`): the baseline `tc.ts` exits with 2 under `--strict --noUncheckedIndexedAccess --exactOptionalPropertyTypes --verbatimModuleSyntax --module nodenext --moduleResolution nodenext`, with two TS18048 and one TS2322 on line 108.
- GREEN (`tc-green.txt`): after the fix, which tests the captured file name itself, exit 0 under the same configuration and under `--module esnext --moduleResolution bundler --erasableSyntaxOnly`.
- Runtime behavior: the capture group `([^():\s]+…)` matches at least one character, so after a match `f` is always a non-empty string and the path is the same as in the old code.

## Deterministic checks

- `check-ccl-skills.sh`, with `ALIAS_AUDIT_CMD` set for the private alias audit (output in `check-ccl-skills.txt`): `ccl_skill_check_clean_ok`, `r0_status=private-ok`, `eval_routing_ok` with no blocking item. The word and byte budgets of the entries and the line budgets of the references pass, and the source register, the log of skill changes, has a valid row for each of the seven changed skills that the impact-chain check covers.
- `make test-repo-gates`, with test dependencies in a virtual environment: exit 0 on f21b487. The first run failed at its last step because pytest was missing on the machine; it passed once pytest was installed.
- The checks that only CI runs (`check-public-sanitization.py`, `check-markdown-links.py`, `check-spec-references.py`, `check-skill-count.py`) and their regression tests passed.

## Review pass

- Reviewed commit: 6b26a18, the whole branch against `origin/main`. It was squashed with the review fixes into one commit before the push.
- Reviewer: codex (`extraction_review_gate.sh --mode review`); result in `review-R1.json`.
- Findings: 4 total (0 P0 / 0 P1 / 4 P2)
- Dispositions:
  - P2 `type-design-and-boundaries.md`: without `--typecheck`, Vitest does not check `*.test-d.ts`. Confirmed by its documentation ("To enable typechecking, just add `--typecheck` flag"). fixed: the text says how to turn it on, to confirm with a deliberately wrong assertion that the command fails, and that the tsconfig for these files must include the test files.
  - P2 `modules-and-publishing.md`: `isolatedDeclarations` was described as required whenever another tool emits the JS. True: `tsc` infers declarations across the whole program. fixed: turn it on only if a tool without the type checker emits declarations file by file, or if the repository adopts the constraint itself. The table in `compiler-config-and-checking.md` says the same.
  - P2 `validation.md`: it was a placeholder at the time. fixed: this file. The first row in the source register also says now that F41–F44 did not run in this round.
  - P2 `source-map.md`: the package had no frozen source excerpts. fixed: `source-excerpts.md` lists dated short quotations by claim, and `source-map.md` points to it.

## Challenge pass

A challenge is a second review that tries to break the fixed version.

- Reviewed commit: f21b487, a single commit that includes the review fixes.
- Reviewer: codex (`extraction_review_gate.sh --mode challenge`); result in `challenge-C1.json`. Focus: wrong or outdated compiler facts, ways around the type-check gate, runtime failures of modules and `exports`, requests that the new skill takes away from other skills, obligations lost when rules moved out of the React skill, changed behavior of `tc.ts`, leaked project information.
- Package: the three JSON reports under `evidence/` were left out, because with them it exceeded 200 KB. The first attempt included them, and the controller returned `invalid_input` without a review.
- Findings: 3 total (0 P0 / 0 P1 / 3 P2)
- Dispositions:
  - P2 `compiler-config-and-checking.md`: `skipLibCheck: true` also skips first-party declarations, so errors in hand-written `types/` go unnoticed. Confirmed by the TSConfig Reference ("Skip type checking of declaration files"). fixed: the table says that it skips every `.d.ts`, and that a repository that publishes or hand-writes declarations must run the gate again with `skipLibCheck: false`. The item on hand-written declarations in `modules-and-publishing.md` says the same.
  - P2 `react-architecture.md`: the move to the new skill lost "no `any` in shipped code". True, and the check that no rule was lost had missed it. fixed: React keeps the ban, and boundary parsing still points to the new skill.
  - P2 `validation.md`: routing reports and compiler output were not in the package. Partly true: the JSON reports were left out for size. fixed: the small files `routing-summary.txt` (the choice of every replica), `tc-red.txt`, `tc-green.txt` and `check-ccl-skills.txt` were added.

## Delta pass

- Reviewed commit: 3fb0369; packet: `git diff f21b487..3fb0369` without the JSON under `evidence/`.
- Reviewer: codex, with the general controller (`review_gate.sh --mode review --base f21b487`), as the review rules require for a change that touches no file of the extraction process itself; result in `delta-D1.json`.
- Findings: 2 total (0 P0 / 0 P1 / 2 P2)
- Dispositions:
  - P2 `validation.md`: the result of `make test-repo-gates` belonged to a commit before the challenge fixes. True. fixed: the full local lanes and the CI-only checks ran again on the final commit; see "Final candidate".
  - P2 `react-architecture.md`: the package did not contain `web-react-dev/SKILL.md`, so the restored rule could not be compared. Not changed: it is the same sentence as in `origin/main` (`No \`any\` in shipped code`, which occurs once in the baseline) and adds no obligation.

This was the last external review. After it, only the results in this file were recorded and the branch was squashed into one commit; the implementation did not change.

## Final candidate

- On the squashed commit, `make test-regressions-fast` first failed: `test_obligation_ledger_repo_audit.sh` reported `STALE_LEDGER` for `specs/065-uiux-evidence-delivery/obligation-preservation.md`. The same suite exits with 0 on `origin/main` and 1 on this branch. The ledger lists rules and, for each, the lines in the working tree that now state it, its carriers. Lines inserted in `web-react-dev/SKILL.md`, `defect-diagnosis/SKILL.md` and `mobile-quality-release.md` moved ten of them down by one. Obligations and mapping did not change. After it was regenerated with the ledger tool's `render`, the file differs only in line numbers and the audit exits with 0. The gate worked as designed and needs no change.
- The regenerated ledger had no external review of its own, because the audit checks byte by byte that it equals the tool's output.
- All of these passed (exit 0) on 47b5ee7: `check-ccl-skills.sh` (private alias audit `r0_status=private-ok`), `check-public-sanitization.py` and its tests, `check-markdown-links.py`, `check-spec-references.py`, `check-skill-count.py` and its tests, `check_review_evidence_present.py`, `make test-repo-gates`, `make test-regressions-fast`, `make test-code-review-1`, `make test-code-review-2`, `make test-code-review-abort-leak-1` and `-2` (in a PID namespace of their own, which this machine needs for them), and `test_check_ccl_regressions.sh --heavy-only`.
- After that, only this section was added to this file.

## Follow-up round: paired evaluation of F41–F44 (added 2026-11-13)

"Insufficient evidence" in the first section is the state when this round landed. A follow-up round ran the frozen tasks with the frozen rubrics on whole plugin trees, e0a0568 before and 51b32dd after, with 10 valid samples per task and arm:

- The conclusion changed to **stable success, with one defect that was fixed**. Rubric coverage rose in all four tasks (+0.09 to +0.19, permutation test p ≤ 0.002).
- The defect: the upgrade step did not say where to suppress an error, and 4/10 answers with the new skill recommended `@ts-expect-error` for errors about deprecated options. Step 4 now says to suppress an error where it is reported; after that, 0/10.
- `behavior-eval/summary.md` and `behavior-eval/validation.md` have the summary, raw answers, scoring, the isolation problems of the evaluation tool, and the reviews of that round.
