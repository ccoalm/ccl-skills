# Stop an Orca-hosted reviewer that waits on Codex's hook review

Follow-up named in `specs/codex-hook-trust-sync/plan.md` (Deep RCA row "The reviewer start has no pre-check for pending trust", and the Follow-up paragraph under Design).

## Extraction Charter

| Field | Answer |
| --- | --- |
| Purpose | Prevent an Orca-hosted Codex reviewer from waiting on the "Hooks need review" prompt until its deadline: pass it over at once with a named reason, and use the existing consent-gated sync before a Codex worker starts. |
| Scope | In: `skills/code-review/scripts/review_diff_orca.py`, `review_diff.py` (status tables only), `test_review_diff_acp.py`, `skills/code-review/references/diff-first-runner.md` (the `--host orca` paragraph and `reason_code` list), the impact-chain row in `source-register.md`, this spec and its `evidence/`. Out: the local Codex paths (no stall, see table), `hooks/codex-hook-trust-sync.py` behavior, `SKILL.md` and every routing surface, a dedicated folder workspace for reviewers, other plugins. No iterative-program watermark applies. |
| Depth | Generator/tooling change: deterministic runner behavior with RED tests; no skill rule text. |
| Result classification | `failure/correction`: the earlier round recorded an observed stall of a Codex reviewer started by an orchestrator in a stale home (`specs/codex-hook-trust-sync/plan.md`, Context). That record describes older code, so it was re-checked against the current code and host before this plan (table below). |
| Matching analysis | Deep RCA row in the earlier spec ("no pre-check for pending trust") re-derived against current code: the local paths cannot stall (private home without plugins, `--disable hooks`); only `Worker.run` for Codex starts an interactive TUI in a home that can hold the plugin. The first design, a `status` check of the predicted home, failed review: which home, Codex binary and configuration a worker uses is decided by Orca at launch (see Design history). Controls: stop on the prompt Orca reports, plus the existing session-start sync and a sync before each Codex worker. |
| Failure mode or success boundary | A weak fix would auto-enable sync without consent, predict the worker's home and check the wrong one, act on a prompt Orca answers itself, let a hanging sync or its app-server outlive the attempt, or copy free text from the checker into committed result JSON. |
| Lifecycle impact | Review (Orca-hosted reviewer runs) only. Product intent, design/UX, implementation owners, testing-strategy layer rules, launch, onboarding: unaffected. |
| Evidence plan | Produced artifacts first: the runner code (`review_diff_clients.Codex.run`, `run_packet`, `private_codex_home`; `review_diff_orca.Worker.run`), the earlier spec's Context/A7/A8/Follow-up. Then host observation (read-only): Orca 1.4.284's bundled launch routing and prompt detection, `orca orchestration worker-show --help`, the environment of Orca-started Codex processes, the checker's `sync` without consent. |
| Completion standard | The B1–B5 cases fail on the base tree and every case passes on the candidate (B6 and B7 pin unchanged behavior); `make test` three lanes; `check-ccl-skills.sh` with the private audit; extraction review and challenge results under `evidence/`; PR to `main` with CI green, not merged. |

Target-output map: `code-review` — updated (runner, tests, `diff-first-runner.md`); `hooks` sync script — unchanged (used as is through its CLI); `skill-extraction-workflow`, `product-rd-workflow`, `testing-strategy`, `multi-agent-delegation` — unchanged (no rule text; reviewer start is a host trust state). Sibling mini-map: the other Orca workers — updated by the same wait check (any of them can stop on a person's prompt), no sync (B7); the local Codex adapters — unchanged (no stall, table below).

## Which reviewer paths can stall

| Path | Codex home | Loads ccl-skills plugin hooks | Can stall on "Hooks need review" |
| --- | --- | --- | --- |
| `review_diff.py --host local`, Codex adapter (`review_diff_clients.Codex.run`) | private home built per run (`private_codex_home`): an `auth.json` link and a `config.toml` holding only `CODEX_KEYS` | no: the home has no `plugins` directory and the carried keys exclude `plugins`, `hooks` and marketplaces | no; it is also `codex exec`, which never shows the TUI review prompt |
| `review_gate` packet path (`review_gate_clients.codex_judge` → `Codex.run_packet`) | same private home | no; the turn and every probe also pass `--disable hooks`, verified through `features list` | no |
| `review_diff.py --host orca`, Codex worker (`review_diff_orca.Worker.run`) | the home Orca picks at launch | yes when that home holds the ccl-skills plugin, as the system home does wherever ccl-skills is installed for Codex | yes: `worker-start --agent codex` opens the interactive TUI, which waits on the prompt until the attempt's deadline |

Only the Orca workers need a change.

## Design

Orca 1.4.284 matches the text of prompts a person must answer (its pattern includes "hooks need review", "permission required", "allow once") and reports a worker parked on one in `orchestration worker-show`: the default view as `waitingOnHuman` ("<reason> (via <source>)", `unknown` when it could not look, absent when it found none), the full record as `observation.agentWait`. Its reasons name the prompt (`codex-hooks-review-prompt`, `agent-approval-prompt`, ...), and a start it sees blocked on one fails with a `blockedReason`.

1. Before a Codex worker starts, `review_diff_orca.py` runs `hooks/codex-hook-trust-sync.py sync --json` from its own plugin tree, within a quarter of the working time, at most 60 s, and only when 15 s remain afterwards to stop and reap it (else `skipped`). Without consent the checker reports `disabled` and returns before reading any home, starting Codex or writing (`run_sync`). The runner never runs `enable` or `status`. The worker starts whatever the sync returned; the attempt records `hook_trust_sync` as one fixed word: `not-enabled`, a known sync status, `timeout`, `skipped`, `failed`, `unknown` or `checker-missing`.
2. While polling any worker, the same wait seen on two polls in a row (so a prompt Orca answers itself, or one replaced by another, passes) stops the worker and passes the reviewer over: `codex_hook_review_pending` when Orca's reason names a hooks review prompt, or names no prompt and the last 40 lines of the worker's terminal output (`worker-read`, at most 10 s) show "Hooks need review"; else `reviewer_waits_for_input`. A start whose own `blockedReason` (top-level in a receipt, or in a failure's `error.data`) names a hooks review prompt is passed over the same way. The attempt records `waiting_on` (`hook-review` or `input`). Both statuses are passed over like `same_family`: the next reviewer runs and an earlier verdict is kept.
3. The sync runs as `python -I`, as the session-start hook runs it. A sync stopped for time or by an interrupt gets SIGTERM, on which the checker stops its app-server (killing one that ignores SIGTERM after 5 s), then, after it exits or 10 s, SIGKILL to its whole process group, reaped for at most 5 s (`REAP_TIMEOUT`); the start and the stop run under the runner's interrupt shield.

Unlike a check before the start, this acts on the prompt the worker actually shows, so it holds whichever home, Codex binary, runtime (host or WSL) or project configuration Orca launched it with. The cost: a worker is started and stopped (two polls, about 4 s) instead of never starting.

### Design history

The first candidate checked, before the start, the `status` of the home(s) the runner predicted Orca would use. Its two review passes returned 12 and 18 findings, most of one class: the prediction misses Orca's launch-time choices (a shared runtime home, an account falling back to the system home, a different user data path or WSL selection, an account switch after the check, the Codex binary and the worktree's project configuration Orca launches with, configuration Orca mirrors into a home at launch), and running a checker found in a home's plugin cache executed unvetted code. Fixing each instance would keep adding a model of Orca's internals; observing the prompt removes the class, so the pre-check was dropped.

Out of scope: the local paths above (no change needed), a dedicated folder workspace for reviewers, Codex `--dangerously-bypass-hook-trust` (Orca owns the launch arguments), other plugins' hooks.

## Risk

No new write path: `sync` is the existing consent-gated command (its own review covered `security-review` and `write-finality`), run only from the runner's own plugin tree; without consent it does nothing. Inputs the runner trusts: Orca's `worker-show`/`worker-read` JSON (only the presence of `agentWait` and a fixed pattern over its strings are used) and the checker's JSON (only its `status`, compared with a fixed list). Residual: an Orca build that reports no wait leaves the previous behavior (the reviewer times out); a hook review Orca reports without naming it and without the phrase in the last output lines is recorded as `reviewer_waits_for_input`; the default view carries no prompt identity, so a person answering one prompt between polls while an identical one appears reads as one wait (in a review nobody answers prompts, and the worker is parked either way); a checker suspended while its separate-session app-server runs keeps that server alive past the attempt (the runner holds no handle to it). Review runs through the extraction lane (`extraction_review_gate.sh`): one review, one challenge, and one delta pass for any later change.

## Acceptance

- B1. Codex worker → the sync runs before `worker-start` and is the only checker command; without consent it changes nothing and `hook_trust_sync` is `not-enabled`.
- B2. With consent the sync's status is recorded; free text, a failure or a missing checker is recorded as a fixed word, and the worker still starts.
- B3. A sync that hangs is stopped within its share of the working time, its process is gone, and the worker still starts; an attempt too short to stop a sync in time skips it.
- B4. A worker Orca reports parked on a hooks review prompt on two polls (by reason, or by its output when the reason names no prompt), or a start Orca reports blocked on it → stopped well before its deadline, `codex_hook_review_pending`, `waiting_on: hook-review`, and the next reviewer runs; the full record's `agentWait` is read too.
- B5. A worker parked on another named prompt → `reviewer_waits_for_input`, `waiting_on: input`, even when an earlier output line shows the hook heading.
- B6. A wait seen on one poll only, or a different wait on each poll, is not acted on.
- B7. Non-Codex workers run no sync.

## Verification

| Layer | Decision | Evidence |
| --- | --- | --- |
| Unit/integration | add | `skills/code-review/scripts/test_review_diff_acp.py` `OrcaHostTests`: the runner runs from a copied plugin tree whose `hooks/codex-hook-trust-sync.py` is a fake that logs its calls into the orca log and answers `sync` like the real one with and without consent; the fake `orca` reports a wait for a chosen agent (always, once or changing; `waitingOnHuman` by default, `agentWait` with `--full`), a start blocked on the hooks review, and answers `worker-read`. Cases B1–B7; B1–B5 red on the base tree, and the cases added for the round-2 and challenge findings red on the candidate each reviewed; the same-wait rule pinned by a mutation |
| Repository lanes | run | `make test` (three lanes); `check-ccl-skills.sh` with the private audit; `check_review_evidence_present.py` against `origin/main` |
| Host smoke | run | The checker's `sync --json` on this machine without consent (reports `disabled`) |
| Manual | not run | A real Orca worker stopped on the prompt was not reproduced: it needs a stale Codex home, which only a ccl-skills update creates, and `worker-show` needs a bound Run; the wait fields were read from Orca 1.4.284's CLI view code (`worker-agent-views.js`) and launch code |
