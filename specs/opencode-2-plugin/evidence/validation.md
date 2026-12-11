# OpenCode 2 plugin entry point: validation

Candidate: branch `ccoalm/opencode-2-plugin` on `86e3ab8a`: `b6088221`
(port), `a8b6b325` (implementation review fixes), `ecdeddf4` (challenge
fixes), `28792eb5` (delta review fixes), then the evidence commit, which
also updates the fake OpenCode in `scripts/test_install_status.py`. Commands
ran with `umask 022`. Hosts on `PATH`: OpenCode 2.4.4 (external), Claude
Code 2.1.322 (external), Codex CLI 0.175.0 (external), agy 1.5.27
(external).

## Diagnosis

- OpenCode 2.4.4 (external) `debug agents --standalone --print-logs` with
  the baseline `packages/opencode-plugin/ccl-skills.ts` in an isolated
  plugins directory: `failed to load plugin ... Plugin must export a default
  definition with an id and an effect or setup function`.
- OpenCode 2.4.4 (external) `debug config --standalone --print-logs`, same
  file: `loading plugin`, then exit with no load result; stdout is the
  config-source array.

## RED before each change

- `node --test test/opencode-v2-plugin.test.mjs` on the baseline plugin: 8
  of 8 failed (`Cannot read properties of undefined (reading 'setup')`).
  Each later round added or changed cases and ran them red first: 6 failed
  for the review fixes, 5 for the challenge fixes, 5 for the delta fixes.
- `node --test test/host-smoke.test.mjs` with the baseline
  `scripts/host-smoke.sh` and the 2.4.4 stub: 1 failed,
  `host-smoke failed at stage=opencode-plugin-load-v1 exit=1`.
- `bash scripts/test_install_opencode_skill_migration.sh` with the baseline
  `scripts/install-opencode.sh`: rc=1.
- The version cases in `test/host-adapters.test.mjs` with the check
  neutralized in the built adapter: 1 failed.

## Killing mutations

Applied to the built copy of the plugin under `dist/` (or the built
adapter), restored and compared with the source after each walk. Each turned
its named case red.

- Port: child-session grant, metadata grant, untrusted prompt not revoking,
  shell `workdir`, home expansion, patch header trimming, fail-closed
  unreadable target, session directory, background shell `final`, advisory
  delivery, input write-back, idle synthetic admission, unseen-session event
  scope, setup marker, skill directory provenance, the version check.
- Review fixes: `subpath`, `path`-only edits, patch path characters, 2.x-only
  home expansion, 1.x literal `~`, tool alias, automation shell action,
  automation subagent prompt, signal interruption, x.4.0 prerelease,
  whole-output version match. The first whole-output case did not kill the
  anchor mutation and was replaced.
- Challenge fixes: automation-run merge, automation-run relative path, `~//`
  join, scheduled landing match, `workdir` removed from hook input; an
  untrusted prompt suspending a target-goal grant (a G case was added after
  this mutation first survived).
- Delta fixes: grant from a trusted prompt's text at submission, revocation
  on cancel, per-command landing match, scheduled command size limit, `cwd`
  and `Cwd` removed from hook input, patch move in an automation run.

## Local lanes

- `npm --prefix packages/ccl-skills-npm test` on `28792eb5`: rc=0, 471
  passed, 3 skipped, 0 failed.
- `npm --prefix packages/ccl-skills-npm run test:pack` on `28792eb5`: rc=0.
- `make test-repo-gates` on `28792eb5`: rc=2.
  `scripts/test_install_status.py` failed 3 cases: its fake OpenCode printed
  no version, which the new check in `scripts/install-opencode.sh` refuses.
  The fake now answers `--version`; `python3 scripts/test_install_status.py`
  then passed 32 tests.
- `make test-repo-gates` on the final commit, from this branch's worktree:
  rc=0. An earlier run from a detached verification worktree stopped at
  `shared_git_surface_gate_error: candidate branch name is unavailable`, and
  one run in this worktree failed `eval.test_skill_effectiveness_bridge` on
  a file mode (`0600`, from a checkout under umask 0077, where a fresh clone
  has `0644`); after `chmod -R go+rX` on the worktree that suite passed 24
  tests and the lane passed.
- `make -k test` on `a8b6b325` in a detached verification worktree: rc=2,
  only from the same `shared_git_surface_gate` stop in the repository-gates
  lane; the fast regression, code-review and abort-leak lanes passed (138
  suites with status 0, none nonzero).

## Live

- OpenCode 2.4.4 (external), package built from `packages/ccl-skills-npm`
  and installed with its CLI's `install --host opencode` into an isolated
  home: doctor healthy; `debug agents --standalone` wrote the setup marker,
  no `failed to load plugin`.
- OpenCode 2.4.4 (external) `run` turn in a repository marked
  `.worktree-only`: `write` refused by the worktree guard, `git merge
  --no-edit feature` refused by merge authorization; the repository was
  unchanged. A second turn confirmed the system prompt carries
  `ccl-skills-routing` and `<ccl-task-entry>`.
- OpenCode 1.19.6 (external), same installed files in a separate home:
  `write` refused by the worktree guard, no `failed to load plugin`.
- OpenCode 1.18.15 (external) and 1.19.6 (external) initialized a probe
  plugin with the same export shape exactly once; 2.4.4 called its `setup`.
- Probe plugins (not committed) on 2.4.4 confirmed: the `prompt` hook with
  `session.get`, shell `workdir`, `experimental.idle` with
  `session.synthetic` continuing the execution, and `event.subscribe` with
  `types` delivering the named type with teardown completing.

## Host smoke

`TGZ_PATH=<0.19.1 tarball> npm --prefix packages/ccl-skills-npm run
smoke:host`, traced with `bash -x` to list stages, on `28792eb5`: rc=0,
`four-host-smoke-passed`. Stages: bootstrap, actual-artifact, the
synthetic 1.0.0 and 2.0.0 builds, install-v1, update-v2, doctor-v2,
uninstall-v2, verify-public-absence, claude-install-v1, claude-update-v2,
claude-uninstall-v2, opencode-install-v1, opencode-plugin-load-v1 (2.x
branch: setup marker present, no load failure), opencode-update-v2,
opencode-uninstall-v2, antigravity-install-v1, antigravity-update-v2,
antigravity-uninstall-v2. The same smoke passed on `b6088221` and
`ecdeddf4`.

## External review

| Round | Reviewer | Base | Result |
| --- | --- | --- | --- |
| plan | Codex (gpt-6.2-sol) | `origin/main` | 6 P1, 8 P2; dispositions in `plan.md` |
| review | Codex (gpt-6.2-sol) | `origin/main` at `b6088221` | 6 P1, 7 P2, 2 P3; dispositions in `plan.md` |
| challenge | Codex (gpt-6.2-sol) | `origin/main` at `a8b6b325` | 5 P1, 2 P2; dispositions in `plan.md` |
| delta | Codex (gpt-6.2-sol) | `a8b6b325` at `ecdeddf4` | 2 P1, 4 P2, 1 P3; dispositions in `plan.md` |

The delta was the last external review. `28792eb5` and the evidence commit
were not reviewed externally; their changes are covered by the failing-first
tests and mutations above.
