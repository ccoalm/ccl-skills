## @ccoalm/ccl-skills 0.23.0

This minor release changes what the always-on contract and the Stop recheck say about cleaning up after a merge, so every host gets a new verdict for stops that kept the session's own worktree.

### Changed

- Worktree self-cleanup: a session is no longer an occupant of the integrated worktree it works in. After the ignored-file scan and rescue, it makes the new `worktree-isolation/scripts/worktree-self-cleanup.sh <path>` its last command. The script checks in the foreground and refuses the main checkout, a detached HEAD, the default and common permanent branches, release branches, uncommitted or untracked files, unreviewed ignored files and a tip `git branch -d` would refuse. A detached process then removes the tree and local branch once the session is idle: under Orca it waits for `orca terminal wait --for tui-idle`, elsewhere for a short delay (default 5 seconds). Before deleting, it rechecks branch, tip, tree and ignored files, never forces removal, and logs to `worktree-self-cleanup.log` in the repository's common git directory.
- The same applies after a session hands remaining work to a session in another tree.
- Removed: the host-release proof, the out-of-tree cleanup record (`.work/lanes/<slug>.cleanup.md`) and the cleanup handoff to a new session. A tree is kept only while another session or process uses it, or while a migration or deploy in it is unfinished.
- Post-merge reminders (`hooks/host-input.py`, `hooks/remind-post-merge-cleanup.sh`), the stop recheck, the session policy and session start now say the same.

### Upgrade

- npm installations: run `npx @ccoalm/ccl-skills@latest update --yes` (or `--host <host>`), then start a new session or restart the host.
- Claude Code and Codex Git installations: run `make update` from an updated checkout, then restart the host. Check that the installed commit matches the `ccl-skills-v0.23.0` tag. Codex asks you to review the plugin hooks again.
- OpenCode can follow the same commit with `opencode plugin add 'git+https://github.com/ccoalm/ccl-skills.git#stable'`.

### Compatibility

- No configuration changes. Existing `.work/lanes/*.cleanup.md` records are no longer read; remove such trees by hand or with `worktree-sweep.sh`.
- On hosts without Orca, a session that a Stop hook keeps working for longer than the delay loses its working directory; `WORKTREE_SELF_CLEANUP_DELAY` sets the delay in seconds.

### Recovery

- To return to 0.22.0, run `npx @ccoalm/ccl-skills@0.22.0 update --host <host> --yes --allow-downgrade`. Git installs can pin the `ccl-skills-v0.22.0` tag.
- If a publication step fails, follow "Recover partial releases" in `docs/npm-release.md`.
