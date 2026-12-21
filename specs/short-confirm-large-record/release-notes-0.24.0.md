## @ccoalm/ccl-skills 0.24.0

This minor release stops Claude Code from repeating a finished summary in sessions that contain large images, and closes the Orca terminal of a session that has merged its work and has nothing left to do. The Stop hooks give new verdicts, so every host should restart after the update.

### Fixed

- Claude Code: when the assistant stops for a decision and the recheck changes nothing, one line of confirmation is enough again in sessions with a record over 1 MiB (usually an image) or more history than the hook reads. Before, the whole summary was written a second time. Codex and Antigravity sessions that could not be read in full still ask for the full hand-back.

### Changed

- Cleanup after a merge, under Orca: every terminal agent now follows one rule. `worktree-isolation/scripts/worktree-self-cleanup.sh <path>` prints a cleanup code. The agent adds it to its last `proposed-next: done` line once all work is finished. A background process then checks that the session has ended and that nothing else uses the tree, closes only that pane, and removes the worktree and the merged local branch through Orca. Follow-up work, another terminal, changed files, an unclear state or the time limit keep everything in place.
- Codex: if the assistant answers a cleanup reminder by keeping the worktree without checking anything, it is asked once who set that restriction and whether it still applies. The reminder never deletes anything.

### Upgrade

- npm installations: run `npx @ccoalm/ccl-skills@latest update --yes` (or `--host <host>`), then start a new session or restart the host.
- Claude Code and Codex Git installations: run `make update` from an updated checkout, then restart the host. Check that the installed commit matches the `ccl-skills-v0.24.0` tag. Codex may ask you to review the plugin hooks again.
- OpenCode can follow the same commit with `opencode plugin add 'git+https://github.com/ccoalm/ccl-skills.git#stable'`.

### Compatibility

- No configuration file changes. `WORKTREE_SELF_CLEANUP_TIMEOUT_MS` sets how long the Orca cleanup waits (default one hour).
- Closing the pane needs a local Linux machine and session records that Orca can verify. Elsewhere under Orca the tree is kept.
- Without Orca, Codex now keeps the tree. Other hosts still remove it after a short delay (`WORKTREE_SELF_CLEANUP_DELAY`, default 5 seconds).
- A background job that has left the terminal's process tree and runs outside the worktree may not be noticed. Check for one before scheduling the cleanup.

### Recovery

- To return to 0.23.1, run `npx @ccoalm/ccl-skills@0.23.1 update --host <host> --yes --allow-downgrade`. Git installs can pin the `ccl-skills-v0.23.1` tag.
- If a publication step fails, follow "Recover partial releases" in `docs/npm-release.md`.
