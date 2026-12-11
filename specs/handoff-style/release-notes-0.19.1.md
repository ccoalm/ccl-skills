## @ccoalm/ccl-skills 0.19.1

This patch release changes when the Stop hook lets a turn end on Claude Code and Codex. OpenCode's idle event carries no final message, so these checks do not run there.

### Changed

- Handoff style: decision hand-backs and session closes follow a shared style, so each message can be read without scrolling back.
  - A personal style file `ccl-skills/handoff-style.md` under `$XDG_CONFIG_HOME` (or `~/.config`) replaces the default style when it is non-empty and at most 32 KiB.
  - Its frontmatter can set `proposed_next_alias` to a localized label that counts as `proposed-next:`. The English label always counts.
  - Every decision recheck and the continuation reminder name where the style file lives.
- `proposed-next: done — <evidence>` closes the session, and the Stop hook checks it. One recheck fires when the same stop also carries another handoff value, trips the wait, permission or hand-back detectors, names a step still to run, or the Stop input lists a running background task.
- Codex: a stop that answers the continuation or decision reminder without any tool call gets one more reminder in the same user turn, instead of ending the turn.
