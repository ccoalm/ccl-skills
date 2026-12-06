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
| 4b | `review_gate.py` part 4: review-profile freeze and owner selection (split off PR 4, see its section) | ~95 KB | new Orca session |
| 4c | `review_gate.py` part 5: the wording-only proof (split off PR 4) | ~70 KB | new Orca session |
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

## PR 2: `review_gate.py` part 1 (egress patterns and packet building)

### Measurement (on `5e67998`)

`review_gate.py` is 5,356 lines and 222,125 bytes (PR 1 added the `git_env.py` loader). The two concerns this PR moves:

| Concern | Lines on `5e67998` | Bytes |
| --- | --- | --- |
| Egress secret patterns and `scan_egress_secrets` | 78–173 | 3,582 |
| Packet building: `decode_git_c_path`, `candidate_paths_from_packet`, the untracked-file packet, `base_derived_candidate`, `repository_contract_section`, `freeze_packet`, `verify_packet` | 1031–1097, 1121–1198, 1238–1588, 1786–1923 | 25,133 |

About 28.7 KB moves, so the diff stays near 60 KB plus tests. The code between those ranges stays: `FILE_TYPE_OWNERS` and `derive_owner_selection` choose owner skills for the review profile (part 3, and `hooks/test_skill_loading.py` reads `FILE_TYPE_OWNERS` from `review_gate.py`); the local review receipt (`local_review_anchor` to `record_local_review`) records results (part 3). `decode_git_c_path` moves with the packet parser; the wording-only proof keeps calling it.

### Module boundaries

| New file | Holds |
| --- | --- |
| `skills/code-review/scripts/review_gate_egress.py` | `EGRESS_SECRET_PATTERNS`, `_SECRET_ASSIGNMENT`, `_SECRET_ASSIGNMENT_PLACEHOLDER_PREFIXES`, `_SECRET_ASSIGNMENT_PLACEHOLDERS`, `scan_egress_secrets` |
| `skills/code-review/scripts/review_gate_packet.py` | `decode_git_c_path`, `candidate_paths_from_packet`, `_validate_untracked_path_text`, `render_untracked_file`, `untracked_packet`, `base_derived_candidate`, `repository_contract_section`, `freeze_packet`, `verify_packet` |

The bodies move byte for byte. Neither name starts with `test_`, so both ship in the npm package.

### Loading

`review_gate.py` keeps one table, `CONTROLLER_PARTS`, mapping each part file to the names it must define. Right after `read_bounded_regular_file` is defined, the module loads each part:

- by path, `Path(__file__).resolve().parent / <name>`, never through `sys.path`;
- read through `read_bounded_regular_file` (regular file, no symlink, bounded by `MAX_BOUND_SOURCE_FILE_BYTES`), so the open-once rule holds and no `read_bytes`/`read_text` call appears;
- compiled with `dont_inherit=True` and executed **in `review_gate.py`'s own namespace**, so no bytecode is written;
- then checked: the part must have bound exactly its listed names. A missing name, a name it does not own, or a rebound controller name (`__doc__` included) is a load failure.

Running a part in the controller's namespace is deliberate. Moved functions keep calling `git_output`, `run`, `GateError` and the other helpers that stay in `review_gate.py`, and they resolve those names at call time in the same place as before. Three existing contracts depend on that:

1. Tests replace `review_gate.git_output` and `review_gate.read_bounded_regular_file` and expect `untracked_packet` and the hashing code to see the replacement (`test_review_gate.sh`, the untracked-exact and package-ceiling probes).
2. `main()` catches `GateError`; a part with its own `GateError` class would turn failures into tracebacks.
3. `review_diff.py` loads `review_gate.py` by path and reads `EGRESS_SECRET_PATTERNS` and the three `_SECRET_ASSIGNMENT*` names from it. They stay attributes of the loaded module, so `review_diff.py` needs no change.

Each part starts with a comment naming the controller helpers it uses, then `from __future__ import annotations`. It has no module docstring: running it in the controller's namespace would replace `review_gate.__doc__`, which is the `--help` description. A part is not importable on its own.

A load failure does not raise at import time. It is stored, and `main()` raises it as a `GateError` (`local_tool_failure`, exit 2) right after `load_git_env()`, inside the structured-result scope. Importers that read only other names keep working. `review_diff.py` reads the patterns only when it redacts a finding; then it sees a missing attribute and `entry()` exits 2. A run with no findings never reads them and is unaffected, as it already was when `review_gate.py` itself was missing.

The controller digest walks every non-test `.py`/`.sh` file in the scripts directory, so both parts join it. That is intended: they are controller code. The digest reads the files again rather than hashing the bytes that ran; that gap already exists for `review_gate.py` and `git_env.py` and this PR does not close it.

Rejected alternatives:

- **Real modules with explicit dependencies** (the part imports a base module holding `GateError`, `git_output` and the rest). That moves part 2's helpers now, and a replaced `review_gate.git_output` would no longer reach the moved code, so existing probes would need rewriting before they could prove anything.
- **Real modules that call back through a host reference** (`gate.git_output(...)`). Every moved line changes, so the diff stops being a pure move, and the part still cannot run without the controller.
- **`sys.path` imports.** Rejected by the PR 1 constraint.
- **The egress part as an ordinary module re-bound into the controller.** It uses only `re`, so this would work for it alone. One loading method for both parts was preferred over two.

### Acceptance (decision table)

| ID | Input | Verdict / observable |
| --- | --- | --- |
| C1 | Every existing suite listed under the test layers, on the candidate | the same exit status as on `5e67998`; `ok` counts equal, except `test_review_gate.sh`, which gains exactly the checks this PR adds (C2–C5) |
| C2 | `review_gate.py` defines or assigns at top level any name listed for a part | the structural probe in `test_review_gate.sh` fails |
| C3 | A part defines a top-level name not listed for it, or misses a listed one, or the table differs from the probe's own literal list | the same probe fails |
| C4 | `read_bytes`/`read_text` appears in `review_gate.py` or in any part | the open-once probe fails |
| C5 | A part file is missing, empty, a FIFO or a symlink, or it has a docstring or rebinds a controller name, in an installed copy | `review_gate.py` emits a `local_tool_failure` result naming the file, exit 2 |
| C6 | `review_diff.py` redacts a finding that holds a credential | still `[REDACTED]`, through the patterns read from `review_gate.py` (existing `test_review_diff.sh` cases) |
| C7 | `npm pack` | both parts are in the tarball, and `review_gate.py` from the extracted tarball loads them |
| C8 | `review_gate.py --help` | the description equals the controller's own docstring, as on `5e67998` (structural probe) |

### Test-layer decision

| Layer | Decision | Command / reason |
| --- | --- | --- |
| unit / structural | add | The C2–C4 probe in `test_review_gate.sh`, run RED on the unchanged code (the parts do not exist; the names are still in `review_gate.py`), then GREEN after the move. |
| integration/contract | run + add | Baseline and candidate: `test_review_gate.sh`, `test_review_client_order.sh`, `test_review_diff.sh`, `test_review_gate_fixture_reuse.sh`, `test_update_review_plan_intent.sh`, `test_code_review_identity.sh`, `test_review_client_compat.py`, `test_abort_leak_readiness.py`, `hooks/test_skill_loading.py -k HazardHelper`, `test_extraction_review_gate.sh`. Add the C5 cases to `test_review_gate.sh`. The fixtures that copy `review_gate.py` (`test_review_gate.sh`, `test_review_client_order.sh`, the scrub sandbox in `scripts/test_check_repo_hygiene.py`) copy both parts, so each runs a complete install; the C5 probe covers the incomplete one. |
| E2E/host smoke | run | `make test` lanes, regression-heavy, the CI `repository-gates` steps, and `npm pack` for C7 |
| manual/exploratory | not applicable | no user-visible surface; `visible surface: no` |

Killing mutations (disposable copies): a moved function copied back into `review_gate.py`; a part gaining an unlisted top-level name; `read_bytes` added to a part; the post-load name check removed (empty part); the post-load ownership check removed (part docstring); the stored error not raised in `main()`. Each must turn a named test RED.

### Implementation boundary

- Baseline: this section, on branch `ccoalm/wp4b-pr2-review-gate-part1` from `5e67998`.
- Owners loaded in this session: `product-rd-workflow`, `python-service-dev` (implementation), `testing-strategy` (layers), `feature-risk-router`.
- Risk tags: `shared-gate` (`review_gate.py` is the review gate). `security-review`, change-triggered arm: the egress tripwire moves and a new code-loading path is added, so the independent challenge carries the adversarial pass (`security-first-pass-only`). The patterns themselves do not change.
- Delegation: `local`. There is one slice: both parts come out of one file and share the loader.
- Test-case-first: the C2–C4 probe runs RED before the move.
- Gates: review and challenge through `extraction_review_gate.sh` (`--implementer-family claude --stage build --risk-tag shared-gate --review-harness`), then one delta pass if fixes follow; local lanes as listed; the `skills/code-review/scripts/AGENTS.md` rule for parts; one `source-register.md` row; a Ready PR, with no merge or npm release without the user's instruction.

### Plan review (before implementation)

An independent read-only reviewer (a Claude subagent with `code-review` and `python-service-dev` loaded) reviewed this section against `5e67998`. It saw the first draft of the implementation while it ran.

| Sev | Finding | Disposition |
| --- | --- | --- |
| P2 | A part docstring runs in the controller's namespace and replaces `review_gate.__doc__`, so `--help` lost its description. | Accepted and confirmed by running `--help`. Parts use comments; the loader rejects any binding a part does not own; C5 and C8 cover it. |
| P3 | C1 could not hold, because the suite gains checks. | Accepted. C1 now names the added checks. |
| P3 | The plan both said the scrub sandbox copies `review_gate.py` alone and that it copies the parts. | Accepted. The sandbox copies the parts (every fixture runs a complete install); the C5 probe covers the incomplete install. |
| P3 | `review_diff.py` exits 2 only when it redacts a finding. | Accepted. The loading text says so. |
| P3 | The digest rereads the parts rather than hashing the bytes that ran. | Recorded as the existing gap shared with every controller file; not closed here. |
| P3 | `AGENTS.md` was missing from the gates. | Accepted. |
| P3 | The egress part could be an ordinary module. | Recorded as a rejected alternative with the reason. |

## PR 3: `review_gate.py` part 2 (client order, transport and process supervision)

### Measurement (on `4f72ccf`)

`review_gate.py` is 4,729 lines and 198,162 bytes. An AST walk over its top-level names (scratch script, not committed) gave these ranges for the concern this PR moves:

| Concern | Lines on `4f72ccf` | Bytes |
| --- | --- | --- |
| Client tables: `SUPPORTED_CLIENTS`, `STATIC_CLIENT_FAMILIES`, `FAMILY_ALIASES` | 55–76 | 493 |
| Fallback codes: `CANDIDATE_LOCAL_CODES` | 229–239 | 269 |
| Reply bounds: `CONTROLLER_OWNED_FIELDS`, the concern-id comment, `MAX_CONCERN_ID_LENGTH`, `ALPHANUMERIC_UNICODE_CATEGORIES`, `NON_TEXT_UNICODE_CATEGORIES` | 335–435 | 4,659 |
| Client order and wrapper replies: `normalize_family`, `client_order`, `decode_wrapper`, `claude_status` | 3319–3381 | 2,536 |
| `normalize_concern_results` | 3398–3494 | 4,910 |
| `record_attempt` | 3596–3606 | 378 |
| `record_skip`, `wrapper_command` | 3905–3981 | 2,283 |
| Process supervision: `signal_reviewer_process_group`, `run` | 496–595 | 3,123 |
| Deadline budget: `remaining_gate_seconds` to `emit_with_gate_deadline` | 661–730 | 2,390 |

About 21 KB moves, so the diff stays near 45 KB plus tests. These names stay, each for a stated reason:

- `GateError`, `emit`, `load_git_env`, `git_environment`, `read_bounded_regular_file` and the loader: `main()` uses them before it raises a stored part failure, or to report it. If a part held one of them, a missing part would crash instead of emitting a result.
- `git_command`, `git_output`: Git access beside the `git_env.py` loader, used by the controller and both existing parts.
- `self_review_gate`, `composite_base`, `PLACEHOLDER_TEXT`, `builds_synthetic_slot`, `CHALLENGE_SLOT_ID`: plan and profile validation and result building (part 3, PR 4). `PLACEHOLDER_TEXT` also guards the plan's self-review text.
- `CONTROLLER_HEADROOM_SECONDS`: one line in the limits block beside `MAX_*`, as PR 2 kept `MAX_PACKET_BYTES`.
- `main()`: its client loop is the fallback state machine, but it returns and continues from inside the loop over `main()`'s own locals. Moving it would mean rewriting it as a function, not a byte-for-byte move. It stays for part 3 (PR 4).

### Module boundaries

| New file | Holds |
| --- | --- |
| `skills/code-review/scripts/review_gate_clients.py` | `SUPPORTED_CLIENTS`, `STATIC_CLIENT_FAMILIES`, `FAMILY_ALIASES`, `CANDIDATE_LOCAL_CODES`, `CONTROLLER_OWNED_FIELDS`, `MAX_CONCERN_ID_LENGTH`, `ALPHANUMERIC_UNICODE_CATEGORIES`, `NON_TEXT_UNICODE_CATEGORIES`, `normalize_family`, `client_order`, `decode_wrapper`, `claude_status`, `normalize_concern_results`, `record_attempt`, `record_skip`, `wrapper_command` |
| `skills/code-review/scripts/review_gate_process.py` | `signal_reviewer_process_group`, `run`, `remaining_gate_seconds`, `invocation_timeout_seconds`, `invocation_count_for_mode`, `reviewer_lane_timeout_seconds`, `remaining_preflight_seconds`, `apply_gate_timeout`, `emit_with_gate_deadline` |

The bodies move byte for byte, in their original order, with the comments that sit directly above them. Neither name starts with `test_`.

### Loading

Both parts join the existing `CONTROLLER_PARTS` table, after the PR 2 parts. Nothing else in the loader changes: same path loading, same reader, same namespace, all or nothing, the same exact-binding check. No top-level statement in either part calls a controller function, and no controller code that runs at import time reads a moved name, so the load order does not matter.

Tests already replace `review_gate.run` and `review_gate.client_order` (`test_review_client_compat.py`) and expect `main()` to see the replacement. The packet part calls `run` and `remaining_preflight_seconds` through `git_output`. Since every part runs in the controller's namespace, all of these still resolve at call time to the controller's attribute.

`review_diff.py` reads only the egress names and `review_diff_clients.py` keeps its own family table, so neither changes. Both new parts join the controller digest, as intended.

Rejected alternatives:

- **One part for the whole concern.** Process supervision (subprocess groups, deadlines) and the client contract (which wrappers run, what their replies may say) change for different reasons; one file per concern matches PR 2.
- **Extracting `main()`'s client loop into a function in the process part.** This changes code rather than moving it, and the loop's `return emit(...)` and `continue` paths would need new plumbing.

### Acceptance (decision table)

| ID | Input | Verdict / observable |
| --- | --- | --- |
| D1 | Every existing suite under the test layers, on the candidate | the same exit status and `ok` count as on `4f72ccf`. `test_review_gate.sh` gains no new check; its existing probes widen to the new parts. |
| D2 | `review_gate.py` defines or assigns any name listed for a new part at top level | the split-boundary probe fails |
| D3 | A new part defines an unlisted top-level name or misses a listed one, or the table differs from the probe's list | the same probe fails |
| D4 | `read_bytes`/`read_text` appears in either new part | the open-once probe fails |
| D5 | A new part is missing, empty, a FIFO, a symlink, oversized, has a docstring, binds a foreign name, raises `SystemExit` or `GateError`, or shadows `SystemExit` | `review_gate.py` emits a `local_tool_failure` result naming the file, exit 2, no traceback. When the last part to load fails while running, after every earlier part bound its names, an importer finds no name from any part, and `_CONTROLLER_PART_ERROR` names that part. |
| D6 | A replaced `review_gate.run`, `review_gate.client_order` or `review_gate.signal_reviewer_process_group` | `main()` calls the replacement (`test_review_client_compat.py`), and so does moved code: `git_output` reaches a replaced `run`, and `run` a replaced `signal_reviewer_process_group` (existing `test_review_gate.sh` probes); every moved function's `__globals__` is the controller's namespace (split-boundary probe) |
| D7 | `npm pack` | both new parts are in the tarball, and the extracted `review_gate.py` loads all four parts |
| D8 | `review_gate.py --help` under Python 3.12 and 3.14 | the controller's own description, and no foreign binding (`__conditional_annotations__` is the only exempt name) |

### Test-layer decision

| Layer | Decision | Command / reason |
| --- | --- | --- |
| unit / structural | add (widen) | In `test_review_gate.sh`: `EXPECTED_PARTS` gains the two new parts, the open-once and partial-install probes take their part lists from `CONTROLLER_PARTS` instead of a literal list, and the partial-install probe checks the imported namespace after the last part fails. The split-boundary probe runs RED on the unchanged code, where the names are still in `review_gate.py`, then GREEN after the move. |
| integration/contract | run | Baseline (`git archive` of `4f72ccf`) and candidate: `test_review_gate.sh`, `test_review_client_order.sh`, `test_review_diff.sh`, `test_review_gate_fixture_reuse.sh`, `test_update_review_plan_intent.sh`, `test_code_review_identity.sh`, `test_review_client_compat.py`, `test_abort_leak_readiness.py`, `hooks/test_skill_loading.py -k HazardHelper`, `test_extraction_review_gate.sh`, `scripts/test_check_repo_hygiene.py`. The fixtures that copy `review_gate.py` (`test_review_gate.sh`, `test_review_client_order.sh`, `_SIBLINGS` in `scripts/test_check_repo_hygiene.py`) copy the new parts. |
| E2E/host smoke | run | `make test` lanes, regression-heavy and the CI `repository-gates` steps under Python 3.12, plus the lanes affected by the loader (fast, code-review 1/2, abort-leak 1/2) under Python 3.14. `npm pack` for D7. |
| manual/exploratory | not applicable | no user-visible surface; `visible surface: no` |

Killing mutations (disposable copies): `run` copied back into `review_gate.py`; `client_order` copied back; the clients part gains an unlisted name; `read_text` added to the process part; `emit` moved into the process part (the missing-part case must then fail); the process part dropped from `CONTROLLER_PARTS`; the loader rolling back only the failing part, alone and behind an early rejection of the last part. Each must turn a named probe RED.

### Implementation boundary

- Baseline: this section, on branch `ccoalm/wp4b-pr3-review-gate-part2` from `4f72ccf`.
- Owners loaded in this session: `product-rd-workflow`, `python-service-dev` (implementation), `testing-strategy` (layers), `feature-risk-router`, `skill-extraction-workflow` (charter and register row), `multi-agent-delegation` (the plan reviewer), `tighten-doc` (readback).
- Risk tags: `shared-gate` (`review_gate.py` is the review gate). `security-review`, change-triggered arm: the code that strips controller-owned fields from reviewer replies and the process-group signaling move into parts, so the independent challenge carries the adversarial pass (`security-first-pass-only`). No new loading path is added.
- Delegation: `local`. One slice: both parts come out of one file and share the loader and the probes.
- Test-case-first: the split-boundary probe runs RED before the move.
- Gates: review and challenge through `extraction_review_gate.sh` (`--implementer-family claude --stage build --risk-tag shared-gate --review-harness`), then one delta pass through `review_gate.sh` if fixes follow; local lanes as listed; one `source-register.md` row; the Batch 3 row; a Ready PR, with no merge or npm release without the user's instruction.

### Plan review (before implementation)

An independent read-only reviewer (a Claude subagent with `code-review` and `python-service-dev` loaded) reviewed this section against `4f72ccf`. It also simulated the move in a scratch copy under Python 3.12 and 3.14: the parts loaded with no foreign binding, `--help` kept the controller's description, and a deleted part gave a `local_tool_failure` result. It found nothing wrong with load order, the failure path, other readers, the cut points or the fixtures.

| Sev | Finding | Disposition |
| --- | --- | --- |
| P2 | The open-once probe listed the parts by hand, so the planned mutation "drop a part from that list" could not turn anything RED; it would only weaken the probe silently. | Accepted. The open-once probe now takes its list from `CONTROLLER_PARTS`. The mutation was replaced by "the process part dropped from `CONTROLLER_PARTS`", which the split-boundary probe catches. |
| P3 | The partial-install probe's part list was also hand-written. | Accepted. It reads `CONTROLLER_PARTS` from the controller's source without running it; the split-boundary probe pins that table. |
| P3 | D6 cited only tests where `main()`, which stays, sees a replaced helper. | Accepted. D6 also cites the existing probes where moved code sees one. |

### Follow-ups (not in this PR)

Handed over after PR #256 merged, and checked against the code on `c5cb781`:

- **A part may bind a listed name to a non-callable.** Reproduced: a packet part that ends with `freeze_packet = None` passes the loader, and `review_gate.py --mode review` then exits 1 with a `TypeError` traceback and no result. The new parts inherit the same gap (`run = None`). Closing it needs a per-name kind rule in `CONTROLLER_PARTS` (function or constant), which changes the loader contract that PR 2 landed; it is left for a separate change.
- Already recorded in the PR 2 section: the digest re-reads the part files rather than hashing the bytes that ran; a stripped docstring under `-OO` and a same-object rebinding pass the ownership check; a missing packet part also drops the egress names, by the all-or-nothing rule.
- `specs/review-runner-convergence/plan.md` replaces the packet wrappers with diff-first client adapters. Before PR 4 moves more controller code, re-check that plan's slices 2 and 6 so PR 4 does not move code the layering replaces.

## PR 4: `review_gate.py` part 3 (plan validation and result emission)

### Measurement (on `6cd9f1e`)

`review_gate.py` is 4,318 lines and 183,610 bytes. An AST walk over its top-level names (scratch script, not committed) gave the remaining concerns, with the comment lines directly above each name:

| Concern | Lines on `6cd9f1e` | Bytes |
| --- | --- | --- |
| Plan loading and review-scope digests: `_bounded_text` to `_unique_json_object` | 1133–1292 | 6,062 |
| Chain succession: `_load_prior_review_result`, `_stable_binding_matches`, `_validate_chain_succession` | 1295–1486 | 9,224 |
| Completion and dispositions: `validate_completion_checkpoint`, `validate_finding_dispositions`, `resolve_challenge_index` | 3268–3596 | 15,788 |
| Local receipt: `local_review_anchor` to `emit_concern_stop` | 934–1130 | 8,601 |
| Result building: `self_review_gate`, `CHALLENGE_SLOT_ID`, `builds_synthetic_slot`, `composite_base` (not `emit`, 3169–3171, which stays) | 338–353, 3155–3166, 3174–3265 | 5,437 |
| Review-profile freeze: `_walk_selected_regular_files`, `_hash_skill_package`, the stage and risk tables, `PLACEHOLDER_TEXT`, `FILE_TYPE_OWNERS`, `derive_owner_selection`, `freeze_review_profile` | 51–304, 880–931, 2403–3152 | 46,679 |
| Wording-only proof: `_wording_only_error` to `_load_wording_only_proof` | 1489–2400 | 35,686 |
| `main()` | 3676–4314 | 29,524 |

The plan, receipt and result rows total about 45 KB. Moving all of "plan/self-review validation" would add the profile freeze, which checks the plan's `self_review` rows against the derived owners: about 92 KB moved and a diff near 185 KB before tests and this section, over the 200,000-byte packet. So PR 4 moves the first five rows (diff near 90 KB) and the program split gains two rows: 4b for the profile freeze and owner selection, 4c for the wording-only proof. Each re-measures before its first edit.

After the lane retirement `review_gate.py` is 182,162 bytes; after the move it is 3,312 lines and 138,095 bytes, `review_gate_plan.py` 699 lines and 31,606 bytes, and `review_gate_result.py` 344 lines and 14,828 bytes.

### Re-check against review-runner-convergence slices 2 and 6

- Slice 2 is a measurement (`specs/review-runner-convergence/evidence/measurement.md`); it changed no code.
- Slice 6 moved the receipt's read, count and locked replace into `review_receipt.py`, which both runners call. What stays in `review_gate.py` is the packet controller's own side: the anchor taken around the freeze, the no-follow walk to the git directory, the continuation checkpoint (only the packet controller adds to `conclusive_runs`; `review_diff.py` carries it) and the receipt fields it sends. `review_diff.py` has its own writer for its own result. None of it is duplicated in a shared module, so it moves as is.
- Slices 7 to 8e replaced every packet wrapper with an adapter; the judging code moved into `review_gate_clients.py` with them. Decision 2 of that plan keeps the staged chain, `--mode complete` and `--review-harness` in the packet controller (consult now runs through `claude_consult.py`), so the plan, chain and completion validation stay in use and nothing scheduled replaces them.
- Slice 5 moved the extraction lane to `review_diff.py`. The controller's `--review-lane extraction` lost its only caller and was left "until slice 9 reorganizes what remains of the controller" (`specs/review-runner-convergence/slice-5.md`, Out of scope). It is replaced code, so it is not moved: PR 4 retires it first, in its own commit (below), and the byte-for-byte move starts from that commit.

### Retiring `--review-lane extraction` (first commit)

The lane is the `--review-lane` option, `extraction_pass` and its three checks in `freeze_review_profile`, the `review_lane` key it adds to the bound review scope and the profile, and the matching branch in `_canonical_review_scope`. All of it goes; `staged` was the only other value and is the controller's only behavior, so the option goes too. After the change `--review-lane` is an unrecognized argument: `GateArgumentParser.error` turns it into an `invalid_input` result, exit 2, before any reviewer runs.

- Callers: none. `extraction_review_gate.sh` runs `review_diff.py` and refuses `--review-l*` itself (`test_extraction_review_gate.sh` checks that). A prior result recorded by the lane carries `review_lane` in its scope, so the controller can no longer reconstruct its digest and refuses it as a predecessor; no chain can hold one, since the lane refused every chain option.
- Tests: `test_review_gate.sh` (the probe that ran the lane) and `test_extraction_review_gate.sh` (the probes that called the controller with the lane) change to assert the refusal; the latter keeps its check that staged release review still needs a challenge. Both refusal checks run RED on `6cd9f1e`.
- Docs: the `staged-review-contract.md` paragraph that described the lane says it was removed and where the extraction lane runs.
- CLI contract record (`terminal-cli-dev` and `product-ui-ux-design` `delivery-contract.md`, loaded). `trigger_class`: `narrow-visible` (one option removed from a command-line surface; no layout, state or rendering). Surface: `review_gate.py` / `review_gate.sh` argv and `--help`. Consumer inventory: `git grep -- --review-lane` on `6cd9f1e` finds only the two test probes above, the wrapper's own refusal of the option and the contract paragraph; no recipe or caller passes it. Before: `--review-lane {staged,extraction}`, default `staged`. After: the option is absent from `--help`, and passing it gives the parser's existing unknown-argument result (`invalid_input`, exit 2, JSON on stdout, no reviewer started), the same as any unknown option. Unchanged: every other option, the staged behavior and the exit-code contract. `client_entry`: the rule applied is "a user-facing flag/default/action path is a terminal surface even when it emits only plain text"; decision: remove the option rather than keep an accepted no-op, so a stale caller fails visibly. Criteria, each with a deterministic oracle: refusal before any reviewer (the two probes), `--help` no longer lists `--review-lane` (checked in the same `test_review_gate.sh` probe), staged release guard intact (`test_extraction_review_gate.sh`). No judgment-bearing criterion, so the author verdict is `accepted` once those oracles pass on the candidate.

### Compatibility of earlier results

The controller digest covers every controller file, so this PR, like PRs 2 and 3 and any edit to the controller, makes a result recorded before it unusable as a chain predecessor or as the result `--mode complete` closes. That is the existing rule (`staged-review-contract.md`: an edit to the harness changes the controller identity, and chain succession and `complete` refuse earlier receipts); the recovery is a new review on the new controller. No test is added for it; the existing chain-succession cases cover a changed controller digest.

### Module boundaries

| New file | Holds |
| --- | --- |
| `skills/code-review/scripts/review_gate_plan.py` | `_bounded_text`, `_load_review_plan`, `_default_review_plan`, `_canonical_digest`, `_review_scope_digest`, `_canonical_review_scope`, `_unique_json_object`, `_load_prior_review_result`, `_stable_binding_matches`, `_validate_chain_succession`, `validate_completion_checkpoint`, `validate_finding_dispositions`, `resolve_challenge_index` |
| `skills/code-review/scripts/review_gate_result.py` | `self_review_gate`, `local_review_anchor`, `stable_review_anchor`, `open_directory_without_links`, `REVIEW_CHECKPOINT_RUNS`, `RECEIPT_LOCK_GRACE`, `continuation_checkpoint`, `record_local_review`, `warn_receipt_not_updated`, `record_unsettled_review`, `emit_concern_stop`, `CHALLENGE_SLOT_ID`, `builds_synthetic_slot`, `composite_base` |

The bodies move byte for byte, in their original order within each part, with the comment lines directly above them. Neither name starts with `test_`.

`self_review_gate` goes with the result: it builds the result's `self_review_gate` field, and `composite_base`, `apply_gate_timeout` and `main()` call it. `main()` does not need it to report a part failure: the stored error is raised before any branch that calls it, and it is a `local_tool_failure`, which the pre-composite handler emits without a `self_review_gate` field.

These names stay, each for a stated reason:

- `emit`, `GateError`, `CompletionFindingsError`, the loaders and `read_bounded_regular_file`: `main()` uses them to report a part failure, as in PR 2 and PR 3.
- The profile freeze and the wording-only proof: PRs 4b and 4c. Two things 4b must carry: `FILE_TYPE_OWNERS` has a hand-kept copy in `hooks/hazard_cards.py`, and `HazardHelperTests` in `hooks/test_skill_loading.py` finds the controller's copy by reading `review_gate.py` for its literal declaration, so the comment and the test follow the map; and `--print-required-concerns` runs before `main()` checks `_CONTROLLER_PART_ERROR` and reads `STAGE_CONCERNS` and `HIGH_RISK_TAGS`, so moving those tables needs that path to report a missing part instead of raising `NameError`. Two source checks also read `review_gate.py` alone and must widen to the parts, as `test_code_review_identity.sh` did in this PR: `test_review_gate.sh` counts the `"implementer-declared"` definition there, and `HazardHelperTests` above.
- `build_parser`, `PRINT_REQUIRED_CONCERNS_FLAG`, `_print_required_concerns`: the command-line surface, beside `main()`.
- `main()`, including the client loop that is the fallback state machine. It returns and continues from inside the loop over `main()`'s own locals, so moving it is a rewrite into a function with new plumbing for every `return emit(...)` and `continue`, not a byte-for-byte move. Decision: it stays in `review_gate.py`. After PR 4 it is about 640 of roughly 3,300 lines and fits one 800-line read window. A rewrite would need its own reason (a second caller of the loop, or a defect in it) and its own plan, behavior tests and review; no such reason exists now. The diff-first runner has its own loop.

### Loading

Both parts join `CONTROLLER_PARTS` after `review_gate_process.py`, plan first. The loader does not change: same path, reader, namespace, all-or-nothing rollback and exact-binding check.

Load order does not matter (checked by an AST walk, scratch script): neither part's top-level statements call a controller function (they are three literal constants and `def`s whose defaults are all literals), and no top-level statement of `review_gate.py` reads a moved name at import time. Moved code resolves `GateError`, `git_output`, `load_review_receipt`, `read_bounded_regular_file`, `emit`, `MAX_PLAN_BYTES`, `MAX_RESULT_BYTES`, `apply_gate_timeout` (process part) and the other part's names at call time.

Tests call `review_gate.record_local_review`, `review_gate.stable_review_anchor`, `review_gate.continuation_checkpoint`, `review_gate._load_prior_review_result`, `review_gate.builds_synthetic_slot` and `review_gate.validate_finding_dispositions`, and `main()` sees replaced helpers. All of these still resolve on the controller's namespace.

Rejected alternatives:

- **One part for plan and result.** About 45 KB in one file. Validation of caller-supplied plans and prior results changes for different reasons than the receipt and result shape, and one file per concern matches PRs 2 and 3.
- **Moving the profile freeze too, as the program row's scope suggests.** Over the packet limit (Measurement).
- **Extracting `main()`'s client loop.** A rewrite, as above.

### Acceptance (decision table)

| ID | Input | Verdict / observable |
| --- | --- | --- |
| E1 | Every suite under the test layers, on the candidate | the same exit status and `ok` or test count as on `6cd9f1e`; `test_review_gate.sh` and `test_review_receipt.py` widen existing checks and add none |
| E2 | `review_gate.py` defines or assigns at top level any name listed for a new part | the split-boundary probe fails |
| E3 | A new part defines an unlisted top-level name or misses a listed one, or the table differs from the probe's literal list | the same probe fails |
| E4 | `read_bytes`/`read_text` appears in a new part | the open-once probe fails (its list comes from `CONTROLLER_PARTS`) |
| E5 | A new part is missing, empty, a FIFO, a symlink, oversized, has a docstring, binds a foreign name, raises `SystemExit` or `GateError`, or shadows `SystemExit` | a `local_tool_failure` result naming the file, exit 2, no traceback. When `review_gate_result.py`, now the last part, fails while running, an importer finds no name from any part. With any one part missing, `review_diff.py` cannot redact a finding (the egress names roll back with it) and reports that instead of passing the text through: the redact cases cover every part in `CONTROLLER_PARTS`, not only the egress and packet parts. |
| E6 | A replaced `review_gate.load_review_receipt` or `review_gate.git_output` | `record_local_review` and `local_review_anchor`, called through the module, reach the replacement (added to the split-boundary probe); every moved function's `__globals__` is the controller's namespace |
| E7 | A part of the controller defines one of the old receipt functions or calls `fcntl.flock` | `test_review_receipt.py` `OneWriter` fails: its no-second-writer checks scan `review_gate.py` and every file in `CONTROLLER_PARTS`; its positive check (the source names `review_receipt`) stays on the two runners' entry files |
| E7b | `review_gate.py --review-lane extraction` (any value) | `invalid_input`, exit 2, no reviewer started; the staged release guard still requires a challenge |
| E8 | `npm ci`, `npm run build`, `npm pack` from a committed copy of the candidate | both new parts are in the tarball; the extracted `review_gate.py` loads all six parts under Python 3.12 and 3.14 |
| E9 | `review_gate.py --help` under Python 3.12 and 3.14 | the controller's own description |

### Test-layer decision

| Layer | Decision | Command / reason |
| --- | --- | --- |
| unit / structural | add (widen) | `test_review_gate.sh`: `EXPECTED_PARTS` gains both parts, the probe calls the two receipt helpers with replaced controller helpers (E6), the redact cases cover every part (E5), and the fixture copy line copies the parts. Run RED on the unchanged controller (the table lacks the parts), then GREEN after the move. `test_review_receipt.py` `OneWriter` scans the parts too (E7), RED by a mutation, since on the unchanged tree there is nothing to find. The lane refusal (E7b) in `test_review_gate.sh` and `test_extraction_review_gate.sh` runs RED on `6cd9f1e`. |
| integration/contract | run | Baseline (`git archive` of `6cd9f1e`) and candidate: `test_review_gate.sh`, `test_review_client_order.sh`, `test_review_diff.sh`, `test_review_gate_fixture_reuse.sh`, `test_update_review_plan_intent.sh`, `test_code_review_identity.sh`, `test_review_client_compat.py`, `test_review_receipt.py`, `test_abort_leak_readiness.py`, `test_codex_packet.py`, `hooks/test_skill_loading.py -k HazardHelper`, `test_extraction_review_gate.sh`, `scripts/test_check_repo_hygiene.py`. The fixtures that copy `review_gate.py` (`test_review_gate.sh`, `test_review_client_order.sh`, `_SIBLINGS` in `scripts/test_check_repo_hygiene.py`) copy the new parts. |
| E2E/host smoke | run | `make test` lanes, regression-heavy and the CI `repository-gates` steps (with `check_review_evidence_present.py`) under Python 3.12; the fast, code-review and abort-leak lanes under Python 3.14; `npm pack` for E8. |
| manual/exploratory | not applicable | no user-visible surface; `visible surface: no` |

Killing mutations (disposable copies): `record_local_review` copied back into `review_gate.py`; `_validate_chain_succession` copied back; the plan part gains an unlisted name; `read_text` added to the result part; the result part dropped from `CONTROLLER_PARTS`; `emit` moved into the result part (the missing-part case must then fail); a `def write_receipt` added to the result part (E7); `local_review_anchor` calling a saved alias of `git_output` (E6); `--review-lane` restored to the parser (E7b). Each must turn a named check RED.

### Implementation boundary

- Baseline: this section, on branch `ccoalm/review-runner-slice9` from `6cd9f1e`.
- Owners loaded in this session: `product-rd-workflow`, `python-service-dev` (implementation), `testing-strategy` (layers), `code-review`, `feature-risk-router`; `skill-extraction-workflow` before the register row.
- Risk tags: `shared-gate` (`review_gate.py` is the review gate). `security-review`, change-triggered arm: the no-follow receipt write and the bounded reads of caller-supplied plans and prior results move into parts. No new loading path, input or sink is added, so the independent challenge carries the adversarial pass (`security-first-pass-only`).
- Delegation: `local`. One slice: both parts come out of one file and share the loader, the probes and the registration files.
- Test-case-first: the widened split-boundary probe runs RED before the move.
- Implementer family: `claude` for every line of this PR, so both passes use `--implementer-family claude`.
- Packet size: before each external pass the candidate is committed with no untracked file (`git status --porcelain --untracked-files=all` empty, whatever `status.showUntrackedFiles` says), and `git diff --no-ext-diff --no-textconv <base>` of it is measured: the same command `review_diff.py` sends its reviewer, so neither an external diff driver nor `--binary` changes the count; over 200,000 bytes, the PR is split before review rather than reviewed whole by a runner that does not cap it.
- Gates: plan review of this section through `review_diff.py`; then review and challenge through `extraction_review_gate.sh` (`--implementer-family claude`), one delta pass if fixes follow; local lanes as listed; one `source-register.md` row; the slice 9 row in `specs/review-runner-convergence/plan.md`; a Ready PR, with no merge or npm release without the user's instruction.

### Plan review (before implementation)

`review_diff.py --mode review` on `9b084dec` against `6cd9f1e`: `findings`, Codex, 12 findings (5 P2, 7 P3), 254 s. Each was checked against the code on `6cd9f1e`.

| Sev | Finding | Disposition |
| --- | --- | --- |
| P2 | A result recorded before the split stops working for chain succession and `complete`. | Accepted as documentation: Compatibility of earlier results. It is the existing controller-digest rule, already covered by the chain-succession cases that forge `review_controller_sha256`. |
| P2 | With `review_gate_result.py` missing, `review_diff.py` loses the egress names; the redact probe breaks only the egress and packet parts. | Accepted: the redact cases cover every part (E5). |
| P2 | The open-once probe misses a bound `read_text` saved under another name. | Not adopted here: the moved bodies are byte-identical, checked by the byte-identity check, so no read path is added or changed. The probe's reach is unchanged since PR 2; recorded under Follow-ups. |
| P2 | The diff-first runner does not cap the packet. | Accepted: the packet is measured before each pass (Implementation boundary). |
| P2 | `--implementer-family claude` is fixed in the plan. | Answered: the implementer family is `claude` (Implementation boundary). |
| P3 | The result-building range included `emit`. | Accepted: the ranges exclude it; bytes recomputed. |
| P3 | The retired extraction lane would be moved by the byte-for-byte cut, and consult no longer runs through the controller. | Accepted: the lane is retired first, in its own commit; the consult reason is removed. |
| P3 | 4b: `--print-required-concerns` reads tables 4b would move, before the part check. | Accepted as a 4b requirement (names that stay). |
| P3 | 4b: `HazardHelperTests` reads `FILE_TYPE_OWNERS` from `review_gate.py` by its literal declaration. | Accepted as a 4b requirement. |
| P3 | E6 was only a namespace check. | Accepted: the probe calls both receipt helpers with replaced controller helpers. |
| P3 | Widening `OneWriter` would make the plan part fail the positive `review_receipt` check. | Accepted: E7 keeps the positive check on the runners' entry files. |
| P3 | `npm pack` packages the existing `dist`. | Accepted: E8 builds first, as PR 3 did. |

### Follow-ups (not in this PR)

- The open-once probe matches `.read_bytes(` and `.read_text(` calls by name; a bound method saved under another name would pass it. No controller file does this; the gap predates the split.
- `review_diff.py` loads the whole controller to read the egress patterns, and only when it redacts a finding. With any part missing, a run whose reviewer answers `No findings.` still passes, and a run with a finding exits 2 without recording it. Reading the patterns from `review_gate_egress.py` alone would keep an unrelated missing part from costing a diff-first finding; that changes `review_diff.py` and is left for its own change.

## PR 4b — Review profile and owner selection

On `9b1795c2` the controller has 3,312 lines (138,095 bytes). Its profile
code is still used by the staged runner after convergence slice 9. Three
ranges, including the owner-map comment, belong together:

| Lines (inclusive) | Bytes | Responsibility |
| --- | ---: | --- |
| 51–304 | 10,113 | Select and hash regular skill files, define stage concerns, repository-contract concern, high-risk tags and placeholder text |
| 889–944 | 2,144 | Map candidate paths to owners and record the reason for each selection |
| 1861–2586 | 33,522 | Bind the review plan, packet, controller identity and selected skill sources into the frozen profile |

Total 45,779 bytes. A scratch index with just those removals and additions
gave a 94,892-byte Git diff. For each external pass, measure the clean,
committed candidate using `git diff --no-ext-diff --no-textconv` against
the runner's base and require at most 200,000 bytes. The complete passes
use the merge base with current main. A post-challenge delta uses the
challenged commit. Record each actual size with its verdict.

### Design and acceptance

Append `review_gate_profile.py` to `CONTROLLER_PARTS` with nine bindings:
`_walk_selected_regular_files`, `_hash_skill_package`, `STAGE_CONCERNS`,
`REPOSITORY_CONTRACT_CONCERN`, `HIGH_RISK_TAGS`, `PLACEHOLDER_TEXT`,
`FILE_TYPE_OWNERS`, `derive_owner_selection` and `freeze_review_profile`.
Move their bytes in source order. The existing bounded loader provides
the controller globals, verifies ownership and rolls back all bindings on
failure. Keep the parser and the error emitter in the entry file. Dispatch
the concern printer only after a successful part load. A broken install
then follows the existing pre-parser JSON error path for either invocation.
A healthy concern query still works without review arguments or helpers.

The CLI contract is identical for healthy installs. For each missing part,
both entry paths must emit the same inconclusive result with
`local_tool_failure`, the missing filename, exit 2 and no traceback.
The profile content, policy, owner selection and file bounds stay the same.
As on the earlier splits, changing the controller digest requires restarting
a staged chain begun on the previous controller. The wording proof and the
reviewer loop remain in the entry file.

The runtime and tests are one local implementation slice. It changes a shared
gate and moves the existing no-follow reads of caller-selected files.
The trust root stays the bounded reader and the installed controller, with
the same limits, symlink exclusions and skill registry. The partial-install
probe and the existing unsafe-file cases cover broken or substituted inputs.
No new permissions, persistent business state, requests or telemetry. The
extra bounded part read occurs once per controller load.

| Layer | Local check and expected result |
| --- | --- |
| Structural and unit | Pin the nine names in the split-boundary probe. Compare all three moved byte ranges with the base. Run the partial-install probe RED before the change and GREEN afterwards. Check the hook's mirror against the new source and count the exact implementer-declared literal across the entry file and parts. |
| Integration | Copy the new file in the controller, client-order and hygiene fixtures. Run the controller and client-order suites, receipt, identity, hazard helper and hygiene tests. Keep the existing all-part rollback and replaced-helper probes. |
| Package and repository | Build and pack a clean candidate copy, import the shipped controller and query its concerns. Run `make test`, regression-heavy, the skill-count and review-evidence checks, and the shared Git surface gate. Run the split-boundary and partial-install probes and packed CLI under Python 3.12 and 3.14 locally. CI runs its configured jobs with the runner's system Python. |
| Manual / deployment | No interactive UI or deployed service. Invoke the real CLI in both intact and incomplete installations. |

Independent plan review precedes the move. Review the full implementation,
apply verified findings, then challenge the candidate. Review any subsequent
implementation fixes together against the challenged commit.

### Plan review

The review of `ca643184` (5,149 bytes against `9b1795c2`) raised three
P2 findings. The partial-install probe will invoke the printer for every
missing part and compare its JSON with the ordinary entry's result. A
separate case will remove a review helper with all parts present and compare
the printer output with the intact install. The two Python versions above
cover the annotated owner map and the loader's version-specific handling.

## PR 4c — Wording-only proof

### Boundary

Base: `8af5907d` (PR #283, `origin/main`). The controller is 2,285
lines and 92,831 bytes. Move line 43 (the 38-byte proof size limit) and
lines 644–1555 (35,686 bytes of proof implementation) byte for byte
into `review_gate_wording.py`. A scratch index measured 75,464 bytes for
the move and registry entry alone. Measure every clean committed review
candidate against the actual runner base with
`git diff --no-ext-diff --no-textconv`. Do not send any diff over 200,000
bytes.

Append the wording part to `CONTROLLER_PARTS`. It owns the proof size
limit (`MAX_WORDING_ONLY_PROOF_BYTES`) and 17 proof functions.
`_HTML_CODE_CONTAINER` and `_PLAIN_PROSE_BLOCK_PREFIX` use the existing
`re` global. `_PLAIN_PROSE_FORBIDDEN` and `_MEANING_PUNCTUATION` are
immutable character sets. At call time the part uses the
controller's standard-library names, `GateError`, the packet and bound
source size limits, and `read_bounded_regular_file`. It also calls
`decode_git_c_path` from the packet part and `_canonical_digest` from the
plan part. Keep the imports in the controller. The existing profile
caller resolves `_load_wording_only_proof` in the same namespace after
all parts load. No new loader, import path, or contract is needed.
`main()`, the parser, the loader, and the error emitter stay in place.
PR 5 is separate.

This is a shared-gate implementation with unchanged verdict semantics,
owned by code-review with python-service-dev for implementation and
testing-strategy for acceptance. The slice is local and sequential:
fixture changes depend on the same registry and acceptance boundary.
The nearest script contract already covers the new part. Review the
plan before implementation, then run independent review and challenge
against the committed runtime and test candidate. Batch any fixes after
challenge for one delta review. Keep receipts in the adjacent evidence
directory and sync convergence slice 9 and the source register.

The caller controls the proof, candidate packet and projected Markdown.
A forged proof could otherwise waive a required challenge. The trusted
controller still verifies exact candidate binding, scope, and content
through the same bounded reads and checks. Test a stale hash and linked
proof, and require refusal before reviewer dispatch. The new sibling
uses the same bounded path loader, binding checks and rollback. Challenge
covers this failure boundary without changing privilege, data visibility
or egress. No business model, telemetry, UI, or deployed behavior changes.
Loading adds one bounded sibling read. Existing staged chains must
restart when their controller digest changes, as for the earlier splits.

### Acceptance and test layers

| ID | Given | Expected evidence |
| --- | --- | --- |
| F1 | Baseline and candidate sources | Both ranges byte-identical. Each moved name binds only in its registered part, functions use controller globals, and CLI parsing and `main()` are unchanged. The split-boundary check fails on the unsplit controller. |
| F2 | Valid punctuation and token proofs, including a base-derived candidate | Existing end-to-end fixtures pass with the same normalized scope, replacement counts, and semantic boundary concern. |
| F3 | Stale hash, linked or malformed proof, forbidden scope, or attempt to open tracked review capacity | The same `wording_only_proof_invalid` result and exit 2 before reviewer dispatch. The valid single review still cannot become a complete checkpoint. |
| F4 | Missing or broken wording part in an installed copy | Review returns exit 2 and `local_tool_failure` naming that part. Missing-part concern printing returns the same result. A last-part evaluation failure rolls back every part binding, and redaction does not pass a finding through if a part is missing. |
| F5 | Clean npm tarball | The part ships under the controller's sibling path. The isolated packed CLI matches baseline help and concern output, and an import resolves the wording functions from the installed part. Verify on Python 3.12 and 3.14. |

Local checks: extend the split-boundary probe in `test_review_gate.sh`
and register the sibling in its copy list, the one in
`test_review_client_order.sh`, and `_SIBLINGS` in
`scripts/test_check_repo_hygiene.py`. Compare both source ranges from
`git show 8af5907d:skills/code-review/scripts/review_gate.py` directly
against the new part, and compare the remaining controller after removing
only the new registry entry. Run the full controller and client-order
suites on base and candidate. Run `test_review_receipt.py`,
`scripts/test_check_repo_hygiene.py`, `scripts/check-repo-hygiene.py`,
`make test`, the heavy lane, and the skill-count, shared Git surface
and PR review-evidence checks against `origin/main`. Build and pack a
clean candidate copy. Mutate a disposable copy to put a moved name back
in the controller and confirm the structural probe rejects it. No
interactive or deployed acceptance is required. CI must finish on the
Ready PR to main. No merge or release is part of this slice.


### Plan review

dsh reviewed `b5dcf056` (5,238 bytes) before implementation. The two
P2 findings are covered by the three fixture copy lists and the direct
byte-range comparison above. The P3 finding is covered by naming the
two regexes and the two character sets separately.

## PR 5 — Shell checker modules

### Boundary and design

Baseline: `origin/main` at `d232d6ba` (#284 merged). The Bash checker is
1,838 lines and 104,354 bytes (`wc -lc`). The move takes the first 60,909
bytes of checks in five contiguous sections. At two copies plus unified
diff prefixes and test/plan overhead, estimate 155 KB against the 180 KB
budget. Measure the actual full candidate and every review input before
dispatch. If the candidate exceeds the planning budget, keep the route
block in the entrypoint and update this boundary. Do not send a packet
over 200,000 bytes.

| Module under `scripts/lib/` | Baseline lines / bytes | Existing responsibility and state |
| --- | --- | --- |
| `skill-metadata.sh` | 48–274 / 12,077 | Ruby catalog, frontmatter, and Codex overlay checks. Reads `root`, aggregates Ruby diagnostics and aborts at the current boundary. |
| `content-scans.sh` | 275–452 / 10,139 | Public domain proxy, long digit and reserved-field checks. Reads `root`. |
| `shell-scans.sh` | 453–739 / 15,803 | Fullwidth variable, Git identity and process liveness scans. Keeps both scratch-file cleanup paths in one module. |
| `leakage-checks.sh` | 740–850 / 6,796 | Evidence-card, label inventory and R0 checks. Sets the R0 status consumed by the final token. |
| `route-existence.sh` | 851–1085 / 16,094 | Ruby route scan and its infrastructure-error mapping. Leaves `route_check_rc` for the later combined verdict. |

Move the bodies byte for byte, omitting only the blank separator at the
end of each measured range. The entrypoint retains environment and
argument checks, the initial validation call, and the order above. Source
each module as a top-level Bash command in the same shell, outside
conditionals, preserving errexit, traps, status variables, and channels.
Do not dispatch the modules as child programs. A small guard resolves a
constant module name to an absolute filename and checks for a nonempty
readable regular file. Reject symlinked modules and a symlinked `lib/`
explicitly with `-L` before using tests that follow links. Resolve the
directory once for module loading from `BASH_SOURCE[0]` through the
existing eight-hop resolver. A failed or empty resolution or missing or
linked module is an installation error (exit 2). Do not construct a module
path after resolution fails. Make the directory change immune to `CDPATH`.
Do not use cwd, `root`, `PATH` source lookup or an environment override
as a module location. No extra language runtime or helper process per
module.

Remaining boundary: the baseline's 1086–1838 (Markdown references,
semantic sync, shared process and contract anchors, register/impact-chain
and other closing checks plus verdict) stays in the entrypoint. Keep the
deferred combined verdict, its EXIT trap, and the original calls to
target-local and checker-local helpers. A later split can handle that
region separately. The module guard does not sandbox checked trees:
existing target-local validators still require a trusted target.

This is a gate implementation under `skill-extraction-workflow` with
`shared-gate` risk and no intended verdict changes for a complete
installation. The active contracts are this plan and the checker script
directory contract. A new `lib/AGENTS.md` describes the source-only
boundary. Keep test anchors that inspect moved source pointed at its new
owner. The npm build already includes tracked non-test files recursively
under skills. No build rule change is needed. Check the exact tarball.

### Acceptance and verification

| ID | Input | Expected observable result |
| --- | --- | --- |
| C1 | Same clean target and environment on baseline and candidate | Equal stdout, stderr, order and exit 0. Interim remains distinct from private R0 clean. |
| C2 | Same missing root, failing validation, positive finding, late route violation and gate infrastructure failure | Exact baseline channels and status for each input, including exit 1 versus 2. Route failure still reaches the deferred verdict. |
| C3 | Explicit other root, a foreign cwd, and a relative/absolute symlink chain to the checker | Same result as direct invocation. Decoy module directories in the target, cwd, and link location never run, even with inherited path settings. |
| C4 | Disposable candidate missing a required module, or a module replaced by a symlink | Exit 2 with module name on stderr, no clean verdict, and no execution of the replacement. The missing-module case must fail its test on the unsplit baseline. |
| C5 | Exact npm tarball built from tracked candidate | All runtime modules present alongside the entrypoint; packed entrypoint matches checkout behavior on the same independent target. |
| C6 | Sourced bodies and entrypoint | Moved bytes and execution sequence match the baseline. No copied body remains inline or dormant. The entrypoint regression checks the ordered observable markers for all five modules. |

| Layer | Decision |
| --- | --- |
| Unit | Not applicable to the refactor itself. Existing independent helper suites remain unchanged. |
| Integration/contract | Add `test_check_ccl_module_loading.sh` to the fast regression runner. Record RED before implementation and exercise missing/symlinked, an over-limit link chain, and decoy paths in a disposable copy. Compare baseline and candidate on paired targets, preserving separate stdout/stderr and rc (C1–C4, C6). |
| Installed smoke | Run package build/tests and `npm run test:pack`. Extract that exact artifact and run its checker from outside the checkout with an explicit target (C5). |
| Manual/deployed | No UI, deploy or operator acceptance. Inspect the diff and compare the moved slices byte for byte. |

The caller supplies its root, cwd and symlink name. Those can change the
target data or how the installed entrypoint is reached, not the origin
of code it sources. A forged module location could execute local code
with the checker's permissions or falsely certify a repository. Trust
the physical installed entrypoint and its adjacent owned files. The
negative checks use harmless marker scripts to detect a decoy source.
No identity, billing, persistent writes, secret handling or sensitive
data flow changes. Existing output is the observable contract. Runtime
cost is five bounded local module opens plus one directory resolution,
with the same scans and no user-facing interaction changes.

### Implementation boundary and gates

One local sequential slice, with dependent test and package verification.
No separate business, backend, UI or stack design. The script contract
and Bash mechanics are local to the extraction gate; product workflow
owns the cross-stage boundary, testing owns the acceptance matrix, and
code review owns independent review. Exemption from functional feature
inventory is for the mechanical move only. The new installation-failure
boundary is test-first. No new policy, matcher, rule or rollout. Roll
back the checker and modules together.

Review this section before implementation. Run focused regressions,
`make test`, the heavy checker lane, the skill count and shared Git
surface gates, and the review-evidence gate against the refreshed target.
After deep self-review run independent review, then challenge with
findings resolved, and one delta pass for changes after challenge when
needed. Put validation and receipts in the adjacent evidence directory.
Update the shared source register with the verified firing path. Open a
Ready PR against main and wait for CI on its head. No merge or release.

### Plan review

Independent review identified an incorrect first slice (P0), the explicit
link checks needed to implement the rejection policy (P1), a missing
module reachability assertion (P2), and the resolver failure path (P3).
The first slice now starts at the Ruby command on line 48. The loader
rejects symlinks before it checks regular files and stops on failure to
resolve the entrypoint. The integration test checks the five ordered
phase markers, installed path decoys, and resolution failure. Move
source-reading fixtures to their module owners and give the patched
Markdown-reference checker fixture its matching module copy.

## PR 6 — Host input modules

### Boundary and design

Base: `origin/main` at `7835db8b` (#285 merged with all eight checks
successful). `hooks/host-input.py` measures 1,940 lines and 97,717 bytes.
Extract these contiguous slices, leaving the summary, state, CLI dispatch,
optional helpers, and all caller-facing entry names at the original path.

| Sibling file | Baseline lines | Responsibility |
| --- | --- | --- |
| `host_input_paths.py` | 306–756 (21,475 bytes) | Edit and patch paths, Bash tokenization, bounded literal target inference. |
| `host_input_prose.py` | 31–247 (12,160 bytes) | Recognize continuation, handoff, announcements and permission questions without treating quoted prose as instructions. |
| `host_input_records.py` | 844–946 (4,463 bytes) | Completed Codex record primitives, shell argv/cwd, compaction and midtask evidence. |

Move the definitions unchanged with their required standard-library imports.
The entrypoint loads each sibling by exact file path anchored at its
resolved location, then binds the names it and existing Python callers use.
The siblings do not import each other. Retain the canonical contract lookup,
the optional notice-state import and all exception handling for hook inputs
at the entrypoint. No search through cwd, `sys.path` or host input, and no
bytecode writes beside installed assets. For an incomplete runtime, a CLI
load failure is an unsuccessful invocation, not a valid empty path result.
A direct Python import reports the load failure. The consumer still owns
its existing fallback behavior.

An importable package would add path setup to shell and standalone
importlib callers. Generating a monolith from modules would add a build
step for checkout and source installs. Use file-relative imports and ship
the small fixed closure instead. Keep the three siblings adjacent to the
entrypoint in npm, Antigravity, and source snapshots. npm pack verification
requires the complete closure independently of its generated inventory.
The OpenCode source and npm installers copy all three. Legacy checkout
overrides with an unsplit normalizer remain installable. A layout marker
in the split entrypoint distinguishes a split override with all siblings
missing from an intact older override. The vendored
owner-dispatch installer validates and copies the siblings using its
existing safe copy and contract rules. Roll back the entrypoint and
siblings together. Do not change host hook registration, hook policy or
release metadata.

The measured move is under 41 KB. Two copies plus unified diff prefixes
and integration changes should stay below 150 KB. Measure the actual
candidate against the 180 KB planning budget and each actual review
packet against the hard 200,000-byte limit before dispatch.

### Risk, ownership and verification

This is a shared-gate implementation and distribution change. Product
workflow owns sequencing, extraction owns the shared gate and evidence,
Python owns the normalizer, npm TypeScript/Node owns the copy adapter,
testing owns layer selection, and independent review owns the external
passes. The hooks and package agents' contracts apply. Execute sequentially
in the named isolated worktree, since fixtures and installer copies depend
on the same file layout. Functional inventory exemption applies only
to the behavior-preserving moves. No domain model, telemetry, user-visible
surface, permission rule, data migration or live rollout changes.

Caller-controlled inputs are the payload, transcript, cwd and invocation
path, not which source module executes. Resolving a sibling from the
caller's directory could change verdicts or run unrelated code with hook
permissions. The trust root is the installed entrypoint and its owned
adjacent assets. Verify that a same-named decoy in cwd or on
`PYTHONPATH` cannot win. No sensitive input, authority or output changes
are intended. The extra local import work is fixed per invocation;
measure representative subprocess paths under the same environment and
retain the existing parser work bounds.

| ID | Layer and command | Observable result |
| --- | --- | --- |
| H1 | Run `python3 hooks/test_host_input.py` and `python3 hooks/test_skill_loading.py` | Existing paths, transcript and context contracts pass, including malformed or unsupported evidence and bounded processing. |
| H2 | Run `python3 hooks/test_proposed_next.py` and `bash hooks/test_headless_background_stop.sh`; compare baseline and candidate through registered shell/Python entrypoints | Match separate stdout, stderr and exit status for normal and exceptional synthetic PreToolUse and Stop payloads. Exercise a real allow/deny or quiet/block pair per changed decision path. |
| H3 | Add a foreign-cwd standalone CLI and import probe in `hooks/test_host_input.py`; omit each required sibling in a disposable copy | The complete copy uses only its own siblings, even via an entrypoint symlink. Each missing sibling returns a failure, not a success result. Expect RED on the unsplit baseline for dependency-loss assertions before implementation. |
| H4 | Run `python3 scripts/test_install_gates_runtime.py`, `bash scripts/test_install_opencode_skill_migration.sh`, `make npm-test` and `make npm-pack-verify`; run hooks from installed copies | Every installer supplies its usable closure. Compare an installed hook on the exact tarball with the baseline on equivalent synthetic fixtures. |
| H5 | Manual/exploratory source comparison and paired timings | Verify the moved bodies and entrypoint bindings against base and characterize import overhead. No live model, customer data or deployment needed to validate this local hook refactor. |

Existing unit tests are reused for parser and classifier boundaries.
Register the installation failure and decoy cases before first runtime
edit. Check focused lanes first, then `make test`, the heavy checker lane,
npm package lanes and the skill-count check. Run shared Git surface and
review-evidence checks against refreshed main. Plan review precedes code;
deep self-review precedes independent review, then challenge the fixed
candidate and run a delta pass only if implementation changes afterward.
Record measurements, cases, receipts and dispositions in PR 6 evidence.
Open a Ready PR against main and watch all checks on the final head.
Merge and release are outside this slice.

### Plan review

The loader keeps independent module namespaces. The bounded path-work
test patches the resolver in the path module where the function actually
runs. Sharing the entrypoint's globals would preserve that private test
coupling at the cost of module isolation. The installed and in-process
fixtures that previously copied only the entrypoint now copy the fixed
closure. The owner-dispatch installer validates the source closure before
target writes and stages the entrypoint last. Before the first split
install it refuses differing contents at any newly reserved sibling path.
The installer writes its ownership receipt after vendoring the full runtime.
The receipt permits refreshes without scaffolding. Merely copying a split
entrypoint into a target does not establish ownership.
The npm adapter recognizes the marker with LF or CRLF line endings. npm and OpenCode asset
inventories and synthetic fixtures explicitly cover the closure. Test a
legacy override, a split override missing individual siblings, and one
missing all siblings. The checked-in plan and affected directory
contracts define the implementation boundary.

## PR 7 — Merge authorization guard modules

Base: `origin/main` at `74b2ad20` (#286 merged, eight successful checks).
The guard is 1,318 lines and 67,898 bytes. Its baseline shell suite passes
505 cases and the branch diff against the base is empty. The goal is to
make command classification and grant use independently reviewable while
preserving the host-facing behavior of a complete install.

### Design and ownership

Artifact class: shared-gate implementation and runtime distribution.
Risk tags: shared-gate, permission-access and security-review. The
delivery workflow owns the slice, extraction owns the shared hook and
Bash distribution, testing-strategy owns verification, and code-review
owns the independent passes. Execute locally and sequentially in the
existing independent worktree. Approval for an actual merge is separate
from approval to develop, push the feature branch and open a Ready PR.

| Component | Responsibility |
| --- | --- |
| `guard-merge-authorization.sh` | Existing payload and dependency handling, messages, typed verdict precedence, warning and exit behavior. |
| `merge-guard-scan.sh` | Existing masking, segment loop and Git context lookup. Return the masked text and verdicts through the existing variables, with the same pipeline isolation and temp-file handling. |
| `merge-guard-grant.sh` | Existing session lock, epoch and goal checks, single-grant decision and consumption. Read the same payload fields and sentinel state; use the same exit and output paths. |

Keep the moved Bash bodies intact. Wrap the scan and the one-grant body
in functions so loading the siblings only defines functions. Keep scan
state in its existing shell/pipeline scope. Do not add pipes around
grant consumption, change verdict precedence, or move the dependency
degradation checks behind the loader. Keep the Bash 3.2-compatible
constructs. Resolve the invoked script (including relative symlinks)
before sourcing two fixed absolute paths. Do not consult payload cwd,
PATH or caller-supplied module names. Check both siblings before any
authorization work; missing, symlinked, empty or unsourceable modules
produce a diagnostic and exit 2, never a successful empty verdict.
Check the expected function definitions after loading. A missing jq or
Git still produces the same existing warning and exit 0.

Claude Code and Codex keep the registered Bash entrypoint.
Antigravity's bridge runs it from the plugin tree and retains its
existing failure policy. OpenCode's native adapter runs it from the
managed hook runtime. Both OpenCode installers already copy top-level
non-test shell files; source Antigravity staging and the npm asset build
copy tracked hook files. Extend independent pack and installed-runtime
assertions to name both siblings explicitly. As in PR 6, validate the
checkout override's split closure before installing, while a legacy
monolith remains valid. Match the exact layout marker with optional
horizontal whitespace and LF/CRLF. Do not vendor anything new in
install-gates, which does not install the merge hook. Roll back the hook
and siblings together by reinstalling the previous complete snapshot.

Payload command, cwd, session ID and transcript path are caller-controlled.
Redirecting module selection through any of them could execute foreign
code or change an allow/deny decision. The trust roots stay the managed
plugin snapshot and the prompt hook's existing grant state. Test a decoy
beside the caller and omit each installed sibling independently. Validate
grant consumption and denial using synthetic state only. No business
model, permission policy, interaction copy, telemetry or deployment
change. The performance delta is fixed loader work per call; compare
paired local invocation timings and retain the existing field-read bounds.

### Acceptance and verification

| Layer | Status and evidence |
| --- | --- |
| Unit and shell contract | Run `bash -n` on the entrypoint and siblings, `bash hooks/test_guard_merge_authorization.sh`, and `python3 hooks/test_hook_field_reads.py`. |
| Differential | Replay isolated synthetic allow, deny, grant-consumption and dependency-degrade paths against `74b2ad20`. Compare stdout, stderr, exit and applicable grant state. |
| Installation and host | Add pre-edit RED coverage for module loss, wrong-cwd sourcing and the split override closure. Run the OpenCode source installer fixture, npm tests and pack verification, and Antigravity bridge tests. Invoke the guard from the offline-installed tarball. Run the isolated host smoke. |
| Exploratory | Compare moved bodies against the base and confirm registered commands, host adaptation and package inventory. No live merge or production test. |

First pass is a plan-only review. Then run focused tests, self-review,
independent review and challenge, with a delta pass only after any
post-challenge implementation fix. Run `make test`, the heavy checker
lane, the skill-count check, and review-evidence and shared Git surface
checks before opening a Ready PR to main. Watch CI on its exact head.
The estimated full diff is at most 140 KB. Measure the candidate and
each actual review packet before sending; no packet exceeds 200,000
bytes.

### Plan review

The independent plan review raised three P2 and two P3 concerns.

- Select the existing guard behavior suite and field-read suite on
  changes to either sibling. The unmapped-hook fallback already selects
  field-read suites, but it is not an explicit dependency mapping.
- Keep the original jq and Git checks ahead of module loading. A missing
  dependency still takes precedence when a module is also missing.
- An incomplete install is an invocation failure (stderr and exit 2),
  not an empty allow or a grant decision. The Antigravity bridge denies
  when the guard cannot run. OpenCode surfaces a hook error, with its
  existing landing-specific message when applicable. The Claude Code
  and Codex registrations stay unchanged; make no new claim about
  how Codex ultimately enforces a failed hook.
- Keep sentinel and lock-directory derivation in the entrypoint and
  update the prompt hook's pointer for the moved lock protocol. Preserve
  the same critical section, epoch checks and cleanup.
- Resolve at most eight entrypoint links and physically resolve the
  containing directory. A linked parent directory is valid. The
  sibling files themselves must be readable, nonempty regular files,
  never symlinks. Test an entrypoint alias from a foreign cwd, a linked
  parent, missing siblings and symlinked siblings.

Acceptance source: this section and the baseline hook/host contracts.
The work stays local and sequential. The Bash hook mechanics belong to
the shared hook owner and the npm adapter uses the existing Node/TypeScript
installer contract. Visible surface: no change on a complete installation.
The module-loading and override failures are test-first. The existing
behavior suite covers the valid-install contract.

## PR 8 — Probe result parser modules

Base: `origin/main` at `d8b13055` (#287 merged with eight successful
checks). The branch starts with an empty diff. The parser is 1,279 lines
and 53,987 bytes. The goal is to make envelope parsing and init policy
independently reviewable without changing what a reviewer or caller sees
on a complete installation.

### Design and ownership

This is a mechanical refactor of a shared-gate implementation. The
`shared-gate` tag requires a plan review, implementation review and
challenge. The risk is a changed verdict or a partial installation, not
a new security boundary. No permissions, credentials, tool controls,
data visibility, external schema, or untrusted-input sink changes. No
new sensitive inputs. Keep the existing refusal precedence, strict
duplicate-key rejection, and diagnostic redaction. The installed skill
directory, not stdout, cwd or module search order, selects the code.

The product workflow owns delivery, the extraction workflow owns the
shared gate, Python owns the implementation, and testing and code review
own verification and the independent passes. This is one coupled slice
executed locally in the independent feature worktree. No visible UI
change, business state, new telemetry, migration, deployment, or new
enforcement gate. Existing reported verdicts serve as the observable
signals. Compare baseline and candidate startup and matrix timings to
check the fixed cost of loading the siblings. The previous complete
installation is the rollback unit.

| File | Responsibility |
| --- | --- |
| `parse_probe_result.py` | CLI and flags, JSONL capture recognition, pass/failure precedence, and existing caller-facing attributes. |
| `probe_envelope.py` | Strict JSON decoding, envelope selection and validation, legacy reply checks, and auth/quota diagnostics. |
| `probe_init_policy.py` | Init field rules, tool aggregation, and safe capability identifiers. |

Move complete declarations, preserving bodies and their policy comments.
The two siblings need only the standard library. Keep stream recognition
and end-to-end verdict assembly in the entrypoint, where their precedence
is visible together. Load the siblings independently from fixed paths
beside the physical entrypoint using the existing code-review convention
of executing compiled source in a module namespace. Neither alter
`sys.path` nor write bytecode. Reject unreadable or broken siblings;
standalone execution must return 2 with a reinstall diagnostic on stderr.
Module execution must raise `ImportError` so the controller and adapter
keep their install-failure classification. Do not turn an incomplete installation
into an invalid-stream verdict or a success.

Preserve the attributes the adapter checks in `probe_parser`, including
`QUOTA` and the six-set return from `init_surface_state`. The policy
matrix must keep exercising CLI and in-process entrypoints with
`__file__` set correctly. Its mutations run against full disposable
copies and must still cause real verdict mismatches, not loader errors.
Update the gate and client-order fixture copies. Select the parser, matrix, Claude adapter, gate and client-order suites
for changes to any parser runtime file. Update the nearest script contract.
The npm build already selects tracked non-test skill files. Add the entrypoint
and siblings to the pack verifier's independent required set, with omission
checks that rebuild the inventory. Run the bundled entrypoint after an offline
npm install.

The Claude calibration adapter passes the same parser CLI as a subprocess.
Keep that invocation unchanged. Its advisory runner fingerprint currently
hashes only the entrypoint. Include both module hashes for the bundled
validator and retain the existing hash for standalone fixture validators.

### Acceptance and verification

| Layer | Decision and assertion |
| --- | --- |
| Unit | Run `bash skills/code-review/scripts/test_parse_probe_result.sh` and `bash skills/code-review/scripts/test_init_policy_matrix.sh`. The existing oracle and all killing mutations must still work. |
| Contract | Run `python3 skills/code-review/scripts/test_claude_packet.py`, `test_review_gate.sh`, and `test_review_client_order.sh`. Keep policy drift, invalid input, real violation and local install failure distinct. Add test-first missing/broken sibling and foreign-cwd cases to the existing suites. A decoy on the search path must not execute. |
| Differential | Use real CLI subprocesses with synthetic plain text, JSON envelopes and JSONL. Compare exit, stdout and stderr for pass, refusal, malformed or duplicate records, auth/quota/timeout, bad options, and runtime-surface modes. Run the adapter, matrix and calibration subprocess path as independent checks. Compare exception classes for baseline paths that already raise. |
| Host smoke | Run `make npm-pack-verify`. Install the built tarball offline into a temporary prefix, verify all three files, and run the same CLI comparison from outside the installation and checkout. No global install or live model input. |
| Exploratory | Compare moved declarations to the baseline, run a physical entrypoint alias and search-path decoy, and check candidate and review-packet sizes. |

Capture the baseline before editing, then run the new layout regression
against the monolith to prove it detects absent module admission. The
behavioral contract on complete installs is a semantic control. Self-audit
the candidate before review, resolve findings, then challenge the fixed
candidate. A subsequent implementation fix receives one batched delta
review. Aim for a full diff of at most 110 KB and measure it. Any packet
sent to a reviewer is at most 200,000 bytes.

Local gates are the focused suites, `make test`, the heavy regression
lane, npm archive and install checks, skill count, and review-evidence
and shared Git surface checks against freshly fetched main. Push only
with local gates complete. Open a Ready PR to main and follow CI on the
published candidate. Deployment and merge are outside this slice.

### Plan review

The independent Claude plan review found two P2 and two P3 issues. The
pack inventory alone cannot prove closure, so the verifier and omission
tests now cover every parser file. The calibration fingerprint must change
when either bundled sibling changes. Affected-test routing must include
the gate fixtures. An incomplete installation uses exit 2 from the CLI and
raises `ImportError` under path loading. These changes are limited to the
dependencies introduced by the split. No other review, eval or installer
behavior is in scope.
