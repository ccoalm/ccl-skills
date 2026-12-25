# Checks of the fix for needless stops after a compaction

The problem, the rule and the design are in the [plan](../plan.md).

## How often it happened

Counted in the main sessions of one machine, from late November to the end of 24 December 2026 (UTC), each stop once:

| The check stopped | In all | After a compaction, with the skill back in full | After a compaction, without it | Before any compaction |
| --- | --- | --- | --- | --- |
| A first edit or shell write | 1,967 | 363 | 119 | 1,485 |
| A first helper agent | 137 | 18 | 8 | 111 |

For the first row, "the skill" means any of our skills for writing code.

- **Compactions:** 1,332. After 1,311 of them, Claude Code recorded skills that it had put back.
- **Texts put back:** 8,004 whole and 552 cut.
- **In sessions over 16 MiB:** 26 of 27 reminders about edited documents were wrong, and so were 12 of 183 notices about the session size.

**Corrected after the merge.** The first version of this page had higher numbers: 521 and 39 needless stops instead of 363 and 18, and 565 stops in the replay below instead of 465. Claude Code also keeps copies of its requests in the session file, in records of the type `api-request-blob`. The count had taken a stop in such a copy for another stop. The checks themselves never read these records, so their code is not affected.

## Cases that fail without the fix

The new and changed tests, run with the three changed hook files as they are on `main`:

| Tests | On `main` | With the fix |
| --- | --- | --- |
| `hooks/test_skill_loading.py`, 11 tests | 7 fail, 4 pass | All pass |
| `hooks/test_host_input.py`, 2 tests | 1 fails, 1 passes | All pass |
| `hooks/test_proposed_next.py`, 1 test | Fails | Passes |

The tests that pass on `main` protect what must stay: the agent is still stopped when the text was cut, belongs to another language, came back before a later compaction, or is only quoted somewhere.

## The real stops, repeated

The replay takes each real stop after a compaction and gives the same records to the old and the new code. It found 508. With today's old code, 43 of them no longer happen, for example because the folder is gone. The other 465:

| What the agent did, and what was back in its context | Stops | Pass now | Still stopped |
| --- | --- | --- | --- |
| Shell write, one of our skills | 354 | 354 | 0 |
| Shell write to a shared file of this repository, the skill for it | 21 | 21 | 0 |
| Edit, the skill for the file | 26 | 26 | 0 |
| Edit of a script file, another skill that the check accepts for scripts | 5 | 5 | 0 |
| Edit, not the skill for the file | 32 | 0 | 32 |
| Edit of a file for which we have no skill | 1 | 0 | 1 |
| First helper agent, the delegation skill | 18 | 17 | 1 |
| First helper agent, not the delegation skill | 8 | 0 | 8 |

In the session with a helper agent that is still stopped, an image of more than 1 MiB follows the compaction. The check cannot read such a context. The plan names this older limit.

Each of the 406 edits and shell writes that pass brings the question which step nobody has seen working, as every first edit that passes does.

## No new stop

400 real calls after a compaction that went through at the time, picked at random from the newest sessions: 393 pass with both versions. 7 are stopped by the old code and pass with the new one. The other way round there is none.

## The end of a turn

All 2,865 ends of a turn in the 155 sessions over 16 MiB, with both versions. The replay treats each one as the first of its session, so a notice that a person sees once can count several times.

| Answer | Old code | New code |
| --- | --- | --- |
| Reminder about documents, although the writing skill had been put back | 35 | 0 |
| Notice that a due reminder was skipped, when the only one due was that wrong reminder | 5 | 0 |
| Reminder about documents, and the skill had not been put back | 2 | 2 |
| Notice about the session size, although the workflow skill had been put back | 84 | 0 |
| Notice about the session size, and the skill had not been put back | 2,778 | 2,778 |

Apart from the first two rows, all answers of the check for reminders are the same, character by character. That includes the reminders about the next step.

## In real sessions

Two sessions with Claude Code 2.1.354, one with the plugin from `main` and one with this version. Each loaded the Python skill, answered a question, was compacted and was then asked to write a Python file.

| Plugin | Skill after the compaction | First edit |
| --- | --- | --- |
| `main` | Put back in full by Claude Code | Stopped |
| This version | Put back in full by Claude Code | File written |

When every step ran in a process of its own, Claude Code put nothing back, and both versions stopped the edit.

## Each rule is needed

Each of these changes to the new code, made one at a time in a copy, makes at least one test fail. Without a change, all pass.

**Which record counts:**

- a cut text counts as whole
- the line that marks a cut is found anywhere in the text, or not found when a line end follows it
- a text without content, or a value that is not a text, counts
- a record of another type, a record of a helper agent, or an attachment of another type counts
- one of the checks for a malformed record is missing: the list, the entry or the name
- names are compared as written, need the prefix, or lose it

**Who may use it:**

- the first edit accepts a cut text, ignores skills that were put back, counts them for a helper agent, or counts them when the context cannot be read
- the skills that were put back join the loaded ones everywhere
- the reminders about the next step count them
- the reminder about documents ignores them
- the size notice ignores them, or any skill silences it

**The check crashes:**

- at its start or at its end; then each of the 14 tests fails
- in the new code
- right after it has used up its one stop or its one note
- when a first helper agent may start
- while it decides about the notice on the session size

## Time

For the five largest real records, about 600 KB each, the check needs 6.0 to 6.3 ms with the old code and 6.4 to 6.8 ms with the new one. The worst made-up texts take 17 ms at most.

## The repository's checks

`CCL_SKILL_BASE_REF=origin/main make test-affected` on `58527e3b`: the static checks and all 15 test suites that it picks for this change pass. CI runs the full set.

## Reviews

An independent reviewer (Gemini) made all passes. They also covered the two additions to `hooks/AGENTS.md`.

The code was drafted before the plan had its review. The plan was then committed alone and reviewed, and its findings were worked in before the code was committed.

| Pass | Commit | Compared with | Findings | Result |
| --- | --- | --- | --- | --- |
| Plan | `6197688d` | `6a312a60` | 4 | [plan-review.json](plan-review.json) |
| Review of the change | `eab0114c` | `6a312a60` | 0 | [review.json](review.json) |
| Challenge, an attempt to break the change | `eab0114c` | `6a312a60` | 4 | [challenge.json](challenge.json) |
| What changed after the challenge | `6a1385ab` | `fb296b2e` | 3 | [delta.json](delta.json) |
| Repair of the tests | `370b521c` | `6a1385ab` | 1 | [delta-2.json](delta-2.json) |
| The whole change, on top of the newest `main` | `58527e3b` | `af1e5d87` | 0 | [final.json](final.json) |

`fb296b2e` is a merge of `main` into the branch, right before the changes that followed the challenge.

What became of the findings on the plan:

1. **P1: the record may come before the position that the check saves at a compaction, and would then be missed.** It does not. In all 401 sessions in which both can be compared, the record comes after it. The plan says this now, and what happens if Claude Code changes the order.
2. **P1: the plan does not say in which form the names are compared.** Correct. The plan says it now, and a test compares both ways of loading. In real records, 7,666 names have the prefix `ccl-skills:` and 633 are names of skills from elsewhere. None of those has the name of one of our skills.
3. **P2: an empty text, or a line end after the mark, could count as whole.** The draft of the code already covered both. The plan and the tests now show it.
4. **P2: the plan leaves out two smaller reminders.** Correct. Its table now has them. They do not change.

What became of the findings of the challenge:

1. **P1: a skill from elsewhere with the same bare name counts, so names must need the prefix.** Not changed. The README shows how to install one of our skills on its own, and Claude Code then lists it without the prefix. With the proposal, an agent that uses such a copy next to the full install would still be stopped for a skill that it has. The check has the same rule for Skill calls, and the new test `test_a_name_counts_as_it_does_in_a_skill_call` shows that both ways get the same answer. A skill of another plugin does not count.
2. **P2: the reminder about documents ignores the prefix too.** Not changed, for the same reason: it compares the names of loaded skills in this way already.
3. **P2: a crash of the check could look like a pass in the tests.** Correct. The tests now look at its exit code. The next pass found a gap in this first repair.
4. **P2: two tests for large sessions accept any notice, also the one after a crash.** Correct. They now ask for the exact text. For one of them that was not enough, as the next pass found.

What became of the findings on what changed after the challenge:

1. **P1: the test for the notice about the session size cannot see a crash, because the shell wrapper then shows the same notice.** Correct. The test now runs the check itself.
2. **P1: the tests for calls that go through run the check twice. A crash right after the check has used up its one stop does not happen again in the second run.** Correct. They now run the check once, without the wrapper.
3. **P2: the plan says that every check treats names in the same way, but two do not.** Correct. The plan now names both. A test covers the check before the first helper agent. Their behavior stays, because it was the same for Skill calls before this change.

What became of the finding on the repair of the tests:

1. **P1: another test for large sessions still runs one check through the shell wrapper and cannot see a crash.** Correct. Both tests for such sessions now run the checks themselves. To close this for all 14 tests, each one was run with a check that crashes at its start and with one that crashes at its end. Every test failed both times.
