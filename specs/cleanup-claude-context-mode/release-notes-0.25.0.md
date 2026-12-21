## @ccoalm/ccl-skills 0.25.0

This minor release lets worktree cleanup under Orca go ahead in Claude Code sessions that load the context-mode plugin. Before, it refused every time. The cleanup check now allows one more helper process, so restart every host after the update.

### Fixed

- Claude Code under Orca: `worktree-isolation/scripts/worktree-self-cleanup.sh <path>` no longer refuses with "another process uses the tree or terminal" just because the context-mode plugin is running. The check now accepts its `node <plugins>/cache/context-mode/context-mode/<version>/start.mjs` process and the `bun` process started from it. It accepts them only when they run from that plugin directory, outside the worktree being removed, with a socket as standard input and no other arguments. Any other process still blocks cleanup.

### Changed

- When cleanup refuses because another process uses the tree or terminal, the message now names up to five of those processes. Each entry shows the pid, the executable name and the first two command-line arguments, each cut to 80 characters, with any `user:password@` in a URI replaced by `***@`. Arguments after the second, the environment and the working directory are never shown. A refusal when the cleanup is scheduled is printed in the terminal. A refusal found later, after the background check has started, is written only to `worktree-self-cleanup.log` in the repository's common Git directory.

### Upgrade

- npm installations: run `npx @ccoalm/ccl-skills@latest update --yes`, or `npx @ccoalm/ccl-skills@latest update --host <host> --yes` for one host. Start a new session or restart the host.
- Installations made from a Git checkout, OpenCode included: run `make update` from an updated checkout, then restart the host. Check that the installed commit matches the `ccl-skills-v0.25.0` tag.
- OpenCode plugins added directly with `opencode plugin add`: run `opencode plugin update 'git+https://github.com/ccoalm/ccl-skills.git#stable'`, then restart OpenCode.

### Compatibility

- No configuration, command-line option or exit code changes. Only the refusal text gets longer.
- The rule matches context-mode's current plugin cache layout. If the plugin moves or changes how it starts, cleanup refuses again, and the message names the process.

### Recovery

- npm installations: run `npx @ccoalm/ccl-skills@0.24.1 update --host <host> --yes --allow-downgrade` for each host. Turn off automatic updates first with `npx @ccoalm/ccl-skills@latest auto-update disable --host <host>` if you enabled them, or the next run installs the latest version again.
- Git installations follow the `stable` branch, so `make update` from the 0.24.1 tag still installs the current release. Wait for a fixed release there.
- If a publication step fails, follow "Recover partial releases" in `docs/npm-release.md`.
