# Delegating to AI agents and running work in parallel

> For people who ask an AI agent to share out work, and want to know what to expect from it. The rules the agent follows are in [`multi-agent-delegation`](../skills/multi-agent-delegation/SKILL.md).

A second agent is worth having when it brings something the first one lacks: hands for an independent piece of work, a fresh view of something finished, or room for material that would swamp one session. It costs a brief, a wait, a check, and roughly 3–10 times the tokens. A task being big, risky or full of reading is not a reason by itself.

## When to use it

| The work | What the agent should do |
|---|---|
| Small, tightly coupled, or needed before anything else can go on | Do it itself |
| A broad search, or a judgment that needs a fresh view | Use one worker |
| Each piece needs the result of the one before | Use one worker at a time, with a check in between |
| Several pieces that do not depend on each other | Run workers in parallel |
| A piece this session should stop owning | Hand it to a new session, which then owns it completely |

Work often becomes parallel halfway through a delivery, and that moment is easy to miss. You can also ask for it: "run a few agents in parallel", "have a subagent do it", "split this up".

A repository rule that every change needs its own worktree says where to work, not who does it. It is no reason to start another agent.

```mermaid
flowchart TD
  P["A clear plan, or the middle of a delivery"] --> Q1{"Can the agent already name the change, or is it needed right now?"}
  Q1 -->|"yes"| NO["Do it directly"]
  Q1 -->|"no"| Q2{"Two or more pieces that can finish without each other?"}
  Q2 -->|"no"| Q4{"A broad search, a fresh view, or separate pieces in a chain?"}
  Q4 -->|"no"| NO
  Q4 -->|"yes"| ONE["One worker, or one at a time"]
  Q2 -->|"yes"| Q3{"Do they write to the same files, state, migrations or contracts?"}
  Q3 -->|"yes"| ONE
  Q3 -->|"no"| PAR["A few workers in parallel"]
```

## How it goes

| Step | What happens | What must never happen |
|---|---|---|
| 1. Decide | The agent checks whether another agent helps, and whether someone already has the work | Two owners for one piece |
| 2. Prepare | It looks for conflicts in the plan, settles shared names and formats, and assigns anything two workers could both claim, such as the next migration number | Quietly changing a plan you approved |
| 3. Brief | It writes what the work is for, your requirements word for word, the limits, and what to return | Sending secrets, customer data or confidential material in the brief |
| 4. Watch | It sees each worker start, keeps a note of who has what, and looks again within 30 minutes | Waiting for a message from a worker that is stuck and cannot send one |
| 5. Check | It reads the changes and runs the tests itself | Taking "done" or "blocked" on trust |
| 6. Finish | It combines the pieces, tests them together, and tells you where things stand | Leaving you to ask whether it is done or who has it |

`product-rd-workflow` owns the plan, the lifecycle gates and acceptance. Delegation does not replace any of them, and the agent that handed out the work stays responsible for the result.

## What to look for in a report

For each piece you should be able to see:

- whether it is finished, and how the agent knows;
- if not, who has it, what it is waiting for, and when the agent will look again;
- what it needs from you, or that it needs nothing;
- whether you can close the session.

If one of these is missing, ask for it. It is the report that falls short, not your question.

## Rules worth knowing

- **Separate copies.** Several workers that change one repository each get their own worktree or clone (see [isolated development](worktree-isolation-handbook.md)). A worker that only reads does not need one.
- **Limited tools.** The brief limits what a worker sees; its tools limit what it can break. By default a worker cannot send messages, publish, read secrets or start other agents.
- **The right skills, really loaded.** The brief lists `required_skills`. The agent checks that the worker loaded them. If it did not, the agent sends the worker back or takes over, and does not ask you to step in.
- **Reviews say what they covered.** A free-form review must state `verdict_scope` (what it looked at) and `cannot_verify` (what it could not check). Without both, it does not count as a pass.
- **Workers can outlive or disappear with a session.** After an interruption, the agent confirms that each worker has stopped and checks what it changed. Work that must keep running goes to a scheduled job, a queue or a tracked process.
- **Finished agents do not mean finished work.** CI, deploys and outside reviews may still be running, and the agent reports them separately.

## Further reading

- [`multi-agent-delegation` skill](../skills/multi-agent-delegation/SKILL.md)
- [Isolated development and working alongside others](worktree-isolation-handbook.md) · [building a requirement, adding a feature, refactoring](feature-delivery-handbook.md)
