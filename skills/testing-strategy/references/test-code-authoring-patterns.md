# Test code authoring patterns

The craft of writing the test code itself, for any stack. The main body of testing-strategy says what to test and at which layer; this page says how the test code itself should look.

It does not replace the stack-specific dev skills (pytest fixture details → python-service-dev; Go table-driven syntax → go-microservice-dev). It covers only patterns that hold across languages.

## Sources (cited by name, checkable)

- **Gerard Meszaros**, *xUnit Test Patterns: Refactoring Test Code* (2007, Addison-Wesley): the authority on test smells, the classification of test doubles, and fixture patterns.
- **Roy Osherove**, *The Art of Unit Testing* (2nd ed. 2013, Manning): test naming conventions.
- **Steve Freeman & Nat Pryce**, *Growing Object-Oriented Software, Guided by Tests* (2009, Addison-Wesley): outside-in / London school TDD.
- **Martin Fowler**, "Mocks Aren't Stubs" (martinfowler.com, first published 2004; significant 2007 revision): where behavior verification ends and state verification begins.
- **Daniel Terhorst-North**, "Introducing BDD" (dannorth.net, 2006): origin of Given-When-Then.
- **Nat Pryce**, "Test Data Builders: an alternative to the Object Mother pattern" (natpryce.com, 2007): Test Data Builder.
- **Official Go wiki**, Table Driven Tests (go.dev/wiki/TableDrivenTests): the mainstream pattern in the Go community.
- **Brian Marick**, "How to misuse code coverage" (exampler.com/testing-com/; the copyright page says 1997, some indexes say 1999): coverage is not the goal.

---

## 1. AAA / Given-When-Then structure

**Definition:** split a test into 3 parts: **Arrange** (set up the preconditions) → **Act** (run the code under test) → **Assert** (check the result). The BDD equivalent is **Given** / **When** / **Then** (Terhorst-North 2006). Meszaros uses 4 parts in *xUnit Test Patterns*: Setup / Exercise / Verify / Teardown. The framework usually handles Teardown, so daily practice comes down to 3.

**When to use:** every test should have 3 clear parts by default. A blank line between them is enough; comments are optional.

**When not to use:** a single row of a parameterized or table-driven test does not need its own 3 parts. The structure around the table is already AAA.

**In practice:**
- Separate the parts with one blank line.
- One test has one AAA group. A test with more than one group should be split into more than one test.
- The comments `// Arrange` / `// Act` / `// Assert` are optional; leave them out when the names are clear.
- A BDD framework (Cucumber / Behave) can use the Given/When/Then keywords directly.

**Example:**
```python
def test_export_request_returns_signed_url_when_user_has_quota():
    # Arrange
    user = create_user(quota_remaining=1)
    fake_storage = FakeStorageBackend()

    # Act
    result = export_service.request(user, fake_storage)

    # Assert
    assert result.signed_url.startswith("https://storage.example/download/")
    assert result.expires_at > now()
```

---

## 2. Naming tests

**Definition** (Osherove): a test name states 3 things: the unit under test, the scenario and the expected behavior. By stack:

- **Python (pytest)**: `def test_<unit>_<scenario>_<expected>()`
- **Go**: function name `func TestXxx(t *testing.T)`; express the scenario with `t.Run("scenario_<expected>", ...)`; in a table, the row field `name string` carries the scenario
- **Java / C#**: `<UnitName>_<Scenario>_<ExpectedBehavior>`
- **JS (mocha / Jest / Vitest)**: `describe("<unit>", () => { it("should <expected> when <scenario>") })`
- **Dart (flutter_test)**: `testWidgets('<unit> should <expected> when <scenario>', ...)`

**When to use:** for every test name. Names that say nothing, such as test1 / testFoo / testCase, are not accepted.

**When not to use:** a very short one-off helper test, for example for temporary debugging, may have a looser name, but do not commit it.

**In practice:**
- Block in code review: if the name does not tell what is tested, in which scenario, and what is expected, reject it and ask for a rename.
- If the name gets long, split the unit under test. "The name is too long" is not an excuse; shortening the name only hides that the test covers too much.

**Example:**
```
✅ test_export_request_returns_signed_url_when_user_has_quota
✅ test_export_request_returns_403_when_user_quota_exhausted
✅ test_export_request_returns_429_when_rate_limit_exceeded
❌ test_export_1 / test_export_basic / test_happy_path
```

---

## 3. Test smells

**Definition** (selected from Meszaros 2007 and classifications derived from it): anti-patterns in test code. The book lists 15 top-level smells in three groups, code/behavior/project (5/6/4; see "All Test Smells" on xunitpatterns.com; variants and aliases below them are not counted). These are the ones that come up most in daily review. Some names and thresholds are this team's heuristics, not wording from the book.

| Smell | Meaning | Consequence |
|---|---|---|
| **Fragile Test** (Meszaros) | Fails when an implementation detail changes | Refactoring becomes expensive |
| **Change-Detector Test** (a common kind of Fragile Test; the name is a team heuristic) | Asserts a snapshot of data that is expected to change (catalog/registry entries, version literals, enumeration counts, hard-coded lists) instead of behavior | Breaks CI on a routine data update, covers no behavior, and wastes time on "fixing tests" |
| **Erratic Test** (Meszaros; causes in the book include Interacting Tests / Unrepeatable Test / Resource Optimism / Test Run Wars) | Shared fixtures interact / order-sensitive / time-sensitive / assumes that an external resource is there | Flaky |
| **Assertion Roulette** (behavior smell) and its common cause **Eager Test** (in the book, a cause of Obscure Test) | One test holds several scenarios or several independent assertions | Failures are hard to locate and their messages mean nothing |
| **Slow Test** (from Meszaros; the thresholds are **team heuristics**: warn when a single unit test takes > 100ms or the whole unit suite > 30s) | Slow feedback, so developers skip it | See the exemption by layer under "When to use" below |
| **Conditional Test Logic** (Meszaros) | The test body contains if/else/loop (except iterating the cases of a table, see §8) | Nobody can tell what is really tested |
| **Mystery Guest** (Meszaros, a cause of Obscure Test) | Depends on an external file or data without declaring it | Unreadable and not reproducible; also flaky when the resource changes (Resource Optimism) |

**When to use:** go through this list in code review, when refactoring and when tracking down a flaky test. Enforce the Slow Test thresholds strictly only for the **default fast unit test target** (unit layer). Integration / E2E / host-smoke / benchmark tests must have their own, wider budget. Separate them by marker (such as `@pytest.mark.integration` or Go's `-short`), or isolate them as a suite of their own with an include list in the runner configuration. Prefer the include list for lanes such as perf/stress: a list can be audited, while run-time skip markers rot silently (see `ci-fixtures-and-flake-control.md`, Coverage As Signal). Never mix them into the time budget of the unit suite.

**When not to use:** you need not memorize the names before writing a new test. Following the positive rules (§1, §2, §7 and so on) avoids most of them.

**In practice:**
- When the test matrix or a CI report shows a flaky test, first check it for the causes of an Erratic Test (time / order / external dependency).
- When one review finds ≥ 3 smells of the same kind, record them as technical debt to follow up; do not only mention them.
- Tools for automatic checks: pytest `-x --tb=short` + `pytest-flakefinder` / `pytest-randomly`; Jest `--bail`; Go `-race -count=10`.
- The subset a machine can decide (conditional logic / sleep / no assertion) must be handled through the lint executors registered per stack: `fitness-functions.md` §4.1.4. Ecosystem rules come first. Where there is no rule, a person reviews against the list in this section; never write a half-finished checker of your own.

**Example:**
```
Eager Test (bad):
def test_export_flow():
    r1 = service.request(...)
    assert r1.ok
    r2 = service.poll(r1.id)
    assert r2.status == "done"
    r3 = service.download(r1.id)
    assert r3.content_length > 0

Split into 3 tests (good):
def test_request_returns_ok_when_input_valid(): ...
def test_poll_returns_done_when_request_completed(): ...
def test_download_returns_non_empty_content_when_request_done(): ...
```

```
Change-Detector (bad): fails whenever the registry grows or the version goes up, and covers no behavior:
assert "fahrenheit" in SUPPORTED_UNITS         # snapshot of a catalog/registry entry
assert len(SUPPORTED_UNITS) == 7               # enumeration count
assert CONFIG["schema_version"] == 4           # version literal

Rewritten as an invariant / contract (good): still true when the registry grows or the version goes up:
assert "celsius" in SUPPORTED_UNITS                            # only if celsius is the documented base unit (contract anchor); see the criterion below
assert all(u in CONVERSION_FACTORS for u in SUPPORTED_UNITS)   # every unit must have a conversion factor (relationship invariant)
assert CONFIG["schema_version"] == CURRENT_SCHEMA_VERSION      # the migration reached the current version, not a literal
```
**How to tell:** if it reads like a snapshot of today's data, delete it. If it reads like a contract about how two pieces of data must relate, keep it. A Fragile Test fails when an implementation detail changes; a Change-Detector fails when **data that was always expected to change** changes. When a PR adds a provider, model or unit and you want to add a test, assert the relationship invariant (every entry has a conversion factor), not a specific name or count.

**When a literal may stay** (so that a valid contract or regression test is not deleted as a snapshot): asserting a literal value is legitimate only when that value is itself the guaranteed behavior:

- a name promised to users or documented
- a wire/API or schema migration version that must not silently revert
- an entry of a security allowlist or denylist
- a compliance enumeration mapping
- a frozen regression case for a past defect

To decide, check that the value traces to a **documented** product/API/security contract or a past defect, not to the state you just read from the current implementation, and that the test name states that contract (such as `test_celsius_is_documented_base_unit` / `test_v2_envelope_field_stays_stable`). If both hold, keep it. Otherwise it is a snapshot: turn it into a relationship invariant. `"celsius"` in the example above is legitimate because the documentation promises it as the base unit, not because it happens to be in the registry today.

---

## 4. Fixture patterns: Object Mother / Test Data Builder

**Definition:** ways to construct complex test objects. The two main ones:

- **Object Mother** (Fowler, Meszaros): central factory methods named after typical scenarios, `aValidUser()` / `aBlockedUser()` / `aUserWithRole(role)`
- **Test Data Builder** (Pryce 2007): a fluent builder that combines freely, `UserBuilder().withRole("admin").withQuota(0).build()`

**When to use** (decide in this order):
1. **Follow the fixture convention the repo already has.** Use whichever is already established there, so that two styles do not run side by side.
2. In a new module without a convention: few scenarios (< 10) with stable names in the domain → Object Mother; many fields or frequent combinations → Test Data Builder.
3. The two can coexist: named mother methods that use a builder inside.

**When not to use:** for a test of a single primitive field. Pass the parameter inline; it needs no builder.

**In practice:**
- `test/helpers/<entity>_mother.py` or `test/helpers/<entity>_builder.py`, shared by all tests of the module.
- A builder must have sensible defaults: `Build().build()` should create a valid minimal object, so that not every test has to list every field.
- Put no business logic (validation, derived fields) in the builder. That is the job of the code under test.

**Example** (Test Data Builder):
```python
# helpers/user_builder.py
class UserBuilder:
    def __init__(self):
        self._role = "user"
        self._quota = 100
        self._verified = True
    def with_role(self, role):
        self._role = role; return self
    def with_quota(self, q):
        self._quota = q; return self
    def build(self):
        return User(role=self._role, quota=self._quota, verified=self._verified)

# in the test
def test_admin_can_export_when_quota_zero():
    user = UserBuilder().with_role("admin").with_quota(0).build()
    assert export_service.allowed(user)
```

---

## 5. Behavior verification vs. state verification

**Definition** (Fowler, "Mocks Aren't Stubs", 2004; revised 2007): two choices of oracle:

- **State verification:** after execution, check the state of the object / database / return value. Preferred by the classical (Detroit) school.
- **Behavior verification:** use a mock to check that the code under test called its collaborator in the right way. Preferred by the mockist (London) school.

**When to use:**
- State verification: for pure functions and inside a single aggregate, where the observable output is clear.
- Behavior verification: for collaboration across a boundary (publishing a message, calling an external API, emitting a metric/log). The state is invisible there, so you must verify the call itself.

**When not to use:**
- Do not use behavior verification for internal implementation details ("called the helper N times"). It becomes a Fragile Test.
- Do not use behavior verification for a pure query ("called the DB once"). That is an implementation detail and breaks on refactoring.

**In practice:**
- Default to state verification. Use a mock only for side effects across a boundary (external IO / event emit / metric).
- Put the double at a boundary that is **expensive, nondeterministic, unsafe or irreversible, privileged, or unavailable** (model adapter / network / clock / device / executor of a deployment, migration or payment / operations that delete files). Doubles are also fine for unit isolation and deterministic fault injection (refusal, rollback, partial failure). Use the real implementation for everything else inside the boundary, **and run it only on isolated resources that the test owns**. A hand-made double for a real component proves only that the bridge moved the bytes, not that the component behaves as asserted. For integration/bridge tests, use a scripted boundary double + real tools/real executor. (A published-entry-path smoke still takes the real path; see `e2e-real-flow-testing.md`, Published Entry Path.)
- Behavior verification must assert an interaction that the business can observe ("called once with the right arguments"), not "called some helper".
- Use one style per test; mixing them is hard to read.

**Example:**
```
State verification (good):
result = signed_url_generator.generate(file_id, ttl=300)
assert result.expires_at == now() + 300

Behavior verification (good, because it crosses a boundary):
audit_log_mock = Mock()
service.generate(file_id, ttl=300, audit_log=audit_log_mock)
audit_log_mock.emit.assert_called_once_with(
    event="signed_url_generated", file_id=file_id, ttl=300)

Behavior verification (bad, tests the implementation):
service.generate(file_id, ttl=300)
internal_helper_mock.parse.assert_called_once()  # fails when a refactor changes parse
```

---

## 6. Reading coverage: a floor, not a goal

**Definition** (Brian Marick 1997 / industry consensus): code coverage is a floor detector ("which lines never ran"), not a quality goal ("this line is tested well"). Common kinds:

- **Line coverage:** by line; the lowest bar.
- **Branch coverage:** by conditional branch; stronger than line.
- **MC/DC** (Modified Condition/Decision Coverage): every boolean sub-condition has independently affected the decision. **Used only for functional safety: DO-178C aviation / medical / automotive.** Ordinary business code without a regulatory requirement does not need it.
- **Mutation coverage** (see source-to-case-workflows §C.1): the only real proxy for "tested well".

**When to use:** set a floor in CI (such as line 60% / branch 50%) so that coverage cannot collapse, and set a specific target for critical-path modules (line 90%). Where the numbers come from: 60%/90% match the 60% acceptable / 75% commendable / 90% exemplary tiers of "Code Coverage Best Practices" on the Google Testing Blog (2020). The same article argues against one threshold mandated from the top, so start the floor from the repository's current state and ratchet it up. Branch 50% is a team heuristic without an external authority.

**When not to use:**
- **Never make 100% a KPI.** Forcing 100% produces lazy assertions such as `assert result is not None`.
- **Never use the average coverage of the whole repository as a PR gate.** A single PR should not be held responsible for how the whole repository's coverage moves.

**In practice:**
- CI floor: line coverage of the whole repository ≥ X%. To stop a well-covered large file from subsidizing a bare one, use a per-file gate instead (the team sets the threshold; see `ci-fixtures-and-flake-control.md`, Coverage As Signal).
- **"PR coverage must not drop" has exceptions.** A cleanup PR that deletes redundant tests, removes retired code or merges duplicate fixtures may lower coverage, but its description must contain a **preservation proof row**: `deleted: <test path/name>; preserved scenario: <TC-ID or behavior statement>; replacement: <test path or "still covered by <existing test>">; oracle parity: <why the assertion shapes are equivalent>; evidence: <command output / report ref>`. Without the row, treat the scenario as lost and block the PR. The reviewer uses the row to verify: running the replacement test should catch the mutant that the deleted test caught. An equivalent assertion does not mean that both tests ran; it means that both make the same business assertion.
- Give critical-path modules a ratchet of their own (such as `<critical-module> line ≥ 90% and branch ≥ 80%`); fill in the module names of the repo.
- Check periodically with mutation testing (see source-to-case-workflows §C.1). It costs less than chasing 100% line coverage and tells you more.
- Put the coverage report and the uncovered lines into a PR comment; do not count on developers to look. When the coverage gate fails, its output must name a clickable `path:line:col`. If the runner reports only file names, add a custom reporter that stays silent when green. Reporting only a file name forces the author to rerun everything locally to find the gap.
- Treat an uncovered line under a coverage gate **first as a candidate for deletion, then as a candidate for a new test.** When the gate correctly points at dead code or an unreachable branch, adding a test only locks the dead code in. Line coverage is necessary but not sufficient: it proves that the line ran, not that the feature works in the form it is delivered.

---

## 7. Test isolation

**Definition:** no test depends on the execution, state or order of another. Any subset in any order gives the same result.

**When to use:** every test should meet this by default.

**When not to use:** performance benchmarks, long-lifecycle scenarios, runtime smoke tests and the like may be exempt, but the exemption must have **all 4 fields: marker + reason + owner + review_at (when it expires or is reviewed again)**. A bare serial marker without an owner is not accepted, because it hides an order dependency. Where each stack keeps the 4 fields:

- **Python (pytest)**: kwargs of a custom marker, `@pytest.mark.serial(reason="...", owner="alice", review_at="2026-Q3")`
- **Go**: serial **must be marked explicitly**. A missing `t.Parallel()` does not mean serial: ordinary isolated tests often leave it out too, and that is not a serial exception. A serial test must have the comment `// serial: reason=... owner=... review_at=...` above the function, **or** an entry in the central registry `test/serial-tests.yaml`. CI lint enforces it: without a marker or a registry entry, a test is not serial. It is treated as an ordinary test that may run in parallel, so being unsafe in parallel is a bug, not a reason to leave out the marker.
- **Jest / Vitest**: Vitest `describe("...", { concurrent: false }, ...)` inside a concurrent parent, plus `--no-file-parallelism` across files / Jest `--runInBand`; the 4 fields go into a JSDoc comment above the describe block, or into the registry
- **JUnit 5**: `@Execution(SAME_THREAD)` + `@Tag("serial")`; the 4 fields go into the Javadoc of the test class
- **Flutter / Dart**: tests in one file run one after another by default, and files run in parallel unless you pass `flutter test --concurrency=1`; the 4 fields go into a `///` comment above the test description, which must include a `// owner: ...` line

**General fallback:** for a stack not listed above (such as Bun test / Playwright / Cypress / Android instrumented / iOS UI test), or when the native marker cannot hold the 4 fields, keep the metadata of all serial tests centrally in `test/serial-tests.yaml` (key = test path/name; value = `{reason, owner, review_at}`), and add a CI lint check: every test marked serial must appear in the registry.

**In practice** (remove the usual sources of broken isolation one by one):
- **Global mutable state:** module-level caches / singletons / process-level `ContextVar`. Reset them before each test, or isolate an instance with a fixture.
  - When a reset is easy to miss, the state is scattered and hard to enumerate, or the framework itself leaves something in the process, move up to **process-level isolation**: run each test in a new process (`spawn`, not `fork`, so that Linux/macOS/Windows behave the same). A module-level dict/set/`ContextVar` then physically cannot leak from one test to the next. Add a **timeout per test**, so that a hang becomes a failure you can report instead of a stuck run.
  - Costs and limits: every test pays for starting a process (spread it over parallel workers); fixtures and parameters must be serializable across processes (spawn refuses objects that cannot be pickled); leave room in the per-test timeout for slow but legitimate tests, so that a normal slow test is not killed as a hang.
  - **Use it only to remove contamination between tests.** If the suite tests process lifecycle, import order, connection reuse or concurrent cleanup, process isolation hides exactly those bugs; do not use it there. It is not on by default.
- **Shared DB / files:** give each test its own schema or temporary directory; use transaction rollback / `tmp_path` (pytest).
- **Order dependency:** expose it by forcing random order with `pytest-randomly` / `go test -shuffle on` / Jest `--randomize`.
- **Concurrency safety:** run in parallel whatever can run in parallel (`pytest -n auto` / `go test -parallel N`). A test must not use sleep to get around a race.
- **Time dependency:** **inject or centralize the clock** (inject a Clock interface, or use `freezegun` / `jest.useFakeTimers()` / `vi.useFakeTimers()`) and **freeze it in deterministic tests**. **Real time is allowed only in tests explicitly marked as benchmark / runtime-deadline / signature-window / replay**, and must have a reasonable bound instead of assuming that the run is fast enough.

**Example:**
```python
# bad: depends on module state
counter = 0
def test_a():
    global counter
    counter += 1
    assert counter == 1
def test_b():
    global counter
    counter += 1
    assert counter == 2  # order dependency + global state

# good: each test is independent
def test_a():
    c = Counter()
    c.increment()
    assert c.value == 1
def test_b():
    c = Counter()
    c.increment()
    assert c.value == 1
```

---

## 8. Parameterized / table-driven tests

**Definition:** the same logic with different inputs. Use a table and a loop that expands into N cases instead of N test functions.

- **Go**: the mainstream pattern in the community (go.dev/wiki/TableDrivenTests); inside `t.Run(name, func() {...})` each row fails on its own
- **Python**: pytest `@pytest.mark.parametrize`
- **JS**: Jest / Vitest `it.each([...])`
- **Java**: JUnit 5 `@ParameterizedTest`

**When to use:** when setup and assertion shape are the same and only input/expectation change (boundary values / enumerations / equivalence classes; see `test-artifact-management/references/classical-test-design-techniques.md` §1 §2).

**When not to use:** when each row needs a completely different setup or the assertion shape changes. Separate tests are clearer.

**In practice:**
- Every row must have a name field (Go `name string`, pytest `ids=[...]`), so that a failure report shows which row is wrong.
- Put no logic in the row data (`{want: computeExpected(input)}` ← Bad); use a literal expected value.
- Number of rows, as a guide: 3-20 is fine; above 20, consider splitting the table or moving to property-based tests (see source-to-case-workflows §C.2).

**Example** (Go table-driven):
```go
func TestExportTokenTTL(t *testing.T) {
    cases := []struct {
        name    string
        plan    string
        wantTTL time.Duration
    }{
        {"free plan: 5 minutes", "free", 5 * time.Minute},
        {"pro plan: 1 hour", "pro", time.Hour},
        {"enterprise: 24 hours", "enterprise", 24 * time.Hour},
    }
    for _, tc := range cases {
        t.Run(tc.name, func(t *testing.T) {
            got := computeTTL(tc.plan)
            if got != tc.wantTTL {
                t.Errorf("plan=%s: got %v, want %v", tc.plan, got, tc.wantTTL)
            }
        })
    }
}
```

---

## 9. Porting tests across stacks: port the adversarial input itself

When you port or mirror the tests of one stack to a sibling stack (Go adapter tests to a Python adapter, or the other way around), **port the adversarial input itself**, not only the shape of the assertions:

- **Bring over the semantic class of the attack:** mixed-case or aliased header / metadata keys, malformed or illegally encoded input, forged trusted-only fields, boundary values. **Inject it through the real ingress boundary of the target stack** instead of copying the source stack's raw bytes. Copy raw non-UTF-8 bytes only when the target's production path really receives raw bytes. Otherwise port the matching semantic class: the same attack intent, in a form that the target's decoding/entry point can express. Do not test a fake path that production can never reach.
- **Always use synthetic credentials + a scratch/synthetic target** for adversarial fixtures: no real secrets, no real/production endpoints (the same rule as in the main SKILL, which allows the matrix to run only against scratch targets). Porting a forged trusted header with real credentials "to make it more realistic" leaks tokens and leaves audit events in a real system. But "synthetic" does not mean **stubbing with an auth bypass**: a synthetic credential must be **structurally valid and go through the target stack's real verification/parsing path** (use a test issuer/key). Otherwise the forged-trusted-field test never reaches a real verifier and tests nothing. If you cannot construct it safely, record `safe-unavailable` + the residual risk.
- **Run at every documented ingress boundary**, not only at the public edge. That the public gateway strips the attack does not mean an internal trusted caller cannot forge the same field. First draw the trust-boundary map, then run the adversarial fixtures once at the externally reachable boundary and once at the internal trusted one; record a difference as intentional-divergence.
- **A port that moves only the assertions and replaces the input with clean/canonical values silently loses the original test's coverage.** It is still green on the new stack, but the hostile path it was meant to guard is never tested (a false green). Reconcile the **input fixtures** with the source tests one by one, not only the expected output. Every difference is either recorded as intentional-divergence or is a gap: coverage lost in the port. **Never leave one out silently.**
- **The authority is the documented contract, not the behavior of the source test.** The source stack may be testing a legacy bug, and copying it would carry the bug into the sibling stack and break the safer canonical contract. When you find that the source behavior is unsafe, record a `legacy-bug-closed` divergence; do not inherit it silently.
- **Prove with mutation that the ported test really catches a defect, but mutate the implementation/oracle, not the adversarial input itself.** After you **break the new stack's defense** (remove the strip/verification, let the forged field through), the ported test should turn RED. Or remove/normalize the adversarial fixture temporarily and see whether coverage drops. Always mutate in scratch and temporarily; afterwards **restore + check for a clean diff**, so that a weakened fixture is never committed and the defense lost for good. Note that with a correct implementation, a test fed adversarial input should **PASS**: it asserts that the system handled or refused the input correctly. Never write "feeding adversarial input must fail" into the assertion (compare §5, behavior verification, and the mutation requirement in the main SKILL).

This applies the main skill's "port/mirror enforcement guard, parity item by item" rule to **test code across stacks**. That rule is about enforcement guards; this one is about input fidelity in any test ported across stacks.

---

## 10. Sweeping old assertions after a behavior correction

When a change **corrects** a behavior (compliance / contract / privacy / spec-conformance fix), the entry rule requires you to find the assertions that pin the old behavior, sweep every layer, and rewrite them to the corrected contract in the same change. This section explains why:

- **The old behavior is always pinned somewhere.** A defect that reached production usually had tests, and those tests encode it as intended. An assertion that says "this response must carry X" is a load-bearing claim that X is correct, so the correction is bound to turn it red. That red shows the rule working; it is not a regression. The rewritten assertion is what stops the old behavior from coming back.
- **List the layers from what the change itself can reach:** unit, contract, integration, host/E2E smoke, fixtures and golden files. The assertion that pins the old behavior is often in the layer you did not plan to touch, and then CI finds it instead of you.

---

## 11. Default unset paths, stateful helpers and reviewing literals

The full text behind the entrypoint's `## Core Rules` on converting change-detectors in review, sweeping after a behavior correction, and default unset paths:

- Reviewers convert change-detectors to relationship invariants plus a minimal product-guaranteed anchor, never transient values. Keep a literal only when it traces to a *documented* product/API/security contract or past defect, not implementation state, and the test name states that contract. Otherwise, confirm that no behavior coverage is lost, then convert it to a relationship invariant.
- If coverage exists, extend or parameterize it instead of creating a new test function or file. Duplicate test structure wastes maintenance and produces misleading coverage numbers.
  - **When the change CORRECTS a behavior (a compliance, contract, privacy, or spec-conformance fix), the grep for existing coverage has a second job: find the assertions that PIN THE OLD, NOW-WRONG BEHAVIOR.** Sweep every layer that asserts it, not only the unit tests you are already editing. Rewrite each pinned assertion to the corrected contract in the same change (never delete it to go green; the corrected form is what stops the old behavior from returning).
- When a test pins an input in place of a production default path and that could mask caller behavior, also exercise the unset/default path at the lowest layer that actually resolves that default. A parameterized unit test suffices when the default is local; use the real command/demo only when the default is assembled across runtime/caller boundaries. For a helper that retains mutable state, caches, accumulates, or reuses a process/global resource, add a multi-call run when repeated calls can affect the observable contract, failure mode, resource lifetime, or caller-visible state (not when repeated calls are intentionally identical and only performance differs). A green test over only the convenient pinned input is not proof the default path works. (Tests that intentionally pin impossible/legacy/migration-only inputs are exempt.)

---

## Quick decision table

| While writing test code | Use |
|---|---|
| The structure of a single test is a mess | §1 AAA / GWT |
| The test name is unclear | §2 Naming |
| The test is flaky or refactoring is expensive | §3 Look for test smells |
| Complex objects are constructed again and again | §4 Object Mother / Test Data Builder |
| Mock, or check the state? | §5 Behavior vs. state verification |
| Worried about the coverage number | §6 A floor, not a goal |
| Results change with the order | §7 Isolation |
| Same logic, N inputs | §8 Table-driven |
| Moving a test to another language/stack | §9 Port the adversarial input itself |
| Old assertions turn red after a behavior fix | §10 Sweep old assertions |

## Walkthrough after writing tests (closeout checklist: go through every line before you commit)

After writing a batch of tests, go through these lines one by one. If any answer is "no", go back to that section and fix the test. Do not rely on your impression:

1. Does every test assert a **result** (return value / state / event), not only that the call did not raise? (§1/§5)
2. Does the test name read as **behavior and expectation**, not as a method name or number? (§2)
3. Is the test body free of conditional branches that decide whether an assertion runs or what it checks? (§3 Conditional Test Logic. The loop over the cases of a table-driven/parameterized test does not count; that is the good form in §8.)
4. Has repeated construction of complex objects moved into a factory/builder named by scenario? (§4)
5. Are several inputs to the same logic parameterized/table-driven instead of copied into several test functions? (§8)

---

## Deliberately not repeated (covered elsewhere)

| Pattern | Where |
|---|---|
| TDD red-green-refactor cycle | `superpowers/test-driven-development` skill |
| Classification of doubles (dummy/stub/spy/mock/fake) | `entry-rule-details.md`, "Reuse, Change-Detector Tests And Doubles" |
| Property-based testing | `test-artifact-management/references/source-to-case-workflows.md` §C.2 |
| Mutation testing | `test-artifact-management/references/source-to-case-workflows.md` §C.1 |
| Choice of test layer (unit/integration/E2E) | step 3 of "Workflow" in the `testing-strategy` SKILL.md; the checklist per layer is in `entry-rule-details.md` |
| Outside-in vs. inside-out TDD (design philosophy) | Read GOOS (Freeman & Pryce 2009) yourself; this page does not replace the book |
| Snapshot testing | Specific to the tool (Jest `toMatchSnapshot()` / `vitest-image-snapshot`); in the implementation part of each stack-dev skill |
| Golden file / Approval tests | In the release-ops / feature-playbook references of each stack-dev skill (snapshots of generated artifacts, API responses and reports) |
| Contract tests | `test-artifact-management/references/source-to-case-workflows.md` §D (schemathesis / Pact / Dredd / Prism) |
