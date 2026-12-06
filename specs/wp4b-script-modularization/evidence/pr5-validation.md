# WP-4b PR 5 validation

Base: `d232d6ba70072f67b80c9c866fa60fc23725ada5`. Implementation candidate:
`15680a82f12bb26282605087a287150135689f85`. The candidate diff against
the base is 164,308 bytes. Its SHA-256 is
`040d670a2ff318b086561324e57c191bc9cded8c4f85a002b914db0e752b2e0d`.

## Checker behavior and distribution

| Point | Run and observation |
| --- | --- |
| C1, C2 | Shell parity driver (not committed) and `cmp`, rc=0. Baseline and candidate stdout and stderr matched byte for byte, along with status, for the explicit clean root (0), omitted root (0), clean C-locale root (0), missing root (2), failed initial validation (1), public content finding (1), deferred route finding (1), and missing sync helper (2). Exported target fixtures were identical for both runs. The exported tree's success token remained interim. |
| C3, C4, C6 | `bash skills/skill-extraction-workflow/scripts/test_check_ccl_module_loading.sh`: baseline RED (rc=1, the unsplit checker certified a missing module with rc=0), candidate GREEN (rc=0). It uses an unrelated cwd and target, an explicit relative/absolute entry symlink chain, an empty Ruby option environment in the C locale, and decoy module paths. It checks ordered phase markers and refuses missing modules, an empty late module, linked modules, a linked library directory, and an over-limit link chain. The candidate passed with a linked temporary-directory path. |
| C3, C4, C6 | Disposable Python mutation driver (not committed), rc=0 overall. The loading test rejected all ten variants with rc=1: route the source to the judged tree, honor the caller's directory search, follow either link type, allow the ninth link hop, or omit any of the five modules. Restoring the candidate passed. |
| C5 | `npm ci`, `npm run build`, `npm test` and `npm run test:pack` in a clean candidate checkout returned rc=0. The package suite had 456 passes and three native macOS skips. All 16 pack tests passed. The tarball SHA-256 was `efa1f009d69c412ac03fc2a008006846ae4eddf7dd8830aa387fc754d8cbdc1f`. `npm install --offline --ignore-scripts --no-audit --no-fund` returned rc=0 for that exact local tarball. The installed entrypoint and all five modules matched the checkout. The installed command, reached through a mixed link chain from a foreign working directory, matched the baseline's output and rc=0 in the C locale against an explicit exported target. |
| C6 | Source comparison (Python driver, not committed), rc=0. The five moved bodies match the baseline byte for byte except for their separator blank lines. The retained suffix after the route block is byte-identical. The entrypoint shrank from 104,354 to 44,437 bytes. Module sizes range from 6,795 to 16,093 bytes. |
| Locale | `bash skills/skill-extraction-workflow/scripts/test_locale_independent_gates.sh`, rc=0. In disposable copies, removing the entrypoint's Ruby encoding setting or clearing it inside the leakage module each made the audit fail with rc=1. The new test recognizes the entrypoint as the source-only modules' pin owner and still checks every module for changes that drop the pin. |

The modules share the entrypoint's status variables and traps. They do not
relax verdicts or make a checked tree safe to execute if its original
target-local helpers are untrusted. Existing reference checks, semantic
sync, register checks, and terminal verdict remain in the entrypoint.
No business model, telemetry, interactive surface, or deployment changes.

## Local repository verification

- `make test`: rc=0 on `f323ce10`. After the review fixes,
  `make -j6 test`: rc=0 on `face918a` in a named checkout created with
  umask 022. The final delta from that commit is only the synthetic npm host
  fixture, which passed the focused host-smoke test and the complete package suite
  on `15680a82`. The full run covered 38 repository suites, 48 fast suites,
  11 and 10 review suites, and all three abort probes. An earlier run from the original worktree hit
  the existing bridge's mode assertion (0600 vs 0644). The two files were
  byte-identical and the focused assertion passed in the clean checkout.
  The fast lane's original standalone Ruby pin assumption also failed
  before the locale-test change above. No test was disabled.
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`:
  rc=0 on `face918a`, nine suites. The later npm test fixture change does not alter this lane.
- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`:
  rc=0 with the private process-retro alias audit, `alias_audit_ok` and
  `ccl_skill_check_clean_ok`.
- `git diff --check origin/main HEAD`,
  `python3 scripts/check-skill-count.py .`,
  `python3 scripts/check-public-sanitization.py .`,
  `python3 scripts/check-repo-hygiene.py .`, and the shared Git surface
  gate: rc=0.

## Independent review

The plan pass returned four findings on a 7,816-byte diff. The plan records
the dispositions before implementation. The pre-review self-check on the
implementation candidate covered path authority, ordering, shared traps,
early exits, fixture sensitivity, distribution, and scope. It found no new
permission, data, telemetry, or rollout behavior.

| Pass | Candidate | Diff bytes | Result |
| --- | --- | ---: | --- |
| `review_diff.py --mode review` (plan) | Plan-only working diff on `d232d6ba`, candidate digest `cf167ce2ed5f4932708a0196d7f447fd701cb1bb1624d25e6629cbbcbc6c0687` | 7,816 | rc=1, four findings addressed in the plan before implementation. |
| `extraction_review_gate.sh --mode review` | `f323ce103f8d3a6e7af7d0a0e7e7f6d89212e78d` | 156,099 | rc=1, one P2 and one P3 addressed below. |
| `extraction_review_gate.sh --mode challenge` | `15680a82f12bb26282605087a287150135689f85` | 164,308 | rc=1, two P2 findings dispositioned below. No P0 or P1. |

All conclusive passes used dsh (external), a DeepSeek-family reviewer.
The implementation review and challenge receipts identify the frozen
candidates. An initial plan review via `review_diff.py --mode review`
ended without a verdict (rc=2 after operator interruption). It is not
counted as review evidence.

The implementation review's P2 identified a packaging coverage gap despite a
successful manual installation smoke. The packed verifier now requires the
entrypoint and five modules independently of the generated inventory. Run
`node --test --test-name-pattern='requires checker asset' scripts/check-pack-suite.mjs`
inside the npm package: six RED cases (rc=1) before the fix and six GREEN
cases (rc=0) after it. Each removed both the file and inventory entry and
recomputed the inventory hash. The synthetic host fixture now stages the
checker closure and its owning skill entry. The focused
`node --test --test-name-pattern='host-smoke isolates' test/host-smoke.test.mjs`
returned rc=0.

The P3 was covered by checking missing and empty forms of the final module
without changing the diagnostics emitted by earlier phases. Bypassing the
last guard in a disposable copy passed the old loading suite (rc=0) and
failed the expanded loading suite (rc=1, the runner saw the wrong exit
status). Restoring the guard returned rc=0.

### Challenge dispositions

- **Target-local leak helpers.** The trust observation is correct for an
  untrusted target, but it is not a regression. `git show` on the base
  and the current source show the same target-local invocations of
  `validate-skill.sh`, `check-evidence-card-leak.sh`, and
  `generic-r0-leak-scan.sh`. PR 5 preserves these calls and the trusted
  target contract. It does not change which installation owns a check's
  helper. Moving these helpers is a separate trust-boundary change, not
  part of the sourced-module split.
- **Packed helper files.** The independent pack checks pin the entrypoint
  and five new sourced dependencies. They do not claim a complete manifest
  of legacy helper dependencies. The exact candidate archive contains the
  three named helpers via the existing tracked-asset rule. A disposable
  copy with only the packaged copies moved aside still ran against the
  same external root with rc=0 and identical output. It used the helpers
  from that root, so omitting the packaged copies does not break every
  external-root invocation. Expanding the verified legacy inventory is
  outside this slice.

Only validation records and verbatim receipts follow the challenged
commit. No post-challenge implementation delta.
