## @ccoalm/ccl-skills 0.19.2

This patch release makes the CCL plugin load on OpenCode 2.4 and later 2.x. In 0.19.1 and earlier the plugin fails to load there, so no CCL hook runs on OpenCode 2. Claude Code, Codex and Antigravity behave as in 0.19.1.

### Fixed

- OpenCode 2: one plugin file now serves OpenCode 1.x and 2.x. On 2.x it runs the same session, tool, prompt, subagent and stop behaviors as on 1.x, and guards `edit`, `write` and `patch`.

### Changed

- OpenCode 2 merge grants: only a top-level session's own prompt grants a merge. A subagent, automation or goal does not. Creating an automation that would push or merge is refused, and an automation's own run never uses a grant.
- Supported OpenCode versions: `install`, `update` and `doctor` accept OpenCode 1.4 or later 1.x, and 2.4 or later 2.x. Any other version, or a version they cannot read, is refused with `host-unsupported` (exit `4`). `scripts/install-opencode.sh` refuses the same versions when `opencode` is on `PATH`.

### Known gaps

- The paths opened by OpenCode 2's experimental `codemode_agents`, `full_codemode` and `machines` flags are not guarded. Release builds leave these flags off.
