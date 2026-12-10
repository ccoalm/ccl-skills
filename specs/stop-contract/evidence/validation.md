# Validation — stop-contract

Base: `origin/main` at `9a2ddfe5` (the merge of the post-merge cleanup round, released as 0.18.20).

## Behavioral evidence (RED-baseline)

- New cases in `hooks/test_proposed_next.py`, run with the candidate test file against the base hook in a disposable detached checkout of `origin/main`: 21 failures. `test_reserved_decisions_in_a_design_qa_never_block` fails on every turn of the three-turn design Q&A on both hosts (the base rechecks each reserved wait, as on the machine where the hook was removed); `test_a_final_naming_its_own_runnable_step_is_rechecked_without_work_evidence` fails on all four finals on both hosts (no recheck without tool work); `test_blocker_proof_rule_is_in_both_reminders` fails on both reminders; `test_reserved_wait_needs_a_found_quote_and_no_runnable_step` and `test_reserved_wait_quoted_from_the_committed_repository_contract` fail.
- Mutation walk on the candidate, each mutant in that disposable checkout with the unmutated suite green: requiring work evidence again for named steps, dropping `done` from the status labels, not scanning label text, dropping the unpushed open-step forms, letting a reserved line through when a runnable step is named, dropping the six-character minimum, not reading user prompts, reading the working-tree contract instead of `HEAD`, dropping the option-question pass, and letting a missing quote through each turn a named case red.
- Existing tests changed only where the rule changed: finals that name their own step with no work evidence ("Next, I'll explain the error.", 「这一步还没做」 after a skill read, sidechain or code-mode wrapper only) now get the decision recheck, and 「已修复并本地提交，提交尚未推送。」 gets the decision recheck with the definition instead of the format reminder.
- Private replay (offline, not committed): 4,722 recorded stops; counts and method in `specs/stop-contract/plan.md`.

## Local checks

- `python3 -m unittest -q hooks.test_proposed_next hooks.test_host_input`: 154 tests OK on the candidate.
- `bash hooks/test_session_start.sh`: `PASS=44 FAIL=0`; `python3 hooks/test_task_entry.py`: OK. `agent-context/session-start.md` is 7,788 bytes before and after.
- `python3 scripts/check-release-version.py .`: `release_version_ok: 0.19.0 at or above released 0.18.20`. `0.19.0` returned 404 from npm and no `ccl-skills-v0.19*` tag exists on the remote.

## Risk routing (feature-risk-router)

- Risk tags: `shared-gate` (the Stop verdict for every host), `release-ops` (minor version 0.19.0 and its publish), `security-review` change-triggered arm (the hook newly reads the user's global instruction files).
- Security first-pass triage (`security-first-pass-only`, not a dedicated audit): the read is local, read-only and used only to match a quote the agent wrote; no file text enters a reminder (the correction text is fixed); an unreadable file is skipped, which can only turn a pass into the one-sentence correction, never the reverse. Tool output, sidechains and uncommitted contract edits are excluded as quote sources. Residual: a reservation the user later lifted still matches; it ends one turn on a question to the user.
- Required before push: independent review and challenge passes, the full local lane, heavy regressions, private R0, review-evidence and shared-surface gates. Skippable: none.

## Plan reviews (Codex)

- `evidence/plan-review-1.json`, plan `c4b36841` (the full allow-list contract): 18 findings (8 P1, 10 P2). They and the premise replay led to the narrowed plan: no catch-all on unlabelled finals, no `scope:` form, keep-going text limited to steps the request authorizes, exact-output finals untouched, replay compared with today's hook.
- `evidence/plan-review-2.json`, plan `db18d835` (proof-checked lines): 19 findings (4 P1, 14 P2, 1 P3). Every proof that let a stop through needed finer binding (a refusal from unrelated work, a reservation later lifted, a CI or Orca wait with no wakeup). Refusal and wait lines were therefore given no allow path; their forms became recheck content. The reserved allow path stayed on field evidence (a hook removed after every design-Q&A turn was rechecked), with binding to genuine user prompts, committed contracts and no runnable step.

## Review R1 (Codex)

`evidence/review-R1.json`, reviewed `0d2ace13`: 17 findings (12 P2, 5 P3). Fixed in `083e90e0`, each with a test and a mutant that turns it red: mid-turn reservations count; a step after a `done`/`none` prefix or on the reserved line is named work; advice on the option the user is asked to choose is not work; the option exception needs one sentence that asks and offers alternatives, including a permission-phrased choice; `CODEX_HOME` is read; unreadable rule directories and non-regular files are skipped; every reserved line is checked and a free-form blocker beside one keeps its recheck; quotes need matching delimiters; the correction is one sentence; the closeout examples point at the proof forms; quoted refusals are redacted; the release notes name the hosts and give a restore path. Not adopted: whether a quote reserves this particular decision (the hook cannot judge meaning; quoted material is excluded instead), and a named step with no transcript path (the per-turn claim keys on the transcript file, so the stop can only be advisory there).

## Challenge C1 (Codex)

`evidence/challenge-C1.json`, reviewed `083e90e0`: 13 findings (12 P2, 1 P3). Fixed in `4400100e`, each tested and mutation-checked: bounded quote parsing (40,000 unclosed openers took 8.9 s); instruction files type-checked on the open descriptor; contracts read without replacement objects; both Codex prompt record shapes; a reservation before the transcript tail found by a streamed search; words inside a quotation, a blockquote or after a negation rejected; first-person commitments in `done`/`none` labels; quoted questions are not a choice and "what do you prefer" is. Not adopted: steps above a closing summary (the last-three-lines window keeps recaps of finished work quiet, by an earlier round's design).

## Delta D1 (Codex)

`evidence/delta-D1.json`, `083e90e0..4400100e`: 16 findings (7 P1, 9 P2). Four were bugs the C1 fixes introduced and were fixed in `10c34a18`: unbounded prompt matching, one time budget per quote instead of one shared deadline, a malformed record that could raise, and Codex steering messages ending the post-merge turn early. The rest repeated the heuristic class of R1 and C1 (advice versus work, an expanded `blocked: <action> — reserved — 「…」` form, withdrawn reservations). After three passes on that class the design was simplified rather than patched again: only `blocked: reserved — 「…」` is the reserved form (both reminders say `refused` or `reserved` comes right after `blocked:`), and a recommendation beside a choice question is advice on that choice. A recommended run beside a choice question is therefore not rechecked; that is a recorded residual, chosen because a recheck on every design-Q&A turn removed the whole hook on a teammate's machine, while a missed recommendation costs one user turn.

## Delta D2 (Codex)

`evidence/delta-D2.json`, `4400100e..10c34a18`: 11 findings (1 P1, 8 P2, 2 P3). Fixed in `8610b80c`: the P1 (a reservation after the first 64 KiB of a prompt was missed) by reading whole prompts with bounded occurrence checks; history records over 4 MiB skipped; keep words in a Codex steering message honored for the cleanup check. Residual: withdrawn reservations (as in the plan), one search pass per quote under the shared deadline, legacy rollouts with no `task_started`.

## Delta D3 (Codex), fifth and last review round

`evidence/delta-D3.json`, `10c34a18..8610b80c`: 6 findings (6 P2). The review budget for this round is spent; findings are dispositioned by test or source evidence.

| Finding | Disposition |
| --- | --- |
| P2 quote matching on a whole prompt with 1.3 million unclosed openers took 5.3 s | fixed in `7a5b0eab`: quoted spans are searched only in a window around each occurrence; RED-then-green test: the matcher took 3.5 s on this host before, under 0.5 s after |
| P2 a reservation at the start of a record over 4 MiB is skipped | residual: the cap bounds memory and time; the cost is one correction turn |
| P2 a double-quoted excerpt longer than 2,000 characters is not recognized as quoted | residual: the span length bounds the check's time |
| P2 more than 50 quoted copies before the real instruction exhaust the occurrence limit | residual: bounded work; the cost is one correction turn |
| P2 a withdrawn reservation still matches | residual, recorded in the plan: the turn ends on a question to the user |
| P2 a steered "ignore keep the worktree, clean it up" suppresses the cleanup reminder | residual: the keep words are present; the user's message is in the agent's context and asks for the cleanup directly |

## Final candidate

Code commit `7a5b0eab`; records through `d3ffaf7c`. Lanes ran on `c9e103fa` (the later commit changes only files under `specs/stop-contract/`), umask 022:

- `make -k test`: rc=0 (`repo_gates_ok: 40 suites`, `regression_fast_lane_ok: 48 suites`, `code_review_shard_1_ok: 11 suites`, `code_review_shard_2_ok: 10 suites`, `hooks/test_hook_field_reads.py` 576 cases, 0 failures).
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`: `test_check_ccl_regressions_heavy_only_ok`, rc=0.
- After `npm ci --prefix packages/ccl-skills-npm`: `npm --prefix packages/ccl-skills-npm test` pass 459, fail 0, skipped 3, rc=0; `npm --prefix packages/ccl-skills-npm run test:pack` pass 26, fail 0, rc=0.
- `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --repo-root . --base "$(git merge-base origin/main HEAD)"` after `git fetch origin main`: `review_evidence_present_ok: 6 review, 1 challenge`, rc=0.
- `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main --pr-text-file <proposed PR text>`: `shared_git_surface_gate_ok`.
