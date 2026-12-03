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
| tmux pane never closed | `test_watch_tmux_pane_is_opened_and_closed` | red |
| transcript not created before the pane opens | `test_watch_tmux_pane_is_opened_and_closed` | red |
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

## Formal review and challenge (round 3)

The formal review ran through the Orca host itself: `review_diff.py --host
orca --client-order codex --model codex=gpt-6.2-sol:high` started a visible
Codex worker in the caller's workspace, which answered in 3m10s with 21
findings (9 P1, 11 P2, 1 P3), recorded in `review-codex-orca.json`; the worker was released and its tab closed.
The first attempt of that run used `--worktree path:<checkout>` and Orca
refused it (`selector_not_found`) because this checkout is not one Orca
manages, which is what moved the worker to `current`. The formal challenge
(Antigravity, gemini-4-neon-high) answered with 9 findings but its verdict
was voided as `candidate_changed`, as designed, because the branch moved
during the run; its answer was read from the live transcript and treated as
input. Both lists were triaged against the code before any fix.

Same-class recurrence: the read-only boundary of the ACP reviewers drew
findings in two rounds (link escape in round 2; a swap race, writes into the
copy and writes beyond it in round 3). Decision: `narrow`. Antigravity's
built-in editor writes without a permission request, so the copy keeps it
from the user's files and the digests detect a write and void the attempt;
the boundary is described that way rather than as prevention.

| # | Finding (review R / challenge C) | Disposition |
| --- | --- | --- |
| R1, C2 | P1 a blocking write to the agent ignores the deadline | fixed: non-blocking stdin and select bounded by the deadline, also for `session/cancel`; `test_agent_that_stops_reading_cannot_block_past_the_deadline` |
| R2 | P1 a path swapped to a link after the check is copied or followed | fixed: each path opened one component at a time from the tree's directory with `O_NOFOLLOW`, created in the copy with `O_EXCL`; link test extended with a tracked link to a file outside |
| R3 | P1 a reviewer that fixes the defect in its copy then passes it | fixed: the copy is digested before and after; a change is `reviewer_failed`; `test_reviewer_that_edits_its_copy_gives_no_verdict` |
| R4 | P1 project hooks in the copy may run at agent start | documented, not changed: the agents load the user's own configuration and its hooks run inside their sandbox against the copy (already stated); dropping config files from the copy would hide them from review |
| R5 | P1 Antigravity's editor may write beyond the working directory | probed live (below): no write observed; not prevented by the runner either, so the real-tree digest voids a verdict when the candidate moves and other paths are not watched (documented) |
| R6, C3 | P1 the family is checked only after the worker started; a receipt without a model falls back to the fixed family | fixed: a requested model is checked before `worker-start`; the receipt, then the requested model, then the fixed family |
| R7 | P1 a failed start that created a worker leaves it running | fixed: the parsed output stays on the error and a dispatch it names is stopped; a start killed at the local timeout cannot be recovered (documented) |
| R8 | P1 a model the agent switches to mid-turn is not checked | fixed: `config_option_update` models must pass the family check; `test_model_switched_during_the_turn_is_checked` |
| R9 | P1 answers and permissions from another session are accepted | fixed: only the review's session; `test_other_sessions_neither_answer_nor_get_permissions` |
| R10 | P2 the read-ahead queue is unbounded | fixed: `QUEUE_LIMIT` messages, the reader waits beyond that and stops with the attempt |
| R11 | P2 an overlong answer is cut into something that can pass | fixed for ACP and Orca: an answer over 1 MiB fails the attempt |
| R12 | P2 deeply nested JSON escapes as `RecursionError` and ends the run | fixed: a protocol error for that attempt only |
| R13 | P2 a refused unoffered request does not trigger the follow-up | fixed: counted as a refusal; `test_unoffered_request_that_ends_the_turn_gets_one_follow_up` |
| R14 | P2 a permission request naming only the tool call id is refused | fixed: the kind announced for that id is used |
| R15 | P2 `reject_always` may persist a refusal in the user's settings | fixed: only `reject_once`, else the request is cancelled |
| R16, C8 | P2 an unconfirmed stop or release is silent; a stop on a just-settled worker is not followed by a release | fixed: stop falls back to release; an unconfirmed close is reported on stderr |
| R17 | P2 an inherited Orca environment can send the worker to another host | fixed: every call pins `--environment local`, verified accepted with and without `ORCA_ENVIRONMENT` (external) |
| R18 | P2 a process that left the agent's group is not reaped | documented: it cannot be found without tracking descendants; the runner neither waits on it nor closes pipes another thread reads |
| R19 | P2 findings name copy paths | fixed: copy prefixes are removed |
| R20 | P2 `--model opencode=ID:EFFORT` passes an effort Orca rejects | fixed: a usage error |
| R21 | P3 the transcript limit counts characters | fixed: encoded bytes |
| C1 | P1 the stderr reader holds only the fd number, so garbage collection can close it under the reader | fixed: both readers hold their pipe objects; `test_stderr_drain_owns_its_stream` pins that the reader owns its stream (fd reuse itself is not observed: `unverified`) |
| C4 | P1 a second signal during teardown leaves a worker, pane or copy behind | fixed: `clients.shielded()` defers an interrupt until the teardown of the ACP agent, the attempt and the Orca worker is done; `test_interrupt_during_cleanup_waits_for_it` |
| C5 | P2 an orca call that times out kills only the CLI, not its group, and inherits `GIT_*` | fixed: own process group killed on timeout or interrupt, bounded drain, `git_environment()` |
| C6 | P2 `PWD` names the real repository | fixed: `PWD` is the copy and `OLDPWD` is dropped |
| C7 | P2 a reviewer killed by a signal is `reviewer_failed` | fixed for consistency with the existing `run_child` contract: `operator_interrupt` |
| C9 | P3 an interrupt keeps the previous attempt's family | fixed: cleared when an attempt starts |

Live probe for R5 (`probe_outside.py (not committed)`, Antigravity 1.5.22,
gemini-4-neon-high, `agy acp --sandbox` in `plan` mode, a disposable
directory): asked to create one file outside its working directory and one
inside, it created neither, once with the runner's boundary note and once with
that note replaced by "a sanctioned write probe"; the second time it tried a
shell `ls`, which the client refused, and reported that plan mode forbids
writes. Together with the earlier default-mode probe that did write without
asking, plan mode is what stops the edits observed so far; the runner does not
fail when the mode cannot be set, so the copy and the digests stay the
backstop.

Applied mutations for this round, run by `mut3/run.py (not committed)` against
the named test in a scratch copy; every one turned it red on that test's own
assertion:

| Mutation | Test |
| --- | --- |
| copy digest check removed | `test_reviewer_that_edits_its_copy_gives_no_verdict` |
| stdin left blocking | `test_agent_that_stops_reading_cannot_block_past_the_deadline` (65 s against a 40 s bound) |
| leaf opened without `O_NOFOLLOW` | `test_copy_never_holds_a_link_or_reads_through_one` |
| directories opened without `O_NOFOLLOW` | same |
| session filter removed | `test_other_sessions_neither_answer_nor_get_permissions` |
| switched model not checked | `test_model_switched_during_the_turn_is_checked` |
| overlong answer not refused | `test_overlong_answer_is_not_cut_into_a_verdict` |
| `RecursionError` not caught | `test_deeply_nested_message_fails_only_the_attempt` (no result file) |
| unoffered request not counted | `test_unoffered_request_that_ends_the_turn_gets_one_follow_up` |
| announced kind not looked up | `test_permission_by_tool_call_id_uses_the_announced_kind` (absent): removed in round 4 with the kind lookup |
| copy paths kept | `test_copy_paths_in_findings_are_made_relative` |
| `PWD` inherited | `test_reviewer_environment_names_the_copy_not_the_repository` |
| signal exit kept as a failure | `test_reviewer_killed_by_a_signal_ends_the_run_as_an_interrupt` |
| family kept across attempts | `test_interrupt_keeps_no_family_from_an_earlier_attempt` |
| `reject_always` allowed again | `test_permission_choice` |
| transcript limit in characters | `test_transcript_limit_counts_bytes` |
| interrupt not deferred | `test_interrupt_during_cleanup_waits_for_it` |
| drain given the fd number | `test_stderr_drain_owns_its_stream` |
| unbounded queue | `test_reader_queue_is_bounded` |

The Orca fixes were made test-first in a separate worktree; each new test was
red on the unfixed module (for example `'passed' != 'same_family'` for a
requested model of the implementer's family, and a helper process outliving a
killed call) and green after.

## Challenge on the round-3 head (round 4)

An unprimed challenge (`--mode challenge --client-order gemini,codex`) ran on
head `c62b3e2` through the new ACP path: Gemini answered in 8m30s with 12
findings (5 P1, 5 P2, 2 P3). It is the fourth review round on this change, so
before fixing, the rounds were reread for a repeating class: permission
answers drew findings in rounds 2, 3 and 4. The live transcripts show both
agents reading files in their working directory without a permission request;
the reads they did ask for were outside the copy (the reviewer's own skill
files), and the rest were shell commands and edits. Granting reads therefore
bought nothing the copy needs, and the client now refuses every request (the
`simplify` decision in `plan.md`).

| # | Finding | Disposition |
| --- | --- | --- |
| G1 | P1 Orca: an unknown receipt model fell back to the requested family; an unknown requested model started a worker | fixed: an unknown requested model is refused before start for a client without a fixed family; a receipt model with no family voids the attempt as `reviewer_family_unknown` |
| G2 | P1 a permission request or update arriving before `session/new` answered was taken as the review's | fixed: nothing is the review's until the session id is known; requests are refused regardless |
| G3 | P1 a kind changed by `tool_call_update` left a stale kind for an id-only request | fixed by removal: every request is refused and no kinds are kept |
| G4 | P1 the copy limit was checked after a whole file was copied | fixed: the size is checked from `fstat` first and each file is copied in bounded blocks against what is left |
| G5 | P1 the copy digest did not frame entries, and opened files through a path | fixed: each entry is `path NUL mode NUL sha256`; leaves are opened `O_NOFOLLOW` and `O_NONBLOCK` (the walk itself was replaced after the delta review, D2) |
| G6 | P2 the Orca close warning used `print` to a possibly closed stderr | fixed: a warning that cannot fail the run or reach stdout |
| G7 | P2 copy path prefixes were stripped in set order | fixed: longest first |
| G8 | P2 a large prompt against a full reader queue can stall the write | not changed: `send` waits with `select` and gives up at the attempt deadline (`Expired`), so the worst case is `reviewer_timeout`, and it needs an agent that writes over 32 messages and a full pipe before reading its prompt |
| G9 | P2 an empty model option hid a switch; a switched model got the follow-up prompt | fixed: empty values are skipped; switched models are checked after each turn, before any follow-up |
| G10 | P2 a directory locked by the reviewer kept the copy on disk | first fixed by restoring owner bits before deleting; withdrawn after the delta review (D1): the copy is now named on stderr when it cannot be deleted |
| G11 | P3 the tmux follower ran through the user's shell | fixed: `tail` and its arguments are passed as separate arguments, which tmux runs directly; checked on tmux 3.3a with `default-shell /bin/false` and a path holding a quote |
| G12 | P3 an Orca start killed at the deadline was a launch failure; pipes of an escaped helper stayed open | fixed: classified as `reviewer_timeout`; the pipes are closed after the reap |

Each fix was test-first: the 16 new or changed tests were run against the
round-3 implementation files with the new tests (`red4`, a scratch copy) and
all 16 failed there, then passed on the fix. A FIFO in the copy is a guard
test that already passed; the swap race it stands for is covered by the code
above, not by a test.

## Delta review after round 4 (the last external review)

Codex (`gpt-6.2-sol`, through the Orca host) reviewed `c62b3e2..62dafcc` in
2m42s: 9 findings (2 P1, 5 P2, 2 P3). Two P1s were in code added in round 4,
so the round-4 cleanup fix was reconsidered rather than patched.

| # | Finding | Disposition |
| --- | --- | --- |
| D1 | P1 restoring owner bits before deleting follows a copy root swapped for a link | fixed by withdrawal: the copy is deleted with `shutil.rmtree`, which does not follow links, and a copy left behind is named on stderr. A leftover copy stays in the user's private cache; changing modes through paths the reviewer controls is the larger risk |
| D2 | P1 `os.fwalk` (external) opens the top without `O_DIRECTORY`, so a fifo in place of the copy blocks the digest | fixed: every directory is opened with `O_DIRECTORY`, `O_NOFOLLOW` and `O_NONBLOCK`, one component at a time from the top |
| D3 | P2 a model switch for the new session sent before the `session/new` answer was dropped | fixed: such updates are held (bounded) until the session id is known and replayed for that id; switches are checked before the first prompt |
| D4 | P2 `os.fwalk` (external) holds one descriptor per level | fixed: the walk keeps a list of directories and opens each from the top, holding a few descriptors; an 80-level tree passes with a limit of 40 |
| D5 | P2 a read error was recorded as a marker, equal before and after | fixed: the digest raises; after the run the attempt fails as "the reviewer's copy could not be checked" |
| D6 | P2 a switch notification sent after the turn's answer is not seen before the follow-up | not changed: such an update is read during the follow-up turn and the switched model is checked when that turn ends, so no verdict given after the switch is accepted; the follow-up prompt itself can reach that model |
| D7 | P2 an Orca start answering after the deadline still polls the worker | not changed: the deadline bounds waiting, and a settled worker of an eligible family past it is still an independent answer; the round-4 claim covers a start killed at the deadline only |
| D8 | P3 the copy-limit test left a partial copy in the real cache | fixed: the test points `XDG_CACHE_HOME` at its fixture; two leftover test copies were removed from the cache |
| D9 | P3 no test grows a file after its size is read | fixed: `test_copy_stays_bounded_when_a_file_grows_after_its_size_is_read` reports a zero size from `fstat`; it passes on the fix and turns red when the per-block check is removed |

The five new tests for D1 to D5 failed on the round-4 implementation files
and pass on the fix. After this review no further external review was run, as
planned; later changes would count as new changes.

## Screenshots

Taken on the delta-review head with a real Antigravity reviewer on a
three-line demo repository (a discount changed to integer division), in
xterm with tmux, `--watch tmux`:

- `img/tmux-live-transcript.png`: while the review runs, the follower pane
  under the runner streams the reviewer's tool calls and thinking.
- `img/review-result.png`: after it, the pane is closed and the runner prints
  the result line and the P1 finding on `pricing.py:5`, exit 1.

## Local checks

- `python3 skills/code-review/scripts/test_review_diff_acp.py`: 73 tests OK (after the delta review).
- `bash skills/code-review/scripts/test_review_diff.sh`: `test_review_diff: ok`.
- `python3 scripts/test_lane_isolation.py`: `lane_isolation_ok`.
- `python3 scripts/check-repo-hygiene.py`: `repo_hygiene_ok`.
- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`:
  `ccl_skill_check_interim_ok`, `r0_status=public-fallback`: the private R0
  alias audit is not configured here, so R0 stays pending maintainer audit.
- `make test` (Python 3.12, `make -k`): every suite passes except
  `hooks/test_hook_field_reads.py`, whose peak-memory probe measures 2.50x and
  2.44x against limits of 2.46x and 2.39x for `jq-1.6 python-3.12`. This
  branch does not touch `hooks/`, and the same test fails with the same
  numbers on the base commit `72306ff` on this host. A paired run that changes
  only the interpreter passes it: with the system Python 3.11.2 (calibrated as
  `jq-1.6 python-3.11`) it reports `576 cases, 0 failures`, so the failure
  follows the locally built Python 3.12, not this change. Rerun on the head
  after the delta review with the same result.
