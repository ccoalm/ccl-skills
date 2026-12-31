# What the full install does in a session

The full install from the [quick start](../README.md#quick-start) comes with hooks: small scripts that your coding tool runs at fixed points of a session. This page explains the three that you will notice most. One runs when you send a task, one before the first edit, and one when the agent stops. A skill that you add on its own with `npx skills` has no hooks, so nothing on this page applies to it.

All three tell the agent what to do. They cannot guarantee that it does so, and they never give it a new permission.

## When you send a task

Before the agent looks into the task, a hook tells it three things:

- **Load the skill that fits the task, and read all of it.** A skill that is already loaded in the current context does not have to be loaded again.
- **Keep a narrow task narrow.** One skill is enough for it.
- **Finish what was asked for.** An implementation or a fix is finished only when every check has run and passed. Otherwise the agent looks into the cause, fixes it safely and tests again. A report alone is not enough.

In Claude Code, Codex and Antigravity, this arrives with your message. In OpenCode, it is part of the system prompt.

## Before the first edit

This hook runs before the agent changes a source file for the first time, and before it hands work to another agent. If it sees no sign that the right skill is loaded, it blocks the step once. The agent then loads the skills it needs and tries again.

- You do not have to approve anything.
- The second try goes through, and so does another edit that runs at the same time. So the hook cannot guarantee that the agent has loaded the right skill.
- After your tool has compacted the conversation, a new context begins, and the hook can block one step again. If Claude Code puts a skill back into the new context in full, the skill still counts as loaded. Antigravity does not tell hooks about a compaction, so there the hook does not block a second time.

Other hooks are stricter. Some [protect your branches](../README.md#what-the-full-install-changes). With [owner dispatch](installation.md#install-the-gates-into-your-own-repository), a project can name paths in which the agent has to record the skills that it has loaded before it edits a file.

## When the agent stops

The agent ends its last message with a line that starts with `proposed-next:`. This line names the next step, says that there is none, or says what blocks it (`blocked:`). When the agent stops, a hook reads the message. This works in Claude Code, Codex, Antigravity and OpenCode 2. OpenCode 1 does not give the message to hooks, so nothing is checked there.

In three cases, the hook asks the agent to check whether it can go on:

| The last message | What the hook asks for |
| --- | --- |
| It names a next step after `proposed-next:` | Take the step now if it is authorized and possible. Otherwise stay within the task and say exactly what prevents it |
| It hands a decision back to you: with `blocked:`, by waiting for approval, or with a closing "Should I proceed?" | Check whether this is a real blocker. If not, decide, and finish the rest of the work |
| It announces what the agent will do next ("Next, I'll…", "接下来我会…"), or makes this wait for a decision that nobody asked for | The same. An announced plan is no reason to stop |

Only these are real blockers:

- Credentials or permissions are missing.
- The agent cannot find a fact with what it can read.
- Its safety rules do not allow the action without you, for example because it cannot be undone, or because it touches production or customer data.
- The step would overturn a direction that you have set.
- There is a tradeoff in the product that only you can settle.

**Reviews are the agent's work too.** The main agent first reviews its own work in depth. Then it starts an independent review by another AI model. A person has to review or sign off only in three cases: when something that affects money, permissions or data is merged or launched, when a change breaks a contract with others, such as a public API, and before a step that destroys something.

If you only asked for the status, the agent may stop.

**Other reminders.** The hook can also ask the agent to

- load the skill `tighten-doc`, if it has changed a document for readers without it
- clean up the worktree of a change that it has just merged (in OpenCode, this reminder comes right after the merge)
- remove its own worktree, if it says that everything is done and all commits of its branch are already in the default branch, also when it merged nothing (only in Orca, once for each session; the window closes three minutes after the last message, unless you write)
- look at the messages that you sent while it was working, if it went on without answering them (only in Claude Code)

**How often this happens.** For each message from you, the agent gets at most one reminder. If there are several reasons, the hook puts them together. There are four exceptions:

- A message that you sent while the agent was working can lead to a reminder of its own, once for each such message.
- In Codex, there is one more reminder if the agent stops again without having done anything, or if a test that you asked for has still not run.
- The reminder about its own worktree comes once for each session, also after another reminder for the same message.
- If a message hands a decision back to you, the hook checks once whether it has the [usual form](../agent-context/session-policy.md), with the progress first. In Codex, this is part of the second reminder, if there is one.

After that, the agent can stop, even if it only describes the blocker in other words. When you send your next message, the count starts again.

If the hook cannot tell which of your messages the agent is working on, or cannot record that it has sent a reminder, it only shows a notice and lets the agent stop.

## Turn off automatic continuation

By default, an agent that names a next step it is authorized to take is asked to take it instead of stopping. If you would rather decide about each step yourself, tell the agent to turn off automatic continuation, in any language (in Chinese: 关闭自动推进下一步). It then changes the setting for you.

You can also do it yourself. Put this at the top of `~/.config/ccl-skills/handoff-style.md`, or of `$XDG_CONFIG_HOME/ccl-skills/handoff-style.md` if `XDG_CONFIG_HOME` is set:

```
---
auto_continue: off
---
```

If the file already starts with a `---` block, add the line inside this block, not in a second one. Any text below the second `---` tells the agent how to write its reports and its questions to you, instead of the default. Leave it empty if you want to keep the default.

The agent still finishes what you asked for, with its fixes, tests and review. Then it stops, and names the next step without starting it.

The setting applies to all your projects, from your next message at the latest. To turn automatic continuation on again, set it to `on` or delete the line.
