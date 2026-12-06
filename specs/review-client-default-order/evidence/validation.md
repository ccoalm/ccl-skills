# Review client default order: validation record

Every review below read this repository's own change, which is public. No
credential or session record was sent or stored.

## Charter

| Field | Answer |
| --- | --- |
| Purpose | Reviewers run in the requester's order, and the two runners cannot drift apart on their default. The order suites keep testing the default on a machine that exports `CODE_REVIEW_CLIENT_ORDER`. |
| Scope | `code-review` scripts, their suites and two references. Out of scope: `source-register.md` history rows, the Orca host's same-family check, and the packet controller's missing gemini and grok clients (convergence slice 8e). |
| Depth | Generator/tooling change. |
| Result classification | Requirement change plus failure. The failure: on unchanged `main`, two packet suites fail under a valid exported order (probe below). |
| Matching analysis | Two copies of one default with nothing tying them together, and suites that read the developer's environment for the default they test. Prevention: one tuple, a derivation test, and an `unset` at the top of each suite. |
| Failure mode | A later reorder edits one copy only, so the packet default silently differs from the runner's. A developer's exported order reddens the suites, or worse, greens a regression in the default. |
| Lifecycle impact | Implementation and testing (code-review tooling). Review users see the new order. |
| Evidence plan | Current code (`review_diff_clients.py`, `review_gate_clients.py`, `review_diff.py`, `review_diff_orca.py`); a repository grep for hard-coded orders; a three-setting probe of the suites on `main`. |
| Completion standard | RED on `main` then GREEN for the new cases; the focused suites; `make test`; review, challenge and delta through `extraction_review_gate.sh`. |

Process note: this charter and the `skill-extraction-workflow` load came after
the first edits to `skills/code-review/` (plan, RED tests and implementation),
not before them. The product-rd plan and the plan review did come first.

Target-output map: `code-review` updated (scripts, suites, `diff-first-runner.md`,
`client-routing.md`); `code-review/SKILL.md` unchanged (its packet order stays
true); `skill-extraction-workflow` unchanged except the register row (the
extraction wrapper forwards the variable or leaves the runner's default);
`testing-strategy` unchanged (no new test-layer rule).

## Probe on unchanged `main` (`580245a8`)

Each suite ran three times: with `CODE_REVIEW_CLIENT_ORDER` unset, with the
requester's value `claude,codex,gemini,grok,kimi,opencode`, and with
`opencode,kimi`. Counts are `FAIL` lines in each log.

| Suite | unset | requester's value | `opencode,kimi` |
| --- | --- | --- | --- |
| `test_review_client_order.sh` | 0 | 0 | 4 |
| `test_review_gate.sh` | 0 | 0 | 131 |
| `test_update_review_plan_intent.sh` | 0 | 0 | 0 |
| `test_code_review_identity.sh` | 0 | 0 | 0 |
| `test_extraction_review_gate.sh` | 0 | 0 | 0 |

The requester's value narrows to the packet default, so on their machine the
suites pass by coincidence. Any other valid order fails them.

## Plan review

`plan-review.json`: `review_diff.py --mode review --base origin/main
--implementer-family claude` on the plan alone (head `580245a8`, candidate
digest `dc6f4e99f845`), reviewer `codex`, status `findings`, 6 findings (4 P2,
2 P3), 165 s.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P2 Gemini and Grok newly reached before Kimi and OpenCode | accepted as a stated consequence (plan, "Consequences of the new order"): both were already in the default; the requester chose to move them up; `CODE_REVIEW_CLIENT_ORDER` or `--client-order` narrows the list |
| 2 | P2 Orca hands Gemini its task before checking the family | confirmed in `review_diff_orca.py` (`worker-start --spec-file -`, then the receipt's model); recorded as a consequence; moving the check is an Orca-host change, out of scope |
| 3 | P2 mixed-version install changes the packet default silently | rejected: supported installs ship the whole `skills/` tree (`code-review/SKILL.md`, "Supported installs ship the complete `skills/` registry"); a missing adapters file still fails at load; the plan no longer claims a partial install fails |
| 4 | P2 hung early clients can exhaust the total budget | accepted as a stated consequence: any order has this trade-off for the clients at its end |
| 5 | P3 tests cannot see the full runtime order | accepted: case 9d0 with a `glm` implementer runs every installed fake in the new order; Gemini and Grok have no runner fake, so the tuple test covers their place |
| 6 | P3 validation messages are not unchanged | accepted: the `known:` list prints the new order; the plan says so |

## RED on `main`

| Command | Result |
| --- | --- |
| `python3 -m pytest -q skills/code-review/scripts/test_review_client_compat.py -k ClientOrderDefault` | 3 failed, 1 passed: the tuple differs, and the packet default ignores a patched `CLIENT_ORDER`; the override test passes |
| `bash skills/code-review/scripts/test_review_diff.sh` | rc=1, 2 failures: `defaultorder-attempts` got `codex,claude,opencode,kimi`, `allfail-attempts` got `codex,opencode,kimi` |
| `CODE_REVIEW_CLIENT_ORDER=opencode,kimi bash skills/code-review/scripts/test_review_client_order.sh` | 4 failures (probe above) |
| `CODE_REVIEW_CLIENT_ORDER=opencode,kimi bash skills/code-review/scripts/test_review_gate.sh` | 131 failures (probe above) |

## After the change

| Command | Result |
| --- | --- |
| `python3 -m pytest -q skills/code-review/scripts/test_review_client_compat.py` | 38 passed |
| `bash skills/code-review/scripts/test_review_diff.sh` | first run 38 failures in cases that relied on the old default (7, 8i, 9e, 9e2, 9f, 9f1, 9f1b, 9f2, 9f3); after pinning `--client-order` on those, or updating the expectation where the order is under test, rc=0, `test_review_diff: ok` |
| `CODE_REVIEW_CLIENT_ORDER=opencode,kimi bash skills/code-review/scripts/test_review_client_order.sh` | rc=0, 0 failures |
| `bash skills/code-review/scripts/test_review_client_order.sh` (variable unset) | rc=0 |
| `CODE_REVIEW_CLIENT_ORDER=opencode,kimi bash skills/code-review/scripts/test_review_gate.sh` | rc=0, `review_gate_tests_ok` |
| `bash skills/skill-extraction-workflow/scripts/test_extraction_review_gate.sh` | rc=0 |
| `python3 skills/code-review/scripts/test_review_diff_acp.py` | rc=0, OK |
| `python3 skills/code-review/scripts/review_diff.py --help` | `--client-order` default reads `claude,codex,gemini,grok,kimi,opencode` |

## Implementation review

`review.json`: `extraction_review_gate.sh --mode review --base origin/main
--implementer-family claude` on head `a814ec6a` (candidate digest
`08d0592cd5ae`), reviewer `codex`, status `findings`, 9 findings (4 P2, 5 P3),
254 s.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P2 Gemini and Grok load the user's hooks and MCP servers and are now reached before Kimi | accepted as a stated consequence (plan finding 1 again); `diff-first-runner.md` now says at the `--client-order` default that both load the user's configuration and that a shorter order keeps a change away from them |
| 2 | P2 Orca dispatches before checking the Gemini family | not changed: plan finding 2 again, an Orca-host change, out of scope (plan, "Consequences of the new order") |
| 3 | P2 a mixed-version install changes the packet default; an adapters file without `CLIENT_ORDER` raises `AttributeError` | mixed versions rejected as before (supported installs ship the whole tree); the `AttributeError` accepted: `client_order()` now raises a `local_tool_failure` gate error, `test_adapters_without_a_default_order_fail_the_gate` |
| 4 | P2 hung early clients exhaust the total budget | not changed: plan finding 4 again, a stated consequence of the requested order |
| 5 | P3 OpenCode family cases no longer reach OpenCode | accepted: `ocfamily`, `ocunknown` and `ochouse` pin `codex,opencode,kimi`, `ocprovider` pins `codex,claude,opencode,kimi` with its original expectation |
| 6 | P3 the missing-CLI case passes without a fallback | accepted: case 9 pins `codex,claude` |
| 7 | P3 Gemini and Grok untested at run time in the default | accepted: `test_default_order_runs_gemini_then_grok_after_claude_and_codex` in `test_review_diff_acp.py` runs the default with the ACP fakes; red on `main` (skipped order `codex, claude, opencode, kimi`) |
| 8 | P3 the register row's firing command does not cover the packet claims | accepted: the firing path is now `test_review_client_compat.py`, whose `ClientOrderDefaultTest` covers the tuple, the derived packet default, the missing-default error and the suites' unset (`test_packet_order_suites_ignore_an_exported_order`) |
| 9 | P3 only the plan review is recorded | this section, the challenge and the delta below |

After the fixes: `python3 -m pytest -q skills/code-review/scripts/test_review_client_compat.py` 40 passed;
`bash skills/code-review/scripts/test_review_diff.sh` rc=0; `python3 -m pytest -q skills/code-review/scripts/test_review_diff_acp.py` 92 passed.

## Challenge

`challenge.json`: `extraction_review_gate.sh --mode challenge --base
origin/main --implementer-family claude` with a focus on the shared default and
the test isolation, on head `c56cd464` (candidate digest `d32e6730aefe`),
reviewer `codex`, status `findings`, 4 findings (1 P2, 3 P3), 233 s.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P2 a downgrade that replaces files one at a time leaves the controller on the old tuple | rejected: the third form of the mixed-version finding. A half-replaced install mixes versions of every file the controller loads, for any change that spans two of them; the gate's model is a complete install. Here the effect is which of two independent eligible reviewers goes first, not a skipped check |
| 2 | P3 a reviewer installed in `/usr/bin` or `/bin` would run in the new ACP case | accepted: the case runs with `PATH` set to the fixture's own `bin` only. The shell runner suite's narrowed `PATH` keeps `/usr/bin:/bin` as every existing case does (its `progress-skipped` line already assumes no system `agy` or `grok`) |
| 3 | P3 separate `attempts` and `skipped` lists cannot show Gemini before Kimi | rejected: `select_reviewers` in `review_diff_clients.py` walks the order once and appends each client to `reviewers` or `skipped` in that order, and the runner tries `reviewers` in list order; the tuple test pins the order itself |
| 4 | P3 a `BASH_ENV` file could re-export the variable into each `review_gate.sh` child | rejected: the suites run on developer machines and CI, neither of which sets `BASH_ENV` to export review settings; the suites' contract is to ignore an exported variable, which the `unset` does |

After the fix: `python3 -m pytest -q skills/code-review/scripts/test_review_diff_acp.py -k default_order` 1 passed.

## Delta

`delta.json`: `extraction_review_gate.sh --mode review --base c56cd464
--implementer-family claude` with a focus on the post-challenge fix, on head
`296b4e38` (candidate digest `5bb350b79862`), reviewer `codex`, status `findings`,
5 findings (all P3), 123 s. This is the last external pass; each finding is
settled below from source or test evidence.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | a `git` wrapper with an `env bash` shebang cannot start on the fixture-only `PATH` | rejected: the case then fails with no result file, never passes wrongly; the fixture symlinks the host `git`, an ELF executable here (`file -L`) |
| 2 | Claude is skipped as not installed rather than same-family in this case | rejected: the case pins the order; same-family exclusion has its own cases (`test_runtime_model_of_implementer_family_is_skipped_before_prompt` in `test_review_diff_acp.py`, case 8 `samefamily` in `test_review_diff.sh`) |
| 3 | a half-replaced install sends the packet to Codex instead of Claude | rejected as in challenge finding 1; both are eligible reviewers of another family that the user's default admits, and the gate's model is a complete install |
| 4 | runtime tests cannot show Gemini before an eligible Kimi | rejected as in challenge finding 3: `select_reviewers` keeps the order and `review_diff.py` tries `reviewers` in list order (`for index, reviewer in enumerate(reviewers)`) |
| 5 | `BASH_ENV` can re-export the variable into child shells | rejected as in challenge finding 4 |
