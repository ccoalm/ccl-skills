# Modular monolith or microservices: decision heuristics

Use this page to pick **the right structure for the project's current stage**. A young project that starts with microservices by mistake ends up with a distributed monolith, the worst of both. A mature project that keeps a monolith past what it can carry is limited in its teams, deployments and scaling.

The triggers below are observable, so a team can tell **when a monolith fits, when to start splitting, and when not to split**.

## Sources

- **Simon Brown**, "Modular Monolith" talks and *Software Architecture for Developers* (2014 onward): the name of the concept.
- **Sam Newman**, *Building Microservices* (2nd ed. 2021, O'Reilly), Ch. 3: splitting the monolith, and when not to.
- **Martin Fowler**, "MonolithFirst" (martinfowler.com, 2015): start with a monolith, split when it is justified.
- **DDD bounded context** (Evans 2003): what a boundary to split on means.

## §1 When a monolith fits better (the default start)

When all of these hold, **start with a modular monolith**, not with microservices. **The thresholds are this team's heuristic defaults, not figures from Newman, Fowler or Brown.** Evidence overrides them, for example mature enough operations or an unusual team structure.

- **The team has fewer than 15 people** (default; Conway's law gives a direction, not a number). Inside one engineering team, one service per team is usually unnecessary.
- **The bounded contexts are not stable.** While the domain model is still changing, service boundaries drawn now will move again and again.
- **The flow needs strongly consistent transactions.** Transactions across services (saga, outbox) would cost more in complexity than they gain over a single database transaction.
- **Scale is not a limit yet.** Vertical scaling of a single node carries today's load and the load expected within 6 months (for example < 1k req/s, tables < 100k rows, or less than a few TB of data).
- **Modules release together.** Features that ship across several modules at once are the norm, not the exception.

### A modular monolith is not a ball of mud

These **disciplines** keep a monolith able to evolve:

- **Enforce module boundaries with packages or modules.** Modules talk to each other only through public APIs and never `import` another module's internals.
- **Use module-level fitness functions** (`testing-strategy/references/fitness-functions.md`) to stop forbidden dependencies between modules.
- **Give each module its own DAL.** Group the database schema, or prefix the tables, by module.
- **Keep the interface ready for a split.** Modules call each other in process, but the signatures look like RPC: serializable, without shared mutable state.

## §2 When to start splitting

Consider splitting a module out when **at least 2** of these hold. **The thresholds are this team's heuristic defaults, not from the literature; evidence overrides them.**

| Trigger | Signal |
|---|---|
| **Team growth** | More than 15 people (heuristic), and teams split by product line or subsystem need to release independently |
| **Stable bounded context** | The module's boundary has had no major change for 6 months or more (heuristic), and its contract is clear |
| **Its own release cadence** | The module releases far more often or less often than the rest (heuristic: 5x or more, for example hourly against weekly) |
| **Different scale** | The module's CPU, memory or database load is far above the rest (heuristic: 10x or more), and it needs to scale on its own |
| **Clear gain from another tech stack** | Another language or runtime gains the module more than the split costs, for example an ML service that needs GPU and Python while the rest is Go web |
| **Strong need for fault isolation** | The main flow must survive when the module goes down, for example payment or auth. Judge by the real traffic distribution, not by imagination |

**These are not reasons to split:**

- "The monolith feels too big." Size is not the problem; coupling is.
- "We want to use the new framework X." A split is expensive, and the monolith can adopt the framework.
- "Interviews are all about microservices." That is a hiring problem, not an architecture problem.
- "The CTO or technical director is pushing microservices." Ask for a quantified trigger, not a mandate.

## §3 When not to split (hard stop)

If any of these holds, do **not** split. Fix the root cause first:

- **Fewer than 10 people in the team.** After a split everyone maintains several services, and the cost of operations jumps.
- **The bounded context is still changing.** When the cut turns out to be in the wrong place, fixing it costs 3–5x the original split.
- **Strongly consistent transactions across modules are a core need.** After the split you need sagas or distributed transactions, and complexity explodes.
- **Operations and observability are immature.** After the split, debugging is a black box. The **minimum debug path** is centralized logs, basic metrics, a correlation ID and a runbook. **Distributed tracing is required for a split with chatty or highly critical calls.** A service mesh is not a general precondition; decide by case.
- **Signs of a distributed monolith.** All services must deploy together, share a database, or call each other synchronously and heavily. That is a monolith dressed up as microservices, the worst of both.

## §4 Questions for the ADR

When you write the ADR "Service-X split from monolith", answer these 7 questions in the Context section:

1. How many people are in the team now, and who will maintain the service after the split? (An owning team of fewer than 2 is dangerous.)
2. How often did the module's boundary change in the last 6 months? (More than 1 major change: hold off.)
3. How does the module's release frequency compare with the rest?
4. How many in-process call paths lead from the module to the rest? (Many means noisy RPC after the split.)
5. Does the module have a database schema of its own, or does it share tables with the rest? (Shared: split the schema before the service.)
6. Does the observability infrastructure meet the minimum debug path for this split? (See §3: centralized logs, basic metrics, a correlation ID and a runbook are the floor; distributed tracing is required only for a split with chatty or highly critical calls.)
7. What is the rollback path after the split? (Without one, the split is a one-way trip; be careful.)

Give each question **a clear answer**, or **mark it N/A and write the rationale**. Any unresolved high-risk item blocks ADR Accepted, for example question 1 (no owning team) or question 6 (no observability basis). For a low-risk split, such as isolating a vendor or runtime or extracting a part one team owns, some N/A answers are normal.

## §5 Migrating step by step (a default menu, not a big bang)

When the monolith is large and several triggers in §2 hold, this is the **usual default order**. A real migration may start with a read replica, an event stream or a runtime instead of the schema, so choose the first step by the situation:

1. **Harden the module boundaries** (weeks). Inside the monolith, lock the boundaries with packages and fitness functions. This alone solves a lot and may remove the need to split.
2. **Extract an anti-corruption layer** (weeks). Standardize the interfaces between modules, still in process, with signatures that look like RPC.
3. **Extract the database schema** (months). The module gets its own schema or database instance and still runs in process.
4. **Split out the service** (months to a quarter). Once the three steps above are done, this only changes how it is deployed, with little change to business code.
5. **Observe, then continue or roll back.** N months after the split, check whether the triggers in §2 are really gone. If they are not, the split was wrong: go back to the monolith.

Every step can have its own ADR and its own rollback. Never do it as a big bang.

## §6 Deliberately not adopted

| Concept | Reason |
|---|---|
| The full Team Topologies operating model (Skelton 2019) | This team is below the size where adopting all of it pays off. Its **vocabulary** still helps when discussing responsibilities across teams: team ownership boundary, cognitive load, stream-aligned vs. platform team |
| Choosing a service mesh or sidecar | An implementation detail after the split; owned by `platform-service-connectivity` |
| Implementing saga or outbox | A technique after the split; owned by `software-architecture` |
| The full set of DDD strategic patterns (context map, anticorruption layer, shared kernel and so on) | Too academic; the bounded context concept is enough here |
