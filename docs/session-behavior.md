# What the full install does in a session

The full install comes with hooks: small scripts that your coding tool runs at fixed points of a session. This page explains the three that you will notice most. One runs when you send a task, one before the first edit, and one when the agent stops. A skill that you add on its own with `npx skills` has no hooks, so nothing on this page applies to it.

All three only give instructions to the agent. They cannot guarantee that the agent follows them, and they give it no permission that it did not have.

## When you send a task

Before the agent looks into the task, it gets a short instruction:

- Load the skill that fits the task, and read it to the end. A skill that is already loaded in the current context does not have to be loaded again.
- Leave a narrow task with the one skill that owns it.
- If the user asked for an implementation or a repair, the work is not finished while a check has not run, has failed or has no clear result. Look into it, fix it safely and test again. A report alone is not enough.

In Claude Code, Codex and Antigravity, this arrives with your message. In OpenCode, it is part of the system prompt.

## Before the first edit

The agent is about to change a source file for the first time, or to hand work to another agent. If the hook sees no sign that the right skill is loaded, it sends the step back once. The agent then loads the skills it needs and tries again.

- You do not have to approve anything.
- The second try goes through, and so does another edit that runs at the same time. The hook does not prove that the agent chose the right skill.
- When the tool has compacted the conversation, a new context begins, and the hook can send one step back again.

This is separate from the safety checks, and from the rules that a project can set up for its own skills (owner dispatch).

## When the agent stops

A hook reads the last message of the agent. It works in Claude Code, Codex, Antigravity and OpenCode 2. OpenCode 1 does not pass the message on. In these cases, the hook asks the agent to check once more whether it can go on:

| The last message | What the hook asks for |
| --- | --- |
| It names a next step on a `proposed-next:` line | Take the step now if it is authorized and possible. Otherwise keep to the scope and say exactly what stands in the way |
| It hands a decision back to you: with `blocked:`, by waiting for approval, or with a closing "Should I proceed?" | Check whether this is a real blocker. If not, decide, and finish the rest of the work |
| It announces the agent's own next steps ("Next, I'll…", "接下来我会…"), or leaves one of them to a decision that nobody asked for | The same. An announced plan is no reason to stop |

Only these are real blockers:

- credentials or authority are missing
- a fact cannot be found locally
- the safety rules hold the action back
- the step would overturn a direction that you have set
- a tradeoff in the product is not settled

**Reviews are the agent's work too.** The main agent first reviews its own work in depth. Then it gets an independent review from outside, which it starts itself. A person has to review or sign off only when something that touches money, permissions or data is merged or launched, when an external contract is broken, and before destructive steps.

If you only asked for the status, the agent may stop.

**How often this happens.** One message from you leads to at most one such reminder, and a reminder about an edited document counts as the same one. Codex can get a second and last one, if the agent stops again without having done anything, or if a test that you asked for has still not run. A check of the form in which the agent hands a decision back to you can come on top, also once. After that, the agent can stop, even if it words the blocker in another way. Your next message starts afresh.

If the hook cannot tell which of your messages the agent is working on, or cannot save that it has already reminded the agent, it only shows a notice and lets the agent stop.

## Turn off automatic continuation

By default, an agent that names a next step it is authorized to take is asked to take it instead of stopping. If you would rather decide about each step yourself, tell the agent `关闭自动推进下一步` ("turn off automatic continuation"). Or put this at the top of `~/.config/ccl-skills/handoff-style.md`. If `XDG_CONFIG_HOME` is set, the file is in `$XDG_CONFIG_HOME/ccl-skills/` instead.

```
---
auto_continue: off
---
```

If the file already starts with a `---` block, add the line inside this block, not in a second one. The text below the second `---` replaces the default format in which the agent hands work back to you. Leave it empty if you want to keep the default.

The agent still finishes what you asked for, with its fixes, tests and review. Then it stops, and names the next step without starting it.

The setting covers all your projects and applies from your next message at the latest. To go back, set it to `on` or delete the line.
