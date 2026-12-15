# Restore session self-cleanup after merge

## Problem

Sessions used to delete their own integrated worktree as the last step of a merge. One earlier round removed that permission: deleting the tree a hook may still run in was treated as unsafe. That round's own plan said a synthetic hook run in a deleted directory was the only evidence, with no real failure behind it. The next round added a handoff on top: an out-of-tree record, a new session started to receive the cleanup, and an `orca terminal wait --for exit` release signal. As a result, integrated trees stayed in place unless a second session finished the job. The user accepts the cost of self-deletion: after the delete, this session's terminal has no working directory.

## Correction RCA

| Previous wrong behavior | Contributing causes | Corrective rule | Target | Verification |
| --- | --- | --- | --- | --- |
| A session kept its own integrated tree, recorded it outside the tree and handed the delete to another session | Post-hoc evidence fitting: a synthetic `errno 2` hook run was taken as a real failure. Validation gap: no check that the outcome users rely on (integrated trees get removed) still held. Each review finding on the workaround was answered with another clause instead of re-testing the premise | The session is not an occupant of its own tree. After the ignored scan and rescue, it makes `worktree-isolation/scripts/worktree-self-cleanup.sh <path>` its last command; that script checks now and leaves only the delete to a detached process that waits until the session is idle. Only another session or process using the tree, or an unfinished migration or deploy, keeps a tree. The same applies after remaining work is handed to a session in another tree | `skills/worktree-isolation/references/merge-and-teardown.md` 收尾 steps 1–3 and mirrors | `hooks/test_proposed_next.py` fails on the base text; `skills/worktree-isolation/scripts/test_worktree_self_cleanup.sh` |

## Design

- A fixed delay alone is unsafe: a Stop hook can send the session back to work, and the delete would remove its working directory mid-task. Under Orca the background process waits on `orca terminal wait --for tui-idle` for this session's terminal. A probe with a throwaway Claude session showed that the wait did not return during a 9 s Stop-hook block, resolved about 1.5 s after the final stop, and did not return while a background-task notification woke the session. A `setsid nohup` process survived its terminal closing.
- Other hosts fall back to a short delay (default 5 s). The rule states the cost: a session sent back to work for longer than that loses its working directory.
- All checks run in the foreground, so a refusal is visible: not the main checkout, not detached, not the default or a release branch, no uncommitted or untracked files, the ignored scan exits 0, ignored entries require `--ignored-reviewed` after rescue, and `git branch -d` would succeed. Before deleting, the background process rechecks branch, tip and cleanliness. It uses `git worktree remove` without `--force` and `git branch -d`, never `-D`, and logs every step to `<git-common-dir>/worktree-self-cleanup.log`, outside the tree.
- Terminal contract (plain text, no TTY): the schedule line goes to stdout and refusals to stderr. Exit codes: 0 scheduled, 2 usage, 3 refused.

## Changes

- Net deletion of the handoff machinery: old steps 2–4 (host-release proof, the out-of-tree record, the new-session handoff, the release signal, recovery on release), the record check in the batch sweep and in Step 0, and the same text in `agent-context/session-policy.md`, `agent-context/session-start.md`, `agent-context/stop-recheck.md`, `hooks/host-input.py`, `hooks/remind-post-merge-cleanup.sh`, `hooks/AGENTS.md` and the `worktree-isolation/SKILL.md` teardown row.
- New: `skills/worktree-isolation/scripts/worktree-self-cleanup.sh` and its test (registered in `Makefile` and `scripts/select-affected-tests.py`).
- Register: a superseding row; the two retired anchors are waived in `register-firing-path-resolution.rb`.
- Version 0.23.0: the change alters the always-on contract and the Stop recheck.

## Out of scope

Unchanged: the integration criterion, the ignored scan and rescue, release-branch and permanent-branch keeps, remote-branch rules, sweep semantics, and the playbook line telling handoff briefs not to say "keep the worktree".

## Validation

See `evidence/validation.md`.
