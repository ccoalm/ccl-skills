## @ccoalm/ccl-skills 0.26.1

This patch release tells the agent what to rerun after a whole test lane finishes, instead of letting it repeat the lane, and lets code review under Orca use OpenCode without naming a model. A hook now also runs after shell commands, so restart every host after the update.

### Changed

- After a whole test lane finishes, passed or failed, its result carries a short note on what to rerun next. Examples of such lanes are `make check`, `npm run verify` or `pytest` with no tests selected. The note never blocks and keeps no state. Runs that selected tests, were interrupted or only listed tests get no note. The check before a run is unchanged.
- The testing guidance now says when to run a lane the repository requires locally: at the moment its contract names, once on the candidate about to land. After a fix, run only the checks that fix touched. After one unrelated case fails, rerun that case. A contract that asks for the lane on every change, or for a passing run of the whole lane, still applies.

### Fixed

- Code review with `--host orca` and no OpenCode model requested no longer always passes OpenCode over. It now asks Orca for the model of your `ccl-review` agent, or the top-level model of your OpenCode config when there is no such agent.
  - This applies only when Orca runs its agents on this machine with the same OpenCode provider settings, and the model belongs to a known family. Otherwise OpenCode is passed over as before, with the hint to add `--model opencode=<model-id>`.

### Upgrade

- npm installations: run `npx @ccoalm/ccl-skills@latest update --yes`, or `npx @ccoalm/ccl-skills@latest update --host <host> --yes` for one host. Start a new session or restart the host.
- Installations made from a Git checkout, OpenCode included: run `make update` from an updated checkout, then restart the host. Check that the installed commit matches the `ccl-skills-v0.26.1` tag.
- OpenCode plugins added directly with `opencode plugin add`: run `opencode plugin update 'git+https://github.com/ccoalm/ccl-skills.git#stable'`, then restart OpenCode.
- If the host asks you to review changed hooks, the new entries run `guard-broad-local-test.sh` after a shell command.

### Compatibility

- No configuration, command-line option or exit code changes.

### Recovery

- npm installations: run `npx @ccoalm/ccl-skills@0.26.0 update --host <host> --yes --allow-downgrade` for each host. Turn off automatic updates first with `npx @ccoalm/ccl-skills@latest auto-update disable --host <host>` if you enabled them, or the next run installs the latest version again.
- Git installations follow the `stable` branch, so `make update` from the 0.26.0 tag still installs the current release. Wait for a fixed release there.
- If a publication step fails, follow "Recover partial releases" in `docs/npm-release.md`.
