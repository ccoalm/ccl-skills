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
