# WP-4b PR 8 validation

Base `d8b130559deee9a6068ce3717fdd0f6f487cbf1a`. Source candidate
`a168e43a`, with the register row in `c17d6b8d`.

## Pre-review self-check

All 38 baseline function ASTs match the candidate, including moved
functions, CLI argument handling, result formatting, and failure precedence.
The runtime modules have no imports from each other. The entrypoint selects
them by physical path. Its path-loading facade still exposes each attribute
required by the controller and the Claude adapter. The only new runtime
failure path is installation admission. It refuses missing or broken modules
before inspecting the capture, and writes no verdict.

No new access, credentials, mutation, concurrency, or persistent business
state is introduced. The install needs the three files together. The npm
verifier now checks the required set even when the generated inventory
omits a file. The Claude calibration fingerprint binds that same set on
the bundled path. Rollback reinstalls the full previous snapshot.

The baseline/parser CLI replay (not committed) matched exit code and output
across 45 synthetic cases. Four baseline Python exceptions also matched
in class and message, excluding traceback locations. The standalone shell
suite failed four new assertions with the monolith (rc=1), then passed
with both modules (rc=0), including the alias and search-path decoy.

The slot is a maintenance change. It reduces the source that must be read
to inspect one policy, but does not claim measured agent performance or a
change to review behavior.

## Implementation review and fixes

Claude (external) reviewed `082e15e1` through
`extraction_review_gate.sh --mode review`. It returned rc=1 with two P3
findings. Both were confirmed.

- The calibration receipt now binds both sibling hashes for relocated
  complete parsers and resolves the default path before comparing it.
  An independent validator still uses its single-file hash. The relocated
  test failed with the old fingerprint (rc=1). The four focused Claude
  calibration tests passed afterward (rc=0).
- The decoy check now path-loads the parser in process from a foreign
  directory. In a disposable copy, replacing the loader with a plain
  import produced the decoy assertion (rc=1) even with bytecode disabled.
  `bash skills/code-review/scripts/test_parse_probe_result.sh` on the
  unmutated candidate passed (rc=0).

The correction is in `c1e58d4f`. The production parser modules did not
change after the initial review. The fix adds no provider action, changes
no parser verdict, and updates the scope and coverage of calibration and
the loader regression. The source register carries the correction in
the same round as its test change.

The first `make npm-test` failed (rc=2) because the synthetic host-smoke
checkout did not copy the three required parser files. That fixture now
copies all three and leaves its assertions unchanged. Its focused
`node --test test/host-smoke.test.mjs` passed (rc=0, two tests).
The earlier challenge was interrupted (rc=2) when this fix became necessary.

## Verified candidate

Claude challenge via `extraction_review_gate.sh --mode challenge` passed
on `42323308` (rc=0, no findings). The reviewed diff was 103,001 bytes.
Only review and validation records follow this candidate.

- `CCL_BROAD_TEST_REASON=repo-required SUITE_JOBS=4 make -j4 test`
  (rc=0): 38 repository suites, 48 fast suites, both review shards and
  three abort-leak probes. The init matrix matched 405 cases and retained
  seven killing mutations.
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`
  (rc=0): nine suites.
- `make npm-test` (rc=0): 459 passed, three platform skips.
  `make npm-pack-verify` (rc=0): 26 passed.
- `npm run build` and `node scripts/pack-artifact.mjs` (rc=0) produced
  a clean archive pinned to the candidate. SHA-256
  `d5da5a8b65054d704d78bde8c68ce7ea7e7c22012a642250371ef8c86956fae7`.
  `npm install --offline --ignore-scripts --no-audit --no-fund` (rc=0):
  all three installed files matched, and the 45-case replay (not
  committed) matched both source executions (rc=0).
- `check-ccl-skills.sh` (rc=0) reported `alias_audit_ok`.
  `python3 scripts/check-skill-count.py .` (rc=0) verified 33 skills.

Single-run init matrix medians were 1.83 s before and 3.87 s after
(three interleaved local runs). CLI subprocess medians were 149 ms at
baseline and 142 ms from the checkout under the same load. The matrix
recompiles the split modules per namespace; no startup speedup is claimed.
