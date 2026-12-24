# OE-1.2: continuing a Codex development task in an Orca terminal

This change adds a development runner, `hooks/codex_session.py`. Its goal is that in a long task a person carries the context across less often, and that the next session edits code and runs tests itself. It delivers only this controlled command, its documentation and its validation. Ordinary interactive sessions still update the plan in place, use compaction and recover by hand. The [read-only runner](../oe-4-long-session-handoff/plan.md) keeps its permissions and records. The results are in the [validation record](evidence/progress.md).

This is a high-risk tool change. `feature-risk-router`, the skill that sets the risk level, flags permissions, the state a write ends in, an outside dependency, agent actions, a first security check and a visible terminal. Agents do not work in parallel, and nothing is released or merged.

## Starting point

The change starts from 7c9fd4df: its plan, [real runs](../oe-4-long-session-handoff/evidence/automatic-sessions.md), runner and tests. The only addition is a handoff that can write. At that commit the 34 existing tests pass and the read-only runner refuses `develop`. Two facts shape the design: an ordinary launch receipt cannot revoke a permission to write, and a process that exits does not prove that an edit succeeded. Limits from before this change count only as assumptions, and without enough evidence nobody may conclude that a session is the only one running.

Only synthetic tasks were tested, so the results say nothing about the success rate of daily work. **Test again at the next host upgrade.** The runner starts in an Orca terminal on Linux, and nothing was adapted for other platforms. There is no business migration, billing, service or client release. Installations outside the repository were only checked and need no change.

The main agent does the work locally; automatic dispatch in the repository is not enabled. `product-rd-workflow` and `software-architecture` own the scope and exclusive running, `skill-extraction-workflow` the shared behavior and the reviews, `llm-inference-integration` sessions and isolation, `python-service-dev` the state, `terminal-cli-dev` and `product-ui-ux-design` the terminal, and `testing-strategy` the tests.

## Design

The [Orca CLI](https://orca.dev/docs/cli/reference) can send, query and close, but it cannot hand over the right to write in one atomic step. So a Stop hook, a message, an idle terminal or the closing of a real session must never trigger a run. The entry point is a Python command run directly in an Orca terminal on Linux, which calls [Codex exec](https://developers.openai.com/codex/noninteractive/) one item at a time. Each item is one foreground process. Its output is read only after the old process and its separate PID namespace have ended. A new thread does not use resume, and the same thread is resumed only by its exact ID. [Permission settings](https://developers.openai.com/codex/permissions/) restrict the tools, and the first failure stops the run. The tested host was version 0.177.3, where the process was seen to exit successfully although a command had failed.

1. **Input and isolation.**
   - Start from the root of a trusted, separate feature worktree. Name four things: a plan that may be sent to the current provider, one ordinary source file that may be edited, a fixed offline check script, and any read-only input that is needed.
   - Only existing files are supported. Replacing one file atomically avoids a partly published batch.
   - The isolated copy is built from these inputs. It does not mount the original tree, Git, the runner or its settings.
   - Tools cannot reach the host's login file or the network, and cannot start the runner again.
   - The host uses only the current login, model and reasoning effort. It inherits no plugins, project settings, connectors or hooks.
   - If isolation is not possible, development stays manual and in place.
2. **State and publishing.**
   - The runner reuses the worktree lock, task settings, automatic limit and private atomic writes of the read-only runner, and stores development state separately.
   - It records the goal and acceptance text, the authorized files, digests of Git and content, results of tests, unfinished places, the next step and the current thread.
   - Each turn is saved as unconfirmed before it starts. A restart checks the branch, inputs, changed files and authorization again.
   - Only the named file is collected from the working copy. When the host has finished, the receipt agrees, the source changed and the command succeeded, a clean copy is built from the trusted input and the candidate. The check runs again there without a network.
   - Before publishing, the original snapshot is checked. After the replacement, the evidence is bound to the new content.
   - Exclusive running is guaranteed only between runners of the same user that share a state directory and respect the lock. Nobody else may change the tree at the same time.
3. **When to switch.** The runner reads the usage of the last request in this turn, and the window, from the task's private record. It does not use the cumulative value. The default is 35% and can be changed. With its answer the model also says whether the rest can stand alone, based on the goal, the work left and the dependencies. The runner switches only if it can and the handoff material is complete. The same thread continues if the signal is missing, little work is left, a dependency is unclear, handoff is off or all automatic slots are taken. The limit on automatic chains, 16 by default, is shared with the read-only runner: one chain takes one slot, a manual start takes none, and no task may start subtasks. Setting changes and launches are serialized.
4. **No automatic replay.** A repeated start, wrong result, cancel, timeout, or damaged or expired state never causes an automatic replay. If it is known that nothing was delivered, a person may continue. If the end state is unknown, the task stays frozen. Someone must check the exit and the real file and then handle the item explicitly; the check alone does not release it. Turning handoff off does not change permissions. The original tree keeps the last successful edit. The check script must be repeatable and have no external side effects. The limits are 32 items, 300 seconds per turn and 8 MiB of host output. There is no new startup hook or background scan.
5. **Security four questions.** These are the repository's standard questions for sensitive changes: what others control, what a forged value could do, where trust comes from, and which test proves it. The caller controls the plan, paths, switch and threshold; the model controls its answer and the candidate. A forged value could change something out of bounds, repeat work or leak data. Trust rests on the explicit local authorization, the separate worktree, private state, a trusted installation and the operating system's isolation. A test must show that a forged "turn on again", a candidate redirected outside the tree and a fake test placed in the copy change neither the authorization nor the real acceptance.

### Constraints added by the design review

The review raised three blocking findings and six others. These constraints followed:

- **Usage** comes from `last_token_usage.total_tokens` and `model_context_window` in the `token_count` events between this turn's `task_started` and `task_complete`, in the private session record. The real `turn.completed` event of `codex exec` holds only cumulative values. If identity or permission does not match, the run stops. If usage is missing, it does not switch.
- **Start only from an idle worktree that nobody else uses.** A nested start with a host agent's marker is refused, and an ordinary interactive task cannot be passed on. An atomic file exchange on Linux (`renameat2`) keeps the file that was replaced. The bytes are checked before and after the exchange, and the inputs must still match the snapshot taken at the start of the turn. If someone saved the file at the same moment, the run stops and keeps the conflicting file. Other editors are not assumed to respect the lock.
- **Each task has its own host directory** in private state and a fixed path in the container. The native client locks and refreshes its login in its own login directory. History and database are separate, and tools have minimal read access and no network. Synthetic probes showed that a file kept from the tools could not be read (the record does not name it), that the same thread can be resumed and that permissions do not change. Model and reasoning effort are read from an allowlist of user settings. Sensitive or unsuitable input must not be sent. Every input must be chosen explicitly, under version control, plain text and of limited size.
- **Not supported:** whole projects and build dependencies, because the isolated copy holds only the named files, and items that only verify something, because each turn must change the source file.

## Acceptance

The source is the handoff goal of this change and items A1 to A8 of the read-only runner.

| Item | Scenario, criterion and expected baseline | Layer and command |
| --- | --- | --- |
| D1 | Both sides of the threshold and exactly on it; missing usage; cumulative usage does not trigger; dependencies and short endings do not switch. New, fails. | Unit, `python3 hooks/test_codex_session.py` |
| D2 | Two isolated items really write and test; the next session gets the goal, acceptance, evidence and next step; the old session has exited; the rechecked bytes equal the final file. New, fails. | Integration, same command |
| D3 | Off and on for a task and for all, a full limit, manual start, exclusion, and falling back to the same thread. The limit tests exist; the new development path fails. | Temporary Git and an offline host, same command |
| D4 | Timeout, interruption, retry, wrong receipt, expired state, links, action beyond permissions, failed test, redaction, competing writes and an unknown end state. New, fails. | Fault injection, same command |
| D5 | Two synthetic items: separate threads with handoff on, the original thread with it off; files, tests and time taken | A real Orca terminal, `python3 -I hooks/codex_session.py run`; no such command before |
| D6 | Status, recovery, help and error messages | By hand and terminal integration: `status`, `resume`, `--help` |

- **Terminal.** The command serves a POSIX terminal and callers that redirect output, and follows the rules for separate commands in `hooks/AGENTS.md`. Its documentation must be enough for users who do not read the source code. It shows the item number, the decision to switch and the time taken. Diagnostics go to standard error; standard output holds progress that a program can read and that should be kept private; failures exit non-zero. With no open item, nothing starts. After a keyboard cancel, the state can still be read. Raw tool logs are not printed. Check a normal and a narrow terminal, a pipe, an empty task, failure and recovery. The runner does not control focus, color, scrolling or selection.
- **Performance.** The two original items are the reference for time taken. The limit per turn is that of the read-only runner.
- **Order of work.** Review the plan, add failing tests, implement, verify and self-review, then an independent review, fixes, a challenge (a second independent check that tries to break the change) and any delta review that is needed. The independent review checks for omissions, wrong authorization, concurrency, resources and rollback.
- **Before a push.** Run the focused and mutation tests, a real synthetic task, `make test`, the slow regressions, and the leak and shared Git checks. No push with a blocking finding or missing evidence.
- **After the push.** The branch targets `main`, and remote CI is checked separately. Do not merge or release; there is no deployment to accept.
