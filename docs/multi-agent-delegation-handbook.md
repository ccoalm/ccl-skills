# Delegating to AI agents and running work in parallel

> Topic page: use AI agents, subagents or parallel workers to carry out a plan that is already defined. The entry is [`multi-agent-delegation`](../skills/multi-agent-delegation/SKILL.md).
>
> The key distinction: **you delegate to agents to "distribute the work", not because it is "safer" or because "the task is big"**.

## When to use it

- A plan that is **already defined** contains several independent tasks with no shared state and no order between them.
- **In the middle of a delivery**, 2+ really independent slices appear (read-only review angles, or changes by repository or module whose write scopes do not overlap). This is a moment for it too, not only "planned from the start". **The most common miss is not noticing that the work has become parallel halfway through.**
- Someone says explicitly "run a few agents in parallel / have a subagent do it / split it over several agents / distribute it".

**Do not** use agents because a task is big, needs a lot of reading or "has risk". Do a single linear task directly; do not add the overhead of distributing it.

```mermaid
flowchart TD
  P["A defined plan, or the middle of a delivery"] --> Q1{"Is the only reason 'big task / a lot to read / risky'?"}
  Q1 -->|"yes"| NO["No agents: do a single linear task directly"]
  Q1 -->|"no"| Q2{"Does the plan have 2+ independent tasks?"}
  Q2 -->|"no, a single line"| NO
  Q2 -->|"yes"| Q3{"Shared state / order between the tasks?"}
  Q3 -->|"yes"| SER["Run them one after another, not in parallel"]
  Q3 -->|"no, really independent"| PAR["Several agents in parallel; independence decides how many"]
```

## Dividing the work with the lifecycle gates

| Who owns what |
|---|
| `product-rd-workflow` owns the lifecycle gates and the acceptance boundary |
| `multi-agent-delegation` owns the recipe for execution: splitting tasks, isolating context, deciding parallelism, staged review, verifying what agents produce, escalating when blocked |

That is: **first have a plan (from product-rd-workflow or a planning skill), then distribute the work with multi-agent-delegation**. Agents do not replace the plan.

## The flow at a glance

| Stage | What to do | Hard line |
|---|---|---|
| Split | Break the work into independent tasks that can run in parallel | Tasks with shared state or an order do not run in parallel |
| Check what leaves | Check the plan, requirement, status, retrospective or task card about to go into a worker prompt, and any text derived from them | It passes the artifact-egress confidentiality gate first; restricting capabilities cannot take back sensitive content already sent |
| Dispatch | Each worker brief carries an executable owner contract: `required_skills: [ccl-skills:<owner>, …]` | Take the smallest set that is enough; the controller picks the right owners before dispatch and does not leave the worker to guess |
| Isolate | Each worker has its own context | Workers that **change the repository** each get a worktree; read-only reviews do not need one (see the isolation handbook) |
| Limit the role | By default a worker is a leaf that cannot delegate further | It may delegate only when explicitly promoted to orchestrator, with a depth limit, a scope for its subtasks and the transcript returned |
| Parallelism | Independence decides how many run at once | — |
| Staged review | Review what the workers produce in stages | — |
| Verify | Verify the agents' output yourself; do not trust it blindly | A free-form reviewer must return `verdict_scope` and `cannot_verify`; the controller still verifies obligations outside the packet |
| Escalate | When stuck, escalate; do not spin | — |

```mermaid
flowchart TD
  SPL["Split: independent tasks that can run in parallel"] --> ISO["Isolate: each worker has its own context; workers that write to the repository get their own worktree (read-only reviews do not)"]
  ISO --> RUN["Run N workers in parallel"]
  RUN --> SR["Staged review: review the output in stages"]
  SR --> VER{"Verify the output yourself (do not blindly trust 'done')"}
  VER -->|"stuck"| ESC["Escalate, do not spin"]
  VER -->|"passed"| DONE["Combine and deliver (you are still responsible for the gates)"]
```

## Key discipline

- **Isolate parallel work**: several workers changing one repository each need their own worktree or clone; they cannot share a working tree (see [isolated development](worktree-isolation-handbook.md)). A read-only review worker does not change the repository and needs no worktree.
- **Restrict capabilities, not only context**: give a worker only the capabilities its task needs. By default **deny** side effects, durable writes, access across systems, reading secrets, further delegation and free code execution. Isolating context limits what it can see; restricting capabilities limits what it can break.
- **Check the prompt before you talk about capabilities**: before a plan, requirement, status, retrospective, task card, finding or review packet goes into a worker prompt, run the artifact-egress confidentiality gate of `product-rd-workflow` on it. The gate handles credentials, PII, customer data, unannounced strategy, NDA content and named people with a negative judgment. A tool allowlist only limits what is read and done after dispatch; it cannot take back what is already in the prompt.
- **Delegation lives within a turn and is easily orphaned**: by default a subagent lives only in the current turn. Interrupting the parent agent **does not guarantee that the child stopped** (it may still be running as an orphan), and side effects it already caused (files, git, outputs) stay. After an interruption, first confirm that it really stopped and check its write scope, then continue. Work that must outlive the turn uses a durable mechanism (a scheduled job, a queue, a managed background process), not a default subagent.
- **An owner contract counts only when the skills are really loaded, not when it is written down**: if a brief lists `required_skills`, the worker must really load them before it starts on the substance. The host has a mechanical backstop: it injects a cold-start reminder when a subagent is dispatched, and at the end checks whether the worker really invoked a skill. The backstop does not replace choosing the right owners.
- **When a skill was not loaded, the controller fixes it itself and does not turn to the user**: if a worker did not go through its owner skill, the controller dispatches again or adds the context. Do not escalate it into "please confirm, user".
- **A leaf worker does not delegate further**: prefer to turn off the delegation tools with the host's capabilities, and check the tool set that is really in effect. Another level is allowed only when a worker is explicitly promoted to orchestrator with a written depth limit, a scope for its subtasks and the transcript returned. Writing "do not dispatch again" in the prompt is not capability isolation.
- **Verify what agents return**: like any LLM output, a subagent's output is only a hypothesis. Verify it independently, above all when it claims "passed" or "done".
- **A review verdict has a scope**: the return of a free-form reviewer must explicitly contain `verdict_scope` and `cannot_verify`; without either, it is not a complete review. This sentence is only prose, and no parser will stop it for you: **if either is missing, the controller treats the result as `INCONCLUSIVE` and dispatches again; it must not read it as a pass**. The check belongs in the controller's own convergence logic; do not count on the reviewer to remember it. Requirements not in the packet, obligations in unchanged code and content removed by the confidentiality gate are still checked by the controller by default; they do not pass because the reviewer did not mention them. A constrained wrapper follows its own pass-record contract.
- **"Stuck / cannot reproduce / environment not available" is a claim of giving up, not a result**: this is different from "verify what agents return". That rule guards against false success; this one guards against accepting a surrender as a conclusion. When you get such a reply, check it yourself: is it really the environment, or was the task not done?
- **Watch for silent truncation when you read a worker's return**: a large diff or report read through a tool that keeps only the head and tail looks complete, but the middle is gone. Read what you need to check in parts, or save it to disk first; do not judge from truncated content.
- **Delegating does not remove your responsibility**: you still answer for the final delivery and the gates; the agents only carry out the work.
- **Anchor progress to a durable file**: use the durable file `multi-agent-delegation` defines for the progress of the delegation, not only the conversation; a subagent's context is isolated.

## Further reading

- [`multi-agent-delegation` skill](../skills/multi-agent-delegation/SKILL.md)
- [Isolated development and working alongside others](worktree-isolation-handbook.md) · [building a requirement, adding a feature, refactoring](feature-delivery-handbook.md)
- If `superpowers:dispatching-parallel-agents` or `subagent-driven-development` is installed, you can have those skills write the execution recipe
