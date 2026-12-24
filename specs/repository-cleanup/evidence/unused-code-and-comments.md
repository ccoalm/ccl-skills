# Unused code and Chinese comments

Baseline: `397de2c1`.

## What the leftovers were

| Place | Finding | What was done |
| --- | --- | --- |
| `hooks/test_proposed_next.py` | One test was defined twice, so Python kept only the second | Commit `51be411b` added the second copy. The two are identical and no other test was lost in that commit, so one copy is gone |
| `gen_report.py`, `declared_layers` | Listed every layer named in a matrix header, and nothing read it | A layer with no test cases gives the comparison nothing to compare. The layers that do have test cases are already reported when no suite covers them. The variable and its only helper are gone |
| `gen_report.py`, `p0_untested`, `bs` and `lower` | Computed and never read | A simpler count replaced the first two. `lower` repeated work the called function does |
| `figure-lint.py`, `stats_tokens_for_cvd` | Collected every color for the color-vision check | The check uses only the colors a contract declares as meaningful, and a comment there says why. The variable was left from before that decision |
| `test_kimi_packet.py`, `payload` | Assigned and never read | `assert_passes` already checks the result, and the test checks that the folder is gone. No assertion was missing |
| `test_reviewer_identity.py` | `kimi-k2` was listed twice with the same expected value | One entry is gone |
| `hooks/test_host_input.py` | A loop variable hid the imported `patch` | Renamed |
| `gen_report.py`, file mode | Starts with a `#!` line but was not executable. Many scripts here are like that, and all are started through `python3` | Made executable, because the source register can name only an executable script as the place where a finding shows up |
| Eight imports in seven files, six f-strings with nothing to fill in | Unused | Removed |

`review_gate.py` still shows eight unused imports. They are used: the file runs its parts in its own namespace, and each of the eight names appears in at least one part. A comment there now says so. The 705 undefined names that `ruff` reports in the parts have the same cause.

## Comments

`eval/test_skill_effectiveness_bridge.py` was the only file outside `eval/evidence/` with comments written in Chinese. They are now in English and say what the code does; the history of who found each problem is gone. Elsewhere, Chinese in a comment quotes a field name, a status or a phrase that the code matches, or belongs to a test input.

One docstring was wrong and is corrected: it said a value must match at least one `oneOf` branch, while the code and its test require exactly one.

## Checks

- The changed test files define the same tests as before, and `ruff` goes from 23 findings to none.
- The checks and suites that `make test-affected` selects pass. The slow reviewer-abort suite is left to CI.
- `test_review_client_order.sh` first failed two cases, on the baseline as well. Both need a machine without OpenCode and Kimi. On the test machine `python3` sits in the same folder as those programs, so the test found them. With the system Python first in `PATH`, all 92 cases pass.
- `check-ccl-skills.sh`, with the private name audit, ended with `ccl_skill_check_clean_ok`.

## Independent review

Gemini reviewed the change and then tried to break it.

| Pass | Commit | Finding | Result |
| --- | --- | --- | --- |
| Review | `38a01ce5` | P2: the plan promised no `ruff` findings, but the imports of `review_gate.py` still show | Corrected; the command now names what it leaves out |
| Review | `38a01ce5` | P2: a new comment said a real response carries `runtime_manifest.schema_version`; only the request schema declares it | Corrected in both places |
| Review | `38a01ce5` | P3: a source-register row credited `ruff` with finding the unused helper, and left out other changes | Corrected |
| Review | `38a01ce5` | P3: this page said all other `#!` scripts were executable, which is false | Corrected; one of the two mode changes is gone |
| Challenge | `abb09b34` | None | |

The results are in [code-review.json](code-review.json) and [code-challenge.json](code-challenge.json).
