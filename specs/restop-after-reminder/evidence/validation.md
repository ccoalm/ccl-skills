# Validation: re-stop check after a continuation or decision reminder

Candidate branch `ccoalm/restop-after-reminder`, base `origin/main` `f2bb4d2b`.

## Risk route

`feature-risk-router`: `shared-gate` (the Stop hook verdict for Codex). Required: RED tests, full hooks suites, live host check on Codex and Claude Code, independent review and adversarial challenge through `scripts/extraction_review_gate.sh`, delta pass on later fixes, private R0, review-evidence and shared-surface gates, the repository-gates run steps. Not applicable: `permission-access`, `money-quota`, `data-migration`, `security-review` (no trust boundary or untrusted-input sink changes: the hook reads its own transcript tail as before and adds no new quote source). Stop reasons: none.

## RED on the base hook

`python3 -m unittest hooks.test_proposed_next -k restop` with the new cases and the base `hooks/host-input.py`: 6 run, 5 failed — the Codex continuation case (retry flag `true` and `false`), the Codex decision-recheck case, the Claude-shape case as first written, and the quoted-limit block assertion — each `AssertionError: None != 'block' : {}`. The quiet-only cases passed on the base, as expected for guards.

## Green

- `python3 -m unittest hooks.test_proposed_next -k restop`: 6 tests OK on the final candidate.
- `python3 hooks/test_proposed_next.py`: 121 tests OK (before the quote-exemption removal; rerun recorded below).

## Real-sample replay (private rollout, local only)

The observed Codex rollout, truncated after each stop and fed to `hooks/host-input.py proposed-next` with its real `turn_id` and `stop_hook_active: true`:

| Cut | Expected | First draft | Final candidate |
| --- | --- | --- | --- |
| after the turn-1 re-stop | block once, then quiet | quiet: the re-stop quoted the user's request back and the quote exemption let it pass | block, then quiet |
| after the turn-2 re-stop | block once, then quiet | block, then quiet | block, then quiet |
| before any reminder | quiet | quiet | quiet |

The first-draft row is why the quote exemption was removed.

## Independent review R1 (`review-R1.json`, codex, head `f10d6169`, digest `0ab1c0ea295c`): 9 findings

| Finding | Disposition |
| --- | --- |
| P2 stop scanning at the newest hook prompt | fixed: only the prompts of the latest stop count (scan stops at the reply they answered); test `test_restop_review_edges` (later stop answered another hook → quiet; same-stop prompts → block), RED first |
| P2 verify which hook issued the reminder | fixed with the challenge finding below (run id path plus own reason heads) |
| P2 false-flag retry when the delivery scan overflows | fixed: the overflow branch runs the re-stop check before raising; RED first |
| P2 reserved line beside a declared action | fixed: the reserved pass needs no declared action, as in `delivery_reminder`; RED first |
| P2 preserve the user's scope in the instruction | fixed: "If the step is authorized and runnable, run it now; respect explicit stop, planning-only and status-only requests"; asserted in `assert_restop_reminder` |
| P2 machine-shaped output bypass | fixed: no `machine_artifact` exemption after a reminder (the stop before it was not machine-shaped); RED first |
| P3 cap when claim state is cleared | not adopted: claim-state loss is the existing degradation of `claim_notice`; the re-stop check itself stays quiet once its own prompt is the latest stop's |
| P3 complete record at the start of the window | fixed: read one byte more and drop only a partial first record; RED first (exact 1 MiB window case) |
| P3 tool starts without completion | fixed: `item_started` of a non-message item counts as a tool record; RED first |

## Challenge C1 (`challenge-C1.json`, codex, head `a07aea66`, digest `8e7069ab3196`): 6 findings

| Finding | Disposition |
| --- | --- |
| P2 bound reserved-wait verification to the Stop deadline | not adopted here: the same `reserved_wait` call runs on the first stop of `delivery_reminder` with the same input; its cost bounds belong to that rule, not this change |
| P2 require a reservation, not just matching words | not adopted here: the reserved-quote semantics are the stop-contract round's decision and residual, unchanged by this change |
| P2 verify the issuing hook | fixed: a prompt is this hook's only when its `stop:` run id names the `hooks.json` beside `host-input.py` (real paths compared) and its text starts with one of this hook's reason heads; test with another plugin's `hooks.json` path, RED first |
| P2 spent cleanup masking an overflow | fixed: the re-stop check runs whenever the first-reminder claim is spent or no reminder is due, overflow or not; test with a patched cleanup note; RED shown by a guarded mutation |
| P2 completed in-chat work | first fixed with a `done —` exemption (RED shown by a guarded mutation), then withdrawn after the delta pass below; recorded as a residual: one extra reminder, then the cap ends the turn |
| P3 cap when claim state is cleared | not adopted, as for R1 |

## Delta D1 (`delta-D1.json`, codex, base `a07aea66`, head `528cdbc9`): 5 findings

| Finding | Disposition |
| --- | --- |
| P2 attribute each Stop prompt fragment separately | fixed: every `<hook_prompt>` element of a message is judged alone; test with a foreign prompt and this hook's prompt in one message, RED first |
| P2 decode the run id | fixed: run id path and body are XML-decoded (`html.unescape`) before comparison; same test with an encoded path, RED first |
| P2 require a valid completion label | resolved by withdrawing the `done —` exemption; tests for `done with diagnosis, run the tests` and bare relabels, RED first |
| P2 done label contradicting a pending action | resolved the same way; test for an announced step beside `done —`, RED first |
| P3 non-Stop prompt test used a foreign path | fixed: the `post_tool_use` fixture names this plugin's own `hooks.json` |

After these fixes: `python3 hooks/test_proposed_next.py` OK; the private rollout replay still blocks each observed re-stop once and stays quiet on the next stop.

## Rebase onto the landing branch

The round's commits were squashed (tree identical to the reviewed head `8d31426e`) and rebased onto `origin/ccoalm/handoff-style` `6a7a2452`. Conflicts: the overflow branch of `proposed_next` (kept both: the close check, then the re-stop check when neither cleanup, later-message nor close applies) and adjacent test additions (kept both). RED on `6a7a2452` with only the new test file: 7 failures in `python3 -m unittest hooks.test_proposed_next -k restop`. Green on the rebased candidate: `python3 hooks/test_proposed_next.py`, 132 tests OK.

## Delta D2 (`delta-D2.json`, codex, base `6a7a2452`, head `d46cf3dd`): 9 findings, after the rebase — the last external pass

Fourth external pass; its findings are disposed here with tests or source reasons, and no further external pass runs on them. Each fix is RED first (`test_restop_delta_edges` failed before the code change), and each fix is pinned by a guarded mutation that turns `python3 -m unittest hooks.test_proposed_next -k restop_delta` red (6 of 6), with the file restored and compared byte for byte afterwards.

| Finding | Disposition |
| --- | --- |
| P2 session-close conflicts on the re-stop path | fixed: the reserved pass also needs no contradicting close (`session_close_recheck`) |
| P2 headers at reason boundaries | fixed: a header counts at the start of a reason or of a sentence after a note (`FIRST_AT`, `RESTOP_AT`), never inside a name |
| P2 Codex `Plan` items | fixed: a `Plan` item is rendered from the reply, not a tool call |
| P2 reserved verification inside the deadline | fixed: more than eight handoff values are not verified one by one and get the check; the 500-line case finishes under 3 s in the test |
| P2 quiet ending must substantiate the reservation | not adopted: the reserved-quote and option-question semantics are the stop-contract round's, shared with the first stop and unchanged here |
| P3 hook-shaped raw user steer | not adopted: needs a client that records raw user-role items after a progress message; no such host path was confirmed, and the run id must still name this plugin's `hooks.json` |
| P3 cap after claim state is cleared | fixed: the cap now also reads the transcript, so a delivered re-stop prompt with nothing run since ends the next stop on either retry flag |
| P3 native multi-entry layout | fixed: test with one `input_text` entry per prompt, a foreign one first |
| P3 any tool record suppresses the re-stop | fixed in the gate text and the register row: any tool call since the reminder hands the stop back to the other checks |

## Live hosts

- Codex CLI 0.175.0 (external), a throwaway `CODEX_HOME` whose only hook is a logging wrapper around the candidate `hooks/proposed-next-stop.sh` (trusted through `codex app-server` `hooks/list` and `config/batchWrite`), `codex exec` in a scratch repository, prompt: no tools, end on `proposed-next: run the project's test suite`. Logged stops in one turn (same `turn_id`): 1) `stop_hook_active: false`, continuation reminder; 2) `stop_hook_active: true`, the re-stop quoted the user's no-tools limit and kept the action, re-stop check; 3) `stop_hook_active: true`, ended on `proposed-next: blocked: reserved — 「…」`, quiet. The host delivered the second block and continued the turn.
- Rerun after the challenge fixes, with the declaring `hooks.json` beside the candidate hook files (as in a plugin install) so the run id attribution applies: 1) continuation reminder; 2) `stop_hook_active: true`, re-stop check; 3) `stop_hook_active: true`, the same action again with no tool call, quiet — the cap ended the turn.
- The private rollout replay, with its run id path pointed at the candidate `hooks.json`: both observed re-stops block once and the next stop is quiet; with the original installed path (another plugin copy) both stay quiet.
- Claude Code (external) `claude -p` with the ccl-skills plugin disabled and the same wrapper as the only Stop hook, same prompt: 1) `stop_hook_active: false`, continuation reminder; 2) `stop_hook_active: true`, zero-tool re-stop on the same action, quiet; the turn ended. Unchanged, as designed.
- Antigravity: not run live; its bridge sends `stop_hook_active: false` and allows the stop when `continuationActive` is true (`hooks/agy-bridge.py` `stop`), and the re-stop check reads only Codex records. `python3 hooks/test_agy_bridge.py` covers the bridge.

## Second rebase and final local lanes

The round was rebased again onto `origin/ccoalm/handoff-style` `1d3b5d28` (one conflict in `pre-final-continuation-gate.md`: kept that commit's handoff-style bullet and added the re-stop bullet after it). Candidate `7e28e1e8`:

- RED on `1d3b5d28` with only the new test file: 8 failures across the 5 Codex tests of `python3 -m unittest hooks.test_proposed_next -k restop`; green on the candidate: `python3 hooks/test_proposed_next.py` OK.
- Every run step of the CI `repository-gates` job, in a fresh clone with umask 022 (as CI checks out) and the test virtualenv: `python3 scripts/test_check_skill_count.py` OK; `python3 scripts/check-skill-count.py .` `skill_count_ok`; `check_review_evidence_present.py --base <merge-base with origin/main>` `review_evidence_present_ok: 6 review, 4 challenge`; `make -k test-repo-gates` with `CCL_SKILL_BASE_REF` set, rc=0.
- `check-ccl-skills.sh` with the private alias audit (`ALIAS_AUDIT_CMD` set, `R0_BASE=origin/main`): `alias_audit_ok`, `r0_status=private-ok`, `ccl_skill_check_clean_ok` (run before the second rebase; rerun on the final head below).
- Environment-only failures seen in this worktree and not in the fresh clone: `eval.test_skill_effectiveness_bridge` and `eval.test_skill_effectiveness_trial` fail under this checkout's umask 0077 on the untouched base as well and pass in a umask-022 copy; `hooks/test_hook_field_reads.py` timed out on 1 to 5 cases at load averages of 85 to 210 on both the base and the candidate, and passed in the final clone run; four `hooks/test_agy_bridge.py` cases timed out once under the same load and pass when rerun on both base and candidate.
