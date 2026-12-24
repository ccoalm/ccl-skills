# Delegating to AI agents and running work in parallel

> This page is about using AI agents, subagents or parallel workers to carry out a plan that is already defined. Start with [`multi-agent-delegation`](../skills/multi-agent-delegation/SKILL.md).
>
> The point to remember: **delegate to agents to spread the work out, not because it feels safer or because the task is big**.

## When to use it

- You have an **already defined** plan with several independent tasks that share no state and have no order between them.
- **In the middle of a delivery**, 2+ truly independent slices appear: read-only review angles, or changes by repository or module whose write scopes do not overlap. You do not have to have planned it from the start. **The most common miss is not noticing halfway through that the work can now run in parallel.**
- Someone says explicitly "run a few agents in parallel / have a subagent do it / split it over several agents / distribute it".

**Do not** use agents because a task is big, needs a lot of reading or "has risk". Do a single linear task yourself, without the overhead of distributing it.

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
| `multi-agent-delegation` owns how the work is run: splitting tasks, isolating context, deciding parallelism, staged review, verifying what agents produce, escalating when blocked |

So **first get a plan (from product-rd-workflow or a planning skill), then distribute the work with multi-agent-delegation**. Agents do not replace the plan.

## The flow at a glance

| Stage | What to do | Hard line |
|---|---|---|
| Split | Break the work into independent tasks that can run in parallel | Tasks with shared state or an order do not run in parallel |
| Check what leaves | Check the plan, requirement, status, retrospective or task card about to go into a worker prompt, and any text derived from them | It passes the artifact-egress confidentiality gate first; restricting capabilities cannot take back sensitive content already sent |
| Dispatch | Each worker brief carries an executable owner contract: `required_skills: [ccl-skills:<owner>, …]` | Take the smallest set that is enough. The controller picks the right owners before dispatch; the worker should not have to guess |
| Isolate | Each worker has its own context | Workers that **change the repository** each get a worktree; read-only reviews do not need one (see the isolation handbook) |
| Limit the role | By default a worker is a leaf that cannot delegate further | It may delegate only when explicitly promoted to orchestrator, with a depth limit, a scope for its subtasks and the transcript returned |
| Parallelism | Let the independence of the tasks decide how many run at once | — |
| Staged review | Review what the workers produce in stages | — |
| Verify | Verify the agents' output yourself; do not trust it blindly | A free-form reviewer must return `verdict_scope` and `cannot_verify`; the controller still verifies obligations outside the packet |
| Escalate | When you are stuck, escalate; do not keep trying the same thing | — |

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

- **Isolate parallel work**: if several workers change one repository, each needs its own worktree or clone; they must not share a working tree (see [isolated development](worktree-isolation-handbook.md)). A read-only review worker does not change the repository and needs no worktree.
- **Restrict capabilities, not only context**: give a worker only the capabilities its task needs. By default **deny** side effects, durable writes, access across systems, reading secrets, further delegation and free code execution. Isolating its context limits what it can see; restricting its capabilities limits what it can break.
- **Check the prompt before you think about capabilities**: before a plan, requirement, status, retrospective, task card, finding or review packet goes into a worker prompt, run the artifact-egress confidentiality gate of `product-rd-workflow` on it. The gate handles credentials, PII, customer data, unannounced strategy, NDA content and named people with a negative judgment. A tool allowlist only limits what is read and done after dispatch; it cannot take back what is already in the prompt.
- **A subagent lives only within a turn and is easily orphaned**. That is the default. If you interrupt the parent agent, **the child may not have stopped**: it may still be running as an orphan, and the side effects it already caused (files, git, outputs) stay. After an interruption, confirm that it really stopped and check its write scope before you continue. For work that must outlive the turn, use a durable mechanism (a scheduled job, a queue, a managed background process), not a default subagent.
- **Writing an owner contract down is not enough; the skills must be loaded**: if a brief lists `required_skills`, the worker must actually load them before it starts on the substance. The host has an automatic backstop. It injects a cold-start reminder when a subagent is dispatched, and at the end checks whether the worker really invoked a skill. You still have to choose the right owners yourself.
- **When a skill was not loaded, the controller fixes it itself and does not turn to the user**: if a worker did not go through its owner skill, the controller dispatches again or adds the context. It does not ask the user to confirm.
- **A leaf worker does not delegate further**: preferably turn off its delegation tools through the host, and check which tools are actually in effect. Allow another level only when you explicitly promote a worker to orchestrator, with a written depth limit, a scope for its subtasks and the transcript returned. Writing "do not dispatch again" in the prompt does not isolate its capabilities.
- **Verify what agents return**: like any LLM output, a subagent's output is only a hypothesis. You must verify it independently, above all when it claims "passed" or "done".
- **A review verdict has a scope**: what a free-form reviewer returns must explicitly contain `verdict_scope` and `cannot_verify`. If either is missing, the review is not complete. No parser enforces this for you, so the controller must: **if either is missing, it treats the result as `INCONCLUSIVE` and dispatches again; it must not read it as a pass**. Put this check in the controller's own convergence logic, and do not count on the reviewer to remember it. By default, the controller still checks what the reviewer could not see: requirements not in the packet, obligations in unchanged code, and content removed by the confidentiality gate. They do not pass just because the reviewer did not mention them. A constrained wrapper follows its own pass-record contract.
- **A worker that replies "stuck", "cannot reproduce" or "environment not available" has given up; that is not a result**. The rule above guards against false success; this one keeps you from accepting a surrender as a conclusion. When you get such a reply, check it yourself: is it really the environment, or was the task not done?
- **Watch for silent truncation when you read a worker's return**: some tools keep only the head and tail of a large diff or report. It looks complete, but the middle is gone. If you need to check it, read it in parts or save it to disk first; do not judge from truncated content.
- **Delegating does not remove your responsibility**: you still answer for the final delivery and the gates; the agents only carry out the work.
- **Record progress in a durable file**: a subagent's context is isolated, so the conversation alone is not enough. Record the progress of the delegation in the durable file that `multi-agent-delegation` defines.

## Further reading

- [`multi-agent-delegation` skill](../skills/multi-agent-delegation/SKILL.md)
- [Isolated development and working alongside others](worktree-isolation-handbook.md) · [building a requirement, adding a feature, refactoring](feature-delivery-handbook.md)
- If `superpowers:dispatching-parallel-agents` or `subagent-driven-development` is installed, you can have those skills plan how the work is run
