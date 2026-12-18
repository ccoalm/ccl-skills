# Extraction charter

Written after the plan and the first edits, not before them; the plan held the
scope and the cause until then.

| Field | Answer |
| --- | --- |
| Purpose | Stop developers from forking the code-review skill to change its order, models or agents, and stop a review from waiting out its whole deadline on an agent that already failed. |
| Scope | `code-review`: the diff-first runner, its Orca host, its tests and its usage text. Out: the packet controller, Cursor, and the Kimi and OpenCode adapters. No iterative program, so no watermark. |
| Depth | Generator/tooling change. |
| Result classification | Failure. A worker with no balance was waited on until it was stopped by hand, and a private copy of the skill existed only to change defaults. |
| Matching analysis | The host polled `worker-show`, which stays `ready` after a turn error, and never read the mailbox that held the error. Nothing was remembered between runs. Defaults could be changed only per call. |
| Failure mode | A weak fix would classify candidate text as a provider error and block a healthy reviewer, let a declared family hide a same-family reviewer, or start an agent the user wanted to be asked about. |
| Lifecycle impact | Review stage only. Skills that call the runner keep their calls and rules. |
| Evidence plan | Produced artifacts first: the runner, its Orca host and the tests at `a5692310`; then Orca's own answers (`worker-show`, `inbox`, start receipts) from real workers. External practice: not applicable, no such claim is made. |
| Completion standard | `test_review_agents.py` red before and green after, the repository's required suites, one live Orca review with a really unavailable agent, then an independent review and a challenge. |

## Target-output map

| Owner | Decision |
| --- | --- |
| `code-review` | updated: runner, Orca host, `references/review-agents.md`, `references/diff-first-runner.md`, entry paragraph |
| `skill-extraction-workflow` | unchanged: its lane fixes `--host local` and passes the order on; only the register row is added |
| `product-rd-workflow`, `testing-strategy` | unchanged: they call the runner and name no reviewer order |
| `multi-agent-delegation` | not applicable: it does not start reviewers |

## Second round: growing wait

Written after the first edits of this round, before its last fixes.

| Field | Answer |
| --- | --- |
| Purpose | An agent that failed once for a short reason is tried again in minutes, not after an hour. |
| Scope | The availability store in `review_agents.py`, its tests and its usage text. Out: which failures count, consent, order, the local clients. No watermark. |
| Depth | Generator/tooling change. |
| Result classification | Correction by the user: one hour is too long for a first failure. |
| Matching analysis | One constant served both a short rate limit and an empty balance, and the store kept no count of failures. |
| Failure mode | Parallel reviews of one outage count as several failures, or an answer after the wait leaves the old count. |
| Lifecycle impact | Review stage only. |
| Evidence plan | Produced artifacts first: the store and its tests at `2be9c2bd`. External practice: not applicable, the steps are the user's. |
| Completion standard | `AvailabilityTests` red before and green after, the code-review suites, a review, a challenge and one delta pass. |

Target outputs: `code-review` updated; the other owners as above.
