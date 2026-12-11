## @ccoalm/ccl-skills 0.20.0

This minor release changes when the Stop hook lets a turn end and shortens what it shows. Both changes apply to Claude Code, Codex, OpenCode and Antigravity.

### Changed

- Stop reminders are short. The continuation reminder and the decision recheck used to put about 9,000 characters of rules into their Stop reason, which hosts show to the user verbatim. Each now names the sections of `agent-context/stop-recheck.md` the agent reads before stopping again (about 700 to 940 characters). The shared rules are stated once in that file; their meaning is unchanged.
- A choice handed back without a `proposed-next:` label after any tool call other than a skill load now gets the decision recheck, which names the handoff style. Plain and fact questions, optional offers and labelled stops keep their previous behavior.
- Codex re-stop check: a stop whose only tool calls since the reminder read the rules file or handoff style the reminder named still draws the re-stop check. Reading the named guidance does not count as the work the reminder asked for.

### Install

- Every host install ships `agent-context/stop-recheck.md`. An OpenCode install with a project override whose `host-input.py` references the rules file refuses to install without it.
