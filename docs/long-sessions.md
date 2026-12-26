# Work through a long checklist

You do not need this page for an ordinary session. When its context fills up, your coding tool compacts the conversation, and the agent continues in the same session with the plan in its file.

This page is about three other cases:

| You want to | Go to |
| --- | --- |
| Have Claude Code answer a long list of questions, one by one, without any tools | [Let Claude Code answer a checklist](#let-claude-code-answer-a-checklist) |
| Pass one item from one session to another | [Give one item to another session](#give-one-item-to-another-session) |
| Have Codex make a series of edits to one file | [Let Codex edit one file step by step](#let-codex-edit-one-file-step-by-step) |

## Let Claude Code answer a checklist

[`long_session.py`](../hooks/long_session.py) sends the items of a Markdown checklist to Claude Code, one after the other. It is made for analysis and drafts. Claude Code gets no tools, so it cannot read your files, run commands or change anything. Everything it has to know must be in the plan.

You need Linux or macOS, Python 3.10 or newer, and Claude Code. You must be signed in, and `claude --help` must list the options `--restricted` and `--safe-mode`. The runner sets them itself.

1. **Write the plan** as a Markdown file in a Git worktree that you trust, on a branch. State the goal, the acceptance criteria and the facts that the answers need. All of it goes to your Claude provider, so leave out secrets.
2. **Give each item a line of its own** that starts with `- [ ] `, with no spaces in front. The runner skips lines that are ticked, indented or inside a code block.
3. **Start the runner** in the root of the worktree. `claude plugin list --json` shows the folder of the installed plugin as `installPath`. With `-I`, Python loads no files of your project:

   ```bash
   runner=<installPath>/hooks/long_session.py
   python3 -I "$runner" run plan.md
   ```

4. **Read the answers** in the field `results` of the output. `status` shows them at any time, even while the runner is working:

   ```bash
   python3 -I "$runner" status plan.md
   ```

The answers are drafts that nobody has checked. The runner ticks no boxes and changes nothing in your project. It keeps its progress in `~/.ccl-long-session`, and Claude Code keeps the conversation in its own history.

To stop after one answer, add `--one` to `run` or `resume`. To continue later, use `resume plan.md`.

**Leave the worktree alone until the list is done.** The runner stops if a file changes, a commit is added, or another branch is checked out, because the saved answers may no longer be right. Files that Git ignores do not count. So save the output of the runner outside of the worktree, and tick the boxes in the plan only at the end. If you undo the change, `resume` works again.

### When a new session starts

The runner stays in one session as long as it can. The first message contains the whole plan, and each later message only the next item.

When the session has filled 35% of the model's context window, the runner may continue in a new one, which gets the plan and all earlier answers. It does so only if the model says that two things are true: a larger piece of work comes next, and the plan and the answers contain everything that this work needs. `status` shows the model's latest assessment as `boundary`:

- `ready`: both are true.
- `dependent`: the next work needs this session, or a question is still open.
- `finish`: only a little work is left, or none.
- `unknown`: the model was not sure, or its answer was not clear.

The runner stays in the session with every value but `ready`. It also stays if Claude Code does not report how full the context is, if the plan and the answers together are larger than 128 KiB, or if you turned new sessions off.

To start a task with another percentage, use `run plan.md --threshold 50`. You can change the other settings at any time, and they apply from the next item. Three of the commands also have a Chinese name that does the same:

| After `python3 -I "$runner"` | Effect |
| --- | --- |
| `task-off plan.md` or `这次不要自动切换会话 plan.md` | This task stays in one session |
| `task-reset plan.md` | This task follows the general setting again |
| `off` or `关闭自动会话接力` | No task starts a new session |
| `on` or `开启自动会话接力` | Every task may start a new session, unless you turned this off for it with `task-off` |
| `parallel` | Shows how many tasks can run in new sessions at the same time |
| `parallel 20` | Changes this limit to 20 |

The limit is 16 unless you change it, and it covers all your worktrees. A task takes a slot when it first starts a new session, and releases it when the command ends. If no slot is free, the task continues in its current session. If you lower the limit, no running task stops, but none can start a new session until enough slots are free. None of these settings affects how the runner saves its progress.

You can start more tasks by hand at any time. Each worktree can have only one runner at a time, and a runner never splits its list.

### After an interruption

Look at `status` first, and keep its output to yourself, because it contains your plan and all answers. If `running` is `true`, the runner is still working, so wait for it. If `uncertain_item` is empty, continue with `resume`.

If `uncertain_item` has a number, the runner does not know whether this item was answered. It never sends an item twice, so you have to settle it by hand:

1. Make sure that the Claude Code process has ended. It can keep running for a while after its runner was stopped.
2. Look for the answer. `status plan.md --show-session` shows the ID of the session as `uncertain_session`, and `claude --resume <ID>` opens it. Only read there. A message would change the history that the runner continues with, and the agent could change your files. If the worktree changed during the item, the answer is in `unverified_answer`. Undo the change before you continue.
3. Check the answer and save it, here for item 3. Do not put a secret into it, because the next message sends it to Claude.

   ```bash
   python3 -I "$runner" reconcile plan.md 3 "The answer that you have checked"
   ```

   If the runner says that the request is too large, try again with a shorter answer.
4. Continue with `resume`.

If you want to keep a change in the worktree, this task cannot continue. Copy the answers that you can still use into a new plan with another file name, and start a new task with it. The new name matters: the runner recognizes a task by its worktree and the name of its plan, and does not run the same one twice.

### Limits

| What | At most |
| --- | --- |
| The plan. Its longest item, the runner's own instructions and 32 bytes for each item count too. The runner sends the plan as JSON, so a line break or a quotation mark counts as two bytes | 128 KiB |
| Items | 32 |
| One answer | 32 KiB |
| Time for one item | 5 minutes |
| Output of Claude Code for one item | 8 MiB |
| Files with uncommitted changes in the worktree, all together. New files count too, unless Git ignores them | 64 MiB |

Split a larger plan before you start.

The runner refuses to work if the worktree contains another Git repository that Git does not ignore, or a submodule that is not at the recorded commit. It does not notice changes in files that Git ignores, uncommitted changes inside of a submodule, or changes outside of the worktree. So check those yourself.

## Give one item to another session

These steps are for the case that another session takes over an item for good. An ordinary progress report does not need them. They use a task record: a file that both sessions can read and that is not public, for example the plan or a list of the items with their state.

1. **The sender stops writing**, and so do its background processes. In the task record, it marks the item as pending for one receiver. Then it sends the receiver a message that ends with a short line. This line names the item and the round (a number that goes up with each handover of this item), both sides, the state, what is done and how you know, what is left, and the next step:

   ```text
   handoff: manual/index @ 2 · editor → checker · pending · all entries verified (see report) · page numbers missing · check the uncommitted changes
   ```

2. **Nobody works on the item** until the receiver has accepted it. The sender only checks whether this has happened. That the message was delivered does not mean that it was accepted.
3. **The receiver checks first.** It reads the task record, compares it with the worktree, and makes sure that everyone who wrote there before has stopped. If a step may already have run, it looks for the result before it repeats anything.
4. **The receiver records that it accepts this round**, and reads the record once more. Only then does it continue the work, and nobody else does.

These steps are a convention: nothing stops another session from writing in the worktree. The full rules are under [Manual transfer](../skills/product-rd-workflow/references/pre-final-continuation-gate.md#manual-transfer).

## Let Codex edit one file step by step

[`codex_session.py`](../hooks/codex_session.py) gives Codex a checklist in which every item is an edit to the same file. An edit reaches your file only if your test script passes.

You need:

- Codex CLI, with the program `codex-code-mode-host` next to `codex`, where a normal installation puts it. The command does not check the version; it was last tried with 0.179.0. If a version does not fit, the item fails and your file stays as it is
- Linux on x86-64, Python 3.11 or newer, and Bubblewrap (`bwrap`)
- a terminal in [Orca](https://github.com/stablyai/orca), an app that runs several coding agents side by side
- Codex signed in with OpenAI on this machine. The runner does not support other providers, a `profile` in `config.toml`, or settings of your organization in `/etc/codex`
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

Until the command ends, nothing else may write in this worktree or type into this terminal. The command refuses to start from another agent or outside of Orca, but that only catches mistakes: it cannot prove who typed the command. You cannot connect it to a chat that is already running.

**For each item,** there are two steps, and each can take up to five minutes:

1. Codex edits the file in a temporary copy that contains only the named files, and runs your test script there. Its tools can write only in this copy and have no network.
2. The runner runs the script again, as `/bin/sh check.sh`, in a new copy that is read-only and has no network either. If the script passes, the runner replaces your file, and the next item starts from the new version.

Codex uses the model and the reasoning effort from your settings. It can still renew your login, but it keeps the sessions and databases of each task apart from your own.

Do these by hand: builds of the whole project, actions outside of the worktree, and items that only check something. If an item does not change the file, it counts as failed.

The percentage, the settings and the limit for new sessions are the same as [above](#when-a-new-session-starts). You change the settings and the limit with `long_session.py`, and they apply to both runners. `--one` stops after one item. `resume` continues, with the same plan and the same file options.

**If an item fails or is interrupted,** this task cannot continue, because `codex_session.py` has no `reconcile`. Look at `status`, and make sure that the runner has stopped. If Codex had already written something, it is in `unverified`. Nobody has checked this text, so compare it with your file, the tests and the earlier results. Then start a new plan that contains only the work that is not done.

Keep the output of `status` to yourself, because it contains your plan and maybe the text of your file. The runner keeps its session histories and every replaced version of the file in `~/.ccl-long-session` until you delete them. If somebody saves the file at the very moment when the runner replaces it, the runner stops, and the version that was saved is in that folder too, in a file whose name ends in `.original`. Look at it before you make more edits.
