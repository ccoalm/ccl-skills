## @ccoalm/ccl-skills 0.24.1

This patch release stops a code review from leaving Python bytecode in an npm installation. Those files made the next `ccl-skills update` stop with `owned-drift`.

### Fixed

- Running `review_diff.py` or `verify_native_skill_binding.py` from an installed skill tree no longer writes `__pycache__` next to the scripts. Before, the next update named those cache files as drift and stopped until they were deleted by hand.
- The installer still refuses any file it did not install, so a cache someone else puts there is still reported.

### Upgrade

- If an update already stops with `owned-drift` and names `.pyc` files, delete the `__pycache__` directories it names once, then update. This release does not remove caches left by earlier versions.
- npm installations: run `npx @ccoalm/ccl-skills@latest update --yes`, or `npx @ccoalm/ccl-skills@latest update --host <host> --yes` for one host. Start a new session or restart the host.
- Installations made from a Git checkout, OpenCode included: run `make update` from an updated checkout, then restart the host. Check that the installed commit matches the `ccl-skills-v0.24.1` tag.
- OpenCode plugins added directly with `opencode plugin add`: run `opencode plugin update 'git+https://github.com/ccoalm/ccl-skills.git#stable'`, then restart OpenCode.

### Compatibility

- No configuration, command-line option, output or exit code changes.
- Starting either script as `python3 -m review_diff` from inside its own directory still caches the entry file, because Python writes it before the script runs. Nothing in this repository starts the scripts that way.

### Recovery

- npm installations: run `npx @ccoalm/ccl-skills@0.24.0 update --host <host> --yes --allow-downgrade` for each host. Turn off automatic updates first with `npx @ccoalm/ccl-skills@latest auto-update disable --host <host>` if you enabled them, or the next run installs the latest version again.
- Git installations follow the `stable` branch, so `make update` from the 0.24.0 tag still installs the current release. Wait for a fixed release there.
- If a publication step fails, follow "Recover partial releases" in `docs/npm-release.md`.
