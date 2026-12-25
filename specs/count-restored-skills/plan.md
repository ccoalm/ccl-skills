# Count skills that the host puts back after a compaction

## Problem

When a session gets too long, Claude Code replaces the conversation with a summary. Our check before the first source edit then starts again and stops the agent once if the skill for that file is not in its context. It also stops agents that have the skill in front of them, because Claude Code puts loaded skills back after the summary by itself.

Counted in the main sessions of one machine, from late November to 24 December:

- **First edit:** 482 stops after a compaction. In 363 of them, a coding skill had been put back in full.
- **First helper agent:** 26 stops after a compaction. In 18 of them, the skill the check asks for had been put back in full.

Each needless stop costs a turn. There are many more since 22 December, because sessions with the current model compact far more often: 225 needless stops on 24 December alone.

The first version of this page had higher numbers for the first two. Why they were wrong is in the [record of the checks](evidence/validation.md#how-often-it-happened).

## Cause

The check knows two signs that a skill is in the context: a call of the Skill tool, and a complete read of the skill file. Claude Code uses neither to put skills back. It writes one record of type `attachment` / `invoked_skills` with the name and the text of each skill, and the check ignores that record. The record comes after the point in the file that the hook saves at a compaction. That holds in all 401 sessions in which the two can be compared.

[Claude Code describes this](https://code.claude.com/docs/en/skills): after a compaction it puts back the most recent skills, keeps only the start of a long one, and leaves out older ones when all of them together are too long. A text that it cut ends with a line `[... skill content truncated for compaction; ...]`.

## Rule

An agent is not stopped for a skill whose full text is in its current context, however the text got there. A check must not say that a session did not load a skill when the host's record shows that it did.

## Every place on the path of that rule

| Place | Before | Change |
| --- | --- | --- |
| First edit with an edit tool, or with a shell command | Stops the agent although the skill was put back | Counts skills that were put back in full |
| First helper agent | Asks for `multi-agent-delegation` although it was put back | Same |
| Reminder at the end of a turn that documents were edited without `tighten-doc` | In sessions over 16 MiB it looks only at the time since the last compaction. 26 of the 27 reminders there were wrong | Counts skills that were put back, cut or not: the question is whether the session loaded the skill |
| Notice that the session is too large to check for `skill-extraction-workflow` | Shown 12 times although the skill had been put back | Same |
| Reminders about the next step, about the parts of a hand-back and about an unanswered message, in sessions over 16 MiB | Without evidence of delivery work since the last compaction, they say that they could not check, or they say nothing. Both are true | None. Counting there would correct nothing. In 826 real ends of a turn it would add 11 reminders about the next step and 2 about a hand-back |
| Checks that read the whole session | The original call is in the record, so a compaction hides nothing | None |
| Edits by a helper agent | The host names only the main session's record, so skills that the helper loaded itself are not seen | None, see below |
| Codex, OpenCode, Antigravity | They write no such record | None |

**Helper agents keep today's behavior.** Skills put back in the main session are not in the helper's context, so they do not count for it. The check has another fault there: it also stops helpers that have the skill in their own context. The repair needs the helper's own record and is a change of its own: [count the skills that a helper agent has itself](../count-helper-skills/plan.md).

## Design

- `host_input_records.py` recognizes the record, as it does for the host's other records. It returns the name of each skill in lower case and whether the text is whole. A skill without a text does not count. The name is the one that a Skill call has: `ccl-skills:<name>`, or `<name>` for a skill that was installed on its own. Each check then treats it like the name of a called skill. The checks differ there, and that stays: the one before the first helper agent takes only the name with the prefix, and the reminder about documents takes any prefix.
- `summarize` returns them in a field of their own, `restored_skills`, and only when it looks at the current context. The existing lists keep their meaning, so no other reader changes.
- `skill-loading.py` adds the whole ones to the loaded skills, unless a helper agent makes the call.
- The two end-of-turn checks accept any skill in the field.

Rejected:

- **Put them in the existing list of loaded skills.** Shorter, but it adds the 13 reminders above.
- **Compare the text with the installed file.** The host already says when it cuts a text. A comparison would also fail after every plugin update, although the agent has a complete skill.
- **Stop checking after a compaction.** The host leaves out or cuts skills, and those are the cases the check is for.
- **Show the stop as a note.** The check stops only once per context so that the agent loads the skill before it edits. That stays right when the skill is missing.

**Known limit:** if Claude Code changes the wording of the line that marks a cut, a cut text counts as whole and the agent is not told to load it again. If it changes the record, or writes it before the hook saves its position, the needless stops come back. Neither blocks work.

A second limit is older and stays: a single record over 1 MiB after the compaction, such as a large image, makes the context unreadable for the check. It then stops the agent even after a normal load.

## When the first edit is stopped

| Since the last compaction, the context holds | First edit of a file |
| --- | --- |
| The file's skill, loaded with the Skill tool | Passes, as before |
| The file's skill, put back in full | Passes (new) |
| The file's skill, put back but cut | Stopped once |
| Only skills for other files, or none | Stopped once; the message names the missing skill |
| The file's skill, put back only before a later compaction | Stopped once |
| A record that cannot be read | As before |

A file of this repository's skills or hooks still needs `skill-extraction-workflow` as well.

## Test cases, written before the change

| Case | On main |
| --- | --- |
| Edit passes when the file's skill was put back in full, with and without the position that the hook saves at a compaction; the one stop is not used up | Fails |
| Shell write passes when a skill was put back in full | Fails |
| Helper agent starts when `multi-agent-delegation` was put back in full | Fails |
| File of this repository: passes with both skills put back, stopped with only the language skill | Fails |
| No document reminder in a large session when `tighten-doc` was put back, whole or cut; reminder when it was not | Fails |
| No size notice when `skill-extraction-workflow` was put back, whole or cut | Fails |
| Cut text: edit, shell write and helper agent are stopped | Passes, must stay |
| Skill for another language: stopped, and the message names the missing one | Passes, must stay |
| Skill put back before a later compaction: stopped | Passes, must stay |
| Edit by a helper agent: stopped, although the main session has the skill back | Passes, must stay |
| Malformed record, record quoted in a message or a tool result, record of a helper agent: stopped, no error | Passes, must stay |
| Reminders about the next step in a large session are the same with and without skills put back | Passes, must stay |

Every case that passes on main needs a change to the new code that makes it fail.

The cases use made-up records. Real records are covered by replaying the real stops with the old and the new code.

## Quality checks

- **Business rule:** the table above. The host's record is the only source; nothing new is stored.
- **User experience:** fewer stops for agents. No message changes. An edit that now passes brings the two short notes that every passing first edit brings: which references to read if they are missing, and the question which step nobody has seen working.
- **Performance:** the record is already read and parsed. The new code looks at the end of each text once.
- **Observability:** not affected; the checks write no logs.
- **Security:** no secret and no permission is involved. The session record is a local file that the host writes and that the check already trusts.

## Class and checks

This changes a check that all users share (`gate implementation`, risk tag `shared-gate`). It needs an independent review, a challenge and the repository's checks before the push. No check gets stricter, and no authorization, merge or completion rule changes. It ships with the next minor release; the release itself is not part of this change.

| Evidence | When |
| --- | --- |
| Test cases, changes that must break them, replay of real stops | Locally, before the review |
| Checks chosen by `make test-affected`, review evidence, Git text | Locally, before the push |
| Full suite | CI |
| Needless stops in real sessions | After users have the release |
