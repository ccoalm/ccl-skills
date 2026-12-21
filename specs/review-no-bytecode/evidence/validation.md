# Bytecode in the installed skill tree

An update of an npm installation stopped with `owned-drift`. The three files it named were caches of `review_diff_clients.py`, `review_diff_orca.py` and `review_gate.py`. Deleting them let the update finish.

## Reproduction

`InstalledTreeTests` in `skills/code-review/scripts/test_review_agents.py` failed for all three loads before the change and passes after it. Removing the change again made the same three cases fail.

## Review pass

- Reviewed `5f29e7c`. No findings.

## Challenge pass

- Reviewed `5f29e7c`. Two P3 findings.
- Changed: `scripts/select-affected-tests.py` did not select the new test when only `verify_native_skill_binding.py` changed. The map now names the suite.
- Not changed: loading either script inside another process leaves bytecode writing off there. In this repository only tests do that, and the cost is a slower first import. `claude_consult.py`, `check_test_delta.py` and the hooks use the same setting.

The result files omit local diagnostic paths.
