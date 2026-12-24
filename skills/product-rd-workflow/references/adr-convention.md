# Architecture Decision Records (ADR)

An ADR records one **architecture decision** that is dated, traceable and immutable. Only its Status and link metadata may be updated, and dated as-built corrections may be appended (§5.3). `SKILL.md` describes reusable agent behavior; an ADR is the artifact of one decision. The two do not overlap.

## Sources

- **Michael Nygard**, "Documenting Architecture Decisions" (cognitect.com/blog, Nov 15 2011): popularized the ADR format in use today. Recording decisions is older than 2011.
- **adr.github.io**: the community's standard formats and examples.
- **ThoughtWorks Tech Radar**, "Lightweight Architecture Decision Records": Trial Nov 2016; Adopt Nov 2017 and later.

## §1 WHEN: when to write an ADR

**Write one** when any of these is true. Each is something you can observe now, not a feeling about the future:

- **Contract across services or teams:** an API shape, event schema or auth flow changes.
- **Technology lock-in:** a database, framework, cloud or message queue that would take more than 1 sprint to replace.
- **Irreversible, or a commitment of 6 months or more:** a major data schema change; a public API that needs a deprecation period to change after launch.
- **An alternative was explicitly rejected:** A was chosen over B, and B was more than a trivial, naive option.
- **The tradeoff is not obvious:** the decision has side effects or costs that nobody could recover from the code or the commits.
- **Sign-off from several teams:** the decision cannot move without agreement across teams. This applies only when there really are several teams; it does not trigger when the requester is the only person accountable.
- **Migration or retirement strategy:** the schedule for taking the old system out of service, or the window in which old and new run side by side.

**Do not write one** for:

- Names of variables, files or functions.
- A refactor of a single file, or a bug fix.
- Implementation details inside one module that do not affect an external contract.
- A reversible config change, such as switching a feature flag or tuning a threshold. If it changes a default that affects client-visible behavior or an SLO, write one.

**Borderline cases:**

- "Add a caching layer": write one if it changes consistency, failure modes or lock-in. Do not if it only makes things faster with the same semantics.
- "Change the default timeout": write one if it changes an external contract, an SLO or client behavior. Do not if it is local, reversible tuning.

## §2 WHERE: where to put it

The reach of the decision decides:

- **A decision inside one service** (no external contract affected): `<service-root>/docs/adr/NNNN-<slug>.md`, in the service's own repository or its directory in the monorepo.
- **A platform or cross-service decision** (shared by several services or the whole stack): a shared location for the organization, which can be a separate ADR repository, `<monorepo>/docs/architecture/adr/`, or a shared wiki section.
- **A cross-cutting decision that affects N services:** the shared location, and the README or ARCHITECTURE.md of every affected service refers back to the ADR number.
- **Never `_local/`:** that is private scratch space. The team cannot see it, which defeats the purpose of an ADR.

## §3 WHAT: minimum fields

**Nygard's original 5 fields** (the core of the template):

| Field | Content | Required |
|---|---|---|
| **Title** | A short noun phrase, not a question (`Use PostgreSQL for primary OLTP store`) | ✅ |
| **Status** | `Proposed` / `Accepted` / `Rejected` / `Deferred` / `Deprecated` / `Superseded by NNNN` | ✅ |
| **Context** | The situation and constraints at the time, and the problem to solve | ✅ |
| **Decision** | What was decided, in one short paragraph of 1–3 sentences. A composite decision may be split: "choose A for X, B for Y, sharing tooling Z" | ✅ |
| **Consequences** | Positive and negative outcomes in **2–5 bullets**: the costs and consequences you accepted, not a full comparison of pros and cons | ✅ |

**A sixth field that this skill requires** (not one of Nygard's five; close to the options section of MADR):

| Field | Content | Required |
|---|---|---|
| **Alternatives considered** | Every alternative that was **really considered** and why it lost, one paragraph each (or one `### Why not X?` per disputed point). **Record; never invent.** If an alternative was not considered when the decision was made, do not add a plausible one afterwards. Write `alternatives: none-considered` and the true reason: there was only one workable option, upstream forced it, there was no time, nobody thought of any, or the process missed the step. Never dress up the last three as "no comparison needed". If a historical record cannot be reconstructed, write `alternatives: not-recorded`. Never leave the field empty and never make it up. A decision that does not say what it beat gets proposed again and again, which is exactly the failure an ADR prevents | ✅ |

**Local fields that this skill adds** for search and governance:

| Field | Content | Required |
|---|---|---|
| **Number** | Sequential number `0001`, `0002`... (Nygard's working convention, technically not a template field) | ✅ |
| **Date** | YYYY-MM-DD, the date the decision takes effect | Recommended |
| **Author / Decider** | Who made the decision. List everyone when several people signed off. When the requester is the only person accountable, write "requester" or leave the field out, and do not invent a Decider; see `agent-context/session-policy.md` "The requester is the only accountable person" | Recommended |
| **Related ADRs** | NNNN of the ADRs it cites, supersedes or is superseded by | Recommended |

**Anti-pattern:** "5 alternatives plus a full trade-off matrix". That is output of the spike or RFC stage. When the analysis is large, **separate the spike document from the ADR**: the spike records the evaluation, and the ADR records the final decision, a summary of the reasons and the consequences.

**MADR** (the full template with pros, cons and decision makers) is more structured. This skill defaults to Nygard's shorter version because it is easier to start with. A team that wants MADR's detail may use it, as long as all 5 fields are there.

## §4 HOW MANY: a sanity check on the count

These are this team's rules of thumb, not an industry standard. A number outside the range is a reason to **investigate, not a target to optimize for**.

| Per project and year | Signal |
|---|---|
| 5–20 a year | Healthy range for a medium-sized system, in this team's view |
| > 50 a year | The WHEN criteria may be too loose. **Exception:** a year heavy in migration or refactoring, a platform split, or incident-driven architecture work can rightly be high |
| < 5 a year, year after year | The WHEN criteria may be too strict. **Exception:** a maintenance-only system or an early single-engineer project can rightly be low |
| 0 in 6 months | Fine for maintenance only. For an active project, find out which decision should have been written down and was not |

ADRs belong to a **project** (one set per repository or system), not to a PR. **Never treat the count as a KPI.** ADRs written to reach a number are ceremony and bury the ones that matter.

## §5 Making ADRs part of the work

An ADR that no process reads is a dead letter. Hook it in here:

### 5.1 Code review blocks without an ADR

The reviewer blocks with "needs an ADR first" on any of these:

- A new datastore, cache, queue, framework or cloud provider.
- A change to a public API, event schema or auth flow.
- A data schema migration or a deprecated field.
- An irreversible data model change.
- A decision that needs sign-off across teams (only when there really are several teams).
- A changed long-lived config default that affects client-visible behavior or an SLO.

An implementation PR must not merge while its ADR is missing. Open the ADR PR first, get it through review, set the ADR to Accepted, then cite the ADR number in the implementation PR.

### 5.2 Architecture review

The input of a design review must include the related ADRs, both existing and proposed. A draft ADR becomes Accepted only after it passes review by the architect or tech lead.

### 5.3 Status lifecycle: superseded, rejected, as-built

Never delete an old ADR; mark it `Status: Superseded by NNNN`. The new ADR that supersedes it must:

1. **Link back:** cite the number of the ADR it replaces.
2. **Explain the change:** what changed, and why the old decision no longer holds (context drift, a new constraint, the old solution failed).
3. **Classify it:** `Full supersede` (the old ADR is void) or `Partial supersede` (part of the old ADR still applies; say which part).
4. **Change both in the same PR:** the new ADR and the Status of the old one land in **one PR**, so that nothing is left half superseded.

**Rejected and deferred.** Mark a design that review turned down `Rejected` and one that was shelved `Deferred`. When a design was split, link the split-off part to its new ADR. Always keep the original text; never delete or rewrite it. The argument for not doing something is worth as much as the argument for doing it, and without it the next person proposes the same solution again.

**Keep or archive** by the record's value to future decisions, never by word count, age or quota:

- Keep a `Rejected` record in the active directory as a guardrail as long as the solution it blocks is still tempting and the record says why it lost.
- Keep an `Accepted` or `Superseded` record active while its alternatives, negative guarantees, durable or wire format semantics, ownership boundaries, safety rules or conditions for reintroducing something may still constrain a future change.
- Move the rest to a frozen archive: not deleted, not rewritten, and no longer a current authority.

Judge each record by its meaning. One review may handle records of the same kind under one principle. Do not set an archive quota to make the directory look tidy.

**As-built corrections.** When the implementation of an `Accepted` ADR turns out to differ from the design in fact, **append** a dated `As-built` section at the end. It is append-only, and the original Context and Decision text is not rewritten. Correcting the record to what was built is more honest than pretending that the design was right the first time.

An as-built section only **records facts**. It approves no deviation and never closes a risk. A **substantive deviation**, one that changes the substance of the decision (auth or permissions, data retention or loss semantics, timeouts or failure modes, an external contract), triggers a review by the decision owner **whenever it is found**:

- Found before the merge: the merge is blocked until the review passes, with a superseding ADR or an explicit decision record.
- Found after the merge or in production: append the as-built facts, and also mitigate, roll back or make a superseding decision. "It has been recorded truthfully" does not finish the matter.

An implementer cannot let their own deviation through by appending an as-built section. When the deviation is large enough to overturn the decision itself, write a superseding ADR instead of a correction.

### 5.4 Onboarding

A newcomer to the project first reads all of `docs/adr/` in number order, to learn why things are the way they are.

## §6 ADRs and ccl-skills

| Dimension | SKILL.md | ADR |
|---|---|---|
| What it is | Reusable agent behavior and routing rules | Artifact of one decision, dated, immutable |
| Over time | Keeps evolving; may be rewritten | One per decision. A new decision gets a new ADR, and the old one is marked Superseded |
| Scope | Shared across projects | Per project |
| Triggered by | A user request that matches | The architecture review process |

The ccl-skills repository does **not** hold project ADRs. A change to a ccl-skills rule is documented by its commit message, its review and challenge records and, where needed, a reference page. That is the **change provenance of the shared skill repository**. It is not an ADR log and **does not replace each project's own ADRs**.

## §7 Deliberately not adopted

| Concept | Reason |
|---|---|
| ADR template generators such as the `adr-tools` CLI (~5.4k stars) | Not required by default; a team may use one. Handwritten Markdown has the fewest dependencies |
| The full MADR template as the default | MADR is lean, structured and well designed (options, pros and cons, decision-maker metadata). This skill picks Nygard's shorter version because it is easier to start with; a team that needs MADR's detail may switch |
| Decision matrix scoring in the ADR | Scoring fits the spike or RFC stage. An ADR records the decision and the accepted tradeoffs and does not repeat the scoring |
