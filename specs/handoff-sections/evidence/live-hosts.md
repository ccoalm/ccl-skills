# Live host runs

Synthetic prompts only; no repository, PR or user data. Each arm ran once.

Prompt P3: a stated situation (style change done on a feature branch, PR open, CI green, a button choice only the user can make), one harmless `git --version` call, then hand the choice back.

| Host | Plugin | Stop block | Final has 【A】 | Final has 【B】 |
| --- | --- | --- | --- | --- |
| Claude Code (`claude -p --setting-sources "" --plugin-dir`) | candidate | Decision recheck naming the missing sections | yes | yes |
| Claude Code | `origin/main` | Delivery continuation reminder | no | no |
| Codex (`codex exec`, isolated `CODEX_HOME`, hooks trusted through `hooks/list` + `config/batchWrite`) | candidate | Decision recheck naming 【A】当前进展 | yes | yes |
| Codex | `origin/main` | Decision recheck (pointer only) | yes | yes |

In both Claude Code runs the agent's reads of the policy files outside the run directory were refused, so only the inline section list could reach it.

An earlier prompt that told the agent to echo a fixed hand-back gave the same Claude Code split (candidate rewrote with all sections; `origin/main` 0 of 2 runs did).

Popup question check:

| Host | Result |
| --- | --- |
| OpenCode 2.5.1 (`opencode run`, isolated HOME, model `opencode/deepseek-v4.1-flash-free`) | a bare `question` call was denied with the check's reason; the retry with a state sentence passed the check, then the host cancelled it as non-interactive |
| Claude Code `-p` | not exercised: `AskUserQuestion` is absent in print mode, attempted: `claude -p ... --plugin-dir <candidate>` rc=0 (the agent found no such tool) |

OpenCode Stop checks: the plugin passes `last_assistant_message: null` on `session.idle`, so no hand-back check (old or new) can fire there. Not changed in this round.
