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
