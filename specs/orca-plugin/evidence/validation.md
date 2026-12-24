# Validation record

## Prototype, 2026-12-24

The prototype was a gated worker (not committed) that acted only in one test workspace while a marker file existed. It ran on macOS 26.7.3 with Orca 1.4.322 and Claude Code 2.1.322, and was unloaded and deleted afterwards.

- `orca plugin inspect` on a copy of `main` with a manifest: exit code 2, `plugin exceeds the 2000-entry limit`. The same copy without `specs/`: exit code 0, 1,500 files.
- `orca plugin validate` with `contributes.skills` set: exit code 2, `is reserved for agent skills and must be empty for now`.
- `claude -p --plugin-dir <trimmed copy>` with Claude Code 2.1.354 on Linux, with `ccl-skills` also installed: 33 skills, no duplicates, one `ccl-skills` plugin whose path was the trimmed copy, and its session-start hook ran.
- Terminal launch in Orca: the hook received `claude '--dangerously-skip-permissions' '--' '<prompt>'`, and the process list showed `claude --plugin-dir <plugin folder> --dangerously-skip-permissions ...`. The session transcript named the plugin folder twice and the installed copy never. The Claude login on that machine had expired, so the model gave no answer.
- Chat launch in Orca: the hook was not called.

## Candidate, 2026-12-24

- `node --test test/orca-plugin.test.mjs` before the build script existed: failed with `ERR_MODULE_NOT_FOUND` (external). After it: 8 of 8 passed.
- Mutation check in a separate clone: 26 single changes to `worker.mjs`, `orca-plugin.mjs` and `finish-release.mjs`. The first pass left 3 undetected. One showed that a check on the agent name was redundant, so it was removed; two led to stricter assertions. In the second pass all remaining 25 were detected.
- `orca plugin inspect` on the built tree first failed with exit code 2: `capabilities[0]: must be an object`. After the fix: exit code 0, 616 files, 10,603,818 bytes.
- `orca plugin install` of the built tree on macOS with Orca 1.4.322: exit code 3, waiting for approval. Nothing was installed.
- Not done yet: the installed plugin in a real terminal launch (O5).

## Directory rules

The community catalogue lists `annt13/rptkit` 0.3.0 and `gengdy1545/texpane` 0.2.2. For both, GitHub reports no common ancestor between the default branch and the tag, and the default branch has no `orca-plugin.json`.

## Code review, 2026-12-24

Gemini reviewed the committed candidate and reported one P1, four P2 and three P3 findings.

| Finding | Result |
| --- | --- |
| P1 Skipped launches must call `next(event)` | Rejected. `plugin-host-api.md` says "return nothing to pass", and Orca's own hook template returns nothing |
| P2 An incomplete workspace list is skipped silently | Fixed: logged, with a test |
| P2 A symlinked project path misses an existing install | Fixed, with a test |
| P2 Unexpected shapes of the event or the record | Rejected. They raise an error inside the `try`, which logs it and leaves the launch unchanged. The host API types `env` as always present |
| P2 The source manifest may gain `version` or `publisher` | Fixed: the test on this checkout refuses both |
| P3 Limits are measured before the manifest is rewritten, and on files only | Rejected. The plugin has 616 of 2,000 files and 10.6 of 50 MiB, and the directory runs Orca's own check |
| P3 The test misses `*.test.sh` files | Fixed |
| P3 An error code in this record needs a marker | Fixed |
