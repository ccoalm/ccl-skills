# Install, update and remove

For the short version, see [Quick start](../README.md#quick-start).

## Supported tools

Use `npx` to run the package without installing it globally. If the registry still returns `E404`, use the checkout alternative.

| Tool | Install from this repository |
| --- | --- |
| Claude Code | `npx @ccoalm/ccl-skills@latest install --host claude` or `make install` |
| Codex | `npx @ccoalm/ccl-skills@latest install --host codex` or `make install` |
| OpenCode | `npx @ccoalm/ccl-skills@latest install --host opencode` or `make install`; [`scripts/install-opencode.sh --project`](../scripts/install-opencode.sh) installs only inside the checkout |
| dsh (optional Skills) | `npx @ccoalm/ccl-skills@latest install --host dsh` or `make install-dsh` |
| Antigravity (`agy` CLI, IDE, app) | `npx @ccoalm/ccl-skills@latest install --host antigravity` or `make install-antigravity` |
| Claude Code terminals in the Orca desktop app | The [Orca plugin](#install-in-orca), if CCL Skills is not installed in Claude Code |

On Antigravity, `agy plugin validate` reports warnings and no errors: the manifest has no `version` (it is needed only for marketplace listing), the root `AGENTS.md` and `hooks/hooks.json` serve other hosts, and some skill bodies exceed the 24,000-byte activation cap. Agents still read the whole `SKILL.md` with `read_file`; the skill-loading checkpoint counts a load only when those reads cover every line of the bundled file. Antigravity has no compaction or subagent-stop event, so those two backstops do not run there.

## Install with npm

```bash
npm install --global @ccoalm/ccl-skills
ccl-skills install
```

The npm tarball includes the skills, agent context, plugin manifests, and runtime hooks. Claude Code and Codex consume the plugin hooks directly. OpenCode installs a native plugin plus the same bundled hook runtime, including edit isolation for `edit`, `write`, and `apply_patch`. Antigravity loads the repository as a native plugin (`.antigravity-plugin/plugin.json` plus the root `hooks.json`), whose hooks run the same scripts through `hooks/agy-bridge.py`. Installation does not need a Git checkout.

Check the result with `ccl-skills doctor`.

With version 0.27.0 and earlier, run `umask 022` in the same terminal before these two commands if `umask` prints anything else. Under another value, `install` reports `safety-refusal` or `package-drift` for most tools, and OpenCode then stays at `safety-refusal`. `ccl-skills update --yes` cannot repair that, because it checks the install before it downloads anything. Once a later version is out, run `npm install --global @ccoalm/ccl-skills@latest` first and `ccl-skills update --yes` after it.

## Install from Git

For a Git-managed installation, use a checkout:

```bash
git clone https://github.com/ccoalm/ccl-skills.git
cd ccl-skills
make install
```

Both paths detect Claude Code, Codex, OpenCode and Antigravity (`agy`). To opt into dsh Skills, run `ccl-skills install --host dsh` or `make install-dsh` from a checkout. Restart the host to load changes. Use one installer per host.

Confirm the install landed:

```bash
claude plugin list            # expect ccl-skills@ccl-skills, or ccl-skills@ccl-skills-npm for an npm install
codex plugin list             # expect ccl-skills
ls ~/.config/opencode/skills  # expect the skill directories
test -f ~/.config/opencode/ccl-skills/runtime/hooks/hooks.json
agy plugin list               # expect ccl-skills with source antigravity
```

To install for OpenCode only inside this checkout, in its own `.opencode/`, instead of globally:

```bash
bash scripts/install-opencode.sh --project
```

OpenCode 2.5 can also install the plugin directly from Git. Use a profile without another CCL installation. Once [the shared stable branch](npm-release.md#activate-git-channels-once) contains the root plugin entry, run

```bash
opencode plugin add 'git+https://github.com/ccoalm/ccl-skills.git#stable'
opencode plugin list
```

For development, replace `#stable` with `#main` when the entry is available there. [OpenCode](https://opencode.ai/docs/plugins/) checks the branch at startup and every 24 hours. To update immediately, use `opencode plugin update` with the same URL and restart OpenCode. For one-off tests in a checkout-managed installation, see `make update BRANCH=main` under [Update](#update).

Antigravity can install directly from GitHub without a Marketplace listing. In a profile without another CCL installation, run

```bash
agy plugin install https://github.com/ccoalm/ccl-skills
agy plugin list
```

The repository URL selects the default branch. To choose a branch, append `/tree/main` or, after [channel activation](npm-release.md#activate-git-channels-once), `/tree/stable`. Repeating the install replaces the plugin directory. Keep personal edits elsewhere and restart agy. Direct installs use this command for updates. If you installed with npm or Make, keep using that installer.

After the first release with plugin archives, check the [Antigravity catalogue](npm-release.md#antigravity-marketplace) directly on GitHub.

```bash
agy plugin validate --json https://github.com/ccoalm/ccl-skills/releases/latest/download/marketplace.json
```

Validation checks the archive checksum and leaves your installation unchanged. In agy 1.5.30, `plugin install` treats a GitHub URL as a repository path. Installation by marketplace name requires a [Google listing](https://antigravity.google/docs/marketplace/).

dsh users can install the Skills from the [custom plugin index](../packages/ccl-skills-npm/README.md#dsh-plugin-index) once a package with the index is published. Select one installation method per profile.

Run `make help` for every install, update, and evaluation target. The unified npm package lives in `packages/ccl-skills-npm` and requires Node.js 20 or later.

## Install in Orca

Versions after 0.27.0 are also published as an [Orca](https://orca.dev) plugin. In Orca, open **Settings → Plugins**, search for **CCL Skills** and check that the publisher is `ccoalm`. Or run:

```bash
orca plugin install ccoalm/ccl-skills
```

Orca shows the access the plugin asks for and prints the command that approves it.

The plugin covers Claude Code terminals that Orca starts on the same computer. It does not cover Orca chats, other agents or agents on another machine, and it does nothing if CCL Skills is already installed in Claude Code. Its [README](../packages/orca-plugin/README.md) has the details. For everything else, use the npm or Git install.

## Update

Publishing a release makes it available for download. To refresh installed
files automatically, see [scheduled updates](../packages/ccl-skills-npm/README.md#automatic-ccl-updates).
On macOS, enable a separate job for each npm-managed OpenCode, Antigravity
or dsh installation, or for the Codex Git plugin. Linux users can schedule
the update command themselves. These jobs stay off until you opt in.
OpenCode Git packages and Antigravity Marketplace installs use their own
update paths.

npm installs use one command for all detected hosts:

```bash
ccl-skills update       # preview; no network or global mutation
ccl-skills update --yes # upgrade the package and refresh host assets
```

By default `update --yes` upgrades the global npm package to `@latest` first. Set `CCL_SKILLS_SKIP_SELF_UPDATE=1` for an assets-only refresh; `--allow-downgrade` always uses the currently invoked package instead of installing `@latest`.

Git-checkout installs use `make update`. After [catalogue activation](npm-release.md#activate-git-channels-once), the updater resolves the official `stable` branch once and checks its release tag. Before activation it uses your checkout for local assets. It never pulls or switches your branch. Use `make update-local` for development. Claude Code and Codex still use their registered marketplaces in that mode.

The Git updater requires an absolute, physical `HOME`. If your home is a symlink, check `(cd "$HOME" && pwd -P)` and use that physical path for the update. Keep plugin directories free of symlinks.

To test a trusted branch in your **existing Git installation**, run `make update BRANCH=main` or substitute a branch such as `topic/test`. The updater fetches the official branch once and prints its commit. Branch installers and hooks can run unreleased code. Restart your hosts to test it. Run `make update` and restart again to return to the default channel. The override lasts one invocation, so scheduled updates can also replace it. Existing pins and npm-managed installs stay separate.

| Host | Update and recovery |
| --- | --- |
| Claude Code | `make update` refreshes the Git catalogue and updates the plugin when needed. Refreshing catalogue metadata alone does not install new code. |
| Codex | `make update` refreshes the catalogue and skips reinstalling a clean, current snapshot to preserve hook approvals. Back up local changes before resolving a conflict. On macOS opt into a daily Git update with `npx --yes @ccoalm/ccl-skills@latest auto-update enable`. Alternatively `make install-codex-cron` schedules the checkout helper. Retain its checkout path. Use only one scheduler. |
| OpenCode | `make update` and `make update-opencode-no-agent` leave `~/.agents/skills` alone. `make update-opencode` also syncs that directory. For npm-managed assets on macOS see [automatic CCL updates](../packages/ccl-skills-npm/README.md#automatic-ccl-updates). Standalone Git plugin installs use the OpenCode plugin manager. |
| Antigravity | `make update-antigravity` refreshes a checkout-managed plugin. npm users run `ccl-skills update --host antigravity --yes`. Each installer checks ownership before replacement. |
| dsh | Skills only. dsh also reads `~/.agents/skills`. If OpenCode already syncs skills there, keep one copy and use `make update-opencode` to refresh it. Avoid installing the same skills again into dsh. `make update` includes an existing Git install. Preview its removal with `bash scripts/install-dsh.sh uninstall`, then add `--yes` to apply. Use `ccl-skills update --host dsh --yes` for npm installations. |
| npm | `make update-npm` runs `ccl-skills update --yes`. This fetches `@latest` and refreshes managed assets. |

Check the result for each host. A failed update returns a nonzero status and independent hosts can still finish. Preserve modified files and pending backups, check which installer owns them, then retry. See the [latest release](https://github.com/ccoalm/ccl-skills/releases/latest) for version-specific changes.

Codex asks you to review the plugin hooks again after every update, separately in each Codex home (each `CODEX_HOME`, for example one per account in an orchestrator). If several homes share one plugin directory, you can opt in to approving once: `python3 hooks/codex-hook-trust-sync.py enable --yes` (from a checkout or the installed plugin directory; without `--yes` it only lists the homes it would cover, and `--home <dir>` picks them explicitly). After that, each session start copies an approval Codex reports as valid in one listed home into the other listed homes. Codex does the judging and the writing: the script asks `codex app-server` which hooks each home trusts, writes only the two trust fields of ccl-skills entries through Codex's own config writer, and reports whether Codex then trusts those hooks. It never approves a bundle nobody approved and never writes outside the listed homes; a home whose bundle nobody approved yet is reported as `needs-approval`. `status` shows each listed home's state as Codex reports it (a home it only discovered is not inspected unless you name it with `--home`); a manual `sync` exits 1 when it could not finish. `disable` withdraws consent and leaves existing approvals as they are. Requires Python 3.11 or newer and `codex` on `PATH`.

For npm installs, Claude and Codex register package-owned local marketplaces and consume their plugin hooks. OpenCode installs its skills, native plugin, and hook runtime into host-visible shared paths after collision checks. npm uninstall retains those shared files and reports them for manual cleanup.

### Separate Codex skills and hooks

Build a local marketplace from a committed checkout to keep ordinary reference
and tool updates out of the hook fingerprint. The hook bundle includes the
runtime scripts, routing text, and canonical `SKILL.md` files used to verify
skill reads. Changes to any of those files can still require approval.

```bash
market="$HOME/.local/share/ccl-skills/codex-$(git rev-parse --short HEAD)"
mkdir -p "$(dirname "$market")" &&
  python3 scripts/build-codex-marketplace.py "$market" &&
  codex plugin marketplace add "$market" &&
  codex plugin add ccl-skills@ccl-skills-split &&
  codex plugin add ccl-hooks@ccl-skills-split
```

Build into a new directory and keep it while the marketplace is registered.
For migration, stop the legacy Codex auto-updater if enabled. After the split
install succeeds, remove the old Codex plugin by its listed ID
(`ccl-skills@ccl-skills` or `ccl-skills@ccl-skills-npm`) to avoid duplicate
hooks. Reopen Codex and approve the new hook plugin in `/hooks` in each
Codex home. The legacy approval sync covers the two legacy IDs.

To update, build the new commit into its own directory first. Run
`codex plugin marketplace remove ccl-skills-split`, register the new directory,
then run both plugin add commands again. Keep the previous directory until
the update is verified. To roll back, repeat the marketplace remove, add, and
both plugin add commands using the previous directory.

Claude keeps one cache directory per installed version and they accumulate. `make prune-cache` removes the stale ones and keeps the active version; it refuses to delete anything when it cannot determine which version is active.

## Remove

For an npm install, preview with `ccl-skills uninstall`, then run:

```bash
ccl-skills uninstall --yes
npm uninstall --global @ccoalm/ccl-skills
```

In version 0.27.0 and earlier, `ccl-skills uninstall --yes` run from your home directory leaves the Claude Code marketplace registered and ends with `partial: Claude registration remains after uninstall`. If you use Claude Code with one of those versions, run `claude plugin marketplace remove ccl-skills-npm` first. It also helps after the error: run it, then repeat the uninstall.

These files stay on disk. Delete them yourself if nothing else uses them:

| Tool | What stays |
| --- | --- |
| Claude Code | `~/.claude/plugins/cache/ccl-skills-npm` |
| OpenCode | under `~/.config/opencode`: `ccl-skills/`, `plugins/ccl-skills.ts`, and the CCL entries in `skills/` and `commands/` |

If you added the plugin to Claude Code from Git:

```bash
claude plugin uninstall ccl-skills@ccl-skills
claude plugin marketplace remove ccl-skills
```

To switch the plugin off without removing it, find its ID with `claude plugin list`, then run `claude plugin disable <id>`. `claude plugin enable <id>` turns it back on.

## Install the gates into your own repository

The repository checks are also distributable. This adds the agent-contract, owner-dispatch, and control-plane gates to a product repository:

```bash
make install-gates TARGET=/path/to/repo
```

The install is additive and starts **warn-only** because the installer cannot infer a target repository's owner mappings, baseline cleanliness, false-positive history, or risk tolerance. Enforcement is a deliberate repository decision: verify the specific gate is deterministic and ready, then set `enabled: true`, pass `--enforce` in CI, and remove `allow_failure`. This is an installation default, not a universal warn-to-block maturity sequence for every signal.
