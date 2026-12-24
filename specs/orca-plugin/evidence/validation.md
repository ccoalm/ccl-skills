# Validation record

## Prototype, 2026-12-24

The prototype was a gated worker (not committed) that acted only in one test workspace while a marker file existed. It ran on macOS 26.7.3 with Orca 1.4.322 and Claude Code 2.1.322, and was unloaded and deleted afterwards.

- `orca plugin inspect` on a copy of `main` with a manifest: exit code 2, `plugin exceeds the 2000-entry limit`. The same copy without `specs/`: exit code 0, 1,500 files.
- `orca plugin validate` with `contributes.skills` set: exit code 2, `is reserved for agent skills and must be empty for now`.
- `claude -p --plugin-dir <trimmed copy>` with Claude Code 2.1.354 on Linux, with `ccl-skills` also installed: 33 skills, no duplicates, one `ccl-skills` plugin whose path was the trimmed copy, and its session-start hook ran.
- Terminal launch in Orca: the hook received `claude '--dangerously-skip-permissions' '--' '<prompt>'`, and the process list showed `claude --plugin-dir <plugin folder> --dangerously-skip-permissions ...`. The session transcript named the plugin folder twice and the installed copy never. The Claude login on that machine had expired, so the model gave no answer.
- Chat launch in Orca: the hook was not called.
