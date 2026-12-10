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
