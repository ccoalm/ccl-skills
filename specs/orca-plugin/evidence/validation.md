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

## Installed plugin, 2026-12-24

The built tree was installed with `orca plugin install` on macOS with Orca 1.4.322 and Claude Code 2.1.322. That machine also has CCL Skills installed in Claude Code, so a second copy was tested in which the worker looks for another plugin name and does not find that install. Each copy got one terminal launch per round.

| Round | Build as released | Copy that ignores the existing install |
| --- | --- | --- |
| 1 | Launch unchanged | Launch unchanged, nothing logged: a fault |
| 2, after the fix | Launch unchanged, nothing logged, as intended | `claude --plugin-dir=<Orca's installed plugin folder> --dangerously-skip-permissions ...` |

- The fault: the worker compared the launch's `workspaceId` with the `id` in `workspace.list`. Orca gives a worktree different values there, so the plugin would never have acted. The unit tests used one made-up ID for both. With IDs in Orca's format, 4 of 8 tests failed before the fix and all 8 passed after it.
- In round 2 the transcript of the copy named Orca's plugin folder and not the installed one. It had no hook error and no `permission denied`. The installed folder kept the execute bit on 38 shell scripts.
- Orca adds its own `--plugin-dir` for its agent view to the same command. Both were passed.
- Not covered: a model reply, because the Claude login on that machine had expired, and a machine without CCL Skills.
- Afterwards the plugin was uninstalled, and the test terminals and files were removed.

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

## Challenge, 2026-12-24

The first run ended without a result: `total_timeout`. In the second, Gemini challenged commit `b298c8b8` and reported one P1 finding: with a space after `--plugin-dir`, Claude Code can read a prompt that follows as another folder and lose it.

Confirmed and fixed. Claude Code 2.1.20 declares `--plugin-dir <paths...>`, and with the space it answered `Input must be provided either through stdin or as a prompt argument`. With `--plugin-dir=<folder>` it kept the prompt. Claude Code 2.1.354 accepts both forms.

## Review of the later changes, 2026-12-24

Gemini reviewed the changes from `b298c8b8` to `f21f5edf` and reported two P2 findings and one P3.

| Finding | Result |
| --- | --- |
| P2 One local match in an incomplete workspace list does not rule out the same project and path on another machine | Fixed: an incomplete list always leaves the launch unchanged and is logged. The new test failed before the fix |
| P2 The symlink test no longer reached the check it names | Fixed. The test now fails when the worker stops resolving symlinks |
| P3 A missing project ID is compared as the text `null` | Rejected. It needs a project whose ID is that text, and a match on another machine only leaves the launch unchanged |
