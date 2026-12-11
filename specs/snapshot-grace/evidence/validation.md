# Validation — snapshot-grace (0.20.1)

## Dual-track gate summary

### Review pass
- Reviewed commit: `d29927f9674a3f2088c87a41657de66e9ef52259` (`specs/snapshot-grace/evidence/round1-review.json`, Codex `gpt-6.2-sol`)
- Findings: 10 total (0 P0 / 1 P1 / 6 P2 / 3 P3)
- R0 evidence: `alias_audit_ok` (`ccl_skill_check_clean_ok`)
- Dispositions:
  - P1 (`Verify snapshot ownership before recursive deletion` in `packages/ccl-skills-npm/src/claude-adapter.ts`): source-refuted — `~/.claude/ccl-skills-npm` is the package's exclusive managed root verified by `assertExclusiveRoot`, which `uninstall` already removes wholesale via `rmSync`; user backups inside `snapshots/` under a 64-character hex name are outside the exclusive managed-root contract, and non-hex names, regular files, and symlinks remain untouched.

### Challenge pass
- Reviewed commit: `d29927f9674a3f2088c87a41657de66e9ef52259` (`specs/snapshot-grace/evidence/round2-challenge.json`, Codex `gpt-6.2-sol`)
- Findings: 9 total (0 P0 / 0 P1 / 8 P2 / 1 P3)
- R0 evidence: `alias_audit_ok` (`ccl_skill_check_clean_ok`)
- Gate-fireability applicability: yes — serializes multi-lane Stop claims in `hooks/host-input.py` and Claude snapshot pruning in `packages/ccl-skills-npm/src/claude-adapter.ts`; Item 9 exercised: `specs/snapshot-grace/evidence/round2-challenge.json`
- Dispositions: no P0/P1 findings; P2/P3 corner cases (concurrent fresh-home install-vs-uninstall, suspended hook lock holders bounded by the 5-second host timeout, same-version cleanup retries, and dead-owner lock file removal) deferred as bounded operational tradeoffs consistent with existing adapters.

### Post-review delta
- Only non-executable evidence records under `specs/snapshot-grace/evidence/` changed after `d29927f9674a3f2088c87a41657de66e9ef52259`.

### Behavioral evidence
- Status: `RED-baseline`
- Artifact + outcome: `packages/ccl-skills-npm/test/host-adapters.test.mjs` and `hooks/test_proposed_next.py` (`test_concurrent_same_turn_stops_emit_exactly_one_block`) · symlinked `.retired.json` ledger, concurrent `ccl-skills-npm.lock` contention, and preempted concurrent same-turn Stop claims · failed before the fixes (symlinked ledger expired snapshots early, contended Claude update exited `0`, and preempted concurrent same-turn Stops emitted 2 blocks in CI and local deterministic reproduction) and passed after `c726f4f3` and `d29927f9`.

## Local checks

- `python3 hooks/test_proposed_next.py`: 152 passed.
- `python3 hooks/test_host_input.py`: 48 passed.
- `python3 hooks/test_agy_bridge.py`: 74 passed.
- `python3 hooks/test_hook_field_reads.py`: 576 passed.
- `python3 hooks/test_hook_remaining_field_reads.py`: 532 passed.
- `bash scripts/create-github-release.sh notes ccl-skills-v0.20.1`: `specs/snapshot-grace/release-notes-0.20.1.md`.
