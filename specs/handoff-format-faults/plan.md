# Handoff format faults

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Prevent hand-back stops under the default handoff style that keep a report shape (Markdown tables, bold headings) instead of the 【A】–【D】 sections, and prevent the style pointer from resolving to nothing when an agent reads it by heading. |
| Scope | In: `hooks/host-input.py` Stop format check and style pointer (shared by Claude Code, Codex and OpenCode), its tests, the one-line check description in `agent-context/session-policy.md`, `hooks/AGENTS.md`. Out: the style text itself, a user's own `handoff-style.md` (its body replaces the default style and turns this check off), personal instruction files, the SessionStart text, Antigravity. No covered-through watermark applies (single incident, not an iterative program). |
| Depth | Targeted check plus tooling change: one incident transcript read at the compaction point, the hand-back stops, the Stop feedback and the agent's reads after it; the hook source, its tests and the installed snapshots that ran at the time. |
| Result classification | Failure/correction: the user pointed out that a hand-back after context compaction had no 【A】–【D】 sections. Disconfirming observation: the hand-back already carried the sections and the user's complaint was about something else; the transcript shows it did not. |
| Matching analysis | See RCA below. Controllable prevention: name tables and bold headings as format faults in the existing once-per-turn format check, and give the style pointer the bullet's exact line range. |
| Failure mode or success boundary | Weak version: another prose reminder (the reminder fired and was followed, but the read returned nothing). Over-reach: blocking stops that are not hand-backs, users with their own style file, fenced or inline-code tables, bold inside list items, a table the user asked for (allowed to stay; the check is once per turn, so the next stop passes). |
| Lifecycle impact | Iteration feedback and team onboarding (every agent's hand-back format). No product intent, design, implementation, debugging, testing or launch stage change: not-applicable. |
| Evidence plan | Produced artifacts: the incident session's three hand-back messages and its Stop feedback (read from the transcript by a local script, never committed); the agent's read command after the feedback and its output. Then the hook source, tests, and the installed snapshot list with each snapshot's check code. Hypothesis-grade: the agent's own post-hoc explanation in that session, checked line by line below. |
| Completion standard | Red-then-green tests in `hooks/test_proposed_next.py`; `make test`; `check-ccl-skills.sh`; review plus challenge through `scripts/extraction_review_gate.sh`. |

## RCA

Several causes, each marked proven or inferred.

1. Pointer form (proven). The Stop reminder said to read `session-policy.md §Handoff style`. That file has no section headings; the style is a bullet. The agent ran a heading-range extraction (`awk '/^## Handoff style/,/^## [^H]/'`), got empty output, did not notice, and rewrote the hand-back from memory: bold headings again, no sections.
2. Check coverage at the time (proven). The installed snapshot that ran had no section check at all (it landed in the repository shortly before and reached the installed snapshot the next day). The reminder carried no template.
3. Check coverage now (proven by replay). The current check would block all three incident messages for missing 【A】 and 【B】, but a message whose heading line is `**当前进展**` followed by tables passes: bold headings are accepted as section headings and tables are not checked, although the default style forbids both.
4. Compaction (proven, contributing). The compaction summary kept only "wrap-ups use handoff style"; the format details were not in context and the agent did not reload the bullet before writing. Not addressed by a new SessionStart reminder: the Stop check fires on every hand-back regardless of compaction and now carries the template, an exact pointer and the fault names.
5. Preference conflict (inferred). A personal instruction to use tables for lists competes with the default style's "no tables" in a hand-back. The shared fix is the existing precedence: the default style governs hand-backs unless the user writes `handoff-style.md`; the block reason says a table the user asked for in this turn may stay.

The agent's own explanation in the incident session named causes 2 and 4 and missed cause 1; its claim that the Stop check only validates `proposed-next:` was true of the installed snapshot, not of the repository at that time.

## Target-output map

| Owner | Status |
| --- | --- |
| `hooks/host-input.py` format check and style pointer | updated |
| `hooks/test_proposed_next.py` | updated |
| `agent-context/session-policy.md` §Handoff style | updated (check description) |
| `hooks/AGENTS.md` | updated (check description, pointer) |
| `agent-context/stop-recheck.md` | unchanged (rules, not format; the Stop reason that sends the agent to it also carries the exact style pointer) |
| `agent-context/session-start.md` | unchanged (see RCA 4) |
| `skills/product-rd-workflow/references/pre-final-continuation-gate.md` | unchanged (names where the style lives, not the check details) |
| `skills/skill-extraction-workflow` | unchanged (no new workflow lesson; the firing point is the existing Stop check) |

## Sibling and owner check

Single implementation shared by all three hosts through `hooks/host-input.py`; no per-host copy to update.

## Design decisions

- Format faults (tables, whole-line bold headings) join the existing once-per-turn format check. Missing sections keep the existing hand-back test unchanged; faults count only for a stop whose own `proposed-next:` line hands a wait back, because the prose hand-back test can read a table cell or a quoted example as a request.
- The check parses fences, one-line code spans and blockquote markers, not indentation or list structure. An indented example can be named; that costs at most the turn's one reminder. Earlier drafts parsed indentation, lists and table extents and drew a new edge case in every review round, so the parser stays this small.
- A table the user asked for may stay: the note says so, and the next stop passes.
- Pre-existing, not changed here: the prose hand-back test can read a request quoted in a table cell, so a status report without its progress section can draw the missing-section reminder (same on the base branch).
- Declined: multi-line code spans (the section parser treats spans as one-line) and requiring `proposed-next:` to be the last line (a new rule, outside this round).
