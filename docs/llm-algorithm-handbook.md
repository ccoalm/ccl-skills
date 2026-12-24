# Connecting an LLM or algorithm, and launching it

> **When to come here**: you are connecting an LLM, calling a model, working on prompts, RAG, tool calls or model evaluation, or launching an algorithm capability.
> - Engineering entry: [`llm-inference-integration`](../skills/llm-inference-integration/SKILL.md)
> - Launch gates and material for algorithms: read the [algorithm service launch handbook](algorithm-service-launch-handbook.md) (this page only links to it)

## When to use it

- You are connecting or iterating on any LLM or inference capability (the full list is under "What it covers" below).
- An algorithm capability is about to enter development or launch (a new capability or an iteration).

## Integration and launch are separate questions

| Your question | Where to go |
|---|---|
| How do I connect an LLM, write prompts, build RAG, or do streaming, caching and evaluation? | `llm-inference-integration` |
| Can this algorithm capability launch, what material does it need, and which gates does it pass? | [Algorithm service launch handbook](algorithm-service-launch-handbook.md) + the algorithm launch gate in `product-rd-workflow` |
| Have OpenCode/Codex/Claude generate or check the launch material for me | [Using CCL Skills for an algorithm launch](algorithm-service-launch-with-skills.md) |

## What it covers

`llm-inference-integration` covers model calls, prompt engineering, RAG, agents and tool calls, model routing, streaming, evaluation (eval), replay, shadow, token cost control, batch inference, and observability on the inference side.

It also owns two areas that are easy to miss:

- **One LLM gateway/client**: every model call goes through one small gateway, so that calls are not scattered across handlers and domain services. The gateway handles typed messages, model choice, response mode, timeouts, trace/request ids and tool schemas.
- **Running inference capacity**: how to judge readiness, when to register, capacity and degradation. **A service may register or announce itself only once it is really ready**. The process may have started and the routes may be built while the model is still not loaded and cannot serve. Taking those as proof of readiness is a typical way to fail right at launch.

> **Building an agent runtime** (not only calling a model) is a large area of its own. You must **run acceptance layer by layer** (startup/routing · session · the model loop of each turn · tool execution · permission decisions · persistence/recovery · sandbox) and take representative turns through four paths: **allow / deny / resume / changing tools dynamically**. Details are in the skill's `agent-*` references.

These rules apply throughout:

- **Treat retrieval, tool and model output as untrusted data**: user uploads, retrieved documents, web content, tool results and model output are all untrusted until validated. Check them at a trust boundary **before you use them in any privileged action**, to prevent prompt injection, privilege escalation and data leaks. Boundaries for security, authorization, data integrity and tool execution always **fail closed**; only non-critical telemetry and logs may fail soft.
- **High-risk AI output**: product first defines the degraded or refused behavior users will see, and how support explains it; then engineering implements fallback, retry and degradation. On a high-impact route, a fallback needs evidence of equal quality or a compliance approval. Without either, refuse or degrade explicitly; never drop silently to a weaker model.
- **Evaluate before launch**: when you change a model or prompt, you need an offline evaluation baseline and a comparison of old and new; the happy path alone is not enough. Judge the launch by whether **core business metrics hold**, not by a gain in the local metric of one sub-algorithm.
- **Treat the output of optimizers and automatic prompt rewriting as untrusted input**. Before you adopt it, it must pass a heldout set, a security review, a PII audit of traces, a check that the contract still holds and a PR reviewed by a person.
- **Token cost and latency** are part of the engineering baseline, not something to look at after launch.

### Five stages when model output reaches a client

A change to a prompt, model or tool output, citation or provenance, refusal or degradation copy, streaming state, permission or capability, default or result shape can alter what a client shows, does or decides. When it might, first list everything that consumes the output (the consumer universe) from manifests, contracts, release targets and a repository inventory. Zero hits in the inference repository alone proves nothing.

- If you know which consumers are affected, first create the full design record, or the light record for a low-risk copy-only change, as [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md) describes, with Phase 0 from `testing-strategy`. `llm-inference-integration` returns the `producer_record` for prompt/model/tool and so on, with an immutable binding; each affected client returns its own member and the producer member/version it actually ran. Phase 1 combines the design/test/producer/client set and judges sufficiency; the design owner then gives the verdict.
- If the universe or a member is incomplete or cannot be accessed, record `unknown-consumers` and the owner/action for the gap, and stay `pending + blocked`. An offline eval, a ready model service or producer logs cannot close a gap on the client side.
- The work may stay inference/backend-only only when the full set proves that no client renders the output or uses it for a state, action or decision. The product owner still decides what the output means to the product, and `testing-strategy` still gets the API/log/output verification and the proof of the full set. An inventory does not verify behavior.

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
2. Evaluate: compare the ranking quality of old and new on an offline heldout set, and confirm that business metrics do not drop.
3. Decide on the launch: this launches an algorithm capability → follow the algorithm launch handbook. Freeze the thresholds in the solution review, roll out gradually and observe, then reach one of the four conclusions.
4. Observability: add metrics and alerts for reranking latency and degradation rate (platform infrastructure handbook).
5. Retrospective: look at failures and stable successes, and let the extraction skill decide whether to keep, merge, move or add a reusable mechanism.

## Further reading

- [`llm-inference-integration` skill](../skills/llm-inference-integration/SKILL.md)
- [Algorithm service launch handbook](algorithm-service-launch-handbook.md) · [using CCL Skills for an algorithm launch](algorithm-service-launch-with-skills.md)
- [Platform infrastructure](platform-infra-handbook.md)
