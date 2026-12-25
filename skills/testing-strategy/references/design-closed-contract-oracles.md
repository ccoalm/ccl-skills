# Design Closed-Contract Oracles

`SKILL.md` (Core Rules) requires you to assert what a closed boundary allows, not merely that forbidden values are absent, to report which dimensions the oracle crossed, and to keep precision cases. This page has the mechanics and full rules.

- Mirror the **documented** contract with an independent oracle; don't snapshot a generated/runtime allowlist (that becomes a change-detector). Negative/adversarial cases are still valid: they prove out-of-contract input is rejected. When an adversarial reviewer keeps surfacing a *new instance of the same bypass class* across rounds, take that as the signal to act: prefer an allowlist/invariant that closes the class over banning one more value, and prove it with a mutation where feasible (a boundary-violating change must make the test fail).
- **A clean oracle is clean only over the DIMENSIONS it crossed, not the cases it ran.** Report a clean run with the dimensions it covers. Before trusting it, you must enumerate the dimensions themselves and mark each crossed or not: the **shape** of a value; its **provenance**; **cardinality**; **semantics**; and **ordering** where the consumer is order-sensitive.
- **A guard's cases must pin PRECISION as well as recall: false positives are what turns hardening into an outage.** Benign near-miss cases are inputs that share a prefix, substring, or shape with the violating class and must pass. Keep them as permanent rows next to the violating ones, so a later tightening that flags too much turns a row RED instead of shipping.

The last two points need a rule rather than a habit because both gaps, an uncrossed dimension and unpinned precision, fail silently: the oracle reports green either way, so nothing in the run itself tells you the gap is there.

## Why A Denylist Cannot Prove A Closed Boundary

A denylist of forbidden values is open-ended: variadic, `=`-joined, aliased, and future spellings all slip past a value list. The gate then passes while the boundary is actually violated: a false green. Checking the parsed result or output without the inputs/argv that produced it leaves the same gap.

If the allowed set is dynamic or not yet codified, record it as accepted/deferred risk and assert the strongest stable invariant until the contract can be closed.

This obligation is distinct from asserting a documented denylist/allowlist *entry* that is itself the contract (the change-detector exception in the entry rule). That literal stays.

## Per-Dimension Explanations

A clean oracle report must enumerate the entry rule's canonical dimension list: shape, provenance, cardinality, semantics, ordering. Enumerating more values inside a dimension you already thought of buys nothing against the dimension you did not. A matrix can be exhaustive and still blind, and it reports clean either way. What each dimension catches:

- **shape**: the form of a value.
- **provenance**: which of the inputs are attacker- or upstream-controlled. The recurring case is a check that sanitizes one untrusted string and interpolates the one next to it raw.
- **cardinality**: zero / one / repeated occurrences of the same record, where a rule for each item silently becomes a rule for their union.
- **semantics**: a token that looks like the thing is not the thing. The one version-shaped number in the output may be a build date.
- **ordering**: where the consumer is order-sensitive.

Failure shape: four consecutive rounds on one gate, each with a clean matrix, each blind to exactly one dimension not yet crossed.

## Precision Near-Miss Rows

The entry rule requires you to keep benign near-miss cases as permanent rows next to the violating ones. Hardening drifts away from this: a fix that widens a guard is tested with more violating inputs, so it optimizes for recall and nothing records what must still be ACCEPTED. The next tightening then rejects legitimate traffic and reads as a stricter, safer check. `skill-extraction-workflow`'s dual-track gate requires a false-positive sweep at fix time, but someone must remember that step. The rows are the durable half, and it is visible when they are missing.

Failure shape: a safety fix added short generic stems to a substring denylist. The fix itself would have classified benign metadata as a violation and taken every consumer down.
