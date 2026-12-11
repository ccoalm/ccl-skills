## @ccoalm/ccl-skills 0.19.1

This release changes when the Stop hook lets a turn end on Claude Code and Codex. The repository's release rule (`docs/npm-release.md`) gives such a change the next minor version; this one ships as a patch at the maintainer's explicit request. OpenCode's idle event carries no final message, so these checks do not run there.

### Changed

- Handoff style: when an agent hands a decision back or closes the session, it follows a shared style so the message can be read on its own. A personal style file `ccl-skills/handoff-style.md` under `$XDG_CONFIG_HOME` (or `~/.config`) replaces the default when present, non-empty and at most 32 KiB; its frontmatter may set `proposed_next_alias` to a localized label that counts as `proposed-next:`. Every decision recheck and the continuation reminder name where the style lives.
- `proposed-next: done — <evidence>` closes the session and is checked: one recheck fires when the same stop also carries another handoff value, trips the wait, permission or hand-back detectors, names a step still to run, or the Stop input lists a running background task.
- Codex: a stop that answers the continuation or decision reminder with no tool call and the same unfinished state gets one more reminder in the same user turn, instead of ending the turn.
