# Install, update and remove

The [quick start](../README.md#quick-start) has the shortest way to install. This page has the others, and what to do afterwards.

## Choose a way to install

| Way | Choose it if | Tools |
| --- | --- | --- |
| [npm](#install-with-npm) | You just want to use the skills | Claude Code, Codex, OpenCode, Antigravity, dsh |
| [Git checkout](#install-from-a-git-checkout) | You want to test a branch, or you work on the skills yourself | The same |
| [The tool's own command](#install-with-the-command-of-your-tool) | You want neither npm nor a checkout | OpenCode 2.5, Antigravity, dsh |

Use only one way for each tool. npm and the checkout install for every tool that they find: Claude Code, Codex, OpenCode and Antigravity (its command line `agy`, its IDE and its app). They install for dsh only if you ask for it, and dsh gets the skills without the hooks.

Restart your tools after every install and every update.

### Install with npm

You need macOS or Linux, and Node.js 20 or later. The hooks also need `git`, `jq` and Python 3.

```bash
npm install --global @ccoalm/ccl-skills
ccl-skills install
ccl-skills doctor   # checks the result
```

For a single tool, add `--host claude`, `--host codex`, `--host opencode`, `--host antigravity` or `--host dsh`. If you do not want a global package, run `npx @ccoalm/ccl-skills@latest install` instead.

The package has everything that the tools need, so there is nothing to clone. [What lands where](../packages/ccl-skills-npm/README.md#what-lands-where) lists the files for each tool.

**With version 0.27.0 and earlier,** look at `umask` first. If it prints anything but `022` or `0022`, run `umask 022` in the same terminal before you install. Otherwise `install` reports `safety-refusal` or `package-drift` for most tools, and OpenCode stays at `safety-refusal`. `ccl-skills update --yes` cannot repair this, because it checks the install before it downloads anything. When a later version is out, run `npm install --global @ccoalm/ccl-skills@latest` first, and then `ccl-skills update --yes`.

### Install from a Git checkout

```bash
git clone https://github.com/ccoalm/ccl-skills.git
cd ccl-skills
make install
```

`make install` takes the latest release from the branch `stable`, not the files of your checkout. These commands use the checkout itself:

| Command | Installs for |
| --- | --- |
| `make install-dsh` | dsh |
| `make install-antigravity` | Antigravity |
| `bash scripts/install-opencode.sh --project` | OpenCode, but only inside this checkout, in its folder `.opencode/` |

`make help` lists all commands. Check the result:

```bash
claude plugin list            # shows ccl-skills@ccl-skills
codex plugin list             # shows ccl-skills
ls ~/.config/opencode/skills  # shows the folders of the skills
test -f ~/.config/opencode/ccl-skills/runtime/hooks/hooks.json && echo "OpenCode has the hooks"
agy plugin list               # shows ccl-skills with the source antigravity
```

After an install with npm, Claude Code shows `ccl-skills@ccl-skills-npm`.

### Install with the command of your tool

**OpenCode 2.5:**

```bash
opencode plugin add 'git+https://github.com/ccoalm/ccl-skills.git#stable'
opencode plugin list  # shows ccl-skills after a few seconds
```

[OpenCode](https://opencode.ai/docs/plugins/) looks for updates when it starts and every 24 hours. To update at once, run `opencode plugin update` with the same URL, and restart OpenCode. For the newest state of development, use `#main` instead of `#stable`.

**Antigravity:**

```bash
agy plugin install https://github.com/ccoalm/ccl-skills/tree/stable
agy plugin list
```

Without `/tree/stable`, you get the newest state of development. To update, run the install command again. It replaces the whole folder of the plugin, so keep your own changes somewhere else.

You cannot install the plugin by its name yet, because this needs a [listing by Google](https://antigravity.google/docs/marketplace/). But you can compare the published archive with its checksum. This changes nothing in your installation:

```bash
agy plugin validate --json https://github.com/ccoalm/ccl-skills/releases/latest/download/marketplace.json
```

You get warnings about skills that are longer than 24,000 bytes, because Antigravity loads only this much of a skill by itself. The agent still reads the whole `SKILL.md`, and the hook that checks this counts a skill as loaded only when every line was read.

If you validate a checkout, there are more warnings, but no errors: the plugin has no `version`, which only the marketplace needs, and the files `AGENTS.md` and `hooks/hooks.json` are for other tools.

Antigravity has no event for compaction or for the end of a subagent, so the two hooks for these do not run there.

**dsh:** add the [index of the npm package](../packages/ccl-skills-npm/README.md#dsh-plugin-index) under Plugins.

## Update

### Update with npm

```bash
ccl-skills update        # lists the steps, and does not look for a newer version
ccl-skills update --yes  # updates the package, and then the files of all tools it was installed for
```

With `--host`, this updates the files of one tool only. To refresh the files from the package that you have, set `CCL_SKILLS_SKIP_SELF_UPDATE=1`. `--allow-downgrade` also uses the package that you have, and does not install `@latest`.

### Update from a Git checkout

```bash
make update
```

This gets the latest release from the branch `stable` and checks that it belongs to its release tag. It never pulls or switches the branch of your checkout. An install with npm, and a version that you have pinned yourself, stay as they are.

- **Test a branch:** `make update BRANCH=main` installs another branch of the official repository, for example `topic/test`, and prints its commit. Its installers and hooks may never have been released, so do this only with a branch that you trust. Restart your tools to test it. `make update` and another restart bring you back. A scheduled update can do that too, because the choice counts for one run only.
- **Work on the skills:** `make update-local` installs the files of your checkout. Claude Code and Codex still get theirs from their marketplaces.

`make install` and `make update` need a `HOME` without symbolic links. If yours has one, run `cd "$HOME" && pwd -P` and set `HOME` to that path for the command. The folders of the plugins cannot be symbolic links either.

### What is different for each tool

| Tool | Good to know |
| --- | --- |
| Claude Code | `make install` turns on Claude Code's own automatic updates for the plugin, unless you have set them yourself. If only the catalogue was refreshed, the new code is not installed yet: `make update` does both |
| Codex | `make update` installs nothing if the plugin is current and unchanged, because Codex would ask you to approve the hooks again |
| OpenCode | `make update` leaves the folder `~/.agents/skills` alone, which other tools read too. `make update-opencode` updates it as well, `make update-opencode-no-agent` updates OpenCode without it |
| Antigravity | `make update-antigravity` updates only this tool |
| dsh | dsh also reads `~/.agents/skills`. If the skills are already there, do not install them into dsh as well, and use `make update-opencode`. `make update` covers dsh if you installed it from a checkout |

If the update of one tool fails, the others still go on, and the command ends with an error. Look at the result for each tool. Before you try again, find out which way of installing the conflicting files belong to, and back up your own changes and any backup that an interrupted update left behind. What is new in a version is on the page of the [latest release](https://github.com/ccoalm/ccl-skills/releases/latest).

### Update automatically

Nothing updates itself unless you turn it on, except for Claude Code after `make install`, and OpenCode after `opencode plugin add`.

- **macOS:** one daily job for each tool, for npm installs of OpenCode, Antigravity and dsh, and for the Git plugin of Codex: see [Automatic CCL updates](../packages/ccl-skills-npm/README.md#automatic-ccl-updates).
- **Codex from a checkout, also on Linux:** `make install-codex-cron` adds a daily cron job. It needs the checkout, so leave the folder where it is. Do not use it together with the macOS job.
- **Everything else on Linux:** put the update command into a [schedule of your own](../packages/ccl-skills-npm/README.md#using-an-existing-linux-scheduler).

### Approve the Codex hooks once for several homes

After every update, Codex asks you to approve the hooks of the plugin again, once in each Codex home. A Codex home is a folder that is used as `CODEX_HOME`, for example one for each account.

If several homes share one plugin folder, you can have an approval copied from one to the others. Run this in a checkout or in the folder of the installed plugin. It needs Python 3.11 or newer and `codex` on your `PATH`:

```bash
python3 hooks/codex-hook-trust-sync.py enable        # lists the homes that it would cover
python3 hooks/codex-hook-trust-sync.py enable --yes  # turns it on for them
```

To name the homes yourself, add `--home <dir>` for each one. From then on, every start of a session copies an approval that Codex reports as valid in one of these homes to the others.

- Codex decides and writes. The script asks `codex app-server` which hooks a home trusts, lets Codex write the two fields of the approval for the ccl-skills hooks, and asks again whether Codex trusts them now.
- It never approves hooks that you have not approved anywhere. Such a home is reported as `needs-approval`.
- It never writes in a home that is not on the list.

`status` shows how Codex sees each home on the list. It names other homes that it finds, but looks into them only if you add `--home`. `sync` copies at once, and ends with 1 if it could not finish. `disable` turns the copying off and leaves the approvals as they are.

### Install the Codex hooks as a plugin of their own

Codex also asks for approval if an update changed only a reference or a tool of a skill. To avoid that, install the skills and the hooks as two plugins. The one with the hooks has their scripts, the texts that route a task to a skill, and the `SKILL.md` files, which a hook needs to check what the agent has read. If one of these changes, Codex still asks.

Run this in a checkout, on the commit that you want to install:

```bash
market="$HOME/.local/share/ccl-skills/codex-$(git rev-parse --short HEAD)"
mkdir -p "$(dirname "$market")" &&
  python3 scripts/build-codex-marketplace.py "$market" &&
  codex plugin marketplace add "$market" &&
  codex plugin add ccl-skills@ccl-skills-split &&
  codex plugin add ccl-hooks@ccl-skills-split
```

- **Coming from the normal plugin:** first turn off its automatic updates. When the two new plugins are installed, remove the old one, `ccl-skills@ccl-skills` or `ccl-skills@ccl-skills-npm`. Otherwise every hook runs twice. Open Codex again, and approve the new hooks under `/hooks` in each Codex home. The copying of approvals above does not cover them.
- **Update:** build the new commit into a folder of its own. Run `codex plugin marketplace remove ccl-skills-split`, add the new folder, and run both `codex plugin add` commands again. Codex needs the folder, so keep the current one, and the one before it until the update works.
- **Go back:** do the same with the folder of the version before.

### Clear old versions from Claude Code

Claude Code keeps a folder for every version that it has installed. `make prune-cache` deletes all but the current one. If it cannot tell which one is current, it deletes nothing.

## Remove

If you turned on automatic updates, turn them off first: with `ccl-skills auto-update disable`, and `--host` for a tool other than Codex, or by deleting the line of the cron job with `crontab -e`.

### Remove an install with npm

```bash
ccl-skills uninstall        # lists the steps
ccl-skills uninstall --yes
npm uninstall --global @ccoalm/ccl-skills
```

**With version 0.27.0 and earlier,** and if you use Claude Code, run `claude plugin marketplace remove ccl-skills-npm` first. Without this, `ccl-skills uninstall --yes` ends with `partial: Claude registration remains after uninstall` if you run it in your home directory. If you already have this error, run the command now and repeat the uninstall.

These files stay on your disk. Delete them yourself if nothing else uses them:

| Tool | What stays |
| --- | --- |
| Claude Code | `~/.claude/plugins/cache/ccl-skills-npm` |
| OpenCode | In `~/.config/opencode`: `ccl-skills/`, `plugins/ccl-skills.ts`, and the CCL entries in `skills/` and `commands/` |

### Remove an install from a Git checkout

| Tool | What to do |
| --- | --- |
| Claude Code | Run `claude plugin uninstall ccl-skills@ccl-skills`, and then `claude plugin marketplace remove ccl-skills` |
| Codex | Run `codex plugin remove ccl-skills@ccl-skills`, and then `codex plugin marketplace remove ccl-skills` |
| OpenCode | Delete the files that the table above lists. After `make update-opencode`, the same skills are in `~/.agents/skills` too |
| Antigravity | Run `agy plugin uninstall ccl-skills` |
| dsh | Run `bash scripts/install-dsh.sh uninstall`, which shows what it would remove. With `--yes`, it does so |

### Remove an install with the command of your tool

Run `opencode plugin remove` with the URL that you used to add it, or `agy plugin uninstall ccl-skills`. In dsh, remove the plugin under Plugins.

### Turn the plugin off for a while

In Claude Code, find the ID of the plugin with `claude plugin list` and run `claude plugin disable <id>`. `claude plugin enable <id>` turns it on again.

## Install the gates into your own repository

You can also use three checks of this repository in a repository of your own:

- Every folder with source code has an `AGENTS.md`.
- The agent has loaded the skill that owns a file before it changes it (owner dispatch).
- A change to CI, hooks, build files or other things that decide how changes are checked is reported (control plane).

```bash
make install-gates TARGET=/path/to/repo
```

The installer only adds files, and the checks only warn. At the end, it prints what is left for you to do.

It cannot know which skill owns which of your files, whether your repository is clean today, how often a check was wrong there, or how much risk you accept. So you decide for each check whether it should block. First make sure that it always gives the same result and that your repository is ready for it. Then set `enabled: true` for owner dispatch, or, for a check in CI, pass `--enforce` and remove `allow_failure`. If you know that a check is ready, you can let it block from the start.
