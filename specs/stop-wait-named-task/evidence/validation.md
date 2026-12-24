# Validation: waiting for a named background task

The [plan](../plan.md) describes the three changes.

## Reviews

| Round | Findings | Result |
| --- | --- | --- |
| Review (`review.json`) | 5 | All were real and are fixed |
| Challenge, a second check that tries to break the change (`challenge.json`) | 3 | All were real and are fixed |
| Delta review of the fixes (`delta.json`) | 3 | All were real and are fixed: two checks for questions, which the fixes had removed, are back, and other ways to write a merge after the cleanup script are recognized |

The fixes made after the delta review were not sent to another outside review. Each of the three got a test that failed first and passes now.

## Tests

- Each of the three changes and each review finding has a test that failed first and passes now, in `hooks/test_proposed_next.py` and `hooks/test_skill_loading.py`.
- A real session record, in which one command updates the main checkout and then schedules cleanup, was replayed. The schedule was not recognized before the fix and is recognized now.
- The group of tests that used to fail passes with an empty `.git` directory left in `/tmp`.

## Accepted costs

- **One extra reminder.** While waiting, a reply that also names a next step or contains a question mark gets one more reminder. The reminder explains how to avoid it.
- **A service that never ends.** If the reply names a permanent service as the task it waits for, the check cannot tell. Only the rule for agents prevents it.
- **A host that does not wake the session.** Then there is no next stop, so its check never happens. The only safeguard is that a stop is allowed only while the host reports the task as running.
