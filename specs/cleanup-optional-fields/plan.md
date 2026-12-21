# Keep worktree self-cleanup readable when Orca leaves out a field

## Problem

Under Orca, two background cleanups on 2026-12-21 logged `kept <tree>: KeyError` about 10 seconds after scheduling, before any `terminal exited` line. One tree was removed only after the session scheduled cleanup again. The log names only the exception type, so the missing key is lost.

Both failing sessions show the same transcript sequence:

1. the final reply carrying the cleanup receipt is written;
2. about 0.4 s later a Stop hook sends the turn back and appends a `Stop hook feedback:` user entry;
3. about 1–2 s later the worker logs `KeyError`.

Orca's server code (installed app bundle) builds the terminal `agent read` result as `{…, entries, limited, ...(state ? {state} : {})}`. Its terminal turn reader reports `done` only when the transcript's latest turn is completed and its reply is the last assistant text, and otherwise leaves `state` out. The Orca CLI guide says the same: "a missing `state` means unknown, never done". `orca_cleanup.py` reads `history["state"]`.

Other fields the script reads are also optional in Orca's builders:

- `worktree ps` agent rows: `orcaSessionId` and `hasLivePty` are present only when truthy. `lastAssistantMessage`, `interrupted` and `stateStartedAt` are assigned possibly-undefined values, which JSON drops.
- `worktree ps` rows: `address` may be `null` (the guide says to follow `addressUnavailable` then).
- `terminal list`: `incarnationId` is set only when known, and `lastOutputAt` is nullable.

Cause status: the missing `agent read` `state` is the strongest-supported key for both incidents, because each one followed a Stop-hook send-back. It was not observed directly, because the log dropped the key. The fix covers every optional field above, so it does not depend on which key fired.

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Stop the Orca self-cleanup worker from exiting on a field Orca legitimately leaves out. Unknown means keep waiting, and a definite mismatch gives a readable kept reason. Make any remaining unexpected error name its detail in the log. |
| Scope | `skills/worktree-isolation/scripts/orca_cleanup.py` and `test_orca_cleanup.py`. No skill prose, routing surface, shell wrapper or other script. It is not an iterative program, so no watermark applies. Out of scope: accepting a Stop-hook continuation as the same turn. That stays a kept tree, now with the reason `another turn started`. |
| Depth | Generator/tooling change to a deterministic script. |
| Result classification | Failure, observed in two cleanup logs and their session transcripts. |
| Matching analysis | Immediate cause: strict `dict[...]` reads of fields that Orca's contract makes optional. Contributing causes: the fake Orca in the tests always returns every field, so no case covered an omitted one. The non-`Retain` branch logs only the type name. Prevention: fixtures that omit each optional field, a suite-wide assertion that no case logs an exception name, and logged exception detail. |
| Failure mode / success boundary | Too loose: treating unknown as done would delete a tree while the agent still works. The fix never treats a missing field as a pass. It either waits for the same checks, bounded by the existing timeout, or keeps the tree. Too tight: an unrelated missing key still keeps the tree, but the log now names it. |
| Lifecycle impact | Implementation, debugging and testing. No product intent, design or launch change. A release ships it to installed hosts. |
| Evidence plan | Produced artifacts: the two `worktree-self-cleanup.log` files and the two session transcripts (read-only). Also Orca's installed server bundle and CLI guide for field optionality, and the existing script and tests. |
| Completion standard | New fixture cases are RED on the base and GREEN after the change, and the existing suite, including the mutation walk, passes. `make test` lanes for the touched files, the evidence gate and the shared Git surface gate pass. Review and challenge are recorded under `evidence/`. |

## Classification

- Artifact: `gate implementation`. The change alters the outcome of the shared cleanup gate when a field is missing: from an exception-kept tree to waiting or a named kept reason.
- Risk tags (feature-risk-router):
  - `shared-gate`: every host's self-cleanup verdict.
  - `write-finality`: the verdict gates worktree and branch deletion. A missing field must never count as a pass.
  - `security-review`, change-triggered arm: logged exception detail goes to the local log and the preflight stderr. It is limited to the exception message, cut to 200 printable characters. `security posture unchanged` otherwise.
  - `permission-access`, `api-contract`, `money-quota`, `data-migration`: not applicable.
- Release: the gate's outcome changes on every host. Per the minor-version rule for shared-gate behavior changes, this ships in the next minor version.

## Implementation boundary

- Implementation owner: `python-service-dev` (loaded). Diagnosis: `defect-diagnosis`. Tests: `testing-strategy`.
- Delegation: `local`, one linear change to one file and its test.
- Visible surface: no, apart from the kept and refused reasons in the log and on stderr.
- Test-case-first: the cases below are written and run RED before the code changes.

## Change

1. `snapshot()` reads optional fields with `.get()`:
   - `agent read` with a missing or null `state`, or a `done` agent row without `lastAssistantMessage`: return "not final yet", so the worker polls again until the existing deadline. The deadline's reason names what it was waiting for. Only an explicit `"done"` passes.
   - The same applies when the snapshot after the quiet period returns to unknown: the worker keeps the confirmed snapshot and waits until a recheck equals it exactly, checking the tree before each recheck. While a recheck is unknown, the fields it still reports (turn start, last output time, reply) must already equal the confirmed ones. Any other difference keeps the tree as `new output or follow-up`.
   - The transcript's session and kind are checked before the state, so a wrong transcript keeps the tree even without a state. The wait reason is cleared whenever the agent is seen working.
   - `address` null, or `hasLivePty`, `interrupted`, `orcaSessionId`, `incarnationId`, `stateStartedAt` or `lastOutputAt` missing or of the wrong type: the existing `Retain` reason for that check. `lastOutputAt` must be a number, so two snapshots without it can never count as quiet.
2. Non-`Retain` exceptions are logged as `<Type> <message>`, cut to 200 printable characters, in the background log and in the preflight refusal.

## Test matrix

| Case | Fixture | Expected |
| --- | --- | --- |
| `unknown-state` | first `agent read` omits `state`, later reads include it | removed |
| `no-message` | first `done` row omits `lastAssistantMessage` | removed |
| `sent-back` | `agent read` omits `state`, then the row is `working` with a new `stateStartedAt` | kept: another turn started |
| `unknown-forever` | `agent read` never includes `state` while the row stays `done` | kept: timeout while the transcript state is unknown |
| `null-state` | `agent read` returns `"state": null` | kept: timeout while the transcript state is unknown |
| `late-unknown` | the read at the quiet-period recheck omits `state`, later reads include it | removed |
| `changed-unknown` | the quiet-period recheck omits `state` and reports a newer `lastOutputAt`; later reads look unchanged again (also in the mutation walk) | kept: new output or follow-up |
| `chat-unknown` | the first `agent read` is a chat transcript without `state` | kept: turn still active or unknown |
| `stale-wait` | a `done` row without a reply, then `working` again until the timeout | kept: timeout (no stale wait reason) |
| `no-output-time` | `terminal list` omits `lastOutputAt` after scheduling | kept: cannot verify originating terminal |
| `no-pty` | rows omit `hasLivePty` | kept: cannot verify originating terminal |
| `no-address` | `address` is null | kept: workspace changed or has children |
| `close-shape` | `terminal close` result lacks `close` | kept: KeyError 'close' |
| all other cases | — | log contains no exception name |

Command: `python3 -I skills/worktree-isolation/scripts/test_orca_cleanup.py`.
