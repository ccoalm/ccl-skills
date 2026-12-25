# Count the skills that a helper agent has itself, and let agents open web pages

## Problem

Our check stops an agent once before its first source edit if the skill for that file is not in its context. A second check does the same before the agent hands work to a helper agent for the first time. Both still stop agents that need no stop:

- **A helper agent that has the skill.** Up to 24 December, one machine had 49 stops inside helper agents. In 34 of them, the helper had in its own context what the check asks for: 27 times it had loaded the skill itself, and 7 times Claude Code had put it back after a compaction.
- **An agent that wants to read a web page.** Claude Code reads pages through a small helper agent of its own, `web-fetch`. Our check takes that for work that is handed over and asks for the skill `multi-agent-delegation`. It stopped 21 of 46 such starts. In 7 cases the agent then loaded that skill only to open a page. In 11 it did not use this way of reading pages again, and in 9 of these 11 it fetched the same address with another tool.

The numbers count each stop once. They leave out the copies of requests that Claude Code keeps in the session file, and the sessions in which this change was tested.

## Cause

**Helper agents.** Every helper has a context of its own. Claude Code tells the hook who calls (`agent_id`), but the path in the event is that of the main session's record. The check looks for the helper's skills there and cannot find them. The helper's own record lies next to the main one:

- `<session>/subagents/agent-<id>.jsonl`
- `<session>/subagents/workflows/<run>/agent-<id>.jsonl`, for helpers of a workflow

[Claude Code describes](https://code.claude.com/docs/en/sub-agents) the separate context and the file name. All 713 helper records on the machine have one of these two places. A live session showed the rest: the helper loaded the Python skill, its own record already held that load and the edit that followed, and the check still stopped the edit.

**Web pages.** The check looks only at the name of the tool, `Agent`. [The documentation](https://code.claude.com/docs/en/tools-reference#web-fetch-subagent) says that `web-fetch` calls the tool WebFetch, reads the page and sends back the answer. The 25 helpers of this kind on the machine used nothing but WebFetch.

## Rule

A helper agent is not stopped for a skill whose full text is in its own context. Reading a web page is not handing over work.

## Design

**Helper agents.** The check first looks at the record that it reads today. If a skill is missing there and a helper calls, it reads the helper's own record and decides again, with what the helper has.

- `skill-loading.py` finds the file from the path of the main record and the `agent_id`. The id may hold only letters, digits, `_` and `-`, so it cannot lead to another folder. If there is no such file, more than one, or an error on the way to it, everything stays as it is.
- **Each context is judged alone.** A shared file of this repository needs two skills, and an edit can touch files in two languages. If the main session has one of the two skills and the helper the other, neither has what the edit needs, and the helper is stopped as today.
- In a helper's own record, Claude Code marks every entry with `isSidechain`, the mark of a compaction included. The reader skips such entries, because in a main record they belong to someone else. It gets a parameter that says whose record it reads.
- A skill counts there by the same rules as in the main session: loaded after the last compaction, or put back in full. If the record cannot be read in full, it proves nothing, and everything stays as it is.
- If the helper is stopped, the message names what the helper lacks, not what the main session lacks.

**Web pages.** The check before the first helper agent ignores a start with `subagent_type` `web-fetch`. The start does not use up the one stop either.

Rejected:

- **Judge a helper only by its own record.** This is stricter: today a helper also passes when only the main session has the skill. In a replay of all real calls it adds 5 stops of helpers that lack the skill and one that is wrong because of a large image. Forks would need a rule of their own, because they start with the main session's context. The aim here is to remove wrong stops, not to add new ones.
- **Add the skills of both records together.** Shorter, but then a helper passes when each context has only half of what the edit needs.
- **Do not check helper agents at all.** In 15 of the 49 stops, the skill was missing.
- **Leave out all helpers that only read, such as `Explore`.** They do take over work, and how to brief them is what the skill is about.

**Known limits**

- Claude Code writes the records with a short delay. If a helper edits before its own compaction is in the file, a skill from before the compaction counts once more. After the 282 compactions of helpers in the records, the next tool call came 2.5 seconds later at the earliest.
- A single record over 1 MiB, such as a large image, still makes a context unreadable for the check. That is older, also concerns the checks at the end of a turn, and is not changed here.
- Two other ways into a context are still not seen: a skill that a person starts by typing its command, and one that the definition of a custom helper loads in advance. The records have one typed command and no such helper, and no stop because of them.
- A fork starts with the main session's context. If it needs two skills, has one from there and loads the other itself, it is still stopped once.
- If only the helper's own record can be used, an edit that passes does not name further skills for the file. That is as before; the hint is only advice.
- A person can define a helper with the name `web-fetch` and give it more tools. Its start is then not stopped either.
- If Claude Code changes the place of the files, the needless stops come back. Nothing else breaks.

## When a helper's first edit is stopped

This is for Claude Code. OpenCode names the helper's own record in the event, so a helper there has always been judged by that one. Nothing changes there.

| Skill for the file | First edit |
| --- | --- |
| Loaded by the helper | Passes (new) |
| Put back in full in the helper after a compaction | Passes (new) |
| Loaded by the helper only before its last compaction, or put back but cut | Stopped once |
| Loaded by another helper | Stopped once |
| Loaded by the main session | Passes, as before |
| Put back in the main session only | Stopped once, as before |
| Two skills needed, one loaded by the helper, the other by the main session | Stopped once, as before |
| Nowhere | Stopped once; the message names the missing skill |

The same holds for a helper that starts a helper of its own.

For shell writes it holds with two differences, both as before. Unless the write goes to a shared file of this repository, any of our skills is enough. And the write is never stopped while the check cannot tell what is in the main session's context. For a helper, that is so when the main session's record cannot be read in full, and after a compaction of the helper itself: the check then looks for a compaction in the main session's record, and there is none.

"Once" means once in a context, as before: after a compaction, the check may stop the helper one more time. Claude Code runs the hooks for a compaction inside helpers too. The check had stored one for 147 of the 148 helpers whose records show a compaction.

## Test cases

They were written before the change. Every entry of a helper's record in them has the mark `isSidechain`, as in the real files.

| Case | On main |
| --- | --- |
| A helper that loaded the skill edits, writes with a shell command, and starts a helper; for both places of the file, and also if the host names the file in the event | Fails |
| The same, when the main session's record cannot be read | Fails |
| The one stop is then not used up: a file in another language still meets it, and the message names only the skill that the helper lacks | Fails |
| A helper that got the skill back in full after a compaction edits | Fails |
| A shared file of this repository: a helper with both skills passes, one with only the language skill is stopped | Fails |
| Two skills needed, one in each context: the message names what the helper lacks | Fails |
| A start of `web-fetch` passes and does not use up the stop | Fails |
| A folder has the name of the helper's record in one place, and the record itself lies in the other: the helper passes | Fails |
| The main session's record cannot be used, and the helper writes a file with a shell command: with a skill of its own, the write brings the question about the step that nobody has seen working | Fails |
| The same without a skill: the write passes without the question | Passes, must stay |
| Two skills needed, one in each context: stopped | Passes, must stay |
| Loaded only before the helper's last compaction, put back but cut, or loaded by another helper: stopped | Passes, must stay |
| Stopped once, then compacted without the skill: stopped once more | Passes, must stay |
| Loaded by the main session: the helper passes | Passes, must stay |
| Put back in the main session only: the helper is stopped | Passes, must stay |
| The main session does not pass because of what a helper loaded | Passes, must stay |
| No file for the helper, two files with its id, a file that cannot be read in full, an id with a path or a pattern in it, an id that is too long for a file name: an edit and a shell write are treated as today, with the same message and without an error | Passes, must stay |
| The event names only the helper's own record, and the skill is not there: stopped | Passes, must stay |
| Any other kind of helper, or a similar name: stopped | Passes, must stay |

Every case that passes on main needs a change to the new code that makes it fail.

## Quality checks

- **Business rule:** the table above. The host's records are the only source; nothing new is stored.
- **User experience:** fewer stops for agents. The message of a stop keeps its text. For a helper, it now names the skills that the helper lacks.
- **Performance:** one more file is read when a helper calls and the main record does not show the skill. The limits are those that hold today: 16 MiB and 20,000 entries. Measured before the push.
- **Observability:** not affected; the checks write no logs.
- **Security:** no secret and no permission is involved. The caller controls no path: the main record and the id come from the host, and the id is checked.

## Class and checks

This changes a check that all users share (`gate implementation`, risk tag `shared-gate`). It needs an independent review, a challenge and the repository's checks before the push. No check gets stricter, and no authorization, merge or completion rule changes. The release is not part of this change.

| Evidence | When |
| --- | --- |
| Test cases, changes that must break them, replay of all real calls of helpers, live sessions, time | Locally, before the review |
| Checks chosen by `make test-affected`, review evidence, Git text | Locally, before the push |
| Full suite | CI |
| Needless stops in real sessions | After users have the release |
