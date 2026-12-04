# Slice 7 validation

Slice 7 of `../../plan.md`, planned in `../../slice-7.md`: Codex packet
input through its adapter, and `codex_review.sh` deleted.

## Plan review

`plan-review.json`: `review_diff.py --mode review` on `366e0daa` against
`0bf4315a`, Codex (`gpt-6.2-sol`), 18 findings (7 P1, 11 P2). Each was
checked against the baseline code before its disposition; all 18 hold and
are adopted into `slice-7.md`.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | the adapter drops a selected Codex profile and may send the packet to the top-level provider | adopted: the snapshot resolves the profile as the wrapper did, for both runners (A11) |
| 1 | the adapter's line filter misreads quoted keys and a `[model_providers]` table | adopted: the snapshot reads the config as TOML (A11) |
| 2 | a finding in an earlier `agent_message` before a failure is lost | adopted: every `agent_message` text feeds the concern evidence (A8) |
| 3 | `_events()` skips malformed lines, so a damaged stream with a clean completion would pass | adopted: a packet stream must be all JSON objects (A7) |
| 4 | dropped events must stop fallback, not just fail | adopted: `transport_unverifiable`, not cascade, checked through the controller (A7) |
| 5 | probes, verifier and teardown sit outside the total deadline | adopted: one deadline for every step (A13) |
| 6 | `exec --disable hooks --help` is an independent check | adopted: both probes stay (A3) |
| 7 | a failed or malformed `mcp list` must refuse | adopted (A4) |
| 8 | byte-exact delivery of a large packet | adopted: the prompt is bytes end to end (A17) |
| 9 | `--challenge-classes` must not override the profile's focus | adopted: not passed, as in the wrapper with a profile |
| 10 | the attempt's effective exit code and `wrapper_exit_code` | adopted: 0 only for `passed`/`findings` (A8) |
| 11 | streams of timed-out and interrupted runs, and exit 129 | adopted (A10) |
| 12 | quota stated only in `turn.failed.error.message` | adopted (A10) |
| 13 | a signal between the child's start and its wait, and during the reap | adopted: `run_child` defers interrupts around the start and shields the reap (A14) |
| 14 | setup failures raise instead of returning a result | adopted (A14b) |
| 15 | an owner the profile names but the handoff omits | adopted: the verifier runs on every attempt (A12) |
| 16 | host retry through the controller, and EPERM after an event stays terminal | adopted (A10b) |
| 17 | harnesses must copy the adapter's transitive dependency | adopted, with controls (A19) |
