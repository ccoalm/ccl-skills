# Workflows for deriving test cases from a source

Go through this list before you write a set of TCs. For each source (requirements, design, code, API contract) it names the **established derivation workflows** you can borrow. Each entry has the same parts: definition, when to use it, when not to, how to apply it in this scheme, and an example.

It complements `classical-test-design-techniques.md`. That page answers which technique a single TC uses (EP, BVA, Pairwise and so on); this one answers how to get from Sources A–E to a set of TCs.

`SKILL.md`, "Test Case Design", explains the columns of the case file, such as `Steps` and `Notes`.

## Sources, cited by name

- **Gojko Adzic**, *Specification by Example* (2011, Manning)
- **Matt Wynne**, *Example Mapping* (2015, Cucumber blog)
- **Lisa Crispin & Janet Gregory**, *Agile Testing* / *More Agile Testing*: ATDD
- **Figma Variants**: the official documentation
- **Stryker** (JS/TS/.NET) / **PIT** (Java) / **mutmut** (Python): mutation testing
- **Hypothesis** (David MacIver, Python) / **fast-check** (Nicolas Dubien, JS): property-based testing
- **schemathesis**: OpenAPI fuzzing
- **Pact** (DiUS): consumer-driven contract testing
- **Dredd** (Apiary) / **Prism** (Stoplight): keeping spec and implementation aligned

---

## A. Requirements document → test cases

### A.1 Specification by Example (SBE)

**Definition** (Adzic 2011): concrete examples are the core of an executable specification. Product, development and testing find the "key examples" together in a spec workshop, and each example becomes an acceptance test. **When the automated examples pass, the requirement is implemented.**

**Use it for** abstract requirements ("the user should be able to XXX"), work across teams or with contractors, and projects where a PO can take part in the workshop.

**Do not use it for** solo development or small changes. If nobody can join a workshop, fall back to A.2, Example Mapping.

**How to apply it here**:
- In the spec workshop, turn each acceptance criterion into 3-5 concrete examples, covering the happy path, a counterexample, a boundary and an error.
- Each example is one TC: its input goes in `Steps`, its output in `Expected result`.
- Name the place in the specification in `Notes`, such as `spec 3.2, example 2`.
- Automate the happy examples first, at the contract or integration layer.

**Example**:
```
Requirement: "An exported file can be downloaded for 7 days, then it expires"
SBE examples:
  - opened on day 1 after the export → can be downloaded
  - opened on day 8 after the export → expired (cannot be downloaded)
  - a file already downloaded is opened again → the expiry time does not change
  - across time zones, expiry follows the tenant's time zone (a UTC+9 tenant can still download at 23:59 on day 7)
→ 4 TCs; copy each example straight into Steps
```

### A.2 Example Mapping (the lightweight version)

**Definition** (Wynne 2015): one person or the Three Amigos derive TCs with cards in four colors:
- **Yellow card**: one user story
- **Blue card**: a rule or acceptance criterion
- **Green card**: an example (each rule has several)
- **Red card**: an open or blocking question that has to go back to the PO

Allow 25 minutes per story. If the cards explode (more than 10 green cards for one rule), the story is too big and needs splitting.

**Use it for** requirements that are vague or not yet settled, to expose ambiguity quickly, or when a full SBE workshop is not possible.

**Do not use it for** stable requirements with clear examples. Write the TCs directly and skip the extra process.

**How to apply it here**:
- Put a picture or a Markdown version of the example map into the pull request.
- Each green card is one TC, as in SBE.
- A red card is an unanswered question. **Do not write it into the case file as a TC**, because it has no `Steps` or `Expected result`. Put it in the list of open questions, or in the `blocked` column of `test/cases/test-matrix.md`, with the question and the PO as its owner. Write the TC once the question is answered.

---

## B. Design → test cases

### B.1 Variants → a state matrix, derived automatically

**Definition** (an engineering use of Figma Variants): a Figma component lists all its display states as Variants (properties and values). **Each combination of Variants is one TC.**

**Use it for** designs built with Variants or a design system, where the designer has already enumerated the states.

**Do not use it for** flat mockups without Variants. Fall back to the default Source B mapping in `SKILL.md`, where you identify the state families yourself.

**How to apply it here**:
- Fetch the component's list of Variants with Figma MCP.
- Each `(property=value)` combination is one TC, with `Feature` = `<Component> [state=value]`.
- Name the tokens in `Expected result` (color / spacing / typography), so that visual regression has something to compare.
- When N properties × M values explode, reduce them with Pairwise (`classical-test-design-techniques.md` §4).

**Example**:
```
Button Component Variants:
- type:  primary / secondary / danger
- size:  sm / md / lg
- state: default / hover / focus / disabled / loading

Full Cartesian product = 3 × 3 × 5 = 45 TCs
Pairwise (PICT) ≈ 15 TCs (covers every pair)
→ write 15 TCs, one Variant combination each
```

### B.2 Prototype links in the design → flow TCs

**Definition**: a Figma prototype connects frames with interactions into a flow. That flow is already the sequence of steps for an e2e test case.

**Use it for** designs with prototype links, not static mockups.

**How to apply it here**:
- Each main path through the prototype is one e2e TC.
- `Steps` is the sequence of interactions in the prototype.
- `Expected result` is what can be observed in the final frame.
- For a main path that is **high-risk or uncertain**, add an exploratory charter (`classical-test-design-techniques.md` §5). A routine path that is already automated as a TC needs no charter.

---

## C. Code → test cases

### C.1 Mutation testing, to check whether the TCs you wrote are enough

**Definition** (PIT / Stryker): a tool changes the code automatically (deletes a line, turns `>` into `>=`, turns `true` into `false`) and runs the existing test suite again. **A mutant that survives points to a missing TC.**

**Use it for** checking critical paths, core algorithms and high-risk modules after the first round of TCs.

**Do not use it for** the UI layer or I/O-heavy code, where many mutants survive because the assertions sit at the wrong layer, often not because a TC is missing. A full run is expensive, so run it per module, as needed.

**How to apply it here**:
- Do not write it into the case file as a TC. Mark the module `[mutation-checked: 88%]` in `test/cases/test-matrix.md`.
- Work back from each surviving mutant to one TC (`Steps` = "cover the behavior of line X, which the mutant changed"; `Expected result` = an assertion catches the mutant).
- Tools: PIT for Java, Stryker for JS, mutmut for Python, go-mutesting for Go

### C.2 Property-based testing, to state invariants

**Definition** (Hypothesis / fast-check): instead of `f(2) == 4`, write "for every x, f(x) satisfies P(x)". The framework generates 100+ inputs to test P, and on failure shrinks them to the smallest counterexample.

**Use it for** pure functions, algorithms, serialization, state machine invariants and round trips (encode → decode == identity).

**Do not use it for** code with heavy side effects or many external dependencies, or business logic with many branches whose invariant you cannot state clearly.

**How to apply it here**:
- In the TC, `Steps` says "run P on N generated inputs" and `Expected result` says "P holds for all of them; otherwise report the smallest counterexample".
- Put the TC in the `unit` column of the test matrix and mark it `[property-based]`.
- Tools: hypothesis for Python, fast-check for JS, jqwik for Java, gopter / rapid for Go

---

## D. API contract → test cases

### D.1 Schemathesis: generate from OpenAPI, and fuzz

**Definition**: it reads the OpenAPI spec, generates requests for each endpoint, both ones that match the schema (the valid side) and all kinds of mutations (the invalid side), and checks that each response conforms to the spec. It uses Hypothesis underneath for shrinking.

**Use it for** APIs that already have an OpenAPI / Swagger spec, when you want contract tests with few handwritten cases to maintain.

**Do not use it for** a spec that is incomplete or inaccurate. Fix the spec before you automate tests from it.

**How to apply it here**:
- You do not write TCs by hand. Run `schemathesis run` as a CI step.
- Put `schemathesis: <endpoint count>` in the `contract` column of the test matrix.
- A bug where schema and implementation have drifted apart goes through the Source E flow as a regression.

**Watch out**: you still need a stable environment, auth setup, controlled seed data, endpoints marked as non-destructive (so that no DELETE/POST hits production data) and rate control. The quality of the spec decides the quality of what is generated.

### D.2 Pact: consumer-driven contract tests

**Definition** (DiUS): the consumer writes down what it expects the provider to return, which produces a pact file. The provider's CI pulls the pact, replays it and checks that the provider satisfies it. **It does not test end-to-end integration; it pins the contract.**

**Use it for** microservices, or several consumers sharing one provider, when a provider change might break a consumer.

**Do not use it for** a monolith, or strongly typed RPC that is already checked statically (gRPC + proto).

**How to apply it here**:
- Do not write it into the case file. Put `pact: <consumer-count> consumers` in the `contract` column of `test/cases/test-matrix.md`.
- Version the pact files in a broker (Pact Broker / PactFlow).
- The consumer and the provider each run their own pact verification.

### D.3 Dredd: spec examples → a sanity check against the real backend

**Definition** (Apiary): it takes the examples in the spec, calls the real backend with them and checks that the responses conform to the spec. It is a blunt contract sanity check.

**How to apply it here**: run `dredd` as one CI step. It complements Schemathesis: Schemathesis works on the fuzz side (many requests generated from the spec), Dredd on the example side (one check per spec example). Mark the `contract` column of the test matrix `dredd`.

### D.4 Prism: one spec, two uses (mock and validation proxy)

**Definition** (Stoplight): Prism can use the same spec in two ways:
- **Mock server**: it serves a mock, so that a frontend or another consumer can develop and write TCs before the provider is ready. **This tests the frontend against the mock**, not against the real backend.
- **Validation proxy**: it sits in the path of real requests and checks that requests and responses conform to the spec.

**Use it for**:
- Mock mode: when the consumer ships before the provider, or the frontend needs an isolated development environment
- Proxy mode: when there is already real traffic and you want a light check for spec drift. It complements Schemathesis and neither replaces the other: Schemathesis fuzzes with synthetic requests, the Prism proxy checks real traffic

**How to apply it here**:
- Mock mode: mark the `contract` column of `test/cases/test-matrix.md` `prism-mock`. Point out that the frontend TCs actually hit a mock, so a separate end-to-end smoke test is needed to prove the real integration.
- Proxy mode: use it as CI middleware or as a check in the canary environment. It is infrastructure, so it does not become a TC.

### D.5 Advanced contract shapes → TC mapping (this scheme's own rules)

The mapping below is this scheme's own, not one of the established workflows in D.1-D.4. When you meet one of these shapes, name it explicitly; do not treat it as an ordinary endpoint:

| Shape | TC implications |
|---|---|
| Versioned paths (`/v1/x` and `/v2/x` coexist) | Treat them as two modules, unless they share the implementation. Cross-version contract TC: `/v1` consumer must still work after `/v2` ships (deprecation window). |
| `oneOf` / `anyOf` / discriminator | One success TC per discriminator branch + one failure TC for unknown/missing discriminator. Polymorphic response: assert the discriminator field is present and matches the body shape. |
| Vendor extensions (`x-rate-limit`, `x-idempotency-key`, `x-tenant-scoped`, etc.) | Each `x-` extension implies a TC: rate-limit exceeded → 429; idempotency key replay → same result; tenant-scoped → cross-tenant 403. Don't ignore them just because OpenAPI doesn't standardise. |
| gRPC server-streaming RPC | TC dimensions: first chunk arrival, mid-stream cancellation, server-side EOF, error mid-stream, slow consumer / backpressure. |
| gRPC client-streaming / bidi RPC | TC dimensions: half-close semantics, interleaving, deadline propagation, partial submit + server response. |
| GraphQL subscriptions | TC dimensions: subscription start handshake, first event, reconnect-with-resume, server termination, client disconnect. |
| GraphQL nullability | Each non-null field with `@deprecated` or downstream-dependent → TC for the propagation when downstream returns null. |

---

## E. Bug report → test cases

The main mapping, from bug fields to TC fields one by one, is in `SKILL.md`, Source E.

### E.1 Laying out a TC for a heisenbug or race that has no stable reproduction

The standard form, `Steps` plus `Expected result`, cannot hold a race or heisenbug that does not reproduce reliably. Use an invariant assertion instead of a single expected output, plus stress parameters and a flake budget:

| Field | Content for unreproducible bugs |
|---|---|
| Feature | `[regression][race]` or `[regression][heisenbug]` + concise label |
| Preconditions | Trigger envelope: concurrent N workers / cache-cold / network latency Xms / specific db pool size — list every input dimension you *suspect* matters |
| Steps | Stress params: "loop M iterations, K parallel goroutines/threads, seed=S if reproducible; capture full trace on first occurrence" |
| Expected result | Invariant assertion (NOT a single expected output): "no two threads observe stale-and-fresh in the same iteration" / "transaction.committed_at strictly monotonic" |
| Priority | P0 (regression of unknown frequency is still a regression) |
| Notes | Original RCA link + flake budget ("acceptable rerun rate < 0.1%; above this re-open the bug") + log/trace artefact pointer + seed value(s) that have reproduced |

The TC then ships as a stress/property test in the codebase (route to
`testing-strategy` for the layer call — usually integration or scenario with
explicit stress harness). It validates the invariant, not the exact symptom.
Flake budget is the honest part: race fixes rarely give 100% reproducibility.

---

## Quick selection table

| Situation | Use |
| --- | --- |
| Abstract requirements document, and a PO who takes part | SBE workshop |
| Abstract requirements document, working solo | Example Mapping |
| The Figma design uses Variants | Variants → a state matrix, derived automatically |
| The Figma design has a prototype flow | Each prototype path = an e2e TC |
| TCs are written and you want to know what is missing | Mutation testing |
| Pure functions, algorithms, invariants | Property-based testing |
| An OpenAPI spec, and contract tests without upkeep | Schemathesis |
| Several consumers share a provider | Pact |
| A quick sanity check of OpenAPI against the implementation | Dredd / Prism |

---

## Workflows we deliberately leave out

| Workflow | Reason |
| --- | --- |
| BDD Gherkin (Given / When / Then keywords) | Our three columns, `Preconditions` / `Steps` / `Expected result`, are equivalent; Gherkin keywords are not required (same position as `classical-test-design-techniques.md`) |
| The full Three Amigos / Spec Workshop | It is team process and culture; route it to `product-rd-workflow` |
| LLM-assisted generation (Diffblue Cover / Copilot test gen) | This skill is itself LLM-assisted generation; "use another LLM tool" adds nothing |
| Postman / Newman | Tools for running requests and managing collections, not a way to derive cases |
| Automated visual diff with Chromatic / Percy / Applitools | That is how visual regression is implemented; see `classical-test-design-techniques.md` §8 |
| User Story Mapping (Jeff Patton) | A product discovery and roadmap tool that does not directly yield TCs; route it to `product-rd-workflow` |
