# OE-1.2: automatic handoff for long read-only tasks

A long task often outlives one session, and people then carry progress across by hand and check acceptance items twice. This change adds a runner, `hooks/long_session.py`, that works through a plan and moves to a new session when the context fills up. It covers switching, turning it off, recovery and the host support it needs. The size limit of the startup text, `session-start.md`, does not change.

It covers item OE-1.2 of the [evolution plan](../oss-evolution-plan/plan.md) and replaces one decision there: automatic new sessions are on by default instead of off. The other items of that plan are handled separately. Results are in the [validation record](evidence/validation.md), the [record of the limit on automatic sessions](evidence/automatic-sessions.md) and the [review dispositions](evidence/dispositions.md).

## What the hosts can guarantee

- **The baseline has a gap.** At `2505e4e9` the startup index lists the path of a task. If only the open items inside the task file change, startup after a compact or a resume prints the same thing. A startup test that passes, or an index that is the same, therefore does not prove a handoff worked.
- **A message does not stop the old session.** The delivery receipt and launch retry of the [Orca CLI](https://orca.dev/docs/cli/reference) do not prove that the old session has stopped. A [Codex Stop hook](https://developers.openai.com/codex/hooks/) alone cannot guarantee that the new turn is the only one running.
- **Ordinary interactive sessions stay as they are.** They work in place, recover by hand and use the host's compaction. At a safe boundary they update the existing plan and keep its open items and what is needed to verify them. No agent is started from a Stop hook. A run whose end state is unknown is never replayed automatically.
- **The first supported place** is [Claude Code print mode](https://code.claude.com/docs/en/cli-reference) in a POSIX terminal such as Orca. The runner is a separate Python command shipped with the plugin under `hooks/`. It is the only process that may run the task, and it takes the open items of an existing Markdown plan one by one.
- **It is read-only.** It suits analyzing a plan or reviewing acceptance. Commands, writes, delegation, plugins and MCP are forbidden, and a handoff does not change that. Interactive code changes stay in the original session. No interactive host has been shown to hand over permission to write, so starting a development agent for a session is forbidden.

A handoff here means that a new host session received the next item and finished it. A startup message or a simulation does not count.

## Design

1. **Input.** Run `python3 hooks/long_session.py run PLAN` from the root of the worktree, with one plan that may be sent to the current provider. The goal, acceptance table, checklist and existing evidence come from its text. Top-level `- [ ]` lines run in order and are told apart by position, so two lines with the same text are separate items. Each successful turn saves its result. The plan is not written to. With no open item, nothing starts.
2. **State.** A task is identified by the physical worktree and the normalized plan path; the Git directory and the branch are checked in every snapshot instead. A private state directory holds the version, a digest of the input, the position, the results and the current host session, written atomically. A lock covers the whole run. Before each turn the item is saved as in progress, and the runner moves on only after the process has exited with exactly one successful result. A repeated `run` does not start again. A manual `resume` continues only from a boundary known to be safe. If a turn was interrupted, or sent with an unknown result, it stays in progress for a person to check and is not sent again.
3. **Freshness.** Before each turn the runner reads the plan and Git again: HEAD, staged and working content, and untracked input. If something changed or cannot be confirmed, it keeps the old progress, shows why it is no longer valid, and does not reuse the old evidence. Saved results are material to verify, never an authorization.
4. **What is sent.** A new session gets the original plan, the goal, the saved results and the next item. The same session gets only the next item and results a person has confirmed since. If a handoff request exceeds 128 KiB, the original session continues. If a single item still exceeds it, the runner pauses and keeps its progress.
5. **When to switch.** After the previous process has exited with work left, take the usage of the last assistant message (input, cache and output) and divide it by that model's window. At 35% or more, consider a handoff, based on the whole task and its dependencies. The threshold can be changed, which also makes small tests possible. If the usage is missing or handoff is off, resume the current host session by its explicit ID. If creating a session fails before delivery, the original session may continue. If delivery is uncertain, stop for a check.
6. **Turning it off.** `off` and `on` apply to all tasks, `task-off` to one. These settings are stored apart from snapshots, and reading them is serialized with starting a turn. `task-off` wins, and `on` does not undo it. `task-reset` makes a task follow the global setting again. Only an explicit command changes a setting; `off`, `on` and `task-off` also have a Chinese form. If the state is damaged, no automatic switch happens. To roll back, turn the runner off or use the interactive session. Existing records are kept.

The branch is checked in the snapshots before and after a turn. After the design review it no longer affects the lock or the off setting, so changing branches cannot start a second runner in one worktree or undo a `task-off`.

`status` shows old results after an input changed, and the item number of a turn that failed or was interrupted. To go on, confirm that the process has ended, check the result, and register a conclusion for that item with `reconcile`. Until then the task stays frozen.

The runner handles only the content of the plan it was given, and may produce analysis, code drafts and acceptance assessments for it. The set of tools is empty, including file and network tools, and the host's receipt is checked for that. A result from the model does not prove that a plan item is accepted, and a draft is never run automatically.

### Security four questions

This is the repository's standard list for sensitive changes: what others can control, what a forged value could do, where trust comes from, and which test proves it.

1. The caller controls the plan, path and threshold. The model controls the results.
2. A forged value could mix up tasks, repeat cost, exceed permissions or leak data.
3. Permission comes from the explicit choice of the local user and a restricted host, and settings come from a separate private file. Plans outside the directory, links and unusual file types are refused. State never goes into Git.
4. The test puts a forged "turn on again" into an old plan and an old output and replays them concurrently. The off setting must hold, and each item must be delivered only once.

## Judging the whole task, and the limit on automatic sessions

This part was added on top of `e5129241` and reviewed separately.

- **Whether to switch.** The model judges from the current item, the number of items, the rest of the goal and the results so far whether the remaining work stands on its own. It says so in the same restricted answer; no extra request is made. The runner switches only if the rest is worth a session of its own and its dependencies can be recovered from the plan and saved results. With a strong dependency, only a short ending left, or a missing or unknown judgment, it stays. The number of items left is not enough to decide. The handoff setting stays on, and the runner reports why it did not switch this time.
- **What the model may do.** Its judgment can only prevent a switch. It cannot grant permission, change the order, write settings or start another task. After a person reconciles an item, the old judgment no longer counts.
- **The last item** can also move to a new session if it is a large separate step. Short arithmetic or a summary stays.
- **The limit.** Automatic chains are counted per private user directory on one machine. The default is 16, and `parallel N` reads or sets it. It covers only chains that this runner handed off automatically. Manual starts, manual resumes, continuing in the same session and changing settings are not limited. No task fans out into others, and one worktree still has one active runner.
- **How a slot works.** Under the settings lock, the runner reads the setting again, counts active slots, and takes or reuses one. It keeps the slot until it exits. If all are taken, or the setting is invalid or cannot be read, the original session continues. Lowering the limit affects only later switches. Slots are file locks that end with their process, so neither PIDs nor past tasks are counted. The runner does not stay alive to wait for a manual check.

This part adds no tools, permissions, external calls or saved task list.

## Acceptance

| Item | Scenario and criterion | Layer and baseline |
| --- | --- | --- |
| A1 | Below, at and above the threshold. A cumulative count must not trigger a switch. With no window size, continue in place. | Unit, new, RED |
| A2 | Handoff by default, off for a task, off and on for all, old records, replay and concurrency | Integration with temporary Git and a separate user directory, new, RED |
| A3 | Goal, acceptance, evidence, open items and next step can be restored. A different tree, task, or content on the same HEAD makes old conclusions invalid. | Integration, new, RED |
| A4 | Timeout, cancel, failure, damage and unknown results do not repeat work. Without a way to take over on the host, nothing is sent. | Integration, new, RED |
| A5 | A real controlled host finishes two independent stages in two different sessions, and in one session when handoff is off | Manual terminal and host smoke test; no handoff on the baseline; results in the validation record |
| A6 | The index comparison is reproduced; compaction and the existing startup contract stay | `bash hooks/test_session_start.sh`, existing tests expected to pass, plus a new comparison |
| A7 | With the threshold reached, an independent stage can be handed over. A short ending, a strong dependency or an unclear one stays. | Compared with switching at every item; synthetic tests and a real terminal |
| A8 | Only parallel automatic handoffs are limited, 16 by default and adjustable. At the limit, work continues in place; manual starts are not limited. | Separate directory, competition across worktrees, release after a failure, change while running |

- **Order of work.** After the plan review, run `python3 hooks/test_long_session.py` and A6 first, then implement state, host and commands and add them to the Makefile. The new part on limits checks that manual starts are not limited, that work continues in place at the limit and that locks are released. It also tests an invalid setting, a manual confirmation and which on/off setting takes priority. A1 to A6 are repeated, and this part has its own plan and implementation review.
- **Terminal.** Standard error shows the item number, a switch or the reason for staying, the kind of failure and the time taken. Standard output has progress that can be read again later. Plain text only, usable by keyboard, with redirection and in a narrow window. Errors exit non-zero, and "nothing to do" differs from success. It does not take over color, focus, cursor or scrolling.
- **Performance.** The reference is the startup hook's own time and its 5-second budget. The runner adds no startup scan. The cost of a progress check is measured separately on a synthetic task.
- **Before a push.** Run the focused tests, the real host, mutation tests, `make test`, the slow regressions, and the leak and shared Git checks. Then a self-review of permissions, concurrency, resource limits, rollback, supported scope and missed entry points, followed by an independent review, fixes, a challenge (a second independent check that tries to break the change) and any delta review that is needed. No push while a blocking finding is open, required evidence is missing or a gate fails.
- **After the push.** The branch targets `main`; check CI on the current commit after the PR. Deployment and release are not part of this change.

The gates for authorization, persistent writes, external integration, agent actions and security review apply. There is no data migration, billing, service deployment, client interface or change to merge permissions. Other languages, services, mobile, release and skill routing do not change.

What a host supports is decided by its own help, its official contract and real runs on synthetic tasks. External skills and hosts were only read. Older assessments without enough evidence count only as assumptions. Exclusive running, replay and changed content each need a check that can fail; what was really covered is in the validation record.
