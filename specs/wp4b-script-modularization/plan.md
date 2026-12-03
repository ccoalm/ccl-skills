# WP-4b (Batch 3): Script Modularization and the Shared Git Environment Scrub

## Context

`WP-4b` carries out **Batch 3** of `specs/ci-gate-npm-slimming/plan.md`. It follows `WP-4a` (PR #255, merged at `59d6c03`). Every number below was measured on `59d6c03`. The handoff and the Batch 3 row hold older counts. Measured values replace them:

| Target | Lines | Bytes |
| --- | --- | --- |
| `skills/code-review/scripts/review_gate.py` | 5,365 | 221,770 |
| `skills/skill-extraction-workflow/scripts/check-ccl-skills.sh` | 1,838 | 104,354 |
| `hooks/host-input.py` | 1,823 | 89,887 |
| `hooks/guard-merge-authorization.sh` | 1,318 | 67,898 |
| `skills/code-review/scripts/parse_probe_result.py` | 1,279 | 53,959 |

`scripts/check-repo-hygiene.py` lists 7 `GIT_ENV_TARGETS`. Each target carries its own copy of the same 23 repository-routing keys, 7 config-routing keys and 2 config prefixes, plus a scrub function. The checker parses every copy and compares the copies with each other. That parity check exists only because the code is copied 7 times, so it is a direct candidate for the "should this mechanism exist" question.

## Why

Agents read these files in windows of 800 lines and about 46 KB. A file of 5,365 lines needs at least 7 windows before an edit, and earlier reads can drop the middle of a file. Splitting the files cuts the reads needed per change and makes each owned concern reviewable on its own. The Git scrub copies drift independently: their option sets already differ (see PR 1). They also make every new Git-calling script copy 40 lines and register itself with the checker.

## Program split (one PR per row, each review packet <= 200,000 bytes)

Moving code shows up as a deletion plus an addition, so a PR's diff is about twice the bytes it moves. Each row moves at most about 90 KB.

| PR | Scope | Est. diff | Session |
| --- | --- | --- | --- |
| 1 | Shared Git env scrub helper; `check-repo-hygiene.py` parity rule rewritten to delegation | ~25 KB | this one |
| 2 | `review_gate.py` part 1: egress/secret patterns and packet building | <= 180 KB | new Orca session |
| 3 | `review_gate.py` part 2: client order, transport and process supervision | <= 180 KB | new Orca session |
| 4 | `review_gate.py` part 3: plan/self-review validation and result emission | <= 180 KB | new Orca session |
| 5 | `check-ccl-skills.sh`: split checks into sourced `lib/` files | <= 180 KB | new Orca session |
| 6 | `hooks/host-input.py` | <= 180 KB | new Orca session |
| 7 | `hooks/guard-merge-authorization.sh` | <= 140 KB | new Orca session |
| 8 | `parse_probe_result.py` | <= 110 KB | new Orca session |

PRs 2 to 8 each re-measure their file, pick module boundaries from the code at that time, and add their own section to this plan before the first edit. They must keep three constraints:

- Path loading stays standalone. A code-review script loads its siblings by file path relative to `__file__`, never through `sys.path`. The existing rule is the `_load_sibling` docstring in `review_diff.py`.
- `packages/ccl-skills-npm/scripts/build-assets.mjs` ships every non-test file under `skills/` and `hooks/`. A new module must not be named `test_*`, or `REPO_TEST_ASSET_RE` drops it from the package.
- Each review packet stays at or below 200,000 bytes.

Delegation decision (`multi-agent-delegation` loaded): the work is **sequential across sessions**, never parallel. PRs 2 to 4 edit the same file. All rows touch `source-register.md`, this plan, and usually the `Makefile`. Parallel branches would conflict on those shared writes.

## PR 1: shared Git environment scrub helper

### Classification

- Artifact class: `gate implementation` (the parity rule in `scripts/check-repo-hygiene.py`) and `runtime/code` (the 7 scrub callers).
- Risk tags (`feature-risk-router` loaded): `shared-gate` (the hygiene checker and three of the callers are merge gates) and `security-review`, because the scrub keeps inherited `GIT_*` variables from redirecting gate Git calls. The change-triggered arm applies. With no dedicated security owner, this is `security-first-pass-only`: the independent challenge carries the adversarial pass.
- Owners: `skill-extraction-workflow` (gate scripts and the register), `code-review` (its scripts), `python-service-dev` (implementation), `testing-strategy` (test layers).

### Design

New module `skills/code-review/scripts/git_env.py`:

- It owns the 3 key tuples `GIT_REPOSITORY_ROUTING_ENV`, `GIT_CONFIG_ROUTING_ENV` and `GIT_CONFIG_ROUTING_ENV_PREFIXES`, plus one function `scrub_git_env(base_env=None, *, isolate_config=False, strip_trace=False)`.
- It uses only the standard library and has no import-time side effects.
- Callers load it by path and compile it themselves, so no bytecode is written into an installed skill tree. A loader inside the helper could not load the helper itself.
- `strip_trace` removes exactly `GIT_TRACE`, `GIT_TRACE_*` and `GIT_TRACE2*`. `isolate_config` sets `GIT_CONFIG_GLOBAL` and `GIT_CONFIG_SYSTEM` to the null device and `GIT_CONFIG_NOSYSTEM=1` after stripping.

Each caller keeps its current function name and signature, and so its exact current behavior:

| Caller | Function | Options (current behavior) | How it loads `git_env.py` |
| --- | --- | --- | --- |
| `scripts/select-affected-tests.py` | `_clean_git_env(base_env)` | `strip_trace=True` | by path, from `skills/code-review/scripts/` |
| `review_gate.py` | `git_environment()` | `isolate_config=True` | as a sibling, first thing inside `main()`'s structured-result scope, read through `read_bounded_regular_file`; a load failure is a `local_tool_failure` result with exit 2. It is not loaded lazily because three callers of `git_environment()` degrade on `GateError`. |
| `review_diff.py` | `git_environment(base_env)` | none | reuses the module `review_diff_clients.py` loaded, inside the same guarded block; a load failure is reported by `entry()` with exit 2, never exit 1, which means findings |
| `review_diff_clients.py` | `git_environment(base_env)` | none | sibling |
| `check_review_evidence_present.py` | `git_environment()` | none | by path, from `../../code-review/scripts/`; a load failure exits 2 with a reinstall hint, because exit 1 means findings |
| `check_evidence_claims.py` | `git_environment()` | none | same |
| `shared_git_surface_gate.py` | `git_environment()` | none | same |

`select-affected-tests.py` also reads the two key tuples directly (`_MAKE_ENV_POLLUTION_KEYS` cleanup). It now reads them from the loaded module.

Cross-skill loading is not new. `extraction_review_gate.sh` already runs `../../code-review/scripts/review_gate.sh`, and every supported install (npm assets, the Antigravity installer, plugin checkouts) ships the whole `skills/` tree.

The new parity rule in `check-repo-hygiene.py`:

1. The helper exists and is not a symlink. Its 3 tuples match the checker's required sets exactly: no missing keys, no extra keys, no duplicates, no overlap, and the exact prefix tuple. Its `scrub_git_env` reads all 3 tuples.
2. Each `GIT_ENV_TARGETS` file assigns none of the 3 tuples and no `scrub_git_env` name, whether a definition or an alias. It does not import `git_env` by name. The body of its named function, after an optional docstring, is exactly one `return <module>.scrub_git_env(...)`.

The rule no longer compares targets against target 0: with one source of keys there is nothing left to drift.

Rejected alternatives:

- **Keep 7 copies and the cross-copy parity check.** This is the status quo. It costs 40 lines per new caller, and the option sets already differ silently.
- **One helper per directory (3 copies).** This still needs a cross-copy parity check, and it only reduces the duplication.
- **Import via `sys.path`.** A same-named module in the caller's directory or on `sys.path` could stand in for the helper. Path loading closes that hole, as `_load_sibling` documents.
- **Unify all callers on one behavior** (for example, isolate config everywhere). That is a behavior change for 6 callers, and it is out of scope for a refactor.

### Acceptance (decision table for the parity gate's verdict)

| ID | Input | Verdict / observable |
| --- | --- | --- |
| A1 | Helper complete; every target delegates and holds no local tuples | no `git-env-*` finding; `repo_hygiene_ok` |
| A2 | Helper missing, or a symlink | `git-env-missing-helper` |
| A3 | Helper tuple misses a required key, adds an extra one, or has a duplicate | `git-env-missing-*` / `git-env-extra-*` / `git-env-duplicate-entry` |
| A4 | Helper prefix tuple differs | `git-env-prefix-mismatch` |
| A5 | Helper `scrub_git_env` ignores a tuple | `git-env-unscrubbed-constant` |
| A6 | A target assigns any of the 3 tuples, or defines or aliases `scrub_git_env` | `git-env-local-copy` |
| A6b | A target imports `git_env` by name (through `sys.path`) | `git-env-import-by-name` |
| A7 | The function body is anything other than one `return <x>.scrub_git_env(...)` (call missing, result discarded, extra return path), or the function is absent | `git-env-not-delegated` / `git-env-missing-function` |
| A8 | A target file is missing, a symlink, or unparsable | `git-env-missing-target` / `git-env-parse-error` |
| B1 | Behavior: every target function, run under an environment polluted with all 30 keys and both prefixes, returns none of them | strips all keys (behavioral test, every target) |
| B2 | Behavior: options are preserved per caller. `review_gate` sets all 3 config keys above. `select-affected-tests` strips the trace keys and keeps the lookalike `GIT_TRACEX`. The rest keep `GIT_TRACE`. `base_env` callers do not read `os.environ`. No `__pycache__/git_env*` is written. | matches `59d6c03` output for the same input |
| B3 | Helper absent at runtime: every entry-point target exits 2 and names `git_env.py`; `review_gate.py` emits a structured `local_tool_failure` result | no exit 1 from any (`review_diff_clients.py` is a library and is covered through `review_diff.py`) |

### Test-layer decision

| Layer | Decision | Command / reason |
| --- | --- | --- |
| unit | add | `python3 -m pytest -q scripts/test_check_repo_hygiene.py`: A1 to A8 static parity cases, plus B1 to B3 behavioral cases across all 7 targets. B1/B2 run first against `59d6c03`, where they must pass, to pin current behavior. The new A cases run RED against the old checker. |
| integration/contract | run + add | `bash skills/code-review/scripts/test_review_diff.sh` (adds a B3 case for `review_diff`), `bash skills/code-review/scripts/test_review_gate.sh`, `bash skills/skill-extraction-workflow/scripts/test_shared_git_surface_gate.sh`, `test_check_review_evidence_present.sh`, `test_check_evidence_claims.sh`, `python3 -m pytest -q scripts/test_select_affected_tests.py` |
| E2E/host smoke | run | `make test` lanes (`test-repo-gates`, `test-regressions-fast`, `test-code-review`), `npm --prefix packages/ccl-skills-npm test`, and `run test:pack` to prove `git_env.py` ships in the package |
| manual/exploratory | not applicable | no user-visible surface; `visible surface: no` |

Killing mutations (walked in a disposable copy): drop one key from the helper; leave one target with a local tuple; make one target stop calling the helper; drop `isolate_config=True` from `review_gate`; drop `strip_trace=True` from `select-affected-tests`. Each must turn a named test RED.

### Gates

- Review: `extraction_review_gate.sh --mode review` and then `--mode challenge` (`--implementer-family claude --risk-tag shared-gate`). Later fixes get one batched delta pass. Receipts go in `specs/wp4b-script-modularization/evidence/reviews/`.
- Local: `make test` lanes, `regression-heavy`, the CI `repository-gates` steps, `check_review_evidence_present.py`, `shared_git_surface_gate.py`, the npm package tests, and private R0 (`ccl_skill_check_clean_ok`).
- Status sync: this plan, the Batch 3 row in `specs/ci-gate-npm-slimming/plan.md`, and one `source-register.md` row.
- Landing: a Ready PR to `main` with CI followed. No merge and no npm release without the user's instruction.

### Plan review (before implementation)

An independent read-only reviewer (a Claude subagent with `code-review` and `python-service-dev` loaded) reviewed this section against the code. Its findings and their dispositions:

| Sev | Finding | Disposition |
| --- | --- | --- |
| P1 | A lazy load in `review_gate.git_environment()` raises `GateError` inside callers that catch it and degrade (`repository_contract_section`, `local_review_anchor`). A partial install would still give a verdict. | Accepted. `main()` loads the helper first. |
| P2 | The extraction gates use exit 1 for findings. An import crash exits 1 and reads as a verdict. | Accepted. Explicit exit 2 with a reinstall hint; B3 covers every entry point. |
| P2 | A7 was imprecise: a discarded result and an alias would pass. | Accepted. A6/A6b/A7 tightened as above, with cases for each. |
| P2 | A test reads the tuples from a target, and `review_gate.py` has an unused prefix alias. | Accepted. The test reads them from the loaded helper; the alias is deleted. |
| P2 | Fixtures copy single files (`test_review_gate.sh`, `test_review_client_order.sh`, the hook repo in `test_shared_git_surface_gate.sh`). | Accepted. Each fixture copies `git_env.py`; a further one (`test_select_affected_tests.py`) was found by running it. |
| P3 | `load_git_env` cannot live in the module it loads. | Accepted. Removed. |
| P3 | `strip_trace` and `isolate_config` were described loosely. | Accepted. Exact predicates above; `GIT_TRACEX` pins the exact `strip_trace` predicate. |
| P3 | The `code-review/scripts/AGENTS.md` wording, and the helper joining the controller hash. | Contract updated. The hash binding is intended: the helper is part of the controller. |

Running the suites found one more invariant: `test_review_gate.sh` bans `read_bytes`/`read_text` in `review_gate.py` (the open-once TOCTOU rule). `review_gate.py` therefore reads the helper through `read_bounded_regular_file`.
