# WP-1 Plan: First-Edit Stack Hazard Micro-Cards and Backend Entrypoint Slimming

## Extraction Charter

- **Slug**: `wp1-hazard-cards-and-slim`
- **Branch / Worktree**: `feat/wp1-hazard-cards-and-slim` in `.work/worktrees/wp1-hazard-cards-and-slim` (base `origin/main` `888c43ea`)
- **Primary Owner Skills**:
  - `skill-extraction-workflow` (plugin runtime surface: `hooks/hazard_cards.py`, `hooks/skill-loading.py`, `hooks/agy-bridge.py`, `hooks/AGENTS.md`, `packages/opencode-plugin/ccl-skills.ts`, `packages/ccl-skills-npm/src/opencode-adapter.ts`, `packages/ccl-skills-npm/scripts/check-pack-suite.mjs`)
  - `go-microservice-dev` (`skills/go-microservice-dev/SKILL.md` + existing `skills/go-microservice-dev/references/*.md`)
  - `python-service-dev` (`skills/python-service-dev/SKILL.md` + existing `skills/python-service-dev/references/*.md`)
- **Trigger & Goal**:
  1. Deliver deterministic, stdlib-only stack owner hints and empirical P0/P1 hazard micro-cards (`<= 1,200` UTF-8 bytes) at edit time across all four supported hosts (Claude Code, Codex, OpenCode, Antigravity) without breaking once-per-epoch bounded replan semantics or returning noisy output on plain hazard-free retries.
  2. Reduce `skills/go-microservice-dev/SKILL.md` (`30,535B` / `4,048` words -> `14,863B` / `1,815` words) and `skills/python-service-dev/SKILL.md` (`26,894B` / `3,456` words -> `14,129B` / `1,730` words) below the `15,000B` entrypoint size target (eliminating two `> 24,000B` host single-read truncation entries while keeping `entrypoint_size_debt_count=28` `delta=+0` on the `5,000`-body-char advisory band) with zero obligation loss (`governing-chain-diff.py` `100%` `carrier_count == 1`), zero new reference files (`0` added), all reference files `<= 500` lines, and `100%` byte-identical frontmatter (`name` + `description`), `## Skill Routing`, `## Generalization Discipline`, and `## Reference Loading` sections.
- **Non-Goals**:
  - Do not change any `SKILL.md` YAML frontmatter `name` or `description` routing triggers.
  - Do not alter `## Skill Routing` or `../product-ui-ux-design/references/delivery-contract.md` producer-record anchors in `go-microservice-dev` or `python-service-dev`.
  - Do not create new `references/*.md` files or split reference chains beyond depth `1` (`SKILL.md -> references/*.md`).
  - Do not turn advisory hazard micro-cards into repeated `deny` loops; the implementation replan checkpoint stays strictly once per `(actor, context_epoch)`.
- **Acceptance Criteria**:
  1. `hooks/hazard_cards.py` (`100644`, pure Python stdlib) resolves canonical `FILE_TYPE_OWNERS` candidate stack skills for source targets and classifies four empirical P0/P1 defect classes (`concurrency`, `tx_money_auth`, `retry_idempotency`, `contract_schema`) across Go, Python, and TypeScript/JS/React edits from bounded tool payloads (`<= 32 KiB`) and contained single-link regular target files (`O_RDONLY | O_NOFOLLOW | O_NONBLOCK`, `S_ISREG`, `st_nlink == 1`, `<= 32 KiB`).
  2. On first source edit (`deny`), `hooks/skill-loading.py` appends missing candidate stack owner(s) and any matched hazard micro-card (`<= 1,200B`) to `permissionDecisionReason`, recording delivered hazard tags under `hazard-<digest>` in `State`. On post-checkpoint source edits (`allow` path), `hooks/skill-loading.py` injects `hookSpecificOutput.additionalContext` at most once per `(actor, epoch, hazard_tag)` ONLY when an unseen hazard class fires, returning `base` (`{}`) on plain hazard-free edits and respecting `CCL_DISABLE_HAZARD_CARDS=1`.
  3. Four-host closure holds end to end: `opencode-adapter.ts` and `check-pack-suite.mjs` ship and verify `hooks/hazard_cards.py`; `packages/opencode-plugin/ccl-skills.ts` forwards post-checkpoint edit `additionalContext` to `tool.execute.after` `output.output` without mutating `output.args`; `hooks/agy-bridge.py` passes bounded in-memory `edit_snippet` on `PreToolUse:edit` without persisting edit content to the shadow transcript.
  4. `skills/go-microservice-dev/SKILL.md` (`14,863B`) and `skills/python-service-dev/SKILL.md` (`14,129B`) both measure `< 15,000` bytes (`check-size-budget.sh` exits `0` with `entrypoint_size_blocking_ok`, `entrypoint_word_budget_blocking_ok`, `reference_line_budget_blocking_ok`, and `reference_line_over_limit_count_head=0`), and every derived row emitted by `governing-chain-diff.py` (`113/113` Go, `89/89` Python) is accounted for at verbatim `carrier_count == 1` in `specs/wp1-hazard-cards-and-slim/evidence/obligation-preservation.md`.
  5. Pre-fix RED and post-fix GREEN recorded for `T1`–`T4`; applied differential killing-mutation walk passes in an isolated temp copy; `check-ccl-skills.sh .`, `make test`, `test_check_ccl_regressions.sh --heavy-only`, `npm test`, `npm run test:pack`, dual-track `extraction_review_gate.sh` (`--mode review` + `--mode challenge` + delta if needed), `check_review_evidence_present.py`, and `shared_git_surface_gate.py` all pass `0`.
- **Stop Conditions**:
  - Stop and fix before commit if any `references/*.md` exceeds `500` physical lines, if any `governing-chain-diff.py` row lacks an exact `carrier_count == 1` destination, if total review diff approaches `review_gate.py`'s `200,000B` single-packet limit, or if any existing hook/routing/contract suite regresses.

## Deep Root-Cause Analysis (RCA) & Six Pre-Cover Axes

### Root Cause 1 — Generic First-Edit Checkpoint & Blind Post-Checkpoint Hazard Entries
- **Mechanism**: `hooks/skill-loading.py` intercepts the first source-file edit per `(actor, context_epoch)` with a generic message (`"apply the canonical routing rule and load the owning implementation skill if missing"`), without naming the concrete stack owner implied by the target extension (`skills/code-review/scripts/review_gate.py`'s `FILE_TYPE_OWNERS`) and without surfacing stack-specific P0/P1 invariants when the edit touches hazardous primitives. Worse, once the single `deny` checkpoint is spent on an innocent setup edit (such as adding a struct or config field), subsequent edits in the same context epoch that introduce goroutine spawns, SQL transactions, Redis locks, retry loops, or schema/proto mutations receive `{}` (`allow` with zero `additionalContext`), leaving high-risk defect classes (`failure/panic path`, `concurrency/lock`, `money/permission/tx`, `retry/idempotency`, `contract/schema` from `specs/product-rd-usage-audit/proposal.md`) unguarded at the exact point of code synthesis.
- **Architectural Fix**: Add deterministic stdlib helper `hooks/hazard_cards.py` invoked by `hooks/skill-loading.py` on non-shell `implementation` source edits:
  - Names unloaded candidate stack owner(s) from canonical `FILE_TYPE_OWNERS` on the first-edit `deny` checkpoint.
  - Scans bounded edit text (`<= 32 KiB`) plus bounded contained single-link regular target files (`<= 32 KiB`) for concrete stack hazard tokens across four orthogonal classes (`concurrency`, `tx_money_auth`, `retry_idempotency`, `contract_schema`).
  - Emits compact `<= 1,200B` checklist micro-cards on `deny` (inside `permissionDecisionReason`) and once per `(actor, epoch, hazard_tag)` on post-checkpoint `allow` (inside `hookSpecificOutput.additionalContext`), while returning `base` (`{}`) whenever no unseen hazard tag matches.

### Root Cause 2 — Entrypoint Bloat & Host Truncation on Primary Backend Skills
- **Mechanism**: `skills/go-microservice-dev/SKILL.md` (`30,535B`) and `skills/python-service-dev/SKILL.md` (`26,894B`) both sit above the `15,000B` entrypoint cap and above Antigravity's `24,000B` single-read truncation threshold. Section profiling shows `## Development Workflow` + `## Implementation Rules` + `## Reference Loading` account for `25.1 KB` in Go and `22.1 KB` in Python because domain-specific procedural rules (protobuf carrier/population checks, multi-module `replace => ../sibling` release tagging, Go `tc.Mark` + 4-step `go list` deprecation cascade, ORM index-safety hooks, MQ/queue consumer wrapper internals, Redis lock/dedupe rules, dynamic header regexes, live-infra/AI-host integration gates) are stated inline in `SKILL.md` even though both skills already maintain dedicated `<135`-line `references/*.md` files for those exact domains.
- **Architectural Fix**: Apply `references/rule-consolidation.md` single-carrier consolidation:
  - Keep YAML frontmatter (`name`, `description`), intro paragraph, `## Skill Routing` (including all `delivery-contract.md`, `producer_record`, `software-architecture`, and `terminal-cli-dev` anchors), and `## Generalization Discipline` `100%` intact.
  - Retain high-frequency universal invariants and explicit `references/<target>.md` load triggers in `SKILL.md` (`< 15,000B` each), relocate domain-specific procedural rules verbatim or losslessly merged into their single canonical existing `references/*.md` carrier (all staying well below `300` lines against the `500`-line cap), and verify `100%` of `governing-chain-diff.py` obligations at `carrier_count == 1`.

### Six Pre-Cover Design Axes
1. **Input Domain & Encoding**: `tool_input` fields may contain non-string values, nested `MultiEdit`/`ReplacementChunks` arrays, `apply_patch` unified/codex hunks, or oversized generated blobs. `hazard_cards.py` coerces only `str` fields, caps extracted payload scanning at `32,768` chars, and decodes disk bytes with `utf-8` (`errors='replace'`).
2. **Composition & State Namespace Isolation**: `hooks/test_skill_loading.py` counts `attempt-*` directories to verify single-checkpoint invariants and uses `SimpleNamespace` state mocks without `fd`. `State.claim_hazard(tag, epoch)` uses a separate `hazard-<digest>` directory prefix (and falls back gracefully if mocked without `claim_hazard`), preserving `attempt-*` counts and existing upstream `additionalContext` advisories (`existing + "\n\n" + card`).
3. **Concurrency & Atomicity**: Per-epoch hazard deduplication uses atomic `os.mkdir('hazard-' + digest([tag, epoch]), 0o700, dir_fd=self.fd)` inside the `0700` actor state directory—lock-free, race-safe across parallel tool calls, and automatically reset on `PostCompact` / native compaction boundaries because `epoch` changes.
4. **Resource & Byte Bounds**: Disk inspection walks relative/in-cwd paths component-by-component with `O_RDONLY | O_DIRECTORY | O_NOFOLLOW` and opens leaf files with `O_RDONLY | O_NOFOLLOW | O_NONBLOCK`, rejecting symlinks, FIFOs/devices, hardlinks (`st_nlink != 1`), and paths escaping `cwd`; reads at most `32,768` bytes; caps rendered micro-cards strictly at `<= 1,200` UTF-8 bytes.
5. **Trust & Privacy Boundary**: `agy-bridge.py` passes bounded `edit_snippet` ONLY in the transient in-memory `PreToolUse` stdin payload to `owner-dispatch-guard.sh`, never writing file contents or prompt text into `{key}.jsonl` shadow transcripts or `{key}.cache.json`. OpenCode `ccl-skills.ts` never writes file contents into its bridge transcript either.
6. **Four-Host Runtime & Packaging Parity**:
   - Claude Code & Codex: native `PreToolUse` `permissionDecisionReason` (`deny`) + `hookSpecificOutput.additionalContext` (`allow`).
   - OpenCode: `opencode-adapter.ts` copies/stages `hooks/hazard_cards.py`; `check-pack-suite.mjs` asserts `hooks/hazard_cards.py` in packed tarball and `release.json`; `ccl-skills.ts` surfaces `deny` via `enforce()` and stashes `allow` `additionalContext` per `(sessionID, callID)` to append to `tool.execute.after` `output.output` without mutating `output.args`.
   - Antigravity: `agy-bridge.py` extracts bounded `edit_snippet` across Antigravity edit tools (`write_file`, `write_to_file`, `edit_file`, `replace_file_content`, `multi_replace_file_content`, `apply_patch`), returns `deny` `reason`, and queues `allow` `additionalContext` via `push_notes()` for next-turn `PreInvocation` injection.

### Operability Check
- **Kill-Switch**: Setting `CCL_DISABLE_HAZARD_CARDS=1` (or `true`/`yes`) bypasses candidate-owner and hazard-card injection in `hooks/skill-loading.py`, immediately restoring pre-WP-1 behavior without touching checkpoint enforcement.
- **Failure Mode**: Any unexpected error inside `hazard_cards.py` is isolated or caught by `skill-loading.py`'s existing fail-open `systemMessage` boundary so a hook error never bricks edits permanently.
- **Latency Budget**: Pure compiled regexes over `<= 64 KiB` combined in-memory text + single bounded `os.read(32768)` adds `< 2 ms` per edit invocation.

## Consolidation & Verdict Summary

| Surface / Item | Verdict | Rationale & Canonical Carrier |
| --- | --- | --- |
| `hooks/hazard_cards.py` (`FILE_TYPE_OWNERS` + 4 hazard classes) | **Keep (New helper)** | Deterministic stdlib micro-card generator shared by `hooks/skill-loading.py` across all 4 hosts (`<= 1,200B` output cap). |
| `go-microservice-dev/SKILL.md` frontmatter + `## Skill Routing` + `## Generalization Discipline` | **Keep in `SKILL.md`** | Routing triggers, `delivery-contract.md` `producer_record` anchor, `software-architecture` & `terminal-cli-dev` handoffs are entrypoint-critical and externally pinned. |
| `go-microservice-dev/SKILL.md` Step 2 detailed protobuf/HTTP/RPC carrier & DTO population checks | **Consolidate -> `references/protobuf-contract-patterns.md`** | Domain-specific contract/IDL rules; `SKILL.md` retains concise Step 2 contract-first rule + explicit load trigger to `references/protobuf-contract-patterns.md`. |
| `go-microservice-dev/SKILL.md` Step 1/Step 4 service classification, DI/wrapper mining, sanitization & comment/temporariness hygiene | **Consolidate -> `references/developer-tooling-patterns.md`** | Verbatim relocation to single tooling/hygiene carrier while preserving byte-identical `## Reference Loading` (`27` pointers). |
| `go-microservice-dev/SKILL.md` Step 5 `tc.Mark` mechanics & 4-step `go list` 废弃级联 | **Consolidate -> `references/quality-and-testing-patterns.md`** | Matches `python-service-dev/SKILL.md` pattern (`SKILL.md` keeps mandatory trigger + pointer to `references/quality-and-testing-patterns.md`). |
| `go-microservice-dev/SKILL.md` DB/DAL/Tx/duplicate-index/outbox detail bullets | **Consolidate -> `references/db-schema-and-dal-patterns.md`** | Detailed DAL/migration/outbox mechanics consolidated verbatim into single DB carrier. |
| `go-microservice-dev/SKILL.md` timeout separation & high-risk operation identifiers | **Consolidate -> `references/reliability-patterns.md`** | Verbatim relocation to reliability carrier; `SKILL.md` keeps `context.Context`, deadline, and error-model rules inline. |
| `go-microservice-dev/SKILL.md` MQ wrapper/context/precondition detail bullets | **Consolidate -> `references/mq-consumer-patterns.md`** | Detailed MQ wrapper mechanics consolidated verbatim into `references/mq-consumer-patterns.md`. |
| `go-microservice-dev/SKILL.md` Redis key centralization & durable-dedupe boundary bullets | **Consolidate -> `references/redis-cache-lock-patterns.md`** | Detailed Redis/dedupe mechanics consolidated verbatim into `references/redis-cache-lock-patterns.md`. |
| `go-microservice-dev/SKILL.md` scheduled-job & streaming state-persistence bullets | **Consolidate -> `references/state-machine-task-patterns.md`** | Detailed async/task state transitions consolidated verbatim into `references/state-machine-task-patterns.md`. |
| `go-microservice-dev/SKILL.md` release preconditions, external dependency bootstrap & multi-module `replace => ../sibling` release tagging | **Consolidate -> `references/release-ops-patterns.md`** | Release/config/bootstrap/tagging procedures (`~3.5 KB`) consolidated verbatim into `references/release-ops-patterns.md`. |
| `python-service-dev/SKILL.md` frontmatter + `## Skill Routing` + `## Generalization Discipline` + `## Reference Loading` | **Keep in `SKILL.md`** | Preserves exact routing triggers, `delivery-contract.md` / `software-architecture` / `terminal-cli-dev` anchors, and all `20` reference pointers byte-for-byte. |
| `python-service-dev/SKILL.md` Step 2 protobuf/HTTP/RPC carrier & DTO population checks + finite-value/header-prefix rules | **Consolidate -> `references/schema-and-validation-patterns.md`** | Contract/IDL/header/finite-value validation mechanics consolidated verbatim into `references/schema-and-validation-patterns.md`. |
| `python-service-dev/SKILL.md` Step 1/Step 4 service-shape, env-var snapshot/restore, reference-mining, config/comment hygiene & dependency bumps | **Consolidate -> `references/project-structure-and-tooling.md` & `references/ai-service-wiring-patterns.md`** | Consolidated verbatim into owning project-tooling and AI-wiring carriers. |
| `python-service-dev/SKILL.md` duplicate SQLAlchemy/`asyncmy` sentences + UoW/query-safety/outbox detail bullets | **Dedupe + Consolidate -> `references/sqlalchemy-and-migrations-patterns.md`** | Deduplicates `6` pre-existing verbatim ORM/driver clauses (`subsumed`) and relocates UoW/query-safety/outbox bullets verbatim (`c=1`). |
| `python-service-dev/SKILL.md` queue wrapper/precondition, Redis key/dedupe & high-risk task-ID bullets | **Consolidate -> `references/background-job-patterns.md`, `references/redis-cache-lock-patterns.md` & `references/state-machine-task-patterns.md`** | Consolidated verbatim into owning queue, Redis, and state-machine carriers. |
| `python-service-dev/SKILL.md` release preconditions & live-infra/AI-host release-blocking gates | **Consolidate -> `references/testing-and-quality-patterns.md`** | Consolidated verbatim into `references/testing-and-quality-patterns.md`. |

## RED-First Test Register

| ID | Suite / Command | Pre-Fix RED Expectation | Post-Fix GREEN Verification |
| --- | --- | --- | --- |
| `T1` | `python3 hooks/test_skill_loading.py` | Fails (`ImportError` / missing candidate stack owner on first-edit `deny`, missing `additionalContext` hazard micro-card on post-checkpoint hazard `Edit`/`Write`/`apply_patch`, missing symlink refusal & kill-switch behavior). | Passes all existing tests + new `HazardCardTests` covering Go/Python/TS hazard classes, `<= 1,200B` budget, once-per-`(actor, epoch, hazard_tag)` dedupe, `{}` on plain edits, `O_NOFOLLOW` symlink refusal, and `CCL_DISABLE_HAZARD_CARDS=1`. |
| `T2` | `python3 hooks/test_agy_bridge.py` | Fails because `agy-bridge.py` strips edit content from `PreToolUse:edit` stdin payloads (`write_to_file` on a new hazardous `.go` file neither surfaces hazard micro-card on `deny` nor queues `additionalContext` note on post-checkpoint `allow`). | Passes all existing tests + new bridge hazard-card parity test verifying `deny` reason, `allow` `push_notes` -> `PreInvocation` injection, and zero secret/content leakage into `{key}.jsonl` shadow transcript. |
| `T3` | `npm --prefix packages/ccl-skills-npm test` | Fails because `hooks/hazard_cards.py` is absent from `dist/assets/release.json` and `opencode-adapter.ts` staged runtime, and `ccl-skills.ts` drops post-checkpoint edit `additionalContext` instead of appending to `tool.execute.after` `output.output`. | Passes `tsc`, `basic.test.mjs`, and `opencode-hooks.test.mjs` (verifying `hooks/hazard_cards.py` staging + OpenCode `deny` error & `allow` `tool.execute.after` hazard micro-card delivery without mutating `output.args`). |
| `T4` | `bash skills/skill-extraction-workflow/scripts/check-size-budget.sh .` + `governing-chain-diff.py` | Pre-slim `go-microservice-dev/SKILL.md` (`30,535B`) and `python-service-dev/SKILL.md` (`26,894B`) both exceed `15,000B` and the `24,000B` host single-read truncation threshold. | `go-microservice-dev/SKILL.md` (`14,863B`, `-15,672B`) and `python-service-dev/SKILL.md` (`14,129B`, `-12,765B`) both measure `< 15,000B`, `reference_line_over_limit_count_head=0`, and `100%` of `governing-chain-diff.py` rows (`113/113` Go, `89/89` Python) verify at verbatim `carrier_count == 1`. |

## Target Output Map

| Path | Action | Budget / Invariant |
| --- | --- | --- |
| `hooks/hazard_cards.py` | Create (`100644`) | Pure Python stdlib, `sys.dont_write_bytecode = True`, `-W error` clean, `<= 1,200B` output cap |
| `hooks/skill-loading.py` | Modify | Candidate stack owner + hazard micro-card on `deny`; once-per-`(actor, epoch, hazard_tag)` `additionalContext` on `allow`; `{}` on plain retry; `CCL_DISABLE_HAZARD_CARDS=1` kill-switch |
| `hooks/agy-bridge.py` | Modify | Forward bounded in-memory `edit_snippet` (`<= 32 KiB`) on `PreToolUse:edit` without persisting content to shadow transcript |
| `hooks/AGENTS.md` | Modify | Document `hooks/hazard_cards.py` helper, four-host delivery, and `CCL_DISABLE_HAZARD_CARDS=1` |
| `hooks/test_skill_loading.py` | Modify | Add `T1` `HazardCardTests` |
| `hooks/test_agy_bridge.py` | Modify | Add `T2` Antigravity edit hazard-card parity & shadow-privacy test |
| `packages/ccl-skills-npm/src/opencode-adapter.ts` | Modify | Add `"hazard_cards.py"` to core Python hook helper lists |
| `packages/ccl-skills-npm/scripts/check-pack-suite.mjs` | Modify | Require `"hooks/hazard_cards.py"` in tarball and `release.json` |
| `packages/opencode-plugin/ccl-skills.ts` | Modify | Deliver post-checkpoint edit `additionalContext` via bounded `editNotes` in `tool.execute.after` |
| `packages/ccl-skills-npm/test/basic.test.mjs` | Modify | Assert `hooks/hazard_cards.py` in `release.json` and OpenCode install |
| `packages/ccl-skills-npm/test/host-adapters.test.mjs` & `test/host-smoke.test.mjs` | Modify | Assert `hooks/hazard_cards.py` in OpenCode runtime closure and 4-host smoke fixture |
| `packages/ccl-skills-npm/test/opencode-hooks.test.mjs` | Modify | Assert OpenCode `deny` + post-checkpoint `allow` hazard micro-card delivery |
| `scripts/install-opencode.sh` & `scripts/test_install_opencode_skill_migration.sh` | Modify | Sync `skill-loading.py` and `hazard_cards.py` into source-installed OpenCode runtime |
| `skills/go-microservice-dev/SKILL.md` + existing `references/*.md` | Modify | `30,535B -> < 15,000B`, `0` new files, all refs `<= 500L`, `carrier_count == 1` |
| `skills/python-service-dev/SKILL.md` + existing `references/*.md` | Modify | `26,894B -> < 15,000B`, `0` new files, all refs `<= 500L`, `carrier_count == 1` |
| `skills/skill-extraction-workflow/references/source-register.md` | Modify | Append `RED-baseline` runtime-surface row |
| `specs/wp1-hazard-cards-and-slim/evidence/` | Create | `obligation-preservation.md`, `validation.md`, Schema-3 review/challenge JSON receipts |

## Sibling Sync Table

| Sibling Skill | Disposition | Notes |
| --- | --- | --- |
| `go-microservice-dev` | `updated` | Slimmed `< 15,000B` (`< 24,000B` host truncation threshold cleared); covered by `hooks/hazard_cards.py` (`go-microservice-dev` candidate + Go concurrency/tx/retry/proto hazard patterns). |
| `python-service-dev` | `updated` | Slimmed `< 15,000B` (`< 24,000B` host truncation threshold cleared); covered by `hooks/hazard_cards.py` (`python-service-dev` candidate + Python async/SQLAlchemy/Redis/queue/schema hazard patterns). |
| `nodejs-service-dev` | `unchanged` | Already `13,841B` (`< 15,000B`); `.ts`/`.js` service edits receive `typescript-dev`/`web-react-dev` candidate hints and JS/TS async/tx/retry/contract hazard micro-cards via `hooks/hazard_cards.py`. |
| `typescript-dev` | `unchanged` | Already `12,866B` (`< 15,000B`); covered by `hooks/hazard_cards.py` (`FILE_TYPE_OWNERS` `.ts`/`.tsx`/`.mts`/`.cts` + TS hazard patterns). |
| `web-react-dev` | `unchanged` | Already `14,724B` (`< 15,000B`); covered by `hooks/hazard_cards.py` (`FILE_TYPE_OWNERS` `.tsx`/`.jsx`/`.js`/`.mjs`/`.cjs`/`.vue` + async/abort/contract hazard patterns). |
| `skill-extraction-workflow` | `updated` (plugin runtime surface + `source-register.md`) | Owns `hooks/` runtime checkpoint augmentation and ledger entry; `SKILL.md` untouched (`WP-3` scope). |

## Sanitized Provenance Map

| Input / Observation | Classification | Sanitized Reusable Mechanism Kept |
| --- | --- | --- |
| `specs/product-rd-usage-audit/proposal.md` empirical P0/P1 distribution (`2,062` review findings across failure path, concurrency, money/auth/tx, contract, retry/idempotency, lifecycle) | Internal repository evidence | Four deterministic stack-aware pre-edit hazard micro-card classes (`concurrency`, `tx_money_auth`, `retry_idempotency`, `contract_schema`) capped at `<= 1,200B`. |
| `skills/code-review/scripts/review_gate.py` `FILE_TYPE_OWNERS` | Internal repository contract | Canonical extension-to-owner candidate hint on first source edit. |
| Public agent-harness context-engineering literature (tool-boundary context injection, bounded entrypoint attention budgets) | Public engineering practice | Bounded edit-boundary micro-card injection (`PreToolUse`) + `< 15,000B` single-read entrypoint consolidation with mechanical `governing-chain-diff.py` zero-loss verification. |
