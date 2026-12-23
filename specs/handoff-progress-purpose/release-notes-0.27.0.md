## @ccoalm/ccl-skills 0.27.0

You can now turn off automatic continuation, and each progress item in a hand-back names its task and purpose. This minor release changes when the Stop hooks let a turn end and what a session loads at startup, so restart every host after the update.

### Added

- **A switch for automatic continuation.** By default an agent that names an authorized next step is asked to carry it out. Tell the agent `关闭自动推进下一步` (turn off automatic continuation), or put this at the top of `~/.config/ccl-skills/handoff-style.md`:

  ```
  ---
  auto_continue: off
  ---
  ```

  The agent still finishes what you asked for, with its fixes, tests and review, then names the next step without starting it. The setting covers all projects. Set it to `on` or delete the line to go back.
- **A question before the first source edit.** Once per session, and again after compaction, the agent is asked which step before the user gets the result has never been seen working in a real environment. It has to check that step before building on it. The question gives no extra permissions.

### Changed

- **Progress items in a hand-back.** Each title in the current-progress section states the task and what it is for. Results go underneath. A title such as "all five changes are done" no longer meets the format.
- **Repeated fixes.** When the same decision has been fixed twice, or each fix moves the failure elsewhere, `defect-diagnosis` replaces what the decision relies on instead of adding another condition. One-off defects still get the smallest fix.
- **Shorter skill descriptions.** The 33 descriptions went from 15,833 to 5,419 characters in total, so Claude Code is less likely to cut them off in its skill list. No skill was removed.
- **Updated references.** Outdated version advice was replaced in 11 skills, for example on Gemini models, the Python type checker `ty` and Playwright component testing.

### Fixed

- `gh pr merge --help` and `glab mr merge --help` are no longer blocked as merges. Commands with complex quoting can still be blocked.
- The first source edit is no longer sent back for skill loading when a suitable language skill is already loaded for every file. The question above then comes as a note and does not block the edit.
- Claude Code is no longer told to read long files in small chunks. Other hosts keep that rule.
- OpenCode: when a later file in a patch is blocked, risk notes for earlier files are no longer lost.
- The routing reminder no longer disappears in projects that contain a file named like a Python standard module, such as `selectors.py`.

### Upgrade

- npm installations: run `npx @ccoalm/ccl-skills@latest update --yes`, or `npx @ccoalm/ccl-skills@latest update --host <host> --yes` for one host. Start a new session or restart the host.
- Installations made from a Git checkout, OpenCode included: run `make update` from an updated checkout, then restart the host. Check that the installed commit matches the `ccl-skills-v0.27.0` tag.
- OpenCode plugins added directly with `opencode plugin add`: run `opencode plugin update 'git+https://github.com/ccoalm/ccl-skills.git#stable'`, then restart OpenCode.

### Compatibility

- Automatic continuation stays on unless you turn it off. `auto_continue` is the only new setting. An existing `handoff-style.md` keeps working; if it already starts with a `---` block, add the line inside that block.
- No command-line option or exit code of the `ccl-skills` CLI changes.

### Recovery

- npm installations: run `npx @ccoalm/ccl-skills@0.26.2 update --host <host> --yes --allow-downgrade` for each host. Turn off automatic updates first with `npx @ccoalm/ccl-skills@latest auto-update disable --host <host>` if you enabled them, or the next run installs the latest version again. Version 0.26.2 ignores `auto_continue`.
- Git installations follow the `stable` branch, so `make update` from the 0.26.2 tag still installs the current release. Wait for a fixed release there.
- If a publication step fails, follow "Recover partial releases" in `docs/npm-release.md`.
