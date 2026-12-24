# 011: One npm package for all three hosts, `@ccoalm/ccl-skills`

This plan covers a single npm package that installs the skills into Claude Code, Codex and OpenCode without a checkout of the repository.

**State on 2026-08-15:** phases P1 to P5 are complete as a local candidate. P6, the first publish, is `blocked`. The GitHub release settings, the commit and the local merge into `dev` had been authorized; a push, a pull request, a tag and `npm publish` had not, and none of them had been done. Also, npm lets you configure Trusted Publishing for a package only after the package exists. The package has been published regularly since then. For how releases work, see [the release guide](../../docs/npm-release.md).

**Classification:** mainly `runtime/code`, plus CI automation for publishing; risk tags `release-ops`, `external-integration` and `security-review`. The correction for OpenCode hooks was classified again, because it changes which hooks OpenCode runs: `shared-gate`, `external-integration` and `security-review`.

## Decisions

| Topic | Decision |
| --- | --- |
| Channels | npm and the plugin marketplace exist side by side. The repository became public on 2026-08-12, so the marketplace works. npm adds a pinned snapshot that does not need access to GitHub |
| Shape | One package, `@ccoalm/ccl-skills`, with an adapter for each of the three hosts |
| Content | Self-contained for all three hosts: the tarball carries every tracked file the hosts need |
| Registry | Public npmjs, under the account `ccoalm`. The user scope comes with the account, so no organization is needed |
| Code hosting | Stays on GitHub; no move to GitLab |
| First version | `0.1.0`. The two older packages stood at 0.1.6 and 0.1.4 but were never published, so there is no version history to continue |
| License | Apache License 2.0; the user explicitly allowed reuse. The repository root and the package both carry the full `LICENSE`, word for word the same. `package.json` declares `Apache-2.0`, and the pack test checks the declaration and compares the license text. No material was found that needs a `NOTICE` file; the release guide asks for that check before every publish |

**Out of scope:** the text of the skills and the behavior of the hooks; the marketplace path in `install.sh` and `make install`, which stays; and the GitLab CI fragment in `install-gates.sh`, which is for product repositories. The work on OpenCode hooks described below changed which hooks OpenCode runs, but not what a hook decides.

The branch also carried a separate change to a rule in `skills/tighten-doc/SKILL.md`. It was classified and reviewed on its own, as a change to a shared skill.

## Where things stood

| Fact | Evidence |
| --- | --- |
| The Codex package was already self-contained | `packages/codex-npm/scripts/build-assets.mjs:9` listed `.codex-plugin`, `agent-context/session-start.md`, `skills`, `hooks`, `scripts/owner-dispatch` and `.worktree-only`; line 27 wrote a local marketplace |
| The OpenCode package was not | Its `build-assets.mjs` copied only the bootstrap file, the plugin `.ts`, `opencode.json` and the command templates. `src/install.ts:79-94` required a local checkout and validated its structure |
| Claude had no npm package | Only `.claude-plugin/marketplace.json`, with a Git source |
| Claude accepts a local marketplace | `claude plugin marketplace add --help` says "from a URL, path, or GitHub repo" |
| Neither old package had been published | `npm view` returned 404 and `npm access list packages` was empty |
| CI could not publish | `.github/workflows/ci.yml` had only `repository-gates` and `npm-packages` (build and test), although `make help` claimed a manual publish job in CI |
| Size of the content | 508 tracked files, about 8.1 MB, of which `skills` is 7.6 MB |

## Design

### Package and hosts

The CLI has five commands: `install`, `update`, `uninstall`, `doctor` and `help`. By default `install` finds every installed host and installs to each in turn, and `--host claude|codex|opencode` limits a command to one host. That matches `scripts/install.sh`. `update` takes only the hosts that are available and already have an npm installation. One build script, `scripts/build-assets.mjs`, produces the content for all three hosts and the local marketplace.

Output is compact plain text that does not depend on color: no ANSI codes, raw mode, PTY or interactive interface. The source and collision checks finish before the first write. An error names the host, the action that was not carried out, and how to fix it.

`skills`, `hooks`, `scripts/owner-dispatch` and `.worktree-only` are stored once in the tarball and shared. Each host also needs:

| Host | Also needs |
| --- | --- |
| Claude | `.claude-plugin/`; `hooks/` with `hooks.json`; two files from `agent-context/`: `session-start.md` for the SessionStart hook and `subagent-start.md` for the SubagentStart hook |
| Codex | `.codex-plugin/` and `agent-context/session-start.md` |
| OpenCode | The bootstrap file (`session-start.md`, renamed), `packages/opencode-plugin/ccl-skills.ts`, `opencode.json`, the command templates and, new here, `skills/` |

### Updates: choose between a snapshot and automatic updates

| Channel | How it updates |
| --- | --- |
| Marketplace (Git source) | Claude refreshes the metadata when `autoUpdate` is true, then `plugin update`. Codex needs two steps, `marketplace upgrade` and `plugin add` |
| npm (snapshot) | `npm i -g @ccoalm/ccl-skills@latest`, or `ccl-skills update`. `update` only shows a dry run unless you pass `--yes` |

npm registers its snapshot as a marketplace at a **local path**. Claude's `autoUpdate` refreshes only Git sources, so an npm user who never runs the npm update stays on an old version and gets no warning. The README and the output of `doctor` both have to explain how the two channels update, and give this warning.

A host that has both the marketplace version and the npm version loads everything twice. `doctor` must detect that and tell the user to keep one.

Splitting the package into three would solve neither problem. Each package's `doctor` would see only its own host, which makes a double installation harder to find. The real choice is between a pinned snapshot, which npm provides, and automatic updates, which the marketplace provides. Neither channel tries to offer both.

### Who owns an installed file

Both channels write to the same places on a host. Reporting a double installation does not prevent one channel from overwriting the other, so these rules decide who may write and delete:

1. **Before writing,** `install` refuses if the target holds something npm did not put there, such as a marketplace installation or a file the user edited. The plan also allowed saving the file first so that it could be restored; the CLI refuses. A failed installation leaves existing files as they were, with nothing half written.
2. **npm writes to a directory of its own wherever the host allows it.** Uninstalling then never touches a shared path.
3. **On a shared path, `uninstall` never deletes.** It keeps the files and reports them for the user to clean up. OpenCode's `~/.config/opencode/skills/` is the known case.
4. **In its own directory, `uninstall` deletes a file only if its type and hash still match what was installed.** It keeps and reports a file that has changed, refuses paths outside the allowed roots and symbolic links, and removes a directory only when it is empty.

Rule 3 follows from what can be proved. An ownership manifest lists each installed file with its normalized relative path, type and content hash. But the manifest can be edited: a forged entry can name any user file under the allowed root, with that file's real hash, and pass every check. A fixed inventory inside the package does not settle it either, because the marketplace or the user may have installed identical bytes. The plan still requires a match against both the inventory and the manifest, but only to report who a file probably belongs to, never to authorize deleting it.

### `CCL_SKILLS_REPO` still works

Some OpenCode users point `CCL_SKILLS_REPO` at a checkout with newer or customized skills. Reading only the bundled files would silently replace those skills with the older snapshot. If the variable is set, the installer uses that checkout and validates its structure as before. If it is not set, the installer uses the bundled files. If it is set but invalid, the installer fails before it writes anything.

### Making OpenCode run the hooks

The tarball contained `hooks/`, but the OpenCode adapter installed only the skills, the bootstrap file, the commands and a plugin that implemented two behaviors. The files were shipped and never ran. The correction started from `dev@759dc60` and added:

- the hook files in a place where OpenCode can reach them, installed identically by the npm adapter and by the installer that works from a checkout. They lie on a shared path, so `uninstall` keeps and reports them, as rule 3 says;
- a list in the plugin that binds each command hook in `hooks/hooks.json` to an OpenCode event. One test compares the two, and another checks that every one of these scripts really runs. So a new hook that is not bound, or that its event handler never calls, turns a test red;
- a small transcript file, because the delegation and stop hooks read a transcript. It is limited to 4 MiB, contains no prompts, file contents or tool output, is readable only by the user (directory 0700, file 0600), and is deleted on dispose.

If a safety hook is missing or crashes, the operation is refused. A delegation hook that answers `ask` blocks the call instead of printing a hint and letting it run. Each hook has a timeout and may return at most 256 KiB. Repeated idle events do not start the stop hook twice at once, and in the harness the hook resumed the session exactly once.

The shell scripts remain the only implementation of the rules. Copying them into TypeScript would let the two drift apart. Codex was already able to run the hooks in `.codex-plugin`; having no separate runtime smoke test for it is a gap in the evidence, not a missing feature.

### Rejected or left out

- **Keeping the two old packages.** They cannot serve Claude, and the release rules would exist twice.
- **Three packages,** for the reason given under updates.
- **One untyped code path for all hosts.** It would mix up their rules for collisions and for uninstalling.
- **Downloading from Git at run time.** It contradicts a pinned and self-contained package.
- **Publishing from ordinary CI or from a laptop.** It spreads credentials and makes a mistaken publish more likely.
- **Not added:** long-lived npm tokens, a second version protocol, or an extension framework for future hosts.

The old `packages/codex-npm` and `packages/opencode-npm` were deleted once the new package passed. They had never been published, so nothing had to be deprecated.

## Acceptance criteria and results

Results are from 2026-08-15. "Smoke" is `npm run smoke:host`, which runs the real CLIs in a temporary `HOME`.

| # | Behavior | How it is observed | Result |
| --- | --- | --- | --- |
| A1 | Install for Claude without a checkout | In a clean `HOME`, `claude plugin list` shows ccl-skills after `npm i -g`, and the injected content is byte-identical to the repository | satisfied: lifecycle, refused collision, symlink and missing-host tests; smoke |
| A2 | Install for Codex without a checkout | The same with `codex plugin list` | satisfied: transaction, interrupt, rollback and partial-result tests; smoke |
| A3 | Install for OpenCode without a checkout | `~/.config/opencode/skills` holds every skill directory found in the tarball, and the test proves that the content came from the tarball. The number of skills only describes the current snapshot and must not be hard-coded as a check; counting directories alone would hide a regression of A11 | satisfied: bundled, valid override, invalid override and tampered manifest tests; smoke |
| A3H | OpenCode receives a usable set of hooks | The hook files are reachable, and the plugin's binding list matches every command hook in `hooks/hooks.json` one to one | satisfied: both installers install the same minimal set; all 10 command hooks are bound |
| A3R | OpenCode runs the hooks | A native plugin harness proves at least that each of these fires on its event: SessionStart bootstrap, isolation for edit, write and `apply_patch`, the UserPromptSubmit authorization marker, the Bash merge guard, the PostToolUse reminder, Task and subagent context, and the stop check when the session is idle | satisfied: the harness ran all 10 scripts; `opencode-hooks.test.mjs` 4/4, after 3 new tests had failed on the old adapter |
| A4 | `--host` touches one host | `--host codex` has no effect on the other two | satisfied |
| A5 | A snapshot can be traced | `sourceCommit` in `release.json` equals the HEAD it was built from, and `snapshotHash` can be recomputed | satisfied for the local candidate: 522 files, `snapshotHash=34e90fdb97d0b9372dfb9edc06301ee14fcb187ce16c35fa0a73ef5f4c3f14c0`; a dirty worktree is marked `development-dirty` |
| A6 | Update | A dry run by default, touching neither the network nor the global npm state; `--yes` upgrades and refreshes the files | satisfied |
| A7 | Uninstall | Files in npm's own directory are gone and no marketplace entry is orphaned. Files on a shared path are kept and reported; where the two conflict, the shared-path rule wins | satisfied |
| A8 | `doctor` reports a double installation | With both channels installed on purpose, `doctor` says so and gives the two options | satisfied |
| A9 | Release chain | A tag triggers the CI publish job, and `npm view @ccoalm/ccl-skills` shows the package with provenance | **blocked at P6**: the workflow passes static checks; no tag, Trusted Publisher binding or publish has run |
| A10 | Existing files survive | With marketplace and customized files already in place, those files are byte-identical after a failed install or an `uninstall` | satisfied |
| A11 | `CCL_SKILLS_REPO` | a) a valid override is what gets installed; b) without one, the bundled files install offline; c) an invalid one fails before any write | satisfied: all three |
| A12 | An outdated or tampered manifest deletes nothing it should not | a) a file changed after installation is kept and reported; b) on a shared path, so is a file the marketplace replaced, **even when the bytes are identical**, because `uninstall` never deletes anything there; c) if the manifest points outside the allowed root or at a symlink, `uninstall` refuses and deletes nothing at all; d) a forged entry inside the allowed root is still not deleted | satisfied |

If A1, A2 or A3 had failed to give a usable installation in a clean `HOME`, the rule was to stop and report; "it works on my machine" would not have counted.

### Tests

| Layer | What it covers |
| --- | --- |
| Unit | `node --test test/*.test.mjs` |
| Pack | The tarball is complete, file modes are only 644 or 755, and no `.gitignore` is left in it |
| Build modes | The build works with Git and in a CI checkout, and a planted untracked file is excluded or stops the build |
| End-to-end, clean host | A1 to A4, A7 and A8 for all three hosts. A host whose CLI is missing is reported as `blocked` |
| End-to-end, used host | A10, A11 and A12 start from a `HOME` that already has files in it. The plan asked for one test for each of the three cases of A11, and for one each for three cases of A12: a file changed after installation, one replaced after installation, and a tampered manifest. A clean `HOME` alone would pass while these are broken |
| OpenCode runtime | The packaged plugin is loaded and its events are fired. "The file exists" does not count as evidence |
| Publish | A9 can be checked only by a real publish, after a `--dry-run` rehearsal |

### Test runs

- Before the OpenCode correction: `npm test` 137/137, and `npm run test:pack` 9/9 on `ccl-skills-0.1.0.tgz` with integrity `sha512-FpFVHmdWIsU5+ALZ4XW96aalFQ3kS2bp34BXFlN45oo4ya1j6TANm9B3IDBdnRxZyEabuGD8OcUv6mX2qlM9ow==` and shasum `9a72de350622bdbf03ae0023f441343f942e5c44`.
- After it: package tests 141/141, pack tests 9/9 and the smoke test on all three hosts. `git diff -- .codex-plugin hooks` was empty.
- The smoke test ended with `three-host-smoke-passed`. It reports Codex hook trust as `pending-unverified` and the shared OpenCode files as `retained`. It proves that the Codex plugin is registered, not that Codex ran a hook.
- Workflow YAML, `AGENTS.md` coverage, `check-ccl-skills.sh`, the scan for private information (`check-public-sanitization.py`), Markdown links and diff checks passed with no blocking findings.

## Phases

| Phase | Content | State on 2026-08-15 |
| --- | --- | --- |
| P1 | Package skeleton and the Codex adapter. Done when A2 and the unit, pack and build-mode tests pass | local candidate complete |
| P2 | Claude adapter. Done when A1 passes | local candidate complete |
| P3 | OpenCode adapter, which now reads the bundled files. Done when A3 passes | local candidate complete |
| P4 | One CLI; `doctor` (A8), `uninstall` (A7), `update` (A6) | local candidate complete |
| P5 | Release chain: a workflow triggered only by tags, actions pinned by SHA, Node 24, npm 11.5.1, OIDC, publish of the exact tarball that was tested, release guide. Also: the Makefile targets of the two old packages merged into one set, the false claim about a publish job removed from `make help`, and the README and ARCHITECTURE updated | local candidate complete |
| P6 | First publish | `blocked` |

The plan itself landed through PR #1 (merge commit `15a89e9`, including the documentation fix `7038b93`), before any package code existed. The skill change on the same branch landed as `6965a18`, and `3dbb275` added the source-register row that this change still owed, because `tighten-doc` is on the impact-chain gate's list of skills that need one. On 2026-08-15 the user explicitly chose this plan as the baseline for the implementation, which started from `dev@673fece`.

### What P6 needs

- Publishing uses npm [Trusted Publishing](https://docs.npmjs.com/trusted-publishers/): npmjs is bound to the exact repository and workflow, the workflow asks for `id-token: write`, and OIDC supplies a short-lived credential and the provenance. It needs Node.js 24, npm 11.5.1 or later, and a `repository.url` that matches the GitHub repository exactly.
- The GitHub side is configured and read back. The `npm` environment requires approval by `ccoalm` and deploys only `ccl-skills-v*` tags, and a ruleset lets only `ccoalm` create, change or delete those tags. The repository has one administrator, so `prevent_self_review` stays `false`; otherwise the first release could never be approved.
- npm shows the Trusted Publisher settings only for an existing package, and `npm view @ccoalm/ccl-skills` still returned 404. The first publish therefore needs a separately authorized bootstrap publish. Right after it: bind the Trusted Publisher, revoke the bootstrap credential, and record the registry provenance and an installation in a clean `HOME`.
- Rehearse with `--dry-run` and check the file list first. A public release cannot simply be taken back: npm allows unpublishing for 72 hours, with restrictions.

## Risks

| Risk | Mitigation or accepted risk |
| --- | --- |
| Without Git metadata, the old CI build copied every file under the asset roots, including untracked ones such as `skills/*/scripts/__pycache__/`, and could have put them in a public package | The build fails when Git metadata is missing. The plan allowed an exception for a verifiable list of tracked files; `build-assets.mjs` has none |
| Claude's local marketplace might behave differently from Codex's | Tested in a temporary `HOME` as the first step of P2. If that had failed, Claude would have gone back to the Git marketplace, npm would have installed only for Codex and OpenCode, and the README would have said so |
| An 8.1 MB tarball might hit a registry limit | npm allows far larger packages; P1 first measures the compressed size with `npm pack --dry-run` |
| The package grows with `skills/` | Accepted and not addressed here. Trimming the content per host is a later option |
| OpenCode's event API may change | Rerun the runtime harness after an OpenCode upgrade |

## Reviews

### The plan

Four review chains, five runs in all by `codex`, found six P1 problems. A chain is a review of one fixed candidate, here followed once by a challenge, a second review that tries to break the plan. All six problems were accepted, and they shaped the ownership, override and build rules above. No run came back clean.

| Chain | Candidate SHA-256 | Findings |
| --- | --- | --- |
| `npm-unified-011` | `0524bca04d3fd91b7c57535ac4020b0c0ee776c05a8debb0ae5a987fffe24eb5` | P1-1: no way to authenticate the publish was decided. P1-2: the CI build could pack untracked files |
| `npm-unified-011b` | `3a1edf23e1bfe2aac03149bc773cacc67fcaec118a1388e868ac561b55c2ed88` | P1-3: nothing stopped one channel from overwriting the other's files. P1-4: P3 would silently replace the skills of `CCL_SKILLS_REPO` users, and A3 only counted directories |
| `npm-unified-011c` | `77848be52f620c4edab16999c67731d9e20ffcdb91dc350099060418d0fd6cf1` | P1-5: the manifest goes out of date, so `uninstall` could delete someone else's file |
| `npm-unified-011d` | `344f592c0ee93c0f297a9ffa0bfdb39b055019d36375927e3da809b6993a9435` | P1-6: a manifest that can be edited cannot authorize its own deletions |

Review stopped there by a limit agreed in advance: the last two findings refined the same point, and running code would show more. The plan therefore **never had a clean review**, and the version after `344f592c` was not reviewed at all. The implementation started because of that agreed limit, not because the plan had passed. The end-to-end tests for A10, A11 and A12 are the proof that these findings were dealt with: they had to be run and be green before P4, and being written in the plan did not count.

### The implementation

No review of the implementation came back clean either.

| Candidate | Reviewer | Result |
| --- | --- | --- |
| `538ae45f9cecc647ce41bdcd81aaad34fb0caf6ebe9a6f49c5e06b58158e2c8b` | OpenCode | `inconclusive/timeout`: the candidate was reviewed in parts, and there was no final answer on the first part, the runtime code, within 600 seconds. That does not count as a pass. The user decided that the OpenCode reviewer itself would be fixed in a separate session, not as part of this work |
| First candidate | Claude, called directly without tools | 10 kinds of problem, all fixed. The regular review runner returned `capability_missing` because the Claude CLI reported its capabilities in a form it did not accept, and that does not count as a pass |
| `801525ef8d08acd5c51211644fbb55a4c1d6078843907f7eb29363fbf45f78e4` | Claude Opus, review and challenge | 8 + 7 findings, merged into 13 fixes, each with a test that failed first |
| `ccaa7c142da39d390313aaaddf0d6cce11deeab800d44e08afb30ce9c213631f` | Claude Opus, final review | 5 findings, all fixed; the package tests grew to 137 |

The OpenCode hooks correction came after these reviews. It required a review and a challenge of its own, but this record does not contain their result.

No model reviewed the code after the last five fixes; that limit had been declared beforehand. The conclusion rests on how each finding was handled and on the deterministic tests.

Fixes that explain why the code is the way it is:

- **Release.** The tarball and its metadata are verified again right before publishing, the tag must be in the history of the default branch, and `release.json` covers the compiled JavaScript as well as the assets. A version that is not a plain `MAJOR.MINOR.PATCH` fails before the build starts, and the Makefile tells a package that does not exist (E404) from a registry failure.
- **Several hosts at once.** After a partial result or an interrupt, the CLI stops writing to further hosts. The exit code of an interrupt outranks that of a partial result, which outranks any other failure. A cleanup failure is reported as `partial`.
- **Old snapshots.** Claude Code and OpenCode keep only a limited number of them. If removing one fails, the result is `partial`.
- **OpenCode.** Symlinks on a shared path are refused, an interrupted installation can be retried, and cleanup never removes the active snapshot when the version changes but the content hash does not. The smoke test found that last bug. Unlike `uninstall`, an update does delete files on the shared path: it first checks that every file npm installed earlier is unchanged, and refuses otherwise; it then removes those that the new version no longer contains.
- **No `HOME`.** If `HOME` is not set, the Claude and OpenCode adapters refuse instead of guessing where to install.
- **Claude.** Ownership is kept when the Claude CLI cannot be reached, and path comparison handles macOS path aliases.
- **`doctor`, `uninstall` and `update`.** The first two include a host whose CLI is gone but whose manifest is still there. `update` checks everything before it changes anything. Its dry run and the help text say that it also updates the global npm package. When the user asks for a downgrade, it does not install `@latest` first. If a later step fails after the global package was updated, it says so.
