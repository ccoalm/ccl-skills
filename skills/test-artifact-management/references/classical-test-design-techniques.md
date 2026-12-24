# Classical test design techniques

Before you write a new batch of TCs, go through this list and check that no established technique has been missed. Each entry has the same parts: definition, when to use it, when not to, how to apply it in this scheme, and an example.

The list does not replace the published literature. It maps that literature onto our pipeline: the Bitable, the test matrix, the five sources and the report.

Names such as `操作步骤` (steps) and `预期结果` (expected result) are Bitable field names; `SKILL.md`, "Field Schema", explains all of them. Keep field names, option values and marks exactly as written, and write the content of each field in the user's language. The examples below are in English only because this page is.

## Sources, cited by name

- **ISTQB Foundation Level (CTFL)** syllabus: the chapter on test design techniques
- **Lee Copeland**, *A Practitioner's Guide to Software Test Design* (2004)
- **ISO/IEC/IEEE 29119**: the software testing standard
- **Cem Kaner**, BBST (Black Box Software Testing) course materials
- **James Bach & Michael Bolton**, *Rapid Software Testing*: HTSM / SFDPOT
- **Elisabeth Hendrickson**, *Explore It!*: test heuristics cheatsheet
- **James Whittaker**, *Exploratory Software Testing*: tours
- **Pairwise / Combinatorial**: the **Kuhn / Wallace / Gallo 2004 NIST study**. NIST SP 800-142, Table 1, reproduces its data: across the domains tested, 2-way combinations cumulatively trigger 53–97% of failures, and 70–97% in most domains. The same NIST document warns that pairwise can still miss 10–40% of defects or more and is not enough for mission-critical software. Tools: Microsoft PICT, NIST ACTS, Hexawise
- **Hans Buwalda 2004**: soap opera testing
- **Lisa Crispin & Janet Gregory**, *Agile Testing*
- **Glenford Myers**, *The Art of Software Testing* (1979): the origin of error guessing
- **Boris Beizer**, *Software Testing Techniques* (1990): syntax and grammar testing

---

## 1. Equivalence Partitioning + Boundary Value Analysis (EP + BVA)

**Definition** (ISTQB / Copeland): split the input domain into classes that the system treats the same way and take one value from each (EP), then test the edges of each class (BVA). BVA applies only to **ordered** partitions. ISTQB v4 distinguishes 2-value BVA (the boundary and its nearest neighbor in the adjacent partition) from 3-value BVA (the boundary and both neighbors). The example below uses the 3-value form: `min-1`, `min`, `min+1`, `max-1`, `max`, `max+1`, which includes the out-of-range negative cases.

**Use it for** any input with an explicit boundary: numeric ranges, length limits, enums, file sizes, date ranges.

**Do not use it for** free text or input without boundaries. Use error guessing or fuzzing instead.

**How to apply it here**:
- Write one positive TC per equivalence class and one TC per boundary. Several boundary values may share one TC, listed as a value table in `操作步骤`.
- For enum fields, follow the Source D rule: one TC with a value table covers the ordinary values; the unknown, default, deprecated and security-sensitive values each get their own TC.

**Example**:
```
TC-ORD-007 [BVA]: order quantity boundaries
Precondition: the user is logged in
Steps: submit an order with each quantity below
  | Quantity | Expected                              |
  | 0        | error "quantity must be > 0"          |
  | 1        | accepted                              |
  | 2        | accepted                              |
  | 99       | accepted                              |
  | 100      | accepted                              |
  | 101      | error "over the limit for one order"  |
```

---

## 2. Decision Table Testing

**Definition** (ISTQB / IEEE 29119): list every combination of the boolean or categorical conditions in a table, where **each rule (combination) maps to one expected action**. It exists to catch missed combinations. The classic ISTQB layout puts one rule in each column; the example here puts one in each row, which reads better in Markdown.

**Use it for** business rules that combine 2–6 conditions, typically permission matrices, billing rules, eligibility checks and risk-control decisions.

**Do not use it for** more than 7 dimensions, where the number of rules explodes. Use Pairwise instead.

**How to apply it here**: **each rule (each row, in this layout) is one TC**. `操作步骤` holds the input combination and `预期结果` holds the action. When several rules share a setup and belong at the unit or contract layer, you may merge them into one parameterized TC, marked `[parametric]` in the matrix layer cell.

**Example**:
```
TC-AUTH-001..005 [decision table]: access to a resource
| #   | Logged in | Owns resource | Second factor | Expected               |
| --- | ---       | ---           | ---           | ---                    |
| 1   | Y         | Y             | Y             | allow                  |
| 2   | Y         | Y             | N             | ask for second factor  |
| 3   | Y         | N             | -             | 403 forbidden          |
| 4   | N         | -             | -             | 302 to login           |
| 5   | -         | -             | -             | deny by default        |
```

---

## 3. State Transition Testing

**Definition** (ISTQB): model the feature as a finite state machine. Coverage grows in this order: every **state**, every **valid transition**, every **invalid transition**, then **N-switch coverage** (Chow 1978: N consecutive valid transitions).

**Use it for** features with a lifecycle: an order or payment state machine, the login → OTP → lockout chain, a video player's play/pause/buffer/error, file upload progress/retry/cancel.

**Do not use it for** stateless behavior: a request, a response and no persistent state.

**How to apply it here**:
- Write one TC for the main forward flow, one negative TC for each invalid transition, and one TC for each skip, back or abort path.
- Mark the module `[stateful]` in test-matrix.md, so that the reviewer checks transition coverage.

**Rule of thumb**: if you cannot sketch the state machine, you do not understand the feature well enough yet. Do not write TCs until you can.

---

## 4. Pairwise / Combinatorial Testing

**Definition** (Kuhn / Wallace / Gallo 2004 NIST study): with N parameters of K values each, the full Cartesian product K^N explodes. Pairwise covers every pair of values of (param_i, param_j). **How much 2-way coverage catches varies widely**, from 53% to 97% of failures across the domains in the NIST data cited above. It depends on the kind of product, and a few systems need 3-way before most defects are covered.

Tools: Microsoft PICT (open source), NIST ACTS, Hexawise.

**Use it for** 3 or more parameters with 2 or more values each, when there are too many combinations to test them all.

**Do not use it for** parameters with a known three-way interaction (use 3-wise or N-wise) or for independent parameters (test each on its own).

**How to apply it here**: generate the combinations with PICT. The number of TCs equals the number of PICT output rows, one row per TC. Keep the PICT input file in `test/cases/pairwise-<feature>.txt` so that the set can be reproduced.

**Example (PICT input)**:
```
Browser: Chrome, Firefox, Safari
OS:      macOS, Windows, Linux
Login:   password, OTP, SSO
Device:  desktop, tablet, phone
```
The full Cartesian product has 81 combinations; pairwise usually needs only 9–12 TCs.

---

## 5. Exploratory Testing + Session-Based Test Management (SBTM)

**Definition**: in exploratory testing you design the test while you run it. **SBTM (Jonathan Bach & James Bach 2000)** makes that manageable with three things: a **charter, a time box and a session report**. Hendrickson's *Explore It!* and Bach / Bolton's RST supply matching heuristics.

**Use it for** features that are new, high-risk or not well understood, where scripted TCs would constrain coverage too much and the tester knows the product.

**Do not use it for** the regression suite, which is scripted.

**How to apply it here**:
- Put the charter ID in the `manual` column of the test matrix (`TC-ORD-EXP-001 [charter]`).
- `操作步骤` holds the charter, for example "explore the ordering flow, focusing on recovery from partial failure, 90 minutes".
- `预期结果` holds the success criteria or invariants, for example "there is one final state, nothing is created twice, and every error has a way to recover".
- `信息流转` holds a summary of the session report or a link to it. Append it; never overwrite the log.
- The time box is 90 minutes per session by default, not "until we find a bug".
- A real bug found in a session goes through the Source E flow (regression TC for a bug) separately.

**Whittaker's tours, useful as charter prompts**:
- **FedEx tour**: follow a piece of data from end to end
- **Garbage Collector tour**: visit every entry point in a fixed order (menu or alphabetical) and check that each still opens
- **Saboteur tour**: deliberately break every input
- **All-Nighter tour**: run for 8 hours or more and look for leaks

---

## 6. Soap Opera Testing (Buwalda 2004)

**Definition**: string realistic disasters together into one TC. The name comes from soap operas, where one character lives through five crises. It catches the **integration bugs** that isolated happy-path tests cannot see.

**Use it for** systems with many components that only come together at run time, or bugs you suspect only a real multi-step user journey can trigger.

**Do not use it for** the unit layer or purely stateless functions.

**How to apply it here**: add 1–2 soap-opera TCs for each **high-risk** feature. Rate them P0 or P1 by their real business risk (they do not all have to be release blockers) and mark them `[soap-opera]`:
- `操作步骤`: 8–15 numbered steps, each something a real user could trigger ("log in → submit an order → lose the network → log in again → state is restored → cancel the order → submit again → undo")
- `预期结果`: **invariants**, not a single observable output ("the order state is always consistent, nothing is submitted twice, support can find the trace from the ticket")

---

## 7. CRUD heuristic

**Definition** (a heuristic, not a classical ISTQB design technique; commonly found in sources such as the Hendrickson cheatsheet): cover Create / Read / Update / Delete for each entity, plus the negative case of each. It is a quick checklist for the first coverage pass over a backend service.

**Use it for** services with a resource-style API (REST, gRPC unary on entities), to see quickly what is missing in the first pass.

**Do not use it for** behavior-driven or event-driven systems. State transition testing fits those better.

**How to apply it here**: start from this default checklist and waive what the endpoint does not support (skip Create / Update / Delete for a read-only table; skip Update / Delete for an append-only table):
```
{Create-OK, Create-validation-fail,
 Read-by-id-OK, Read-not-found,
 Update-OK, Update-conflict,
 Delete-OK, Delete-not-found, Delete-cascading-OK}
```
After the review, mark test-matrix.md `[crud-checked]`. In each waived cell of the matrix, write the reason, such as `n/a (read-only)`.

---

## 8. Visual Regression Testing (a modern automated check, not a classical technique)

**Definition**: capture a baseline screenshot, then diff the current one against it on every test run. Tools: Percy / Chromatic / Applitools / Playwright `toHaveScreenshot()` / Vitest + `vitest-image-snapshot`.

**Use it for** UI where appearance matters: marketing landing pages, complex layouts, key design-system components, switching between dark and light themes.

**Do not use it for** pure backend work, plain data views or anything without visual detail.

**How to apply it here**:
- Put the TC in the `e2e` column of the test matrix.
- Use the stack's visual regression library in the test code.
- Commit baseline screenshots where the chosen tool puts them by default (Playwright: next to the spec; jest-image-snapshot: `__image_snapshots__/`). To collect them in one directory, configure `snapshotPathTemplate` or an equivalent option explicitly.
- State the maximum acceptable pixel diff in the `预期结果` of every TC (for example `< 0.1%`).

**Limit**: visual regression can tell you that something looks different, not that it looks worse. Combine it with the judgment-layer review in `product-ui-ux-design` for taste.

---

## 9. Error Guessing

**Definition** (ISTQB / Myers, *The Art of Software Testing*, 1979): use experience, bug history and the failure modes of similar products to **ask where things are most likely to go wrong**, and aim TCs there. It supplements the other techniques and does not replace them.

**Use it** after EP / BVA, decision tables and state transitions, as one more pass: "what else has bitten us in a similar system?"

**Do not use it** as the only source of coverage. Error guessing depends heavily on personal experience and is not systematic.

**How to apply it here**: experience drives it, so there is no fixed quota per module. **For a module that is high-risk, has had many defects, or resembles a system that has bitten us**, add one or more TCs marked `[error-guessing]`. Write "reproduce the XXX kind of failure from the bug database" in `操作步骤` and "does not reproduce" in `预期结果`. For the bug database, see the Source E flow.

**Common places to look for guesses**:
- The most frequent and most severe causes in the organization's own bug database
- Past incidents on the same stack, for example the transient during a database primary/replica switch, rate limiting or degradation triggered by mistake, time zone changes, daylight saving time
- Common web vulnerabilities: SQLi, XSS, CSRF, IDOR, SSRF, open redirect

---

## 10. Checklist-Based Testing

**Definition** (ISTQB): work through a predefined checklist item by item. The list may come from compliance requirements, UI standards, industry best practice or past retrospectives.

**Use it for** compliance, security and accessibility, before a mobile release, and in compliance audits.

**Do not use it for** the functional correctness of behavior. Use decision tables or state transitions for that.

**How to apply it here**: keep the checklist as `test/cases/checklist-<topic>.md`, with each item as one TC. Common lists:
- A11Y: the key WCAG 2.2 AA items (contrast, keyboard access, visible focus, aria labels). `product-ui-ux-design` owns the accessibility acceptance criteria, including the ones new in 2.2. This page takes only the form, one TC per item, and does not copy the details of the standard
- Security: OWASP ASVS L1 items
- Mobile release: common reasons for store rejection on mini-program platforms, iOS and Android
- Internationalization: time zones, languages, RTL, truncation of long text

---

## 11. Syntax / Grammar Testing

**Definition** (Beizer, *Software Testing Techniques*, 1990): derive test input systematically from the input grammar (BNF, regular expression or schema): **valid** input that covers every production, and **invalid** input that mutates every rule.

**Use it for** systems that consume input with a grammar: OpenAPI / GraphQL payloads, SQL or search DSLs, config files (YAML / JSON / TOML), URL and route templates, log parsing.

**Do not use it for** free-text fields without a schema. Use EP or fuzzing.

**How to apply it here**:
- Valid side: at least one TC per production (`操作步骤` = one valid input, `预期结果` = accepted and parsed correctly)
- Invalid side: mutate every production (missing field, wrong type, too long, deeply nested, circular reference, characters outside the allowed set), one TC per kind (`预期结果` = a clear error, no crash, and a message that locates the problem)
- Tools: schemathesis for OpenAPI, which covers both the valid and the invalid side; hypothesis-jsonschema for the valid side of a JSON schema, with schema mutation or handwritten negative cases for the invalid side; an antlr grammar with your own fuzzer for a DSL

**Example**:
```
TC-API-021 [syntax]: PUT /v1/users without a required field
Steps: send {"name": "x"}, leaving out "email"
Expected: 400 + the error message contains "email is required" + nothing is written to the database
```

---

## Quick selection table

Before you write TCs for a new feature, spend 30 seconds on this table:

| Shape of the feature | Use |
| --- | --- |
| Numeric range, size limit, date boundary | EP + BVA |
| Permission, eligibility or billing rules | Decision Table |
| Orders, lifecycles, states | State Transition |
| 3 or more parameters that can combine | Pairwise (PICT) |
| Brand new, high-risk or not well understood | Exploratory + SBTM charter |
| Multi-step user journey | Soap Opera |
| REST / gRPC resource | CRUD heuristic |
| Visible UI | Visual Regression |
| Has gone wrong before, or gaps that experience can fill | Error Guessing |
| Compliance, A11Y, security, store review | Checklist-Based |
| Input with a schema (API / DSL / config) | Syntax / Grammar |

If none of the 11 fits, one of two things is likely:
- You are over-engineering, and this does not need a TC.
- The problem is unusual. Go back to `testing-strategy` for help with the scenario matrix.

---

## Techniques we deliberately leave out

| Technique | Reason |
| --- | --- |
| Classification Trees (hierarchical EP) | Too academic; EP + BVA covers it |
| Cause-Effect Graphing | Decision tables cover the same problem |
| FMEA (failure mode and effects analysis) | Not used by default; it fits only regulated, safety-critical or high-blast-radius releases |
| The full HTSM / SFDPOT | Too heavy; borrow single heuristics (such as SFDPOT's Structure / Function / Data dimensions) through an exploratory charter |
| Mutation Testing | It measures test-suite adequacy, that is, how good the suite's coverage is. It is not a test design technique; evaluate it separately when you adopt a tool |
| Performance / Load Testing | A type of non-functional testing and a choice of test layer, not a test design technique; route it to `testing-strategy` |
| BDD Gherkin (Given/When/Then) | Our three columns, `前置条件` / `操作步骤` / `预期结果`, are equivalent; Gherkin keywords are not required |
