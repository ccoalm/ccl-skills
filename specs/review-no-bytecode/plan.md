# Leave the installed skill tree unchanged after a review

Running `review_diff.py` from an npm installation left Python bytecode next to the scripts. The installer treats a file it did not put there as drift, so the next `ccl-skills update` stopped with `owned-drift` until the user deleted the cache by hand.

## Scope and safeguards

Two scripts load neighbouring modules in a way that writes `__pycache__`: `review_diff.py`, including its later load of `review_gate.py` for the secret patterns, and `verify_native_skill_binding.py`. Both now turn bytecode writing off before the first such load, as `claude_consult.py` and the hooks already do.

The installer keeps refusing unknown files. Ignoring caches there would also hide a planted one, which Python would run. Caches left by an earlier version still have to be deleted once. No option, output or exit code changes. Reverting the two lines restores the old behavior.

## Acceptance and verification

`InstalledTreeTests` in `skills/code-review/scripts/test_review_agents.py` copies the skill to a temporary directory, runs each of the three loads in a fresh interpreter without `PYTHON*` variables, and expects no `.pyc` file. Each of the three fails before the change.
