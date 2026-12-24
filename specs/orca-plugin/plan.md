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
- The worker runs on the desktop. An agent on an SSH host or a paired machine cannot read its files.

Tried with a throwaway prototype, results in [validation.md](evidence/validation.md): a terminal launch in Orca 1.4.322 started `claude --plugin-dir <plugin folder>`, and that session read the plugin's skills instead of the installed copy. Orca did not call the hook for an agent started as a chat.

## Design

1. **`packages/orca-plugin/`** holds the source: `worker.mjs`, `README.md`, the manifest without a version, and `AGENTS.md`. The manifest sits here rather than at the repository root because Orca cannot install `main` anyway, and a root manifest would suggest that it can.
2. **`packages/ccl-skills-npm/scripts/orca-plugin.mjs`** builds the plugin tree from a release commit with Git plumbing and pushes it as tag `vX.Y.Z`.
3. **The release workflow** runs that script in its own job after `github-release`.

### Worker

For `agent.launch.before` the worker returns nothing, which leaves the launch unchanged, unless all of these hold:

- the platform is macOS or Linux, which are the platforms the hooks support;
- the agent is `claude` and the command starts with the bare word `claude`;
- Claude Code has no `ccl-skills` plugin recorded in `installed_plugins.json`, enabled or not. An installed copy keeps its own update channel, and a disabled one was turned off on purpose;
- `workspace.list` shows the workspace on this machine (`hostId` is `local` or null).

It then inserts `--plugin-dir '<plugin folder>'` after `claude`. An error is logged and leaves the launch unchanged. The worker reads one file and calls one host method. It makes no network request and writes nothing.

Access asked for: the full-access profile that any worker needs, one hook, and `workspace:read`.

### Release tag

- The tree holds the runtime files the Antigravity archive already ships (`skills/`, `hooks/`, `agent-context/`, `scripts/owner-dispatch/`, without repository tests), `.claude-plugin/plugin.json`, the licence, the worker, its README and the manifest with the release version.
- The commit has no parent and no `.github/`. GitHub can refuse a workflow token that pushes a commit whose workflow files differ from its parent's. The commit message names the source commit.
- Author, committer and dates come from the source commit, so a rerun builds the same commit. If the tag already points to it, the job succeeds. If the tag points elsewhere, the job fails and never moves it.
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
| The new job breaks an npm release | It is a separate job after `github-release`; npm, the release page and `stable` are finished by then |
| GitHub refuses the tag push | The job fails visibly. A maintainer can run the same script from the tagged checkout |
| `v*` tags are not covered by the tag ruleset | Extending the ruleset is an administration change for the owner; the release guide names it |
| Orca updates the plugin while a session runs | Orca controls the old folder. Not tested; the README tells people to restart open sessions after an update |

Identity, money, quota, tenant data and stored data: not touched. The release workflow is a shared release surface, so the change gets a review and a challenge.

## Acceptance

| ID | Behaviour | Check |
| --- | --- | --- |
| O1 | A local Claude launch gets the plugin folder, with the rest of the command unchanged | Unit test that runs the command through `sh`; real launch in Orca |
| O2 | Other agents, other commands, remote or unknown workspaces, Windows, an existing install and errors leave the launch unchanged | Unit tests, one per case |
| O3 | The release tree is complete, under the limits, versioned, and has no `.github/`, `specs/` or tests | Test on this repository's HEAD; `orca plugin inspect` |
| O4 | A rerun is a no-op and a tag that points elsewhere is never moved | Test with a bare Git remote |
| O5 | The built plugin loads all skills and hooks in Claude Code | `claude -p --plugin-dir <tree>` init event |
| O6 | The job runs only after `github-release`, with only `contents: write` | Workflow test |

After the merge: the topic, the next release (which creates the first `vX.Y.Z` tag) and a check that `https://orca.dev/plugins/ccoalm/ccl-skills` lists it. The directory has not been shown to accept a tag outside `main`; that check settles it.
