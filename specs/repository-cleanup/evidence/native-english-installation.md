# Checks of the pages about installation, sessions and releases

The pages are `docs/installation.md`, `docs/session-behavior.md`, `docs/long-sessions.md` and `docs/npm-release.md`, compared with commit `6a312a60`. They were correct English, but dense: rules, exceptions and program states shared one paragraph, and some steps described a state that is over. The rewrite puts them in the order in which a reader needs them. It also corrects statements that did not match the programs.

## Rules

Each page was compared with its old version rule by rule, twice, and with the scripts, hooks and workflows that it describes.

### Installation

| Topic | The old page said | What is right |
| --- | --- | --- |
| `make install` | It was described as an install from the checkout | It takes the latest release from the branch `stable`. The page now lists the commands that use the files of the checkout |
| What the hooks need | Only Node.js was named | They also need `git`, `jq` and Python 3 |
| `ccl-skills update` without `--yes` | A preview | It lists the steps, but does not say whether there is a newer version |
| Warnings of `agy plugin validate` | One list for all cases | The published archive gives only the warnings about long skills. The others appear when you validate a checkout |
| An install under another `umask` than `022` | Only OpenCode stays broken, and the page gave no repair for the other tools | With `umask 022`, both install commands repair Claude Code, Codex and Antigravity. OpenCode needs a later version |
| `--allow-downgrade` | It uses the package that you have | It also lets an older package replace the files of a newer one, and works only with `update --yes` |
| Removing the plugin | Only for npm, and for Claude Code from Git | Now for every tool and every install method. Automatic updates are turned off first |
| The gates for other repositories | All of them only warn at first | Owner dispatch is turned off. Its hooks read the settings only when Git tracks the file. The two jobs in CI warn, but they exist only for GitLab and run only when `.gitlab-ci.yml` includes them |

Left out, because the condition is met or over: what to do before the package is on npm, before the catalogs use `stable`, and before the first release with plugin archives, and a note about one old version of `agy`.

### Hooks in a session

- The check at the end of a turn has no effect in OpenCode. OpenCode 1 does not pass the last message on. In OpenCode 2 the plugin passes it on, but nothing that identifies the turn, so the hook skips the check. This was tried with the plugin and the real hook: two last messages that must lead to a question led to none.
- The hook has reminders that the old page did not name: about a worktree after a merge, and about messages that arrived while the agent was working. The new page lists them.
- One message from the user leads to at most one reminder, which gives all reasons together. The page now names the three exceptions: a message that arrived during the work, a second reminder in Codex, and a check of the form in which the agent hands a decision back.
- The agent changes the setting for automatic continuation itself when the user asks for it, in any language. The old page gave only a Chinese sentence.

### Long checklists

The page now starts with the three cases that it covers and says that an ordinary session needs none of them. New facts, seen in a trial:

- Nothing in the worktree may change until the list is done. The output of the runner, redirected into the worktree, already counts as a change. When the change is undone, `resume` works again.
- The Claude Code process can keep running for a while after its runner was stopped.
- The runner refuses every other Git repository inside of the worktree that Git does not ignore, even without changes. It does not notice uncommitted changes in a submodule. The old page asked only to resolve "dirty submodules and nested checkouts".

New facts from the code: Codex runs the test script itself before the runner runs it again, and a Codex item that failed ends its task, because there is no `reconcile` for it.

### Releases

- The page follows the steps of a release. The first use of the branch `stable` is left out, because it is done.
- Before the tag, the guide asked for `make test` and `make npm-publish-dry` on the maintainer's machine. CI has already run both on the same commit, so the guide now asks for them only if CI is not available. The repository contract says the same about `make test`.
- After the release, three commands are enough for a normal one, because the workflow compares the package, the page and its files itself before it moves `stable`. The longer tests stay for a release that changes how something is built, published or installed.
- The two rules for the version are now one list: which number goes up, and when a version that is already in the files stays. The list starts from the highest version that is on npm or has a tag, because a release can stop between the two. The old page allowed a prepared version only "for the same release batch".
- `smoke:host` does not install the package that it is given. It unpacks it and starts its command. The packages that it installs are built from the checkout.
- The message about workflow files has two meanings. Before the package is on npm, every difference from `main` stops the job. After that, only a file that the release would bring to `stable` counts.
- The settings are described as they are now, read from GitHub and npm. GitHub refuses to delete `stable` or to force a push, but it does not stop a normal push by someone with write access. The package has one maintainer on npm. The old page asked for two, and the new one still recommends it.

`test_ai_coding_implementation_gates.sh` matches one sentence of the release guide, and an error message of `packages/ccl-skills-npm/scripts/distribution.mjs` names one of its headings. Both are unchanged, and the test and the link check pass.

### The plugin for Orca

While this change was under review, main got a plugin for the desktop app Orca, with new text on the pages about installation and releases. Every fact, limit and warning of that text is in the new structure. These points are new or corrected:

- **Automatic updates.** The README of the plugin said "Orca updates the plugin". Orca's documentation says when: only if the plugin was installed from the plugin directory, 12 hours or more after the new version was listed, and only while the plugin and the setting for automatic updates are turned on. A version that asks for more access waits for an approval. Everybody else has to start the update. Both pages now say this, and how to do it.
- **What the plugin does not cover.** The installation page now also names sessions that Orca restores, and says that a plugin that is turned off in Claude Code counts as installed. It asks the reader to read what to know first, before the command and not after it.
- **A local check.** The release guide shows how to build the plugin and let `orca plugin inspect` check it. This was tried with Orca 1.4.318, in a clone outside every other repository.
- **After a release.** The check of the result also asks for the tag of the plugin, because the daily check does not look at it.
- **Order of the steps.** `docs/ARCHITECTURE.md` had the tag of the plugin before the release page and `stable`. It is the last step.

## Tried out

These steps ran in empty home directories, so no installation of the machine was involved:

| Tool | Tried |
| --- | --- |
| Claude Code 2.1.354 | Add the marketplace, install, uninstall, remove the marketplace |
| Codex | The same, from the branch `stable` |
| OpenCode 2.5.1 | `opencode plugin add`, `list`, `update` and `remove` |
| Antigravity 1.6.4 | Install from `/tree/stable` and from a checkout, `list`, `validate`, `uninstall` |
| Version 0.27.0 under `umask 0002`, then repaired under `umask 022` | Install, `doctor` and `update` for Claude Code, Codex, OpenCode and Antigravity |
| `long_session.py` | 22 items with Claude Code: a full run, `--one`, `resume`, an interrupted item with `reconcile`, a changed worktree, the switches. Its check of the worktree also ran against a nested repository and a submodule |

`codex_session.py` was read, not started: its contract does not allow an agent to start it. Antigravity's IDE and app were not tried.

The tests of the npm package also build the plugin for Orca, with its README. On `2c51620b`, `npm --prefix packages/ccl-skills-npm test` ended with 573 passed, 3 skipped and 0 failed, and `npm --prefix packages/ccl-skills-npm run test:pack` with 27 passed and 0 failed.

## Readers who saw only the new page

Gemini read each page without the old text and without other files. It quoted what sounded translated or had to be read twice, and said what it would do in six or seven situations.

| Page | Passages quoted | Now worded differently |
| --- | --- | --- |
| Installation | 56 | 46 |
| Hooks in a session | 29 | 24 |
| Long checklists | 32 | 25 |
| Releases | 42 | 35 |

What stays is mostly commands, options, file names and fixed terms. All 27 answers followed the pages. Their questions led to four of the corrections above: the repair after a wrong `umask`, `--allow-downgrade`, the gates, and the nested repositories.

## Independent review

Gemini reviewed the pages, and then tried to break the corrected version. Another pass looked at the merge with main, because both sides had changed the same two pages.

| Pass | Reviewed commit | Findings | Result |
| --- | --- | --- | --- |
| [Review](native-english-installation-review.json) | `0312050f` | 5 (2 P2, 3 P3) | All corrected in `10e039ca` |
| [Challenge](native-english-installation-challenge.json) | `f3c529e0` | 0 | Nothing to correct |
| [Merge with main](native-english-installation-merge.json) | `06624840` | 8 (1 P1, 5 P2, 2 P3) | All corrected in `2c51620b` |
| [Corrections of the merge](native-english-installation-merge-2.json) | `2c51620b` | 4 (2 P2, 2 P3) | Three corrected in `59b55008`, one answered below |
| [Second corrections](native-english-installation-merge-3.json) | `59b55008` | 2 (1 P2, 1 P3) | Both corrected in `858337a8` |
| [Second merge with main](native-english-installation-merge-4.json) | `858337a8` | 2 (2 P3) | Both corrected in `7898d61d` |

The P1 finding: the commands that build the plugin for a local check ran Git two folders above the repository. The first trial did not show this, because it ran in a worktree inside the main checkout, where Git found that repository. In a clone of its own, the commands failed as the reviewer had said, and the corrected ones work.

The other P2 findings about the merge are the points on Orca above, except for two:

- The guide did not say that the version stays out of the plugin's manifest too.
- The reviewer had no access to Orca, and asked whether `orca plugin install ccoalm/ccl-skills` takes the newest tag `vX.Y.Z` or the default branch. The page is right. The help of the command says: "Without a version Orca installs the newest version tag (vX.Y.Z), else the default branch".

`2132df26` merges main a second time. Main had changed one sentence of `docs/session-behavior.md`: a skill that Claude Code puts back in full after a compaction still counts as loaded. The new page says so in "Before the first edit".

`7898d61d` changes one sentence of this page and one paragraph in the README of the plugin. It was compared with `hooks/agy-bridge.py` and with the help of Orca's commands, and not reviewed again.

The two P2 findings of the first review:

- Releases: if a release had stopped between the tag and npm, the steps led to a version below that tag. They now start from the highest version that is on npm or has a tag.
- Installation: someone who had used `make install-opencode` did not learn that the skills are in `~/.agents/skills` too.

`f3c529e0` is `10e039ca` with main merged in, and main had changed none of these pages until then. An earlier run of the review, on commit `87f14bc0`, does not count, because its answer was not in the required form.
