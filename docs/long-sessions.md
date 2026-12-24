# Work through a long checklist

An ordinary session needs nothing from this page. When its context fills up, your coding tool compacts the conversation, and the agent goes on in the same session with the plan in its file.

This page is about three other cases:

| You want to | Go to |
| --- | --- |
| Have Claude Code answer a long list of questions, one by one, without any tools | [Let Claude Code answer a checklist](#let-claude-code-answer-a-checklist) |
| Pass one item from one session to another | [Give one item to another session](#give-one-item-to-another-session) |
| Have Codex make a series of edits to one file | [Let Codex edit one file step by step](#let-codex-edit-one-file-step-by-step) |

## Let Claude Code answer a checklist

[`long_session.py`](../hooks/long_session.py) sends the items of a Markdown checklist to Claude Code, one after the other. It is made for analysis and drafts. Claude Code gets no tools, so it cannot read your files, run commands or change anything. Everything it has to know must be in the plan.

You need Linux or macOS, Python 3.10 or newer, and a signed-in Claude Code with the options `--restricted` and `--safe-mode`.

1. **Write the plan** as a Markdown file in a Git worktree that you trust, on a branch. State the goal, the acceptance criteria and the facts that the answers need. All of it goes to your Claude provider, so leave out secrets.
2. **Give each item a line of its own** that starts with `- [ ] `, with no spaces in front. The runner skips lines that are ticked, indented or inside a code block.
3. **Start the runner** in the root of the worktree. `claude plugin list --json` shows the folder of the installed plugin as `installPath`. With `-I`, Python loads no files of your project:

   ```bash
   runner=<installPath>/hooks/long_session.py
   python3 -I "$runner" run plan.md
   ```

4. **Read the answers** in the field `results` of the output. `status` shows them at any time, also while the runner works:

   ```bash
   python3 -I "$runner" status plan.md
   ```

The answers are drafts that nobody has checked. The runner ticks no boxes and changes nothing in your project. It keeps its progress in `~/.ccl-long-session`, and Claude Code keeps the conversation in its own history.

To stop after one answer, add `--one` to `run` or `resume`. `resume plan.md` goes on.

**Leave the worktree alone until the list is done.** The runner stops if a file changes, a commit is added, or another branch is checked out, because the saved answers may no longer be right. Files that Git ignores do not count. So save the output of the runner outside of the worktree, and tick the boxes in the plan at the end. If you undo the change, `resume` works again.

### When a new session starts

The runner stays in one session as long as it can. The first message has the whole plan, and each further one has only the next item.

When the session has filled 35% of the model's context window, the runner may go on in a new one, which gets the plan and all earlier answers. It does so only if the model says that a larger piece of work is next, and that the plan and the answers have everything this work needs. `status` shows the last judgment of the model as `boundary`:

- `ready`: this is so.
- `dependent`: the next work needs this session, or something is still open.
- `finish`: only a short rest is left, or nothing.
- `unknown`: the model was not sure, or its answer was not clear.

The runner stays in the session with every value but `ready`. It also stays if Claude Code does not report how full the context is, if the plan and the answers together are larger than 128 KiB, or if you turned new sessions off.

`run plan.md --threshold 50` starts a task with another percentage. The other settings count from the next item on:

| After `python3 -I "$runner"` | Effect |
| --- | --- |
| `task-off plan.md` or `这次不要自动切换会话 plan.md` | This task stays in one session |
| `task-reset plan.md` | This task follows the general setting again |
| `off` or `关闭自动会话接力` | No task starts a new session |
| `on` or `开启自动会话接力` | All tasks may do so, except those with a `task-off` of their own |
| `parallel` or `parallel 20` | Shows or changes how many tasks that started a new session can run at once |

This number is 16 at first and covers all your worktrees. A task takes a place when it first starts a new session, and frees it when the command ends. Without a free place, it goes on in its current session. A lower number stops no running task, but none starts a new session while there are too many. Whatever you set, the runner saves its progress.

You can start more tasks by hand at any time. Each worktree has only one runner at a time, and a runner never splits its list.

### After an interruption

Look at `status` first. If `running` is `true`, the runner still works, so wait for it. If `uncertain_item` is empty, go on with `resume`.

If `uncertain_item` has a number, the runner does not know whether this item was answered. It never sends an item twice, so settle it by hand:

1. Make sure that the Claude Code process has ended. It can go on for a while after its runner was stopped.
2. See what came out. `status plan.md --show-session` shows the ID of the session as `uncertain_session`, and `claude --resume <ID>` opens it. If the worktree changed during the item, the answer is in `unverified_answer`. Undo the change before you go on.
3. Save the answer that you have checked, here for item 3. Do not put a secret into it. The next message passes it on.

   ```bash
   python3 -I "$runner" reconcile plan.md 3 "The answer that you have checked"
   ```

   If the runner says that the request is too large, try again with a shorter answer.
4. Go on with `resume`.

If you want to keep a change in the worktree, this task cannot go on. Take over the answers that you can still use, and start a new task with a plan under another file name. The runner knows a task by its worktree and the name of its plan, and does not run the same one twice.

### Limits

| What | At most |
| --- | --- |
| The plan, plus its longest item, the instructions and 32 bytes for each item. Line breaks and quotes count twice | 128 KiB |
| Items | 32 |
| One answer | 32 KiB |
| Time for one item | 5 minutes |
| Output of Claude Code for one item | 8 MiB |
| All changed files in the worktree together | 64 MiB |

Split a larger plan before you start. If a submodule, or a repository inside of the worktree, has open changes, deal with them first. The runner does not notice changes in files that Git ignores, or in sources outside of the worktree, so check those yourself.

## Give one item to another session

These steps are only for passing on the work on an item for good. An ordinary progress report does not need them.

1. **The sender stops writing**, and so do its background processes. It marks the item as pending for one receiver in the task record that both can read, and ends its private message with a short line. The line names the item and the round, both sides, the state, what is done and how you know, what is left, and the next step:

   ```text
   handoff: proof/index @ 7 · editor → checker · pending · contents verified (report R) · index open · check the local diff
   ```

2. **Nobody works on the item** until the receiver has accepted it. The sender keeps checking where the handover stands. A delivered message is not yet accepted.
3. **The receiver checks first.** It reads the task record, compares it with the worktree, and makes sure that everyone who wrote there before has stopped. If a step may already have run, it looks for the result before it does anything again.
4. **The receiver records that it accepts this round**, and reads the record once more. Only then does it go on, and it alone.

This agreement cannot lock the worktree. The full rules are under [Manual transfer](../skills/product-rd-workflow/references/pre-final-continuation-gate.md#manual-transfer).

## Let Codex edit one file step by step

[`codex_session.py`](../hooks/codex_session.py) gives Codex a checklist in which every item is an edit to the same file. It takes over an edit only if your test script passes.

**It works only with Codex CLI 0.177.3 and 0.177.4** and refuses every other version. You also need:

- the program `codex-code-mode-host` next to `codex`, where a normal installation of Codex puts it
- Linux on x86-64, Python 3.11 or newer, and Bubblewrap (`bwrap`)
- a terminal in the Orca app
- a local login of Codex at OpenAI. Another provider, a `profile` in `config.toml`, and a Codex that your organization manages in `/etc/codex` are not supported
- the worktree and `~/.ccl-long-session` on the same local file system, because the runner swaps the old and the new file in one step

All of these files go to OpenAI, so leave out secrets:

- **The plan**, as above, also with what depends on what. The test script must pass after each item.
- **The file to edit.**
- **The test script.** It has to give the same result each time, finish within five minutes, and need only the named files and the tools of the system. It has no network.
- **Other files that the work needs**, each with its own `--input FILE`.

Git must track every one of them. They have to be text files, not links. Their relative paths can have only letters, digits, `.`, `_` and `-`, and no part may start with a dot or a hyphen. The limit is 32 files, 1 MiB for one file and 4 MiB for all.

Start the command yourself in an idle Orca terminal, in the root of a separate worktree with a feature branch. `$hooks` is the folder `hooks` of the installed plugin:

```bash
python3 -I "$hooks/codex_session.py" run plan.md --edit parser.py --check check.sh
python3 -I "$hooks/codex_session.py" status plan.md
```

Until the command ends, nothing else may write in this worktree or type into this terminal. The command refuses to start from another agent or outside of Orca, but that only catches mistakes: it cannot prove who typed the command. A chat that is already running cannot be moved into it.

**For each item,** Codex works in a throwaway copy that has only the named files. Its tools can write only there and have no network. Then the runner runs `/bin/sh check.sh` once more, in a fresh copy that is read-only and has no network either. If the script passes, the runner replaces your file, and the next item starts from the new one. Each of the two steps can take five minutes. Codex uses the model and the reasoning effort from your settings. It can still renew your login, but keeps the sessions and databases of each task apart from your own.

Do these by hand: builds of the whole project, actions outside of the worktree, and items that only check something. An item that does not change the file has failed.

The percentage, the settings and the number of places work as described above, also through `long_session.py`. `--one` stops after one item. `resume` goes on, with the same plan and the same file options.

**If an item fails or is interrupted,** this task cannot go on, because there is no `reconcile` here. Look at `status`, and make sure that the runner has stopped. If Codex had already written something, it is in `unverified`. Nobody has checked this text, so compare it with your file, the tests and the earlier results. Then start a new plan with only the work that you know is still open.

Keep the output of `status` to yourself, because it contains your plan and maybe the text of your file. The runner keeps its session histories and every replaced version of the file in `~/.ccl-long-session` until you delete them. If somebody saved the file at the very moment when the runner replaced it, the runner stops, and the saved version is there as a file that ends in `.original`. Look at it before you edit any further.
