# Architecture Fitness Functions

Write architecture invariants as **automated tests** that run on every build / in CI, so that the architecture no longer depends on verbal agreements and documents.

They do not replace ordinary unit or e2e tests. They test **structural constraints**: no circular dependencies, no layer violations, a latency budget and so on.

## Sources

- **Neal Ford / Rebecca Parsons / Patrick Kua**, *Building Evolutionary Architectures* (O'Reilly, 1st ed 2017), **+ Pramod Sadalage** (2nd ed Dec 2022): definition and classification of fitness functions
- **ThoughtWorks Tech Radar**, "Architecture Fitness Functions" (Trial → Adopt)
- **ArchUnit / NetArchTest / Dependency-Cruiser**: example tools

---

## §1 Definition

**Fitness function**: an executable test or check that decides **whether the architecture still meets a declared invariant**. A failure means that the architecture has drifted or violates what was agreed.

How it differs from ordinary tests:
- **Unit / e2e tests** check **business correctness** ("can the user finish flow X?")
- **A fitness function** checks **structural correctness** ("is module X still a leaf without dependencies; is p99 still < 100ms; is the DAL still the only way to the DB?")

---

## §2 Classification (selected from the taxonomy of Ford et al.)

The book has more dimensions: Temporal, Intentional vs Emergent, Domain-specific, Coverage, Proactivity and others. The 2nd ed 2022 reframes them as Scope/Cadence/Result/Invocation/Proactivity/Coverage. This page takes only the 4 common dimensions with the highest ROI:

| Dimension | Option | Meaning |
|---|---|---|
| **Atomic vs Holistic** | atomic | Tests a single attribute (such as latency alone) |
|  | holistic | Behavior under a combination of attributes (latency still < 100ms at 50% CPU) |
| **Triggered vs Continuous** | triggered | Runs on CI / commit / merge |
|  | continuous | Monitored continuously in production (integrated with §5) |
| **Static vs Dynamic** | static | Needs no running code (grep / AST / dep graph) |
|  | dynamic | Needs running code (load test / chaos) |
| **Automated vs Manual** | automated | CI gate |
|  | manual | Code review checklist / quarterly audit |

This page focuses on **triggered + static / dynamic + automated** (highest ROI). Use manual ones only where automation is not possible.

---

## §3 Typical fitness functions

### 3.1 Module dependencies / layers (static + automated)
- No circular dependencies: `go vet` / `dep-cruiser` / ArchUnit `slicesShouldBeFreeOfCycles()`
- No layer violations: `domain` does not depend on `infrastructure`; `infrastructure` cannot import a `web` handler
- Tools: ArchUnit (Java) / dep-cruiser (JS/TS) / go-arch-lint (Go) / PyTestArch (Python)

### 3.2 Data access points (static + automated)
- **Invariant**: DB operations may go only through a specific module (such as the `repository/` package); outgoing HTTP may go only through a specific client package
- **Go example**: a linter checks that no other package can `import "database/sql"` or an ORM package, and that business code cannot `import "net/http"`
- **In other stacks**: Python: check that modules outside the DAL do not `import sqlalchemy`; JS/TS: an eslint rule that stops `import 'pg'` outside the service layer

### 3.3 Performance budget (dynamic + automated)
- p99 latency < 100ms: CI runs a benchmark / load test against the budget
- bundle size < N kB: CI gate with webpack-bundle-analyzer / size-limit
- cold start < N ms: benchmark + threshold (for serverless / CLI / mobile startup / container scale-to-zero / plugin host; not needed for a backend service that is always running)

### 3.4 Complexity limits (static + automated)
- Cyclomatic complexity of a function ≤ 10: gocyclo / radon / eslint complexity rule
- Lines in a file ≤ 500: linter rule
- Number of APIs ≤ N: check of the API gateway config

### 3.5 Security invariants (static + automated)
- No hard-coded secret: gitleaks / trufflehog / a custom grep
- HTTPS only: lint config
- No SQL built by concatenation: linter (sqlc / check of ORM use)

### 3.6 Interface stability (dynamic + automated)
- OpenAPI breaking changes: oasdiff / openapi-diff
- proto breaking changes: buf breaking
- Backward compatible DB migrations: linter (pt-online-schema-change compatibility)

---

## §4 How to implement

### 4.1 Three principles to start with

1. **Every fitness function must have an owning decision record** (an ADR or an equivalent record of the reason): which decision's invariant does it test? Without a record, someone will delete it without a second thought. A newly found guardrail may start with a reason comment; **promote it to an ADR when it encodes a material architecture invariant**
2. **Fail loud, fail early**: CI turns red, not just a warning; also run it in the local pre-commit
3. **Every function must have a name + reason**: the commit message / config says why this function exists, so that whoever wants to delete it later knows the tradeoff

### 4.1.1 From standards to health checks

A team's development standard should become health checks of the project, not only human review. First classify every rule:

| Type | What it can check | Executed by |
|---|---|---|
| Deterministic | Files/directories, IDL, generated artifacts, configuration, dependency locks, CI, coverage, commands, log fields, trace fields | Script, lint, test, CI |
| Agent review | Whether layers are bypassed, domain boundaries, component responsibilities, whether tests are effective, conformance to the Spec, error/degradation semantics | bounded agent prompt + evidence packet |
| Manual | Anything that needs a real account, a real device, external approval, a production window or human judgment | Manual evidence + owner + due date |
| Not automatable yet | Anything without a stable input or tool today | Record of the gap + automation plan |

The health report contains at least: rule id, source of the rule, severity, check type, command or agent prompt, evidence, result, owner, CI behavior. The result can only be `pass`, `fail`, `blocked`, `inconclusive` or `not_applicable`. CI blocks only on `blocker` rules or on rules the team declared blocking; warning/info go into the report and need an owner, and are never disguised as passed.

Scripts establish facts; agents make judgments. Do not let an agent guess whether a file exists, what the coverage is or whether CI is configured, and do not let a script replace architecture judgment with grep. Without concrete evidence, no check of any type may be written as `pass`. An `agent_review` that has no concrete evidence, timed out, covered too little or returned only generalities must be `inconclusive`. A `manual` check must be `blocked` or `inconclusive` until the manual evidence arrives. A `not_automatable_yet` check must be `blocked` or `not_applicable`, with the gap and the automation plan recorded.

The existence of a field does not prove that the chain is correct. grep/lint can prove only that a log field, trace field, request header or config item is present. Propagation across HTTP/RPC/MQ/worker/client may be written as `pass` only after an integration test, E2E/host smoke, observed runtime evidence or an explicit `agent_review` judgment has supplied the rest.

**When grep is not enough, prefer an AST. The AST in the standard library is the usual zero-dependency path. Do not reach for it by reflex, but do not fall back to a grep smell or defer to `not_automatable_yet` just because no third-party tool is installed either.**

- For a deterministic check of a code shape ("does the boundary return an ad-hoc error dict?", "does the exported function pass ctx?"), grep both matches lookalike text in comments/strings and is easily bypassed by rewriting. It counts only as `smell-grep / advisory`: a hit means look into it, and clean does not mean compliant.
- To make the check `deterministic`, **first look at existing tools/lint options + the owner's decision.** When no third-party tool fits, **Python `ast` and Go `go/ast` are the stdlib zero-dependency path.** For JS/TS, the TypeScript compiler API / ESLint / Babel parser are **not stdlib**: use them only when the repository already has them installed; otherwise record a tooling decision and do not claim zero dependencies.
- A custom checker **has real costs** (correctness, parser edge cases, maintenance; a check that looks simple may take several rounds to become stable). Write one only for a **narrow, high-value, enumerable invariant**, with a test harness: positive cases hit, negative cases raise no false alarm, and a bad scope reports `inconclusive`, not clean. For a shape that needs full type/data-flow analysis, **keep `blocked`/`inconclusive` + an automation plan**; do not ship a half-finished linter.
- An AST check is certain only about the **enumerated shapes**. Write its coverage (what it catches, which residual gaps are accepted) into the documentation and the result-schema. A clean run means only "none of the enumerated shapes was found".

### 4.1.2 Language basics conformance: example fitness functions

These cover the part of the `service-language-basics` standard that a machine can decide. They are **deterministic AST checks** (stdlib, without semgrep/ast-grep): parsing the AST avoids matching lookalike text in comments/strings and catches shapes that grep misses.

**Limits of the certainty:** the checks are certain only for the **enumerated shapes** below. They cannot decide semantically whether an error is really faked or ctx is really passed on. A clean run means "none of the enumerated shapes was found", **not full compliance**. ccl-skills only ships parts you can adopt; **they fire mechanically in the consuming repository** (connected to pre-commit / CI). ccl-skills cannot force an external repository, so this is opt-in. Until it is adopted, the standard still relies on salience + human review.

**LB-1: Python fakes an error with a return value at the boundary** (check_type: `deterministic`, enumerated shapes only)

- owner: `python-service-dev`; severity: warning → blocker (the consuming repository decides after adoption).
- Script: `python3 skills/testing-strategy/scripts/lang-basics-ast-check.py <transport_paths>` (stdlib `ast`, no third-party dependency). Test harness: `lang-basics-ast-check.test.sh`.
- scope: pass only transport / handler / view / router paths. **The pure / domain layer is exempt** (`Result` / `Either` are allowed there).
- Shapes it catches, including ones the old grep missed: `{"success"/"ok": False}` (any quotes), `{SUCCESS: False}` (constant key), `dict(success=False)`, `return (data, err/error/exc/e)`, `return (None, <msg>)`. **Lookalike text in comments / strings raises no false alarm** (the AST does not see it), so there is no `# lb-allow` suppression.
- Not covered: an ad-hoc `{"code":...,"message":...}`, which cannot be told apart from a legitimate envelope without type/flow analysis and is left out to avoid false alarms; an error object passed through a variable alias; and a fake dict nested deeper than the return root / one constructor layer / a `(body, status)` tuple, or built dynamically. That is the limit of the enumerated shapes, not a bug.
- Exit codes: `1` = hit (fail); `2` = invalid scope / syntax error (inconclusive, never reported as clean); `0` = none of the enumerated shapes found (**≠ full compliance**).
- result-schema: `{"rule_id":"py.error.boundary_return_fake","severity":"warning","check_type":"deterministic","status":"pass|fail|inconclusive","evidence":["file:line"],"owner":"python-service-dev"}`.

**LB-2: Go ctx propagation** (check_type: `deterministic` proxy)

- owner: `go-microservice-dev`; severity: warning → blocker (by layer).
- Script: `go run skills/testing-strategy/scripts/lang-basics-go-check.go <dir>` (go/ast; **use `go run` for a directory and `go build` first for a single file**, because `go run` takes a trailing `.go` as a source file). Test harness: `lang-basics-go-check.test.sh`.
- Shapes it catches: a call to `context.Background()` / `context.TODO()` in a function other than `main`/`init`. This is a common sign that the caller's ctx was dropped and a new root ctx was created, which loses cancel/deadline/trace propagation. It resolves the import name per file, so **both an alias (`import ctx "context"`) and a dot-import are caught**. `_test.go` is skipped, both when walking a directory and as an explicit file argument; so are `vendor`/`.git`/`testdata`/`node_modules`.
- **Limits of the proxy and accepted residual:** it is a proxy with few false alarms, not the full check "an exported IO function lacks a ctx parameter" (which needs `go/types`). **Accepted residual**, because fixing it would hit legitimate uses: ① a closure/goroutine inside `main`/`init` that calls Background is not reported (often a legitimate background worker); ② a local variable that shadows the context alias / the dot-imported name `Background` may raise a false alarm. A clean run ≠ every function passes ctx on correctly.
- Same exit codes as LB-1.

### 4.1.3 Client language basics conformance: example fitness functions

These cover the part of the `client-language-basics` standard (spec 006) that a machine can decide, for the four client surface stacks `web-react-dev` / `app-cross-platform-dev` / `miniapp-product-dev` / `terminal-cli-dev`. They map the language basics of Go/Python (layering = dependency direction, error contract, ctx/cancel propagation) to their client analogs.

**How clients differ from §4.1.2 (005):**

- **The ecosystem linter is the default executor, not an in-house script.** Go and Python have `go/ast`/`ast` in the stdlib without dependencies, and LB-1/LB-2 catch narrow invariants that `go vet`/`ruff` miss. Client language basics are **mostly covered by mature ecosystem linters already**: for JS/TS `eslint-plugin-react-hooks` + `@typescript-eslint` + `dependency-cruiser`, for Dart `dart analyze`+`flutter_lints`, for Kotlin detekt+Android Lint, for Swift SwiftLint. **So the deterministic half of client conformance = enforce the config of these ecosystem rules**, not rewrite them as custom checkers (duplicate work that only ever grows).
- **The AST of JS/TS / Dart / Kotlin / Swift is not in any stdlib.** A custom checker either depends on the toolchain of the consuming repository (TS compiler / custom_lint / detekt custom rule / SwiftLint custom rule), in which case **record a tooling decision and do not claim zero dependencies**, or it falls back to scanning source text (advisory-leaning; a hit means look into it). **Do not ship a half-finished custom parser** (see §4.1.1).
- The default rule set of each stack's analyzer is **thin**. RN has only 2 hooks rules by default; many SwiftLint safety rules are opt-in; Dart lints default to `info` severity and do not block CI until raised with `analyzer>errors:`; many detekt rules are inactive. **So turning the baseline on or up is itself a setup duty in every stack**; write it into the conformance config of the consuming repository.

**A. STD coverage in every stack (turn ecosystem rules on or up; never write your own).** Two families are STD in every stack: error handling (empty/broad catch, typed throw) + null safety (no forced unwrapping):

| Stack | Deterministic executor (ecosystem rules; need enable/config) |
|---|---|
| web/RN (JS/TS) | `react-hooks/rules-of-hooks`·`exhaustive-deps`·`set-state-in-effect`·`error-boundaries` (v6+); `@typescript-eslint/no-explicit-any`·`no-floating-promises`·`no-misused-promises`·`only-throw-error` (typed, needs `parserOptions.project`); `no-empty`; tsconfig `strict` (+`noUncheckedIndexedAccess`); dep-cruiser `forbidden`/`no-circular`, ESLint `no-restricted-imports`/`no-restricted-globals` |
| Flutter/Dart | `flutter_lints` baseline + `empty_catches`·`avoid_catches_without_on_clauses`·`only_throw_errors`·`use_rethrow_when_possible`·`unawaited_futures`·`discarded_futures`·`cancel_subscriptions`·`close_sinks`·`use_build_context_synchronously`·`avoid_dynamic_calls`; **raise the severity with `analyzer>errors:`** (the key gotcha) |
| Android/Kotlin | detekt `exceptions/*` (SwallowedException·TooGenericExceptionCaught/Thrown·PrintStackTrace)·`empty-blocks/EmptyCatchBlock`·`coroutines/*` (GlobalCoroutineUsage·InjectDispatcher·SleepInsteadOfDelay·SuspendFunSwallowedCancellation)·`potential-bugs/UnsafeCallOnNullableType` (`!!`)·`LateinitUsage`; turn on the inactive rules; Kotlin explicit-API compiler flag |
| iOS/Swift | SwiftLint `force_try`·`force_cast` (default) + enable the opt-in `force_unwrapping`·`no_empty_block`·`untyped_error_in_catch`·`weak_delegate`·`private_outlet`·`implicitly_unwrapped_optional` |

Authoritative sources: react.dev / typescriptlang.org / typescript-eslint.io / dependency-cruiser; dart.dev linter-rules+effective-dart; developer.android.com architecture + detekt.dev; swift.org API guidelines + realm.github.io/SwiftLint.

**B. Runnable checker in this repository** (no standard ecosystem rule + high value + few dependencies and few false alarms, on a par with LB-1/LB-2):

**CB-1: terminal `no-hardcoded-ANSI`** (check_type: `deterministic`, language-independent, Python stdlib without dependencies)

- owner: `terminal-cli-dev`; authoritative source clig.dev Output (capability-aware lib + `TERM=dumb`); severity: warning → blocker (the consuming repository decides after adoption).
- Script: `python3 skills/testing-strategy/scripts/client-terminal-ansi-check.py <src-path...> [--allow=<substr>]...`. Test harness: `client-terminal-ansi-check.test.sh`.
- Shapes it catches: a literal ESC encoding in the source (`\x1b` / `\x1B` / `\033` / `\e` / `\u001b` / `\u{1b}` / a bare ESC 0x1b) followed by the introducer **CSI `[` or OSC `]`**. OSC covers hyperlink/OSC-52 clipboard, which terminal §6 treats as a security boundary. It scans only source file extensions, so golden files/fixtures are not hit by mistake. `--allow=` exempts the paths of rendering/ANSI modules.
- Limits: it detects that a hard-coded CSI/OSC escape literal exists. It does **not** judge semantics (whether a capability lib / NO_COLOR / isatty guard is used = agent-review). It covers only the CSI/OSC introducers (charset `\x1b(`, DCS `\x1bP` and an ESC passed through a variable are not caught). It **does not follow symlinked directories** (os.walk default). A clean run = no hard-coded escape found in the walked, non-symlinked source tree, ≠ full compliance.
- Exit codes: `1` = hit; `2` = invalid/unreadable scope (inconclusive, never reported as clean); `0` = none found.
- result-schema: `{"rule_id":"terminal.ansi.hardcoded_escape","severity":"warning","check_type":"deterministic","status":"pass|fail|inconclusive","evidence":["file:line"],"owner":"terminal-cli-dev"}`.

> **miniapp `react-dom`/`TARO_ENV` conformance is executed by ESLint config, NOT a repository script** (see C). A regex/source-text Python checker for these was prototyped and **rejected**. In each adversarial-challenge round it produced a new defect of the SAME class (`/*` inside a string literal flipping the comment state, whitespace around `process.env . TARO_ENV`, multiline forms…). It was re-implementing a JS lexer in regex, which is the half-baked-parser anti-pattern (005 §4.1.2). JS/TS already has an AST linter. The correct executor is ESLint, which gets string/comment/whitespace state right for free. (CB-1 stays a script because terminal/CLI has NO ecosystem ANSI-aware linter and a byte-scan needs no JS parser.)

**C. Executor config template (the ecosystem linter is the default executor, not a script written in the repository)**

For miniapp, one ESLint config that the repository writes itself bans `react-dom`, bans DOM/BOM globals, and confines `TARO_ENV`. It runs on the real AST, so it handles string/comment/whitespace edge cases correctly (owner `miniapp-product-dev`; sources developers.weixin.qq.com js-support + docs.taro.zone envs):

```jsonc
// .eslintrc — mini-program build target (exempt H5 via an overrides block on *.h5.* / h5/**)
"rules": {
  // CB-2a: no react-dom (logic layer has no DOM); also bans react-dom/* and type-only imports
  "no-restricted-imports": ["error", { "patterns": ["react-dom", "react-dom/*"] }],
  // no DOM/BOM globals in mini-program runtime
  "no-restricted-globals": ["error", "window", "document", "navigator", "localStorage"],
  // CB-2b: TARO_ENV branching only in the adapter/platform layer — confine via an overrides block
  // that ENABLES this rule for src/**, then DISABLES it for src/adapters/** and *.{weapp,alipay,tt,...}.*
  "no-restricted-syntax": ["error", {
    "selector": "MemberExpression[property.name='TARO_ENV'][object.property.name='env'][object.object.name='process']",
    "message": "process.env.TARO_ENV branching belongs in the adapter/platform layer, not scattered"
  }]
}
```

Layering/dependency direction (**the main custom rule in every stack; no out-of-the-box rule exists**) goes into each stack's import-ban config in the same way: JS/TS dep-cruiser `forbidden`, Kotlin Konsist/ArchUnit or custom detekt, Dart custom_lint, Swift custom rules. For a single ban, use `no-restricted-imports`. All of these are **config of the consuming repository**, provided/maintained by the matching client `*-dev` owner; ccl-skills has no runnable script for them.

**D. Backlog (named owner + trigger; nothing half shipped):** The following need AST/type analysis or the stack's toolchain: the dispose lifecycle of each stack; cooperative cancellation (Swift Task `isCancelled`, RN useEffect abort); exceptions that are caught and lost even though the catch block is not empty; centralizing JS-TS finite values; and custom layering rules. Pick one up when a consuming repository of that stack turns on dep-conformance CI.

### 4.1.4 Test smell conformance: ecosystem executors for predicates a machine can decide

These lint rules cover three test smells from `test-code-authoring-patterns.md` §3 that a machine can decide: **conditional logic in a test** (Conditional Test Logic), **sleep in a test** (a common cause of Slow/Erratic), and **a test without assertions**. The principle is the one in §4.1.3: the ecosystem linter is the default executor, and **this section ships no checker of its own**. A cell without an ecosystem rule is recorded truthfully as agent-review (a person reviews by the §3 list as the backstop); do not build a half-finished parser.

All of this is **config of the consuming repository** (opt-in, with the same meaning of adoption as in §4.1.2), provided and maintained by the owner of the stack's `*-dev` skill. The six stack `*-dev` skills point here from their verify step. `terminal-cli-dev` reuses the Go/Python/JS row of its implementation language.

For Rust, a scan of the lint index at rust-lang.github.io/rust-clippy/master/index.html found no dedicated rule for any of the three columns, and the `assert*` lints are all about how assertions are written → agent-review. Sleep can be banned through `clippy::disallowed_methods` by listing `std::thread::sleep` in clippy.toml; the lint does not fire unless configured.

| Stack | Conditional logic in test | Sleep in test | Test without assertions |
|---|---|---|---|
| JS/TS unit, Jest (web/RN/Taro unit tests) | `jest/no-conditional-in-test`; plus `jest/no-conditional-expect` | No dedicated rule (scanned the rules table in the README of github.com/jest-community/eslint-plugin-jest) → agent-review (optional, per repo: core ESLint `no-restricted-syntax`, eslint.org/docs/latest/rules, to ban a bare `setTimeout` wait in tests) | `jest/expect-expect` |
| JS/TS unit, Vitest (`@vitest/eslint-plugin`) | `vitest/no-conditional-in-test` | No dedicated rule (scanned the rules table in the README of github.com/vitest-dev/eslint-plugin-vitest) → agent-review (optional: core ESLint `no-restricted-syntax`, eslint.org/docs/latest/rules, to ban a bare `setTimeout` wait in tests) | `vitest/expect-expect` |
| web E2E, `eslint-plugin-playwright` | `playwright/no-conditional-in-test` (recommended) | `playwright/no-wait-for-timeout` (recommended) | `playwright/expect-expect` (recommended) |
| Python, pytest | No ecosystem rule (scanned the PT set at docs.astral.sh/ruff/rules: PT009/PT015/PT017/PT018 are all about how assertions are written; none covers conditional logic in a test) → agent-review | Ruff `TID251` banned-api, listing `time.sleep` as banned (`[tool.ruff.lint.flake8-tidy-imports.banned-api]`; `# noqa: TID251` where it is really needed) | No ecosystem rule (scanned the PT set at docs.astral.sh/ruff/rules: none covers a test without assertions) → agent-review |
| Go | No ecosystem rule (scanned `golangci-lint help linters` v2.12.2 on a local machine: the closest are only `forbidigo`/`testifylint`/`thelper`, and none judges this) → agent-review | `forbidigo` pattern `^time\.Sleep$` (its `-tests` includes test files by default; use golangci-lint's file-based config to scope it to test files and exempt non-test paths) | No ecosystem rule (scanned `golangci-lint help linters` v2.12.2 on a local machine) → agent-review |
| Android/Kotlin | No ecosystem rule (scanned 11 pages under detekt.dev/docs/rules/: comments·complexity·coroutines·empty-blocks·exceptions·libraries·naming·performance·potential-bugs·ruleauthors·style. The closest is only `CoroutineLaunchedInTestWithoutRunTest`, which detects a coroutine launched outside runTest in an @Test, and does not judge this. The formatting page returned 404 and was not scanned; it wraps ktlint formatting and has no rule about test semantics) → agent-review | detekt `coroutines/SleepInsteadOfDelay` (on by default, needs type resolution; **reports only `Thread.sleep` in a suspend function/coroutine block**, so test code that does not suspend does not fire → agent-review) | No ecosystem rule (scanned the same 11 pages under detekt.dev/docs/rules/; the formatting page returned 404 and was not scanned, and wraps ktlint formatting) → agent-review |
| iOS/Swift and Flutter/Dart | No ecosystem rule (scanned realm.github.io/SwiftLint/rule-directory.html and dart.dev/tools/linter-rules) → agent-review | No ecosystem rule (scanned realm.github.io/SwiftLint/rule-directory.html and dart.dev/tools/linter-rules) → agent-review | No ecosystem rule (scanned realm.github.io/SwiftLint/rule-directory.html and dart.dev/tools/linter-rules; SwiftLint `empty_xctest_method` catches only an empty test method, not one that acts without asserting, so it does not count) → agent-review |

What `recommended` covers in the jest/vitest plugins changes with the plugin version, so **enable the rules above explicitly** in the config of the consuming repository, and go by the README of the version you use.

**How far the empty cells were searched.** Every empty cell comes from **scanning a named, official list of rules** (its URL or the local command is in the cell; checked in 2026-08; depth = the rule exists + its meaning matches; no sample was run per rule). "No ecosystem rule" = not found in that list, not an exhaustive search of the ecosystem. When a new rule appears, register it in the same way as table A; do not write your own.

Authoritative sources (checked in 2026-08; go by the version you use): github.com/jest-community/eslint-plugin-jest (rules table in the README), github.com/vitest-dev/eslint-plugin-vitest (README of `@vitest/eslint-plugin`), github.com/mskelton/eslint-plugin-playwright (rules table in the README + the recommended config in `src/plugin.ts`), docs.astral.sh/ruff/rules/banned-api and /settings (`[lint.flake8-tidy-imports.banned-api]`), github.com/ashanbrown/forbidigo (README; `-tests` defaults to true), detekt.dev/docs/rules/coroutines (SleepInsteadOfDelay on by default since v1.21.0, needs type resolution), eslint.org/docs/latest/rules (core `no-restricted-syntax`), rust-lang.github.io/rust-clippy (master lint index; `disallowed_methods`).

### 4.2 Order of adoption
In a new project, start with the cheapest:
1. **Linter rules** (syntax / naming / simple dependencies): no startup cost, immediate feedback in the local IDE
2. **Static dep graph checks** (no cycles / layers): minutes to connect dep-cruiser / go-arch-lint
3. **Invariant modes of existing tools** (gitleaks / breaking-change linter): 1 hour to connect
4. **Performance budget** (the most expensive, because it needs a stable load test environment): once the project is stable

### 4.3 With ADRs
When the Consequences section of an ADR promises to keep X, there should be a fitness function that checks it.

Example: ADR-0007 "DAL is only DB access point" → fitness function `no_db_import_outside_repository_pkg`.

Without a fitness function, the consequences are only a verbal promise and will be broken sooner or later.

---

## §5 Mapping to existing skills

| Kind of fitness function | Where it is integrated |
|---|---|
| Linter / static dep | CI gate of each stack-dev skill (`go-microservice-dev` / `python-service-dev` / `web-react-dev` / `app-cross-platform-dev` / `miniapp-product-dev`) |
| Performance budget | `testing-strategy/references/test-code-authoring-patterns.md` §3 (slow test heuristic) + runtime verification in `platform-observability` |
| Breaking change detection | `test-artifact-management/references/source-to-case-workflows.md` §D (schemathesis / Pact / Dredd): fitness functions at the contract layer |
| Security invariants | code review + the `code-review` skill (integrated in CI) |
| R&D standards conformance | `product-rd-workflow` owns the standards family and conformance map; this reference owns the executable invariant model; stack skills own concrete commands |
| Repo-local agent contracts | `agents-file-coverage-gate` for AGENTS.md coverage; `product-rd-workflow` decides when contract changes are required |

- Security-invariant reviews must route through `code-review`; the selected CLI keeps its local provider and model configuration.

### 5.1 Health check output

Prefer a stable machine-readable result so CI, dashboards, and agents can reuse it:

```json
{
  "rule_id": "go.contract.idl_first",
  "severity": "blocker",
  "check_type": "deterministic",
  "status": "pass",
  "evidence": ["idl repo found", "generated package imported by service"],
  "owner": "service owner",
  "ci_gate": true
}
```

For `agent_review` checks, include the prompt or review packet path and quote only the concrete finding summary, not the whole source. If the evidence packet does not allow a concrete judgment, emit `inconclusive` with the missing evidence; never convert it to `pass`. A health score is optional; blockers, failed gates, and evidence quality matter more than a single number.

---

## §6 Deliberately not adopted

| Concept | Reason |
|---|---|
| The whole philosophy of evolutionary architecture in *Building Evolutionary Architectures* (Ford et al.) | The complete philosophy is too heavy; this page takes only the actionable part, the fitness function |
| Mutation testing as an architecture fitness function | Mutation measures the quality of the test suite and is covered in `test-artifact-management/references/source-to-case-workflows.md` §C.1; not repeated here |
| The full chaos engineering set (Netflix Chaos Monkey and others) | A specific method for reliability fitness functions; belongs to the implementation layer in `platform-release-engineering` |
