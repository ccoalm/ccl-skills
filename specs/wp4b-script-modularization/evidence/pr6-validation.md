# WP-4b PR 6 validation

Base: `7835db8b8db1ed74723782057e1a8d915fca9a75`.
Initial implementation: `e585783b406844ba9a35a0a201a1255f53f3baee`.
Final implementation: `1d103fc04c40cae624675c1ab31cb760a743ce1e`.
Its 130,684-byte diff has SHA-256
`7f89f16c75279078f5e7d12597b93b352931cfe5b4cf0b4c7d256bc914efe2f6`.

## Behavior and distribution

- The entrypoint moves from 97,717 to 61,479 bytes. The three extracted bodies match the corresponding source slices byte for byte, excluding separator blank lines. The executable paths and hook bindings remain unchanged.
- `python3 hooks/test_host_input.py StandaloneHostInputTests` is RED on the monolith (rc=1, three missing-sibling assertions see a successful parse) and GREEN after the split (rc=0). A disposable loader mutation walk (not committed) rejects unresolved entrypoint paths, by-name import, and bytecode writes beside the runtime. The unchanged control passes.
- The differential driver (not committed) compares separate stdout, stderr and exit status on 28 synthetic cases through the baseline, checkout and offline-installed exact tarball. One strict owner-dispatch denial embeds the absolute installation root. The driver asserts and normalizes that one prefix only. Among the cases, an incomplete delivery after completed Codex code-mode actions blocks, a redundant permission question gets a decision recheck, and unexecuted tool-script text is not edit evidence.
- `python3 hooks/test_host_input.py`, `python3 hooks/test_skill_loading.py`, `python3 hooks/test_proposed_next.py`, and `bash hooks/test_headless_background_stop.sh`: rc=0. The runs cover 43, 63, 94 and 30 cases respectively.
- `python3 scripts/test_install_gates_runtime.py`, `bash scripts/test_install_opencode_skill_migration.sh`, `python3 scripts/test_install_status.py`, and `python3 scripts/test_select_affected_tests.py`: rc=0. The install tests reach the actual runtimes in disposable repositories.
- `make npm-test` and `make npm-pack-verify`: rc=0. The package suite had 458 passes and three platform skips. All 20 pack tests passed, including four tests that omit the entrypoint or one sibling from the asset and manifest. The installed normalizer files match the checkout.
- `make npm-host-smoke`: rc=0 with OpenCode 1.19.6 (external) in the isolated smoke. The baseline smoke with OpenCode 2.4.4 (external) returns a configuration-source array from `opencode debug config` instead of the object the smoke asserts. The host lifecycle suite's contract was not weakened.

## Repository and landing evidence

- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`: rc=0, nine suites.
- `make -j4 test` with `SUITE_JOBS=4`: rc=0 on `1d103fc0`. It ran 38 repository suites, 48 fast suites, review shards of 11 and 10 suites, and all three abort-leak probes. The named verification checkout used tracked file modes and the declared dependencies from `requirements-test.txt`.
- The first full and npm runs on `1d103fc0` (rc=2 each) used a local `077` umask. It masked a repository test's intentionally non-private directory and changed modes of npm test fixtures. With `umask 022`, the affected tests passed and both full commands returned rc=0. No test was disabled.

## Review and fixes

| Pass | Candidate | Bytes | Result |
| --- | --- | ---: | --- |
| `review_diff.py --mode review` (plan) | Plan-only working diff on `7835db8b` | 6,806 | rc=1. Five findings dispositioned in the plan before implementation. |
| `extraction_review_gate.sh --mode review` | `e585783b406844ba9a35a0a201a1255f53f3baee` | 122,468 | rc=1. One P1 and one P2. |
| `extraction_review_gate.sh --mode challenge` | `2714de90a39371e9385aed11c1fa8084ec214e9e` | 129,493 | rc=1. One P2, addressed below. |
| `extraction_review_gate.sh --mode review` (delta) | `1d103fc04c40cae624675c1ab31cb760a743ce1e` vs. `2714de90` | 5,022 | rc=0, no findings. |

The first implementation review attempt ended inconclusive (rc=2,
`reviewer_timeout`). The retry covered the unchanged implementation diff
and returned the conclusions above. The exact initial implementation diff
SHA-256 was `41cc618faab8d28a7f9600edb05c650dc5d1248c0dd8ca0beca88b9eb440eb6e`.

- P1 fixed in `2714de90a39371e9385aed11c1fa8084ec214e9e`. The
  installer now refuses differing contents at each new sibling path
  before target writes unless its own receipt records a previous install.
  It preserves resumability for identical bytes. A copied split
  entrypoint is not an installer receipt. The focused collision cases in
  `python3 scripts/test_install_gates_runtime.py` were RED (rc=1) on the
  reviewed candidate and GREEN (rc=0) after the fix. A
  disposable guard-removal probe (not committed) makes all three collision
  cases and the copied-entrypoint case fail. Restoring the guard passes.
  The without-scaffolding reinstallation control still refreshes owned
  modules.
- P2 fixed in the same candidate. The split layout marker is recognized
  with LF or CRLF endings. Running `node --test --test-name-pattern='CRLF split override' test/host-adapters.test.mjs`
  from the npm package returned rc=1 (wrongly installed the partial
  override) before the fix and rc=0 after rebuild. It also verifies a
  complete CRLF override installs its sibling.

### Challenge and delta

Earlier challenge attempts with `extraction_review_gate.sh --mode challenge`
returned rc=2 without a verdict because of reviewer timeouts or unavailable
provider access. The conclusive challenge covered the unchanged diff with
SHA-256 `4ace8e2dc9f78c86b8a554923f993efa1917785ce42839e1ba889b09d0997e5a`.
The post-challenge delta SHA-256 is
`813ed9c1517fdb3c3fa48018d8ace773c845dd1313015c163101c165a11357c8`.

The challenge found that a valid Python comment with surrounding
horizontal whitespace evaded split detection. The override adapter now
accepts leading and trailing spaces and tabs on that exact marker line.
`node --test --test-name-pattern='split override closure' test/host-adapters.test.mjs`
in the npm package was RED (rc=1, a partial padded override was installed)
and GREEN after rebuilding with the fix (rc=0). A complete padded override
copies the same sibling bytes. The CRLF and legacy controls still pass.

The final installer follow-up requires a byte-for-byte receipt match.
`python3 scripts/test_install_gates_runtime.py InstalledRuntimeTests.test_receipt_must_match_in_full`
was RED (rc=1, a pre-existing sibling was incorrectly considered owned)
on the challenge candidate and is GREEN after the fix. The broader
installer suite has 12 passing cases. A disposable target with matching
sibling bytes and no receipt can resume installation (rc=0). A foreign
receipt is refused before writes (rc=1). The renamed first-install test
makes the protected behavior explicit.

The rebuilt clean tarball for `1d103fc04c40cae624675c1ab31cb760a743ce1e`
has SHA-256 `9d47862b9762470a48ac428125ea27cb763e42ce0f43fb67a654671a83e1a64b`.
`npm run build` followed by `make npm-pack-verify` returned rc=0.
`npm install --offline --ignore-scripts --no-audit --no-fund` returned rc=0
on the exact archive. Its embedded source metadata names the commit above,
and all four normalizer files match the checkout. The 28-case differential
replay returned rc=0. Median times in the paired synthetic run were
182/180 ms for path normalization, 178/175 ms for transcript parsing,
and 203/193 ms for the Stop wrapper (base/candidate). These local timings
do not establish a latency budget.
