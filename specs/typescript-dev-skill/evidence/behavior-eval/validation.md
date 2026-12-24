# Checks and reviews

## Behavioral evidence

- Class: RED-baseline, a check that failed before the change, on a constructed scenario (the frozen fixture F44, both arms interleaved in one run).
- Before: the original skill tree of `51b32dd`. The dedicated check found 5/10 answers that recommend a source comment to silence errors about deprecated options (`run2-fix/deprecation-check.jsonl`). In the first run, the same tree had 4/10 (`run1/deprecation-check.jsonl`).
- After: a tree that differs only in the fix to step 4: 0/10. Rubric coverage was 0.97 before and 0.96 after.
- The facts were checked by running TypeScript 6.0.3; see `summary.md`, "The defect: how to silence deprecated options".

## Deterministic checks

- `check-ccl-skills.sh`, with `ALIAS_AUDIT_CMD` set for the private alias audit: `ccl_skill_check_clean_ok`, `r0_status=private-ok`, `eval_routing_ok`, no impact-chain warning.
- `make test-repo-gates` and `make test-regressions-fast`: exit 0.
- The checks that only CI runs (`check-public-sanitization.py`, `check-markdown-links.py`, `check-spec-references.py`, `check-skill-count.py`) and their regression tests: passed. The commit these checks ran on was not recorded.

## Review pass

- Reviewed commit: f61f2fb; base `origin/main` 51b32dd (confirmed with `git ls-remote` at 2026-11-14T01:47Z)
- Reviewer: kimi (`extraction_review_gate.sh --mode review`); result in `review-R1.json`
- Package: the skill change, the register row, the parent `validation.md`, and from this directory `summary.md`, `AGENTS.md`, `harness/`, `run*/analysis.md`, `run*/deprecation-check.jsonl`, `run1/capability-delta-report.md` and `isolation-probe/`. The raw answers, `meta.jsonl` and `judgments.jsonl` were left out because of the 200 KB limit; they are committed on the branch.
- The first call was inconclusive: the list of skills to guide the review lacked `python-service-dev`, which the controller requires because the change contains Python files (`harness/*.py`). It ran again with that added.
- Findings: 2 total (0 P0 / 0 P1 / 2 P2)
- Dispositions:
  - P2 `summary.md`: it cites `run*/layers.jsonl`, but the driver writes `layers.json`. Partly true: the committed file is `layers.jsonl`, converted when it was committed, and the summary did not say so. fixed: the summary says that `layers.json` and the `*.meta.json` files were each combined into one JSON Lines file, and where the raw answers and judge output are.
  - P2 `AGENTS.md`: the raw answers, scores, review records and `behavior-eval/validation.md` that it names are not in the candidate. Partly true: raw answers and scores are in the candidate and only missing from the package; this file did not exist yet. fixed: this file was added, and it names what the package left out.

## Challenge pass

A challenge is a second review that tries to break the fixed version.

- Reviewed commit: 7a13959; base 51b32dd
- Reviewer: kimi (`extraction_review_gate.sh --mode challenge`); result in `challenge-C1.json`. Focus: one arm seeing the other tree or the rubrics; scoring that is not blind or cannot fail a bad answer; claims too strong for 10 samples; wrong or outdated TypeScript facts in the new upgrade step; host or personal information left in committed evidence.
- Package: as in the review, plus this file.
- Findings: 1 total (0 P0 / 1 P1 / 0 P2)
- Dispositions:
  - P1 `summary.md`, the statement that both trees had `eval/` and `specs/` deleted: the answers of the isolation probe list a `specs/` directory in both trees. If the real runs had used such trees, the "after" arm could have read the skill's design document, and part of the gain could come from files that are not used at runtime. Checked: the probe result was written at 19:34 and the `layers.json` of the first run at 19:36, with the deletion in between. None of the three trees (the two arms and the one with the fix) has these directories now. An audit of the tool calls and recorded results of all 100 samples in both runs found 0 that touch `specs/`, `eval/`, a fixture file or this round's spec directory. Neither arm of the real runs contained the two directories, so the gain does not come from them. fixed: the summary says that the probe ran before the deletion and the real runs after it, and gives the audit result with its limit (only the first 300 characters of each result were recorded).

## Changes after the reviews

- `7a13959..HEAD` changes only `summary.md` and `validation.md` in this directory and adds `challenge-C1.json`. None of these files can be executed, so under the review rules they need no incremental review.
