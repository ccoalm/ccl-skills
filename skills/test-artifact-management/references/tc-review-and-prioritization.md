# Reviewing test cases and setting their priority

There are two quality gates between writing a batch of TCs and the release:
- §1 **Review**: how to tell whether the TCs you wrote are good (the review checklist)
- §2 **Priority**: how to turn P0 / P1 / P2 from a gut call into a repeatable method

This page does not replace `classical-test-design-techniques.md` or `source-to-case-workflows.md`. Those cover how to write TCs; this one covers what happens afterwards.

Names such as `前置条件` (preconditions) and `信息流转` (activity log) are Bitable field names; `SKILL.md`, "Field Schema", explains all of them. Write review notes and field content in the user's language. The entries below are in English only because this page is.

## Sources, cited by name

- **IEEE 829** / **ISO/IEC/IEEE 29119-3:2021**, the test documentation lineage: the fields a TC should have
- **ISTQB CTFL** v4 syllabus: test documentation and review terminology
- **George Dinwiddie** (2009): origin of the Three Amigos meeting
- **Lisa Crispin & Janet Gregory**, *Agile Testing* / *More Agile Testing* (Power of Three, whole-team collaboration)
- **Hans Schaefer**, *Risk Based Testing* (risk-based testing from a practitioner)
- **Erik van Veenendaal** / **TMAP**: Product Risk Analysis (where PRISMA actually comes from)
- **ISTQB Advanced Test Manager** syllabus: the chapter on risk-based testing
- **James Bach & Michael Bolton**, Heuristic Test Strategy Model (the HTSM quality criteria add dimensions to the scoring)

---

## §1 TC Review Checklist

### 1.1 Who reviews

**The second-person rule**: reading your own work does not count as a review. At least one other person must go through every batch of TCs:
- **Peer review** (any one of dev / tester / PM): required
- **PO review**: when the TCs come from a requirements document (Source A), the PO must read through them once and confirm "this is what I want"
- **Architecture review**: when the TCs involve money, permissions, data consistency or a critical flow across services

### 1.2 The seven-element review checklist

The items come from the test documentation fields of IEEE 829 / ISO 29119-3, the static review terminology of ISTQB CTFL and common industry experience. Tick off all 7 items during the review. If any one fails, fix the TC and review it again.

1. **Clear intent**: you can say in one sentence what this TC tests. If you cannot, it fails
2. **Repeatable steps**: another person who follows the steps gets the same result, without relying on the tester's experience
3. **Observable expectation**: the expected result is an output visible from outside (return value, DB row, visual change, log, metric), not "the program should work normally"
4. **Explicit data**: the preconditions list concrete data ("user A is logged in, role = admin", not "the user is logged in")
5. **Isolation**: the TC does not depend on the order in which other TCs run or on state they leave behind
6. **Necessary boundaries covered**: there are boundary, negative or error TCs next to it, never happy-path TCs only
7. **Maintainable**: the modules are split cleanly, so a rename or refactor needs a change in only one place

### 1.3 Three Amigos as a lightweight review (Dinwiddie 2009 + Crispin/Gregory "Power of Three")

**Ideal**: PM (business), dev and tester sit around a table or join a video call and read each TC aloud. When all three nod, it goes in. This is a **lightweight review**. It is not the "full Spec Workshop" that `source-to-case-workflows.md` deliberately leaves out; that is a product process and belongs to `product-rd-workflow`.

**Fallback** (when you cannot get all three together): the tester writes the TCs, then the dev reviews them ("is this TC what I would build?") and the PM reviews them asynchronously ("is this what I want?"). Both of these independent roles must go through the TCs at least once.

### 1.4 How a review moves along

- Not passed → leave the comment in the Bitable `信息流转`: `[reviewer date] review not passed: step 3 of the steps is ambiguous, please specify the value of X`
- After fixing it, the author pings the reviewer. Do not make the reviewer chase the author
- Passed → the reviewer leaves `[reviewer date] review passed` in `信息流转`
- **Track review status separately from execution status.** Put `[author date] review pending @reviewer, reply expected by <date>` in `信息流转`, so that release planning can tell "not reviewed" from "not executed". Otherwise a review that is stuck for a week still gets counted as "ready"

---

## §2 Risk-Based Prioritization

The P0 / P1 / P2 levels in `SKILL.md` rest on judgment ("blocking / important / nice"). This section gives a method you can carry out.

### 2.1 The risk formula (the most general method)

**Risk = Probability × Impact**. Source: ISTQB CTFL v4.0.1 §5.2, where likelihood and impact determine the risk level; the **quantitative** method multiplies the two, the **qualitative** method uses a risk matrix, and both conform. ISO/IEC/IEEE 29119-1 uses a similar likelihood/impact framework; its text is behind a paywall and has not been checked word for word.

**Probability** (1-5):
- 1 = rare (new code + simple logic + good test coverage)
- 3 = medium (already live but changed recently, calls across services, complex conditions)
- 5 = frequent (users touch it every day, several past incidents, complex branching, time-sensitive)

**Impact** (1-5):
- 1 = the user is annoyed, but no data is lost and it can be explained
- 3 = some users are blocked, or one data item is wrong (and can be corrected or filled in)
- 5 = everyone is blocked, money is miscalculated, data is lost, or there is a security or compliance incident

**Score → priority**:

| Score | `优先级` |
| --- | --- |
| 15-25 | **P0** (must pass before release) |
| 6-14 | **P1** (should pass before release; a waiver needs an owner and a reason) |
| 1-5 | **P2** (may follow after release) |

> These bands are this team's release-gate calibration, not a recognized standard. After 1-2 releases, adjust the thresholds from the incident reviews.

### 2.2 An internal shortcut with three product-risk factors (inspired by PRISMA / TMAP)

The product risk analysis in PRISMA / TMAP (van Veenendaal) goes deep. This is a light version with three factors for everyday scoring inside the team:

- **Business criticality**: used often, involves money, or is regulated → high
- **Technical complexity**: new framework, multithreading, a rewrite, or cross-cutting → high
- **Degree of change**: how much this change touches, and whether it affects the hot path → high

All three high → P0. Any one extremely high → P1. All low → P2. Cross-check the result against the formula in 2.1, and discuss before deciding when they disagree.

**When the Prob × Impact score is too narrow**, typically for horizontal risks such as architecture stability, observability, maintainability and recoverability, use the HTSM (Bach/Bolton) quality criteria as prompts for more dimensions. The **full list is in Bach's HTSM PDF; this is a common subset**: capability / reliability / usability / charisma / security / scalability / performance / installability / compatibility / development (including supportability / testability / maintainability / portability / localizability).

### 2.3 Rules that raise the priority

Score by the formula by default. In these cases raise the priority whatever the score:

| Trigger | What to do |
| --- | --- |
| The same module has had a P0 incident | Raise every TC of that module one level above its formula score |
| A regulation or compliance requirement mandates coverage | Always P0 |
| `[回归]` TC (Source E) | Automatically P0 (already a rule in `SKILL.md`) |
| `[soap-opera]` / `[charter]` | Rate by real business risk, **not automatically P0** (already a rule in `classical-test-design-techniques.md`) |

### 2.4 Example

The TC list of a report export module:
```
TC-EXPORT-001 a report export request succeeds
  Prob 5 (used every day) × Impact 5 (a failed export breaks the main flow) = 25 → P0

TC-AUTH-007 automatic renewal of an expired token is idempotent
  Prob 3 (a few times a day) × Impact 5 (verification starts twice / sessions get crossed) = 15 → P0

TC-DOC-020 footer layout on the document preview page
  Prob 5 (seen every day) × Impact 1 (no data lost) = 5 → P2
```

---

## §3 Putting it together

| Stage | Who | What to do |
| --- | --- | --- |
| Writing TCs | Author | Score each TC P0 / P1 / P2 by §2 and record the score in the Bitable `信息流转`: `[author date] risk=4×4=16 → P0` |
| Asking for a review | Author | Check your own TCs against the seven elements in §1.2; do not ask for a review until they pass |
| During the review | Reviewer | Go through the seven elements in §1.2; when one fails, leave a note in `信息流转` |
| Review passed | Reviewer | Leave `[reviewer date] review passed` in `信息流转`; `状态` stays `未测试` (not tested) until the case is executed |
| Release decision | Release owner | Release only when every P0 passes; a P1 may be waived only with an owner and a reason; P2 may follow after release |

---

## Methods we deliberately leave out

| Method | Reason |
| --- | --- |
| The full ISO 29119 risk catalog (~20 dimensions, including resources, schedule and compliance) | Too heavy; three product-risk dimensions are enough |
| FMEA RPN (Severity × Occurrence × Detection) | It comes from manufacturing, and detection is hard to quantify in software; use the two dimensions Prob × Impact |
| Test prioritization regression algorithms (such as history-based ML ranking) | That is a question for CI automation; it belongs to `testing-strategy` and the CI tools |
| A TestRail-style approval state machine | The Bitable's rolling `信息流转` log, where entries are appended and never overwritten, plus the `状态` field already do the same |
| Heuristic-only review (passing by feel) | Nobody can carry it out; use the seven elements in §1.2 as the checklist |
