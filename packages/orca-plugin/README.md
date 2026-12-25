# CCL Skills for Orca

This plugin adds the [CCL Skills](https://github.com/ccoalm/ccl-skills) and their hooks to Claude Code terminals that Orca starts on your computer. Skills are instructions the agent loads when a task calls for them, such as finding a bug's cause before fixing it. Hooks remind the agent of the method and block some actions, such as editing the main checkout of a shared repository.

## Before you install

- **The hooks apply to every project** you open in such a terminal. The agent is told to test a change, get it reviewed, push the branch and open a pull request. Say so if you don't want that.
- **Your code may go to another AI provider.** After a change, the agent is told to have another AI model review it, without asking you first. Read [what the full install changes](https://github.com/ccoalm/ccl-skills#what-the-full-install-changes).
- **Orca shows "Full access"** because the plugin runs code to change the launch command. That code is [`packages/orca-plugin/worker.mjs`](https://github.com/ccoalm/ccl-skills/blob/main/packages/orca-plugin/worker.mjs). It reads your list of Orca workspaces and Claude Code's list of installed plugins. It writes nothing and makes no network requests.

You need macOS or Linux, Orca 1.4.276 or later, Claude Code, Git, Bash, Python 3 and jq.

## What it covers

| How the agent starts | CCL Skills added |
| --- | --- |
| Claude Code in an Orca terminal on this computer | Yes |
| Claude Code as an Orca chat | No |
| Claude Code over SSH, on a paired machine, or from a session Orca restores | No |
| Codex, OpenCode or another agent | No |

For everything marked "No", [install CCL Skills with npm](https://github.com/ccoalm/ccl-skills/blob/main/docs/installation.md) on the machine where the agent runs.

If CCL Skills is already installed in Claude Code, even if you disabled it, this plugin leaves Claude Code alone.

## Check, update and remove

Start a new Claude Code terminal in Orca and type `/plugin`: `ccl-skills` is listed. If it isn't, run `orca plugin logs ccoalm.ccl-skills`.

If you installed the plugin from Orca's plugin directory, under **Settings → Plugins**, Orca updates it by itself, 12 hours or more after it has listed the new version. The plugin and the setting **Update plugins automatically** must be turned on. An update that asks for new access waits for your approval.

If you installed the plugin with `orca plugin install ccoalm/ccl-skills`, you always have to update it yourself. Click **Update** on its page, or run `orca plugin update ccoalm.ccl-skills`. If the new version asks for new access, this command stops, and prints a second one that approves it.

Restart open Claude Code terminals after an update.

To stop using the plugin, disable or uninstall it in Orca under **Settings → Plugins**; new terminals then start without it.
