# Stop repeated reminders while waiting for a background task

The Stop check, a hook that reads the agent's message when it stops, blocked one session 16 times in one evening during a delivery. In 11 of them it asked the agent to continue or to check again, although most of the time the session was only waiting for a review or CI run it had started itself. Each block sent the user another report with the same content.

This change fixes that and two wrong results of related checks.

| What happened | Cause | Fix |
| --- | --- | --- |
| Repeated reminders while waiting for a background task | The Stop check looked at background tasks only if the reply said `done` | The stop is allowed if the reply's only `proposed-next:` line names the ID of a task the host reports as running, and the reply asks the user nothing. The reminder explains this form. |
| A reminder to clean up although cleanup was already scheduled | One command first updated the main checkout and then scheduled cleanup, and the `git merge` in it erased the record of the schedule | Only a merge after the cleanup script erases the record |
| Changes in a temporary directory counted as repository changes, and one test failed every time | Only the name `.git` was checked, so an empty directory left by a sandbox counted | An empty `.git` directory is not a repository, as in Git itself |

## When a stop is allowed

- **Only an ID reported by the host counts.** The check does not guess from the wording. A wrong ID, a finished task or a missing ID leads to the normal check.
- **The check is only postponed.** When the task ends, the session wakes up, and its next stop is checked.
- **An unattended session may not stop this way,** because the host ends its background tasks when it stops.
- **The normal rules still apply** if the reply contains a question, asks the user to confirm, names other work to do, or the line says `blocked:`.
- **The cleanup record is strict.** If the word `merge` appears anywhere in a command after the first mention of the cleanup script, the whole command does not count as a schedule. One reminder too many is better than one too few.

## Accepted limits

- **A service that never ends.** A permanent background service does not switch the check off, unless the reply names it as the task it waits for. The check cannot tell the two apart; only the rule for agents in `agent-context/stop-recheck.md` prevents it.
- **One extra reminder.** If the text says "I will go on with…" while waiting, the check may still send a reminder, which explains how to write the reply.

## Verification

- A test was written first for each of the three fixes. The tests failed on the old code and pass now.
- The group of tests that used to fail also passes with an empty `.git` directory left in the machine's `/tmp`.

The [validation record](evidence/validation.md) has the reviews and tests.
