# Validation and review record

Base `7f518588` (main). Review results are `review_diff.py` JSON written by `skills/skill-extraction-workflow/scripts/extraction_review_gate.sh` on the local host; reviewer codex (gpt-6.2-sol) in every pass, claude skipped as the implementer's family. Commit ids below name the candidates as reviewed; the branch was squashed afterwards without changing the final tree.

## Passes

| Pass | Result file | Candidate | Outcome |
| --- | --- | --- | --- |
| Review, first design (pre-start `status` of predicted homes) | `round1-review-predicted-home.json` | `82b8add6` | 18 findings |
| Review, redesign (sync plus stop on Orca's reported wait) | `round2-review.json` | `252c0c6e` | 9 findings |
| Challenge over the review fixes | `round3-challenge.json` | `8092b605` | 5 findings |
| Delta review over the challenge fixes, `--base 8092b605` | `round4-delta-review.json` | `a737eba1` | 4 findings |

An earlier review run of the first design ended `candidate_changed` (the plan was edited during the run) and is not counted; its findings were read from the private diagnostics and fed the second revision of that design.

## Dispositions

First design (18): one class dominated — the runner predicting which home, binary and configuration Orca launches with (runtime home, account fallback, user data path, WSL selection, account switch, project config, launch-time mirroring), plus executing a checker found in a home's plugin cache. Resolved by replacing the design (plan.md, Design history), not by patching each instance. The evidence-gate finding is met by this directory.

Redesign review (9): 8 fixed, each with a case red on `252c0c6e` and green after — default view `waitingOnHuman` read (and full-record `agentWait`), start blocked on the hooks review, same wait on both polls (pinned by a mutation that drops the equality: `test_a_different_wait_on_each_poll_is_not_acted_on` fails), Orca's named reason decides before output, output read bounded to 40 lines and 10 s, sync limited to a quarter of the working time and skipped when it could not be stopped in time, `Popen` under the interrupt shield, SIGKILL to the whole group. The evidence-gate finding is met by this directory.

Challenge (5): 3 fixed with cases red on `8092b605` — sync runs as `python -I`; `blockedReason` read on both start paths and only that field; reap after SIGKILL bounded by `REAP_TIMEOUT`. 2 deferred as residual (plan.md, Risk): identical prompts answered between polls read as one wait (no prompt identity in the default view; nobody answers prompts during a review); a suspended checker's separate-session app-server (the runner holds no handle to it).

Delta review (4), the last external pass; each disposed with a test or source change, no further reviewer call: the sync budget now also reserves `REAP_TIMEOUT` (`test_a_short_attempt_skips_the_sync`, red on `a737eba1`); `blockedReason` is read only top-level in a receipt or in a failure's `error.data` (`test_a_blocked_reason_nested_in_setup_is_not_the_worker_s`, red on `a737eba1`); the warning after a bounded reap was removed, so no stderr write can block cleanup; the reap test now asserts SIGTERM then SIGKILL (a mutation removing the SIGKILL turns it red). Sync tests now run with `--timeout 40`, since a 20 s attempt leaves no time to stop and reap a sync.

## Checks on the final candidate

Candidate `7293b8a9` (one squashed commit; its tree equals the delta-reviewed tree plus the delta fixes above).

| Check | Command | Result |
| --- | --- | --- |
| Orca host suite | `python skills/code-review/scripts/test_review_diff_acp.py OrcaHostTests` | 53 tests OK |
| Full local lanes | `make -k test` (`CCL_SKILL_BASE_REF=origin/main`, Python 3.12 venv) | `test-regressions-fast` and `test-code-review` pass (`test_review_diff.sh` and `test_review_diff_acp.py` status=0); `test-repo-gates`: `repo_gates_ok: 39 suites`, then its last step fails on two eval tests, rc=2 |
| Those two eval tests | `python -m unittest eval.test_skill_effectiveness_bridge eval.test_skill_effectiveness_trial` | fail identically on an archive of `origin/main`; pass (94 OK) on an archive of this candidate extracted with umask 022: this host's umask 0077 checkout, not the change |
| Skill checks with the private audit | `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` with `ALIAS_AUDIT_CMD` set | `alias_audit_ok`, `r0_status=private-ok`, `ccl_skill_check_clean_ok` |
| Whitespace | `git diff --check origin/main` | clean |
| Host smoke | `python3 hooks/codex-hook-trust-sync.py sync --json` without consent | `{"status": "disabled", "writes": 0, ...}` |
| Real Orca worker on the prompt | not run | attempted: `orca orchestration task-list --json` to find a dispatch for `worker-show`, rc=1 (`run_required`: no Run bound); a worker actually parked on the prompt also needs a stale Codex home, which only a ccl-skills update creates. The wait fields were read from Orca 1.4.284's CLI view code instead |
