## @ccoalm/ccl-skills 0.20.1

This patch release keeps replaced Claude Code snapshots available for running sessions, scopes Codex plugin probes to the managed marketplaces, and enforces default handoff sections and popup question context.

### Added

- Handoff format and popup question checks: under the default handoff style, Stop hand-backs (decisions, confirmations, waits, and proven reserved waits after work) that omit `【A】当前进展`, or mention a numbered or linked MR or PR without `【B】MR/PR 摘要`, receive one inline template reminder per user turn. The PreToolUse hook `guard-question-context.sh` (Claude Code `AskUserQuestion`, OpenCode `question`) denies bare popup questions that carry no state sentence before the ask. A non-empty user `handoff-style.md` turns both checks off.

### Fixed

- Claude Code: `ccl-skills update` no longer deletes a replaced snapshot immediately. Snapshots leaving the current and previous slots are recorded in `snapshots/.retired.json` and kept for a 7-day grace period so running sessions started on them keep loading hooks until they end (sessions open past 7 days still need a restart after a later update prunes the expired directory). A missing or unreadable ledger record counts as retired at that update, non-regular ledger files are ignored, and mutating Claude operations serialize through `ccl-skills-npm.lock`.
- Codex: `ccl-skills` lists plugins per managed marketplace (`codex plugin list -m ccl-skills-npm` and `-m ccl-skills`) instead of enumerating every catalog, preventing 1 MiB buffer overflows and 10-second timeouts on accounts with remote catalogs. Each listing runs with a 60-second limit and a 16 MiB output cap, rejects subprocess errors even on zero exit status, and parses uninstalled blank-version rows, local paths containing consecutive spaces, Git URLs, and remote-catalog sections.
