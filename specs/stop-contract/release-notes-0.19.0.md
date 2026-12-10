## @ccoalm/ccl-skills 0.19.0

This release changes when the Stop hook lets a turn end on Claude Code and Codex, so it is a minor version. OpenCode's idle event carries no final message, so these checks do not run there.

### Changed

- A final that names a step the agent can still run — a recommendation, something not done yet (「还没做」, 「尚未推送」), an announced next step, including inside a `done —` or `none —` label — now gets the one decision recheck even when the turn shows no tool work. Advice on an option the user is asked to choose does not count as a step. Nothing running is not the same as nothing to do.
- A `blocked:` line states its proof: `blocked: refused — <the refusal a tool returned, secrets redacted>` or `blocked: reserved — 「<exact words>」 (<where>)`. The agent's own judgment that a step needs permission is not a proof; both Stop reminders say so.
- A wait on a decision the user reserved ends the turn with no recheck when its quote (at least six characters) is something the user said in the session, not quoted, blockquoted or negated, or is in the committed root `AGENTS.md`, `CLAUDE.md` or `CODEOWNERS`, or the user's global instruction files, and the final names no runnable step. A `none` status answer that asks the user to choose between options, with no runnable step, also ends the turn. A design Q&A whose waits are written this way is no longer rechecked on every turn; a quote that is not found gets a one-sentence correction.
- `proposed-next: done — <evidence>` is a status label.

### If you removed the Stop hook locally

Some installs removed the `proposed-next-stop.sh` entry from the plugin's `hooks.json` after repeated rechecks in decision Q&A, which also makes `ccl-skills update` refuse because the installed snapshot changed. To restore it:

1. Put back the original `hooks.json` byte for byte: from the backup you kept, or from the package of the version you have installed (`npm pack @ccoalm/ccl-skills@<installed version>`, file `package/dist/assets/marketplace/plugins/ccl-skills/hooks/hooks.json`). A missing file is refused like an edited one.
2. Run `ccl-skills update --yes --host claude`.
3. Run `ccl-skills doctor --host claude` to check the installation.
