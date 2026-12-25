## @ccoalm/ccl-skills 0.28.0

The hooks now refuse edits in the main checkout of every repository, test reports no longer need Feishu, and CCL Skills is available as a plugin for the Orca desktop app. The skills, hook messages and guides are now in English; agents still answer in your language.

This is a minor release because the hooks refuse edits that they used to allow. Restart every tool after the update.

### Check before you update

- **You edit in a main checkout.** The hooks now refuse this in every repository, on any branch, and also in a worktree that has the default branch checked out. This includes throwaway clones, for example in a CI container. Create a worktree with a feature branch first, or turn off the hook `guard-edit-isolation.sh` in `/hooks` in Claude Code.
  - Still allowed: a repository without a commit, files that Git ignores, files with an unresolved merge conflict, and personal settings kept in Git, such as `~/.config`. These exceptions do not apply if the repository has a `.worktree-only` file or another active worktree.
  - Creating a worktree and writing into it must be two separate commands.
- **Your project uses the test report or the Feishu table for test cases.** Read the next section. A project that keeps its old copy of the script is not affected.

### Test cases and test reports

- **Test cases** are now rows in `test/cases/all.md`, and the report is one file, `test/results/report.html`. `make report-run` runs the tests and writes it. Neither needs an account or a network.
- **Removed:** the Feishu table and report page, the report as Markdown on the terminal, the comment on the pull request, the CI templates, and options such as `--init`, `--pr-summary`, `--dry-run` and `--inventory`. Run `make report-run` in your CI job instead, and keep `test/results/report.html`, also when the job fails.
- **To move a project from Feishu,** export the cases with the old script before you replace it: `--inventory-md > cases-from-feishu.md`. Then write them into `test/cases/all.md`; an agent can do this. The new script stops with an explanation while the Feishu settings are still in `test/.report-config.json`. No real project has been moved yet.
- **Take the script, the Makefile targets and the test helper together.** They come from the skill `test-artifact-management`.
  - Jest needs `JEST_JUNIT_CLASSNAME="{filepath}"` in the test command.
  - Go needs `-count=1`, and `tc.MarkAt(t, n, …)` is now `tc.Mark(t, …)`.
  - For pytest, load the helper with `pytest_plugins = ["tc"]` in `conftest.py`, and delete `-p tc` from the options. This also works before pytest 8.4.
- **Each case now gets the result of its own test,** also for tests in subfolders, in pytest classes, or in Go packages such as `auth_test`. The report lists every link that does not clearly match one test.

With the new files, these runs fail although they passed before:

- `make report-run`, if `make test` fails for any reason. A crash can no longer pass with the results of the last run.
- Runs with `TC_SIDECAR_STRICT=1`, if a link does not clearly match one test, if the file with the links cannot be read, or if a Go test does not find `test/.report-config.json` in a folder above it.

### Added

- **Orca plugin.** It adds the skills and hooks to Claude Code terminals that Orca starts on the same computer, on macOS and Linux. It does not cover Orca chats, other agents or other machines. If CCL Skills is already installed in Claude Code, the plugin does nothing. Orca shows "Full access", because the plugin changes the command that starts Claude Code. [What to know before you install it](https://github.com/ccoalm/ccl-skills/blob/ccl-skills-v0.28.0/packages/orca-plugin/README.md).
- **OpenCode 2:** an agent that names a next step and then stops is asked once whether it can take that step, as in the other tools. OpenCode 1 does not support this.

### Changed

- **Finding bugs:** `defect-diagnosis` continues until the cause is proven, and then fixes it. A test that passes when it runs again proves nothing. If you say "only look", the agent still changes nothing.
- **Planning:** when behavior changes, `product-rd-workflow` asks for a table of test cases, with the result that each case should have before the change.
- **Documents:** `tighten-doc` starts with the reader and the main point, and then turns to the wording. It also covers updating and tidying a wiki.
- **Shorter main pages** for `code-review`, `testing-strategy` and `product-rd-workflow`. Rules that are needed less often moved to reference files.
- **English throughout.** Chinese requests still reach the right skill. Many guides are also rewritten in plainer words.

### Fixed

- **Fewer needless stops.**
  - A skill that Claude Code restores after it has shortened the conversation counts as loaded. So does a skill that a helper agent has loaded itself.
  - Reading a web page no longer counts as handing over work.
  - An agent that names the background task it is waiting for is no longer told to continue.
  - `gh help pr merge` no longer brings a reminder to clean up after a merge.
- **Install and uninstall.** `ccl-skills uninstall --yes` works from the home directory. `ccl-skills install` works if your `umask` is `002`, `027` or `077`, and not only with `022`.
- **Code review.** A finding that names a range of lines, such as `app.py:45-52`, no longer makes the whole review unreadable.
- **OpenCode.** A long task for a subagent is no longer refused.
- **Long sessions.** The commands for long plans show the model the exact first lines that they accept.

### Known problems

- A helper agent can still be stopped by mistake if a single entry in its session record is larger than 1 MiB, such as a large image.
- The reminder about unreviewed changes can look in the wrong folder after `cd <folder>;`, or if the folder is in a variable.
- Codex does not count a skill as loaded if the agent reads it in a loop or as part of a longer command. The agent is then asked to read it again.
- In OpenCode 2, the hook cannot check whether the agent quotes you correctly when it says that you kept a step for yourself.
- `junitreport` reports a Dart or Flutter test that passes on the second try as failed, so its test case fails too.

### Upgrade

- npm installations: run `npx @ccoalm/ccl-skills@latest update --yes`, or `npx @ccoalm/ccl-skills@latest update --host <host> --yes` for one host. Then restart the host.
- Installations made from a Git checkout, OpenCode included: run `make update` from an updated checkout, then restart the host. Check that the installed commit matches the `ccl-skills-v0.28.0` tag.
- OpenCode plugins added directly with `opencode plugin add`: run `opencode plugin update 'git+https://github.com/ccoalm/ccl-skills.git#stable'`, then restart OpenCode.
- Orca plugin: this is its first version. Install it in Orca under **Settings → Plugins** once it is listed there, or run `orca plugin install ccoalm/ccl-skills`.

### Compatibility

- The `ccl-skills` command has no new or removed options. The only settings that change are those of the test report, described above.
- OpenCode installations made with 0.27.0 under another `umask` than `022` can now be updated or removed.

### Recovery

- npm installations: run `npx @ccoalm/ccl-skills@0.27.0 update --host <host> --yes --allow-downgrade` for each host. Turn off automatic updates first with `npx @ccoalm/ccl-skills@latest auto-update disable --host <host>` if you enabled them, or the next run installs the latest version again. Version 0.27.0 needs `umask 022`.
- Git installations follow the `stable` branch, so `make update` from the 0.27.0 tag still installs the current release. Wait for a fixed release there.
- Orca plugin: disable or uninstall it under **Settings → Plugins**, and open a new terminal. There is no earlier version to go back to.
- If a publication step fails, follow "Recover partial releases" in `docs/npm-release.md`.
