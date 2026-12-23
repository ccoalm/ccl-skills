# Isolated development and working alongside others

> **When to come here**: before you start any iteration or feature, or change even one line. The core in one sentence: **never develop on main (the main checkout or the main branch)**. Create a branch and a worktree first, then edit; as soon as the work is integrated into its target branch, clean up.
>
> The authoritative rules are in the [`worktree-isolation` skill](../skills/worktree-isolation/SKILL.md). For repository-level routing and where installs apply across projects, see the [architecture overview](ARCHITECTURE.md).

## When to use it

- Starting any iteration, feature or change (also when you work alone on one thing, not only in parallel).
- Working on two versions or two iterations at once.
- Changing a shared repository such as ccl-skills.
- The edit-isolation guard denied an edit.
- Cleaning up a worktree when the work is done.

## Why

The main checkout (the working tree on main) is **a clean baseline and integration point, not a place to develop**. Each iteration happens in its own worktree, and two iterations in parallel mean two worktrees. Neither touches the main checkout, so they cannot overwrite (clobber) each other. Worktrees are cheap, so there is no exception.

The edit guard refuses such edits in every repository, with or without a `.worktree-only` marker, on hosts where a hook's refusal stops the edit. What it lets through, and why, is in the skill's section on refusals.

`git checkout` to another branch **moves the one shared working tree**. Checking out a branch on main and carrying on is therefore not isolation: with parallel work it takes other people's changes along with it. Real isolation is a separate worktree.

**Do not rely on "where I last ran cd".** With several worktrees, the shell's current directory can be silently reset to the main checkout **between two commands**, and the path of a removed worktree stops working. So:

- **Every git change uses `git -C "<absolute worktree path>" …`** (`add` / `commit` / `merge` / `branch` alike), and does not rely on the current directory.
- **Write files by absolute path**.
- A command that really needs a working directory (running tests in the worktree, a build, a dev server) uses **one** `cd <absolute path> && <command>`, set at the moment of the call. Do not assume that it survives to the next command.

The typical damage from a bare `git commit` in the wrong place: the commit silently lands in the main checkout, on the **wrong branch**, and nobody notices until the merge.

**The same path in two checkouts is two different files**: in a new worktree, even if you "remember" what a file looks like, read the actual file in this worktree before you change it. Editing from the memory of another checkout changes old content.

## Across projects: which directory to work in

The skills are global plugins, and you use them in **any product repository**. Isolation applies to **the repository you are changing now**, not to the ccl-skills repository.

| What you are doing | Where to create the worktree |
|---|---|
| A requirement or bug in product repository X | The root of X's main checkout: `git worktree add -b <iter> <primary-root>/.work/worktrees/<iter> <base>` |
| Changing the ccl-skills skills themselves | The ccl-skills repository. It has a `.worktree-only` marker, so the guard makes no exception in its main checkout |

Principles:

- **One checkout per project, one worktree per iteration**. The **default, recommended path** of a new worktree is `.work/worktrees/<iter>` under the root of that project's main checkout, and local lane metadata goes in `.work/lanes/<iter>.json` by convention. This is a convention, not a hard safety condition: an existing separate feature worktree outside `.work/worktrees` is still `SAFE` if it meets the hard safety conditions. The status script only prints a non-blocking warning for it and suggests `.work/worktrees` for new lanes.
- Do not change project B from project A's directory. For a task across projects, say explicitly which repository each part is in.
- Several projects or iterations in parallel = several worktrees.
- Anchor long, cross-session or cross-project work to a durable file (a spec or plan), not only to the conversation.

## Step 0 · Check before you start (the first step of every implementation task; do it yourself)

```bash
GIT_DIR=$(cd "$(git rev-parse --git-dir)" && pwd -P)
GIT_COMMON=$(cd "$(git rev-parse --git-common-dir)" && pwd -P)
BRANCH=$(git symbolic-ref --quiet --short HEAD)
```

- `GIT_DIR != GIT_COMMON` **and `BRANCH` is a named feature branch** (not main or the default branch, not detached) → already isolated, start working.
- Otherwise (you are in the main checkout, or in a worktree that is still on main) → create a branch and a worktree first:
  ```bash
  PRIMARY_ROOT=$(cd "$(dirname "$(git rev-parse --git-common-dir)")" && pwd -P)
  git worktree add -b <iter-or-feature> "$PRIMARY_ROOT/.work/worktrees/<iter>" <base>
  cd "$PRIMARY_ROOT/.work/worktrees/<iter>"
  ```

## The flow at a glance

| Stage | What to do | Hard line |
|---|---|---|
| Start | Step 0 check → create a worktree and branch if not isolated | No development on main or in the main checkout |
| Develop | Edit and commit in the worktree | — |
| Before the merge | If you are behind the target branch, update first (prevents stale reverts) | See the next section |
| Integrate | Go through an MR; do not push straight to main | When the default branch is protected, use an MR |
| Clean up | Remove the worktree, the local branch and the remote branch at once | Delete only after you confirm the integration |

The table lists the stages. The chart below joins the **three decision gates** that run through them (isolated / updated before the merge / integrated before cleanup):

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

After a long-lived branch leaves an old baseline, the target branch usually moves on. So **if you are behind, update to the target branch first, then merge**.

Why not merge directly: when a branch has **rewritten, regenerated or reformatted whole files** from an old snapshot (a formatter, regenerated code, a changed lockfile, a broad find/replace), the merge uses the branch's old content and **silently overwrites the part the target has just fixed**. **A squash is the most dangerous**: it becomes one commit, and the history shows nothing afterwards.

> The exact limit: being behind does not always cause a revert, and neither do changes on both sides. The trap springs **only when the branch puts an old version back over the same part that the target has already fixed**. Do not read too much into either side.

Order before the merge: `git fetch` → pin the target SHA → check whether you are behind → a private branch can rebase; a pushed branch with an MR uses merge or the platform's "update branch" (do not rebase and force-push by reflex) → after the merge, **read the full diff of the colliding files** (`--stat` does not show a revert inside a file). The complete commands are in the section on updating before merging into the target branch, in worktree-isolation's [landing checks before a push, an MR or a merge](../skills/worktree-isolation/references/pre-merge-landing-checks.md).

## Cleanup: as soon as it is integrated (local + remote)

**What counts as "integrated"** (**between development branches**, either one is enough): the MR is merged; or the branch tip is an ancestor of the target branch (`git merge-base --is-ancestor <branch> <target>` exits 0). A squash merge leaves no ancestor to test → treat it as "not confirmed" and keep it to be safe. `main` or the default branch is stricter: only a platform MR/PR merge completed at the current head SHA counts (see the integration criteria in [merging and teardown](../skills/worktree-isolation/references/merge-and-teardown.md)).

**Look at the ignored outputs before you delete the directory.** `git worktree remove` without `--force` refuses a dirty tree and untracked files, but **gitignored files do not count as "dirty": they are deleted with the directory, git does not stop you**, and they cannot be recovered:

```bash
git -C <worktree path> status --ignored -s   # must exit 0; if the command fails, treat it as "not scanned" and do not go on as if the output were empty
```

What decides is **the cost of recreating a file**, not whether it is ignored:

- **Cheap to recreate: drop it**, without asking: `.venv`, `node_modules`, build and test outputs, caches, logs.
- **Costly to recreate: rsync it to the main checkout first**: intermediate data that took a long run to get, collected results, training outputs.
- If you are not sure, treat it as costly.

```bash
# Run in the main checkout, not inside the worktree you are removing
git worktree remove <path>      # without --force: a dirty or locked tree is refused → find out why first
git branch -d <branch>          # -d, not -D: refusing an unmerged branch is the safety net
git worktree prune
git worktree list && git branch # check that both are gone
```

**Whether to delete a branch depends on whether it is still used after the merge, not on its name.**

- On the remote, clean up only temporary source branches that this delivery created and nobody uses after the merge. The same condition applies to a `release/*` branch that has been released.
- Keep a branch that stays in use, and do not set remove-source-branch for it when you create the MR: for example `dev` when `dev` is merged into `main`, or a release branch that still needs a tag or a patch.
- If you are not sure, keep it and say why.

The remote branch: on the MR path, once **the user has explicitly ordered the merge** (under the merge protocol in [merging and teardown](../skills/worktree-isolation/references/merge-and-teardown.md)), the platform's remove-source-branch deletes it along with the merge. Item 3 of that protocol has the recommended guarded command, which `--remove-source-branch` goes with; this page gives no bare merge command to copy. Wanting to clean up is not an authorization to merge, and a branch that stays in use never gets remove-source-branch. On the local merge path, a branch that was pushed uses `git push origin --delete <branch>`.

**Safety limits**: delete only after you confirm the integration. Use `remove` (without `--force`) and `branch -d` (not `-D`); a refusal is exactly what protects undelivered work. Never delete the main checkout or the default branch blindly. To clear a backlog in bulk, use `skills/worktree-isolation/scripts/worktree-sweep.sh` (a dry run by default; it acts only with `--apply`).

## Further reading

- [worktree-isolation skill](../skills/worktree-isolation/SKILL.md) (the check before you start, and the entry for each moment)
- [Landing checks before a push, an MR or a merge](../skills/worktree-isolation/references/pre-merge-landing-checks.md) (with the full command order for updating before a merge)
- [Merging and teardown](../skills/worktree-isolation/references/merge-and-teardown.md) (merge protocol, integration criteria, cleanup order)
- [Architecture overview](ARCHITECTURE.md)
- An interactive merge menu: if `superpowers:finishing-a-development-branch` is installed, it can handle this. It does not scan gitignored outputs before it deletes a worktree, so scan first as described above
