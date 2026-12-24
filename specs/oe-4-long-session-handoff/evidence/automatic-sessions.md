# Judging the whole task and limiting automatic sessions

This record covers acceptance items A7 and A8 of the [plan](../plan.md), added on top of the runner at `e5129241`. The arithmetic handoff in the [earlier test](validation.md) applies only to that version. A task with nothing left but short arithmetic should now stay in its session, while a last item that is a large separate step may move. Every turn still checks the off setting, real usage, evidence, handoff size and host support.

## Decisions from the reviews

[Design review](scope-design.json):

- **A5 uses two independent deliverables**, because a short ending no longer causes a switch.
- **The number of items left was rejected as a basis** for inferring that work can be handed over. Without a valid judgment from the model the dependencies are unknown. The session then continues for this turn, automatic handoff stays on, and the runner reports why.
- **The slot stays locked** while the runner waits for the child process. A timeout ends and reaps the child, and the slot is freed when the runner exits. An unknown result is left for a person to check.

[Implementation review](scope-review.json):

- **Explicit unlock**, so that an inherited copy of the lock cannot hold a slot.
- **A slot is returned** if the first process of the new session cannot be created.
- **Separate messages** for a reached limit and for a setting or file that cannot be read or written.
- **A label without a result stays unconfirmed.** The model's answer starts with a label for the work that is left: `ready`, `dependent`, `finish` (only a short ending) or `unknown`. Without this rule an empty result could become the basis for the next item.
- **After the limit is lowered,** running work continues in its current sessions, and no new session starts until usage is back within the limit. The documentation and a test cover this.

## Synthetic comparison

- **Before the change,** three of four new tests failed and one ended in an error. Later the first resource test caught the deletion of an unrelated file with the same name prefix; numbered lock files are now reused and other files are left alone. The first real host answered with the label in capitals, which was misread. Case is now ignored in that line; the item number in it is still checked. Three more tests failed before the review fixes.
- **Limit of 1, two worktrees sharing one state directory.** The first task switched automatically and took the slot. The second could still be started by hand, and its next item stayed in the original session. With the limit raised to 2, a new task could switch, and its two switches in a row used only one slot. A freed slot can be used again.
- **Limit of 16.** Local file locks held 16 slots at once, and the 17th was refused. After the limit was lowered to 1, the running tasks kept their locks. This test used file locks only and did not start 16 real model sessions.
- **Real Claude Code 2.1.322 (external)** with a separate user directory and temporary worktree. Two copies of a synthetic plan asked for a library quiet notice and a four-week reading activity. `python3 -I "$runner" run on.md --threshold 0.1` recorded `start` and `handoff`, and the second session finished the activity. After `task-off off.md`, the other copy recorded `start` and `continue`. A separate short task (add, then multiply) answered `finish` in the first turn, and the second item stayed in the session.

The comparison looks at decisions and the path taken. It does not show that the dependencies of every task are recognized correctly. The model's answer can only prevent a switch; it writes no setting and grants no permission. The limit covers only runners that share one private state directory and respect local file locks. Only a local file system in user space was tested, and nothing is promised across machines.

## After the fixes

The [challenge](scope-challenge.json), an independent check that tries to break the change, covered the implementation tree of `b59f2613` and found nothing new. `python3 hooks/test_long_session.py` passed 33 tests. In a temporary copy, the tests caught all 15 single changes to the code, including an outdated judgment, dependency limits, the edges of the limit and lock contention across worktrees. The three real terminal comparisons were run again on this version with the same results.
