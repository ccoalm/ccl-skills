## @ccoalm/ccl-skills 0.22.0

This minor release changes when the Stop hook lets a hand-back end, so every host gets a new verdict for some stops. It also improves npm publish confirmation and session handoff delegation.

### Changed

- Handoff format check: under the default handoff style, a stop whose own `proposed-next:` line hands a wait back to the user is held once per user turn when it uses Markdown tables or whole-line bold headings outside fences and code spans. A table the user asked for may stay; the next stop passes. Missing-section reminders keep the earlier hand-back test. A user `handoff-style.md` turns the default-style checks off, as before.
- Handoff style pointer: reminders now name the `- **Handoff style` bullet of `agent-context/session-policy.md` and, when the installed file is readable, its exact line range. The file has no headings, so the earlier `§Handoff style` pointer could not be read by heading range.
- `multi-agent-delegation`: a slice handed to its own new session carries this session's task authority (review, push, MR/PR, CI) instead of leaf-worker limits; coordinator dispatch keeps the leaf rules.
- Release workflow: after `npm publish`, the publish job polls the registry every 30 seconds for up to 25 minutes until the exact version has the verified integrity and `latest` points to it, retrying only network failures, rate limits and registry server errors.

### Upgrade

- npm installations: run `npx @ccoalm/ccl-skills@latest update --yes` (or `--host <host>`), then start a new session or restart the host.
- Claude Code and Codex Git installations: run `make update` from an updated checkout, then restart the host. Check that the installed commit matches the `ccl-skills-v0.22.0` tag. Codex asks you to review the plugin hooks again.
- OpenCode can follow the same commit with `opencode plugin add 'git+https://github.com/ccoalm/ccl-skills.git#stable'`.

### Compatibility

- No configuration changes. Users with their own `~/.config/ccl-skills/handoff-style.md` see no new format checks.
- Agents that hand a wait back with a table or bold headings may be asked once per turn to rewrite the message.

### Recovery

- To return to 0.21.1, run `npx @ccoalm/ccl-skills@0.21.1 update --host <host> --yes --allow-downgrade`. Git installs can pin the `ccl-skills-v0.21.1` tag.
- If a publication step fails, follow "Recover partial releases" in `docs/npm-release.md`.
