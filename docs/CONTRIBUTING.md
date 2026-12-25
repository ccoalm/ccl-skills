# Contributing

The rules for this repository are in [AGENTS.md](../AGENTS.md). They apply to people and to agents. An `AGENTS.md` in a folder adds rules for that folder. This page takes you through a change, from the first command to the pull request.

## 1. Work in a worktree of your own

Nobody edits in the main checkout. Create a branch and a worktree for each change:

```bash
git fetch origin
git worktree add -b my-change .work/worktrees/my-change origin/main
cd .work/worktrees/my-change
git branch --show-current  # prints my-change
git status --short         # prints nothing
```

Git ignores the folder `.work/`.

## 2. Find the skill that is responsible

| You want to | Start with |
| --- | --- |
| Change a skill: a rule, a trigger phrase, the routing, a check, or a way of working that others use too | `skill-extraction-workflow` |
| Change how a product or a feature is delivered | `product-rd-workflow` |
| Fix a failing test or another defect | `defect-diagnosis`, before you change any code |
| Finish a text for readers | `tighten-doc`, once its content is settled |

Each skill has a file `SKILL.md` and a folder `references/` with the details. Read the `SKILL.md`, and only those references that your change needs.

## 3. Make the change

- **Write in English.** [AGENTS.md](../AGENTS.md) lists the few exceptions, under "Rules for changes".
- **Keep the skills usable everywhere.** Leave out credentials, names of internal hosts, paths on your machine, customer data, and examples that only make sense in one company.
- **Keep `SKILL.md` short.** It has the triggers, the routing, the hard rules, and stable links. Long checklists, examples and details go into `references/`.
- **Changing a `description` is never only a change of wording.** The `description` at the top of a `SKILL.md` decides when an agent picks the skill. We call this routing. It contains trigger phrases, that is, words that people use for such a task, and sometimes a "Skip" line, which says when to leave the skill alone. A line that sends the reader to another skill is part of the routing too.
- **Give every folder with source code an `AGENTS.md`.**
- **Do not add a `version`** to `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json` or `.antigravity-plugin/plugin.json`. The release adds it where it is needed. `orca-plugin.json` does have one, and it is always the version of the npm package.

## 4. Show that it works

A change to a shared skill that is more than new wording needs evidence that others can check: what should happen, what happened before, which file has changed, and the command that shows it. Write this down in the [register](../skills/skill-extraction-workflow/references/source-register.md), the list of all changes to rules with their evidence. If the responsible skill names another place, use that one.

Use one of these labels:

- `RED-baseline`: a behavior, the routing, a check or an acceptance rule has changed, and you can reproduce the failure from before.
- `semantic-control`: you only moved or split something, and a reviewer has confirmed that it does the same as before.
- `not-applicable: docs-only`: you changed only pages for people, and no skill, reference, check, template, hook or installer.

Do not put private sources into the repository. Keep them where only the people who may see them have access.

### If you change only pages for people

These are the pages in `docs/` and the README. Start with `tighten-doc`, and use the label `not-applicable: docs-only`. CI does not ask for the results of a review here. Two things can still fail:

- A link, if you rename a page or a heading. `python3 scripts/check-markdown-links.py .` finds missing files, but not missing headings, so search for the old heading in the whole repository.
- A test that looks for certain words on the page. `git grep -n "docs/<page>.md" -- '*.sh' '*.py' '*.mjs'` shows whether there is one.

## 5. Run the tests

You need Git, Python 3, Ruby, `jq`, `rg` (ripgrep), and Node.js 20 or later. Install the Python packages for the tests once:

```bash
python3 -m pip install -r requirements-test.txt
```

**Before every push,** commit, and then run

```bash
CCL_SKILL_BASE_REF=origin/main make test-affected
```

This always runs the main check `check-ccl-skills.sh`, the check of commit messages and branch names, and the check for missing `AGENTS.md` files. It selects all other tests by the paths that you have changed. To see which tests would run, use `test-affected-plan` instead of `test-affected`.

- **Skipped tests:** the output marks slow tests as skipped. CI runs them, and also the tests that were not selected. If you have changed a skipped test, or the script that it tests, run it yourself.
- **Tests that CI does not run:** there are two groups. If you change `public-data-acquisition.md` in `multi-perspective-research`, `test-affected` itself selects its test. If you change `scripts/verify-sandbox/`, you have to run `make test-verify-sandbox`, which needs Docker.
- **After a change to the npm package,** run

  ```bash
  npm --prefix packages/ccl-skills-npm ci
  npm --prefix packages/ccl-skills-npm test
  npm --prefix packages/ccl-skills-npm run test:pack
  (cd packages/ccl-skills-npm && node scripts/build-plugin-assets.mjs)
  ```

- **After a fix,** rerun only the tests that it can affect.
- **If CI fails,** run only the failed test on your machine, and fix the cause before you push again.

`make test` runs almost everything. Use it only if CI is not available, or if your change affects too much to select single tests. It has three parts:

| Command | What it runs | Job in CI |
| --- | --- | --- |
| `make test-repo-gates` | All checks of the repository, and the tests of the hooks and scripts | `repository-gates` |
| `make test-regressions-fast` | The fast tests of the main check | `regression-fast` |
| `make test-code-review` | The tests of `code-review` | `code-review-regressions-1` and `-2`, `code-review-abort-leak-1` and `-2` |

CI also runs

- the slow tests of the main check (`regression-heavy`)
- the tests of the npm package, and of the archives with the plugin for OpenCode and Antigravity (`npm-packages`)
- the tests of the graders (`code-quality-tasks`). A grader is a script that decides whether an agent has solved a coding task when we measure the skills
- one more check in `repository-gates`: whether the pages name the right number of skills

If you want Git to check before every push, turn on the Git hook that comes with this repository:

```bash
git config core.hooksPath .githooks
```

## 6. Get a review

You start the reviews yourself. A change to a skill, a hook, or anything else that the plugin installs or runs for its users, such as `scripts/install.sh` or `hooks.json`, needs two:

1. an independent review by another model
2. after you have dealt with its findings, a second pass that tries to break the change

Only if a script can show that nothing but typing errors, punctuation or formatting has changed, the first review is enough. A description at the top of a `SKILL.md` always needs both.

If you change something after the second pass, have that part checked once more. [The rules for reviews](../skills/skill-extraction-workflow/references/dual-track-review-gate.md) have the details and the commands. The results stay on your machine. No script in CI checks that you ran the reviews, so it is up to you.

### Plans and records

Do not commit the plan of a change, the results of its reviews, or the records of its tests. That holds for every folder, not only for `specs/`. The desktop app Orca installs the plugin from this repository and accepts at most 2,000 files and 50 MiB. In December 2026, `specs/` alone had more than 2,600 files. `scripts/check-plugin-limits.py` refuses files in `specs/` and warns before the limit is reached.

What others need to know goes into the pull request: what was wrong, what is different now, and which checks ran. A rule or a reason that stays important belongs in the skill or in a page under `docs/`.

Some rules, comments and rows of the register still name a path that begins with `specs/`. Read such a file with `git show 5d02059a:<path>`, from the last commit that has them.

## 7. Open the pull request

- **Leave out everything that does not belong to the change.** A normal change does not publish a package, create a release, or change a protected setting of the repository, such as the rules for the branch `main`.
- **Say first what was wrong, and what is different now** for someone who uses the skills. Then list what you have tested, with links to files or commands, what you have left out, and which risks remain. Write the title and the description in English.
- **Check the title and the description** before you open the pull request, as [AGENTS.md](../AGENTS.md) describes under "Keep sessions out of shared Git text".

All checks in CI have to pass before a merge. GitHub enforces most of them for `main`. It also requires that your branch contains the latest `main`, and that every conversation is resolved. These rules are in the settings of the repository on GitHub, not in the files under `.github/workflows/`. Look in the settings if you are not sure.

## Publish a version

Only release maintainers do this. [Publish a release](npm-release.md) has the steps.

An agent needs a request from the user, or a plan with the release in it that the user has approved. What this allows:

- **It covers every step of this release:** the version number, the commit, the push, the pull request, the merge, the tag and the release workflow. The agent runs all checks, but does not ask again for every step.
- **A limit in the request comes first,** for example "only prepare it" or "stop before the tag".
- **Mentioning a future release is not a request.** It does not even allow a new version number.
- **Changing permissions or protected settings, and removing something from npm, always needs separate approval.**
