# Connecting an LLM or algorithm, and launching it

> **When to come here**: connecting an LLM, calling a model, prompts, RAG, tool calls, model evaluation, and launching an algorithm capability.
> - Engineering entry: [`llm-inference-integration`](../skills/llm-inference-integration/SKILL.md)
> - Launch gates and material for algorithms: the [algorithm service launch handbook](algorithm-service-launch-handbook.md) covers them (this page links the entries and does not repeat them)

## When to use it

- Connecting or iterating on any LLM or inference capability (full coverage is under "What it covers" below).
- An algorithm capability is about to enter development or launch (a new capability or an iteration).

## Two lines: do not mix them up

| Your question | Where to go |
|---|---|
| How do I connect an LLM, write prompts, build RAG, or do streaming, caching and evaluation? | `llm-inference-integration` |
| Can this algorithm capability launch, what material does it need, and which gates does it pass? | [Algorithm service launch handbook](algorithm-service-launch-handbook.md) + the algorithm launch gate in `product-rd-workflow` |
| Have OpenCode/Codex/Claude generate or check the launch material for me | [Using CCL Skills for an algorithm launch](algorithm-service-launch-with-skills.md) |

## What it covers

`llm-inference-integration` covers model calls, prompt engineering, RAG, agents and tool calls, model routing, streaming, evaluation (eval), replay, shadow, token cost control, batch inference, and observability on the inference side.

Two more areas are easy to miss, but belong to it too:

- **One LLM gateway/client**: every model call goes through one small gateway, not scattered across handlers and domain services. The gateway brings together typed messages, model choice, response mode, timeouts, trace/request ids and tool schemas.
- **Running inference capacity**: readiness, when to register, capacity and degradation. **A service registers or announces itself only once it is really ready**. A process that has started or routes that are built do not mean that the model is loaded and can serve; using them as proof of readiness is a typical way to fail right at launch.

> **Building an agent runtime** (not only calling a model) is a large area of its own. **Accept it layer by layer** (startup/routing · session · the model loop of each turn · tool execution · permission decisions · persistence/recovery · sandbox), and walk representative turns through four paths: **allow / deny / resume / changing tools dynamically**. Details are in the skill's `agent-*` references.

Discipline that applies throughout:

- **Treat retrieval, tool and model output as untrusted data**: user uploads, retrieved documents, web content, tool results and model output are all untrusted until validated. They cross a trust boundary **before any privileged action** (against prompt injection, privilege escalation and data leaks). Boundaries for security, authorization, data integrity and tool execution always **fail closed**; only non-critical telemetry and logs may fail soft.
- **High-risk AI output**: product first defines the degraded or refused behavior users will see, and how support explains it; then engineering implements fallback, retry and degradation. The fallback of a high-impact route needs evidence of equal quality or a compliance approval. Without it, refuse or degrade explicitly; do not drop silently to a weaker model.
- **Evaluate before launch**: a change of model or prompt needs an offline evaluation baseline and a comparison of old and new; the happy path alone is not enough. Launch when **core business metrics do not drop**, not because a local metric of a sub-algorithm went up.
- **The output of optimizers and automatic prompt rewriting is untrusted input**: it passes a heldout set, a security review, a PII audit of traces, a check that the contract holds and a PR reviewed by a person before it is adopted.
- **Token cost and latency** are part of the engineering baseline, not something to look at after launch.

### Five stages when model output reaches a client

When a prompt, model or tool output, citation or provenance, refusal or degradation copy, streaming state, permission or capability, default or result shape may change what a client shows, does or decides, first establish the complete consumer universe from manifests, contracts, release targets and a repository inventory. Zero hits in the inference repository alone proves nothing.

- Affected consumers are known: first create the full design record, or the light record for a low-risk copy-only change, as [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md) describes, with Phase 0 from `testing-strategy`. `llm-inference-integration` returns the `producer_record` for prompt/model/tool and so on, with an immutable binding; each affected client returns its own member and the producer member/version it really ran. Phase 1 combines the design/test/producer/client set and judges sufficiency; the design owner then gives the verdict.
- The universe or a member is incomplete or cannot be accessed: record `unknown-consumers` and the owner/action for the gap, and stay `pending + blocked`. An offline eval, a ready model service or producer logs cannot close a gap on the client side.
- Only when the full set proves that no client renders the output or uses it for a state, action or decision may the work stay inference/backend-only. The product meaning still goes to the product owner, and `testing-strategy` gets the API/log/output verification and the proof of the full set. An inventory is not a verification of behavior.

## Launching an algorithm (with the existing handbooks)

An algorithm launch is a chain of gates. The authority is the [algorithm service launch handbook](algorithm-service-launch-handbook.md):

```mermaid
flowchart TD
  P["Project start"] --> R["Solution review: freeze the thresholds (do not change them on the spot at the launch review)"]
  R --> D["Development: several versions + monitoring + rollback"]
  D --> E["Evaluation and acceptance: offline evaluation + old/new comparison + bad cases"]
  E --> L{"Launch review: one of four conclusions"}
  L -->|"a veto item (such as a third-party model or private data without compliance)"| STOP["Sent back"]
  L -->|"passed"| G["Gradual rollout and observation"]
  G --> F["Full traffic"]
  F --> RT["Retrospective → extract reusable mechanisms from failures and stable successes"]
```

Three kinds of launch evidence: product evidence (goal / business baseline / boundary), evaluation evidence (report / dataset / comparison / bad cases), and launch evidence (several versions or gradual rollout / attribution / monitoring / rollback authority / risk owner). The veto items are in the SOP.

## Worked example: semantic reranking for search

1. Engineering with `llm-inference-integration`: embedding + reranking model, cache, token budget, degradation (back to the original order when the model is down).
2. Evaluation: compare the ranking quality of old and new on an offline heldout set, and confirm that business metrics do not drop.
3. Launch decision: this launches an algorithm capability → follow the algorithm launch handbook: the solution review freezes the thresholds, gradual rollout and observation, one of four conclusions.
4. Observability: add metrics and alerts for reranking latency and degradation rate (platform infrastructure handbook).
5. Retrospective: look at failures and stable successes, and let the extraction skill decide whether to keep, merge, move or add a reusable mechanism.

## Further reading

- [`llm-inference-integration` skill](../skills/llm-inference-integration/SKILL.md)
- [Algorithm service launch handbook](algorithm-service-launch-handbook.md) · [using CCL Skills for an algorithm launch](algorithm-service-launch-with-skills.md)
- [Platform infrastructure](platform-infra-handbook.md)
