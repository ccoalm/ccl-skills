# CCL Skills

[![npm version](https://img.shields.io/npm/v/@ccoalm/ccl-skills)](https://www.npmjs.com/package/@ccoalm/ccl-skills)
[![downloads](https://img.shields.io/npm/dt/@ccoalm/ccl-skills)](https://www.npmjs.com/package/@ccoalm/ccl-skills)
[![license](https://img.shields.io/npm/l/@ccoalm/ccl-skills)](LICENSE)

Reusable workflows that help coding agents plan, build, test, review, and release software.

Not a prompt pack — a routed delivery system. 33 skills cover the whole lifecycle, and a routing layer reads what you asked for and hands it to the skill that owns that deliverable, so you never look one up. Ask it to fix a bug and `defect-diagnosis` takes over; ask for a feature and `product-rd-workflow` routes it through requirement shaping, risk gates, implementation, and release.

Each skill is a method, not a suggestion, and it ships with the gate that protects it. The methods are what worked, written down. The gates are what went wrong, turned into a stop. A routing eval bank and CI gates check that both still fire.

CCL Skills works with Claude Code, Codex, OpenCode, Google Antigravity, and other tools that support [Agent Skills](https://agentskills.io).

```mermaid
flowchart LR
    A[Your task] --> B[Routing layer picks the owning skill]
    B --> C[Follow its steps]
    C --> D[Use its references and scripts]
    D --> E[Pass its gates]
    E --> F[Deliver the result]
    F -. Keep what works .-> B
```

| [Browse all skills](docs/SKILLS.md) | [Read the theory](docs/skills-theory-foundations.md) | [Understand the architecture](docs/ARCHITECTURE.md) |
| --- | --- | --- |
| Find the workflow for your task | See why the rules exist | See how skills are selected, loaded, and checked |

## Quick start

Install the unified package with Node.js 20 or later:

```bash
npm install --global @ccoalm/ccl-skills
ccl-skills install
```

The npm tarball includes the skills, agent context, plugin manifests, and runtime hooks. Claude Code and Codex consume the plugin hooks directly. OpenCode installs a native plugin plus the same bundled hook runtime, including edit isolation for `edit`, `write`, and `apply_patch`. Antigravity loads the repository as a native plugin (`.antigravity-plugin/plugin.json` plus the root `hooks.json`), whose hooks run the same scripts through `hooks/agy-bridge.py`. Installation does not need a Git checkout.

Task entry delivers the routing instruction before the agent investigates or analyzes the task: through `UserPromptSubmit` in Claude Code and Codex, and the system transform in OpenCode. It directs the agent to load the selected skill, keeps narrow tasks with their owners, and permits reuse of skills already loaded in the current context. For implementation and repair, it also calls for continued investigation, safe fixes and retesting when verification is missing or unsuccessful; a report alone is not completion. This delivers guidance; it does not prove the agent followed it.

Skill loading also has a bounded recovery checkpoint: the first precise source edit, or a dispatch without current owner-load evidence, is returned to the agent once so it can load the applicable skills and retry. Compaction starts a new context window. This does not ask you to approve reading skills, and a retry or parallel sibling can proceed without proof of correct owner selection. Project-configured owner-dispatch and safety checks remain separate.

On Claude Code, Codex, and Antigravity, a non-status `proposed-next:` declaration at Stop triggers one continuation recheck: execute it if it is already authorized and runnable, or preserve the current scope and explain the concrete blocker. A stop that hands a decision back to you (`blocked:`, waiting for approval, or a closing "should I proceed?") gets one recheck against the real blockers — missing credentials or authority, facts unavailable locally, actions the safety rules gate, overturning your established direction, an unsettled product tradeoff — so the agent decides routine choices itself and finishes remaining work. A final message that announces the agent's own next steps ("Next, I'll…", "接下来我会…") or parks one on a decision nobody asked for gets the same recheck, so announcing a plan is not a stopping point. Development review is the main agent's deep self-review followed by an external independent review it runs itself; human review or sign-off is reserved for merging or launching money, permission or data paths, breaking external contracts, and destructive steps. Status-only handoffs and the host's retry guard remain respected. This reminder cannot establish authorization or guarantee that the agent continues.

The delivery and document reminders share one atomic attempt per user turn. Repeated stops in that turn are quiet even if the host retry flag resets or the blocker is reworded. A new user turn can receive a fresh reminder. If turn metadata or safe attempt state is unavailable, the hook shows nonblocking information and allows stopping.

For a Git-managed installation, use a checkout:

```bash
git clone https://github.com/ccoalm/ccl-skills.git
cd ccl-skills
make install
```

Both paths detect Claude Code, Codex, OpenCode and Antigravity (`agy`). To opt into dsh Skills, run `ccl-skills install --host dsh` or `make install-dsh` from a checkout. Restart the host to load changes. Use one installer per host.

Confirm the install landed:

```bash
claude plugin list            # expect ccl-skills@ccl-skills
codex plugin list             # expect ccl-skills
ls ~/.config/opencode/skills  # expect the skill directories
test -f ~/.config/opencode/ccl-skills/runtime/hooks/hooks.json
agy plugin list               # expect ccl-skills with source antigravity
```

To pin one OpenCode project to this checkout instead of the global install:

```bash
bash scripts/install-opencode.sh --project
```

OpenCode 2.5 can also install the plugin directly from Git. Use a profile without another CCL installation. Once [the shared stable branch](docs/npm-release.md#activate-git-channels-once) contains the root plugin entry, run

```bash
opencode plugin add 'git+https://github.com/ccoalm/ccl-skills.git#stable'
opencode plugin list
```

For development, replace `#stable` with `#main` when the entry is available there. [OpenCode](https://opencode.ai/docs/plugins/) checks the branch at startup and every 24 hours. To update immediately, use `opencode plugin update` with the same URL and restart OpenCode. For one-off tests in a checkout-managed installation, see `make update BRANCH=main` below.

Antigravity can install directly from GitHub without a Marketplace listing. In a profile without another CCL installation, run

```bash
agy plugin install https://github.com/ccoalm/ccl-skills
agy plugin list
```

The repository URL selects the default branch. To choose a branch, append `/tree/main` or, after [channel activation](docs/npm-release.md#activate-git-channels-once), `/tree/stable`. Repeating the install replaces the plugin directory. Keep personal edits elsewhere and restart agy. Direct installs use this command for updates. If you installed with npm or Make, keep using that installer.

After the first release with plugin archives, check the [Antigravity catalogue](docs/npm-release.md#antigravity-marketplace) directly on GitHub.

```bash
agy plugin validate --json https://github.com/ccoalm/ccl-skills/releases/latest/download/marketplace.json
```

Validation checks the archive checksum and leaves your installation unchanged. In agy 1.5.30, `plugin install` treats a GitHub URL as a repository path. Installation by marketplace name requires a [Google listing](https://antigravity.google/docs/marketplace/).

dsh users can install the Skills from the [custom plugin index](packages/ccl-skills-npm/README.md#dsh-plugin-index) once a package with the index is published. Select one installation method per profile.

Run `make help` for every install, update, and evaluation target. The unified npm package lives in `packages/ccl-skills-npm` and requires Node.js 20 or later.

## Install and update

Publishing a release makes it available for download. To refresh installed
files automatically, see [scheduled updates](packages/ccl-skills-npm/README.md#automatic-ccl-updates).
On macOS, enable a separate job for each npm-managed OpenCode, Antigravity
or dsh installation, or for the Codex Git plugin. Linux users can schedule
the update command themselves. These jobs stay off until you opt in.
OpenCode Git packages and Antigravity Marketplace installs use their own
update paths.

npm installs use one command for all detected hosts:

```bash
ccl-skills update       # preview; no network or global mutation
ccl-skills update --yes # upgrade the package and refresh host assets
```

By default `update --yes` upgrades the global npm package to `@latest` first. Set `CCL_SKILLS_SKIP_SELF_UPDATE=1` for an assets-only refresh; `--allow-downgrade` always uses the currently invoked package instead of installing `@latest`.

Git-checkout installs use `make update`. After [catalogue activation](docs/npm-release.md#activate-git-channels-once), the updater resolves the official `stable` branch once and checks its release tag. Before activation it uses your checkout for local assets. It never pulls or switches your branch. Use `make update-local` for development. Claude Code and Codex still use their registered marketplaces in that mode.

The Git updater requires an absolute, physical `HOME`. If your home is a symlink, check `(cd "$HOME" && pwd -P)` and use that physical path for the update. Keep plugin directories free of symlinks.

To test a trusted branch in your **existing Git installation**, run `make update BRANCH=main` or substitute a branch such as `topic/test`. The updater fetches the official branch once and prints its commit. Branch installers and hooks can run unreleased code. Restart your hosts to test it. Run `make update` and restart again to return to the default channel. The override lasts one invocation, so scheduled updates can also replace it. Existing pins and npm-managed installs stay separate.

| Host | Update and recovery |
| --- | --- |
| Claude Code | `make update` refreshes the Git catalogue and updates the plugin when needed. Refreshing catalogue metadata alone does not install new code. |
| Codex | `make update` refreshes the catalogue and skips reinstalling a clean, current snapshot to preserve hook approvals. Back up local changes before resolving a conflict. On macOS opt into a daily Git update with `npx --yes @ccoalm/ccl-skills@latest auto-update enable`. Alternatively `make install-codex-cron` schedules the checkout helper. Retain its checkout path. Use only one scheduler. |
| OpenCode | `make update` and `make update-opencode-no-agent` leave `~/.agents/skills` alone. `make update-opencode` also syncs that directory. For npm-managed assets on macOS see [automatic CCL updates](packages/ccl-skills-npm/README.md#automatic-ccl-updates). Standalone Git plugin installs use the OpenCode plugin manager. |
| Antigravity | `make update-antigravity` refreshes a checkout-managed plugin. npm users run `ccl-skills update --host antigravity --yes`. Each installer checks ownership before replacement. |
| dsh | Skills only. dsh also reads `~/.agents/skills`. If OpenCode already syncs skills there, keep one copy and use `make update-opencode` to refresh it. Avoid installing the same skills again into dsh. `make update` includes an existing Git install. Preview its removal with `bash scripts/install-dsh.sh uninstall`, then add `--yes` to apply. Use `ccl-skills update --host dsh --yes` for npm installations. |
| npm | `make update-npm` runs `ccl-skills update --yes`. This fetches `@latest` and refreshes managed assets. |

Check the result for each host. A failed update returns a nonzero status and independent hosts can still finish. Preserve modified files and pending backups, check which installer owns them, then retry. See the [latest release](https://github.com/ccoalm/ccl-skills/releases/latest) for version-specific changes.

Codex asks you to review the plugin hooks again after every update, separately in each Codex home (each `CODEX_HOME`, for example one per account in an orchestrator). If several homes share one plugin directory, you can opt in to approving once: `python3 hooks/codex-hook-trust-sync.py enable --yes` (from a checkout or the installed plugin directory; without `--yes` it only lists the homes it would cover, and `--home <dir>` picks them explicitly). After that, each session start copies an approval Codex reports as valid in one listed home into the other listed homes. Codex does the judging and the writing: the script asks `codex app-server` which hooks each home trusts, writes only the two trust fields of ccl-skills entries through Codex's own config writer, and reports whether Codex then trusts those hooks. It never approves a bundle nobody approved and never writes outside the listed homes; a home whose bundle nobody approved yet is reported as `needs-approval`. `status` shows each listed home's state as Codex reports it (a home it only discovered is not inspected unless you name it with `--home`); a manual `sync` exits 1 when it could not finish. `disable` withdraws consent and leaves existing approvals as they are. Requires Python 3.11 or newer and `codex` on `PATH`.

For npm installs, Claude and Codex register package-owned local marketplaces and consume their plugin hooks. OpenCode installs its skills, native plugin, and hook runtime into host-visible shared paths after collision checks. npm uninstall retains those shared files and reports them for manual cleanup.

### Separate Codex skills and hooks

Build a local marketplace from a committed checkout to keep ordinary reference
and tool updates out of the hook fingerprint. The hook bundle includes the
runtime scripts, routing text, and canonical `SKILL.md` files used to verify
skill reads. Changes to any of those files can still require approval.

```bash
market="$HOME/.local/share/ccl-skills/codex-$(git rev-parse --short HEAD)"
mkdir -p "$(dirname "$market")" &&
  python3 scripts/build-codex-marketplace.py "$market" &&
  codex plugin marketplace add "$market" &&
  codex plugin add ccl-skills@ccl-skills-split &&
  codex plugin add ccl-hooks@ccl-skills-split
```

Build into a new directory and keep it while the marketplace is registered.
For migration, stop the legacy Codex auto-updater if enabled. After the split
install succeeds, remove the old Codex plugin by its listed ID
(`ccl-skills@ccl-skills` or `ccl-skills@ccl-skills-npm`) to avoid duplicate
hooks. Reopen Codex and approve the new hook plugin in `/hooks` in each
Codex home. The legacy approval sync covers the two legacy IDs.

To update, build the new commit into its own directory first. Run
`codex plugin marketplace remove ccl-skills-split`, register the new directory,
then run both plugin add commands again. Keep the previous directory until
the update is verified. To roll back, repeat the marketplace remove, add, and
both plugin add commands using the previous directory.

Claude keeps one cache directory per installed version and they accumulate. `make prune-cache` removes the stale ones and keeps the active version; it refuses to delete anything when it cannot determine which version is active.

## Install the gates into your own repository

The repository checks are also distributable. This adds the agent-contract, owner-dispatch, and control-plane gates to a product repository:

```bash
make install-gates TARGET=/path/to/repo
```

The install is additive and starts **warn-only** because the installer cannot infer a target repository's owner mappings, baseline cleanliness, false-positive history, or risk tolerance. Enforcement is a deliberate repository decision: verify the specific gate is deterministic and ready, then set `enabled: true`, pass `--enforce` in CI, and remove `allow_failure`. This is an installation default, not a universal warn-to-block maturity sequence for every signal.

## Use a skill

Ask for a skill by name:

```text
Use product-rd-workflow to plan and deliver this feature.
Use defect-diagnosis to find the cause of this failure.
Use testing-strategy to add regression coverage.
```

The coding agent can also choose a skill from the task. It reads `skills/<name>/SKILL.md` first, then opens the references and scripts needed for that work.

## Continue a long checklist

For analysis or drafting in a terminal (including an Orca terminal), the
[long-session runner](hooks/long_session.py) uses Claude Code print mode.
Run it from the root of a trusted Git checkout on a named branch. Use
Python 3.10+ on POSIX and a signed-in Claude Code with `--restricted` and
`--safe-mode`. Set `runner` to the absolute path in your trusted CCL installation.

```bash
python3 -I "$runner" run plan.md
python3 -I "$runner" status plan.md
```

Only supply a plan you can send to your Claude provider. Include the goal,
acceptance criteria and evidence in that file. Each top-level `- [ ] ` line
outside fenced code starts one turn. A new session gets the plan and earlier
answers with tools disabled. A continuing session receives the next item and
any newly reconciled answers. Answers are drafts. The runner never checks boxes, edits
the project or certifies acceptance. It keeps private progress under
`~/.ccl-long-session`. Claude Code also retains its own session history.

At 35% of the model window, the runner considers the work left in the plan.
It starts a fresh session when the host reports a substantial next phase
whose dependencies are captured in the plan and saved answers. Check
`boundary` in `status`. Brief wrap-up, unresolved dependencies or an unclear
assessment keep the current session. The assessment is a model judgment.
Use `run plan.md --threshold 50` to change the percentage.
Missing usage, disabled handoff or a transfer over 128 KiB keeps the current
session. Controls apply before the next launch and preserve checkpointing
and native compaction.

| Arguments after `"$runner"` | Effect |
| --- | --- |
| `task-off plan.md` or `这次不要自动切换会话 plan.md` | Keep this task in one session |
| `task-reset plan.md` | Follow the global setting again |
| `off` or `关闭自动会话接力` | Disable automatic handoff globally |
| `on` or `开启自动会话接力` | Enable it except for tasks with their own opt-out |
| `parallel` or `parallel 20` | Read the automatic handoff limit or set a positive integer |

Up to 16 automatically continued tasks can run at once across checkouts
sharing this user's local state directory. A task uses one slot from its
first automatic handoff until the command exits. At capacity it continues
in the current session. You can start additional tasks manually or change
the limit at any time. Lowering it never interrupts running tasks. While
usage exceeds the new limit, even existing tasks defer fresh sessions. Each worktree
still has one active runner. The runner never fans out a checklist.

Use `--one` on `run` or `resume` to pause after one answer. Resume with
`python3 -I "$runner" resume plan.md`. `status` also works while that plan
is running. `running: true` means its runner is still active; reconcile
only after it reports `running: false`. If interrupted, read `status`.
For an uncertain item, first verify the worker exited and check its outcome.
Use `status plan.md --show-session` privately to locate the pending session.
If inputs changed during the turn, inspect `unverified_answer` separately.
Record your verified answer with `reconcile plan.md 2 "verified answer"`
(substitute the reported item number), then resume. Never enter secrets.
If the first launch failed, manual resume starts the initial session.
If the recovery request would be too large, the item stays unconfirmed.
Repeat `reconcile` with a shorter verified answer.
If inputs changed, review the saved answers and use a new plan path for a
new task. Each checkout and plan path identifies one run.

The plan, its longest item, JSON escaping, instructions and 32 bytes of
recovery space per item must fit in 128 KiB. Split larger plans before running.
Limits are 32 items, 32 KiB per answer, 5 minutes per
turn, 8 MiB of host output and 64 MiB of changed file contents. Resolve
dirty submodules and nested checkouts first. Ignored inputs and external evidence
need separate verification. Ordinary interactive coding sessions continue
in place and update their existing plan. No Stop hook launches a successor.

### Hand one item to another session

For an explicit [manual transfer](skills/product-rd-workflow/references/pre-final-continuation-gate.md#manual-transfer),
stop writing first. Leave a short note in the private handoff message, for example

```text
handoff: proof/index @ 7 · editor → checker · pending · contents verified (report R) · index open · check the local diff
```

The sender still checks progress. A delivery receipt alone leaves the item
pending. The designated receiver checks the original task record and actual
worktree, confirms the old writers stopped, then records and reads back
acceptance for that round before continuing alone. If an operation might
already have run, check its result first. This agreement cannot lock a worktree.
Ordinary updates need no extra line.

### Continue a Codex coding task in an Orca terminal

Start directly from an idle Orca terminal at the root of a dedicated feature
worktree. Keep other writers and terminal automation out until the command ends.
The terminal marker helps catch accidental launches. It cannot authenticate
who sent a command. An existing interactive chat cannot transfer exclusive control.
Set `hooks` to the absolute hooks directory of your trusted installation.

```bash
python3 -I "$hooks/codex_session.py" run plan.md --edit parser.py --check check.sh
python3 -I "$hooks/codex_session.py" status plan.md
```

Use Linux x86-64 with Python 3.11+ and Bubblewrap. The worktree and private
state must share a local mount that supports atomic exchange. Use Codex CLI
0.177.3 or 0.177.4 with its code-mode helper and local OpenAI login.
The client uses the model and reasoning
effort in the user configuration. The trusted client retains normal access
to its login directory for credential refresh. Its session files and databases
use per-task storage. Tools only have write access to the copy. Managed
installations, other profiles and other providers are unsupported.
Use only tracked, unlinked text files you can send to that provider, including
the plan, source, offline shell script and any repeated `--input FILE`.
Keep secrets out. Use simple relative paths without hidden components.
Allow up to 32 files, 1 MiB each and 4 MiB total.

Each unchecked line must describe an edit to the same file that passes
the check independently. Include the goal, acceptance criteria and dependencies
in the plan. Codex works in a disposable copy. The next item sees the saved
source. The runner checks the changed bytes again with `/bin/sh check.sh`
in a fresh read-only copy without network access before publishing. Each
model turn and each independent check has a five-minute timeout. Use a
repeatable check that needs only the named files and system tools. Full
project builds, external operations and verification-only steps stay manual.

The threshold, automatic slots and switches above apply. Use
`long_session.py` for all preference commands. Add `--one` to pause.
Use `resume` with the same plan and file arguments to continue.
If interrupted, inspect `status` and verify the runner has stopped.
An uncertain item stays frozen. Check `unverified` for a recoverable candidate.
Inspect it as untrusted text alongside the file, tests and prior results
before starting a new plan containing only verified remaining work.
Keep status output private. The runner keeps private thread histories and
displaced originals under `~/.ccl-long-session` until you remove them.
If a save races publication, check the recovery copy before editing further.

## Turn off automatic continuation

By default an agent that names an authorized next step is asked to carry it
out instead of stopping. If you prefer to decide each step yourself, tell the
agent `关闭自动推进下一步` (turn off automatic continuation), or put this at the
top of `~/.config/ccl-skills/handoff-style.md` (under `$XDG_CONFIG_HOME` when
it is set):

```
---
auto_continue: off
---
```

The agent still finishes what you asked for, with its fixes, tests and review.
It then stops and names the next step without starting it. The setting covers
all your projects and applies from your next message at the latest. Set it to `on`, or
delete the line, to go back. If the file already starts with a `---` block, add
the `auto_continue` line inside that block instead of adding a second one. Text below the second `---` replaces the default
hand-back format, so leave it empty to keep that format.

## Find the right skill

[**docs/SKILLS.md**](docs/SKILLS.md) is the single authoritative catalog. It lists every skill in `skills/`, grouped by delivery stage, and gives each one two lines: when to use it, and when to use something else instead. Start there — this README deliberately keeps no second list of its own.

## Supported tools

Use `npx` to run the package without installing it globally. If the registry still returns `E404`, use the checkout alternative.

| Tool | Install from this repository |
| --- | --- |
| Claude Code | `npx @ccoalm/ccl-skills@latest install --host claude` or `make install` |
| Codex | `npx @ccoalm/ccl-skills@latest install --host codex` or `make install` |
| OpenCode | `npx @ccoalm/ccl-skills@latest install --host opencode` or `make install`; [`scripts/install-opencode.sh --project`](scripts/install-opencode.sh) pins a single project |
| dsh (optional Skills) | `npx @ccoalm/ccl-skills@latest install --host dsh` or `make install-dsh` |
| Antigravity (`agy` CLI, IDE, app) | `npx @ccoalm/ccl-skills@latest install --host antigravity` or `make install-antigravity` |

On Antigravity, `agy plugin validate` reports warnings and no errors: the manifest has no `version` (it is needed only for marketplace listing), the root `AGENTS.md` and `hooks/hooks.json` serve other hosts, and some skill bodies exceed the 24,000-byte activation cap. Agents still read the whole `SKILL.md` with `read_file`; the skill-loading checkpoint counts a load only when those reads cover every line of the bundled file. Antigravity has no compaction or subagent-stop event, so those two backstops do not run there.

## Repository layout

```text
skills/           Skills, references, and their scripts
agent-context/    Text injected into agent sessions; one file per injecting hook
docs/             Guides for users and contributors
hooks/            Canonical runtime checks consumed by Claude Code, Codex, OpenCode, and Antigravity
scripts/          Installers, gate installers, and repository checks
packages/         Unified npm package and the standalone OpenCode plugin source
eval/             Skill evaluation cases
specs/            Design notes for in-flight repository changes
.claude-plugin/   Claude Code marketplace and plugin manifests
.codex-plugin/    Codex plugin manifest
.antigravity-plugin/ Antigravity plugin manifest (with the root hooks.json)
.agents/          Codex marketplace manifest
.github/          CI workflow
.githooks/        Opt-in local git hooks; enable with `git config core.hooksPath .githooks`
opencode.json     OpenCode config for using the skills from inside this checkout
AGENTS.md         Rules for coding agents working in this repository
.worktree-only    Repository-root marker: edits here must go through a worktree
```

[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) carries the full table, including what each manifest is for and which hook runs on which event.

## Contributing

Read [the contribution guide](docs/CONTRIBUTING.md) before making a change. It covers worktree setup, repository rules, review, and required checks.

Before pushing, run the checks your change affects with `CCL_SKILL_BASE_REF=origin/main make test-affected`; CI runs the full suites, and every CI check must pass before merge. The [contribution guide](docs/CONTRIBUTING.md) lists the extra checks for some changes and what each CI job runs.

Maintainers should also read the [npm and plugin release runbook](docs/npm-release.md) before changing a version or creating a release tag.
