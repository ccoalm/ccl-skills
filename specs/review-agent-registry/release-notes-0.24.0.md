## @ccoalm/ccl-skills 0.24.0

This release lets you set who reviews your code without a private copy of the code-review skill, and lets one merge approval last for the session. It also cleans up merged branches by whether they are still used, and fixes defects in the engines that `scripts/install-gates.sh` copies into product repositories.

### Added

- Review agents: an optional `~/.config/ccl-skills/code-review.json` sets the host, the order, and the model and effort of each reviewer, and can define Orca agents of your own. See `skills/code-review/references/review-agents.md`.
- Consent: an agent marked `ask_first` is skipped unless the call passes `--allow NAME`.
- Availability: on the Orca host, an agent that is out of quota, logged out, rate limited or without the requested model is passed over for 5 minutes, then 10, 15, 30 and 60 for each further failure in a row. An answer starts over. `--ignore-cooldown` tries it anyway.
- dsh can review on the Orca host. Its family is that of the model you give it or Orca reports; with neither, its attempt does not count.

### Changed

- Merge approval: the agent registers a whole sentence you said, for one PR/MR, a repository, a target branch or a source branch. It then holds for the session, with no fixed phrase to repeat, until you revoke it or the session has no new message for 7 days. Sending only `stop` or `cancel merge` (or `停`, `取消合并`) revokes every approval. Direct pushes to the default branch, auto-merge, queued merges, `--admin` and merges through the API stay blocked.
- Branch cleanup: after a merge, a branch is kept or removed by whether it is still used, not by its name. Branches named `release/*`, `dev`, `develop` or `trunk` are no longer kept for their name alone. The cleanup scripts still refuse the default branch, the main checkout, locked or dirty worktrees and unmerged branches.
- Commit messages and PR/MR text: agents state the problem and the change in plain words before file and function names, and reread the text before publishing it.

### Fixed

- An Orca reviewer whose turn ends in an error is replaced at once instead of at its deadline, and its tab is closed.
- A local dsh review no longer passes when the session record says a model of another family answered.
- Product gate engines: missed Bash writes, Stop checks in linked worktrees, Skill loads that failed, and contract coverage `--enforce` judging files a commit would not record.

### Upgrade

- npm installations: run `npx @ccoalm/ccl-skills@latest update --yes` (or `--host <host>`), then start a new session or restart the host.
- Claude Code and Codex Git installations: run `make update` from an updated checkout, then restart the host. Check that the installed commit matches the `ccl-skills-v0.24.0` tag.
- OpenCode can follow the same commit with `opencode plugin add 'git+https://github.com/ccoalm/ccl-skills.git#stable'`.
- Codex asks you to approve the changed hooks again after the update. Until you do, the merge gate does not run in Codex.
- Product repositories that use the gate engines: rerun `scripts/install-gates.sh` there to refresh the copies.

### Compatibility

- Without the config file the reviewer order and defaults stay as they are. An unreadable file or an unknown key stops the review and names the problem.
- `--enforce` can now fail a commit it passed before: unstaged, empty, symlinked or intent-to-add contracts no longer count.
- Merge approvals are kept in a file only your user can read, under the system temporary directory. It holds a plain-text copy of what you type in the session and is removed after 7 days without use, the next time any session records something.

### Recovery

- To return to 0.23.0, run `npx @ccoalm/ccl-skills@0.23.0 update --host <host> --yes --allow-downgrade`. Git installs can pin the `ccl-skills-v0.23.0` tag.
- If a publication step fails, follow "Recover partial releases" in `docs/npm-release.md`.
