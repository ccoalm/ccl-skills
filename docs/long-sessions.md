# Continue a long checklist

For analysis or drafting in a terminal (including an Orca terminal), the
[long-session runner](../hooks/long_session.py) uses Claude Code print mode.
Run it from the root of a trusted Git checkout on a named branch. Use
Python 3.10+ on POSIX and a signed-in Claude Code with `--restricted` and
`--safe-mode`. Set `runner` to the absolute path in your trusted CCL installation.

```bash
python3 -I "$runner" run plan.md
python3 -I "$runner" status plan.md
```

Only supply a plan you can send to your Claude provider. Include the goal,
acceptance criteria and evidence in that file. Each top-level `- [ ] ` line
outside fenced code starts one turn. A new session gets the plan and earlier
answers with tools disabled. A continuing session receives the next item and
any newly reconciled answers. Answers are drafts. The runner never checks boxes, edits
the project or certifies acceptance. It keeps private progress under
`~/.ccl-long-session`. Claude Code also retains its own session history.

At 35% of the model window, the runner considers the work left in the plan.
It starts a fresh session when the host reports a substantial next phase
whose dependencies are captured in the plan and saved answers. Check
`boundary` in `status`. Brief wrap-up, unresolved dependencies or an unclear
assessment keep the current session. The assessment is a model judgment.
Use `run plan.md --threshold 50` to change the percentage.
Missing usage, disabled handoff or a transfer over 128 KiB keeps the current
session. Controls apply before the next launch and preserve checkpointing
and native compaction.

| Arguments after `"$runner"` | Effect |
| --- | --- |
| `task-off plan.md` or `这次不要自动切换会话 plan.md` | Keep this task in one session |
| `task-reset plan.md` | Follow the global setting again |
| `off` or `关闭自动会话接力` | Disable automatic handoff globally |
| `on` or `开启自动会话接力` | Enable it except for tasks with their own opt-out |
| `parallel` or `parallel 20` | Read the automatic handoff limit or set a positive integer |

Up to 16 automatically continued tasks can run at once across checkouts
sharing this user's local state directory. A task uses one slot from its
first automatic handoff until the command exits. At capacity it continues
in the current session. You can start additional tasks manually or change
the limit at any time. Lowering it never interrupts running tasks. While
usage exceeds the new limit, even existing tasks defer fresh sessions. Each worktree
still has one active runner. The runner never fans out a checklist.

Use `--one` on `run` or `resume` to pause after one answer. Resume with
`python3 -I "$runner" resume plan.md`. `status` also works while that plan
is running. `running: true` means its runner is still active; reconcile
only after it reports `running: false`. If interrupted, read `status`.
For an uncertain item, first verify the worker exited and check its outcome.
Use `status plan.md --show-session` privately to locate the pending session.
If inputs changed during the turn, inspect `unverified_answer` separately.
Record your verified answer with `reconcile plan.md 2 "verified answer"`
(substitute the reported item number), then resume. Never enter secrets.
If the first launch failed, manual resume starts the initial session.
If the recovery request would be too large, the item stays unconfirmed.
Repeat `reconcile` with a shorter verified answer.
If inputs changed, review the saved answers and use a new plan path for a
new task. Each checkout and plan path identifies one run.

The plan, its longest item, JSON escaping, instructions and 32 bytes of
recovery space per item must fit in 128 KiB. Split larger plans before running.
Limits are 32 items, 32 KiB per answer, 5 minutes per
turn, 8 MiB of host output and 64 MiB of changed file contents. Resolve
dirty submodules and nested checkouts first. Ignored inputs and external evidence
need separate verification. Ordinary interactive coding sessions continue
in place and update their existing plan. No Stop hook launches a successor.

## Hand one item to another session

For an explicit [manual transfer](../skills/product-rd-workflow/references/pre-final-continuation-gate.md#manual-transfer),
stop writing first. Leave a short note in the private handoff message, for example

```text
handoff: proof/index @ 7 · editor → checker · pending · contents verified (report R) · index open · check the local diff
```

The sender still checks progress. A delivery receipt alone leaves the item
pending. The designated receiver checks the original task record and actual
worktree, confirms the old writers stopped, then records and reads back
acceptance for that round before continuing alone. If an operation might
already have run, check its result first. This agreement cannot lock a worktree.
Ordinary updates need no extra line.

## Continue a Codex coding task in an Orca terminal

Start directly from an idle Orca terminal at the root of a dedicated feature
worktree. Keep other writers and terminal automation out until the command ends.
The terminal marker helps catch accidental launches. It cannot authenticate
who sent a command. An existing interactive chat cannot transfer exclusive control.
Set `hooks` to the absolute hooks directory of your trusted installation.

```bash
python3 -I "$hooks/codex_session.py" run plan.md --edit parser.py --check check.sh
python3 -I "$hooks/codex_session.py" status plan.md
```

Use Linux x86-64 with Python 3.11+ and Bubblewrap. The worktree and private
state must share a local mount that supports atomic exchange. Use Codex CLI
0.177.3 or 0.177.4 with its code-mode helper and local OpenAI login.
The client uses the model and reasoning
effort in the user configuration. The trusted client retains normal access
to its login directory for credential refresh. Its session files and databases
use per-task storage. Tools only have write access to the copy. Managed
installations, other profiles and other providers are unsupported.
Use only tracked, unlinked text files you can send to that provider, including
the plan, source, offline shell script and any repeated `--input FILE`.
Keep secrets out. Use simple relative paths without hidden components.
Allow up to 32 files, 1 MiB each and 4 MiB total.

Each unchecked line must describe an edit to the same file that passes
the check independently. Include the goal, acceptance criteria and dependencies
in the plan. Codex works in a disposable copy. The next item sees the saved
source. The runner checks the changed bytes again with `/bin/sh check.sh`
in a fresh read-only copy without network access before publishing. Each
model turn and each independent check has a five-minute timeout. Use a
repeatable check that needs only the named files and system tools. Full
project builds, external operations and verification-only steps stay manual.

The threshold, automatic slots and switches above apply. Use
`long_session.py` for all preference commands. Add `--one` to pause.
Use `resume` with the same plan and file arguments to continue.
If interrupted, inspect `status` and verify the runner has stopped.
An uncertain item stays frozen. Check `unverified` for a recoverable candidate.
Inspect it as untrusted text alongside the file, tests and prior results
before starting a new plan containing only verified remaining work.
Keep status output private. The runner keeps private thread histories and
displaced originals under `~/.ccl-long-session` until you remove them.
If a save races publication, check the recovery copy before editing further.
