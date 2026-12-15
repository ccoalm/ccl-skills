# Validation: self-cleanup round

## Self-review (before external review)

- Acceptance: a session deletes its own integrated tree via `worktree-self-cleanup.sh` as its last command; the delete waits until the session is idle (Orca `tui-idle`, else a short delay); another session or process using the tree, or an unfinished migration or deploy, keeps it; the handoff machinery is gone from every mirror.
- Changed-file scope: `Makefile`, `agent-context/session-policy.md`, `agent-context/session-start.md`, `agent-context/stop-recheck.md`, `hooks/AGENTS.md`, `hooks/host-input.py`, `hooks/remind-post-merge-cleanup.sh`, `hooks/test_hook_remaining_field_reads.py`, `hooks/test_proposed_next.py`, `hooks/test_remind_post_merge_cleanup.sh`, `packages/ccl-skills-npm/package.json`, `packages/ccl-skills-npm/package-lock.json`, `scripts/select-affected-tests.py`, `skills/skill-extraction-workflow/references/source-register.md`, `skills/skill-extraction-workflow/scripts/register-firing-path-resolution.rb`, `skills/worktree-isolation/SKILL.md`, `skills/worktree-isolation/references/merge-and-teardown.md`, `skills/worktree-isolation/scripts/worktree-self-cleanup.sh`, `skills/worktree-isolation/scripts/test_worktree_self_cleanup.sh`, `specs/self-cleanup/plan.md`, `specs/self-cleanup/release-notes-0.23.0.md`, this directory.
- Edge and failure paths checked: main checkout, detached HEAD, default and permanent branches, release branches, untracked or modified files, edits hidden by index flags, a failed or unreviewed ignored scan, a tip `git branch -d` would refuse, a session still busy at the timeout, a late commit, a late or overwritten file, a refusal in the background from `git worktree remove` or `git branch -d`, and a path below the worktree root.
- Residual risks: on hosts without Orca, the delay can expire while a Stop hook keeps the session working (stated in the rule and the reminder). Another session that enters the tree within the seconds between scheduling and idle is not detected. Without `setsid` (macOS) the script falls back to `nohup`, a path not run here.

## External passes

| Pass | Reviewed commit | Lane | Result |
| --- | --- | --- | --- |
| Review R1 (`review-R1.json`) | f61ec485 (folded into 887c8f5c) | `extraction_review_gate.sh --mode review`, Codex, host local | findings: 17 (6 P1, 8 P2, 3 P3) |
| Challenge C1 (`challenge-C1.json`) | 887c8f5c | `extraction_review_gate.sh --mode challenge`, Codex, host local | findings: 8 |
| Delta D1 (`delta-D1.json`) | 0b0bd037 against 887c8f5c | `extraction_review_gate.sh --mode review --base 887c8f5c`, Codex, host local | findings: 8 (1 P1, 4 P2, 3 P3) |

The review fixes and the first commit were folded into 887c8f5c so that the commit's register rows travel with it (the impact-chain gate splits rounds at commits that touch the register). The tree of 887c8f5c equals that of the two-commit pair.

### R1 dispositions

- Fixed: upstream rule now matches `git branch -d` (upstream when it resolves, else the main checkout's HEAD); exact branch ref; main checkout taken from `git worktree list`; `dev`, `develop` and `trunk` refused; `-uall` on both scans; `ORCA_CLI_COMMAND` honored, and a handle without a runnable CLI is refused; an invalid delay keeps the tree; the ignored list is rechecked after the wait; the reminder test `hooks/test_remind_post_merge_cleanup.sh` asserts the new wording; the post-merge reminder tells a session that already scheduled the cleanup not to run it again; release notes added; the fake Orca checks its arguments and the success case checks the tree is still there before the wait ends.
- Declined: a second session entering the tree, the tree being re-created at the same path, and a target branch reset all need a new actor inside the seconds between scheduling and idle. A cwd scan cannot tell them apart from the scheduling session, which itself has its cwd in the tree. Old `.cleanup.md` records: none exist in the main checkout's `.work/lanes/`; the release notes point to `worktree-sweep.sh` for any elsewhere.

### C1 dispositions

- Fixed: files changed after scheduling, including an overwritten ignored file with the same name, keep the tree (timestamp check); edits hidden by `assume-unchanged` or `skip-worktree` are refused; the reminder and stop recheck say non-Orca hosts delete after a short delay.
- Declined: the non-Orca delay during a Stop-hook continuation is the cost the user accepted and the rule states; a second session entering in the window and a branch advanced by another process between verification and scheduling are the same new-actor class as in R1; a custom default branch without `origin/HEAD` and a local merge into a branch other than the main checkout's HEAD both make the script refuse, which keeps the tree.

### D1 dispositions (last external pass)

The fixes are in 56693587; red-then-green results come from running the new suite against the 0b0bd037 script.

- P1, a new ignored file copied in with old timestamps: the ignored list is compared again (kept in a state file, not the environment), next to the timestamp check. RED on 0b0bd037: `old-mtime new file kept tree: got [gone]`; green on 56693587.
- The stamp is taken before any scan; the file scan must exit 0; `.git` is pruned as `./.git` from inside the tree, so the worktree name is not a pattern; `git ls-files -v` must exit 0 before its flags are read. These four are fixed from source reading.
- A refusal removes its state directory. RED on 0b0bd037: `refusal leaves no state: got [1] want [0]`; green on 56693587.
- Tests: both index flags, with a check that the edit is hidden; the overwrite and old-mtime cases assert the log line of the check that keeps the tree.

## Deterministic checks (on 56693587)

- `bash skills/worktree-isolation/scripts/test_worktree_self_cleanup.sh`: 47 passed, 0 failed.
- Against the 0b0bd037 script: 44 passed, 3 failed (the two RED cases above plus the old-mtime log line).
- RED baseline for the rule text: the `hooks/test_proposed_next.py` selection on the base tree with the new test file gives 19 failed, 6 passed; `hooks/test_remind_post_merge_cleanup.sh` on the base tree gives pass=67 fail=4. Both pass on the candidate.
- `ALIAS_AUDIT_CMD=… R0_BASE=origin/main CCL_SKILL_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`: `alias_audit_ok`, `r0_status=private-ok`, `ccl_skill_check_clean_ok`.
- `bash skills/skill-extraction-workflow/scripts/test_teardown_guard_pins.sh`: ok.
- Mutation walk on 56693587 (each guard line deleted in turn, suite rerun on a frozen copy): 16 of 18 killed. Two survived. The main-checkout guard survived because its probe's main checkout was on `main`, so the default-branch guard refused first; the probe now switches the main checkout to a merged feature branch, and the mutant fails it. The background `git status --porcelain` recheck survived because the timestamp check and `git worktree remove`'s own refusal of dirty trees cover it; that line is removed.

## After the last external pass

The commit after 56693587 changes only the suite's main-checkout probe and removes the redundant background status line, both settled by the mutation walk above, and records this evidence. It had no external review. `bash skills/worktree-isolation/scripts/test_worktree_self_cleanup.sh` on it: 48 passed, 0 failed.

## Behavior probe (Orca)

A throwaway repo with a Stop hook that blocks once, run with a throwaway Claude session; a loop logged each `orca terminal wait --for tui-idle` return. The Stop hook blocked at t=502.5 and allowed at t=511.8; the first idle return came at t=513.3. A background-task notification woke the session around t=535; a wait issued then returned only at t=540.4, after the second allow at t=539.6. A `setsid nohup` child started by a throwaway session wrote its marker 14 s after that session's terminal was closed.

In `review-R1.json` one finding quoted a glob path in backticks, which the spec-reference check reads as a citation; that one pair of backticks was removed from the stored copy, nothing else changed.

## Local lanes

Run in a separate worktree at 56693587 (`umask 022`, test venv first on `PATH`, `CCL_SKILL_BASE_REF=origin/main`):

- `make test-repo-gates`: rc=0. `make test-regressions-fast`: rc=0.
- `make test-code-review`: rc=2 from one timing case in shard 2 at load average 60–130 ("a started fallback that exhausts the remaining budget cannot starve a later lane"); both abort-leak legs passed. A shard 2 rerun at load 21 failed a different timing case ("a FIFO review plan fails quickly before provider execution"). Paired control: `make test-code-review-2` on `origin/main` passed at load 36, and on the candidate passed at load 30–67 (rc=0). The change does not touch any shard 2 input.
- At 0c201af0, in a second worktree: `python3 scripts/check-skill-count.py .` rc=0; `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` rc=0; `npm test` and `npm run test:pack` in `packages/ccl-skills-npm` rc=0.
- The commits after 56693587 change only `skills/worktree-isolation/scripts/` and this evidence; on HEAD, `test_worktree_self_cleanup.sh` passes 48/48 and `check-ccl-skills.sh` with the private audit gives `ccl_skill_check_clean_ok`.
