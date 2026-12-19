# Validation — review agents

## RED baseline

- Recorded incident: a dsh worker whose account had no balance kept answering
  `state: ready` in `worker-show` while its escalation carried
  `error: Insufficient Balance`. The wait was ended by hand.
- `python3 skills/code-review/scripts/test_review_agents.py` before
  `review_agents.py` existed: ModuleNotFoundError. After: passes.
- The cases added for the review findings below: 11 red on the candidate that
  was reviewed (28 tests, 9 failures and 2 errors) plus the release of an
  already failed worker; 28 pass after the fixes.

## Live run

`review_diff.py --client-order grok,codex,gemini` with a user config that sets
the Orca host, against real Orca workers (`live-orca-review-codex.json`):

- Grok refused its model. The runner moved on after 15 s and stored
  `(orca, grok, <model>, model)` for 24 h; file mode 0600.
- Codex answered in 3 min 28 s with 13 findings; its worker was released.
- The failed Grok worker's tab stayed open: `worker-stop` had answered
  `alreadySettled: true, processAction: none`. `worker-release` closed it. The
  runner now releases such a worker.

This run is not the lane's review pass: an Orca worker's reads are not visible
to the runner.

## Dispositions of the live review

| # | Finding | Verdict | Proof |
| --- | --- | --- | --- |
| 1 | `@` refusal checked by the user's name, not the client | fixed | superseded: such an agent is refused, `test_bad_settings_are_refused_and_named` |
| 2 | default family looked up by the user's name | fixed | same case |
| 3 | dsh believed with a model of another family | fixed | `test_dsh_with_a_model_of_another_family_is_refused` |
| 4 | a repeated JSON key drops `ask_first` | fixed | `test_a_repeated_key_is_refused_so_none_is_dropped` |
| 5 | a declaration covered an unrecognized receipt although the requested model was known | fixed | `test_a_declared_family_never_covers_for_a_receipt_that_contradicts_the_model` |
| 6 | cooldown keyed by the requested model | not changed | selection knows only the request before a start; limit in the plan, section 3 |
| 7 | start error read from stderr only | fixed | `test_only_the_fields_that_name_the_error_count`, `test_a_refused_start_is_remembered_until_the_setting_changes` |
| 8 | a bare number or word classified as quota or login | fixed | `test_classify` |
| 9 | other workers' mail could push the error out of the window | fixed | coordinator mailbox only; asserted in `test_an_error_of_another_dispatch_is_ignored` |
| 10 | a row with a bad time ends the run | fixed | `test_a_row_that_holds_no_usable_time_is_ignored` |
| 11 | the other-dispatch case never read the mailbox | fixed | same case as 9, red before the fixture change |
| 12 | effort for an OpenCode agent of one's own not refused on the command line | fixed | same case as 1 |
| 13 | the missing-receipt case failed on the wrong module | fixed | `test_review_diff.sh` copies `review_agents.py` |

## Review 1 and challenge 1

`review-1-codex.json` (22 findings) and `challenge-1-codex.json` (10), both on
`b1337b82` through the lane wrapper. Three classes recurred from the live
review: aliases of built-in clients, declared families, and wording taken for a
provider error. Each got a smaller design instead of another check (plan,
sections 1 and 3): such aliases and a declared family on a built-in client are
refused, every cooldown is one hour, and only the fields of Orca's answer that
name the error are read. A start refused by Orca was sampled first: its error
is in `result.lastError`, not in `error.message`.

| Finding | Verdict | Proof |
| --- | --- | --- |
| R: hygiene fixture lacks the new module | fixed | `scripts/test_check_repo_hygiene.py` |
| R, C: consent walked around through an alias | fixed by refusing the alias | `test_bad_settings_are_refused_and_named` |
| R, C: declared family over a built-in client's model | fixed by refusing it | same |
| R: local dsh believed with another family's model | not changed | locally the model is read from the composed config, pinned, and checked in every request, so its family is known, not assumed; the fixed family is for Orca, which reports no model. `test_dsh_packet.py` a11 pins the local rule |
| R, C: a dangling config link read as no config | fixed, special files too | `test_a_lost_link_or_special_file_is_refused_not_read_as_absent` |
| R, C: structured sign-in failure not recognized | fixed | `test_only_the_fields_that_name_the_error_count`, `test_classify` |
| R, C: wording taken for, or missed as, unavailability; text next to the error | fixed | same two cases |
| R: request limit counted as quota for 6 h | fixed: one hour for all | plan, section 3 |
| R: a settled failure loses its reason | fixed: `lastError` of `worker-show` | source |
| R, C: a slow mailbox read eats the attempt | fixed: 5 s bound | `test_a_mailbox_that_hangs_does_not_cost_the_answer` |
| R, C: 200 newer messages hide the error | not changed | needs 200 messages to one coordinator within 6 s, and then costs only the old wait |
| R: an escalation `error` that is an object | not changed | every observed escalation carries a string; no adapter is named |
| R: an old success clears a newer failure | fixed | `test_an_answer_clears_only_a_failure_seen_before_its_review_began` |
| C: an old failure recorded after a newer success | accepted | at most one hour; plan, section 3 |
| C: the key ignores the Orca agent | fixed, effort too | `test_a_refused_start_is_remembered_until_the_setting_changes` |
| R: blank or control characters in ids | fixed | `test_bad_settings_are_refused_and_named` |
| R: reading can alter a linked database | fixed for reads: opened read-only | source; the path is the user's own state directory |
| R: suites read the developer's config | fixed | `test_review_reliability.py`, `test_extraction_review_gate.sh` set their own |
| R: start failure and late escalation untested through the runner | fixed | `test_a_refused_start_is_remembered_until_the_setting_changes`, `test_an_error_that_comes_later_in_the_turn_is_seen` |
| R: Orca section out of date | fixed | `diff-first-runner.md` |

Lane suite with `XDG_CONFIG_HOME` pointing at
`{"agents": {"codex": {"ask_first": true}}}`,
`bash skills/skill-extraction-workflow/scripts/test_extraction_review_gate.sh`:
the suite as of `a5692310` exits 1 (its fake reviewer is skipped as
`needs_consent`), the changed one exits 0. A config that only sets the order
does not redden the old suite.

## Delta pass

`delta-1-codex.json`, 18 findings on `2f2da9f2`. The cases added for them, run
on that commit: 14 failures, and the pipe case hangs (stopped after 60 s). On
the fixed tree all 38 tests pass.

| Finding | Verdict | Proof (`test_review_agents.py` unless named) |
| --- | --- | --- |
| an unsearchable config directory read as no config | fixed | `test_a_directory_that_cannot_be_searched_is_refused` |
| two own names of one Orca agent, one `ask_first` | fixed | `test_consent_covers_every_name_of_one_orca_agent` |
| another spelling of a built-in's Orca agent | fixed: lower-case ids only | `test_bad_settings_are_refused_and_named` |
| sign-in prompt after the start not remembered | fixed | `test_a_worker_waiting_for_a_sign_in_is_remembered` |
| a slow mailbox read in a short attempt | fixed: at most a quarter of the time left | source |
| settled failure without `lastError` | fixed: the mailbox is read | source |
| refusal that arrives in the teardown reserve | fixed: classified before the timeout | source |
| availability not rechecked between attempts | not changed | costs one failed start in the run that overlaps the failure |
| built-in key not the Orca agent | fixed | `test_the_key_names_the_orca_agent_the_model_and_the_effort` |
| wording missed, or taken for unavailability | fixed | `test_classify` |
| same-second clear | fixed | `test_a_failure_later_in_the_same_second_stays` |
| a pipe as the store | fixed | `test_a_store_path_that_is_a_pipe_is_not_opened` |
| unknown reason shown, unencodable key | fixed | `test_an_unknown_reason_or_key_is_no_reason_and_no_error` |
| local dsh rule untested | not applicable | the local rule is unchanged, see above |
| key parts untested | fixed | `test_the_key_names_the_orca_agent_the_model_and_the_effort` |
| suite missing from affected-test routing | fixed | `scripts/select-affected-tests.py` |

## Second delta pass

`delta-2-codex.json`, 14 findings on `9447935d` against `2f2da9f2`. The cases
added for them fail on that commit (14 in `test_review_agents.py`, one in
`test_review_diff.sh`) and pass on the fixed tree.

| Finding | Verdict | Proof (`test_review_agents.py` unless named) |
| --- | --- | --- |
| P1: local dsh passes although the answer names another model family | fixed; the same gap is on `a5692310`, where only the packet path checked it. Both now use one check | `test_review_diff.sh`, modes `servedother` and `servedsame` |
| no status check between the last mailbox read and the deadline | fixed: a second is kept for one | `test_the_state_is_read_once_more_before_time_runs_out` |
| a shortened mailbox read loses a slow escalation | not changed | only in the last 20 s of an attempt; costs that attempt's wait and one more start |
| `--allow` covers one name, `ask_first` all | fixed: both cover the Orca agent | `test_consent_covers_every_name_of_one_orca_agent` |
| whole-second times in an older store ignored | fixed | `test_a_whole_second_is_a_time_whatever_the_column_type` |
| wording: invalid model, `serverless`, exhausted retries, `ERR_RATE_LIMIT` | fixed, see the third pass | `test_classify` |
| Orca agent ids limited to 32 characters | fixed | `test_an_orca_agent_id_may_be_longer_than_a_name` |
| an unpaired surrogate in a model id or an error loses the answer | fixed: written as its escape | `test_text_no_encoding_takes_does_not_lose_the_answer` |
| the store writes to a path that is no regular file | fixed | `test_nothing_is_written_to_a_path_that_is_no_regular_file` |
| settled failure and late refusal proven by source only | fixed: tested on a simulated clock | `WorkerTests` |

## Third delta pass

`delta-3-codex.json` on `067de9e8` against `9447935d`: the P1 is closed, no P0
or P1 is left, 9 P2 and 2 P3. The wording cases added for it were red on that
commit. These last fixes are proven by tests; no further external pass.

| Finding | Verdict | Proof |
| --- | --- | --- |
| wording: ids with `_`, quotas with punctuation, two error fields, invalid model input | fixed: the text is matched as written, no `_` is replaced | `test_classify` |
| only a DeepSeek pin tested | fixed | `DshModelTests` |
| duplicate model keys in a local dsh record | not applicable | dsh writes the record with `JSON.stringify`, which emits no key twice; the model cannot write it |
| an answer in the last second of an attempt | accepted | up to one second of the attempt; before, up to two |
| a slow mailbox in an eight-second attempt | accepted | the default attempt is 900 s; there each read has 5 s |
| keys of an older store | not applicable | no release wrote such a store |
| the store path swapped between two checks | not changed | the user's own state directory |

## Growing wait

Changed after the third delta pass, on the user's decision: 5, 10, 15, 30 and
60 minutes in place of one hour (plan, section 3). Where the tables above say
one hour, this holds now. The first cases for it in `AvailabilityTests` fail
on `2be9c2bd` (8 failures); all pass on the changed tree.

Reviewed as a change of its own against `2be9c2bd`: `wait-review-codex.json`
(6 findings), `wait-challenge-codex.json` (5), `wait-delta-codex.json` (4). No
P0 or P1. The first two found the same weakness twice: the time was read before
the store was held, and one SQL statement repaired the order. The design was
replaced: the time, the old row and the new wait are now handled while the
store is held. Fixes after the delta pass are proven by tests only.

| Finding | Verdict | Proof (`AvailabilityTests`) |
| --- | --- | --- |
| parallel failures written out of order shorten, lengthen or relabel the wait | fixed by the new design | `test_a_failure_is_judged_once_the_store_is_held`, `test_parallel_failures_count_once_in_the_order_they_are_written` |
| `ON CONFLICT` needs a newer SQLite | fixed: not used | source |
| a fraction under a day starts over | fixed | `test_a_day_without_a_failure_starts_over` |
| a damaged row decides the wait | fixed | `test_a_row_ahead_of_the_clock_or_with_an_odd_wait_starts_over` |
| clock set back by less than the wait | fixed | `test_a_clock_set_back_within_the_wait_starts_over` |
| an answer leaves a row ahead of the clock | fixed | `test_an_answer_clears_a_failure_ahead_of_the_clock` |
| a retry late in a longer wait untested | fixed | `test_a_failure_during_the_wait_restarts_it_and_does_not_lengthen_it` |
| a row that is not valid UTF-8 blocks recording | not changed | the module writes no such text; the run warns and goes on |

## Suite failures not caused by this change

- `scripts/test_install_status.py` (one case) also failed on `a5692310` where
  the host puts a wrapper for `rm` first on `PATH`: the wrapper runs the next
  `rm` on `PATH`, which was the case's own fake, and the two called each other
  until the timeout. The fake now hands over with the original `PATH`.
- The dsh cases of `test_review_diff.sh` fail when `python3` is a virtual
  environment's: the suite links it into its own directory, where it no longer
  finds PyYAML. They pass with an interpreter that has PyYAML installed.

## dsh family fix

On the Orca host dsh was counted as DeepSeek by its name when no model was
requested or reported; the run now takes the family only from such a model.
Charter and scope: `../dsh-family-fix.md`.

- RED: with the test changed first, `python3 skills/code-review/scripts/test_review_agents.py -k dsh` failed in `test_dsh_is_never_credited_a_family_by_its_name_alone` with `AssertionError: 'passed' != 'reviewer_family_unknown'`.
- GREEN: after the fix `python3 skills/code-review/scripts/test_review_agents.py` printed `OK`.
- `test_ask_first_needs_allow_even_when_the_order_names_it` asserted `family_source=client`; its receipt now reports `deepseek-v4.1` and it asserts `reported`, so it tests consent only.
- Source: a same-family (Claude) challenge raised it; checked against `test_dsh_packet.py` a11 and the `reviewer_identity.py` docstring. Its other finding, a P3 on the failure classifier, is not changed: whether Orca's `waitingOnHuman` text can quote the candidate cannot be checked here, so the independent review decides it.
- Independent review not run here. attempted: `python3 skills/code-review/scripts/review_diff.py --cwd "$PWD" --base origin/main --implementer-family claude --intent "dsh on the Orca host is never credited a model family by its client name alone"` rc=2, `no_eligible_reviewer`: claude is the implementer's family and codex, gemini, grok, kimi and opencode are not installed. Run the review and challenge on a machine with another family's client and add the results here.

## Review findings fix

The independent review and challenge of the sync and the dsh fix ran on another
machine with Codex, a client of another family: `sync-review.json` (exit 1, 13
findings) and `sync-challenge.json` (exit 1, 4 findings, one shared with the
review). The challenge's candidate also held the uncommitted `sync-review.json`.
Charter and scope: `../review-findings-fix.md`. Each finding was first
reproduced by a test written before its fix.

Dispositions:

- P1 `review_agents.py:107`, a linked config directory whose target is gone read as no config: fixed. `load_config` refuses a path under a link to nothing. RED: `test_a_directory_link_to_nothing_is_refused_not_read_as_absent` failed with `ConfigError not raised`.
- P2 `reviewer_identity.py:101` and challenge P2 `review_diff_orca.py:398`, dsh credited or refused by its client name: fixed by removing `CLIENT_FAMILY` (absent); `reviewer_identity.py` and its test are back to `main`, with dsh added to the clients that have no family of their own. dsh is judged by its model like any client, and with no model its snapshot is the runtime marker, so a failed start records no family. RED, the new tests run against the code of `f051d966`: `test_dsh_is_judged_by_the_model_it_runs` failed with `('inconclusive', '') != ('passed', 'qwen')`, `test_dsh_with_a_model_of_another_family_reviews` with `'' != 'dsh'`. `test_dsh_is_skipped_for_a_deepseek_implementer` and `test_dsh_with_a_model_of_another_family_is_refused` asserted the removed rule and were replaced.
- P2 `review_diff_clients.py:370` (review and challenge), a second name of the same agent started after the first had just been cooled down: fixed. `run_attempts` checks the cooldown again before every attempt after the first and adds the skip to the result. RED: `test_a_second_name_of_an_agent_that_just_failed_is_not_started` failed with `['x', 'x', 'codex'] != ['x', 'codex']`.
- P2 `review_diff_orca.py:490`, a worker that settled during a late mailbox read was timed out unseen: fixed. A mailbox read starts only when it can end (`MAIL_FLOOR`) before the last poll, which keeps its `LAST_LOOK`. RED: `test_the_state_is_read_again_after_a_late_mailbox_read` failed with `('timeout', '') != ('ran', 'No findings.')`.
- P2 `review_diff_orca.py:489`, a worker settling within the last second is timed out: not changed. `call()` grants every Orca call at least one second, so a poll later than `LAST_LOOK` before the deadline could run past it into the teardown reserve; the first fix (a final look 0.25 s before the deadline) did exactly that and was withdrawn after the delta review below. `test_the_last_poll_is_one_call_floor_before_the_deadline` pins both sides.
- P2 `review_agents.py:46`, `:43` and challenge P2 `:186` / P3 `:43`, request errors, quota-check failures and quoted paths classified as unavailability: fixed. `unsupported model parameter`, `model file` and `model endpoint` no longer name a missing model; `quota check`/`quota lookup` and `retries exhausted` no longer name a spent quota; paths and file names with an extension are removed before matching, versions such as `gpt-4.1` kept. RED: 8 new `test_classify` cases failed (for example `'login' != None` for `permission denied: docs/unauthorized.md`).
- P2 `review_agents.py:203`, a linked store path written through to another database: fixed. A store path that is a link is neither read nor written, and the file is created with `O_NOFOLLOW`. RED: `test_a_store_path_that_is_a_link_is_neither_read_nor_written` failed with `('quota', …) is not None`.
- P3 `review_diff_orca.py:574`, the text of a human wait classified as a failure: fixed. Only Orca's reason code (lower-case letters, digits and `-`, before ` (via `) is classified; `agent-sign-in-prompt` still cools the agent down. RED: `test_the_text_of_a_prompt_is_not_read_as_a_failure` failed with `'inconclusive' != 'passed'`.
- P3 `test_review_diff.sh:467`, no local dsh fixture pinned to another family: added `dshqwen` (a `qwen3-max` profile reviews a DeepSeek implementer's change) and `dshqwenserved` (the same profile answered by `deepseek-v4.1` is `turn_incomplete`). These guard current behavior; there was no defect to turn red.
- P3 `release-notes-0.23.1.md:10`: fixed; the note now says dsh's family is that of its model.
- P2 `review_diff_orca.py:526`, a slow escalation lost in a short attempt: not changed. The mailbox read gets a quarter of the time left, at most `MAIL_TIMEOUT` (5 s); the reviewed case is an 8 s attempt, and the default attempt is 900 s, where the read gets the full 5 s on every third poll. A settled failure without its error still reads the mailbox once more.
- P3 `review_diff_orca.py:525`, an escalation pushed out of the newest 200 messages: not changed. Only the coordinator's mailbox is read, and the loss costs the early exit and the cooldown, not the verdict: the worker still times out or settles.

### Delta review of the fixes

`fix-review.json` (exit 1, 9 findings) and `fix-challenge.json` (exit 1, 8
findings), Codex on another machine, base `f051d966`, head `3f6f6666`, clean
tree. Dispositions:

- Review P2 and challenge P1 `review_diff_orca.py:494`, the final look could end up to a second past the polling deadline: fixed by withdrawing it (see P2 `:489` above). Review P3 `test_review_agents.py:423`: the timing tests now record when each `worker-show` and `inbox` call starts and when the attempt ends. RED: `test_a_worker_that_never_finishes_still_times_out_by_the_deadline` failed with `6.25 not less than or equal to 6`.
- Review and challenge P2 `review_agents.py:58`/`:194`, removing every token with a slash lost real errors (`Model openai/gpt-4.1 not found`, `Insufficient balance/credits`, `HTTP 401/Unauthorized`), and review P2 / challenge P2 `:58`, a quoted path with spaces and long or upper-case extensions still counted: fixed. Nothing is removed any more; a match is ignored only when the word it starts or ends in is a file name (an extension of up to 10 letters in one case, or a path start) or it lies in a quoted path: one word holding a separator or naming a file, or a first word holding a separator or starting like a path and a last word naming a file, never a span with a URL. RED: 7 new `test_classify` cases failed. A self-review then found that a quoted error message holding a URL (`{"error": "Insufficient balance. Top up at https://…/billing"}`) was read as a path; 3 more cases failed before the span rule was narrowed to the form above.
- Review P2 and challenge P1 `review_agents.py:58`, scanning a long token was quadratic: fixed. Only the first and last `CLASSIFY_CHARS` (4,000) characters are read and no pattern scans unbounded. RED: `test_a_long_error_is_classified_in_bounded_time` failed with `26.72156565899968 not less than 0.5`.
- Review P2 `review_agents.py:48` and challenge P2 `:46`, `:44`, request, file and quota-check errors through the other alternatives: fixed. RED: `Model parameter is not supported`, `Invalid model endpoint`, `Invalid model file format`, `Unsupported model parameter is not supported`, `Retries exhausted during quota check` and `Deadline exceeded during quota lookup` each failed.
- Challenge P2 `review_diff.py:688`, the second name started again when the store could not be written: fixed. `Gate` keeps this run's failures in memory as well. RED: `test_a_second_name_is_skipped_even_when_the_store_cannot_be_written` failed with `['x', 'x', 'codex'] != ['x', 'codex']`.
- Review P3 `review_diff_orca.py:580`, a code-shaped prompt such as `usage-limit` was classified: fixed. Only a code ending in `-prompt`, Orca's form, is classified. RED: `test_a_prompt_code_that_is_not_orcas_is_not_read_as_a_failure` failed with `'inconclusive' != 'passed'`.
- Review P3 `test_review_agents.py:523`, no test of a dsh whose start fails: added `test_a_dsh_that_fails_to_start_is_credited_no_family`. It passes on `3f6f6666` and fails on `f051d966` with `'deepseek' != ''`.
- Challenge P1 `review_agents.py:214`, a link swapped in between the link check and SQLite's open: not changed. The store's directory is created private (0700); a process that can swap files in it runs as the user and could write the target database directly. The check guards a link that is already there, such as one a dotfile manager made.

### Second delta review

`fix2-review.json` (exit 1, 10 findings) and `fix2-challenge.json` (exit 1, 6
findings), Codex on another machine, base `8048c40c`, head `830a8ad3`, clean
tree. The classifier drew findings for a third round in a row, each fix
opening a neighbouring case, so its file-name rule was narrowed rather than
extended: only the characters right beside a match decide (an extension after
it, or a separator before it and a separator or dot after it). Whole words,
quoted spans and neighbouring JSON fields no longer count.

- Review and challenge P2 `review_agents.py:223`/`:214`/`:215`, JSON fields, a quoted HTTP status line and a quoted slashed code hid real errors: fixed by the narrowed rule. RED: 4 `test_classify` cases failed (for example `None != 'login'` for `{"url":"https://example.com", "message":"Unauthorized","type":"auth.failed"}`).
- Review P2 `review_agents.py:221`, `Model /srv/model.gguf not found` named a missing model: fixed; the model alternative takes no identifier that starts like a path. RED: 2 cases failed with `'model' != None`.
- Review P2 and challenge P2 `review_agents.py:205`, `docs/unauthorized.md:42:1` and `docs/unauthorized/test`: fixed by the narrowed rule. RED: 3 cases failed with `'login' != None`.
- Review P2 `review_agents.py:48`, `Model parametric not found` was no longer a missing model, and challenge P2 `:48`, `Invalid model request is not supported` was one: fixed; the exclusion names `param`, `parameter(s)`, `request`, `response`, `input`, `output` and `config` only. RED: both cases failed.
- Review P3 `review_agents.py:232`, a status matched across the two halves of a long error: fixed; each half is scanned on its own. RED: the case failed with `'rate_limit' != None`.
- Review P2 and challenge P1 `review_diff_orca.py:465`/`:495`, a poll started after `deadline - LAST_LOOK` when the start returned late or a sleep overran: fixed. No Orca call starts after that point, and each sleep ends `WAKE_EARLY` (0.1 s) before it. RED: `test_no_orca_call_starts_after_the_last_poll` failed in all three subtests (a show at 5.5, 5.1 and 5.3 s).
- Review P2 and challenge P1 `review_diff_orca.py:481`, the settled-failure mailbox read was not bounded: fixed; it starts only with `MAIL_FLOOR` left before the deadline. RED: `test_a_late_settled_failure_does_not_read_the_mailbox_past_the_deadline` failed with an `inbox` at 5.3 s.
- Self-review, same class as the two above: a worker parked on a prompt could have its terminal read near the deadline. Fixed; that read also needs `MAIL_FLOOR` left. RED: `test_a_late_wait_does_not_read_the_terminal_past_the_deadline` failed with a `worker-read` at 4.9 s.
- Review P3 `review_diff.py:1094`, `--ignore-cooldown` also ignored a failure seen in the same run: fixed. RED: `test_ignore_cooldown_does_not_ignore_a_failure_in_this_run` failed with `['x', 'x', 'codex'] != ['x', 'codex']`.
- Not changed: a quoted path with spaces (`"docs/my unauthorized notes.md"`) is classified again, which the first delta review had asked to exclude. Telling it from a quoted provider message needs the quotes parsed, which is what three rounds of findings came from; a misreading costs a pass-over of 5 minutes at first, and `--ignore-cooldown`. `review-agents.md` says so.

### Third delta review

`fix3-review.json` (exit 1, 5 findings) and `fix3-challenge.json` (exit 1, 4
findings), Codex on another machine, base `08709235`, head `73295caa`, clean
tree, no P1. The adjacency rule of the previous round dropped cases the round
before had covered, so the file test now looks at the whole path word around
a match (letters, digits and `._-/\:~`): it is a file path when, without a
trailing `.` or `:line`, it ends in an extension, starts like a path, or holds
two separators.

- Review and challenge P2 `review_agents.py:201`, `cannot read '/srv/x/unauthorized'` was a login failure again, and its test had been removed: fixed; the case is back in `test_classify`. RED: `'login' != None`.
- Review and challenge P2 `review_agents.py:199`/`:201`, `./rate_limit_exceeded.json`, `tests/rate_limit_exceeded.json` and `docs/unauthorized-test.md` counted: fixed. RED: 3 cases failed.
- Review P2 `review_agents.py:201`, `401/Unauthorized.` lost its login classification: fixed; one separator without an extension or a path start is no path. RED: `None != 'login'`.
- Review P2 `review_agents.py:48`, `Invalid model parameter_name is not supported`, and challenge P2 `:48`, `Model "/srv/model.gguf" not found` and `Model C:\weights\model.gguf not found`: fixed; the exclusion takes `parameter_name`, and a path word anywhere in the match voids it. RED: 3 cases failed with `'model' != None`.
- Challenge P2 `review_diff_orca.py:467`, a worker started when no poll could follow (`--timeout 1`): fixed; once the last poll time has passed no worker starts. RED: `test_no_worker_starts_when_no_poll_could_follow` failed with `('timeout', ['worker-start']) != ('timeout', [])`.
- Accepted limit, alongside the quoted path with spaces: a word with one separator and no extension or path start (`docs/unauthorized`) is not taken for a path, since the same shape carries provider codes such as `401/Unauthorized` and `rate_limit_exceeded/retry`. A misreading costs a pass-over of 5 minutes at first, and `--ignore-cooldown`.
- Review P3 `test_review_agents.py:473`, the settled-failure mailbox test did not tell `MAIL_FLOOR` from `LAST_LOOK`: added `test_a_settled_failure_reads_the_mailbox_only_with_mail_floor_left` (1.2 s left). It passes on `73295caa`; it guards the floor.

### Fourth delta review

`fix4-review.json` (exit 1, 5 findings) and `fix4-challenge.json` (exit 1, 5
findings), Codex on another machine, base `4e0fa459`, head `61481f6a`, clean
tree, no P1. Four passes running found file-path cases inside a match, each a
word the rule of the round before had not foreseen. The test now reads only
the words a match starts and ends in, with `:` ending a word, plus the model
id of a missing-model error, which is a file only with an extension or a path
start. Words inside a match, a domain or a qualified model id, no longer void
it.

- Review and challenge P2 `review_agents.py:206`, `Model publishers/google/models/gemini-2.5-pro not found` was no missing model: fixed. RED: `None != 'model'`.
- Review and challenge P2 `review_agents.py:216`, `Quota for api.openai.com exceeded` was no quota failure: fixed. RED: `None != 'quota'`.
- Review P2 `review_agents.py:214`, `HTTP 429:https://api.example.com` and `Unauthorized:https://api.example.com` lost their reasons: fixed; `:` ends a path word. RED: `None != 'rate_limit'` and `None != 'login'`.
- Review P2 `review_agents.py:204`, `docs/unauthorized.md:17-20`, and challenge P2 `:204`, `docs/unauthorized.md~`, counted as login failures: fixed; the line range is split off at `:` and a trailing `~` is dropped. RED: 2 cases failed with `'login' != None`. The added `Model C:\weights\model.gguf~ not found` passed before the fix; it guards the model id.
- Review and challenge P2 `review_diff_orca.py:426`, a Codex hook sync could use up the time before the last poll after the no-start check had passed: fixed; the check runs again after the sync. RED: `test_no_worker_starts_when_the_hook_sync_took_the_last_poll` failed with `AssertionError: an Orca call` (the `worker-start`).
- Not changed, challenge P2 `review_agents.py:48`: `Invalid model "parameter_name" is not supported` and `Invalid model  parameter_name is not supported` (two spaces) stay missing-model errors. A quoted name after `Invalid model` is the model the request named, which is how a provider reports one it lacks, and no provider is known to send the double space. A misreading passes over that one model of that agent for 5 minutes at first; `--ignore-cooldown` undoes it.

### Fifth delta review and the end of the path class

`fix5-review.json` (exit 1, 5 findings) and `fix5-challenge.json` (exit 1, 4
findings), Codex on another machine, base `165e9275`, head `3270116f`, clean
tree, no P1. Every finding was again a file-path case of the failure
classifier, the fifth pass in a row. The predicate is the shape of a file path
in free error text, a vocabulary the runner does not own, so each round met a
shape the rule before had not foreseen.

Decision: narrow, not delete. The need is real: a worker error that quotes a
repository file benched a healthy reviewer before the first fix. The rule keeps
the shape of `3270116f` plus one invariant the classifier owns: the matched
text is masked, so only the text around a match can show a file. The class is
closed on tests and source proof, not on a sixth pass. A misreading in either
direction costs at most one pass-over (5 minutes at first, `--ignore-cooldown`
undoes it) or one attempt at an agent that then fails again.

- Review P2 `review_agents.py:217`, `authentication.failed:invalid credentials` was no login failure: fixed by the mask. RED: `None != 'login'`.
- Review and challenge P2 `review_agents.py:228`, `Model [weights.gguf] not found`, `Model "weights.gguf": not found` and `Model weights.gguf: not found` named a missing model: fixed; brackets, quotes and a `:` around the id are dropped. RED: 3 cases failed with `'model' != None`.
- Review and challenge P2 `review_agents.py:228`, `Model C:/weights/model not found` named a missing model: fixed; a drive letter starts a path with either slash. RED: `'model' != None`.
- Review and challenge P2 `review_agents.py:225`, `Disk quota for /srv/cache exceeded` counted as a provider quota: fixed, and wider than the finding: `Disk quota exceeded` (the file system's own error, which every earlier version also took for a quota) and `exceeded your disk quota` no longer count. RED: 3 cases failed with `'quota' != None`.
- Not changed, accepted limits: a file name holding a `:` (`/srv/fixtures/401:Unauthorized`, `/var/log/2026-01-01T12:33:00-unauthorized`), since the `:` split is what keeps `429:https://...` and `x.md:17-20` right; a path inside a quota phrase without the word disk (`Quota for /srv/cache exceeded`), since a domain sits in the same place in a real quota error. `review-agents.md` names both.
