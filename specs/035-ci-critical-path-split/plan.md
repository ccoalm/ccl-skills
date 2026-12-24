# 035: Split the slowest CI job

**Classification:** `gate implementation`, risk tags `shared-gate` and `release-ops`. CI still runs every suite exactly once; only the arrangement of the jobs and the list of required checks change. Security posture is unchanged. Status: done, landed through PR #23.

## The problem

A successful CI run took about 19 to 21 minutes. One step, `make test` in the `repository-gates` job, took 18m15s of that (run 32590712961). Two things made it slow:

- `make test` was a single list of 38 commands that ran one after another. The suites of the code-review skill took about 680 s, or 62% of it.
- The fast regression lane (296 s) ran twice in every pipeline: once here, and once in `regression-heavy`, because `--full` includes it.

## What changed

- **`make test` no longer has a recipe of its own.** It only lists three sub-targets: `test-repo-gates`, `test-regressions-fast` and `test-code-review`. Running `make test` locally still runs everything.
- **CI has a new parallel job, `code-review-regressions`,** which runs `make test-code-review`. `repository-gates` runs only `make test-repo-gates`.
- **The fast lane runs once in CI,** as part of `--full` in `regression-heavy`. `specs/036-ci-parallel-shards/plan.md` later gave it its own job, `regression-fast`.

### Why `test` must stay a list of sub-targets

A suite that is in `make test` but in no CI job would look green while never running in CI. As `test` has no recipe, a new suite has to go into a sub-target, and CI runs every sub-target. **Do not add a command to `test` itself.**

A test in `scripts/test_check_spec_references.py` makes sure that `make test` runs `check-spec-references.py`. It used to look for that command in the recipe of `test` and now also looks in its sub-targets. The rule is as strict as before, and the old test failed on the new layout, as it should.

### Two more rules for a new CI job

- Copy the installation steps and the `CCL_SKILL_BASE_REF` block of an existing job word for word. Leaving that block out broke the first run of a new job in `specs/022-heavy-lane-wiring-and-ci/plan.md`.
- Add the job to the required checks of `main` **before or together with** the merge that introduces it. `repository-gates` no longer covers the code-review suites, so without this a red code-review suite could be merged with every required check green. Adding the check first can only delay merges into `main` from branches that do not have the job yet.

## Results

| # | Check | Result |
| --- | --- | --- |
| 1 | The commands of `make -n test` before and after | the same 38 lines |
| 2 | Overlap between the three sub-targets | none |
| 3 | How often CI runs the fast lane | once. `ci.yml` calls the regression runner in one place, with `--full`, which covers the fast and heavy lists |
| 4 | A failing line in a sub-target | fails the target, and with it the CI job (exit code 2) |
| 5 | CI run 32593624728 on `c112bf6` | all four jobs passed: `repository-gates` **2m18s** (it was 18m31s), `code-review-regressions` **11m33s**, `regression-heavy` **9m33s**, `npm-packages` 1m58s. The targets were about 3 minutes for `repository-gates` and about 12 for `code-review-regressions` and for the slowest job; all were met. The whole run became about 42 to 45% shorter |
| 6 | Required checks | at that point `main` required `repository-gates`, `regression-heavy` and `npm-packages`, with branches up to date; `dev` was not protected. Adding `code-review-regressions` changes a repository setting, so it needed the user's approval, to be asked for together with the approval to merge. This record does not say when that was done; 036 soon replaced the job and the list |

One more job runs for about 12 minutes, but the total runner time of a pipeline falls by nearly 5 minutes: 18m31s became 2m18s plus 11m33s.

## Not done

- **Shorten the sleeps and timeouts inside the code-review suites.** The gain is moderate, and of all the options it is the most likely to change what the suites test.
- **Split the code-review job again.** `regression-heavy` took about 10 minutes, so it would have saved less than two. `specs/036-ci-parallel-shards/plan.md` did it later, together with splitting that job.

## Review

Chain `spec035-ci-split-r2`, a review and a challenge (a second review that tries to break the change) by `codex`, candidate `c97e6d52…` (the diff up to `c112bf6`). Both found the same P1: the missing required check described above. It was accepted and handled through the order of the steps. The reviewer's other suggestion, to keep the code-review suites in `repository-gates` until the setting is changed, was rejected because it would undo the whole gain. This verdict holds only for the code at `c112bf6`: after that commit only this plan could change, to record evidence, and a change to any code file would have meant running the whole review again.
