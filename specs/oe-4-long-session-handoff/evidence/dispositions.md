# Reviews and dispositions

The reviews checked acceptance items A1 to A6 of the [plan](../plan.md). The saved results keep the candidate digest and an index of the findings, without temporary paths, run diagnostics or raw context. Line numbers follow the reviewed input, so find a place by function. A challenge is a second independent check that tries to break the change.

The design review, implementation review, challenge and delta review all reached a conclusion. The design review had two P1, both fixed; the other three had no P0 or P1. Each result covers only the version it read, and the last two adjustments after the delta review were checked by this change's own regression tests. A review of the pull request followed.

## Design review

[Result](design.json): two P1 and four others, all put into effect.

- **P1, tools.** The host's tool list and MCP servers must be empty, and the receipt is checked item by item.
- **P1, recovery.** After an interruption the unconfirmed item can be viewed. A person checks that the process exited and what really happened, then registers it explicitly.
- **Others.** A task can follow the global setting again (`task-reset`); the snapshot is checked before and after each item; the scope is limited to analysis and drafts; the worktree lock holds across branches.

## Implementation review

[Result](review.json), for the first version and the `AGENTS.md` rules of its directory. Dispositions follow the order of the findings.

1. The usage measured before a manual confirmation still counts. If the switch at item two of three fails, item three can still be handed over after a person confirms.
2. The host session to be checked is shown only on request (`status --show-session`). If the input changes during a run, the answer received is set aside: progress does not move and old evidence is not reused.
3. Every required host option is checked before each turn. Real terminal runs covered handoff on and off.
4. If the host is known to lack the option to create a session and can resume, the old session continues. The same applies if the process could not be created and nothing was delivered. A non-zero exit alone does not mean "not delivered": an offline host that reads the whole request and then exits is the counterexample, and a retry would repeat the work.
5. Tests now cover an empty record, a checksum error, and a record whose checksum is valid but whose host is missing. Confirming the first item by hand has its own record.
6. With several models, the window is matched to the model of the last answer. Without a match there is no switch. Tests use different window sizes.
7. Host output is read in blocks. Over the limit, the process is ended and reaped at once; a real child process test triggers this before the process would exit by itself.
8. A changed submodule or nested repository stops the run with a diagnostic. The runner refuses to go on with that content unchecked.

## Challenge

[Result](challenge.json) for `e59dcdd0`. Both findings were accepted.

- **What a resumed session gets.** The original session receives only newly verified results and the current item. A new session still receives the whole plan and answers, and falls back to the original session above the request limit. In the regression test, the follow-up request for a 100000-byte plan is under 1000 bytes.
- **Code fences.** Inline code with backticks does not open a fence, and a shorter mark inside a four-backtick fence does not close it.

## Delta review

[Result](delta.json), limited to those fixes. The final implementation is `5d0b482c`.

1. A 100 KiB plan with a 30 KiB manual conclusion made recovery of the first item exceed the limit. The size of the next request is now estimated before the confirmation. If it is too large, the item stays unconfirmed, and a shorter conclusion works. The test failed first and passed after.
2. The plan, its escaping, the longest item and room for recovery are checked before the start, and the documentation says so. A plan with many quotation marks used to be sent before the problem showed; now nothing is sent.
3. The old record format existed only in unpublished versions of this feature: `git ls-tree -r 2505e4e9 -- hooks/long_session.py` lists nothing. No migration was added. Only manual conclusions that have not been sent yet are passed on, and their count returns to zero after success.

## Pull request review: seeing progress during a run

[Result](pr-review.json) for `b9920c91`.

1. **Window matched by model name.** Not changed. In real print mode, the last answer and the usage summary gave the same model name, the same default model with a 1M window. If the names differ, the session stays, which is the agreed behavior when the usage is missing.
2. **`status` said the worktree was busy during a run.** Fixed, see below.
3. **The host might load repository memory files.** Rejected. The host's help says that `--safe-mode` turns off all customization including `CLAUDE.md`, and the runner always passes it.

### How `status` works now

The first version used the worktree lock, and later a lock per turn, to tell whether something was running. The [review](status-review-1.json), [challenge](status-challenge-1.json) and [delta review](status-delta-1.json) kept finding the same kind of race: another plan was wrongly reported as running, read requests blocked each other, a recovery being validated looked like a turn in progress, and a wait had no time limit.

The final version uses one marker file per plan:

- `run`, `resume` and `reconcile` take the worktree lock, then keep that plan's marker file locked for the whole command. They retry for up to 5 seconds.
- `status` does not take the worktree lock and creates no marker. It probes the marker briefly in shared mode while it reads the progress, releases it, and then checks Git.
- An unconfirmed item is still shown. While `running` is true, the worktree lock blocks `reconcile`.

Further reviews of this version:

- **[Second review](status-review-2.json).** Three P2 fixed: a shared probe, a writable handle (which NFS locks need), and complete fields in the output during startup. An empty record and a missing one are handled separately. Tests were added for the deadline, the release before the snapshot, and a block by the worktree lock alone. Compatibility with older runners was not added, because the PR was not merged and none was installed.
- **[Second challenge](status-challenge-2.json).** The P1 is fixed: a marker file with several hard links is refused when running and when viewing, each with a test. Deleting a private marker during a run is manual damage to private state, like deleting the progress record, and is not supported. `running` is also true while a recovery command validates; the documentation now says not to register a result while a runner is active. Creating the private directory is existing behavior of every command and out of scope.
- **[Second delta review](status-delta-2.json)** for `431cc2bb`: no findings. The new tests fail on the original PR head. They also catch four deliberate changes to the code: no retry deadline, an exclusive probe, a lock held during the snapshot, and empty and missing records treated alike.
