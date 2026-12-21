## @ccoalm/ccl-skills 0.24.0

This minor release stops Claude Code from repeating a finished summary in sessions that contain large images. Under Orca, it also closes the terminal of a session that has merged its work and has nothing left to do. The Stop hooks give new verdicts, so restart every host after the update.

### Fixed

- Claude Code: when the assistant stops for a decision and the recheck changes nothing, a one-line confirmation above the `proposed-next:` line is enough again in interactive sessions with a later record over 1 MiB (usually an image) or more history than the hook reads. Before, the whole summary was written a second time. Codex and Antigravity sessions that could not be read in full still ask for the full hand-back.

### Changed

- Cleanup after a merge, under Orca: every terminal agent now follows one rule. `worktree-isolation/scripts/worktree-self-cleanup.sh <path>` prints a cleanup code and the exact final line to use, `proposed-next: done — <evidence> <code>`. The agent ends its last reply with that line once all work is finished. A background process then checks that the session has ended and that nothing else uses the tree, closes only that pane, checks again, and removes the worktree and the merged local branch through Orca.
- If a check fails before the pane closes, the pane, tree and branch stay. If one fails afterwards, the pane is gone but the tree and branch can remain. The log, `worktree-self-cleanup.log` in the repository's common Git directory, says `kept` when removal was not attempted and `incomplete` when an attempt could not be confirmed; Orca may still finish it. Check `git worktree list` and the branch from the main checkout before cleaning up by hand.
- Codex: when the assistant answers a cleanup reminder by keeping the worktree without checking anything, the Stop hook can ask once who set that restriction and whether it still applies. It recognizes common wordings only and never deletes anything.

### Upgrade

- npm installations: unset `CCL_SKILLS_REPO` if you set it, because OpenCode would copy from that checkout. Then run `npx @ccoalm/ccl-skills@latest update --yes`, or `npx @ccoalm/ccl-skills@latest update --host <host> --yes` for one host. Start a new session or restart the host.
- Installations made from a Git checkout, OpenCode included: run `make update` from an updated checkout. If `make install-opencode` also put a copy of the skills in `~/.agents/skills`, which dsh can read, run `make update-opencode` too; refresh a copy installed any other way with the command that created it. Then restart the host. Check that the installed commit matches the `ccl-skills-v0.24.0` tag. Codex asks you to review the plugin hooks again.
- OpenCode plugins added directly with `opencode plugin add`: run `opencode plugin update 'git+https://github.com/ccoalm/ccl-skills.git#stable'`, then restart OpenCode.

### Compatibility

- No configuration file changes. `WORKTREE_SELF_CLEANUP_TIMEOUT_MS` sets how long the Orca cleanup waits (default one hour).
- Do not type into a pane that has announced its cleanup. Input sent just as the pane closes can be lost.
- Closing the pane needs a local Linux machine and session records that Orca can verify. Elsewhere under Orca the tree is kept.
- Without Orca, a Codex session recognized by its `CODEX_*` environment variables now keeps the tree. Other sessions still remove it after a short delay (`WORKTREE_SELF_CLEANUP_DELAY`, default 5 seconds).
- A background job that has left the terminal's process tree and runs outside the worktree may not be noticed. Check for one before scheduling the cleanup.

### Recovery

- npm installations: unset `CCL_SKILLS_REPO` if you set it, then run `npx @ccoalm/ccl-skills@0.23.1 update --host <host> --yes --allow-downgrade` for each host. This restores the host's files and leaves a globally installed CLI as it is. Turn off automatic updates first with `npx @ccoalm/ccl-skills@latest auto-update disable --host <host>` if you enabled them, or the next run installs the latest version again.
- Git installations follow the `stable` branch, so `make update` from the 0.23.1 tag still installs the current release. Wait for a fixed release there.
- If a publication step fails, follow "Recover partial releases" in `docs/npm-release.md`.
