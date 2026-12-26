# Install, update and remove

The [quick start](../README.md#quick-start) shows the shortest way to install. This page covers the other ways, updates and removal.

## Choose how to install

| Method | Choose it if | Tools |
| --- | --- | --- |
| [npm](#install-with-npm) | You just want to use the skills | Claude Code, Codex, OpenCode, Antigravity, dsh |
| [Git checkout](#install-from-a-git-checkout) | You want to test a branch, or you work on the skills yourself | Same as npm |
| [Your tool's own command](#install-with-your-tools-own-command) | You want neither npm nor a checkout | OpenCode 2.5, Antigravity, dsh |
| [Orca plugin](#install-in-orca) | You use Claude Code only in the terminals of the Orca desktop app | Claude Code |

Use only one method for each tool. If you want to change it, [remove](#remove) the old install first.

npm and the checkout install for every tool that they find: Claude Code, Codex, OpenCode and Antigravity (its command line `agy`, its IDE and its app). The exception is dsh, the [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness). It is included only if you ask for it, and it gets the skills without the hooks.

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

**With version 0.27.0 and earlier, check `umask` first.** If it prints anything but `022` or `0022`, run `umask 022` in the same terminal before you install. Otherwise npm saves the files with permissions that the installer does not accept. For Claude Code, Codex and Antigravity, it then stops with `safety-refusal` or `package-drift` and installs nothing. For OpenCode, it reports success, but every later command ends with `safety-refusal`.

If this has already happened, run `umask 022`, and then both install commands again. This does not repair OpenCode, and neither does `ccl-skills update --yes`, because it checks the install before it downloads anything. When a later version is out, run `npm install --global @ccoalm/ccl-skills@latest` first, and then `ccl-skills update --yes`.

### Install from a Git checkout

```bash
git clone https://github.com/ccoalm/ccl-skills.git
cd ccl-skills
make install
```

`make install` installs the latest release from the branch `stable`, not the files in your checkout. These commands install from the checkout itself:

| Command | Installs for |
| --- | --- |
| `make install-dsh` | dsh |
| `make install-antigravity` | Antigravity |
| `make install-opencode` | OpenCode, for all your projects. It also puts the skills into `~/.agents/skills`, where other tools find them. `make install-opencode-no-agent` leaves this folder alone |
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

### Install with your tool's own command

**OpenCode 2.5:**

```bash
opencode plugin add 'git+https://github.com/ccoalm/ccl-skills.git#stable'
opencode plugin list  # shows ccl-skills after a few seconds
```

[OpenCode](https://opencode.ai/docs/plugins/) looks for updates when it starts and every 24 hours. To update right away, run `opencode plugin update` with the same URL, and restart OpenCode. For the latest development version, use `#main` instead of `#stable`.

**Antigravity:**

```bash
agy plugin install https://github.com/ccoalm/ccl-skills/tree/stable
agy plugin list
```

Without `/tree/stable`, you get the latest development version. To update, run the install command again. It replaces the whole folder of the plugin, so keep your own changes somewhere else.

You cannot install the plugin by its name yet, because it is not listed in [Google's marketplace](https://antigravity.google/docs/marketplace/). But you can check whether the published archive matches its checksum. This changes nothing in your installation:

```bash
agy plugin validate --json https://github.com/ccoalm/ccl-skills/releases/latest/download/marketplace.json
```

The command warns about skills that are longer than 24,000 bytes, because Antigravity loads only the first 24,000 bytes of a skill automatically. The agent still has to read the whole file `SKILL.md`: a hook counts the skill as loaded only when every line was read.

If you validate a checkout, there are more warnings, but no errors. The plugin has no `version`, which only the marketplace needs, and the files `AGENTS.md` and `hooks/hooks.json` are for other tools.

Antigravity does not tell a plugin when it compacts a conversation or when a subagent ends, so the two hooks for these moments do not run there.

**dsh:** open Plugins and add the [plugin index of the npm package](../packages/ccl-skills-npm/README.md#dsh-plugin-index).

### Install in Orca

New releases are also published as a plugin for [Orca](https://orca.dev), a desktop app that runs several agents. The plugin adds the skills and hooks to Claude Code terminals that Orca starts on the same computer, on macOS or Linux.

It does not cover Orca's chats, sessions that Orca restores, other agents such as Codex, or agents on another machine. For those, install with npm or from a checkout. If CCL Skills is already installed in Claude Code, the plugin does nothing, even if CCL Skills is turned off there.

First read [what to know before you install it](../packages/orca-plugin/README.md#before-you-install). For example, the hooks apply to every project that you open in these terminals, and your code may go to another AI provider for a review. Then open Orca's plugin directory under **Settings → Plugins**, search for **CCL Skills**, and check that the publisher is `ccoalm`. Or run this command, which installs the plugin from GitHub. Orca then [does not update it by itself](#differences-between-the-tools):

```bash
orca plugin install ccoalm/ccl-skills
```

Orca shows what the plugin may do, and asks you to approve it. After the command, it prints a second command for this.

## Update

### Update with npm

```bash
ccl-skills update        # only lists the steps, not whether there is a newer version
ccl-skills update --yes  # updates the package, and then the files of all tools it was installed for
```

With `--host`, this updates the files of one tool only. There are two ways to use the package that you already have instead of the newest one:

- Set `CCL_SKILLS_SKIP_SELF_UPDATE=1` for the command.
- Add `--allow-downgrade` to `--yes`. Then an older package may also replace the files of a newer one. For Codex, read the next section first.

#### Go back to an older version

If you turned on [automatic updates](#update-automatically) for the tool, turn them off first. Otherwise the next run installs the latest version again.

- **Claude Code, OpenCode and Antigravity:** run `npx @ccoalm/ccl-skills@<older version> update --host <host> --yes --allow-downgrade`.
- **Codex:** remove the plugin with the version that you have now, and then install the older one:

  ```bash
  npx @ccoalm/ccl-skills@<current version> uninstall --host codex --yes
  npx @ccoalm/ccl-skills@<older version> install --host codex
  ```

  Going back runs the code of the older version. In 0.29.0 and older versions, `update --allow-downgrade` can delete the files of the version that it goes back to, so do not use it for them, whichever version you have now.

A global `ccl-skills` command keeps its own version.

#### Repair Codex after going back

If you went back with `update --allow-downgrade` in Codex, the files of the plugin may be gone. Then `codex plugin marketplace list` fails with "marketplace root does not contain a supported manifest", and `ccl-skills` 0.29.0 and older can no longer update or remove the plugin. A global `ccl-skills` of these versions cannot update itself either.

- **With a version after 0.29.0,** install the plugin again:

  ```bash
  npx @ccoalm/ccl-skills@latest install --host codex
  ```

  To remove the plugin instead, use `uninstall --host codex --yes`.

- **With 0.29.0 or older, or if the command above does not help,** close Codex and remove what is left by hand. If you use another Codex home, set `CODEX_HOME` to it first. The third command keeps a copy of the old folder, which you can delete later:

  ```bash
  codex plugin remove ccl-skills@ccl-skills-npm
  codex plugin marketplace remove ccl-skills-npm
  mv "${CODEX_HOME:-$HOME/.codex}/ccl-skills-npm" "${CODEX_HOME:-$HOME/.codex}/ccl-skills-npm.old"
  npx @ccoalm/ccl-skills@<version> install --host codex
  ```

  If the last command reports `lock-contended`, an update was stopped halfway. Make sure that no other `ccl-skills` command is running, delete the file `ccl-skills-npm.lock` in the Codex home, and run it again.

Then restart Codex, and approve the hooks again if it asks.

### Update from a Git checkout

```bash
make update
```

This installs the latest release from the branch `stable`, but only if the release tag points to the same commit. It never pulls or switches the branch of your checkout. It also leaves npm installs alone, and versions that you have pinned yourself.

- **Test a branch:** `make update BRANCH=<branch>` installs another branch of the official repository, for example `main`, and prints its commit. The installers and hooks of a branch may never have been released, so do this only with a branch that you trust. Restart your tools to test it. To go back to the release, run `make update` and restart them again. A scheduled update goes back too, because `BRANCH` applies to one run only.
- **Work on the skills:** `make update-local` installs the files from your checkout, except for Claude Code and Codex. These two still install from the plugin marketplace that you registered.

`make install` and `make update` need a `HOME` without symbolic links. If yours has one, find the real path with `(cd "$HOME" && pwd -P)`, and set `HOME` to it for the command. The plugin folders cannot be symbolic links either.

#### Renew an old update script

If your checkout has version 0.28.0 or older, run `git pull` in it once, on the branch `main`, before 31 March 2027. The daily [cron job for Codex](#update-automatically) uses the same checkout, so this covers it too.

`make update` runs the update script in your checkout, but never replaces it. An old script looks for release tags named `ccl-skills-vX.Y.Z`. Releases after that day are named only `vX.Y.Z`, so an old script would stop with an error and install nothing new.

### Differences between the tools

| Tool | Good to know |
| --- | --- |
| Claude Code | `make install` turns on Claude Code's own automatic updates for the plugin, unless you have set them yourself. If Claude Code has only refreshed its list of plugins, the new version is not installed yet. `make update` does both |
| Codex | `make update` installs nothing if the plugin is current and unchanged, because Codex would ask you to approve the hooks again |
| OpenCode | `make update` leaves the folder `~/.agents/skills` alone, which other tools read too. `make update-opencode` updates it as well, `make update-opencode-no-agent` updates OpenCode without it |
| Antigravity | `make update-antigravity` updates only this tool |
| dsh | dsh also reads `~/.agents/skills`. If the skills are already there, do not install them into dsh as well, and use `make update-opencode`. `make update` covers dsh if you installed it from a checkout |
| Orca | If you installed the plugin from Orca's plugin directory, Orca updates it by itself, 12 hours or more after it has listed the new version. The plugin and the setting **Update plugins automatically** must be turned on. In all other cases, or if you do not want to wait, click **Update** on the page of the plugin, or run `orca plugin update ccoalm.ccl-skills`. If the new version asks for more access, it waits for your approval: the command then stops and prints a second one for this. After an update, restart the Claude Code terminals that are open |

If the update of one tool fails, the others are still updated, and the command ends with an error. Check the result for each tool. Before you try again, find out which install method the conflicting files came from. Save your own changes, and any backup that an interrupted update left behind.

The [latest release](https://github.com/ccoalm/ccl-skills/releases/latest) says what is new.

### Update automatically

Nothing updates itself unless you turn it on, except for Claude Code after `make install`, OpenCode after `opencode plugin add`, and the plugin for Orca if you installed it from Orca's plugin directory.

- **macOS:** there is a daily job for each tool. It works for OpenCode, Antigravity and dsh if you installed with npm, and for Codex if you installed from Git. See [Automatic CCL updates](../packages/ccl-skills-npm/README.md#automatic-ccl-updates). If you turned on the job for Codex with version 0.28.0 or older, [renew it once](../packages/ccl-skills-npm/README.md#status-and-recovery) before 31 March 2027.
- **Codex from a checkout, also on Linux:** `make install-codex-cron` adds a daily cron job. It needs the checkout, so leave the folder where it is. Do not use it together with the macOS job.
- **Everything else on Linux:** run the update command from [your own scheduler](../packages/ccl-skills-npm/README.md#using-an-existing-linux-scheduler).

### Codex asks for approval although there is no new release

Older installs from Git follow the branch `main`. Codex then installs the plugin again after every change on `main`, even if the release is still the same. Each time, it wants you to approve the hooks again, and until you do, they do not run.

To see which branch a Codex home follows, open its `config.toml` and look at the section `[marketplaces.ccl-skills]`. With `ref = "stable"`, it already follows the releases. If the section has another `ref`, `sparse_paths` or `auto_update`, someone has chosen these settings. `make update` leaves them alone, and the commands below would delete them.

If the section has none of these, run `git pull` in your checkout, on the branch `main`, and then `make update`. This needs Python 3.11 or newer. Without a checkout, or with an older Python, run these commands instead. If `source` in that section is a different address, for example one for SSH, use it in the second command:

```bash
codex plugin marketplace remove ccl-skills
codex plugin marketplace add https://github.com/ccoalm/ccl-skills.git --ref stable
codex plugin marketplace upgrade ccl-skills
```

Then restart Codex, and approve the hooks once more under `/hooks`. Do this in each Codex home. From then on, Codex asks only after a new release.

### Share one approval of the Codex hooks between several homes

After every update, Codex asks you to approve the plugin's hooks again, once in each Codex home. A Codex home is a folder that is used as `CODEX_HOME`, for example one for each account.

If several homes share one plugin folder, an approval in one of them can be copied to the others. To turn this on, run these commands in a checkout or in the folder of the installed plugin. They need Python 3.11 or newer and `codex` on your `PATH`:

```bash
python3 hooks/codex-hook-trust-sync.py enable        # lists the homes that it would cover
python3 hooks/codex-hook-trust-sync.py enable --yes  # turns it on for them
```

To name the homes yourself, add `--home <dir>` for each one. From then on, a hook copies approvals whenever a session starts in one of these homes.

- Codex itself decides and writes. The script asks Codex which hooks each home trusts, has Codex save the approval in the other homes, and then asks whether they trust the hooks now.
- The script never approves hooks that you have not approved in any home. It reports such a home as `needs-approval`.
- It never writes to a home that is not on the list.

The script has three more commands:

- `status` shows for each home on the list whether Codex trusts the hooks. It also names other homes that it finds, but checks them only if you add `--home`.
- `sync` copies approvals right away. If it cannot finish, it exits with code 1.
- `disable` turns the copying off. Approvals that were copied stay valid.

### Install the Codex hooks as a separate plugin

Codex asks for approval after every update of the plugin, even if only a reference page or a script of a skill has changed. To avoid that, install the skills and the hooks as two plugins. The one for the hooks contains everything that the hooks use: their scripts, the texts that route a task to a skill, and a copy of every `SKILL.md`, to check what the agent has read. Codex then asks only when one of these files changes.

Run this in a checkout, on the commit that you want to install:

```bash
market="$HOME/.local/share/ccl-skills/codex-$(git rev-parse --short HEAD)"
mkdir -p "$(dirname "$market")" &&
  python3 scripts/build-codex-marketplace.py "$market" &&
  codex plugin marketplace add "$market" &&
  codex plugin add ccl-skills@ccl-skills-split &&
  codex plugin add ccl-hooks@ccl-skills-split
```

- **If you have the normal plugin:** first turn off its automatic updates. When the two new plugins are installed, remove the old one, `ccl-skills@ccl-skills` or `ccl-skills@ccl-skills-npm`. Otherwise every hook runs twice. Open Codex again, and approve the new hooks under `/hooks` in each Codex home. The script above does not copy approvals for this plugin.
- **Update:** build the new commit into a new folder. Run `codex plugin marketplace remove ccl-skills-split`, add the new folder, and run both `codex plugin add` commands again. Codex loads the plugins from this folder, so do not delete it. Keep the previous folder until you know that the update works.
- **Go back:** do the same with the previous folder.

### Clear old versions from Claude Code

Claude Code keeps a folder for every version that it has installed. `make prune-cache` deletes all but the current one. If it cannot tell which one is current, it deletes nothing.

## Remove

If you turned on automatic updates, turn them off first. On macOS, run `ccl-skills auto-update disable`, and add `--host` for a tool other than Codex. If you added a cron job, delete its line with `crontab -e`.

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
| OpenCode | Delete the files that the table above lists. If you have used `make install-opencode` or `make update-opencode`, the same skills are in `~/.agents/skills` too |
| Antigravity | Run `agy plugin uninstall ccl-skills` |
| dsh | Run `bash scripts/install-dsh.sh uninstall` to see what it would remove. Add `--yes` to remove it |

### Remove an install with your tool's own command

Run `opencode plugin remove` with the URL that you used to add it, or `agy plugin uninstall ccl-skills`. In dsh, remove the plugin under Plugins. In Orca, uninstall it under **Settings → Plugins**. New terminals then start without it.

### Turn the plugin off temporarily

In Claude Code, find the ID of the plugin with `claude plugin list` and run `claude plugin disable <id>`. `claude plugin enable <id>` turns it on again.

## Install the gates into your own repository

A gate is a check that can stop a change. You can use three of ours in a repository of your own:

| Gate | What it checks | Where it runs |
| --- | --- | --- |
| `AGENTS.md` coverage | Every folder with source code has an `AGENTS.md` | In CI |
| Owner dispatch | Before the agent edits a file in the paths that you name, it records which skills it has loaded for this. When it stops, the record must match what it really loaded | In hooks, while the agent works |
| Control plane | Whether a change touches CI, hooks, build files or anything else that decides how changes are checked | In CI |

```bash
make install-gates TARGET=/path/to/repo
```

The installer only adds files, and nothing blocks yet: owner dispatch is turned off, and the two jobs in CI only warn. The jobs are written for GitLab, in `ci/agent-gates.gitlab-ci.yml`, and start to run when your `.gitlab-ci.yml` includes this file. At the end, the installer prints what is left for you to do.

It cannot know which of your files need which checks, whether your repository passes a check today, how many false alarms there would be, or how much risk you accept. So you decide for each gate whether it should block. First make sure that it gives the same result every time and that your repository passes it. Then turn it on:

- **Owner dispatch:** in `.owner-dispatch.json`, enter the paths of your source code under `product_globs`, set `"enabled": true`, and commit the file. The hooks ignore it as long as Git does not track it.
- **A job in CI:** give its command the option `--enforce` (in the `AGENTS.md` job, in place of `--check`), and remove `allow_failure`.

If you already know that a gate is ready, you can let it block from the start.
