## @ccoalm/ccl-skills 0.26.0

This minor release stops worktree cleanup under Orca from giving up with a bare `KeyError` when Orca leaves a field out of its reply. The cleanup check's outcome changes on every host, so restart every host after the update.

### Fixed

- Orca: after `worktree-isolation/scripts/worktree-self-cleanup.sh <path>`, the background check no longer keeps the tree with `kept <path>: KeyError` when a reply leaves out a field. This happened, for example, when a Stop hook sent the turn back right after the final reply, and `orca agent read` then returned no `state`. Orca documents a missing `state` as unknown, never done.
  - Unknown, such as `agent read` with no `state` or a finished agent with no last message: the check keeps waiting, up to the existing timeout. This also applies to the last check, after the session has been quiet for a few seconds. While it waits there, any new terminal output or a different reply still keeps the tree. A missing field never counts as passing.
  - Missing or malformed identity or terminal fields, including the terminal's last-output time, or a workspace without an address: the tree is kept, and the log gives the usual reason, such as `cannot verify originating terminal`.
  - A turn the Stop hook sent back is still kept, now with the reason `another turn started`. Schedule cleanup again from the session's last command, as before.

### Changed

- When the check stops on an error it did not anticipate, `worktree-self-cleanup.log` in the repository's common Git directory, and the refusal printed at scheduling, now give the error's message as well as its type, such as `KeyError 'close'`. The message is cut to 200 printable characters.
- A cleanup that runs out of time while waiting on an unknown state now says so, such as `timeout while the transcript state is unknown`.

### Upgrade

- npm installations: run `npx @ccoalm/ccl-skills@latest update --yes`, or `npx @ccoalm/ccl-skills@latest update --host <host> --yes` for one host. Start a new session or restart the host.
- Installations made from a Git checkout, OpenCode included: run `make update` from an updated checkout, then restart the host. Check that the installed commit matches the `ccl-skills-v0.26.0` tag.
- OpenCode plugins added directly with `opencode plugin add`: run `opencode plugin update 'git+https://github.com/ccoalm/ccl-skills.git#stable'`, then restart OpenCode.

### Compatibility

- No configuration, command-line option or exit code changes.

### Recovery

- npm installations: run `npx @ccoalm/ccl-skills@0.25.0 update --host <host> --yes --allow-downgrade` for each host. Turn off automatic updates first with `npx @ccoalm/ccl-skills@latest auto-update disable --host <host>` if you enabled them, or the next run installs the latest version again.
- Git installations follow the `stable` branch, so `make update` from the 0.25.0 tag still installs the current release. Wait for a fixed release there.
- If a publication step fails, follow "Recover partial releases" in `docs/npm-release.md`.
