# 021: Impact-chain gate gave different answers on different machines (`require "date"`)

**Classification:** `gate implementation`, risk tag `shared-gate`. A security review does not apply: the security posture is unchanged, with no change to trust boundaries, untrusted input, sensitive sinks, authorization or secrets. This is a portability fix. The rules of the gate are the same; the Ruby installation can no longer change its answer. Status: done, merged through PR #5 after the follow-up in `specs/022-heavy-lane-wiring-and-ci/plan.md`.

## The bug

A change to a skill that the gate covers needs a row in the source register. The row must point at the place in the change where the rule takes effect (its *firing path*), apart from the two narrow exceptions described in [round 019](../019-impact-chain-round-head-presence/plan.md). For the description of a skill, the firing path is a `#description` locator. To check it, `impact-chain-gate.rb` parses the YAML and passes `permitted_classes: [Date, Time]`. The script loaded only `yaml` and never `date`.

Whether `Date` exists then depends on psych, Ruby's YAML library:

| psych version | What it does |
| --- | --- |
| up to 5.1 | Loads `date` only when it needs it. CI had Ruby 3.2 with psych 5.0.1 |
| 5.2.0 to 5.2.5 | Never loads it |
| 5.2.6 and later | Loads it at startup. The development machine had psych 5.3.1, which hid the bug |

Without `Date`, Ruby raises `NameError` before the parser even starts. A broad `rescue StandardError` treated that as invalid YAML, so the gate refused a correct row with the misleading message `impact_chain_firing_path_missing`. It surfaced when the first row with a `#description` locator reached CI in PR #5. The same commit passed locally and failed in CI.

## The fix

One line at the top of the script: `require "date"`. `Time` is built in. The scan of `skills/*/scripts/*.rb` found no other script that uses `Date` without loading it.

Two tests keep the bug from coming back:

- `test_impact_chain_gate_dateless_host.sh`, in the fast lane, so that every `make test` runs it. It uses a tiny generated repository.
- A new case in `test_check_ccl_impact_chain_refscripts.sh`, in the heavy lane, which clones the repository.

Both simulate a Ruby whose psych does not load `date`. The simulation blocks only the load that comes from psych, not one the script asks for itself.

## Results

| # | Ruby | Gate | Input | Expected and observed |
| --- | --- | --- | --- | --- |
| 1 | loads `date` (4.0.5) | fixed | A change to a description only, with a `#description` row | pass; whole heavy suite green, 80 gate runs |
| 2 | does not load `date` | fixed | The same | pass on Ruby 4.0.5 with the simulation and on real Ruby 3.2.11 |
| 3 | does not load `date` | `require` line removed | The same | fail, `impact_chain_firing_path_missing`. The test first proves that the removal changed the file |
| 4 | does not load `date` | fixed | The same, plus another YAML field that holds a date | pass; this makes the parser create a real `Date` |
| 5 | loads `date` | before the fix | All new cases | the new suite fails at `a date-less host must not refuse the routing-surface class` (the gate's name for changes to a description) |
| 6 | both | fixed and with the line removed | The small repository of the fast test | four runs: only "line removed, `date` not loaded" fails. The same broken script passes when `date` is preloaded with `-rdate`, which shows how the development machine hid the bug |

The CI failure was reproduced with Ruby 3.2.11 on `4ca9a97`, the test merge of PR #5, against base `2aa8cd3`. The old gate exits 1 with exactly the message from the CI log. The fixed gate exits 0.

On the final candidate `ac66335`, `make test` exited 0. `test_check_ccl_regressions.sh --full` had one failure, `test_register_firing_path_wiring.sh`. The same command fails in the same way on `fb55157`, the commit before this change, so this change did not cause it.

## Left for later

1. **Narrow `rescue StandardError` to `Psych::Exception`,** so that a broken environment stops the gate with a clear error. Today any exception means that the row is refused. That errs on the safe side, so changing it changes how the gate fails and needs its own review. With `date` loaded, this `NameError` can no longer happen; revisit if a second case turns up.
2. **The heavy lane did not run in CI,** which is why the broken wiring test had gone unnoticed. The bug fixed here is covered in the fast lane. `specs/022-heavy-lane-wiring-and-ci/plan.md` fixed the wiring test and added the CI job.

## Reviews

By `codex`; Claude was excluded because it had written the change. Each chain covers one fixed candidate with a review, a challenge (a second review that tries to break the change), or both. The budget of five such runs was used up, and no P0 or P1 was left open.

| Chain | Candidate | Findings and fixes |
| --- | --- | --- |
| `gate-date-require-r1a` | `f4641c21…` (commit 13228df) | Review and challenge found the same P1: the new cases ran only in the heavy lane, so neither `make test` nor CI would notice if the line were removed. The fast test was added |
| `gate-date-require-r2` | `eb954833…` (commit 84798c8) | Challenge P1: the last of the then three runs of the fast test was meant to show a Ruby that loads `date`, but did not make sure that it was loaded. It now preloads `date` with `-rdate`, and a fourth run was added. Review P1: the evidence was a claim without commands and output. That was partly a gap in the material sent to the reviewer, which had only the diff; the raw results were added to it |
| `gate-date-require-r3` | `3cae80ba…` (commit ac66335) | Review P1: the results of `make test` on that exact commit were missing. They were run and recorded, as above |

**Accepted limit:** the last chain had no challenge, and the final edit of this document was not reviewed. The merge decision was made with this disclosed. An earlier chain id, `gate-date-require-r1`, failed because the review request was incomplete, and never reached a model.
