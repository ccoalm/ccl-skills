# Validation

Candidate: branch `acp-visible-review` against `origin/main` at `72306ff`.
Paths under the reviewed repository's git dir are written `<git-dir>`.
External tools: Antigravity CLI 1.5.22 and Grok CLI 1.0.100 (external),
tmux 3.3a (external), the Orca CLI (external).

## Behavioral evidence

| Kind | Evidence |
| --- | --- |
| `RED-baseline` | `python3 skills/code-review/scripts/test_review_diff_acp.py` failed with `ModuleNotFoundError: No module named 'review_diff_acp'` before the module existed; every later fix below was a failing test first. |
| `RED-baseline` (live) | The first live round showed both real agents ending a turn without an answer after a refused request; the follow-up prompt that fixes it was written against a fake agent reproducing each shape (`deny_end`, `deny_cancel`), red before the fix. |
| `semantic-control` | `bash skills/code-review/scripts/test_review_diff.sh` stays green; its one changed assertion lists the two clients appended to the default order. |

Applied mutations, each run against the named test in a scratch copy of the
scripts (`mut/run.py (not committed)`); each turned it red for the named
assertion unless noted:

| Mutation | Test | Result |
| --- | --- | --- |
| ACP clients run in the repository, not a copy | `test_reviewer_runs_in_a_copy_and_cannot_touch_the_repository` | red |
| `edit` added to the allowed permission kinds | `test_write_permission_rejected_read_allowed` | red |
| `cancelled` accepted as a completed turn | `test_failures_are_never_verdicts` | red |
| run-time family check removed | `test_runtime_model_of_implementer_family_is_skipped_before_prompt` | red |
| no `session/cancel` on timeout | `test_timeout_cancels_kills_and_moves_on` | red |
| `fs/*` requests answered with a result | `test_client_requests_for_fs_are_refused` | red |
| narration before the last tool call kept in the answer | `test_findings_ignore_narration_before_last_tool_call` | red |
| tmux pane never closed | `test_watch_tmux_opens_and_closes_a_pane` | red |
| transcript not created before the pane opens | `test_watch_tmux_opens_and_closes_a_pane` | red |
| Orca worker released instead of stopped on timeout | `test_timeout_stops_the_worker` | red |
| Orca worker spec not naming the reviewed checkout | `test_worker_answers_and_is_released` | red |
| symlinks copied into the copy | `test_copy_never_holds_a_link_or_reads_through_one` | red |
| files read through a symlinked directory | `test_copy_never_holds_a_link_or_reads_through_one` | red |
| `"error": null` treated as an error | `test_null_error_and_null_id_are_tolerated` | red |
| no follow-up after a refused request | `test_refused_request_that_ends_the_turn_gets_one_follow_up` | red |
| buffered `readline` reader, pipes closed before joining (the first design) | `test_agent_child_holding_the_pipes_cannot_hang_the_run` | red (80 s against a 35 s bound) |
| pipes closed while their reader is still alive (current design) | same | green: raw fds do not hang on close; the guard prevents fd-number reuse, which no test observes (`unverified`) |

## Live runs

| Round | Reviewer | Candidate | Outcome |
| --- | --- | --- | --- |
| 1 | `agy` (gemini-4-neon-high) | this branch | ran 3m37s reading files over ACP; asked to run a Python probe, was refused, and ended the turn with no answer: `empty_answer` |
| 1 | `grok` (grok-4.7-build-fast) | this branch | ran 6m23s; asked to run a shell command, was refused, turn `cancelled`: `reviewer_failed` |
| 2 | `agy` | this branch with the follow-up fix | answered in 8m53s: 10 findings, `review-agy-1.json` |
| 2 | `grok`, inside a tmux session with `--watch tmux` | same | provider refused the request (`403 permission-denied`) after 5m48s: `reviewer_failed`, cause in the private diagnostics; the follower pane `%1` ran `tail -n +1 -F <git-dir>/ccl-code-review/live/…-review-grok.md` during the attempt and was gone afterwards |
| 2b | `grok` | a one-file synthetic repository with a planted `+ 1` | answered in 1m00s: `[P0] Return the mean of non-empty inputs without adding 1 — stats.py:5` |

Round 1 also showed the candidate digest at work: both runs began before
later edits, which would have voided any verdict as `candidate_changed`.

## Dispositions of `review-agy-1.json`

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P1 two symlinks chain out of the copy | fixed: no symlink is copied or read through; test `test_copy_never_holds_a_link_or_reads_through_one` |
| 2 | P1 closing buffered pipes can hang when an escaped child holds them | fixed: raw fds, pipes closed only after their reader exits, locked stderr tail; test `test_agent_child_holding_the_pipes_cannot_hang_the_run` |
| 3 | P1 fixed `/tmp` literals break `test_lane_isolation.py` | confirmed by running it; fixed |
| 4 | P1 directory replaced by a file or link breaks the copy | fixed with #1 (`NotADirectoryError`, real-directory check) |
| 5 | P1 Orca host ignores `--cwd` | fixed: the spec names the reviewed checkout and tells the worker to work there; asserted in `test_worker_answers_and_is_released`. A first fix used `--worktree path:<cwd>`, which the live run refused (`selector_not_found`) for a checkout Orca does not manage, so the worker opens in `current`, the caller's workspace |
| 6 | P2 transcript created after the follower pane | fixed: the runner creates it exclusively first; same-second parallel runners get distinct names |
| 7 | P2 Orca calls not bounded by the attempt's deadline | fixed: calls bounded by the remaining time, polling sleeps at most the remaining time |
| 8 | P2 `"error": null` and `"id": null` | fixed; test `test_null_error_and_null_id_are_tolerated` |
| 9 | P2 colons in model ids; empty dispatch id | fixed: only a known effort after the last colon is an effort; empty id is a launch failure |
| 10 | P3 empty `currentModelId`, non-list `configOptions` | fixed; shape errors now fail the attempt, not the run (`test_session_shape_errors_fail_the_attempt_not_the_run`) |

## Local checks

- `python3 skills/code-review/scripts/test_review_diff_acp.py`: 29 tests OK.
- `bash skills/code-review/scripts/test_review_diff.sh`: `test_review_diff: ok`.
- `python3 scripts/test_lane_isolation.py`: `lane_isolation_ok`.
- `python3 scripts/check-repo-hygiene.py`: `repo_hygiene_ok`.
- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`:
  `ccl_skill_check_interim_ok`, `r0_status=public-fallback`: the private R0
  alias audit is not configured here, so R0 stays pending maintainer audit.
