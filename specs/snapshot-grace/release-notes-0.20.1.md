## @ccoalm/ccl-skills 0.20.1

This patch release fixes two installer problems: an update could remove the snapshot a running Claude Code session still loads hooks from, and Codex installs with large plugin catalogs could not be checked or updated.

### Fixed

- Claude Code: `ccl-skills update` no longer deletes the snapshot it replaces. A snapshot that stops being the current or previous one is recorded in `snapshots/.retired.json` and kept for 7 days, so sessions started on it keep working until they end; a later update removes it. A snapshot with no record counts as retired at that update, so a lost record delays removal instead of causing it.
- Codex: the installer lists plugins per marketplace (`codex plugin list -m <marketplace>`) for the two marketplaces it manages, instead of the full catalog. The full listing could exceed the output buffer or the 10-second probe timeout on accounts with remote catalogs, which made `doctor` and `update --host codex` fail. Each listing now has a 60-second limit and a 16 MiB output cap, and Git or remote-catalog rows from other marketplaces no longer fail parsing.
