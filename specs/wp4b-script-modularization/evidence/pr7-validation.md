# WP-4b PR 7 validation

Base: `74b2ad20a1afe26c4145bb3e0c8c7963175fbaac`.

## Pre-review self-check

The shell registration stays unchanged. The new scanner only classifies
command text and records typed verdicts. The entrypoint still prioritizes
direct default-branch advancement over grant decisions. The grant module
keeps the prompt hook's lock, epoch checks, atomic consume, batch re-arm,
and exit trap in the same shell. No new network or authenticated inputs
are used. Missing jq or Git is handled before module loading. Missing
modules return an invocation error before any classification or grant use.

A byte comparison against the base (not committed) matched the moved
scanner and grant ranges, the existing messages, and the retained
entrypoint blocks. The 18-case differential replay (not committed)
matched stdout, stderr, exit status, and grant-file state. Cases include
feature push, default-branch denial, one-shot and batch consumption,
epoch mismatch, missing jq/Git, and verdict-tempfile failure.

Before the split, `bash hooks/test_guard_merge_authorization.sh` returned
rc=1 at all eight module-loss and malformed-module assertions. The same
suite after the split returned rc=0 with 515 checks.
`python3 hooks/test_agy_bridge.py CommandTests` passed (rc=0).
`bash scripts/test_install_opencode_skill_migration.sh` passed (rc=0),
including the guard invocation from the installed layout.
`python3 scripts/test_select_affected_tests.py` returned rc=1 before the
selector update and rc=0 afterward. The focused OpenCode override test
returned rc=1 before the closure check and rc=0 afterward. It exercises
a padded CRLF marker, individual and total sibling loss, and a legacy
monolith. Source files and comparison fixtures contain no live grant
state or real merge commands executed against a platform.

The technical plan and hook contract were read back for clarity against
the source, including the installation error and rollback boundaries.

## Reviewed candidate and installation

Implementation: `15fac6011f75c3abb73fd4486cca1c8d127cde1b`. The full
implementation diff was 135,849 bytes. The plan-only review used a
5,781-byte diff and its five dispositions are in the plan. Review and
challenge via `review_diff.py` returned rc=0 with no findings on the same
implementation commit (Claude Sonnet, external, Orca advisory results).
The landing gate also requires a local controller receipt.

- `make npm-test`: rc=0, 459 passed, three platform skips.
- `make npm-pack-verify`: rc=0, 23 passed, including entrypoint and module
  omission checks against an updated package inventory.
- `make npm-host-smoke`: rc=0 on the isolated four-host smoke, using
  OpenCode 1.19.6 (external).
- `npm run build` and `node scripts/pack-artifact.mjs` in the package:
  rc=0 for the clean implementation commit. The archive SHA-256 was
  `32c46e0d8eca4440316514ed89b144aec45e2c4d12f6b6340fe3eb067e6fcfcd`.
  `npm install --offline --ignore-scripts --no-audit --no-fund` returned
  rc=0 on that archive. All three installed hook files matched the source
  bytes and the 18-case differential replay (not committed) returned rc=0
  from the installed guard.
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`:
  rc=0, nine suites.

## Local verification environment

Three earlier full runs returned rc=2. A Make command-line job override
propagated to the nested selector fixture. Using an environment prefix
cleared that assertion, but exposed the original checkout's bridge file
mode (0600 rather than 0644). An isolated checkout with umask 022 passed
the bridge mode assertion. The shared Git surface check also requires a
branch name, so the verification checkout uses a named branch at the
reviewed implementation commit. No assertions or executable files were
changed to resolve these environment failures.

`CCL_BROAD_TEST_REASON=repo-required SUITE_JOBS=4 make -j4 test` returned
rc=0 on the named checkout. It passed 38 repository suites, 48 fast
regression suites, both review shards, and all three abort-leak probes.
The field-read suites matched 576 original and 532 remaining fixture
cases. `python3 scripts/test_check_skill_count.py` and
`python3 scripts/check-skill-count.py .` both returned rc=0.

## Physical entrypoint resolution

A local review identified a relative link whose target contains `..`
after a symlinked directory. When both the logical and physical parents
exist, Bash's logical `cd` can choose the wrong module directory.
A disposable probe (not committed) returned rc=2 before the fix and
rc=0 with physical `cd`. The guard suite exercises both a simple
relative alias and the alias with two distinct parent paths.

Against the initial guard, `bash hooks/test_guard_merge_authorization.sh`
returned rc=1 with only the physical-parent case failing. With the fix
it returned rc=0 with 516 checks. The 18-case supplemental replay
(not committed) still matched the original behavior. The checked-in
guard, bridge and field-read suites are the maintained regression tests.

## Formal review on the fixed runtime

Fixed implementation: `e1b89783d66ab53ae55f6a6d665cb7c8ce35a8ad`.
The source and test diff was 126,330 bytes. The complete diff plus
unchanged host excerpts sent to each controller run was 147,525 bytes.
Both formal receipts bind to candidate SHA-256
`7fc13520ca21bc366beb3fb687f3da099e1a6bf026a775c0b51295c7324022a9`.

`review_gate.sh --mode review` returned rc=0 with no findings.
`review_gate.sh --mode challenge` returned rc=0 with one P2 evidence
finding and no code finding. The earlier Orca receipts reviewed the
initial implementation only, and are labeled advisory. The formal
receipts cover the fixed implementation, including physical directory
resolution. The supplemental replay is not a checked-in test. This
resolution changes only evidence, so there is no subsequent code delta
to review.

The clean fixed implementation archive from `npm run build` and
`node scripts/pack-artifact.mjs` verified and packed (rc=0).
Its SHA-256 was
`edda3aa104660ec57fd1d3e3bf6818142dd36a97dac73cc2aa2941c6166ac650`.
Offline installation returned rc=0, all three installed hook files matched
the build source, and the 18-case replay (not committed) matched again.

`make npm-test`, `make npm-pack-verify`, and `make npm-host-smoke`
again returned rc=0. The heavy lane returned rc=0 with nine suites after
rerunning with `gc.autoDetach=false` (external Git configuration).
The first heavy run returned rc=1 during disposable fixture cleanup
after its assertions had passed. That fixture's remaining Git log
showed concurrent repacking. No repository test was changed or skipped.

`CCL_BROAD_TEST_REASON=repo-required SUITE_JOBS=4 make -j4 test` returned
rc=0 again on the fixed implementation in a clean named checkout.
The run covered 38 repository suites, 48 fast regression suites,
both code-review shards, all three abort-leak probes, and both
field-read differential suites.
