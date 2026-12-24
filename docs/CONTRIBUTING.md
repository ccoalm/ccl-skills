# Contributing

The rules for this repository are in [AGENTS.md](../AGENTS.md). They count for people and for agents. An `AGENTS.md` in a folder adds rules for that folder. This page takes you through a change, from the first command to the pull request.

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
| Repair a failing test or another defect | `defect-diagnosis`, before you change any code |
| Finish a text for readers | `tighten-doc`, once its content is settled |

Read the `SKILL.md`, and of its references only those that your change needs.

## 3. Make the change

- **Write in English.** [AGENTS.md](../AGENTS.md) lists the few exceptions, under "Rules for changes".
- **Keep the skills usable everywhere.** Leave out credentials, names of internal hosts, paths on your machine, customer data, and examples that only make sense in one company.
- **Keep `SKILL.md` short.** It has the triggers, the routing, the hard rules, and stable links. Long checklists, examples and details go into `references/`.
- **A new `description` is a new routing.** The same goes for a trigger phrase, a "Skip" line, and a line that sends the reader to another skill. Changing one of them is never only a change of wording.
- **Give every folder with source code an `AGENTS.md`.**
- **Do not add a `version`** to `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json` or `.antigravity-plugin/plugin.json`.

## 4. Show that it works

A change to a shared skill that is more than new wording needs evidence that others can check: what should happen, what happened before, which path has changed, and the command that shows it. Write this down in the [register](../skills/skill-extraction-workflow/references/source-register.md), or where the responsible skill wants it.

Use one of these labels:

- `RED-baseline`: a behavior, the routing, a check or an acceptance rule has changed, and you can reproduce the failure from before.
- `semantic-control`: you only moved or split something, and a reviewer has confirmed that it does the same as before.
- `not-applicable: docs-only`: you changed only pages for people, and no skill, reference, check, template, hook or installer.

Do not put private sources into the repository. Keep them in a record that only the right people can open.

### If you change only pages for people

These are the pages in `docs/` and the README. Start with `tighten-doc`, and use the label `not-applicable: docs-only`. CI does not ask for the results of a review here. Two things can still fail:

- A link, if you rename a page or a heading. `python3 scripts/check-markdown-links.py .` finds missing files, but not missing headings, so search for the old heading in the whole repository.
- A test that looks for a sentence of the page. `git grep -n "docs/<page>.md" -- '*.sh' '*.py' '*.mjs'` shows whether there is one.

## 5. Run the tests

You need Git, Python 3, Ruby, `jq`, `rg` (ripgrep), and Node.js 20 or later. Install the Python packages for the tests once:

```bash
python3 -m pip install -r requirements-test.txt
```

**Before every push,** commit, and then run

```bash
CCL_SKILL_BASE_REF=origin/main make test-affected
```

This always runs the main check `check-ccl-skills.sh`, the check of commit messages and branch names, and the check for missing `AGENTS.md` files. It chooses all other tests by the paths that you have changed. `test-affected-plan` in the same command only shows the choice.

- **Skipped tests:** CI runs those that the output calls skipped, and those that were not chosen. If you have changed one of these tests, or the script that it tests, run it yourself.
- **Tests that CI does not run:** `test-affected` chooses those of `multi-perspective-research` itself. After a change in `scripts/verify-sandbox/`, run `make test-verify-sandbox`, which needs Docker.
- **After a change to the npm package,** run

  ```bash
  npm --prefix packages/ccl-skills-npm ci
  npm --prefix packages/ccl-skills-npm test
  npm --prefix packages/ccl-skills-npm run test:pack
  (cd packages/ccl-skills-npm && node scripts/build-plugin-assets.mjs)
  ```

- **After a correction,** repeat only the tests that it can affect.
- **If CI fails,** run only the failed test on your machine, and repair the cause before you push again.

`make test` runs almost everything. Use it only if CI is not available, or if your change is too broad for a selection. It has three parts:

| Command | What it runs | Job in CI |
| --- | --- | --- |
| `make test-repo-gates` | All checks of the repository, and the tests of the hooks and scripts | `repository-gates` |
| `make test-regressions-fast` | The fast tests of the main check | `regression-fast` |
| `make test-code-review` | The tests of `code-review` | `code-review-regressions-1` and `-2`, `code-review-abort-leak-1` and `-2` |

CI has more: the slow tests of the main check (`regression-heavy`), the npm package and the plugin archives (`npm-packages`), the graders of the code tasks (`code-quality-tasks`), and, as part of `repository-gates`, the number of skills in the texts and the results of the reviews.

If you want Git to check before every push, turn on the hook of this repository:

```bash
git config core.hooksPath .githooks
```

## 6. Get a review

You start the reviews yourself. A change to a skill or a hook, unless it is only wording, needs two:

1. an independent review by another model
2. after you have dealt with its findings, a second pass that tries to break the change

If you change something after the second pass, have that part checked once more. [The rules for reviews](../skills/skill-extraction-workflow/references/dual-track-review-gate.md) have the details and the commands. Commit the results to the folder `evidence/` of your change under `specs/`, and check that nothing is missing:

```bash
git fetch origin
python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --repo-root . --base origin/main
```

## 7. Open the pull request

- **Leave out everything that does not belong to the change.** A normal change publishes no package, creates no release, and touches no protected setting.
- **Say first what was wrong, and what is different now** for someone who uses the skills. Then list what you have tested, with links to files or commands, what you have left out, and which risks remain. The title and the text are in English.
- **Check the text** before you publish it, as [AGENTS.md](../AGENTS.md) describes under "Keep sessions out of shared Git text".

All checks in CI have to pass before a merge. GitHub enforces most of them for `main`. It also wants the branch to have the latest `main`, and every conversation to be resolved. These are settings of the repository, not of the workflow file, so look there if you are not sure.

## Publish a version

Only the maintainers of releases do this, and [Publish a release](npm-release.md) has the steps. If you are asked to publish this version, or if a plan that the user has approved includes it, that covers the version number, the commit, the push, the pull request, the merge, the tag and the workflow. Run all checks, but do not ask again for every step. That somebody mentions a future release is no permission, not even for a new version number. If the request is only to prepare, or to stop, or has another limit, this comes first. Changing permissions or protected settings, and removing something from npm, always need a permission of their own.
