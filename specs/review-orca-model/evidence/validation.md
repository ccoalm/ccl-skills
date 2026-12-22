# Reviewer family on the Orca host

A review with `--host orca` and no `--model` ended `inconclusive / no_eligible_reviewer`. Codex, Gemini, Grok and OpenCode were each passed over as `reviewer_family_unknown` after 4 to 9 seconds, with an empty model and no return code. The same change reviewed with `--host local` got a verdict from Codex on `gpt-6.3-astra`.

## Reproduction

Three throwaway workers were started on this machine's Orca with a one-word prompt and no `--model`, then stopped:

| Agent | Start receipt | `worker-show --full` → `projection.provider.model` |
| --- | --- | --- |
| codex | no `model` key | `gpt-6.3-astra` 8 s after start |
| antigravity | no `model` key | `gemini-4-carbon-medium` 4 s, 10 s and 20 s after start |
| opencode | no `model` key | none at 4 s, 10 s and 20 s |

The concise `worker-show` view names no model either. `startOptions.launch.effective.model` (external) is empty when no model is requested. Grok was not started, so its login prompt could not come up again.

A recorded Orca result in `specs/review-agent-registry/evidence/live-orca-review-codex.json` (2026-12-18) took its model from the receipt, so an earlier Orca did put one there.

## Regression evidence

With only the test fake changed to the real receipt shape, 26 of the 58 `OrcaHostTests` failed, all through the same early pass-over. After the change they pass.

## Review pass

- Reviewed `47a0b21c` with Codex (`gpt-6.3-astra`): one P1 and two P2 findings, all changed.
- P1: once the wait was over, a requested or declared family was credited without looking again at what Orca reports. The worker's model is now read once more when it settles, before the answer is credited.
- P2: the full read was bounded only by the working deadline, so a stalled read could spend most of an attempt. While the family is unknown, it now ends with the wait.
- P2: an unknown reported model left the requested model's `family_source` in the attempt. It is now removed.
- Each new case failed against `47a0b21c` and passes after the fix: `test_a_model_orca_reports_only_at_the_end_is_checked_before_crediting` (`passed` instead of `same_family`), `test_a_stalled_model_read_ends_with_the_wait` (15.5 s, limit 10 s), `test_receipt_model_of_unknown_family_voids_the_attempt` (`family_source: model` left in the attempt).

## Challenge pass

- Challenged `ef8ab5ab` with Codex (`gpt-6.3-astra`): three P1 and two P2 findings.
- Changed (P1): a model Orca reported early stopped all later checks, so an agent that switched to the implementer's model before it settled was credited under the first family. The model is now read once more when the worker settles, whether or not one was reported before.
- Changed (P1): with too little time left the final check was skipped and the answer credited. It may now use half the teardown reserve, as the start does; with less time than that the attempt times out and nothing is credited.
- Changed (P1): a failed full read looked like a view with no model, so a requested family was credited unchecked. A failed final read now fails the attempt.
- Changed (P2): no full read starts after the wait or after the last poll, and a worker whose family is still unknown is passed over at the top of the next poll once the wait is over.
- Not changed (P2): a slow default view can still run to the working deadline and end as a timeout. That is Orca not answering, which the timeout reports; the model wait only bounds the reads that look for the model.
- Each new case failed against `ef8ab5ab` and passes after the fix: `test_a_model_switch_before_the_worker_settles_is_judged`, `test_a_failed_model_check_credits_no_answer`, `test_no_answer_is_credited_without_time_for_the_model_check`, `test_no_model_read_starts_once_the_wait_is_over`.
- `test_model_reported_late_is_waited_for_and_judged` now names the model on the second poll: on the third it falls after the wait for a 20-second attempt, and no read starts then.

## Delta pass

- Reviewed `ef8ab5ab..cf63a885` with Codex (`gpt-6.3-astra`): one P1 and three P2 findings, all changed. This was the last external pass; what follows was settled with tests that fail before the change.
- P1: a full view with no provider counted as Orca naming no model, so a requested family could be credited without a usable check. Such a view now counts as no answer. `test_a_settled_view_without_a_provider_is_no_model_check` and `test_a_view_without_a_provider_credits_no_answer` failed against `cf63a885` (the answer was credited).
- P2: the final read's margin ignored the half second a cut call drains its pipes. That drain is now held back too. `test_the_final_model_check_leaves_time_for_a_drain` failed against `cf63a885` (`ran` instead of `timeout`).
- P2, twice: two tests did not isolate the guard they named. `test_a_worker_of_unknown_family_starts_no_poll_after_the_wait` and `test_no_model_read_starts_after_the_last_poll` now fail when the top-of-poll cutoff or the last-poll bound is removed, and pass with both in place.

## After the last external pass

- The runner reference was at its 500-line budget, so the new paragraph in `skills/code-review/references/diff-first-runner.md` was rejoined into two long lines with the same content; nothing in the scripts or tests changed.

# OpenCode on the review agent's model

## Live check (2026-12-21)

Throwaway OpenCode workers were started on this machine's Orca in this worktree with a one-word prompt, then stopped and released. The OpenCode config's top-level model is a Gemini model; its `ccl-review` agent runs `baidu-deepseek/deepseek-v4.1-flash`.

| Start | Receipt `model` | `startOptions.launch.effective.model` (external) | `projection.provider` | Model shown in OpenCode |
| --- | --- | --- | --- | --- |
| `--model baidu-deepseek/deepseek-v4.1-flash` (twice) | the requested id | the requested id | `{"id": "opencode", "model": null}` at 0 to 60 s | DeepSeek V4.1 Flash (Baidu) |
| no `--model` | none | none | `{"id": "opencode", "model": null}` | Gemini 4 Carbon (the top-level model) |

- Orca accepts the id and OpenCode runs it. Orca still reports no model in `projection.provider`, so the runner keeps the requested model's family. The final read returns an empty model with the provider present, which the runner already treats as "no model named".
- In all three starts the prompt was pasted but not submitted: OpenCode had opened its "Connect an integration" dialog over it. After Escape and Enter in the `--model` worker, DeepSeek answered `ok` in 5.9 s. In a plain Orca terminal running `opencode`, a prompt sent the way Orca sends one failed with "Your Google AI Ultra plan sign-in expired. Run /connect to sign in with Google again." The expired sign-in belongs to the top-level provider. It is the likely reason the dialog opens and takes the Enter, but that was not proven in the worker itself. It is machine state, not runner behaviour. Until the sign-in is renewed, an OpenCode worker here waits until the attempt times out instead of being passed over within 45 s.

## Regression evidence

Each new `OrcaHostTests` case was first run against the runner without the matching change. Before any change: `test_opencode_starts_on_the_review_agent_model` failed (`inconclusive`: passed over as of unknown family) and `test_review_agent_model_of_the_implementer_family_is_skipped_before_start` failed (no skip; the worker ran). After the review fixes were written as tests: the `model of no known family`, `project config with providers`, `unreadable project config` and `inline config` cases of `test_no_usable_opencode_config_model_keeps_the_pass_over` failed (the model was requested). After the execution-host condition was added: its `agents run on another host` and `no answer where agents run` cases failed, and so did the check that the host is asked before the start. All pass after the change. On this machine the real lookup gives `local`, this repository's `opencode.json` names no providers, and the resolved model is `baidu-deepseek/deepseek-v4.1-flash`.

## Review pass

- Reviewed `35675591` with Codex (`gpt-6.3-astra`, `opencode-review1.json`): one P1, two P2 and two P3 findings.
- Changed (P1): a project config in the workspace could remap the provider, and the global config alone cannot show that. A project config that names providers or does not parse, and inline `OPENCODE_CONFIG_CONTENT`, now keep the pass-over.
- Changed (P2): a model of no known family passed, because both lookups returned none. A known family is now required.
- Not changed (P2): an opaque alias that only its upstream id names (`gw/review` to `deepseek-v4`) keeps the pass-over. The worker judges the family by the id it was started with, including the final check, so crediting the upstream family would need a second source of family. The configured model here names its family.
- Changed (P3): the top-level fallback and the receipt echo the live Orca gives now have their own cases.

## Added after the review

Asked for during the work: use the `ccl-review` model only when Orca runs OpenCode on this machine from the same config. `orca worktree show --worktree current` now has to report `hostId` and `identity.executionHostId` as `local`; another host or no answer keeps the pass-over.

## Challenge pass

- Challenged `41a23c92` with Codex (`gpt-6.3-astra`, `opencode-challenge1.json`): four P1, one P2 and two P3 findings.
- Changed (P1): a provider that maps the model to an upstream id of no known family let the catalog name alone decide. Every upstream id must now name the model's family.
- Changed (P1): a project config that is a FIFO blocked the read for good, and one linked to an endless file had no size limit. Only a regular file up to 1 MiB is read; anything else keeps the pass-over.
- Changed (P1): the worker opens in Orca's workspace, which can be another checkout than the runner's directory and `--cwd`. The workspace path from `worktree show` is scanned too, and an answer without a path counts as no answer.
- Not changed (P1): a provider config written by an earlier reviewer during the run would not be seen, because the model is chosen once at selection. A reviewer that writes files has already broken the read-only boundary every reviewer runs under; this change does not widen that, and checking again before each start would add a second decision point for that case alone.
- Changed (P2): the test runner inherited the caller's directory, which the scan reads. It now runs from the fixture root.
- Changed (P3): the two host fields and the alias check each have a case that fails when its guard is removed.
- RED: `providers in the Orca workspace`, `project config that is no file` and `upstream of no known family` failed against `41a23c92` (the model was requested). The mixed-host and alias cases passed there, as they pin checks that already existed. All 72 Orca host tests pass after the change. On this machine the lookup still gives this worktree as the workspace and `baidu-deepseek/deepseek-v4.1-flash` as the model.

## Delta pass

- Reviewed `41a23c92..13d82379` with Codex (`gpt-6.3-astra`, `opencode-delta1.json`): two P1, one P2 and three P3 findings. This was the last external pass; what follows was settled with tests that fail before the change, or with the source where no test can force the race.
- Changed (P1): a family named only in a `#variant` (`gw/review#deepseek`) was accepted. The family now comes from the id without the variant, and the full id must name the same one. `family only in the variant` failed against `13d82379` (the model was requested).
- Changed (P1): the file-type and size checks and the read opened the path separately, and the read had no limit. The config is now opened once without waiting for a writer, checked as a regular file through the open descriptor, and read at most 1 MiB plus one byte. No test can force the swap between check and read; `read_limited` in `review_diff_orca.py` is the evidence.
- Changed (P2): a workspace path with a NUL made the scan raise and stopped selection. Such a path now counts as no answer. `workspace path with a NUL` failed against `13d82379`: the run ended without a result.
- Changed (P3): `project config over 1 MiB` and `upstream ids that disagree` pin the size limit and the check of every upstream id. Both passed against `13d82379`, where the guards already existed. With the limit and the bounded read removed, the size case fails. Removing only the limit check is not enough, because the bounded read still cuts the file into JSON that does not parse.
- Not changed (P3): a temporary directory inside a checkout whose project config names providers would make the fixture's success cases fail. A `.git` marker in the fixture root would make Git read that directory as a broken repository. Such a setup fails loudly rather than hiding a regression.
- All 72 Orca host tests pass after the change.

## Local lanes

Run in a separate worktree with `umask 022`, the test venv first on `PATH`, `CCL_SKILL_BASE_REF=origin/main`, and the Orca variables unset.

- `make -k test` on the rebased commit: regressions-fast, the code-review shards and abort-leak leg 2 passed. Repository gates and the fast lane's copied-tree checks failed on two lines of this change: a register cell quoted the review agent's name like a skill route, and an Orca field in the table above was not marked `(external)`. Both were reworded. Abort-leak leg 1 could not build its scenario under this Orca session (`could not build the scenario in 3 attempts`); with `ABORT_LEAK_PROBE_REACH=1500` under `unshare --user --map-current-user --pid --fork --mount-proc` it passed (`rc=0`).
- Repository gates and regressions-fast again after the rewording: regressions-fast passed. The lane-isolation check flagged a literal temp path in the NUL-path test case; it now builds the path under the fixture root.
- `check-ccl-skills.sh` with the private alias audit: `ccl_skill_check_clean_ok`, `r0_status=private-ok`. The CI-only steps (skill count test and gate, review evidence present) passed.
