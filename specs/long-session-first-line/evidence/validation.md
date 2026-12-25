# The first line of an answer in the long-session commands

`hooks/long_session.py` and `hooks/codex_session.py` ask the model to begin each answer with a fixed line, such as `BOUNDARY 2 ready`. The last word says whether the next item may go to a new session. The prompt described this line as `BOUNDARY 2 LABEL`, and some answers contained the word `LABEL` itself.

What happened then:

- `long_session.py` could not read the line. It treated the answer as `unknown`, so it did not start a new session, and the line stayed in the saved answer.
- `codex_session.py` refuses an answer without a valid first line, and the item stays open. This was read in the code and not tried.

The prompts now list the four allowed first lines in full, each on a line of its own. What the commands accept has not changed.

## Tests

`test_prompt_shows_each_allowed_first_line_and_no_placeholder` is new in `hooks/test_long_session.py` and in `hooks/test_codex_session.py`. Both failed with the old prompts and pass now. They compare the listed lines exactly, for a new session and for one that goes on. `test_whole_task_and_dependency_veto` also covers the two wrong forms that were seen, `BOUNDARY 1 LABEL ready` and `BOUNDARY 1 LABEL` with the word on the next line: both still count as `unknown`.

## With the real model

Claude Code 2.1.354 with its default model answered both prompts, called with the options of the command. There were four plans, the first and the second item of each, three times for each prompt:

| Prompt | Answers | First line could be read |
| --- | --- | --- |
| Old | 24 | 23. The other began with `BOUNDARY 1 LABEL ready` |
| New, with the four lines in one sentence | 24 | 24 |
| New, as it is now: each line on its own | 24 | 24 |

In an earlier trial with other plans, 5 of 22 answers to the old prompt could not be read. How often it happens depends on the plan, so these numbers do not say how much rarer it is now.

The changed command also worked through a plan with three items from start to end. It saved all three answers without the first line, and read the last assessment as `finish`.

## What was not checked

The prompt of `codex_session.py` was not tried with Codex. The command accepts only Codex CLI 0.177.3 and 0.177.4; `codex --version` says 0.179.0 here. The command also has to start in an idle Orca terminal, not under another agent. attempted: `python3 hooks/codex_session.py run plan.md --edit a.py --check check.sh`, rc=1, "Start directly in an idle Orca terminal, never under another agent."

## Reviews

Gemini reviewed and then challenged the first version. It found four things, all small, and all are corrected:

- The four lines stood in one sentence, with commas and a period. A model could copy these too, and the commands would not read such a line. Now each stands alone.
- "Do not explain the choice" could also mean a choice that the item itself asks for. It now says "the first line".
- The new tests did not check how many requests there were, and would have accepted a different placeholder.
- This record did not name the command that was tried for Codex.

A last pass over these corrections found nothing in the prompts. One new test did not check that the second request goes to the same session, and now does. The other two findings were about the saved results of the reviews: their names, and a path in one of them that a check read as a link. In these JSON files, backticks are therefore written as `\u0060`; the content is the same.
