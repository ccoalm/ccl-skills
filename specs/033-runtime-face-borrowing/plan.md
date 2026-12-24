# 033: What to borrow from the runtime architecture of a product repository built by agents

Status: closed. Tier 1 landed in 05a5b65, tier 2 in c54eba3f, and every tier 3 item has a recorded outcome (table below). The full list of candidates and the pointers to the source are kept in a private archive on the maintainer's machine; no source name enters the shared tree.

## Background

Round 023 borrowed the development discipline of one external product repository, and its follow-ups (030, 031, 032) are closed. This second phase looked at what 023 had not covered: the runtime architecture of the source code, and the paper that explains the theory of how its parts compose.

The evaluation on 2026-08-22 produced 16 candidates: 11 to keep and 5 to route elsewhere or discard, in three tiers by owner. All of it is observed evidence, from the code's contracts and doc comments and a close read of chapters 1, 5, 6 and 8 of the paper. It is still one source, so what landed is worded as one form that exists in the industry, never as a standard.

## Tier 1: agent runtime architecture (8 candidates, A1–A8)

Owner: `llm-inference-integration`.

- Split a capability into three parts: the contract, a replaceable provider, and a separate package of tools that the model sees.
- Pair every registration with its inverse, so that teardown means releasing a scope.
- Manage context with three mechanisms: move oversized tool results out of the context, with fail-open behavior and loop protection; prune without a model before summarizing, with classified failure codes for compaction; and measure token pressure in a way that takes replay into account.
- Persist a checkpoint before a model request and before a tool causes a side effect.
- Separate sandbox policy from enforcement, and keep a snapshot from which a replay can rebuild it.
- Wrap tools with guards: a reminder on repeated calls and a cooperative timeout.
- Give subagents a contract that several providers can implement, and separate one-shot agents from ones that can continue.
- Track what has been read, so that a policy plugin can require a read before an edit.

These were merged into, or compared with, existing text in:

- `skills/skill-extraction-workflow/references/harness-patterns-and-eval.md` §7, which had only a record of the form at the documentation level;
- `skills/llm-inference-integration/references/agent-session-persistence.md`, where checkpoint timing complements the accounting rule from spec 030 (D1);
- `skills/llm-inference-integration/references/agent-command-sandbox.md`, checked against the escalation policy from spec 031 (E5).

## Tier 2: testing (3 candidates, B1–B3)

Owner: `testing-strategy`.

- Fixtures that inject faults into LLM recovery paths, in layers: a programmable compatible fault server, replay of recordings, and the existing policy of skipping without a key and running a preflight with credentials.
- A coverage gate that names path:line:col and runs in partitions, with performance and stress lanes kept apart by a config list.
- A gate for duplicate and dead code, and derived artifacts that are regenerated instead of refused.

The places to merge into were `skills/testing-strategy/references/ci-fixtures-and-flake-control.md`, `e2e-real-flow-testing.md` and `test-code-authoring-patterns.md`.

## Tier 3: routed or deferred

*The source register cites this section by its original heading, "第三档处置登记" (tier 3 outcomes).*

Recorded on 2026-08-22.

| Item | Outcome | Where it is recorded, or why |
| --- | --- | --- |
| Rolling change of provider at the application layer | Deferred. It is only a hypothesis: one source, which calls itself observational | `skills/platform-release-engineering/references/canary-and-rollout-strategy.md` § Topic-extension backlog. Adopt it only with ≥2 independent external sources. It comes up at that owner's next design round on provider transition, blue-green or in-process traffic switching |
| A registry of runtime invariants owned by a package | Weak keep. Whether it generalizes is left to an architecture round | Go: `skills/go-microservice-architecture/references/cross-cutting-concerns.md` § Topic-extension backlog. Python: `skills/python-service-architecture/references/packaging-runtime-readiness.md` § Topic-extension backlog. Both record a candidate, not guidance to adopt it. These files are now in `skills/software-architecture/references/`, under the same names |
| A snapshot that traces each layer of the launch environment | Discarded, final | Too narrow: one observation from one source, and no release or config owner has a gap that needs it. If a real gap in tracing configuration appears, open a new candidate on the new evidence instead of reviving this one |
| The chapters on the theoretical calculus | No new lesson, final | What can be acted on is already in tier 1 (05a5b65). The calculus itself does not become an agent rule |
| Details of writing text for a model to read | Confirmation only, final | A second independent observation of the rule from round 023 that wording a model sees is behavior. No new rule and no change to the owner's text |

The three final outcomes rest on the tiering in this plan, which the user approved by merging PR #17.

## Rules for every round, whatever the tier

1. A new session, a fresh load of `skill-extraction-workflow`, and a charter for each round.
2. A worktree first; no edits in a `main` or `dev` checkout.
3. No source name in executable text or repository history. A new label goes into the private alias file first, or the check fails. A set of examples needs its domain chosen before drafting.
4. An independent review and an adversarial challenge. A change beyond wording also needs a behavioral-evidence row (`RED-baseline` or `semantic-control`).
5. Register rows are added once per round. A change to an upstream owner goes through the impact-chain row and `check-ccl-skills.sh`.
6. The source keeps changing, so fetch its current state before landing and confirm the difference. The evaluation snapshot is not the baseline.

## Acceptance

- Tiers 1 and 2: the diff matches the map of targets, nothing was merely appended beside an existing rule, `r0_status=private-ok`, and no P0 or P1 finding is open.
- Tier 3: every item has a row at its owner or an explicit reason for discarding it.
- At the end, the program record on the maintainer's machine is set to phase-2 closed.
