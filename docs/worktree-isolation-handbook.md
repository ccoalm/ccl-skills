# Isolated development and working alongside others

> **When to come here**: before you start any iteration or feature, or change even one line. The one rule to remember: **never develop on main (the main checkout or the main branch)**. Create a branch and a worktree first, then edit. As soon as the work is integrated into its target branch, clean up.
>
> The authoritative rules are in the [`worktree-isolation` skill](../skills/worktree-isolation/SKILL.md). For how the repository routes work, and for what an install covers across projects, see the [architecture overview](ARCHITECTURE.md).

## When to use it

- You are starting any iteration, feature or change. This applies when you work alone on one thing too, not only in parallel.
- You are working on two versions or two iterations at once.
- You are changing a shared repository such as ccl-skills.
- The edit-isolation guard denied an edit.
- The work in a worktree is done and you want to clean up.

## Why

The main checkout (the working tree on main) is **a clean baseline and integration point, not a place to develop**. Do each iteration in its own worktree; for two iterations in parallel, use two worktrees. Neither touches the main checkout, so they cannot overwrite (clobber) each other. Worktrees are cheap, so a one-line change or working alone is no exception. The same goes for parallel work across several projects.

The edit guard refuses such edits in every repository, with or without a `.worktree-only` marker, on hosts where a hook's refusal stops the edit. What it lets through, and why, is in the skill's section on refusals.

`git checkout` to another branch **moves the one shared working tree**. So if you check out a branch in the main checkout and carry on there, you are not isolated: when others work in parallel, you take their changes along with you. For real isolation, use a separate worktree.

**Do not rely on "where I last ran cd".** With several worktrees, the shell's current directory can be silently reset to the main checkout **between two commands**, and the path of a removed worktree stops working. So:

- **For every git change, use `git -C "<absolute worktree path>" …`** (`add` / `commit` / `merge` / `branch` alike); do not rely on the current directory.
- **Write files by absolute path**.
- If a command really needs a working directory (running tests in the worktree, a build, a dev server), use **one** `cd <absolute path> && <command>`, so that the directory is set in the same call. Do not assume that it survives to the next command.

If you run a bare `git commit` in the wrong place, this is what usually happens: the commit silently lands in the main checkout, on the **wrong branch**, and nobody notices until the merge.

**The same path in two checkouts is two different files**: in a new worktree, even if you "remember" what a file looks like, read the actual file in this worktree before you change it. If you edit from your memory of another checkout, you work from old content and get the change wrong.

## Across projects: which directory to work in

The skills are global plugins, and you use them in **any product repository**. Isolation applies to **the repository you are changing now**, not to the ccl-skills repository.

| What you are doing | Where to create the worktree |
|---|---|
| A requirement or bug in product repository X | The root of X's main checkout: `git worktree add -b <iter> <primary-root>/.work/worktrees/<iter> <base>` |
| Changing the ccl-skills skills themselves | The ccl-skills repository. It has a `.worktree-only` marker, so the guard makes no exception in its main checkout |

Principles:

- **One checkout per project, one worktree per iteration**. The **default, recommended path** of a new worktree is `.work/worktrees/<iter>` under the root of that project's main checkout, and local lane metadata goes in `.work/lanes/<iter>.json` by convention. This is a convention, not a hard safety condition. If a separate feature worktree already exists outside `.work/worktrees` and meets the hard safety conditions, it is still `SAFE`. The status script only prints a non-blocking warning for it and suggests `.work/worktrees` for new lanes.
- Do not change project B from project A's directory. For a task across projects, say explicitly which repository each part is in.
- If work is long or crosses sessions or projects, keep it in a durable file (a spec or plan), not only in the conversation.

## Step 0 · Check before you start (the first step of every implementation task; do it yourself)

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

- `GIT_DIR != GIT_COMMON` **and `BRANCH` is a named feature branch** (not main or the default branch, not detached), **and `SUPER` is empty** → already isolated, start working.
- In a submodule (`SUPER` is not empty) → you are not isolated, and `PRIMARY_ROOT` below would point inside `.git`. Run `git worktree add -b <iter-or-feature> <path> <base>` in the submodule with a path outside the parent repository.
- Otherwise (you are in the main checkout, or in a worktree that is still on main) → create a branch and a worktree first:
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
| Clean up | Remove the worktree, the local branch and the remote branch at once | Delete only after you confirm the integration and that nobody still uses the tree |

The table lists the stages. The chart below shows the **three decisions** you must make on the way (isolated / updated before the merge / integrated before cleanup):

```mermaid
flowchart TD
  T["About to start: any iteration / feature / even one line"] --> Q0{"Step 0: GIT_DIR ≠ GIT_COMMON and on a named feature branch?"}
  Q0 -->|"no (main checkout / still on main / detached)"| NEW["git worktree add -b iter <primary-root>/.work/worktrees/iter, then go there"]
  Q0 -->|"yes, isolated"| DEV["Edit + commit in the worktree"]
  NEW --> DEV
  DEV --> M{"Before the merge: behind the target branch?"}
  M -->|"yes"| UPD["Update first (rebase a private branch / merge or update branch for a pushed one) → read the full diff of the colliding files to prevent stale reverts"]
  M -->|"no"| MR["Integrate through an MR; no direct push to main"]
  UPD --> MR
  MR --> INT{"Integrated? Development branches: the MR is merged, or the tip is an ancestor of the target (a squash cannot be tested → keep to be safe); main/default branch: only a platform merge counts"}
  INT -->|"yes"| CLEAN["Clean up at once: worktree remove + branch -d + delete the remote branch"]
  INT -->|"no"| WAIT["Not confirmed, keep it for now"]
```

## Before the merge: if you are behind, update first (prevents silent stale reverts)

After you branch off, the target branch usually moves on, and a long-lived branch falls behind. So **if you are behind, update to the target branch first, then merge**.

Merging directly is risky for this reason: when a branch has **rewritten, regenerated or reformatted whole files** from an old snapshot (a formatter, regenerated code, a changed lockfile, a broad find/replace), the merge uses the branch's old content and **silently overwrites the part the target has just fixed**. **A squash is the most dangerous**: everything becomes one commit, and you cannot see the revert in the history afterwards.

> Be exact about when this happens. Being behind does not always cause a revert, and neither do changes on both sides. It happens **only when the branch puts an old version back over the same part that the target has already fixed**. Do not overstate the risk or play it down.

Do this before the merge, in order: `git fetch` → pin the target SHA → check whether you are behind → update: you can rebase a private branch; for a pushed branch with an MR, use merge or the platform's "update branch" (do not rebase and force-push by reflex) → after the merge, **read the full diff of the colliding files** (`--stat` does not show a revert inside a file). The complete commands are in the section on updating before merging into the target branch, in worktree-isolation's [landing checks before a push, an MR or a merge](../skills/worktree-isolation/references/pre-merge-landing-checks.md).

## Cleanup: as soon as it is integrated (local + remote)

**What counts as "integrated"** (**between development branches**, either one is enough): the MR is merged; or the branch tip is an ancestor of the target branch (`git merge-base --is-ancestor <branch> <target>` exits 0). After a squash merge, the ancestor test cannot succeed → treat the branch as "not confirmed" and keep it to be safe. `main` or the default branch is stricter: only a platform MR/PR merge completed at the current head SHA counts (see the integration criteria in [merging and teardown](../skills/worktree-isolation/references/merge-and-teardown.md)).

**Check that the tree is free.** Keep the tree and its branch while another session or process uses them, or while an external side effect started there is unfinished.

**Look at the ignored outputs before you delete the directory.** `git worktree remove` without `--force` refuses a dirty tree and untracked files, but **gitignored files do not count as "dirty": they are deleted with the directory, git does not stop you**, and they cannot be recovered:

```bash
git -C <worktree path> status --ignored -s   # must exit 0; if the command fails, treat it as "not scanned" and do not go on as if the output were empty
```

Decide by **what it costs to recreate a file**, not by whether it is ignored:

- **Cheap to recreate: drop it**; you do not need to ask: `.venv`, `node_modules`, build and test outputs, caches, logs.
- **Costly to recreate: rsync it to the main checkout first**: intermediate data that took a long run to get, collected results, training outputs.
- If you are not sure, treat it as costly.

To remove the tree your own session runs in, use `<skills root>/worktree-isolation/scripts/worktree-self-cleanup.sh [--ignored-reviewed] <path>`. It refuses a tree with ignored files until you have looked at them and pass `--ignored-reviewed`. Outside Orca, make it the last command of the turn, because it removes the directory you are in; in Codex outside Orca it refuses, and the tree stays. For any other tree:

```bash
# Run in the main checkout, not inside the worktree you are removing
git worktree remove <path>      # without --force: a dirty or locked tree is refused → find out why first
git branch -d <branch>          # -d, not -D: refusing an unmerged branch is the safety net
git worktree prune
git worktree list && git branch # check that both are gone
```

**Whether to delete a branch depends on whether it is still used after the merge, not on its name.**

- On the remote, clean up only temporary source branches that this delivery created and nobody uses after the merge. The same condition applies to a `release/*` branch that has been released.
- If a branch stays in use, keep it, and do not set remove-source-branch for it when you create the MR: for example `dev` when you merge `dev` into `main`, or a release branch that still needs a tag or a patch.
- If you are not sure, keep it and say why.

How you delete the remote branch depends on the path. On the MR path, wait until **the user has explicitly ordered the merge** (under the merge protocol in [merging and teardown](../skills/worktree-isolation/references/merge-and-teardown.md)); the platform's remove-source-branch then deletes the branch along with the merge. Item 3 of that protocol has the recommended guarded command, and you add `--remove-source-branch` to it; this page gives no bare merge command to copy. Wanting to clean up is not an authorization to merge. On the local merge path, if you pushed the branch, use `git push origin --delete <branch>`.

**Safety limits**: delete only after you confirm the integration. Use `remove` (without `--force`) and `branch -d` (not `-D`). If git refuses, that is what protects undelivered work. Never delete the main checkout or the default branch blindly. To clear a backlog in bulk, use `<skills root>/worktree-isolation/scripts/worktree-sweep.sh <integration-ref>` (a dry run by default; it acts only with `--apply`). `<integration-ref>` is a development branch; the script refuses the default branch, which needs the platform's record of the merge. The script does not check whether a tree is in use. Check every tree in the dry-run list first; if one is in use or you cannot tell, do not run `--apply` on that batch.

## Further reading

- [worktree-isolation skill](../skills/worktree-isolation/SKILL.md) (the check before you start, and where to go at each later step)
- [Landing checks before a push, an MR or a merge](../skills/worktree-isolation/references/pre-merge-landing-checks.md) (with the full command order for updating before a merge)
- [Merging and teardown](../skills/worktree-isolation/references/merge-and-teardown.md) (merge protocol, integration criteria, cleanup order)
- [Architecture overview](ARCHITECTURE.md)
- If `superpowers:finishing-a-development-branch` is installed, its interactive menu can handle the merge. It does not scan gitignored outputs before it deletes a worktree, so scan first as described above
