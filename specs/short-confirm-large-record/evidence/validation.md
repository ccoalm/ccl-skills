# One-line confirmation in partly read sessions

## Reproduction

A real Claude Code session had been asked to recheck a complete hand-back and repeated it in full. Replaying the session up to that stop through `proposed_next` gave the recheck without the confirmation offer. The current context held one 1.3 MB tool result with an image, so `context_complete` was false. The same replay with the fix gives the offer. A second session, under the reading limits, gets the offer before and after the fix. The replay script and transcripts are not committed.

The new test failed on the base for the Claude Code case only; the Codex control passed.

## Review pass

Reviewed commit `3cf229e629fe3a38cab31c7ea896405c6b6f8afa`. Four findings, two P2 and two P3.

- P2, a failed fallback read keeps the offer: not changed. A Claude Code transcript records no open repair, so a failed read hides none. The plan and the hook contract now say so.
- P2, a Codex transcript without a `session_meta` first record: not changed. All 3973 Codex session files on the test machine start with that record.
- P3, cover the total-size and record-count limits, and P3, check that the short reply is accepted: both added.

## Challenge pass

Reviewed commit `bba6473d784ea15d3ad8e20022f6dd0f243b0643`. Two findings, one P2 and one P3.

- P2, the Antigravity bridge gained the offer in partly read sessions although it may run headless: fixed. The exception needs `CLAUDE_CODE_ENTRYPOINT`, which the bridge removes.
- P3, array and oversized first records: both added.

## Delta pass

Reviewed `bba6473d784ea15d3ad8e20022f6dd0f243b0643..eeac2fb2081050c53eedb2225f34788e5531152c`. Two findings, one P2 and one P3, both about the new test: it set an empty entrypoint where the bridge removes the variable, and it dropped the `cli` case. Commit `1f90434e` corrects the test. No further external pass ran on that test-only change.

No pass reported a P0 or P1.

## Mutation checks

Each mutant ran in a disposable copy against the new test.

- Restoring the old condition, dropping the Codex condition, dropping the entrypoint condition, comparing the entrypoint with an empty string, and accepting only one Claude Code entrypoint each made the test fail.
- Accepting a first record that is not an object made the header cases fail.
- Removing the length check on the first record changed nothing: the bounded read already cuts such a record, and the cut JSON does not parse.

## Verification

- `python3 -B hooks/test_proposed_next.py` passed 182 tests at `1f90434e`.
- `make -k test` returned 0: 47 repository suites, 48 fast regression suites, both code-review groups and both abort probes. It started at `eeac2fb2`; the test-only commit `1f90434e` landed while it ran, and the changed suite was rerun after it.
- `check-ccl-skills.sh` passed with the public leakage scan. The private alias audit is pending: no alias profile is configured on this machine.
