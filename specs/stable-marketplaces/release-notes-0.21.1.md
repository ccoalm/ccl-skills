## @ccoalm/ccl-skills 0.21.1

This patch release activates the shared `stable` channel for Claude Code and Codex. Skills, hooks and the npm CLI are unchanged from 0.21.0.

### Changed

- The Claude Code and Codex marketplace catalogues install the plugin from the `stable` branch. `stable` advances only when a verified release tag is published.

### Upgrade

- Claude Code and Codex Git installations: run `make update` from an updated checkout, then restart the host. Check that the installed commit matches the `ccl-skills-v0.21.1` tag. Explicit pins keep their chosen ref.
- OpenCode can follow the same commit with `opencode plugin add 'git+https://github.com/ccoalm/ccl-skills.git#stable'`.
- npm installations: run `npx @ccoalm/ccl-skills@latest update --host <host> --yes`. No asset changes are expected.

### Recovery

- To return to 0.21.0, run `npx @ccoalm/ccl-skills@0.21.0 update --host <host> --yes --allow-downgrade`. Git installs can pin the `ccl-skills-v0.21.0` tag.
- If a publication step fails, follow "Recover partial releases" in `docs/npm-release.md`.
