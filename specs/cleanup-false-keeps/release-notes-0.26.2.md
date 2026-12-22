## @ccoalm/ccl-skills 0.26.2

Under Orca, a merged worktree is now cleaned up reliably after its session finishes. Before this release, a normal finish could leave the worktree behind.

### Changed

- Under Orca, the session schedules the cleanup right after the merge, even when a deployment check or other work is still left. The cleanup waits without a time limit while the session works, was interrupted or has not reported completion.
- After the final reply with the cleanup receipt, it waits three minutes. Any message in that time stops it, and the next final reply with the receipt starts a new three minutes. Then it checks for other sessions, processes and changed files, closes the pane, and removes the worktree and its merged branch.
- The reminder after a merge stays quiet for a worktree whose cleanup was already scheduled in the same turn.

### Fixed

- A final reply longer than 1200 characters, new terminal output within seconds of the reply, or one more turn after a Stop hook no longer keeps the worktree.
- A failed check is now repeated. The worktree is kept only after three minutes of failures, with the reason in `worktree-self-cleanup.log`.

### Known limits

- Orca does not report typed text that was not sent. A draft left unsent for the three minutes is lost when the pane closes.
- New files written to the worktree after scheduling keep it. Run the script again in that case.

### Upgrade

- npm installations: run `npx @ccoalm/ccl-skills@latest update --yes`, or `npx @ccoalm/ccl-skills@latest update --host <host> --yes` for one host. Start a new session or restart the host.
- Installations made from a Git checkout, OpenCode included: run `make update` from an updated checkout, then restart the host. Check that the installed commit matches the `ccl-skills-v0.26.2` tag.
- OpenCode plugins added directly with `opencode plugin add`: run `opencode plugin update 'git+https://github.com/ccoalm/ccl-skills.git#stable'`, then restart OpenCode.
- Sessions started before the update keep the older cleanup.

### Compatibility

- No configuration, command-line option or exit code changes. Cleanup outside Orca is unchanged.

### Recovery

- npm installations: run `npx @ccoalm/ccl-skills@0.26.1 update --host <host> --yes --allow-downgrade` for each host. Turn off automatic updates first with `npx @ccoalm/ccl-skills@latest auto-update disable --host <host>` if you enabled them, or the next run installs the latest version again.
- Git installations follow the `stable` branch, so `make update` from the 0.26.1 tag still installs the current release. Wait for a fixed release there.
- If a publication step fails, follow "Recover partial releases" in `docs/npm-release.md`.
