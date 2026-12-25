# Checks of the fix for needless stops of helper agents and page reads

The problem, the rule and the design are in the [plan](../plan.md).

## How often it happened

Counted on one machine, from late November to the end of 24 December 2026 (UTC), each stop once. Left out are the copies of requests that Claude Code keeps in the session file, and the sessions in which this change was tested.

**Stops inside helper agents:** 49, in 37 helpers.

| What the helper had in its own context | Edit | Shell write to a shared file | All |
| --- | --- | --- | --- |
| The skill, loaded by the helper | 20 | 7 | 27 |
| The skill, put back by Claude Code after a compaction | 4 | 3 | 7 |
| Not what the check asks for | | | 15 |

**Page reads through `web-fetch`:** 46 starts in 20 sessions, 21 of them stopped. In everyday work it was 17 of 25, in test runs of skills 4 of 21. After the stop:

- 3 agents simply started it again.
- 7 loaded the skill `multi-agent-delegation` first, only to open a page.
- 11 did not use `web-fetch` again. 9 of them fetched the same address with another tool.

The 25 helpers of this kind made 120 calls, all with WebFetch.

## Cases that fail without the change

The 13 new tests in `hooks/test_skill_loading.py`, run with the hook files of `main`: 7 fail and 6 pass. With the change, all pass. The 6 that pass on `main` protect what must stay.

The cases were written before the code. One came with it: an id that is too long for a file name. The review of the change added three that failed before the fix: such an id in Chinese characters, a folder with the name of a record next to the real one, and a shell write while the main session's record cannot be used. The challenge added two for rules that no test covered.

## The real calls, repeated

**Edits, shell writes and helper starts inside helpers.** The replay takes the 854 real calls of this kind, in order, and gives the same records to both versions. They come from 45 of 675 helpers; the others made no such call. Helpers in test sessions are left out.

| | Stops | In helpers |
| --- | --- | --- |
| Code of `main` | 28 | 18 |
| With the change | 23 | 17 |

6 stops are gone. In each, the helper had the skill. One stop is new: a helper with only the Go skill edits a Python file. Before, its one stop had been used up two calls earlier, on a Go file for which it had the skill.

Of the 23 that are left, 19 hit a helper without the skill. In 4, the helper has the skill, but an image of more than 1 MiB makes its record unreadable for the check. The plan names this older limit.

**Starts of helpers.** All 639 starts on the machine up to the end of 24 December, each given to both versions in a context without any skill. The code of `main` stops all of them. With the change, the 46 starts of `web-fetch` pass, and the other 593 are still stopped.

## In real sessions

With Claude Code 2.1.354, each time once with the plugin from `main` and once with this version:

| What the agent did | `main` | This version |
| --- | --- | --- |
| A helper loaded the Python skill and then wrote a Python file | First try refused | File written at the first try |
| The main agent read a public page through `web-fetch` | First try refused | Page read at the first try |

In the session with this version, the start of the general helper was still stopped once, as it should be: the main agent had not loaded the skill for it.

Claude Code runs the hooks for a compaction inside helpers too. The check had stored one for 147 of the 148 helpers whose records show a compaction.

## Each rule is needed

Each of these changes to the new code, made one at a time in a copy, makes at least one test in `hooks/test_skill_loading.py` fail. Without a change, all pass.

**Whose record is read:**

- the helper's own record is never read, or always, even if the main session has the skill
- the id is not checked, or an error on the way to the file is not caught
- one of the two places is left out, the first of two files is taken, only the first workflow folder is searched, or a folder counts as a file
- it is not checked whether the event names the main session's record
- the marks in the helper's own record hide its compactions, or what it loaded
- the marks do not matter in the main session's record

**What counts:**

- the skills of both contexts are added together
- what was put back in the main session counts for a helper, or what it loaded does not
- a text that was cut counts, or no text that was put back counts
- a record that cannot be read in full counts as empty
- every helper with a readable record passes

**What the call needs:**

- any skill is enough for a shared file, or for the start of a helper
- no skill is enough for the start of a helper
- a shell write is stopped when the main session's record cannot be read
- the question about the unseen step is left out when only the helper's record can be read, or comes without a loaded skill
- the one stop is used up although the helper has the skills

**Page reads:**

- names that only contain `web-fetch` pass, too
- `web-fetch` is stopped as before
- the form of the arguments is not checked

## Time

One check for an edit inside a helper, with real records, median of 9 runs on a busy machine:

| Record of the helper | Code of `main` | With the change |
| --- | --- | --- |
| 1.9 MiB, the median | 390 ms | 379 ms |
| 10.5 MiB, larger than 95 % | 384 ms | 452 ms |
| 352 MiB, the largest | 403 ms | 500 ms |

The hook may take 10 seconds. If the main session has the skill, the second record is not read at all.

## The repository's checks

`CCL_SKILL_BASE_REF=origin/main make test-affected` on `e23794bd`: the static checks and all 15 test suites that it picks for this change pass. CI runs the full set.

## Reviews

An independent reviewer (Gemini) made every pass.

| Pass | Commit | Compared with | Findings | Result |
| --- | --- | --- | --- | --- |
| Plan | `db69dfbd` | `89fad5a3` | 6 | [plan-review.json](plan-review.json) |
| Review of the change | `90f86790` | `d60a0633` | 5 | [review.json](review.json) |
| Challenge, an attempt to break the change | `8edeeedb` | `d60a0633` | 2 | [challenge.json](challenge.json) |
| What changed after the challenge | `c1b201cc` | `8edeeedb` | 1 | [delta-1.json](delta-1.json) |

What became of the findings on the plan:

1. **P1: the mark on every entry of a helper's record also hides its compactions from the reader.** Correct. The plan spoke only of the other entries. It now names the compactions, and in the tests every entry has the mark.
2. **P1: with the skills of both contexts added together, a helper passes when each context has only half of what the edit needs.** Correct. Each context is now judged alone, and a test covers a shared file and an edit in two languages.
3. **P1: the plan ignores hosts that name the helper's own record in the event.** Partly correct. The statement that a helper passes when only the main session has the skill is true for Claude Code, not for OpenCode; the plan says so now. OpenCode names the record, and its entries have no such mark, so nothing changes there. Claude Code does not name it in this event, as the live session and its documentation show. If it does so one day, the check still finds the record in the folder, and a test covers that for a helper without a compaction.
4. **P2: if one of the two records cannot be read, that must not decide about the other.** Correct, and the code never did that. The plan now says what happens, and the tests include shell writes.
5. **P2: after a compaction of the helper, the one stop would not come back.** Not the case. Claude Code runs the hooks for a compaction inside helpers, see above, and the check then allows one more stop. A test covers it.
6. **P2: two files with the same id would be ambiguous.** None of the 713 records shares its id with another one of its session. Still, if there is more than one, the check now reads neither.

What became of the findings of the review:

1. **P1: an error during the search for the helper's record, such as a name that is too long or a locked folder, lets the call through.** Correct, reproduced with three of the four cases named. The fourth, a path with a zero byte, gave no error. The check now catches such errors and judges the helper by the main session's record. The limit on the length of the id is no longer needed and is gone. Letters of other alphabets stay allowed: they cannot lead to another folder.
2. **P2: the question about the step that nobody has seen working is left out of a helper's shell write when only the helper's own record can be used.** Correct. It now comes whenever a loaded skill lets the write through.
3. **P2: after a compaction of the helper, a shell write to an ordinary file is not stopped, although the plan says so.** Correct, and as on `main`. The plan was wrong and is corrected. The code stays, because this change is not meant to add stops. A test covers it.
4. **P2: no test notices when a folder counts as a file.** Correct. The break that had been tried was a different one. A test now covers it.
5. **P3: the hint about further skills for a file is left out when only the helper's own record can be used.** True, and as on `main`. Not changed: the hint is only advice. The plan names it as a limit.

What became of the findings of the challenge:

1. **P2: if the event names the helper's own record and that record marks its entries, the marks hide a compaction from the first reading.** Not changed. No host does this today: Claude Code does not name the record in this event, seen again in a live session with the final code, and OpenCode's entries have no such mark. The statement on this page about that case was too broad and is now limited to helpers without a compaction.
2. **P3: two safeguards can be removed without a test noticing: the one for two workflow folders with the same record, and the one for an event without the main session's record.** Correct. Both have a test now, and removing either makes it fail.

What became of the finding on what changed after the challenge:

1. **P3: the test for an event without the main session's record does not tell a missing path from an empty one or from a number.** Not changed. No known host sends an empty path or a number there. The test shows that the safeguard as a whole is needed.
