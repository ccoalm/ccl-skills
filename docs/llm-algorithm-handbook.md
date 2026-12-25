# Integrating and launching an LLM or algorithm

> **When to come here**: you are calling a model, or working on prompts, RAG, tool calls, model evaluation or anything else listed under [What the skill covers](#what-the-skill-covers). Or an algorithm capability, new or improved, is about to go into development or launch.

## Building and launching are two separate questions

| Your question | Where to go |
|---|---|
| How do I call an LLM, write prompts, build RAG, or handle streaming, caching and evaluation? | [`llm-inference-integration`](../skills/llm-inference-integration/SKILL.md) |
| Can this algorithm capability launch, which documents and evidence does it need, and which gates does it have to pass? | [Launching an algorithm service](algorithm-service-launch-handbook.md), and the algorithm launch gate in `product-rd-workflow` |
| Can OpenCode, Codex or Claude prepare or check the launch documents for me? | [Using CCL Skills for an algorithm launch](algorithm-service-launch-with-skills.md) |

## What the skill covers

`llm-inference-integration` covers model calls, prompt engineering, RAG, agents and tool calls, model routing, streaming, evaluation, replay, shadow runs, control of token cost, batch inference, and inference observability.

It also owns two areas that are easy to miss:

- **One gateway for all model calls.** Every call goes through one small LLM gateway or client, so calls are not scattered across handlers and domain services. The gateway takes care of typed messages, the choice of model, the response mode, timeouts, trace and request ids, and tool schemas.
- **Operating the inference service.** This covers how to tell that a service is ready, when to register it, its capacity, and how it degrades. **A service may register or announce itself only once it can really serve requests.** The process may be up and the routes in place while the model is still loading and cannot serve anything. Taking those as proof of readiness is a typical cause of failures right at launch.

> **Building an agent runtime** is a large area of its own, much more than calling a model. You must **test and accept each layer on its own**: startup and routing, session, the model loop of each turn, tool execution, permission decisions, persistence and recovery, sandbox. You must also run representative turns through four paths: **allow, deny, resume, and a change of tools while the agent is running**. The `agent-*` references of the skill have the details.

## Rules for everything you build

- **Treat retrieval, tool and model output as untrusted data.** User uploads, retrieved documents, web content, tool results and model output are all untrusted until you have validated them. Check them at a trust boundary **before you use them in any privileged action**; this prevents prompt injection, privilege escalation and data leaks. The boundaries for security, authorization, data integrity and tool execution always **fail closed**: if a check fails or cannot decide, the action does not happen. Only non-critical telemetry and logs may fail soft, so that the work goes on without them.
- **For high-risk AI output, product decides first.** Product defines what users see when the system degrades or refuses, and how support explains it. Only then does engineering build fallback, retry and degradation. On a high-impact route, a fallback needs evidence that its quality is equal, or an approval from compliance. Without either, refuse or degrade openly. Never switch silently to a weaker model.
- **Evaluate before launch.** A change to a model or a prompt needs an offline evaluation baseline and a comparison of old and new; the happy path alone is not enough. Judge the launch by whether the **core business metrics hold**, not by a better metric for one algorithm in the chain.
- **Treat what an optimizer or automatic prompt rewriting produces as untrusted input.** Before you adopt it, it must pass an evaluation on a held-out set (examples that have not been used to build or tune anything, or to choose between attempts), a security review, a check of the traces for personal data (PII), a check that the contract still holds, and a PR reviewed by a person.
- **Count token cost and latency as part of the engineering baseline.** Look at them before launch, not only afterwards.

## When model output reaches a client

A change on the inference side can alter what a client shows, does or decides. This can happen when you change a prompt, model or tool output, a citation or its source, the text of a refusal or degradation, a streaming state, a permission or capability, a default, or the shape of a result.

If your change might do this, first list everything that consumes the output. This list is called the consumer universe. Take it from manifests, contracts, release targets and a repository inventory. Finding no use in the inference repository proves nothing.

**If you know which consumers are affected**, follow these steps in order. All sides write into one shared record: the design, the tests, each producer (the side that creates the output, here the model, prompt or tool) and each client.

1. Create the full design record, or the lightweight one if the change is low-risk and only affects wording, as [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md) describes.
2. Get testing Phase 0 from `testing-strategy`: before you implement, it decides which tests have to prove the change.
3. Implement and run it. `llm-inference-integration` returns the `producer_record` for prompt/model/tool and so on, with an immutable binding. Each affected client returns its own part of the record, and names the producer part and version that it actually ran.
4. After the run, Phase 1 combines the design/test/producer/client set and judges sufficiency; the design owner then gives the verdict.

**If the list or what you know about one of the consumers is incomplete, or you cannot access one**, record `unknown-consumers` and the owner/action for the gap, and stay `pending + blocked`. An offline evaluation, a model service that is ready or the producer's logs cannot close a gap on the client side.

**The work may stay on the inference or backend side only when** the full list proves that no client displays the output or uses it for a state, an action or a decision. The product owner still decides what the output means for the product. `testing-strategy` still needs the results of the API, log and output checks, and the proof that the list is complete. A list of consumers does not verify behavior.

## Launching an algorithm

An algorithm launch is a chain of gates. The [launch handbook](algorithm-service-launch-handbook.md) takes you through them:

```mermaid
flowchart TD
  P["Project start"] --> R["Solution review: freeze the thresholds here, do not change them on the spot at the launch review"]
  R --> D["Development: several versions, monitoring, rollback"]
  D --> E["Evaluation and acceptance: offline evaluation, comparison of old and new, failure cases"]
  E --> L{"Launch review: one of four conclusions"}
  L -->|"a veto item, such as a third-party model or private data without a compliance confirmation"| STOP["Sent back"]
  L -->|"passed"| G["Experiment or gradual rollout"]
  G --> F["Full launch"]
  F --> RT["Retrospective: what to reuse from failures and from what worked reliably"]
```

The review looks at product evidence, evaluation evidence and launch evidence. The [launch handbook](algorithm-service-launch-handbook.md#what-the-launch-review-looks-at) lists what each one contains, and the launch SOP has the [four conclusions](../skills/product-rd-workflow/references/algorithm-launch-sop.md#16-launch-review-conclusions) and the [veto items](../skills/product-rd-workflow/references/algorithm-launch-sop.md#17-veto-items). In principle, any veto item stops the launch.

## Example: semantic reranking for search

This is the launch of an algorithm capability, so follow the launch handbook from the start.

1. **Freeze the thresholds** in the solution review.
2. **Build it** with `llm-inference-integration`: the embedding and reranking models, the cache, the token budget, and what happens when the model is down (search goes back to the original order).
3. **Make it observable.** Add metrics and alerts for the reranking latency and for how often search degrades. The [platform handbook](platform-infra-handbook.md) says how.
4. **Evaluate it.** Compare the ranking quality of old and new offline on a held-out set, and confirm that the business metrics do not drop.
5. **Decide on the launch.** The launch review reaches one of the four conclusions. A change like this first gets an experiment or a gradual rollout. The full launch is allowed only when that has run stably.
6. **Run a retrospective.** Take the failures, and what worked reliably, to `skill-extraction-workflow`. It decides which reusable lessons to keep, merge, move or add.

## Further reading

- [`llm-inference-integration`](../skills/llm-inference-integration/SKILL.md)
- [Launching an algorithm service](algorithm-service-launch-handbook.md) · [using CCL Skills for an algorithm launch](algorithm-service-launch-with-skills.md)
- [Platform infrastructure](platform-infra-handbook.md)
