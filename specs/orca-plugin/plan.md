# Orca plugin from this repository

## Goal

People who run agents in the Orca desktop app can find CCL Skills in the [Orca plugin directory](https://orca.dev/plugins) and install it there. Claude Code terminals that Orca starts then have the skills and hooks, without the npm or Git install.

The requester asked for this repository to support Orca directly, without a second repository.

## What Orca allows

Checked on 2026-12-24 against `plugin-authoring.md`, `plugin-host-api.md` and `plugin-manifest.md` in `stablyai/orca`, the directory's [listing rules](https://orca.dev/plugins/add), and the CLI of Orca 1.4.318.

- The directory lists the newest `vX.Y.Z` tag of a public repository that has the `orca-plugin` topic, a valid root `orca-plugin.json` and a licence. Release tags here are `ccl-skills-vX.Y.Z`, which do not match.
- A plugin holds at most 2,000 files and 50 MiB. `main` has 4,003 files, 2,504 of them in `specs/`. `orca plugin inspect` refuses it.
- `contributes.skills` is reserved and must stay empty. A manifest alone cannot ship skills.
- A worker can handle `agent.launch.before` and change the launch command. Orca ignores a handler that throws or takes over 2 seconds, and starts the agent unchanged.
- The directory accepts a tag that shares no history with the default branch, and a default branch without a manifest. The [community catalogue](https://github.com/stablyai/orca-community-plugins) lists `annt13/rptkit` and `gengdy1545/texpane`, which have both.
- The worker runs on the desktop. An agent on an SSH host or a paired machine cannot read its files.

Tried with a throwaway prototype, results in [validation.md](evidence/validation.md): a terminal launch in Orca 1.4.322 started `claude --plugin-dir <plugin folder>`, and that session read the plugin's skills instead of the installed copy. Orca did not call the hook for an agent started as a chat.

## Design

1. **`packages/orca-plugin/`** holds the source: `worker.mjs`, `README.md`, the manifest without a version, and `AGENTS.md`. The manifest sits here rather than at the repository root because Orca cannot install `main` anyway, and a root manifest would suggest that it can.
2. **`packages/ccl-skills-npm/scripts/orca-plugin.mjs`** builds the plugin tree from a release commit with Git plumbing and pushes it as tag `vX.Y.Z`.
3. **`finish-release.mjs`** calls it last, after it has confirmed that this version is npm `latest` and GitHub Latest and has moved `stable`. A superseded or historical release returns earlier and gets no Orca tag. The workflow file does not change.

### Worker

For `agent.launch.before` the worker returns nothing, which leaves the launch unchanged, unless all of these hold:

- the platform is macOS or Linux, which are the platforms the hooks support;
- the command starts with the bare word `claude`;
- the next word is not a subcommand such as `mcp`: it is absent, an option or a quoted prompt;
- `workspace.list` shows the workspace on this machine (`hostId` is exactly `local` or null). A launch names a worktree as `<project ID>::<path>`, while Orca 1.4.322 lists it under another ID, so the worker compares project and path too. If the same project and path are listed on two machines, the launch stays unchanged;
- Claude Code has no `ccl-skills` plugin recorded for this workspace, enabled or not. An installed copy keeps its own update channel, and a disabled one was turned off on purpose. The record is `plugins/installed_plugins.json` in `CLAUDE_CONFIG_DIR`, else in `~/.claude`. A missing file means nothing is installed. An entry with a `projectPath` counts only for workspaces inside that path.

It then inserts `--plugin-dir='<plugin folder>'` after `claude`. The equals sign keeps a prompt that follows from being read as another folder: Claude Code 2.1.20 accepts several folders after a space. Any other error, such as an unreadable record, an incomplete workspace list or a workspace that Orca does not list, is logged and leaves the launch unchanged. The worker reads one file and calls one host method. It makes no network request and writes nothing.

Access asked for: the full-access profile that any worker needs, one hook, and `workspace:read`.

### Release tag

- The tree holds `skills/`, `hooks/` (with the `hooks/hooks.json` that Claude Code reads), `agent-context/` and `scripts/owner-dispatch/` without repository tests, `.claude-plugin/plugin.json`, the licence, the worker, its README and the manifest with the release version.
- The commit has no parent and no `.github/`. GitHub can refuse a workflow token that pushes a commit whose workflow files differ from its parent's. The commit message names the source commit.
- Author, committer and dates come from the source commit, so a rerun builds the same commit. If the tag already points to it, the step succeeds. If the tag points elsewhere, the step fails and never moves it.
- File modes are copied from the source commit. Claude Code runs most hooks directly, so they need the execute bit.
- The build fails above Orca's limits, on a mode other than a regular file, and when the release commit has no worker.

### Rejected

- **A second repository**: ruled out by the requester, and it would need its own release process.
- **Bringing `main` under 2,000 files**: `specs/` is saved evidence that must stay.
- **Running the npm installer from the plugin**: it changes the user's global setup for every tool, which an Orca plugin should not do on install.
- **Codex and OpenCode launches**: they have no flag that loads a plugin folder for one session. The README points to the npm installer.

## Risks

| Risk | Handling |
| --- | --- |
| A bad command stops Claude from starting | Only a bare `claude` command changes; Orca itself passes `--plugin-dir` to Claude; every other case and every error passes through |
| The path contains spaces or quotes | POSIX single-quote escaping, tested through a real shell |
| The new step breaks an npm release | It runs last, when npm, the release page and `stable` are finished. `npm test` builds the tree from the checked-out commit in CI and again before `npm publish`, so a packaging error stops the release earlier |
| GitHub refuses the tag push | The job fails visibly and can be rerun |
| `v*` tags are not covered by the tag ruleset | An administration change for the owner. The release guide says to use a separate rule that blocks updates and deletion only: the workflow must still create the tag |
| Orca updates the plugin while a session runs | Orca controls the old folder. Not tested; the README tells people to restart open sessions after an update |

Identity, money, quota, tenant data and stored data: not touched. The release workflow is a shared release surface, so the change gets a review and a challenge.

## Acceptance

| ID | Behaviour | Check |
| --- | --- | --- |
| O1 | A local Claude launch gets the plugin folder, with the rest of the command unchanged | Unit test that runs the command through `sh`; real launch in Orca |
| O2 | Other agents, other commands, remote or unknown workspaces, Windows, an existing install and errors leave the launch unchanged | Unit tests, one per case |
| O3 | The release tree is complete, under the limits, versioned, and has no `.github/`, `specs/` or tests; hooks keep the execute bit | Test on this repository's HEAD; `orca plugin inspect` |
| O4 | A rerun is a no-op and a tag that points elsewhere is never moved | Test with a bare Git remote |
| O5 | The plugin, once Orca has installed it, loads all skills in Claude Code and its hooks run | Install the built tree in Orca, start a Claude terminal, read the session transcript |
| O6 | Only the confirmed latest release gets a tag | `finish-release` test |

After the merge: the topic, the next release (which creates the first `vX.Y.Z` tag) and a check that `https://orca.dev/plugins/ccoalm/ccl-skills` lists it.

## Plan review

Gemini reviewed the first version on 2026-12-24 and reported five P1 and three P2 findings. All were checked against the source. Seven changed the plan: tag only after the confirmed release, `hooks/hooks.json`, file modes, the installed-plugin record, the check before `npm publish`, a separate ruleset, and subcommands and `hostId`. The eighth asked for a trial listing from a disposable repository; the two listed plugins named above answer it. One suggestion was not taken: skipping commands that already carry `--plugin-dir`. Claude Code documents the flag as repeatable, and someone who loads another plugin that way should still get this one.
