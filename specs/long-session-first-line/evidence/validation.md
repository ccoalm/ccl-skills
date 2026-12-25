# The first line of an answer in the long-session commands

`hooks/long_session.py` and `hooks/codex_session.py` ask the model to begin each answer with a fixed line, such as `BOUNDARY 2 ready`. The last word says whether the next item may go to a new session. The prompt described this line as `BOUNDARY 2 LABEL`, and some answers contained the word `LABEL` itself.

What happened then:

- `long_session.py` could not read the line. It treated the answer as `unknown`, so it did not start a new session, and the line stayed in the saved answer.
- `codex_session.py` refuses an answer without a valid first line, and the item stays open. This was read in the code and not tried.

The prompts now list the four allowed first lines in full. What the commands accept has not changed.

## Tests

`test_prompt_shows_each_allowed_first_line_and_no_placeholder` is new in `hooks/test_long_session.py` and in `hooks/test_codex_session.py`. Both failed with the old prompts and pass now. `test_whole_task_and_dependency_veto` also covers the two wrong forms that were seen, `BOUNDARY 1 LABEL ready` and `BOUNDARY 1 LABEL` with the word on the next line: both still count as `unknown`.

## With the real model

Claude Code 2.1.354 with its default model answered both prompts, called with the options of the command. There were four plans, the first and the second item of each, three times:

| Prompt | Answers | First line could be read |
| --- | --- | --- |
| Old | 24 | 23. The other began with `BOUNDARY 1 LABEL ready` |
| New | 24 | 24 |

In an earlier trial with other plans, 5 of 22 answers to the old prompt could not be read. How often it happens depends on the plan, so these numbers do not say how much rarer it is now.

The changed command also worked through a plan with three items from start to end. It saved all three answers without the first line, and read the last assessment as `finish`.

## What was not checked

The prompt of `codex_session.py` was not tried with Codex. The command accepts only Codex CLI 0.177.3 and 0.177.4, and neither is installed here.
