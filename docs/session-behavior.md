# What the full install does in a session

These behaviors come from the hooks. A single skill added with `npx skills` has none of them.

## When you send a task

Task entry delivers the routing instruction before the agent investigates or analyzes the task: through `UserPromptSubmit` in Claude Code and Codex, and the system transform in OpenCode. It directs the agent to load the selected skill, keeps narrow tasks with their owners, and permits reuse of skills already loaded in the current context. For implementation and repair, it also calls for continued investigation, safe fixes and retesting when verification is missing or unsuccessful; a report alone is not completion. This delivers guidance; it does not prove the agent followed it.

## Before the first edit

Skill loading also has a bounded recovery checkpoint: the first precise source edit, or a dispatch without current owner-load evidence, is returned to the agent once so it can load the applicable skills and retry. Compaction starts a new context window; a skill that Claude Code puts back in full afterwards still counts as loaded. This does not ask you to approve reading skills, and a retry or parallel sibling can proceed without proof of correct owner selection. Project-configured owner-dispatch and safety checks remain separate.

## When the agent stops

On Claude Code, Codex, and Antigravity, a non-status `proposed-next:` declaration at Stop triggers one continuation recheck: execute it if it is already authorized and runnable, or preserve the current scope and explain the concrete blocker. A stop that hands a decision back to you (`blocked:`, waiting for approval, or a closing "should I proceed?") gets one recheck against the real blockers — missing credentials or authority, facts unavailable locally, actions the safety rules gate, overturning your established direction, an unsettled product tradeoff — so the agent decides routine choices itself and finishes remaining work. A final message that announces the agent's own next steps ("Next, I'll…", "接下来我会…") or parks one on a decision nobody asked for gets the same recheck, so announcing a plan is not a stopping point. Development review is the main agent's deep self-review followed by an external independent review it runs itself; human review or sign-off is reserved for merging or launching money, permission or data paths, breaking external contracts, and destructive steps. Status-only handoffs and the host's retry guard remain respected. This reminder cannot establish authorization or guarantee that the agent continues.

The delivery and document reminders share one atomic attempt per user turn. Repeated stops in that turn are quiet even if the host retry flag resets or the blocker is reworded. A new user turn can receive a fresh reminder. If turn metadata or safe attempt state is unavailable, the hook shows nonblocking information and allows stopping.

## Turn off automatic continuation

By default an agent that names an authorized next step is asked to carry it
out instead of stopping. If you prefer to decide each step yourself, tell the
agent `关闭自动推进下一步` (turn off automatic continuation), or put this at the
top of `~/.config/ccl-skills/handoff-style.md` (under `$XDG_CONFIG_HOME` when
it is set):

```
---
auto_continue: off
---
```

The agent still finishes what you asked for, with its fixes, tests and review.
It then stops and names the next step without starting it. The setting covers
all your projects and applies from your next message at the latest. Set it to `on`, or
delete the line, to go back. If the file already starts with a `---` block, add
the `auto_continue` line inside that block instead of adding a second one. Text below the second `---` replaces the default
hand-back format, so leave it empty to keep that format.
