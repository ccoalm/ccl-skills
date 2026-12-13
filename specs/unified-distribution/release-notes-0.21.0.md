## @ccoalm/ccl-skills 0.21.0

This minor release changes when the Stop hook lets a turn end. It is also the first release published by the unified tag workflow.

### Distribution

- One protected `ccl-skills-vX.Y.Z` tag publishes the npm tarball, the GitHub Release, both plugin archives, an Antigravity `marketplace.json` catalogue and a digest manifest. Interrupted uploads recover with the same verified bytes. A daily read-only audit checks tags, pages, assets and the Google partner listing.
- A shared Git channel is prepared for Claude Code, Codex and the native OpenCode Git plugin. It stays inactive until `stable` is initialized at a verified release and protected. Activation steps are in `docs/npm-release.md`.
- `make update BRANCH=main` tests a trusted branch in an existing Git installation. Pins and npm ownership are preserved.
- The npm package now includes a dsh format 1 index and a read-only Skills provider.
- The opt-in macOS daily update job also covers npm-managed Antigravity and dsh installations. Git installs, custom dsh profiles and edited files are left alone.

### Changed

- Stop: a request to run tests is checked against the latest recorded results and later edits. Explicit stops, real approvals and bounded retries still end the turn.
- Worktree cleanup after merge first confirms that the host, later hooks and other processes no longer use the worktree. If usage is unclear, the directory and branch are kept.
- Delivery reports link key acceptance claims to tests or other evidence. They name defaults that affect the result and separate unrun, failed and unknown checks.
- Manual handoffs define when the sender stops writing and what the receiver verifies before continuing.
- Security review status no longer blocks pushing a feature branch or opening a PR. It still gates the actions it names.
- Merge grants accept 1 to 10 target numbers, for example `合并 101 102` or `merge #101 #102`.
- Review: changes that touch only tests need a clean adversarial review result and a passing test run before they can skip a full review. Reviews can bind to a read-only snapshot of a committed candidate.

### Added

- Long checklist handoff for Claude Code print mode and for single-file Codex coding tasks in Orca terminals, with verified recovery progress. The default threshold is 35% of the context window, with up to 16 automatic handoffs.
- OpenCode idle handoffs read the current terminal reply. Advisory hints cover masked test and lint failures, failure guidance and nearby package metadata. Doctor shows Codex hook recovery steps.

### Upgrade and compatibility

- npm installs: run `npx @ccoalm/ccl-skills@latest update --host <claude|codex|opencode|dsh|antigravity> --yes`, then restart the host. Use `install` only on a host without an existing installation.
- Git installs: `make update` from an updated checkout. Until `stable` is activated, Git marketplace registrations keep following the default branch.
- If you copied a launchd runner earlier, register it again with the updated CLI. Enable only one scheduler per profile.
- Antigravity: the release catalogue can be validated with `agy`. A Google partner listing needs a separate submission and review.

### Recovery

- To return to the previous version, run `npx @ccoalm/ccl-skills@0.20.1 update --host <host> --yes --allow-downgrade`. Git installs can pin an earlier tag.
- If a publication step fails, follow "Recover partial releases" in `docs/npm-release.md`. A faulty version is replaced by a patch release, as described under "Bad release".
