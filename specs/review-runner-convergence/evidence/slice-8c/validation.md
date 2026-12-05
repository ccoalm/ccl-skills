# Slice 8c validation

Slice 8c of `../../plan.md`, planned in `../../slice-8c.md`: Kimi packet input
through its adapter, and the last packet wrapper deleted.

## Probes of the real CLI

`acp_probe.py` (not committed) drove Kimi Code 2.7.2 (`kimi acp`) against the
configured model with the adapter's private home; results are in
`slice-8c.md` (Kimi Code 2.7.2, probed on this host). The record's
`usage.record` `model` was the alias key (`kimi-code/k3.1-pro`), not the
model id the alias selects (`k3.1-pro`).

## Plan review

`plan-review.json`: `review_diff.py --mode review` on `33d8eab8` against
`580245a8`, Codex, 28 findings (7 P1, 17 P2, 4 P3), 248 s. Each was checked
against `kimi_review.sh`, `parse_cli_review.py`, `review_diff_acp.py` and the
adapter on `580245a8`, and finding 8 against the probe record. The adopted
changes are listed in `slice-8c.md` (Changes from the plan review).

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | an allowlist a release ignores lets the first packet turn read files before any audit | adopted: canary turn audited before the packet (`kimi_tool_capability_unverified`) |
| 1 | a missing or `null` tool snapshot, or an orphan `tool.result`, would pass | adopted: a snapshot after every step, an empty list; `tool.result` a violation |
| 2 | `turn.prompt` may be recorded on receipt while the request is cut later | adopted in part: the first user context message must equal the prompt too, compaction or truncation records are unreadable. Not adopted: a receipt echo. What happens after the history is built is not recorded; the cap is about 70,000 tokens against a 1,048,576-token configured context, and the probe's 270,106-byte prompt was answered from its last line |
| 3 | a text step after the completion markers would be taken as the verdict | adopted: the records end in the last `step.end`, `turn.ended`, `prompt.completed` |
| 4 | a finding in one step and a passing JSON in a later one would pass | adopted: the answer is every step's text, checked against the ACP stream |
| 5 | a finding streamed before a failure is lost when no record is written | adopted: the packet transport keeps every streamed chunk on every outcome |
| 6 | a timeout after the prompt falls back although the turn cannot be audited | adopted: record read on timeout; none or unreadable is `transport_unverifiable` |
| 7 | messages after the `end_turn` response are never read | adopted: read until exit within the grace |
| 8 | `usage.record.model` may name the model id, not the alias | rejected: the real record names the alias key (above); the launched model is the session's reported alias |
| 9 | repeated keys in a record line | adopted: strict parsing |
| 10 | the session id interpolated into a glob, the record opened through a link | adopted: plain-token id, literal directory listing, no-follow open |
| 11 | a relocated `credentials` link to an unrelated directory is linked | rejected: the user's own home under the plan's threat model; the daily adapter links the same way and the verdict is unaffected |
| 12 | a credential directory created in the run is discarded, modes loosened in the run | adopted for the created directory (`kimi_credential_dir_created`, `binding_mismatch`); rejected for modes (threat model) |
| 13 | `~/.kimi-code/bin` and `KIMI_BIN` layouts dropped | adopted: kept |
| 14 | a CLI without `acp` exits before `initialize` and is retried, not fallen back | adopted: `kimi_acp_unsupported`, `capability_missing`, cascade |
| 15 | a mistyped config table raises `TypeError` out of the attempt | adopted: `kimi_config_unreadable` |
| 16 | a quoted top-level key fails the daily config filter | rejected: it refuses with `kimi_config_unreadable` (cascade), never a wrong verdict; the shared filter also serves Codex and the daily path, outside this slice |
| 17 | ACP teardown can outlast the controller's headroom | adopted: a teardown reserve inside the turn's budget |
| 18 | `max_tokens` or `cancelled` would be retried as a failed run | adopted: a typed `turn_incomplete` |
| 19 | a signal after `end_turn` would still pass | adopted: the agent's own exit status kept apart from the ACP result |
| 20 | `-32000` together with the OAuth refresh-lock message would skip the host retry | adopted: the lock message decides first |
| 21 | the stderr quota pattern on a startup error | adopted: stderr classifies only a failed `session/prompt` |
| 22 | an unknown failure becomes retryable `local_tool_failure` | adopted: `unknown_client_failure`, no further turn |
| 23 | exit 75 no longer falls back | adopted: `kimi_retryable_failure`, `provider_unavailable`, cascade |
| 24 | "before any process" conflicts with the verifier running first | adopted: no Kimi process |
| 25 | the coverage case should reach the controller's concern check | adopted: a schema-valid proper subset |
| 26 | A18 is not RED on the baseline | adopted: `pass-existing` |
| 27 | the `mismatch` fixture and the stub-only fixture-reuse contract cannot map onto the fake | adopted: retired, not mapped |
