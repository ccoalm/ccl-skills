# 064 evidence: how it was measured and what the numbers do not show

Read this before you cite any number.

## How the probe works (`probe-064-patterns.rb`)

- The three tasks are in the script. T1 (smells), T2 (object construction) and T3 (parameterized tests) correspond to the fixtures F28, F29 and F30 in `eval/behavior-fixtures.jsonl`.

- It follows round 023: the skill text is the prompt, and the answers of two arms are compared. It runs `claude --print --tools "" --model claude-haiku-4-5` in a neutral temporary directory, with a 180-second timeout and 10 rounds per task. A round that errors counts as a failure and is kept.
- The base arm is the Workflow section of `SKILL.md` as it was (`slice-base.md`; its sha256 is in the result JSON). The head arm is the changed Workflow section plus the quick decision table and the self-check list, which is what an agent would see if it followed the pointer.
- The graders are mechanical keyword checks. Before the scored runs they passed `--selftest`, which shows on known good and bad samples that each can pass and fail.

## What these numbers are not (limits)

1. **Not a merge gate.** `eval/AGENTS.md` makes them advisory.
2. **No proof that an agent follows the pointer.** The head arm already contains what the pointer leads to. A real agent has to decide to read the reference, and that needs a different probe in a live repository, which was not done. The difference shows only that changing what is visible at that point changes the output.
3. **No measure of overall quality.** The graders look for structure (a smell class named, a factory or a parameterized test present), not for good test code in general.
4. **One provider and one model.** In round 023 a difference on Claude did not appear again on Codex, so these results hold only for the provider and model used here. Do not extend them to other providers.
5. **Absolute scores may be affected by the environment.** `claude --print` may load the user's global CLAUDE.md. Both arms ran in the same environment, so the comparison holds. The check for contamination is at the end of this page.

## Calibrating the graders (first run discarded)

The first base run (`probe-064-base-r1-discarded.json`: T1 2/10, T2 0/10, T3 0/10) was inspected and then **discarded**:

- **The T1 failures were false.** The model named the problem classes in its own words, and the pattern accepted only close terms. The set of synonyms was widened, and that answer is now a good sample in `--selftest`.
- **T2 measured the wrong thing.** The task left out information, so the model reasonably asked questions instead of writing code. The task and fixture F29 now define the module and say that no more context is needed. Asking without writing code is a bad sample in `--selftest`.
- **The T3 failures were real.** The model wrote 7–11 copied test functions and no parameterized one. Nothing was changed.

The calibration came before the change to `SKILL.md`, as the rule that grading comes before the change requires. The whole base arm was then run again, and its scores were never mixed with the first run.

## Results (claude-haiku-4-5, 10 rounds per task, 0 errors)

These are the final values, after a review by Codex had led to stricter graders.

| Task | base | head | Reading |
| --- | --- | --- | --- |
| T1, smells (not targeted) | 9/10 | 9/10 | Control: no change where nothing was changed |
| T2, fixtures (§4 pointer and self-check) | 1/10 | 9/10 | +8 |
| T3, parameterized tests (§8 pointer and self-check) | 1/10 | 4/10 | +3 |

How the values changed: the first graders gave T2 10/10, and the review showed that keywords alone were enough to pass (6/10 passes had come that way). A stricter rerun with real model calls gave T2 5/10 and T3 4/10. The failures then showed that a Builder class and construction in a pytest fixture had been rejected wrongly. Both forms were added, the Builder class with a self-test sample, and the stored full answers of both arms were graded again offline (`regrade-064.rb`, with T3 as the control that must not change). Most of the T3 failures in the head arm leave out the test rows for 1kg and 5kg, the weights at which the shipping fee in the task changes. That is a real remaining gap and not an artifact of the measurement.

The difference appears only in the two patterns that the change targeted.

## Fourth review round, the last in the budget

- **2×P1:** the environment variable `ONLY` limits a run to some of the tasks. A rerun without it overwrote the canonical result files, and a run with it was merged into them without checking that both came from the same experiment. This was the third finding of the same kind, on overwriting and mixing results. The mutable output and every implicit merge were removed. Each run now writes one immutable file with its own run id and the experiment contract (arm, model, rounds, slice sha), and O_EXCL refuses to overwrite. ROUNDS must be a positive integer. The frozen `probe-064-<arm>.json` files stay as historical evidence, and the script no longer writes them. This replaces an earlier decision to keep one file behind a lock.
- **2×P2:** the reviewer asked the graders to check that assertions exist, that every scenario and both sides of each boundary are covered, and that the case ids are right. This was **left out of scope, and the user, as risk owner, approved it on 2026-08-28**. The keyword checks show the size of an effect and do not judge meaning. This repository has already rejected turning keyword graders into judges of meaning. Whoever cites T2 or T3 must also cite this limit. The user also authorized one more challenge (a review that tries to break the change), limited to the fixes in the probe and regrade scripts.

## Final challenge (2026-08-28, limited to those fixes)

Five findings. After the fixes no P0 or P1 was open in scope, and the round was recorded as **converged**. The user had left that judgment to the implementer; the record shows no further review of these fixes.

- P1: the regrade script did not recognize the new file format. Fixed: it reads both formats and accepts a path to a run file.
- P1: the regrade output had one fixed name, so the last writer won (the fourth case of that kind). Fixed: the output is immutable, with a unique id, the sha of grader and input in the payload, and link(2) publication that never replaces a file.
- P1: writing to stdin could block outside the timeout, and other exceptions left processes behind. Fixed: the write is inside the timed region, and every exception path ends the process group with TERM, then KILL.
- P2: run ids could collide. Fixed with a cryptographically random part.
- P2: a crash could leave a truncated file under the final name; checkpoint and fsync were also requested. Partly fixed: files are published atomically through a temporary file and a link. **Checkpoint and fsync were left out**, because this script makes only 30 calls and can simply be rerun. The stated limit is that the script runs on one machine, one run after the other.

Checked afterwards: the self-test passes; regrading the frozen files gives the same scores (9/9 and 4/4 unchanged: in the head arm T2 stays at 9 and T3 at 4); a live smoke run wrote a run file that the regrade script read correctly; two regrades did not collide; and all output is valid JSON.

## Contamination check

The first 400 characters of every answer (`ans_head`), from the discarded first run and from the scored base and head arms, were searched for `CodeGraph|context-mode|ctx_|lark-cli|ccl-skills`. There were 0 hits.
