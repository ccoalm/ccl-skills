# Opt-in sync of ccl-skills hook trust across Codex homes

## Context

Codex asks the user to approve plugin hooks before they run, and keeps the approval per Codex home (`$CODEX_HOME/config.toml`, table `hooks.state."<plugin>@<market>:<file>:<event>:<group>:<handler>"`, fields `trusted_hash` and `trusted_content_hash`). A hook runs only while `trusted_hash` equals the current declaration hash and `trusted_content_hash` equals the current bundle fingerprint (`codex-rs/hooks/src/engine/plugin_trust.rs`). The fingerprint (`plugin_fingerprint.rs`) is a SHA-256 over the whole installed plugin directory: every entry name, type, size and content, `.git` included, excluding only `__pycache__`, `.venv`, `*.pyc` and `*.egg-info`.

Observed on one machine (private, sanitized):

- The Git marketplace install follows `main`. Each merge changes the bundle, so all 20 ccl-skills hooks turn `modified` together and the next interactive Codex start stops on "Hooks need review: 20 hooks are new or changed" until someone answers. `main` took 3–8 merges a day in the week before.
- Orca runs Codex with one `CODEX_HOME` per account (`~/.config/orca/codex-accounts/<id>/home`). Those homes symlink `plugins` to the default home's `plugins`, so they execute the same files, but each keeps its own `config.toml`. One approval has to be repeated in every home. A Codex reviewer started by an orchestrator in a stale home waits on the prompt until its start deadline and fails.
- `hooks/list` through `codex app-server` (Codex 0.174.0) showed the same 20 hooks `trusted` in one home and `modified` in the other, with identical `trusted_hash` values and different `trusted_content_hash` values. A Python port of the fingerprint reproduced the trusted home's stored value byte for byte.
- Codex's own config writer (`codex-rs/core/src/config/edit.rs`, `apply_blocking_to_resolved_file`) reads, edits in memory and replaces the file with `write_atomically`, with no cross-process lock. Concurrent Codex sessions already race on the same file; there is no lock a third writer could join.

`specs/155-codex-auto-update` listed trust approval as a non-goal; this spec covers that gap, only for copying a decision the user already made.

## Extraction Charter

Written before any code edit.

| Field | Answer |
| --- | --- |
| Purpose | After a user approves the ccl-skills hooks once in any Codex home they opted in, the other opted-in homes stop prompting for the same bundle, so an orchestrated Codex reviewer in a sibling home no longer stalls on the review prompt. |
| Scope | In: new `hooks/codex-hook-trust-sync.py` and its test, the consent-gated start in `hooks/session-start.sh` and its test, `hooks/AGENTS.md`, README install notes, Makefile `repo_gates` list. Out: any `SKILL.md` text or routing surface, the review runner (follow-up PR), Codex legacy `.hook-trust` files, hooks of other plugins, Claude Code and Antigravity trust (they have no equivalent prompt). No iterative-program watermark applies. |
| Depth | Generator/tooling change: deterministic script plus hook wiring with RED tests; no skill rule text changes. |
| Result classification | `failure/correction`: the user reported that Codex reviewers driven by Orca keep stalling on the hook review prompt. Observed: `hooks/list` showed 20 hooks `trusted` in one home and `modified` in another for the same plugin files. |
| Matching analysis | Deep RCA below. |
| Failure mode or success boundary | A weak fix auto-trusts changed code nobody approved, copies a stale or conflicting approval, corrupts or races `config.toml`, writes to a home the user did not list, or slows or prints into session start. An over-broad fix runs for users who never opted in. |
| Lifecycle impact | Implementation tooling and review (Codex reviewer start), team onboarding (opt-in command and README). Product intent, design/UX, test-layer choice, launch: not affected. |
| Evidence plan | Produced artifacts first: the two homes' `config.toml` trust tables and `hooks/list` output (private, sanitized above), the stalled reviewer's terminal text. Then primary source: Codex 0.174.0 `plugin_trust.rs`, `plugin_fingerprint.rs`, `config/edit.rs`, app-server schema (`hooks/list`, `config/batchWrite`). Then repository contracts: `hooks/AGENTS.md`, `hooks/session-start.sh` budget, `specs/155-codex-auto-update`. External standards: `renameat2(2)` and macOS `rename(2)` (`renamex_np`, `renameatx_np`) man pages for exchange semantics; Apple libsyscall defines `renamex_np` as `renameatx_np(AT_FDCWD, …)`. |
| Completion standard | Unit tests in the Verification table fail on the base tree (script absent) and pass on the candidate; `hooks/test_session_start.sh`; `make test-repo-gates` with `CCL_SKILL_BASE_REF=origin/main`; host smoke on real Codex; review and challenge through Orca child sessions; PR to `main`, not merged. |

## Deep RCA

Previous wrong behavior: an orchestrated Codex reviewer started in a sibling Codex home waited on "Hooks need review" until its start deadline, although the user had already approved the same hook files in another home.

| Contributing factor (category) | Active / Latent | Counterfactual | Control | Owner |
| --- | --- | --- | --- | --- |
| The marketplace install follows `main` and the fingerprint covers the whole bundle including `.git`, so every merge invalidates every approval (latent condition) | Latent | Necessary: with a pinned bundle the prompt would appear once per home, not per merge | Not changed: pinning was rejected (see Rejected); the sync makes one approval per bundle enough | — |
| Approval is stored per `CODEX_HOME`, and the orchestrator uses one home per account sharing one plugin directory (latent condition) | Latent | Necessary: with one home the user's approval would cover the reviewer | Consent-gated copy between listed homes sharing the plugin directory (A2–A5) | this spec |
| The reviewer start has no pre-check for pending trust, so it waits instead of failing fast (missing feedback) | Active | Secondary: fail-fast alone still loses the reviewer, but turns a timeout into a clear reason | Follow-up PR: sync before start, otherwise skip with the reason | `code-review` runner |
| Nothing ran after an approval to carry it to other homes (missing mechanical control) | Active | Necessary for the observed stall | Session-start trigger when consent exists (Design) | this spec |

Discipline is not the cause: no rule told anyone to re-approve per home, and the prompt appears in a terminal nobody watches during orchestration.

Target-output map:

| Owner | Direction | Status | Changed file or reason |
| --- | --- | --- | --- |
| hooks runtime (`hooks/`) | downstream | updated | `session-start.sh`, `test_session_start.sh`, `AGENTS.md` |
| hook scripts | downstream | updated | `hooks/codex-hook-trust-sync.py`, `hooks/test_codex_hook_trust_sync.py`, Makefile |
| README / install docs | downstream | updated | opt-in command and what it writes |
| `code-review` | sibling | routed | follow-up PR (runner pre-check, dedicated workspace) |
| `skill-extraction-workflow` | upstream | unchanged | no reusable rule text changes; this is a tooling fix to a host prompt, not a process miss in the workflow |
| `product-rd-workflow`, `multi-agent-delegation` | sibling | unchanged | dispatch rules unaffected; the reviewer stall is a host trust state, not a dispatch decision |
| `testing-strategy` | sibling | unchanged | test layers chosen in the Verification table follow its existing rules |

## Acceptance

- A1. Nothing changes for a user who has not opted in. Without the consent file the hook path exits before reading any Codex home, and `sync` reports `disabled` and writes nothing.
- A2. `enable` is explicit and non-interactive: it prints the homes it will cover as canonical real paths and refuses without `--yes`. The consent file stores those real paths. A home outside the list is never written, even if discovered later; a listed home whose path no longer resolves to the stored real path, or whose `config.toml` is a symlink, not a regular file, or not owned by the current user, is skipped with a reason. The write goes through a directory handle opened without following links and checked against the device and inode recorded when the home was read, so a home moved or replaced by a link or another directory in between is skipped (`home-moved`), never written. `disable` removes the consent file and leaves existing approvals as they are.
- A3. `enable`, `disable` and every `sync` write share one lock; `sync` re-reads the consent file under that lock immediately before each home's write, so a `disable` or a narrowed `enable` that returned before the write is honored.
- A4. Copy only, never create: for each key, candidate values come only from listed homes whose stored `trusted_content_hash` equals the fingerprint computed now from the shared plugin directory. If candidates disagree on `trusted_hash`, the key is skipped and reported. Targets are listed homes in the same plugin-directory group (same real path) whose entry is missing or whose `trusted_content_hash` differs from the fingerprint; an entry already matching the fingerprint is never touched, so a valid approval cannot be downgraded. Homes with different plugin directories are never mixed. If no home holds a matching value, nothing is written.
- A5. Field-scoped edit: only `hooks.state` tables whose key starts with `ccl-skills@ccl-skills:` (Git marketplace) or `ccl-skills@ccl-skills-npm:` (npm install) change, and in them only `trusted_hash` and `trusted_content_hash`. Only the Codex-native shape is edited (a `[hooks.state."<key>"]` table header on its own line, the two fields as basic-string assignments on their own lines); any other shape for a ccl-skills key (inline table, dotted keys, multiline or literal strings) skips that home with `unsupported-shape`. Every line outside the edited ones is byte-identical, a missing final newline is preserved, and a `tomllib` re-parse must equal the original parse with only those fields changed, otherwise nothing is written.
- A6. Concurrent writers: the new file replaces the old with an atomic exchange (Linux `renameat2(RENAME_EXCHANGE)` on the home directory handle, macOS `renameatx_np(RENAME_SWAP)`). If the displaced file differs from the bytes the edit was based on, another writer landed in between: the run exchanges back when the target still holds its own bytes and reports `busy`. After an exchange the file swapped out is deleted only once it is proven to be the snapshot the edit was based on, or, after the swap-back, the run's own candidate; in every other case, including a read or exchange error, it is kept next to the config under a unique name `config.toml.ccl-hook-trust-sync-displaced.<pid>.<ns>` and the home's result names it (`kept`). The new file is written in full (short writes retried, errors abort) and synced before any exchange. Without an exchange primitive the run re-reads just before a plain atomic rename and reports the residual window. Residual risk (documented): a further writer landing between the two exchanges, a narrower window than the one between two Codex sessions.
- A7. An unreadable or unparsable config, a home without exactly one installed ccl-skills plugin directory, a fingerprint error (for every home sharing that bundle), or any other unexpected error skips that home with a reason; other homes still proceed. The hook path never blocks or delays session start and never prints to the session.
- A8. `status` (read-only) computes the fingerprint and shows consent, covered and discovered-but-uncovered homes, and per home `in-sync` (every ccl-skills entry matches the current fingerprint), `stale`, `no-approval`, `no-plugin` or `error:<reason>`, plus the last sync result. `--json` gives the same data as one object.
- A9. The fingerprint port is pinned by a vector over a synthetic tree, recorded against Codex 0.174.0, and the host smoke cross-checks the port against the value native Codex stored. A Codex change to the algorithm shows up as no matching source and zero writes (A4), not as a wrong copy.

## Design

One stdlib Python 3.11+ script, `hooks/codex-hook-trust-sync.py`, with `status`, `enable`, `disable` and `sync`.

- Consent: `${XDG_CONFIG_HOME:-~/.config}/ccl-skills/codex-hook-trust-sync.json` (`version`, `homes` as real paths, `enabled_at`), mode 600, written atomically. Lock: `${XDG_STATE_HOME:-~/.local/state}/ccl-skills/codex-hook-trust-sync.lock` (`flock`). Last result: `…/codex-hook-trust-sync.json` in the same state directory, counts and reasons only (no hashes, no file content).
- Discovery for `enable` and `status`: `$CODEX_HOME` or `~/.codex`, plus `~/.config/orca/codex-accounts/*/home` that contain a `config.toml`. `--home` replaces the discovered set.
- Plugin directory per home and marketplace: the single non-hidden directory under `<home>/plugins/cache/<market>/ccl-skills/`, for `<market>` `ccl-skills` and `ccl-skills-npm`; each marketplace is handled separately. Homes are grouped by its real path and the fingerprint is computed once per group. `sync` skips the fingerprint when every home in a group already holds identical ccl-skills entries (steady state: one TOML parse per home); `status` always computes it.
- Writer: locate the target tables by line scan, replace or insert the two assignment lines, append a new table for a missing key, then the A5 checks, then the A6 exchange.
- Trigger: `hooks/session-start.sh` starts `sync` detached (`python3 -I … sync --from-hook`, stdin/stdout/stderr on `/dev/null`) only when the consent file exists. It fires in every host session that runs ccl-skills hooks, including a Codex session in a home whose hooks are trusted, so a sibling home is updated at the next session start after one approval. No new hook entry is added, so the hook count and the Antigravity bridge inventory stay the same. `hooks/AGENTS.md` records the consent requirement, the personal-config reads and writes, and the silent degradation.

Rejected:

- Auto-approving a changed bundle with no prior approval: new code would run outside the sandbox with nobody having reviewed it, which the Codex prompt exists to prevent.
- Writing through `codex app-server config/batchWrite`: same unlocked read-modify-write as above, and starting an app-server for the target home runs that home's plugin refresh, which can reinstall the shared bundle and change the fingerprint being copied.
- Gating writes on a list of verified Codex versions: Codex ships several versions a week, so the feature would be off most of the time; an algorithm change already fails closed through A4.
- Pinning the marketplace to a commit: fewer prompts, but every approval still has to be repeated per home, and users who follow `main` (the documented install) get nothing.
- A separate SessionStart hook entry: changes the hook inventory, the bridge dispatch lists and their parity tests for no behavioral gain.

Follow-up PR, after the open `review_diff_orca.py` PRs land: the Orca review runner runs `sync` for the reviewer home before starting a Codex reviewer when consent exists, and otherwise skips that reviewer with the reason instead of waiting for the start deadline; reviewers also run in a dedicated folder workspace. That covers the reviewer path even when no session start follows an approval.

## Risk

Tags: `security-review` (copies an execution approval for code that runs outside the sandbox), `write-finality` (rewrites user config), hooks contract. Controls: opt-in with a frozen home list and a shared lock (A2, A3), copy-only with a fresh fingerprint check and no downgrade (A4), shape- and field-scoped edit (A5), exchange-based replace (A6). Threat model: a process running as the same user can already edit these files; the script defends against wrong copies, lost updates and corrupted writes, not against a hostile same-user writer. The macOS exchange (`renameatx_np`) is not exercised at runtime here; where it is missing or refused the run uses the re-read and plain rename path.

## Verification

| Layer | Decision | Evidence |
| --- | --- | --- |
| Unit | add | `hooks/test_codex_hook_trust_sync.py`: fingerprint vector and exclusions; consent absent; `enable` without `--yes`; realpath drift, symlinked and foreign-owned config skipped; `disable` and narrowing interleaved with an in-flight sync (lock + re-read); identical homes compute no fingerprint in `sync`; no matching source → zero writes; conflicting candidates skipped; matching target never downgraded; stale target updated with `enabled`, comments and other lines byte-identical; missing entry appended; missing final newline kept; inline table, dotted keys and literal strings → `unsupported-shape`; different plugin directories never mixed; uncovered home untouched; an external write placed between read and exchange → swapped back and `busy`; a read or swap-back error after the exchange → the swapped-out file kept under a unique name and reported, two failures leave two files; a short write followed by a full disk → config unchanged; `write_all` finishes after short writes; a home replaced by a link or another directory after it was read → `home-moved`, neither directory written; `status` text and JSON, including a group where every home holds the same stale value and a marketplace where one entry is stale |
| Integration | add | `hooks/test_session_start.sh` (every hook run under a disposable HOME and XDG config/state): consent absent → no sync process; consent present → detached run, session output byte-identical to the consent-absent run |
| Host smoke | run | Real Codex 0.174.0 on a private machine. Real configs are never written: the smoke copies one trusted and one stale home into a temporary directory, keeping only plugin, marketplace and `ccl-skills` trust tables, with `plugins` linked to the real shared plugin directory, and points XDG config and state at that directory. Before: native `hooks/list` (app-server) reports A `trusted` 20, B `modified` 20; the port fingerprint equals the value native Codex stored in A. `enable --yes`, then `hooks/session-start.sh` with no manual `sync`: the detached run reports `synced`, 1 write; native `hooks/list` then reports B `trusted` 20; B differs from its copy only in trust lines. The same run with a manual `sync` gives the same result |
| Manual | not run | A Codex process launching `session-start.sh` itself, and the absence of the review prompt in the TUI, were not exercised: that launch is existing behavior shared by every ccl-skills hook, and `hooks/list` `trusted` is the state the prompt reads |

## Plan review

Reviewer: codex (gpt-6.2-sol, Orca child session), packet `f005aca5…`, 7 findings. Dispositions:

| Finding | Disposition |
| --- | --- |
| P0 lost update between compare and rename | Accepted: Codex has no cross-process lock to join (edit.rs), so A6 uses an exchange with displaced-content check and swap-back, and documents the residual window |
| P1 revocation and home identity | Accepted: A2 frozen real paths and file checks, A3 shared lock and re-read |
| P1 stale declaration hash as source | Accepted: A4 never touches a target that already matches, and skips conflicting candidates |
| P1 trigger unproven | Accepted: host smoke exercises the real start without manual `sync`; reviewer-path sync in the follow-up PR |
| P2 other TOML shapes | Accepted: A5 native shape only, byte-identical untouched lines, shape tests |
| P2 status fast path | Accepted: A8 computes the fingerprint |
| P2 A9 overclaim | Partly: version recorded and native cross-check added; version gating rejected (see Rejected) |

## Code review

Round 1: codex (gpt-6.2-sol, Orca child session), packet `6f3f6b11…`, 5 findings, all accepted. Each fix has a test that turns red when the fix is undone (applied mutations, owning test differential).

| Finding | Disposition |
| --- | --- |
| P0 swapped-out file deleted when read-back or swap-back fails; fixed backup name overwritten | Fixed: deleted only when proven to be the read snapshot or the run's own candidate, otherwise kept under a unique name and reported (A6) |
| P0 short write committed as a truncated config | Fixed: `write_all` loops until every byte is written or raises |
| P0 home replaced by a link between read and write | Fixed: every write step uses one directory handle checked against the recorded device and inode (A2) |
| P1 session-start tests inherit the caller's HOME and XDG | Fixed: the suite exports disposable HOME and XDG config/state and checks it |
| P2 `status` reports `in-sync` when one entry of a marketplace is stale | Fixed: every entry must match (A8) |
