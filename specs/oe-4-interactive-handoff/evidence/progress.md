# Validation of the development runner

The [plan](../plan.md) has the design and the acceptance items D1 to D6. The baseline is 7c9fd4df, where the 34 tests of the read-only runner pass.

## Accepted risk and limits

- **No proof of who started the runner.** The P1 in the [launch check review](#launch-checks) was settled by limiting the scope (accepted, 2026-12-12, by the requirement owner). deferred: authenticating an operator who runs as the same system user is not required of a local development command. The command uses the existing permissions of the worktree and files, and the terminal marker only reduces accidental starts. No manual confirmation or identity credential was added. Runs must still exclude each other, and a launch receipt never counts as proof that the old writer has exited.
- **Other writers.** Not every outside writer can be detected, so the runner still needs an idle, separate worktree. Editors, terminal automation and commands with the same permissions are outside the lock.
- **Changes after the pre-check.** Permissions, directories and free space can still change before the file is written back. The snapshot is therefore checked again just before that, links are never followed at any level, and a failed write leaves the task frozen for a manual check.
- **After a timeout in the recheck** the task stays frozen, because the model call has already happened. The candidate is kept, and `resume` is refused. The user documentation explains how to verify it and handle only what is left.
- **Two time limits.** The model turn and the offline recheck each have 300 seconds, set in two places. The turn uses the read-only runner's wait in `hooks/long_session.py`; the recheck has its own value in `hooks/codex_session.py`. `test_offline_check_has_full_turn_budget` fixes that value at 300 on purpose: the development runner promises a budget of 300 seconds. The recheck does not follow a change to the read-only runner's wait, and the tests do not guarantee that the two stay equal.
- **Host versions, open.** The runner accepts only Codex CLI 0.177.3 and 0.177.4 and refuses any other build before a model call. A newer version needs new real runs.
- **What a passed check covers.** Only the specified offline script and the content that was tested.
- **Private output.** Users must protect it themselves.
- **Not tested.** A real login that expires, a power failure, an outside editor that keeps writing, and a full project build. This was a first security check; there was no independent security audit.

## Results

The candidate that ran has tree 8514a2ca2d3a996e4f66da61edd1fa74203aabee. Its difference from the baseline has the digest b3e6775cde9bae0b1a034c9611a6491136be2459bdc6f6602aa56433db4a65fd, and the runner has SHA-256 17a7a3008c886c8fe1918068a652d8e18d6cb7b5c8604dfe0a8de2a6c37d8e0c.

- **D1 to D4.** `python3 hooks/test_codex_session.py` passed 27 tests and `python3 hooks/test_long_session.py` passed 34. A temporary mutation probe (not committed) removed or reversed 27 checks in the code one at a time, and the tests caught all 27. The first count said 26, because a permission error in the nested path test had not been recognized. An offline host fed the real runner 34%, 35%, 36% and a missing value. Only 35% and 36% led to a handoff, and only when the boundary was `ready`. `finish`, `dependent` and `unknown` stayed in the thread, and a missing boundary froze the task. A full limit and manual starts are covered. Running 16 real calls at the same time was not tried.
- **D5.** Tested in a new terminal of Orca 1.4.284 (external) on Linux with Python 3.12.13 (external) and Codex CLI 0.177.4 (external), using the default model and reasoning effort of the machine. A new synthetic repository had two separate worktrees with the same list of two items. The command was `python3 -I hooks/codex_session.py run plan.md --edit sample.py --check check.sh --threshold 0.1`, with tool paths shortened here to the repository. The comparison first ran `python3 -I hooks/long_session.py task-off plan.md`. The threshold is a percentage, set low to trigger quickly; the default level was not reached in a real run. The terminal exited 0, with nothing left or uncertain.
- **D6.** Help, status, a 42-column terminal, redirection and the refusal of a nested call were tried in a real terminal. Interruption, expired state, retry and recovery were tested offline.

| Automatic handoff | First item: flatten a list iteratively | Second item: add a Unicode run-length codec | Threads |
| --- | --- | --- | --- |
| On | 17.40 s, b085cc11fe | handoff, 20.25 s, 45c5dcfde1 | 2 |
| Off for this task | 20.21 s, c2c5cfc0a3 | continue, 19.49 s, 02c0a5e9d4 | 1 |

In all four turns the current thread reported success for the specified test, and the runner repeated it with the original script and checked the digests of the intermediate and final files. A separate copy was also checked with 5,000 levels of nesting, an empty string, a multi-byte round trip and an invalid count. One observation per cell says nothing about speed or about how often daily tasks succeed.

The host moved from 0.177.3 to [0.177.4](https://github.com/openai/codex/releases/tag/rust-v0.177.4) during validation. The runner refused the unknown build before any model call. The exact version was then checked and added, with a test for an unknown one, and the real runs were repeated. Real runs on 0.177.3 belong to an earlier candidate; the final code was only tested offline for that version.

### Local gates

- `make test -j2` exited 0 in an isolated environment with `requirements-test.txt`, on the same tree checked out with umask 0022 and with `CCL_SKILL_BASE_REF` set to the baseline. Passed: 44 repository checks, 48 fast regressions, 12 and 10 review suites, three interrupted-cleanup scenarios, 576 and 532 comparisons, 193 report tests and 175 evaluation tests. No shared gate was relaxed.
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` passed 9 suites. No npm package or release setting changed.
- Earlier full runs are not counted. They failed because a new test was not registered, a dependency was missing, a check refused the evidence wording, a base variable overrode a compatibility default, or the umask 0077 did not fit the tests. One focused check hit its limit: attempted: `timeout 30 python3 hooks/test_long_session.py` rc=124. With 220 seconds, 34 passed.
- All ten synthetic terminals were confirmed as exited. Two exited 1: in one a helper program of the host was missing, and the other refused the unknown host version. The other eight exited 0. The temporary repositories, checkouts, session state and probe directories were removed. No existing work session was taken over. The unmerged worktree was kept.
- After the full run and the last delta review, only non-executable evidence changed. Without this folder, the difference from 7c9fd4df has SHA-256 86b18a85334a5c2c9ced5ac70d90f1e01a1175cec73e955c430bb27580f1dcb9. Every blocking finding has a disposition. The read-only runner was not changed, and no other batch of the [evolution plan](../../oss-evolution-plan/plan.md) was extended. Remote CI is judged separately.

## Reviews and dispositions

The reviews follow the [review gate for high-risk changes](../../../skills/skill-extraction-workflow/references/dual-track-review-gate.md). The first ones read 7c9fd4df6ae0a11cfeb6fe157c01c2af056d49be plus uncommitted changes. The saved results keep the candidate digest, conclusion and locations, without private paths, call identifiers or raw content. `findings` means exit code 1 and `passed` means 0. A challenge is a second independent check that tries to break the change. R0 is the scan for private names. Its evidence, alias_audit_ok, means that the private scan ran and passed. It is recorded for the review pass, the second challenge and the three reviews under [Checks before a write](#checks-before-a-write); none is recorded for the design review, the first challenge, the delta pass or the review under [Launch checks](#launch-checks).

### Design

[Result](design.json): 3 P1, 5 P2, 1 P3. The plan lists the constraints that followed.

- **P1 usage, fixed.** Only the last request of the turn and its window count. D1 covers missing values and the edges.
- **P1 old writer, fixed.** An existing interactive task cannot be passed on. The runner holds the worktree lock and reaps the old process. D2 and D3 cover it.
- **P1 competing writes, fixed.** The original is kept and checked after the exchange. D4 injects a save at the point of exchange; the conflict is kept and progress is frozen.

### Review pass

[Result](review.json): 4 P2, 2 P3. Difference digest 8311372518af3f63c91ce3fbd768034ca1ebe226ce39f3e8ded5e551508edab3.

- **Progress events** in the middle of a turn are accepted. One single end state, this turn's check command and restricted tool permissions are still required.
- **After a failure,** a changed file that is valid text is kept as a candidate for checking. The answer is kept with it if it is within the length limit (32 KiB). Neither is ever accepted automatically. A failed check cannot prove that no model call or edit happened, so running the item again directly stays forbidden. Only a failure before the process is created can be repeated with the same command.
- **Login.** Mounting the single login file read-only does not work when the login is refreshed, given how the client [stores](https://developers.openai.com/codex/auth/) and [replaces](https://github.com/openai/codex/blob/main/codex-rs/login/src/auth/storage_file.rs) it. The trusted client now uses its original login directory, and the task's history, locks, temporary files and database are mounted separately. A synthetic directory showed that old session markers are invisible, new files go to the private path and the test cache can be renamed.
- **Launch.** A terminal is required and a nesting marker is checked. A different file system or a leftover original is refused before the model is called.

Five tests failed and two ended in errors before these fixes; 18 passed after.

### Challenge pass

[First result](challenge.json): 1 P3. Difference digest 6907da6df38cc4d7a200014a64e35fa4974ff0a8e793ff9a085f320021c3d12d. The recheck had a limit of 60 seconds; it now has 300, like the model turn. The prompt of the first challenge did not explicitly ask to check, one by one, the paths that skip a trigger, so the challenge does not count as a pass for that item.

### Delta pass

[Result](delta.json): 2 P3. This review compared the change with the previous candidate's snapshot, 79ac7048769fad2f3141945563ab6f816131d659, and covered only the time limit, its regression test, the documentation and the record. The delta has the digest fbe38e3f5b966fdf57061b328d60a62a294918589c0c53cb1a312aa1cf0838a9. Both findings concern the time limit. The freeze after a timeout and the two separate limits are kept, as described under [Accepted risk and limits](#accepted-risk-and-limits). In an injected timeout the original did not change, `resume` was refused and the model was called once.

### Paths that could skip a trigger

[Second challenge](fire.json): 1 P2, 1 P3, on the whole difference after the timeout fix. The full suite passed on the same candidate before it. Gate-fireability asks whether the signal that starts a check is ever produced, and is item 9 of the challenge questions. Gate-fireability applicability: yes. Item 9 exercised, with the questions saved in [the result](fire.json); the file that gave the challenge its questions, including the last line break, has SHA-256 eaf3dd81652631f951de3dd635231de5490cfbec438309a7308d06fec4427269. It checks every path to a switch, a write, a retry and completion, including signals that are missing, forged or judged by the agent itself.

- **P2, launch marker.** The runner now requires the Orca terminal marker as well as a terminal, and refuses known nested starts. The marker is not passed to tools, and the isolated copy holds neither the runner nor the worktree. The marker does not prove who the operator is; the user must start the runner directly and make sure nothing else writes.
- **P3, mounts.** The kernel's mount number is used, because two bind mounts can share a device number. If the number cannot be read or the mounts differ, the run stops before the model call.

Both new refusals failed before the fix and pass now.

### Launch checks

[Result](guard-review.json) of an independent delta review that compares with e75c1bafdd4aa2da23d4b5ff24d4e7039e4b3a9b, delta digest 58b011ee621b18a0ba4d7eeb9e1cc64cc06f0d312ba7e1969da1f92dd8c46b09: 1 P1, 1 P2, 1 P3.

- **P1, who started the runner.** Accepted, see [Accepted risk and limits](#accepted-risk-and-limits).
- **P2, fixed.** Two temporary files in the user's private directory show whether the kernel supports an atomic exchange. Without support, the run stops before the model call and leaves no placeholder. The source directory still has to be writable.
- **P3, fixed.** Tests check the reason for the refusal, the real mount point and a missing number. Mutation tests show that removing a check makes a test fail.

Later work is based on 2cbbc1de0535c2a676bb39a065c1a8ccb72820a8. Without this folder, the change for the pre-check, the host version, tests and documentation has SHA-256 19a64923cae9844f56c43521816bba7852c48b4fbccb7be2403240a507a044f8.

### What the reviews kept returning to

The results of the design, implementation, challenge and delta reviews were then checked again against the diff at 2cbbc1de0535c2a676bb39a065c1a8ccb72820a8. Reaping the old thread, authorized input, the offline recheck, the freeze and the limit on automatic chains each have their own evidence. Two assumptions that kept coming back still had to be handled apart.

1. **Runners exclude each other.** With a temporary worktree and an offline host, a second start from another terminal with the same marker was tried during the first and the second item. The worktree lock refused both. The first runner saved exactly two edits, and a repeat after completion was refused by the task record. This holds only for runners that share private state and respect the lock.
2. **What must be true before a write.** A device number describes a device, and a mount number a mount point. Whether an exchange works is tested directly with private temporary files on the same mount, never with a probe file in the user's source directory.

### Checks before a write

These three reviews read local commit f4aa877a and the worktree changes of the time. Each compares with the exact snapshot of the one before. They cover only the change made by an actual fix; the original reviews are not reopened.

| Review | Compared with | Finding | Fix |
| --- | --- | --- | --- |
| [Host and pre-check](final-delta.json) | 2cbbc1de0535c2a676bb39a065c1a8ccb72820a8 | 1 P3: with a directory at mode 0555, the model was called once before the exchange failed | Checked before every turn. A read-only directory and a read-only mount are refused before the call, and work can go on when the permission is back. |
| [Directory permissions](dir-review.json) | 6896d5498f71aeaaa8d315a01f191e8117129208 | 1 P2: when a directory further up has mode 0311 and the file's own directory is writable, the file can be read but its directories cannot be opened one by one; the model had already been called and a candidate was left | The pre-check and the write use the same walk through the directories, and the write opens them again before it creates the exchange file. With a real directory in this state, the model was not called and no exchange file was left. After 300 successful and 300 failed walks, the number of open file descriptors was unchanged. |
| [Nested paths](path-review.json) | 619942f6dc41efbf0ce03822b54e8421cdf384fd | None, exit code 0. Digest 84eb9f52638fd2a5a0f1c2f7c6a9c93ee6a5660d8c070bf3623f4534b092b4b5 | |

## Before the first review

The new tests failed first because the module was missing. In the first real run the host lacked a helper program: the tool reported that it found no executable, the turn ended without a change, and progress froze. With the program mounted read-only, both groups of real tasks finished. One more test makes sure that neither an old turn's success nor an arbitrary read command in the current turn counts as having run the specified test.
