# Checks before a push, an MR/PR or a merge

Read this page **before** you push, create or update an MR/PR, or merge. The entry page (`SKILL.md`, "Push, merge and cleanup") lists the obligations of both sections. "The cleanup section" here means the one in `merge-and-teardown.md` in this directory.

## Before landing: make sure it contains every intended change

**What you land** (the remote branch of a push, the remote head of an MR/PR, the tip being merged) must contain **every change meant for this delivery**. Two things get left out without any warning, especially when the branch is checked out in **a separate worktree** and not in the current checkout:

- **Uncommitted changes in the worktree.** A push or merge lands the committed tip. It does not include anything uncommitted in that worktree's working tree or index.
- **An unpushed local tip.** When the local HEAD is ahead of `origin/<branch>`, the remote or MR/PR head is still the old one, and merging it leaves out changes that are committed but not pushed.

Leaving out an intended change lands an **incomplete version**. It has happened: an MR landed without the uncommitted changes in its worktree, and only the later cleanup revealed it. This is **a separate axis** from the branch being behind, covered below, where the branch is behind its **target** and an old snapshot overwrites the target's fixes. It also differs from "check that the tree is clean before cleanup", which comes **after** the integration, too late to help.

Prove that nothing is missing **before** you push, create the MR/PR or merge. The commands below are **diagnostics whose output you read, not an automatic gate**. What you have to establish is that **the ref that will actually be merged (the MR/PR head SHA, or the target of your push) is the tip you expect**. Do not trust `@{u}` alone: it is only the locally configured upstream and may not be what lands this time.

```bash
git worktree list                                                    # which worktree has the branch checked out?
# A) the branch is in a worktree (wt=its path): check both uncommitted and unpushed
git -C "$wt" status --porcelain=v1 -b                                # not empty = uncommitted changes; the -b line shows ahead/behind
git -C "$wt" rev-parse --verify @{u} >/dev/null 2>&1 || echo "no upstream: push or set-upstream before landing"  # without one the next command prints nothing
git -C "$wt" rev-list --left-right --count @{u}...HEAD 2>/dev/null    # right > 0 = local is ahead, tip not fully pushed
# B) the branch is not checked out in any worktree: nothing can be uncommitted, but still check for unpushed commits; a missing upstream fails closed
git rev-parse --verify <branch>@{u} >/dev/null 2>&1 || echo "no upstream: push or set-upstream before landing"
git rev-list --left-right --count <branch>@{u}...<branch> 2>/dev/null # right > 0 = local is ahead, not fully pushed
# The authoritative test (stronger than @{u}): compare the head of the ref that will actually be merged (MR/PR head, or the remote branch you push) with your expected tip
git fetch -q origin <landing-ref> && [ "$(git rev-parse FETCH_HEAD)" = "<SHA of your expected tip>" ] || echo "the ref to be merged is not at the expected tip: push the missing commits before merging"
```

(`status` only catches a dirty tree. It shows neither work in progress in submodules nor ignored generated files. If generated files are part of what lands, check them against the expected list or rerun the generation check.)

What to do:

- **Uncommitted and part of this delivery** → commit, then push or merge. `git add` only **the paths that clearly belong to it**, after looking at the status and diff; never sweep up someone else's work in progress or a secret with `-A`.
- **Local ahead of the upstream** → **push first**, to the ref that will actually land, so that the MR/PR head equals your expected tip. The platform's update-branch only merges the target into the branch. It does **not** include your unpushed local commits and does not replace a push.
- **Unrelated work in progress** → leave it alone. This delivery is still complete within **its own scope**.
- **Unclear whose it is** → keep it pending under product-rd's concurrent-session isolation rule. Do not commit it for its owner, and do not assume that it belongs to this delivery.

## Before merging back: update a branch that is behind, so that it cannot undo fixes on the target

While a parallel or long-lived worktree branch works from an old baseline, the target (main, for example) usually moves ahead as other iterations land. Merging the **outdated** branch directly can lose data silently. Keep in mind how git actually merges: a three-way merge, `git merge --squash` included, works from the content of the merge base, the target and the branch. Files the branch never touched keep the target's version, and changes to **different regions** of the same file merge cleanly. The merge **silently overwrites the target's fix** with old content only when the branch's diff **overwrites or reverts the very block the target just fixed**. Typically the branch **rewrote, regenerated or reformatted a whole file** from an old snapshot: it ran a formatter, regenerated code, changed a lockfile or did a large find and replace.

**A squash merge is the most dangerous**, not because it works differently, but because it compresses the whole branch into one commit, which loses the ancestry and is the hardest to audit. The regression has no commit of its own and is almost invisible in the history later. (Avoid both extremes: files the branch never touched are not reverted, and a file both sides changed is not necessarily reverted either. The risk exists only when **the branch's old version overwrites that same block**.)

Before a merge, and above all before a squash, run:

```bash
git fetch origin
TARGET=$(git rev-parse origin/<target>)            # pin the target SHA for this merge (origin may move; check everything against this)
BRANCH_OLD=$(git rev-parse <branch>)               # pin the branch tip before the update
OLD_BASE=$(git merge-base "$TARGET" "$BRANCH_OLD")  # the old fork point; compute it now, because after the update the merge base becomes TARGET and the collision set is empty
if git merge-base --is-ancestor "$TARGET" "$BRANCH_OLD"; then echo "the branch already contains this target; no update needed"
elif [ $? -eq 1 ]; then echo "the branch is behind; update it to $TARGET first"
else echo "merge-base failed (neither 0 nor 1); find out why before treating the branch as behind"; fi
```

To bring the branch up to the latest target, first follow the hard rule for shared branches in the entry page's "Push, merge and cleanup" section: a private branch may be rebased, while for a branch that is pushed or has an MR/PR, the default is to merge the target into it or to use the platform's update. Then come back here to resolve conflicts and verify the merge.

**Conflict resolution is where these regressions often happen.** Rebasing or merging only brings the collision to light; it does not fix it. In a conflict, **do not simply take the branch's old snapshot**. For generated files, lockfiles and formatted output, **regenerate from the updated target**. Do not copy the branch's version, and do not resolve everything with `-X ours/theirs`: that way you overwrite the target's fix yourself, and `--stat` will not show it afterwards.

After the merge you **must verify** the result; do not assume that it is clean. `--stat` is not enough, so check at two levels:

```bash
# Collision set: files the branch touched that the target has also changed since the old fork point OLD_BASE (the most dangerous ones). Use the OLD_BASE/BRANCH_OLD pinned before the update, not the merge base after it
comm -12 <(git diff --name-only "$OLD_BASE" "$BRANCH_OLD" | sort) <(git diff --name-only "$OLD_BASE" "$TARGET" | sort)
# AFTER = the target's tip after the merge (main once integrated)
# 1) Files: relative to the target, only the files this branch meant to change; nothing deleted or added by accident
git diff "$TARGET" <AFTER> --stat                  # after a squash, git diff HEAD~1..HEAD also works
# 2) Content (the key check; --stat cannot show a regression inside a file): what the integration changed relative to the target, and that no line the target fixed went back to its OLD_BASE value
git diff "$TARGET" <AFTER> -- <collision files>     # a fixed line back at its old value = a regression caused by the stale branch
git diff "$OLD_BASE" "$TARGET" -- <collision files> # for comparison: the fixes the target should keep (confirm these hunks are still in AFTER)
```

**The collision set also decides which tests to run after the update.** Run only the checks for the files in the collision set, the conflicts you resolved, and interfaces that this branch calls and the target changed. If the target changed dependencies, a lockfile, the toolchain or the build configuration, add the build and this branch's own tests. If the target changed only documents, the static checks are enough. Whatever the target changed, also run the lanes the contract requires for every change. A lane that the contract requires locally for every change or before every push runs only once, on the updated candidate, not both before and after the update ([testing-strategy Local Evidence Selection](../../testing-strategy/references/ci-fixtures-and-flake-control.md#local-evidence-selection)).

`--stat` shows only which files changed and by how much, not whether the target's new hunks survived. A **regression inside a file** is invisible there, so read the full diff of the collision set. An unexpected deletion, or a line the target had fixed that is back in its old form, is a regression caused by the stale branch: stop and investigate before you push. On a private branch, for example: before every fast-forward merge, run `git diff <base>..origin/main -- <files I changed>` to confirm that nothing collides, rebase, and fast-forward only when the branch is no longer behind and nothing collides. A shared branch follows the entry page's rule instead.

(This section covers updating the branch before the merge and verifying the content afterwards; the cleanup section covers cleaning up once integrated. They are **separate gates**. Passing this one does not prove that the branch is integrated in the sense of the cleanup section: that still needs ancestry or a merged MR/PR, and a squash merge still leaves no ancestry, so the branch is kept.)
