# Isolated development and working alongside others

> **When to come here**: before you start any task, even a one-line change. The one rule to remember: **never develop on main (the main checkout or the main branch)**. Create a branch and a worktree first, then edit. As soon as the work is integrated into its target branch, clean up.
>
> The authoritative rules are in the [`worktree-isolation` skill](../skills/worktree-isolation/SKILL.md). The [architecture overview](ARCHITECTURE.md) explains how a task reaches the right skill, and what one installation covers when you work in several projects.

## When to use it

- You are starting a task: a feature, a fix or any other change. This holds even when you work alone on one thing.
- You are working on two versions or two tasks at once.
- You are changing a shared repository such as ccl-skills.
- The edit guard refused an edit. (The guard is a hook, described below, that stops edits in the wrong checkout.)
- The work in a worktree is done and you want to clean up.

## Why

The main checkout (the working tree on main) is **the clean baseline where finished work is integrated. Nobody develops in it.** Each task gets its own worktree; two tasks at the same time get two. Neither touches the main checkout, so they cannot overwrite each other's files. Worktrees are cheap, so there is no exception for a one-line change or for working alone. The same holds when you work on several projects at once.

The edit guard refuses edits in a main checkout, and in a worktree that is still on the default branch. It does so in every repository, on hosts where a hook can stop an edit. It lets a few edits through that a worktree cannot serve, such as a change to a file that git ignores. It lets none of them through in a main checkout that has a `.worktree-only` marker file or another live worktree. The full list is in the skill's section on refusals.

Switching to a branch with `git checkout` in the main checkout does not isolate you. **There is only one working tree there, and everyone in it is switched with you.** If others work there at the same time, their changes end up in your branch and yours in theirs. For real isolation, use a separate worktree.

**Do not count on the directory you last changed to.** With several worktrees, the shell's current directory can be silently reset to the main checkout **between two commands**, and the path of a removed worktree stops working. So:

- **Use `git -C "<absolute worktree path>" …` for every git command that changes something** (`add`, `commit`, `merge`, `branch` and so on).
- **Use absolute paths when you write files.**
- If a command has to run in a certain directory (tests in the worktree, a build, a dev server), change to it **in the same call**: `cd <absolute path> && <command>`. Do not expect the next command to start there.

A bare `git commit` in the wrong place usually lands in the main checkout, on the **wrong branch**, without any warning, and nobody notices until the merge.

**The same path in two checkouts is two different files.** In a new worktree, read the file there before you change it, even if you remember it from another checkout. What you remember may be out of date, and your edit would then be wrong.

## Across projects: which directory to work in

The skills are global plugins, and you use them in **any product repository**. Isolation applies to **the repository you are changing now**, not to the ccl-skills repository.

| What you are doing | Where to create the worktree |
|---|---|
| A feature or bug fix in product repository X | In X, from the root of its main checkout: `git worktree add -b <iter> <primary-root>/.work/worktrees/<iter> <base>`. `<iter>` is a short name for the task |
| A change to the ccl-skills skills themselves | In the ccl-skills repository. It has the `.worktree-only` marker, so the guard makes no exception in its main checkout |

Principles:

- **One main checkout per project, one worktree per task.** The **default, recommended path** of a new worktree is `.work/worktrees/<iter>` under the root of the project's main checkout. Local notes about it (the script calls them lane metadata) go in `.work/lanes/<iter>.json`. This is a convention, not a safety condition. If a feature worktree already exists somewhere else and meets the safety conditions, the check in Step 0 still says `SAFE`. It only adds a warning that suggests `.work/worktrees` for new ones and does not stop you.
- Do not change project B from project A's directory. For a task across projects, say explicitly which repository each part is in.
- If work takes long, or spans several sessions or projects, keep it in a durable file (a spec or plan), not only in the conversation.

## Step 0: check before you start

This is the first step of every implementation task. Do it yourself, without waiting to be told.

```bash
bash <skills root>/worktree-isolation/scripts/worktree-status.sh --slug <iter-or-feature>
```

`<skills root>` is the `skills/` directory of the installed plugin or of a ccl-skills checkout. An agent that has loaded the skill knows this path.

Edit only when it says `SAFE`. When the script is not available, check by hand:

```bash
GIT_DIR=$(cd "$(git rev-parse --git-dir)" && pwd -P)
GIT_COMMON=$(cd "$(git rev-parse --git-common-dir)" && pwd -P)
SUPER=$(git rev-parse --show-superproject-working-tree)   # not empty: you are in a submodule
BRANCH=$(git symbolic-ref --quiet --short HEAD)
```

- `GIT_DIR != GIT_COMMON` **and `BRANCH` is a named feature branch** (not main or the default branch, not detached), **and `SUPER` is empty** → you are isolated; start working.
- In a submodule (`SUPER` is not empty) → you are not isolated, and `PRIMARY_ROOT` below would point inside `.git`. Run `git worktree add -b <iter-or-feature> <path> <base>` in the submodule with a path outside the parent repository.
- Otherwise (you are in the main checkout, or in a worktree that is still on main or on no branch at all) → create a branch and a worktree first:
  ```bash
  PRIMARY_ROOT=$(cd "$(dirname "$(git rev-parse --git-common-dir)")" && pwd -P)
  git worktree add -b <iter-or-feature> "$PRIMARY_ROOT/.work/worktrees/<iter>" <base>
  cd "$PRIMARY_ROOT/.work/worktrees/<iter>"
  ```

## The flow at a glance

| Stage | What to do | Hard rule |
|---|---|---|
| Start | Step 0 check → create a worktree and branch if not isolated | No development on main or in the main checkout |
| Develop | Edit and commit in the worktree | — |
| Before the merge | If you are behind the target branch, update first (prevents stale reverts) | See "Before the merge" below |
| Integrate | Go through an MR | Changes reach `main` or the default branch only when the platform merges an MR/PR, whether or not the branch is protected |
| Clean up | Remove the worktree, the local branch and the remote branch right away | Delete only after you confirm the integration and that nobody still uses the tree |

The chart shows the **three decisions** along the way: are you isolated, are you up to date before the merge, and is the work integrated before you clean up?

```mermaid
flowchart TD
  T["About to start a task, even a one-line change"] --> Q0{"Step 0: GIT_DIR ≠ GIT_COMMON and on a named feature branch?"}
  Q0 -->|"no (main checkout / still on main / detached)"| NEW["git worktree add -b iter <primary-root>/.work/worktrees/iter, then go there"]
  Q0 -->|"yes, isolated"| DEV["Edit + commit in the worktree"]
  NEW --> DEV
  DEV --> M{"Before the merge: behind the target branch?"}
  M -->|"yes"| UPD["Update first (rebase a private branch / merge or update branch for a pushed one) → read the full diff of the files both sides changed, to prevent stale reverts"]
  M -->|"no"| MR["Integrate through an MR; no direct push to main"]
  UPD --> MR
  MR --> INT{"Integrated? Development branches: the MR is merged, or the tip is an ancestor of the target (a squash cannot be tested → keep to be safe); main/default branch: only a platform merge counts"}
  INT -->|"yes"| CLEAN["Clean up right away: worktree remove + branch -d + delete the remote branch"]
  INT -->|"no"| WAIT["Not confirmed, keep it for now"]
```

## Before the merge: if you are behind, update first

After you branch off, the target branch usually moves on, and a branch that lives long falls behind. **If yours is behind, bring it up to date with the target first, then merge.**

Otherwise the merge can undo a fix without anyone noticing (a stale revert). This happens when the branch has **rewritten, regenerated or reformatted whole files** from an old version: someone ran a formatter, regenerated code, changed a lockfile or did a broad find and replace. The merge then takes the branch's old content and **silently overwrites what the target has just fixed**. **A squash merge is the most dangerous**: everything becomes one commit, and the history no longer shows the revert.

> Being behind does not always undo a fix, and neither do changes on both sides. It happens **only when the branch puts an old version back over something the target has already fixed**. Do not exaggerate this risk, and do not play it down.

Work in this order:

1. Run `git fetch`.
2. Write down the exact commit (SHA) of the target branch, and check everything against that commit.
3. Check whether your branch is behind it.
4. If it is, update your branch. You can rebase a private branch. For a pushed branch with an MR, merge the target into it or use the platform's "update branch"; do not rebase and force-push out of habit.
5. After the merge, **read the full diff of the files that both sides changed**. `--stat` does not show a revert inside a file.

The complete commands are in the section on updating before a merge, in worktree-isolation's [landing checks before a push, an MR or a merge](../skills/worktree-isolation/references/pre-merge-landing-checks.md).

## Cleanup: as soon as the work is integrated, locally and on the remote

**What counts as integrated.** Between development branches, either of these is enough: the MR is merged, or the tip of the branch is an ancestor of the target branch (`git merge-base --is-ancestor <branch> <target>` exits 0). After a squash merge the ancestor test cannot succeed, so treat the branch as "not confirmed" and keep it to be safe. `main` and the default branch are stricter: only a merge of the MR/PR by the platform, at the current head SHA, counts. See the integration criteria in [merging and teardown](../skills/worktree-isolation/references/merge-and-teardown.md).

**Check that nobody still needs the tree.** Keep the tree and its branch while another session or process uses them, or while something started there still has an effect outside it that is not finished, such as a deployment.

**Look at the ignored files before you delete the directory.** Without `--force`, `git worktree remove` refuses a tree with changes or untracked files. **Files that git ignores do not stop it: they are deleted with the directory**, and you cannot get them back:

```bash
git -C <worktree path> status --ignored -s   # must exit 0; if the command fails, treat it as "not scanned" and do not go on as if the output were empty
```

Decide by **what it costs to recreate a file**, not by whether it is ignored:

- **Cheap to recreate: drop it**; you do not need to ask: `.venv`, `node_modules`, build and test outputs, caches, logs.
- **Costly to recreate: copy it to the main checkout first, with rsync**: intermediate data from a long run, collected results, training outputs.
- If you are not sure, treat it as costly.

A session removes its own tree when it is finished, also when it merged nothing: an investigation, a check, or work that another session has taken over. To remove the tree that your own session runs in, use `<skills root>/worktree-isolation/scripts/worktree-self-cleanup.sh [--ignored-reviewed] <path>`. It refuses a tree with ignored files until you have looked at them and pass `--ignored-reviewed`. If the session does not run in Orca, an app that manages sessions and worktrees, make this the last command of your turn, because it deletes the directory you are in. In Codex without Orca it refuses, and the tree stays. For any other tree:

```bash
# Run in the main checkout, not inside the worktree you are removing
git worktree remove <path>      # without --force: a dirty or locked tree is refused → find out why first
git branch -d <branch>          # -d, not -D: refusing an unmerged branch is the safety net
git worktree prune
git worktree list && git branch # check that both are gone
```

**Whether to delete a branch depends on whether it is still used after the merge, not on its name.**

- On the remote, delete only temporary source branches that were created for this change and that nobody uses after the merge. The same condition applies to a `release/*` branch that has been released.
- If a branch stays in use, keep it, and do not set remove-source-branch for it when you create the MR: for example `dev` when you merge `dev` into `main`, or a release branch that still needs a tag or a patch.
- If you are not sure, keep it and say why.

How you delete the remote branch depends on how the work was merged:

- **By an MR**: wait until **the user has explicitly ordered the merge**, under the merge protocol in [merging and teardown](../skills/worktree-isolation/references/merge-and-teardown.md). The platform's remove-source-branch then deletes the branch along with the merge. Item 3 of that protocol has the recommended merge command with its safeguards; add `--remove-source-branch` to it. This page does not show a bare command, so that nobody copies one without them. Wanting to clean up does not authorize you to merge.
- **By a local merge**: if you pushed the branch, use `git push origin --delete <branch>`.

**Safety limits.** Delete only after you have confirmed the integration. Use `remove` without `--force`, and `branch -d`, not `-D`. When git refuses, it is protecting work that has not been delivered. Never delete the main checkout or the default branch.

**Many leftover worktrees at once.** Use `<skills root>/worktree-isolation/scripts/worktree-sweep.sh <integration-ref>`. By default it only lists what it would delete (a dry run); it acts only with `--apply`. `<integration-ref>` is a development branch; the script refuses the default branch, which needs the platform's record of the merge. The script does not check whether a tree is in use. So check every tree in the dry-run list first. If one is in use or you cannot tell, do not run `--apply` on that batch.

## Further reading

- [worktree-isolation skill](../skills/worktree-isolation/SKILL.md) (the check before you start, and where to go at each later step)
- [Landing checks before a push, an MR or a merge](../skills/worktree-isolation/references/pre-merge-landing-checks.md) (with the full command order for updating before a merge)
- [Merging and teardown](../skills/worktree-isolation/references/merge-and-teardown.md) (merge protocol, integration criteria, cleanup order)
- [Architecture overview](ARCHITECTURE.md)
- If the optional skill `superpowers:finishing-a-development-branch` is installed, its interactive menu can handle the merge. It does not look for ignored files before it deletes a worktree, so look for them first, as described above
