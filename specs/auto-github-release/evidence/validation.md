# Validation

Candidate: the single commit on the round branch, based on `main` at `f852d893`. The amended commit's hash changes with each amend, so the review rows name the commit each pass ran on.

## Regression test

- RED before the change: `python3 scripts/test_create_github_release.py` ran 15 tests with 10 failures and 3 errors. The script and the release job were absent. The two passing cases (invalid input rejected, publish job permissions unchanged) also hold before the change.
- GREEN on the final candidate: 36 tests, `OK`.
- Mutation walk: each of the following made the suite fail, and the script was restored to the same hash afterwards.
  - Behavior: dropping the post-create or pre-create tag check; treating any lookup error as absent; taking the body from the working tree; taking the first of several matches; removing the size limit or the UTF-8 check; allowing a symlink; dropping `--verify-tag`; dropping the concurrent-create recheck.
  - Environment and lookups: dropping `LC_ALL=C` or `GIT_NO_REPLACE_OBJECTS=1`; ignoring drafts; breaking the draft projection; dropping `--paginate`; dropping the `.draft` filter; always passing `--latest`; counting bytes instead of characters; swallowing a create failure.
  - Workflow: adding `continue-on-error: true` to the npm publish step.

## Live read-only probe

With the final script, from a detached checkout of `ccl-skills-v0.20.0`, `GH_REPO=ccoalm/ccl-skills bash scripts/create-github-release.sh publish ccl-skills-v0.20.0` printed `GitHub Release ccl-skills-v0.20.0 already exists; skipping.` (rc=0). It made two API reads, the tag commit and the release lookup, and no write. `notes` mode there printed `specs/stop-reminder-brief/release-notes-0.20.0.md` (rc=0). From a checkout of `ccl-skills-v0.19.2`, `publish ccl-skills-v0.20.0` stopped with `no release notes for 0.20.0` before any API call (rc=1), and `publish ccl-skills-v0.19.2` skipped the existing release (rc=0). The paginated draft lookup and the `releases/latest` lookup used by the script were also run read-only against the repository: no draft exists for `ccl-skills-v0.20.0`, and Latest is `ccl-skills-v0.20.0`.

## Local lanes

- `make -k test` on `6cb55414`: rc=2. The `test-repo-gates` lane stopped at `python3 scripts/check-repo-hygiene.py .` with `python-compile-error`: an invalid escape sequence in the fake `gh` string in the new test. The fast regression and code-review lanes passed. Fixed in the next amend; the lane was rerun below.
- On the final candidate, the CI `repository-gates` run steps were run in order:
  - `python3 scripts/test_check_skill_count.py`: rc=0.
  - `python3 scripts/check-skill-count.py .`: rc=0.
  - `check_review_evidence_present.py --base <merge-base with origin/main>`: rc=0 (`review_evidence_not_required`, no change under `skills/` or `hooks/`).
  - `make test-repo-gates`: rc=2 on the first run. The one failure was `eval.test_skill_effectiveness_bridge`, which asserts mode 0644 on `eval/skill-effectiveness/bridge.py`. This worktree checked that file out as 0600 under the host's 0077 umask, and the diff does not touch `eval/`. In a fresh `umask 022` extract of the same commit (`git archive`), that test module passed. After `chmod 644` on the checkout file (git tracks only the executable bit, so the commit is unchanged), `make test-repo-gates` gave rc=0.

## External review

Reviewer: Codex (OpenAI family; the implementer is Claude), through `skills/code-review/scripts/review_diff.py`.

| Pass | Ran on | Result | Disposition |
| --- | --- | --- | --- |
| Plan review | plan only, base `f852d893` | inconclusive, `candidate_changed` | findings handled in `plan.md` §Plan review disposition |
| Review | `c7cc6bf` | inconclusive, `candidate_changed` | `plan.md` §Review disposition (round 1) |
| Review | `ebbe04f` | 8 findings (4 P2, 4 P3) | `plan.md` §Review disposition (round 2) |
| Challenge | `29293da` | 5 findings (3 P2, 2 P3) | `plan.md` §Challenge disposition |
| Delta review | `29293da` to `9f2d687` | 4 findings (2 P2, 2 P3) | `plan.md` §Delta review disposition; settled with source and test evidence, no further external pass |

Open after the delta review: none blocking. One finding was declined twice with reasons recorded in `plan.md`: a tag moved during the create. Its control is tag protection.

## Deploy-time evidence (pending)

The next `ccl-skills-v*` tag run must show the `github-release` job green, and `gh release view ccl-skills-v<next>` must find the release with the expected title and notes. Only a real release can produce this evidence.
