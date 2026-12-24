# 033: What to borrow from the runtime architecture of a product repository built by agents

Status: closed. Tier 1 landed in 05a5b65, tier 2 in c54eba3f, and every tier 3 item has a recorded outcome (table below). The full list of candidates and the pointers to the source are kept in a private archive on the maintainer's machine; no source name enters the shared tree.

## Background

Round 023 borrowed the development discipline of one external product repository, and its follow-ups (030, 031, 032) are closed. This second phase looked at what 023 had not covered: the runtime architecture of the source code, and the paper that explains the theory of how its parts compose.

The evaluation on 2026-08-22 produced 16 candidates: 11 to keep and 5 to route elsewhere or discard, in three tiers by owner. All of it is observed evidence, from the code's contracts and doc comments and a close read of chapters 1, 5, 6 and 8 of the paper. It is still one source, so what landed is worded as one approach seen in the industry, never as a standard.

## Tier 1: agent runtime architecture (8 candidates, A1–A8)

Owner: `llm-inference-integration`.

- Split a capability into three parts: the contract, a replaceable provider, and a separate package of tools that the model sees.
- Pair every registration with its inverse, so that teardown means releasing a scope.
- Manage context with three mechanisms: move oversized tool results out of the context (if the move fails, the tool call still succeeds and the model gets a shortened result; the tool that reads a moved result back is exempt, or it would loop); prune without a model before summarizing, with classified failure codes for compaction; and measure token pressure in a way that takes replay into account.
- Persist a checkpoint before a model request and before a tool causes a side effect.
- Separate sandbox policy from enforcement, and keep a snapshot from which a replay can rebuild it.
- Wrap tools with guards: a reminder on repeated calls and a cooperative timeout.
- Give subagents a contract that several providers can implement, and separate one-shot agents from ones that can continue.
- Track what has been read, so that a policy plugin can require a read before an edit.

They were to be merged into existing text, not added beside it, after reading each target section in full to see what it already covered. The targets were:

- `skills/skill-extraction-workflow/references/harness-patterns-and-eval.md` §7, which at the time only described the pattern;
- `skills/llm-inference-integration/references/agent-session-persistence.md`, where checkpoint timing complements the accounting rule from spec 030 (D1);
- `skills/llm-inference-integration/references/agent-command-sandbox.md`, checked against the escalation policy from spec 031 (E5).

## Tier 2: testing (3 candidates, B1–B3)

Owner: `testing-strategy`.

- Fixtures that inject faults into LLM recovery paths, in layers: a programmable fault server with a compatible API, replay of recorded responses, and the existing policy of skipping without a key and running a preflight with credentials.
- A coverage gate that runs in partitions and names each uncovered place as path:line:col, with the performance and stress lanes kept apart by a list in the configuration.
- A gate for duplicate and dead code, and a rule for generated files that have become stale. The candidate was to regenerate them instead of failing. In the rule that landed, the hook fails and prints the command to run.

The places to merge into were `skills/testing-strategy/references/ci-fixtures-and-flake-control.md`, `e2e-real-flow-testing.md` and `test-code-authoring-patterns.md`.

## Tier 3: routed or deferred

*The source register cites this section by its original heading, "第三档处置登记" (tier 3 outcomes).*

Recorded on 2026-08-22.

| Item | Outcome | Where it is recorded, or why |
| --- | --- | --- |
| Rolling change of provider at the application layer | Deferred. It is only a hypothesis: one source, which describes its own findings as observational | `skills/platform-release-engineering/references/canary-and-rollout-strategy.md` § Topic-extension backlog. Adopt it only with ≥2 independent external sources. It comes up at that owner's next design round on provider transition, blue-green or in-process traffic switching |
| A registry of runtime invariants owned by a package | Weak keep. Whether it generalizes is left to the next architecture round | Go: `skills/go-microservice-architecture/references/cross-cutting-concerns.md` § Topic-extension backlog. Python: `skills/python-service-architecture/references/packaging-runtime-readiness.md` § Topic-extension backlog. Both record a candidate, not guidance to adopt it. These files are now in `skills/software-architecture/references/`, under the same names |
| A snapshot that traces each layer of the launch environment | Discarded, final | Too narrow: one observation from one source, and no release or config owner has a gap that needs it. If a real gap in tracing configuration appears, open a new candidate on the new evidence instead of reviving this one |
| The paper's chapters on its formal calculus | No new lesson, final | What can be acted on is already in tier 1 (05a5b65). The calculus itself does not become an agent rule |
| Details of how to write text that a model reads | Confirmation only, final | A second independent observation of the rule from round 023 that wording a model sees is behavior. No new rule and no change to the owner's text |

The three final outcomes rest on the tiering in this plan, which the user approved by merging PR #17.

## Rules for every round, whatever the tier

1. A new session, a fresh load of `skill-extraction-workflow`, and a charter for each round.
2. A worktree first; no edits in a `main` or `dev` checkout.
3. No source name in the text that agents follow or in the repository history. A new label for a source goes first into the private alias file, the list of names that must not appear here, or the check fails. Choose a neutral subject area for a set of examples before drafting them.
4. An independent review and a challenge, a second review that tries to break the change. A change beyond wording also needs a behavioral-evidence row: `RED-baseline` (a check failed without the change) or `semantic-control` (no failure was observed without it). The second kind can only add to the first: every skill changed beyond wording needs at least one `RED-baseline` row.
5. Rows in the source register, the table that lists every change to a shared skill, are added once per round. A change to a skill that others build on needs an impact-chain row there, which `check-ccl-skills.sh` checks.
6. The source keeps changing, so fetch its current version before landing and check the change against that. The evaluation snapshot is not the baseline.

## Acceptance

- Tiers 1 and 2, each: the diff matches the map of targets, new text was merged into existing rules instead of added beside them, no private name was found (`r0_status=private-ok`), and the review and the challenge have converged, with no P0 or P1 finding left open.
- Tier 3: every item has a row at its owner or an explicit reason for discarding it.
- At the end, the program record on the maintainer's machine is set to phase-2 closed.
