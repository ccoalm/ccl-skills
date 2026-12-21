# Bytecode in the installed skill tree

An update of an npm installation stopped with `owned-drift`. The three files it named were caches of `review_diff_clients.py`, `review_diff_orca.py` and `review_gate.py`. Deleting them let the update finish.

## Reproduction

`InstalledTreeTests` in `skills/code-review/scripts/test_review_agents.py` failed for all three loads before the change and passes after it. Removing the change again made the same three cases fail.

## Earlier passes on Orca workers

- Commit `5f29e7ca` got no finding from the review and two P3 findings from the challenge. The affected-test map now runs the new case when only `verify_native_skill_binding.py` changes. The CI evidence check does not count Orca results, so both passes were repeated locally on the full change.

## Review pass

- Reviewed `781912e6`. Two P3 findings.

## Challenge pass

- Reviewed `781912e6`. One P2 and two P3 findings, the P3 ones the same as in the review.

## What was done with the findings

- Changed: copied from a read-only checkout, the test tree could not hold a cache, so the test would pass without the fix. The test now makes the directory writable and first proves that a plain import does leave a cache there. Checked as a non-root user, with the scripts directory at mode 0555 and both protections removed: the test at `781912e6` passed, and the current one reported all three loads.
- Not changed (P2): `python3 -m review_diff` started inside the scripts directory caches the entry file before its first line runs, so nothing in the file can prevent it. No document, script or hook here starts either file that way.
- Not changed (P3): loading either script inside another process leaves bytecode writing off there. In this repository only tests do that, and the cost is a slower first import. `claude_consult.py`, `check_test_delta.py` and the hooks use the same setting.

## Delta pass

- Reviewed `781912e6..59ff8f67` on an Orca worker. One P3 finding: the record lacked the read-only comparison above. It is now included.

The result files omit local diagnostic paths.
