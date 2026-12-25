# Refactoring Discipline

Use this when improving code structure, splitting responsibilities, reducing duplication, changing data shapes, or cleaning technical debt without intending to change product behavior. Impact Analysis and Data Shape Changes also apply to fixes and features that change a shared shape or the values written to it.

## Rules

- Keep unrelated refactors separate from feature changes and bug fixes. A bounded, behavior-preserving cleanup needed to satisfy an existing quality gate belongs to the authorized task; do not ask again merely because it involves refactoring. Broader redesign and breaking changes retain their scope and approval checks.
- Establish a green baseline first: run the smallest relevant tests or record why the current baseline is already failing.
- Refactor in small steps. Each step should be reviewable and, when practical, independently testable.
- Search all call sites before changing public functions, DTOs, generated contracts, config keys, storage fields, events, or exported helpers.
- Preserve external behavior, response shape, errors, telemetry, permissions, and side effects unless the change is intentional and documented.
- Do not broaden a refactor while debugging an unknown defect; use `defect-diagnosis` first.

## Responding to quality gates

- Read the failed check, its baseline and its intended quality property before choosing a repair. A file-size or complexity limit should prompt inspection of the changed responsibility, cohesion, callers and dependency direction. Extract a coherent responsibility or remove genuine duplication when that improves the code; keep public imports compatible where needed and verify affected behavior before and after. A smaller file alone does not prove a better design.
- Do not abbreviate meaningful names, remove necessary explanations, pack statements, fragment responsibilities arbitrarily, or change the threshold/history just to satisfy a counter. A gate with an evidenced defect can be diagnosed and corrected under its owning contract; that is distinct from evading a valid failure.
- Treat a required-check failure that blocks this delivery as work to resolve, including a failure inherited from its baseline. Confirm the failure and its scope, perform the smallest safe repair that preserves the check's purpose, then rerun the original check and affected tests and refresh required review. A baseline comparison establishes attribution; it does not by itself make a delivery blocker unrelated. Optional findings that do not block the task stay separate.
- Before asking for an exception or returning a blocked status, finish available authorized diagnosis, repair and validation. Ask only about the remaining material tradeoff, missing authority or evidence unavailable after bounded remediation, and state the attempts and blocker. A material tradeoff names conflicting task requirements or a change in behavior, compatibility, risk or cost beyond the agreed scope; extra files or inherited origin alone do not qualify. If repair requires broader redesign, breaking behavior or an unauthorized shared/irreversible action, pause that action and continue independent authorized work. Explicit stop, status-only and scope limits prevail. Force-pushing, waiving the gate and accepting lower readability are not repair substitutes; a failed gate grants none of those permissions.

## Impact Analysis

Before changing a shared shape or function, identify:

- direct callers and generated callers.
- tests, fixtures, mocks, and fakes.
- API/RPC/protobuf/OpenAPI/Pydantic/DDL/config/event contracts.
- persisted historical data, cached values, queued messages, and replay/backfill inputs.
- observability and dashboards that depend on names, status, or error codes.

## Data Shape Changes

- Prefer additive, compatible changes first.
- Keep old readers/writers working until migrated.
- **Writing a new form into an existing field is a data shape change even when the field's type stays the same.** A new keyword (`auto`), unit, enum member or variant travels through the same string, number or enum, so neither the compiler nor a search of the writer's call sites is guaranteed to reach the code that reads it back: an exhaustive switch over an enum fails to compile, but a string parser or a default branch does not. Before the writer emits the new form, search for the field itself (its key, property, column or accessor) and list every reader, including an older model that still serves some consumers after a newer one replaced it for others. Give each reader one disposition (migrated, guarded, or out of scope with a reason), and give each migrated or guarded reader a test that feeds it the new form. A comment such as "the writer only produces X" marks a reader the change breaks.
- **A reader keeps "not declared" apart from "declared but not understood".** Only an absent value takes the default the runtime applies to absence. A reader whose contract already defines how unsupported values are handled (rejection, or a safe fallback such as a fail-closed allowlist answering no) keeps that contract. Otherwise a declared value the reader cannot interpret becomes an explicit unknown (null, an `unknown` state, a disabled control) that its consumers must handle; substituting the absence default turns an unsupported input into a confident wrong answer that the next write persists.
- Treat shipped or externally consumed API/RPC/event/config/response contracts as compatible-by-default. Do not remove, rename, repurpose, or stop accepting existing fields/codes/semantics unless a human explicitly approves a breaking change after seeing a risk assessment.
- A breaking-change risk assessment must name consumers, rollout order, compatibility window, migration or dual-read/dual-write plan, monitoring, rollback path, user/customer impact, and the tests or replay evidence that prove the cutover is safe.
- If the user asks to remove compatibility for a contract that may already be live, first clarify or verify launch status. If launch status is unknown, assume live for compatibility planning and present the breaking-change risk before implementing.
- Decide which fields are immutable, preserved, recalculated, or backfilled.
- Include rollback behavior for schema, generated code, dynamic config, and data migration.

## Verification

- Run focused tests before and after when feasible.
- Add characterization tests before risky legacy refactors.
- When the behavior to lock is unreachable by the current test harness (library-private, or entangled with native / platform / UI machinery), the "characterization tests before risky legacy refactors" rule needs a narrow, explicit exception: introduce the smallest behavior-preserving testability boundary first — extract the pure logic, pass an existing dependency / clock / client in as an argument, or wrap the native/UI boundary behind an interface, then write the characterization test before the risky refactor continues. That pre-test boundary change is not free protection: keep it reviewably mechanical and guard it with the strongest *practical* before/after evidence available (existing tests, compiler/static checks, golden output, or a recorded before/after trace); if no meaningful check exists, say so and do not call the result test-protected. Do not expose secrets, auth/permission decisions, privileged internals, or unsafe native/platform handles just to test them — prefer same-package/in-module tests, a narrow adapter, or an interface; widen a visible boundary only when it is independently a defensible product/code boundary.
- For shared contracts, run contract/codegen checks and affected integration tests.
- Prove a "zero behavior change" claim with a deterministic anchor, not a verbal assertion: a conformance digest, golden output, or differential test whose result stays identical across the whole refactor. For multi-step refactors, run the anchor and the relevant suite green at every step, not only at the end — a step that cannot be proven green is where the drift hides.
- When retiring an old path in stages, keep a thin compatibility shim until every caller is migrated, so deleting the old symbol fails at compile/build time for any missed call site instead of changing behavior silently.
- Review diffs for behavior drift, not just formatting or decomposition.

## Module Depth & Tactical-vs-Strategic (Ousterhout, *A Philosophy of Software Design*, 2018)

Design principles for judging whether a refactor is worth it:

- **Deep module:** a simple interface over a lot of functionality. The benefit is high and the cost is low. **Shallow module:** the interface is almost as large as the implementation, so the abstraction is only another layer and saves the reader almost nothing. To tell them apart, compare the number of fields and methods in the interface with the number of lines inside: far fewer means deep, about the same means shallow.
- **Refactor shallow modules first.** Merge them into the caller, or redesign the interface so that the module becomes deep. Do not extract a shallow module for the sake of reuse.
- **Tactical programming** patches quickly, optimizes locally and keeps hacking. **Strategic programming** invests in design: every change leaves the code better than before. Accumulated tactical debt can only be paid back strategically, and refactoring is a tool for that.
- **Red flags** in the spirit of Ousterhout. Each hit makes the code a candidate for refactoring. This page picks 5:
  - information leakage: several modules know the same secret
  - temporal decomposition: modules are split by time step instead of by concept
  - overexposure: the interface shows too many implementation details
  - pass-through method: it only forwards the call, so remove the middle layer
  - vague or generic name (added locally): `Util`, `Helper` or `Manager` with an unclear responsibility
- **Never refactor only because the code looks ugly.** Name the specific reason for each refactor in terms of its effect: matching the team convention, less cognitive load, a red flag, a shallow module, making code reachable by tests. A purely subjective "not elegant" is not accepted as the only reason.
