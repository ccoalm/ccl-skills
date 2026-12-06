# WP-4b PR 4c validation

Base `8af5907d19801fcad9f5a64ea466f6c6a20d77be`. Implementation candidate
`98f1e22cc93cc6663cd46eab4e28b11b95b8838f`.

## Acceptance evidence

| Point | Check and observation |
| --- | --- |
| F1 | A Python comparison (not committed) against `git show 8af5907d:skills/code-review/scripts/review_gate.py` returned rc=0. Line 43 (38 bytes) and lines 644–1555 (35,686 bytes) match the two ranges in `review_gate_wording.py` exactly. Removing the added registry entry leaves the baseline minus only those ranges and their separator. `main()`, parsing, loader and result paths are byte-identical. The entry shrank from 92,831 to 57,949 bytes, and the part is 35,973 bytes. |
| F1 | The extracted `controller_parts_probe` (scratch driver, not committed) returned rc=1 on the baseline because the registry lacked the new part, and rc=0 on the candidate under Python 3.12.13 and 3.14.5. Putting a second definition of `_wording_only_error` in the controller in a disposable copy returned rc=1 at the duplicate-binding assertion. |
| F2, F3 | `bash skills/code-review/scripts/test_review_gate.sh` and `bash skills/code-review/scripts/test_review_client_order.sh` returned rc=0 on both trees, with identical check labels and counts (339 and 92). Proof coverage includes punctuation, token replacement, quoted paths, base-derived packets, malformed or stale proof, forbidden Markdown scope, unsafe file inputs and tracked-chain refusal. The refusal cases check the reason and that no reviewer started. |
| F4 | The extracted `controller_part_install_probe` (scratch driver, not committed) returned rc=0 on Python 3.12.13 and 3.14.5. It exercised the 10 broken-part variants across all eight parts, missing-part concern output, redaction refusal, and all-part rollback on last-part evaluation failure. The controller suite's open-once source scan and the receipt suite's one-writer inspection include the new part through the registry. |
| F5 | `npm ci`, `npm test`, `npm run test:pack`, and `npm pack` in a clean committed checkout returned rc=0. The package tests had 456 passes and 3 macOS-only skips on Linux; the pack tests had 10 passes. Both shipped source files matched the checkout. From the extracted tarball, `review_gate.py --help`, six `--print-required-concerns` cases, positive proof output and stale-proof refusal matched the base byte for byte under both Python versions (scratch smoke, not committed, rc=0). |

## Repository checks

- `bash skills/code-review/scripts/test_review_diff.sh` and
  `bash skills/code-review/scripts/test_code_review_identity.sh`: rc=0.
- `python3 skills/code-review/scripts/test_review_receipt.py`: 27 tests,
  rc=0 on both trees. `python3 -m pytest -q scripts/test_check_repo_hygiene.py`:
  15 tests and 59 subtests, rc=0 on both Git checkouts.
  The archive had no Git metadata, so the first baseline
  `python3 -m pytest -q scripts/test_check_repo_hygiene.py` run there
  returned rc=1. The Git checkout rerun supplied the missing metadata.
- `python3 -m pytest -q hooks/test_skill_loading.py -k HazardHelper`:
  4 tests, rc=0 on both trees. `python3 scripts/check-repo-hygiene.py .`,
  `python3 scripts/check-skill-count.py .`, and
  `git diff --check origin/main`: rc=0 on the candidate.
- `make test`: rc=0 on the implementation candidate in a checkout made
  under umask 022 with Python 3.12.3 and its test dependencies. Repository
  gates (38 suites), fast regressions (47 suites), code-review shards
  (11 and 10 suites) and all three abort-leak probes passed. The private R0
  scan produced `alias_audit_ok` and `ccl_skill_check_clean_ok`.
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`:
  rc=0, 9 suites, with the full base SHA in `CCL_SKILL_BASE_REF` and
  `R0_BASE`. With the same base named as `origin/main`, the first run
  returned rc=1 because the domain-scan fixture clones the local feature
  branch and does not inherit its source remote's tracking ref.

The quality checks cover the moved bounded reads, refusal boundary and
packaging. No new business model, deployment, UI or telemetry is involved.
The controller does one additional bounded sibling read. Staged chains
frozen against the old controller digest have to restart. PR 5 is out of
scope.

## Independent review

All conclusive passes used dsh, an independent DeepSeek-family reviewer
on the local runner. The base was checked with
`git ls-remote origin refs/heads/main`. Each packet was measured from a
clean committed tree with `git diff --no-ext-diff --no-textconv origin/main`.

| Pass | Candidate | Diff bytes | Result |
| --- | --- | ---: | --- |
| `review_diff.py --mode review` | `b5dcf05676973b63c06b0d7cc028c3962d67636b` | 5,238 | rc=1, two P2 and one P3 plan findings. The plan records dispositions. |
| `extraction_review_gate.sh --mode review` | `98f1e22cc93cc6663cd46eab4e28b11b95b8838f` | 90,997 | rc=0, no findings. |
| `extraction_review_gate.sh --mode challenge` | `98f1e22cc93cc6663cd46eab4e28b11b95b8838f` | 90,997 | rc=0, no findings. |

The implementation packets were identical, with diff SHA-256
`e383dd3891bb870ce7a55361e2ab4dd0bbb4c55bf460513834d882380880a91b`.
The receipts' candidate digest is
`ccad3b25a2a97c224cf50d8187839737c8d78cc31789ae3dfafc80e448c2d35d`.
The validation and receipt files do not change the reviewed implementation,
tests, plan, or status row. No post-challenge implementation delta.

An initial plan pass and a short dsh retry of `review_diff.py --mode review`
both returned rc=2 without a verdict. A later dsh run completed against
the same plan. An initial implementation `extraction_review_gate.sh --mode review`
returned rc=2 with `turn_incomplete` after a disallowed tool call.
The rerun used the same candidate and enforced the same read-only boundary.
Only the three conclusive receipts are archived under [reviews](reviews/).
