# Quality attributes: a shared vocabulary for architecture tradeoffs

Choosing an architecture means trading one quality for another. Without a shared vocabulary, people can only argue about whether a design is "good". This page takes that vocabulary from ISO/IEC 25010 and the SEI classification by Bass et al.

It is a vocabulary checklist, not a method. Use it in the Context and Consequences of an ADR, in architecture reviews and in design proposals.

## Sources

- **ISO/IEC 25010:2023** (Systems and software Quality Requirements and Evaluation, SQuaRE; 2nd edition, 2023-11, replaces the withdrawn 2011 edition): a standard with 9 product quality characteristics. §2 uses the 8 names of the 2011 edition, which are still the common ones, with a subset of the sub-characteristics. The 2023 edition renames Usability to Interaction Capability and Portability to Flexibility, and adds Safety.
- **Bass / Clements / Kazman**, *Software Architecture in Practice* (4th ed. 2021, SEI Series, Addison-Wesley): quality attribute scenarios and tactics.
- **Mark Richards / Neal Ford**, *Fundamentals of Software Architecture* (O'Reilly 2020): a taxonomy of architecture characteristics.

## §1 Why use this vocabulary

**Without it:**
> "This design isn't robust enough." / "I think maintainability matters more." / "Performance will suffer."

**With it:**
> "Option A optimizes throughput (N req/s) but gives up modifiability (a new field means changes in 3 places). In the current stage, while we are still exploring features, modifiability > throughput, so I suggest changing A and leaving throughput for later."

The vocabulary ties the tradeoff to a pair of attributes and to the current priority, so the Consequences field of an ADR can record it precisely.

## §2 The eight ISO 25010:2011 categories and their sub-characteristics

| Top-level attribute | Common sub-characteristics |
|---|---|
| **Functional suitability** | functional completeness / correctness / appropriateness |
| **Performance efficiency** | time behavior (latency, throughput) / resource utilization / capacity |
| **Compatibility** | co-existence / interoperability |
| **Usability** | learnability / operability / accessibility / UI aesthetics / user error protection |
| **Reliability** | maturity / availability / fault tolerance / recoverability |
| **Security** | confidentiality / integrity / non-repudiation / authenticity / accountability |
| **Maintainability** | modularity / reusability / analyzability / modifiability / testability |
| **Portability** | adaptability / installability / replaceability |

Common additions from Bass et al. and from practice:

- **Modifiability:** a sub-characteristic of maintainability, but often a tradeoff axis of its own.
- **Deployability:** not in 25010; commonly added (independent release frequency, gradual rollout, time to roll back).
- **Observability:** not in 25010; commonly added (coverage of logs, metrics and traces).

## §3 Common tensions between attributes

These pairs often pull against each other in design and review. Use them as **a starting point for discussion**, not as a law that choosing A always sacrifices B:

- CAP forces the choice between C and A only during a partition; in normal operation the two can coexist.
- Throughput and latency trade off on the same system under different workloads and designs. They are not strictly inverse; Little's Law relates them.

| Pair | Typical choice |
|---|---|
| **Security vs Usability** | Strong auth flow vs. low-friction onboarding |
| **Performance vs Modifiability** | Hand-tuned SQL and caching vs. a general ORM abstraction |
| **Consistency vs Availability** | Strong consistency vs. high availability during a partition (the classic CAP case) |
| **Time-to-market vs Maintainability** | Ship fast vs. low cost of change in the long run |
| **Throughput vs Latency** | Large batches vs. small single requests |
| **Flexibility vs Simplicity** | Plug-in architecture vs. a single implementation |
| **Cost vs Reliability** | Single region vs. active-active across regions |

The Context section of an ADR should **state which attributes this decision puts first**: at most 3, because more than 3 means nothing was really chosen. The Consequences section states **which attributes give way** and how bearable the result is.

## §4 Using it in an ADR or architecture review

### 4.1 Context section
> "In the current stage (exploration before product-market fit) we put modifiability and time-to-market first. We accept a temporary compromise on performance and operational complexity."

### 4.2 Consequences section
> "Positive: high modifiability (a new field takes < 1 day); simple deployment (single binary). Negative: medium performance (p99 ~300 ms instead of the 100 ms target); limited scalability (vertical scaling tops out at ~10x current traffic). Both are bearable for 6 months; beyond that, a fitness function (`testing-strategy/references/fitness-functions.md`) raises an alert."

### 4.3 Quality attribute scenarios in architecture review (Bass et al.)

Each scenario has 6 fields: source, stimulus, artifact, environment, response, response measure.

Example:
> source: burst of new orders<br>
> stimulus: 1000 req/s for 5 minutes<br>
> artifact: order-service<br>
> environment: normal operation<br>
> response: every request processed, no data lost<br>
> response measure: p99 < 500ms, error rate < 0.1%

A scenario says far more than "performance should be good", and it can feed acceptance tests (→ `testing-strategy/references/fitness-functions.md`).

## §5 Mapping to existing skills

| Attribute | Verified by / owner |
|---|---|
| Functional suitability | `testing-strategy` + unit tests of the stack dev skill |
| Performance efficiency | `testing-strategy` (performance tests) + `platform-observability` (runtime monitoring) |
| Reliability / availability | `platform-release-engineering` + `platform-service-connectivity` |
| Security | `feature-risk-router` (security review and threat model, `feature-risk-router/references/security-review-gate.md`) |
| Maintainability / Modifiability | code review + `testing-strategy/references/fitness-functions.md` |
| Deployability | `platform-release-engineering` |
| Observability | `platform-observability` |

## §6 Deliberately not adopted

| Concept | Reason |
|---|---|
| The complete list of ISO 25010 sub-characteristics (~31) | Too fine-grained; the ones in §2 are enough for daily use |
| The full ATAM process (Architecture Tradeoff Analysis Method, SEI 2000) | Suits architecture reviews with ~10 people in large companies; too heavy for a team of this size |
| CBAM (Cost Benefit Analysis Method) | Heavy, like ATAM; this team records the tradeoff directly in the Consequences section of the ADR |
