# Handoff sections check

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Prevent hand-back stops (a decision, confirmation or wait handed to the user) that omit the default handoff-style progress section, or mention an MR/PR without its summary section, so the user does not have to scroll back to learn progress and MR/PR state. Prevent popup questions that carry no current-state background. |
| Scope | In: `hooks/host-input.py` Stop checks (shared by Claude Code and Codex through `hooks/hooks.json`, and OpenCode through `packages/opencode-plugin/ccl-skills.ts`); a PreToolUse check on the popup question tools that exist (Claude Code `AskUserQuestion`, OpenCode `question`); `agent-context/session-policy.md` §Handoff style pointer; tests. Out: the style text itself, a user's own `handoff-style.md` (its body replaces the default style, so no default-section check runs), Codex popup questions (no always-on question tool), Antigravity. No covered-through watermark applies (not an iterative-program source). |
| Depth | Generator/tooling change: deterministic Stop and PreToolUse checks, because the prose rule alone did not fire. |
| Result classification | Failure/correction: user-reported that hand-backs do not show progress and MR summary. Observation: after the 0.20.0 upgrade, of 15 `blocked:` stops in other sessions 3 had a progress section and 1 an MR/PR summary section; 4 `done` stops had none. |
| Matching analysis | Causes: (1) the reminder only points at a file section the agent often does not read; (2) no check fails a hand-back that lacks the sections; (3) after the turn's one recheck is spent on a continuation reminder, a later hand-back gets no reminder at all. Controllable prevention: name the missing sections and inline the template in the block reason; one extra block per user turn for a hand-back that still lacks them; popup questions must carry a background sentence. |
| Failure mode or success boundary | Weak version: prose reminder only (already observed failing). Over-reach: blocking every stop, blocking users with their own style file, repeated blocks inside one turn, false MR detection on ordinary `!` text. |
| Lifecycle impact | Iteration feedback and team onboarding (every agent's hand-back format); no product, design or launch stage change. |
| Evidence plan | Produced artifacts: the 0.20.0 transcript scan (scratch `scan6.py` output, 74 handoff stops counted). Hook source and its tests in this repo. Host wiring (`hooks/hooks.json`, OpenCode plugin). Hypothesis-grade: none deferred. |
| Completion standard | Red-then-green unit tests in `hooks/test_proposed_next.py` (missing progress, MR mention without summary, custom style exempt, once per turn) and the popup check; repo-required test targets; live runs on Claude Code, Codex and OpenCode with a synthetic hand-back showing the block reason; independent review plus challenge. |

## Target-output map

| Owner | Status |
| --- | --- |
| `hooks/host-input.py` Stop checks | updated |
| popup question PreToolUse check (Claude Code, OpenCode) | updated |
| `agent-context/session-policy.md` §Handoff style | updated (one line: the check exists) |
| `agent-context/stop-recheck.md` | unchanged (rules, not format) |
| `skills/product-rd-workflow/references/pre-final-continuation-gate.md` | unchanged |
| Codex popup questions | not-applicable (no always-on question tool) |
