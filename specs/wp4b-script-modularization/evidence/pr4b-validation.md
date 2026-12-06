# WP-4b PR 4b validation

The candidate is `647a4f9e`, based on `9b1795c2`. The three ranges in
the PR 4b plan total 45,779 bytes. Comparing each range in
`git show 9b1795c2:skills/code-review/scripts/review_gate.py` with
`review_gate_profile.py` found each once and byte-identical (Python check,
rc=0). The entry file went from 138,095 bytes to 92,831. The registered
profile part is 45,976 bytes including its header and future import.

## Review packets

Each pass used a committed tree with no untracked files. The packet size is
the length of `git diff --no-ext-diff --no-textconv` against the base.
The landing target was checked with `git ls-remote origin refs/heads/main`.
All three conclusive receipts are verbatim in the adjacent reviews directory.

| Command | Candidate | Bytes | Outcome |
| --- | --- | ---: | --- |
| `review_diff.py --mode review` | ca643184 | 5,149 | Kimi, rc=1, three P2 plan findings. The plan records all dispositions. The tests exercise missing parts and a missing helper, and the packed CLI and probes run on two Python versions. |
| `extraction_review_gate.sh --mode review` | 647a4f9e | 116,202 | Kimi, rc=0, passed with zero findings |
| `extraction_review_gate.sh --mode challenge` | 647a4f9e | 116,202 | Kimi, rc=0, passed with zero findings |

An earlier plan invocation on the same 5,149-byte packet was interrupted.
The host lost the execution handle before a terminal exit or receipt.
Only the subsequent conclusive plan review is counted. The implementation
review and challenge packets have SHA-256
`42824d1ced5d87c0f616dc6ccba8c32fe5ab1206676619a08ed0ed8d338ae340`.

## Behavioral checks

| Command or probe | Observation |
| --- | --- |
| `bash skills/code-review/scripts/test_review_gate.sh` and `bash skills/code-review/scripts/test_review_client_order.sh` on the base | rc=0 each, 340 and 92 passing checks |
| `controller_parts_probe` and `controller_part_install_probe` from the candidate test, before the move | rc=1 each. The part registry lacked the new entry. With the egress part missing, the query printed concerns and exited 0. |
| The same probes on the candidate, Python 3.12.13 and 3.14.5 | rc=0 for all four runs. Every missing part returned the ordinary review error for the same installation. A missing review identity helper allowed the healthy concern query. The scratch driver extracted the checked-in Python probes (not committed). |
| `review_gate.py --print-required-concerns` | rc=0 for each healthy invocation. Both Python versions reproduced all six base outputs byte-for-byte, covering every stage with and without the shared-gate tag. |
| `python3 -m pytest -q hooks/test_skill_loading.py -k HazardHelper`, `python3 -m pytest -q scripts/test_check_repo_hygiene.py`, `python3 skills/code-review/scripts/test_review_receipt.py` | rc=0 on base and candidate, respectively 4, 15 and 27 tests |
| `bash skills/code-review/scripts/test_code_review_identity.sh`, `python3 scripts/check-repo-hygiene.py .`, `python3 scripts/check-skill-count.py .` | rc=0 each |
| `npm ci`, `npm run build`, `npm pack`, then `review_gate.py --print-required-concerns --stage explore` and `review_gate.py --help` in the extracted tarball | rc=0. A committed copy under umask 022 shipped the part. Both invocations matched the base under each of Python 3.12.13 and 3.14.5. An earlier build under umask 0077 returned rc=1 on a generated declaration with mode 0600. |

Three disposable mutations (scratch driver, not committed) turned the
corresponding checks red. Removing the printer guard made the partial-install
probe report `NameError` (rc=1). Adding a second quoted fallback label in
the result part made the structural probe fail (rc=1). Changing the Dart
entry in the profile map failed the hook mirror test (rc=1).

## Repository checks

`bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`
returned rc=0 on the implementation commit, nine suites. The private alias
audit passed against the landing base. Its initial run with the default
development-branch base included unrelated earlier changes and returned rc=1.

The focused `bash skills/code-review/scripts/test_review_gate.sh` run
returned rc=0 with 339 checks. The fallback-label assertion now runs inside
the part-ownership probe. Its duplicate-label mutation above fails there.

The full local run used a fresh checkout of the candidate with umask 022,
Python 3.12.3, and the packages in `requirements-test.txt` installed in
a private interpreter prefix. The diff-runner fixture symlinks the Python
executable. With dependencies installed only in a virtual environment, that
link loses PyYAML and the dsh cases fail. With the private interpreter
`bash skills/code-review/scripts/test_review_diff.sh` returned rc=0.

During environment diagnosis, `make test` returned rc=2 under Python
3.12.13 at the hook memory check. The merge hook measured 2.37 times a
plain jq read on both base and candidate in the focused probe. Under
Python 3.12.3 the candidate measured 1.99, within the checked-in limit.
The system Python 3.11.2 also lacked the tar extraction filter used by the
paired-eval tests. A checkout created under umask 0077 gave the eval
bridge mode 0600. The same test passed with the tracked file checked out
under umask 022. The landing base was passed through `CCL_SKILL_BASE_REF`
and the private scanner's base setting. Overriding the separate Makefile
compatibility default had caused the CI checkout binding self-test to fail.

`make test` returned rc=0 on `647a4f9e`. The repository lane passed its
38-suite group, 576 field-read cases, 532 remaining-hook differential
cases and subsequent Python suites. The fast lane passed 47 suites. Both
code-review shards passed (11 and 10 suites), followed by all three
abort-leak probes (leg 1 Claude, leg 2 fallback and leg 2 Claude).
