# Handoff style for decision hand-backs and a checkable `done —` close

## Problem

When an agent hands a decision back to the user, the user often has to scroll back through the session to understand what is being asked. Users who watch several sessions at once need each decision request to stand alone: what was done, which MR/PR it concerns, what is still open, and the options with their costs. The bundle has no shared shape for that message today; each user has to restate it in private instructions, and hosts without those instructions get none.

A second gap: a user who reclaims finished sessions has no machine-checkable signal that a session is finished. `proposed-next: none — status only` means "this turn only reports", not "every task is finished and nothing is still running", and a free-text "all done" line can coexist with a running background task or an open decision.

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Prevent decision hand-backs that cannot be decided without scrolling back, and give a session close the bundle can check against running work. |
| Scope | In: the Stop hand-back recheck and continuation markers (`hooks/host-input.py`, `hooks/host_input_prose.py`), the always-on bootstrap and policy (`agent-context/`), the continuation contract in `product-rd-workflow`, `hooks/AGENTS.md`. Out: new hook entries, a dialog (ask-the-user tool) hook, per-language label tables, routing descriptions. No iterative-program watermark applies. |
| Depth | Generator/tooling change: hook behavior plus contract text; sources are the current hook code and its tests, read this round. |
| Result classification | Failure/correction. Observation: a user who supervises several sessions keeps a private instruction requiring self-contained decision requests and a reclaim line, because hand-backs otherwise lacked progress, MR state, open issues and option costs. Disconfirming observation: hand-backs under the default style still send the user back into the session for context. |
| Matching analysis | Causes (widened): no shared hand-back shape exists, so each user restates one privately (missing mechanical control); the Stop recheck tests whether a hand-back is legitimate but never says what it must contain (missing feedback at the firing point); `none — status only` cannot express a finished session, so a free-text close coexists with running tasks (missing terminal state); question dialogs bypass the Stop hook (detection gap, accepted, see Decisions). Counterfactual: with a shared style at the decision recheck, the observed hand-back would be reformatted once at the stop; with `done — <evidence>` checked against the Stop payload, a close beside a running task is blocked. Control: style text in policy, pointer in bootstrap, style sentence at the decision recheck, `done — <evidence>` conflict check. |
| Failure mode or success boundary | Weak landing: style text only in a document no hook names, so it never fires; or a style block that pushes the recovery capsule out of the injection budget; or `done — <evidence>` accepted while background work still runs. |
| Lifecycle impact | Implementation and launch-acceptance handoffs (decision requests, final reports), iteration feedback (session close), team onboarding (shared default instead of private instructions). Product intent, design/UX, debugging and testing stages are unaffected: the change alters only agent hand-back text. |
| Evidence plan | Current `host-input.py` / `host_input_prose.py` branch logic and tests (read this round); SessionStart rendered byte count in a repository session (measured); `check-size-budget.sh` blocking rule (read); host documentation on ask-the-user dialogs and hook events (read via a documentation lookup: dialogs fire PreToolUse, not Stop). Produced artifacts: not-applicable — no prior session artifact is a source; the source is the hook code itself. |
| Completion standard | New unit cases fail on the base and pass on the change; `make test` passes; rendered SessionStart bytes do not grow beyond the pointer; dual-track review and challenge recorded under `evidence/`. |

## Target-output map

| Owner | Direction | Status | Changed file or reason |
| --- | --- | --- | --- |
| hooks (Stop recheck) | executor | updated | `hooks/host-input.py`, `hooks/host_input_prose.py`, `hooks/test_proposed_next.py` |
| always-on bootstrap/policy | upstream | updated | `agent-context/session-start.md`, `agent-context/session-policy.md` |
| `product-rd-workflow` continuation contract | upstream | updated | `SKILL.md` contract paragraph, `references/pre-final-continuation-gate.md` |
| hooks contract | sibling | updated | `hooks/AGENTS.md` (personal file read) |
| `skill-extraction-workflow` | this workflow | updated | `references/source-register.md` row |
| `testing-strategy`, `code-review` | downstream | unchanged | no layer or review-rule change; they run the new cases |
| `worktree-isolation`, `release-coordination` | sibling | not-applicable | no merge, cleanup or release semantics change |
| `hooks/hooks.json`, `hooks.json`, `agy-bridge.py` | host config | unchanged | no hook entry added or removed |

## Decisions

- The default style is the four-section hand-back below, written in the agent's own reply language. A user replaces it with their own file; there is no built-in per-language table.
- `proposed-next:`, `blocked:` and `none` stay ASCII protocol keywords; the text after them follows the reply language. A user may configure one localized alias for the `proposed-next:` label; the ASCII label always stays valid.
- The style is advisory at the Stop recheck: it is appended to the existing decision recheck, never a separate block, so it cannot take the one bounded recheck from the hand-back test.
- A question dialog (a host's ask-the-user tool) carries one decision item; background-heavy decisions are asked in the message text. No hook checks dialogs.
- `proposed-next: done — <evidence>` is the terminal close: every task finished, no decision pending, no background task running. The round first used `done — <evidence>`; the stop-contract round landed `done — <evidence>` as a status label on `main` meanwhile, and two near-synonymous closing markers would confuse agents and users, so this round adopts that marker and holds it to the close checks.

## Changes

- `agent-context/session-policy.md` gains a **Handoff style** item holding the default style, the dialog rule, the `done — <evidence>` close, the keyword rule and the user override (`${XDG_CONFIG_HOME:-~/.config}/ccl-skills/handoff-style.md`, optional frontmatter key `proposed_next_alias`).
- `agent-context/session-start.md` names `done — <evidence>` and points to `session-policy §Handoff style`. The Handoffs paragraph is rewritten at zero net bytes: the file may not grow, and the rendered injection is already within 150 bytes of the 9600-byte direct-context budget in a repository session (measured 9454 bytes with the recovery capsule). The pointer reuses the policy path the bootstrap already expands, so no second absolute path is rendered. The `pre-final-continuation-gate.md` pointer moves into the policy item.
- `hooks/host_input_prose.py`: `declares_close` (the value starts with `done —`) only.
- `hooks/host-input.py`:
  - `handoff_style_config()` reads the user file on each use (the alias in `main()`, the path in each style sentence): a bounded (32 KiB) UTF-8 read of a regular file; frontmatter alias validated to 1–24 characters starting with a letter, holding only letters (with combining marks), digits, spaces, dots or hyphens. Any failure means the default style and no alias; it never blocks or prints.
  - `main()` rewrites `<alias>:`/`<alias>：` to `proposed-next:` in the current final message only (`localize_label`, line by line as `str.splitlines` splits it), so earlier transcript messages keep the ASCII label and a new alias never reclassifies history. The alias line is parsed with string operations (linear time).
  - Every decision recheck names where the style lives (the user file, or the installed `session-policy.md §Handoff style`), right after its opening sentence. The detectors miss many hand-backs: a real Codex stop that named a next step and then asked "要我现在处理吗？" reached the recheck as an announced step, and an earlier version that limited the sentence to detected asks, hand-backs and waits left it out there. An announced-step stop only gets a sentence it can skip. The recheck runs to about 9 KB, so the sentence goes near its start rather than at its end.
  - A stop declaring `done — <evidence>` is checked after the other rechecks (`with_close_conflicts`): its conflicts join whichever reminder fires (repair, continuation, decision, delivery), so a close never replaces one, and alone it blocks once under the existing per-turn claim. Conflicts: another or repeated handoff value; the existing wait, permission and hand-back detectors; `names_step`; a running background task in the Stop payload. Otherwise it is quiet. A joined wait names the style once even when the reminder it joins (repair) carries none.
  - The delivery handoff reminder names `done — <evidence>` beside `none — status only`.
  - The delivery continuation reminder (a declared action) also names the style, framed as "if you hand a decision back after this recheck": the hand-back it may produce next is past the turn's one reminder. A real-host run showed the gap: a Chinese stop that wrote its hand-back as a `proposed-next:` action got the continuation reminder, then ended on `blocked:` without the style.
- `skills/product-rd-workflow/SKILL.md` and `references/pre-final-continuation-gate.md` name the third marker in the continuation-proposal contract.
- `hooks/AGENTS.md` documents the personal-file read and its degradation.

## Compatibility and risk

- No hook entry is added or removed, so `hooks/hooks.json`, `hooks.json` and `agy-bridge.py` `DISPATCH` are unchanged. Hosts without `background_tasks` in the Stop payload (Codex, OpenCode) skip only that conflict.
- Existing markers keep their meaning. `none — <text>` was already non-actionable, so `done — <evidence>` needs no change to `declares_action`.
- The user file is the user's own instruction text, read with the same trust as their host instruction files; the hook only reports its path, never its content, so no file text enters a hook message.
- The close check adds no prose heuristics. An earlier draft read the whole report for questions, waits, running work and failing checks (with Markdown, negation, hypothetical and URL handling); four external review passes kept finding misses and false conflicts in those readers, so per the review-loop rule the design stepped back to structural signals and the detectors `main` already maintains. Residual: an open question or a failing check that those detectors miss passes beside `done —`; the policy tells agents to write those as `blocked:` or a next action instead. A false conflict still costs one extra model pass per user turn, the same bound as every other recheck.
- Security inputs: the config path comes from the environment of the user's own process; the alias is regex-escaped and length-bounded. No identity, billing, quota or tenant data is involved.

## Test layers

| Layer | Decision | Command |
| --- | --- | --- |
| unit | add | `python3 -m unittest hooks.test_proposed_next` (alias, style sentence on every decision recheck, including a named step followed by a question, `done — <evidence>` conflicts and quiet path, config failure modes) |
| integration/contract | run | `bash hooks/test_session_start.sh` (bootstrap still renders; size unchanged); `make test` |
| E2E/host smoke | run | rendered SessionStart byte count before/after in a repository session; real Claude Code, Codex and Antigravity runs of five scenarios (Chinese and English hand-back, custom style with alias, contradicted and clean `done — <evidence>`) with only the candidate plugin loaded |
| manual/exploratory | not applicable | no visible UI; Stop output is covered by unit cases |

## Validation

See `evidence/validation.md`.
