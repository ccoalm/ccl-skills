# Delegating to AI agents and running work in parallel

> For people who ask an AI agent to share out work, and want to know what to expect from it. The rules the agent follows are in [`multi-agent-delegation`](../skills/multi-agent-delegation/SKILL.md).

A second agent is worth having when the whole job gets done sooner or better with it: another pair of hands for a piece that stands alone, close reading of a long list, a fresh view of something finished, or room for material that would swamp one session. It costs a brief, a wait and a check, and several agents use roughly 3 to 10 times the tokens. That a task is big or feels risky is not a reason by itself.

## When to use it

| The work | What the agent should do |
|---|---|
| One fix, a chain of steps, or changes mostly in the same files | Do it itself |
| Several sizeable pieces that can run side by side, now or after one short shared step | Run one worker for each piece that is ready: usually two to four when they write code, six to eight when the pieces are small, alike and quick to check |
| A long list in which every item counts, such as files, documents or call sites | Split the list if it is too long to read closely in one go, and check that every item has a result |
| A broad search, or large parts nobody has looked at yet | Send out workers that only read, and read the core itself meanwhile |
| Work shared among agents: each piece, unless your request and its documents give every module or task in it more than ten lines, for example a page of its own | Get a fresh reviewer that knows your words, not the brief |
| A piece this session should stop owning | Hand it to a new session, which then owns it completely |

Work often becomes parallel halfway through a delivery, and that moment is easy to miss. You can also ask for it: "run a few agents in parallel", "have a subagent do it", "split this up".

A repository rule that every change needs its own worktree says where to work, not who does it. It is no reason to start another agent.

```mermaid
flowchart TD
  P["A clear plan, or the middle of a delivery"] --> Q1{"One fix, a chain of steps, or changes mostly in the same files?"}
  Q1 -->|"yes"| NO["One agent does it"]
  Q1 -->|"no"| Q2{"Can a worker finish and check a piece alone, and does that take clearly longer than handing it out?"}
  Q2 -->|"no"| NO
  Q2 -->|"yes"| Q3{"Do the pieces share a decision, a file or other state?"}
  Q3 -->|"no"| PAR["One worker for each ready piece, as many as the agent can follow"]
  Q3 -->|"yes, and it can be settled first"| SET["Do that short shared step first"]
  SET --> PAR
  Q3 -->|"yes, and it cannot"| NO
```

## How it goes

| Step | What happens | What must never happen |
|---|---|---|
| 1. Decide | The agent checks whether another agent helps, and whether someone already has the work | Two owners for one piece |
| 2. Prepare | It looks for contradictions between your documents and the existing code, asks you about each one, settles shared names and formats, and assigns anything two workers could both claim, such as the next migration number | Quietly changing a plan you approved |
| 3. Brief | It writes what the work is for, your requirements word for word, the limits, and what to return | Sending secrets, customer data or confidential material in the brief |
| 4. Watch | It sees each worker start, keeps a note of who has what, and looks again when the first piece could be done, after 30 minutes at the latest | Waiting for a message from a worker that is stuck and cannot send one |
| 5. Check | As each piece comes back, it reads the changes, runs the tests itself and joins the piece, without waiting for the others | Taking "done" or "blocked" on trust |
| 6. Finish | It tests the joined result once more as a whole, and tells you where things stand | Leaving you to ask whether it is done or who has it |

`product-rd-workflow` owns the plan, the lifecycle gates and acceptance. Delegation does not replace any of them, and the agent that handed out the work stays responsible for the result.

## What to look for in a report

For each piece you should be able to see:

- whether it is finished, and how the agent knows;
- if not, who has it, what it is waiting for, and when the agent will look again;
- what it needs from you, or that it needs nothing. A contradiction or a gap stays a question to you, whoever found it, and even if the finished code already works around it;
- whether you can close the session.

If one of these is missing, ask for it. It is the report that falls short, not your question.

## Rules worth knowing

- **Separate copies.** Several workers that change one repository each get their own worktree (see [isolated development](worktree-isolation-handbook.md)). A worker that only reads does not need one; only a reviewer gets its own as well, so that nothing changes while it looks.
- **Limited tools.** The brief limits what a worker sees; its tools limit what it can break. By default a worker cannot send messages, publish, read secrets or start other agents.
- **The right skills, really loaded.** The brief lists `required_skills`. The agent checks that the worker loaded them, or gives them to the worker in advance. If they are missing, the agent sends the worker back or takes over, and does not ask you to step in.
- **The right model for each piece.** The agent names a model for every worker it starts, where the host lets it: the strongest for architecture, design, access rights, separation of tenants, security, possible data loss and the last review of the whole change, the cheapest only for copying in what the plan already contains or a mechanical fix in one file, and otherwise at least a middle one. If it names none, many hosts quietly give every worker the session's own model, which is often the dearest. A high-risk review never runs on a cheap default.
- **Fresh eyes for what a brief can get wrong.** What the agent misread in your request, it writes into the brief, the worker builds it, and the tests confirm it. So when several agents share a job, each piece is also reviewed by another agent, however small it is. That agent gets your own words instead of the brief. A piece needs no such review if your request and its documents give every module or task in it more than ten lines, for example a page of its own, because there it finds little and takes time. The review starts as soon as the piece's whole change is there, beside long checks and the rest of the work. The joined result and later fixes get none. A worker that changes nothing gets none either, nor does a job that one agent does alone, unless you ask for it. If such a review fails twice, or the reviewer may not get a text it needs or could reach one it must not see, the report tells you which piece went without one.
- **Reviews say what they covered.** Such a review must state `verdict_scope` (what it looked at) and `cannot_verify` (what it could not check). Without both, it does not count as a pass. It never replaces the code review that a change needs before it lands.
- **Workers can outlive or disappear with a session.** After an interruption, the agent confirms that each worker has stopped and checks what it changed. Work that must keep running goes to a scheduled job, a queue or a tracked process.
- **Finished agents do not mean finished work.** CI, deploys and outside reviews may still be running, and the agent reports them separately.

## Further reading

- [`multi-agent-delegation` skill](../skills/multi-agent-delegation/SKILL.md)
- [Isolated development and working alongside others](worktree-isolation-handbook.md) · [delivering features and refactors](feature-delivery-handbook.md)
