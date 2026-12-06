# Opt-in sync of ccl-skills hook trust across Codex homes

## Context

Codex asks the user to approve plugin hooks before they run, and keeps the approval per Codex home (`$CODEX_HOME/config.toml`, table `hooks.state."<plugin>@<market>:<file>:<event>:<group>:<handler>"`, fields `trusted_hash` and `trusted_content_hash`). A hook runs only while `trusted_hash` equals the current declaration hash and `trusted_content_hash` equals the current bundle fingerprint (`codex-rs/hooks/src/engine/plugin_trust.rs`). The fingerprint (`plugin_fingerprint.rs`) is a SHA-256 over the whole installed plugin directory: every entry name, type, size and content, `.git` included, excluding only `__pycache__`, `.venv`, `*.pyc` and `*.egg-info`.

Observed on one machine (private, sanitized):

- The Git marketplace install follows `main`. Each merge changes the bundle, so all 20 ccl-skills hooks turn `modified` together and the next interactive Codex start stops on "Hooks need review: 20 hooks are new or changed" until someone answers. `main` took 3–8 merges a day in the week before.
- Orca runs Codex with one `CODEX_HOME` per account (`~/.config/orca/codex-accounts/<id>/home`). On that machine those homes symlink `plugins` to the default home's `plugins`, so they execute the same files, but each keeps its own `config.toml`. One approval has to be repeated in every home. A Codex reviewer started by an orchestrator in a stale home waits on the prompt until its start deadline and fails.
- `hooks/list` through `codex app-server` (Codex 0.174.0) showed the same 20 hooks `trusted` in one home and `modified` in the other, with identical `trusted_hash` values and different `trusted_content_hash` values. A Python port of the fingerprint reproduced the trusted home's stored value byte for byte.
- Rechecked on the same machine on 2026-12-06 (Codex 0.174.0, Orca as a headless runtime): two account homes link `plugins` to the default home's, and each of the three homes holds a different `trusted_content_hash` for the 20 ccl-skills entries. Codex's `hooks/list`, run on copies of the three configs with the shared plugin link, reports one account home `trusted` and the default home and the other account home `modified`, 20 each.
- Codex's own config writer (`codex-rs/core/src/config/edit.rs`, `apply_blocking_to_resolved_file`) reads, edits in memory and replaces the file with `write_atomically`, with no cross-process lock. Concurrent Codex sessions already race on the same file; there is no lock a third writer could join.

How Orca 1.4.284 builds an account home (read from its bundled `codex-config-mirror` module and run against disposable homes):

- Before each launch with a non-default account, Orca regenerates the account home's `config.toml` from `~/.codex/config.toml`. For `hooks.state` it keeps every key the account home already holds and only adds the keys it lacks. Plugin approvals given inside an account home are not written back to `~/.codex`; Orca writes back only approvals of hooks declared in a home's `hooks.json`.
- Orca copies the plugin's `enabled` flag but not the plugin files, and that module creates no `plugins` link. An account home runs ccl-skills hooks only if its `plugins` already holds the plugin, as through the link on the machine above. A home with the config alone has no ccl-skills hooks, and `plugin/reconcile` installs nothing there.
- Consequence: when account homes share the default home's plugin directory, every ccl-skills update leaves them holding the old approval, which Orca keeps, so they prompt again. A simulation with Orca's own sync function and real Codex 0.174.0 showed exactly this: after Orca's sync the account home was `stale`; after `sync` it was `in-sync`; after Orca's next sync it stayed `in-sync`, with all 20 entries kept.
- Scope that follows: this sync helps only homes that run the same plugin files as a home where Codex trusts them. A home that installed its own copy of the plugin has a different bundle fingerprint (`.git` included), so nothing is copied and the result is `needs-approval`.

Alternatives checked against Codex 0.174.0 (source at tag `rust-v0.174.0` and real runs):

- Hook state is read only from the user layer and the session-flag layer (`codex-rs/hooks/src/config_rules.rs`, `hook_states_from_stack`). The system layer (`/etc/codex/config.toml`) and managed layers cannot hold a shared approval. Plugin hooks are never `managed`; only hooks declared in system, MDM or requirements layers are (`discovery.rs`).
- A launch-time session flag works without writing any file: `codex -c 'hooks.state={"<key>"={trusted_content_hash="…"}, …}'` made all 20 hooks `trusted` with `config.toml` unchanged. The per-key form `-c hooks.state."<key>".trusted_content_hash=…` does not work, because the flag parser splits the key at the dot in `hooks.json`. This path removes the residual windows, but only a launcher that controls Codex's arguments can use it.
- `--dangerously-bypass-hook-trust` skips trust and the startup review for every hook of every plugin in that run, so it fits only automation whose hook sources are already vetted.
- Codex has no app-server request that approves a hook, and `config/batchWrite` offers only `expectedVersion` as a precondition.
- Upstream tracks the general problem as openai/codex issue 58011 (open): trust is isolated per `CODEX_HOME`, and there is no supported way to seed it.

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

- A1. Nothing changes for a user who has not opted in. Without the consent file the hook path exits before reading any Codex home or starting Codex, and `sync` reports `disabled` and writes nothing.
- A2. `enable` is explicit and non-interactive: it prints the homes it will cover as canonical real paths and refuses without `--yes`. The consent file stores those real paths. A home outside the list is never read by Codex or written, even if discovered later; a listed home whose path no longer resolves to the stored real path, or whose `config.toml` is a symlink, not a regular file, or not owned by the current user, is skipped with a reason. Before Codex starts for the target, and again inside the write session right before the write, consent, the path, file type and owner are checked, and Codex's base user layer must name `<home>/config.toml`, otherwise `home-moved`. A same-user process that relinks the directory between that check and Codex opening the file is outside the threat model (Risk). `disable` removes the consent file and leaves existing approvals as they are.
- A3. `enable`, `disable` and `sync` share one lock next to the consent file, so every process acting on one consent list takes the same lock whatever its state directory. `sync` re-reads the consent file under that lock immediately before each home's write, so a `disable` or a narrowed `enable` that returned before the write is honored.
- A4. Codex judges, the script only copies. For each consented home Codex reports every ccl-skills plugin hook's `trustStatus` and `currentHash` (`hooks/list`) and the base user layer's values (`config/read`); `config/read` runs on both sides of `hooks/list` and must return the same version, so the judgment and the values describe one file (both requests re-read the file on every call, verified on Codex 0.174.0), otherwise `busy`. A value is a source only where Codex reports the hook `trusted`; a target is a listed home where the same key is `modified` or `untrusted` with the same `currentHash` (same declaration and bundle). A trusted target is never touched, so a valid approval cannot be replaced. Disagreeing sources for one key and hash copy nothing and are reported. If no home holds a trusted value, nothing is written. Inside the write session, right before the write, every source home must still be listed and its file must still be readable and hold the copied values, otherwise `source-changed`.
- A5. Codex writes. The write is one `config/batchWrite` upserting only `trusted_hash` and `trusted_content_hash` of the target's ccl-skills keys into `hooks.state`, with the `expectedVersion` of a snapshot taken in the same session (A4); only keys that snapshot still reports `modified` or `untrusted` with the planned `currentHash` are written, so a target that became trusted again, even with an unchanged file, is left alone (`busy`). Codex refuses a file changed since that read (`configVersionConflict` → `busy`, nothing written). File format, atomic replace, permissions and Codex's own trust bookkeeping are Codex's. Right before the write, after the rechecks, the same session's `hooks/list` must still report every key to be written `modified` or `untrusted` with the planned `currentHash`, otherwise `busy`: a bundle that changed back to one the target already trusts leaves `config.toml` and its version unchanged, so only Codex's judgment shows it. A home is written only when every key planned for it is still eligible; if any dropped out the result is `busy` and nothing is written, so a partial copy cannot read as done. After the write the same session's `hooks/list` must report every copied key `trusted` with its planned `currentHash` (`updated`, or `updated-needs-approval` when that newest view still shows another ccl-skills hook unapproved); otherwise the result is `written-untrusted` (the target was not trusted before, so no valid approval was replaced); if that confirmation fails the result is `written-unconfirmed`, still counted as a write. A write that was sent but got no answer (timeout, exit, malformed reply) is `write-unknown`: Codex may have committed it, so it is neither retried nor counted as refused, and the next sync re-judges the home. Residual risk, accepted by the user on 2026-12-04: Codex's own window between its version check and its rename, where a concurrent Codex write to the same `config.toml` can be lost, the same window two Codex sessions already share.
- A6. Codex runs bounded. One `codex app-server` per home and step, started from `PATH` (resolved to an absolute path before the working directory changes to the home) with `CODEX_HOME` set to the home, in its own process group, which gets SIGTERM, then SIGKILL after at most 5 s even when the server itself already exited (where `os.waitid` is missing, as on macOS, the leader is reaped first and the group is killed right after); each request, sending included, has one deadline. A missing `codex` skips with `codex-unavailable`; a refusal, timeout or exit skips with `codex-<reason>`; a `hooks/list` answer is read only when it has exactly one entry for the requested home, no load `errors` (`codex-hook-errors`), and every ccl-skills row whole and consistent: key prefix and `pluginId` agree, no duplicate key, `trustStatus` one of Codex's `trusted`, `managed`, `modified`, `untrusted` (`managed` needs no approval) and a `currentHash`; anything else is `codex-bad-response`, never read as "no ccl-skills hooks". SIGTERM or SIGHUP to the sync becomes `SystemExit`, which unwinds open sessions; both signals are held while a session launches (the server starts with them unblocked) and while it closes, so neither a launch nor a cleanup is cut short. When every listed home holds identical ccl-skills entries no Codex process starts (steady state: one TOML parse per home).
- A7. Any other failure in one home skips that home with a reason; other homes still proceed. The overall status is `incomplete` whenever a home was skipped or busy, sources conflicted, or a planned home ended in anything but `updated` (`written-untrusted`, `written-unconfirmed`, `write-unknown`); `incomplete` outranks `synced`, and the write count is kept. A home with hooks Codex does not trust and no copy covers (no trusted source for its bundle) is `needs-approval`, and so is the overall status when no home is incomplete: only the user's own approval can fix it, so it is reported, never `in-sync`. Precedence: `incomplete`, `needs-approval`, `synced`, `in-sync`. An unreadable consent file is `consent-invalid` and recorded. A run terminated by a signal records `interrupted`, with `interrupted` on the home whose write was in progress, so the last result never keeps claiming the previous run. `no-difference` (every listed home holds the same entries, no Codex started) claims nothing about trust; `status` is the command that asks Codex. A manual `sync` exits 1 for `incomplete`, `consent-invalid` or a held lock, 0 otherwise (`needs-approval` is 0: the sync did all it can). The hook path never blocks or delays session start and never prints to the session.
- A8. `status` shows consent, covered and discovered-but-uncovered homes. A discovered home that is neither covered nor named with `--home` is shown `not-inspected` and no Codex starts there (A2); naming a home with `--home` is the explicit request to inspect it. Per inspected home it shows Codex's view: `in-sync` (every ccl-skills hook trusted), `stale`, `no-approval`, `no-plugin`, `unknown:codex-unavailable` or `error:<reason>`, plus the last sync result without hashes. It never writes `config.toml`. `--json` gives the same data as one object.
- A9. The script holds no copy of Codex's trust algorithm, so a change to it cannot produce a wrong copy: Codex decides both the source and the result. The host smoke runs the round trip against real Codex.

## Design

One stdlib Python 3.11+ script, `hooks/codex-hook-trust-sync.py`, with `status`, `enable`, `disable` and `sync`.

- Consent: `${XDG_CONFIG_HOME:-~/.config}/ccl-skills/codex-hook-trust-sync.json` (`version`, `homes` as real paths, `enabled_at`), mode 600, written atomically. Lock: `codex-hook-trust-sync.lock` in the same directory (`flock`). Last result: `${XDG_STATE_HOME:-~/.local/state}/ccl-skills/codex-hook-trust-sync.last.json` (a distinct name, so equal XDG roots cannot collide with the consent file), counts and reasons only (no hashes, no file content).
- Discovery for `enable` and `status`: `$CODEX_HOME` or `~/.codex`, plus `~/.config/orca/codex-accounts/*/home` that contain a `config.toml`. `--home` replaces the discovered set.
- `sync`: parse each listed `config.toml` for its ccl-skills entries; if all are identical, stop. Otherwise, per home, one app-server session for `hooks/list` and `config/read`; plan the copies (A4); per target, recheck consent, sources and path, then one session for `config/read`, `config/batchWrite` and `hooks/list` (A5).
- Codex protocol (0.174.0, `codex app-server generate-json-schema`): `initialize`, `initialized`, `hooks/list {cwds}` → `data[].hooks[]` with `key`, `pluginId`, `trustStatus`, `currentHash`; `config/read {includeLayers, cwd}` → `layers[]` with `name {type: "user", file, profile}`, `version`, `config`; `config/batchWrite {edits: [{keyPath, mergeStrategy: "upsert", value}], expectedVersion, filePath}`.
- Trigger: `hooks/session-start.sh` starts `sync` detached (`python3 -I … sync --from-hook`, stdin/stdout/stderr on `/dev/null`) only when the consent file exists. It fires in every host session that runs ccl-skills hooks, including a Codex session in a home whose hooks are trusted, so a sibling home is updated at the next session start after one approval. No new hook entry is added, so the hook count and the Antigravity bridge inventory stay the same. `hooks/AGENTS.md` records the consent requirement, the personal-config reads, the Codex-only writes and the silent degradation.

Rejected:

- Auto-approving a changed bundle with no prior approval: new code would run outside the sandbox with nobody having reviewed it, which the Codex prompt exists to prevent.
- Rewriting `config.toml` directly (the first implementation: a Python port of the plugin fingerprint, a line-scoped TOML edit and an atomic exchange with swap-back). Three review rounds each found new ways for that writer to lose or expose a concurrent writer's file: a lost update between compare and rename, the swapped-out file deleted on a read-back error, a short write, a home swapped after it was read, an interrupt after the exchange, the plain-rename fallback, a permission rollback, and a hidden file left by a crash. Each fix re-created the same class on a new path, because the script was re-implementing a writer Codex already owns. Codex's own writer has the same check-then-rename window between two Codex sessions, but adds `expectedVersion`, its own format and permission handling and its own trust bookkeeping, and the result is then judged by Codex.
- The earlier objection to `config/batchWrite`, that starting an app-server can refresh the shared bundle while copying, no longer holds: nothing computed outside Codex is copied, and the write is followed by Codex's own judgment, so a bundle that changed in between gives `written-untrusted` on a home that was not trusted anyway.
- Gating writes on a list of verified Codex versions: Codex ships several versions a week, so the feature would be off most of the time; a protocol change fails as `codex-<reason>` and writes nothing.
- Pinning the marketplace to a commit: fewer prompts, but every approval still has to be repeated per home, and users who follow `main` (the documented install) get nothing.
- A separate SessionStart hook entry: changes the hook inventory, the bridge dispatch lists and their parity tests for no behavioral gain.

Follow-up PR, after the open `review_diff_orca.py` PRs land: the Orca review runner runs `sync` for the reviewer home before starting a Codex reviewer when consent exists, and otherwise skips that reviewer with the reason instead of waiting for the start deadline; reviewers also run in a dedicated folder workspace. That covers the reviewer path even when no session start follows an approval.

## Risk

Tags: `security-review` (copies an execution approval for code that runs outside the sandbox), `write-finality` (rewrites user config), hooks contract. Controls: opt-in with a frozen home list and a shared lock (A2, A3), Codex-judged sources and targets with rechecks before writing (A4), Codex-owned versioned write confirmed by Codex (A5), bounded Codex processes (A6). Starting `codex app-server` in a home is what a Codex start does there; it may update that home's Codex state databases, as any Codex session does. Threat model: a process running as the same user can already edit these files; the script defends against wrong copies, lost updates outside Codex's own write window (A5) and writes outside consent, not against a hostile same-user writer. Residual risk (Method checkpoint after round 7): a plugin rollback between Codex's last judgment of the target and its write can replace an approval for the rolled-back bundle; the consequence is one extra approval prompt, never trust Codex did not judge.

## Verification

| Layer | Decision | Evidence |
| --- | --- | --- |
| Unit | add | `hooks/test_codex_hook_trust_sync.py` against a fake `codex` executable that speaks the app-server JSON-RPC and judges trust by declaration and bundle: no consent → no Codex start; `enable` without `--yes`; realpath drift, symlinked and foreign-owned config skipped; home replaced by a link before the write and Codex naming another config file → `home-moved`, nothing written; consent withdrawn or narrowed before the write; lock held under another state directory; copy through Codex writes only the two fields of ccl-skills keys and keeps other tables; missing entry added, other plugins untouched; no trusted source → nothing written; conflicting sources; trusted target untouched; different bundles never mixed; npm marketplace; uncovered home never started; source revoked after planning, during the target session or no longer readable → `source-changed`; source edited between the trust judgment and the value read → skipped; home relinked during the target session → `home-moved`; target trusted again with an unchanged file → `busy`, nothing written; target on another bundle at write time, or trusted on the same bundle → `busy`, nothing written; consent withdrawn inside the write session honored; overall status `incomplete` with conflicts or skipped homes; manual `sync` with a held lock exits 1; a server request sharing an id is not taken as the answer; group stopped without `os.waitid`, `close()` idempotent; target value changed but still untrusted → written against its new version, other settings kept; failed confirmation → `written-unconfirmed`; copy Codex does not trust → `written-untrusted`; file changed before the write → refused, `busy`; identical homes start no Codex; no usable home → `incomplete`; missing, hanging and exiting Codex bounded; app-server process group stopped, including a member that ignores SIGTERM; send to a server that stops reading is bounded; equal XDG roots keep consent; unparsable and failing homes skipped alone; `status` states and last result |
| Integration | add | `hooks/test_session_start.sh` (every hook run under a disposable HOME and XDG config/state; a `python3` stand-in records and holds the sync start): consent absent → no start; consent present → exactly one start and the hook returns before it finishes; the released run updates the stale home through the fake Codex; session output byte-identical to the consent-absent run |
| Mutation | run | Each protecting predicate removed in a copy turns its owning test red with the unmutated control green (`evidence/mutation-redesign.txt` in the task record) |
| Host smoke | run | Real Codex 0.174.0 on a private machine, minimal copies of one trusted and one stale home (plugin, marketplace and ccl-skills trust tables only; `plugins` linked to the real shared plugin directory; XDG config and state in the temporary directory): before, native `hooks/list` reports A `trusted` 20 and B `modified` 20; `enable --yes`, then `hooks/session-start.sh` with no manual `sync`; after, B `trusted` 20 and B differs from its copy only in trust fields and Codex's own table header |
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

Round 2 (challenge on the round-1 fixes): codex, 4 P0, 3 P1, 2 P2. The P0 and P1 findings were again writer races in the script's own rewrite of `config.toml`: an interrupt after the exchange deleting the other writer's file, the plain-rename fallback overwriting a concurrent write, a permission rollback, the lock and the consent file in different directories, a home moved after its directory handle was opened, a crash leaving the concurrent version in a hidden file, and a source approval revoked after planning.

Decision: with three rounds raising the same class, the direct writer was replaced instead of patched again (see Rejected). Codex now judges and writes through `codex app-server` (A4, A5); the lock moved next to the consent file (A3); sources are re-read right before each write (A4).

| Finding | Disposition |
| --- | --- |
| P0 interrupt after exchange; P0 rename fallback; P0 permission rollback; P1 hidden file after crash | Removed with the direct writer: the script no longer creates, swaps or deletes config files |
| P0 lock under XDG state, consent under XDG config | Fixed: the lock lives next to the consent file (A3) |
| P1 home moved after the directory handle was opened | Fixed: realpath checked before the write and Codex's base user layer must name `<home>/config.toml` (A2) |
| P1 source revoked after planning | Fixed: each source is re-read and must still hold the copied values (A4) |
| P2 session-start tests only observe the effect | Fixed: a `python3` stand-in counts starts and holds the sync, so the test checks one start, no start without consent, and that the hook returns first |
| P2 test runs write `hooks/__pycache__` into the checkout | Fixed: the unit test sets `sys.dont_write_bytecode` and the shell test calls Python with `-B` |

Round 3 (review of the app-server design): codex, 3 P0, 4 P1, 2 P2. All but one were windows between a check and the write, or process handling, and were fixed; each fix has a test that turns red when it is undone (`evidence/mutation-r3.txt` in the task record).

| Finding | Disposition |
| --- | --- |
| P0 source revoked while the target session starts | Fixed: sources, consent and the target path are rechecked inside the write session, right before the write (A2, A4) |
| P0 home relinked after the target's `config/read` | Narrowed: the recheck moved inside the write session; the remaining window needs a same-user process relinking the directory, outside the threat model (Risk) |
| P0 Codex's own window between version check and rename | Accepted by the user on 2026-12-04 as residual risk (A5); passing trust with `-c hooks.state=…` at launch writes nothing and Codex honors it, but the orchestrator cannot pass Codex arguments yet |
| P1 source values read after the trust judgment | Fixed: `config/read` on both sides of `hooks/list` must return one version (A4) |
| P1 target trusted again with an unchanged file | Fixed: the write session re-judges the target and writes only keys still `modified` or `untrusted` with the planned `currentHash` (A5) |
| P1 send blocks when the server stops reading | Fixed: non-blocking writes under the request deadline (A6) |
| P1 group members ignoring SIGTERM survive | Fixed: SIGKILL to the group after the grace period even when the leader exited; the leader is left unreaped until then so its pid keeps naming the group (A6) |
| P2 equal XDG roots make the result overwrite consent | Fixed: the result file is `codex-hook-trust-sync.last.json` |
| P2 a failed confirmation hides a successful write | Fixed: `written-unconfirmed`, counted as a write (A5) |

Round 4 (challenge on the round-3 fixes): the Codex reviewer stopped at Codex's own "Hooks need review" prompt in the orchestrator's account home, the stall this change addresses; the prompt was left for the user and the challenge ran on gemini (gemini-4-neon): 5 P1, 2 P2, all accepted and fixed with a test that turns red when the fix is undone (`evidence/mutation-r5.txt` in the task record).

| Finding | Disposition |
| --- | --- |
| P1 `os.waitid` missing on macOS breaks `close()`; `close()` not idempotent | Fixed: `HAVE_WAITID` fallback reaps then kills the group; `close()` runs once and always reaps (A6) |
| P1 Codex started in the target before the rechecks | Fixed: consent, sources and path are checked before Codex starts for the target and again in the session (A2) |
| P1 overall status `in-sync` despite conflicts or skipped homes | Fixed: `incomplete` (A7) |
| P1 status and `currentHash` conditions not independently tested | Fixed: one test per condition, plus consent withdrawn inside the session |
| P1 SIGTERM-ignoring test child raced its own setup; only the last pid checked | Fixed: `SIG_IGN` set before exec; every pid recorded and checked |
| P2 manual `sync` with a held lock exited 0 | Fixed: exits 1 (A7) |
| P2 a non-Codex error during confirmation hid a write; a server request sharing an id was taken as the answer | Fixed: `written-unconfirmed` for any confirmation failure; responses carrying `method` are skipped |

After this fifth round with blocking findings the external review loop stopped, as the delivery rules require for high-risk changes. Across the rounds the findings were windows between a check and the write and process-handling gaps, never a wrong copy source; the design (Codex judges and writes, one snapshot per decision, rechecks right before the write) is kept, and the remaining window is Codex's own, accepted by the user. Any further external review is the user's decision.

## Handover round (2026-12-06)

The pull request changed hands with authority to finish it on this branch, which settles the further-review question the previous paragraph left open. Current `main` was merged into the branch without conflicts; both suites stayed green. CI `repository-gates` failed only on `review_evidence_missing`: the five earlier rounds ran as Orca child sessions, and the evidence gate does not count Orca-hosted results. This round runs the review on the local controller and commits its result.

Extraction charter for this round:

| Field | Answer |
| --- | --- |
| Purpose | Land the trust sync with a recorded local review, and close the round-6 findings that are real, so that sibling Codex homes stop prompting without the sync ever reporting more than it did. |
| Scope | In: `hooks/codex-hook-trust-sync.py`, its test, `hooks/AGENTS.md`, `scripts/select-affected-tests.py`, this spec and its `evidence/`. Out: unchanged from the original charter (no `SKILL.md` or routing surface, review runner follow-up, other plugins). No iterative-program watermark applies. |
| Depth | Generator/tooling change: deterministic script fixes with RED tests; no skill rule text. |
| Result classification | `failure/correction`: the round-6 review (codex, local controller) returned 5 P1 and 4 P2 against the rebased candidate; CI failed on missing review evidence. |
| Matching analysis | Per-finding verification against the code below (Round 6 table); the common cause of the code findings is that the result reporting and the read-only boundary were judged per path, not end to end (`status` launching Codex in unlisted homes contradicts A2; `synced` outranking a skipped home contradicts A7). |
| Failure mode or success boundary | A weak fix would hide an unknown write outcome, keep reporting `synced` while a sibling still prompts, launch Codex in a home the user never listed, or start a Codex binary other than the one found on `PATH`. |
| Lifecycle impact | Implementation and review only, as in the original charter. |
| Evidence plan | Produced artifacts first: the round-6 controller result (`evidence/round1-review.json`), the CI log of the failed run, the rebased test runs. Then primary source: the script and its tests on the rebased branch, real Codex 0.174.0 for the host smoke. |
| Completion standard | New RED tests turn green; both suites, `make test-repo-gates` and `check-ccl-skills.sh` (with the private audit) pass on the final candidate; local review and challenge results committed under `evidence/`; real-Codex smoke recorded; CI green. |

### Round 6 review (local controller)

Reviewer: codex through `review_gate.sh` (local host, tracked chain, risk tags `security-review` and `write-finality`), packet `519b5b4535f7…`, result `evidence/round1-review.json`: 5 P1, 4 P2. Each code fix has a new test that was RED before the fix, and a mutation that undoes the fix in a copy turns that test red again with the unmutated control green.

| Finding | Disposition |
| --- | --- |
| P1 a bundle that reverts after the in-session snapshot lets the write replace the target's own valid approval (config version unchanged) | Fixed: Codex re-judges the target right before the write, after the rechecks; a key no longer `modified`/`untrusted` with the planned `currentHash` gives `busy` (A5). Test: `test_target_trusted_again_inside_the_write_session_is_not_overwritten`. The remaining window is the one RPC between that judgment and Codex's own write, the same class as the accepted A5 residual |
| P1 a relative `PATH` hit is resolved against the home after `cwd` changes | Fixed: `find_codex` returns an absolute path (A6). Test: `test_relative_path_entry_runs_the_codex_the_parent_found` |
| P1 a write committed without an answer is reported as a skip with zero writes | Fixed: transport failures raise `CodexNoAnswer`; after the write was sent the result is `write-unknown`, not retried, status `incomplete` (A5, A7). Test: `test_write_committed_without_an_answer_is_reported_unresolved` (the fake commits, then exits) |
| P1 the fake defines `currentHash`; no candidate-bound real-Codex evidence for different bundles, unrelated state or stale versions | Fixed by evidence: real-Codex smoke on this candidate below, with a same-bundle home, a different-bundle home, unrelated entries and a stale-version write |
| P1 no checked-in review evidence or candidate-bound validation | Addressed in steps: this round's result is committed as `evidence/round1-review.json` (historical: it reviewed the pre-fix candidate); the final candidate's validation and the last external pass are recorded under Final validation |
| P2 `status` starts Codex in discovered homes outside consent | Fixed: such homes are `not-inspected` unless named with `--home` (A2, A8). Test: `test_status_starts_no_codex_in_a_discovered_uncovered_home` |
| P2 one write makes the status `synced` despite skipped, conflicting or unconfirmed homes; manual `sync` exits 0 | Fixed: `incomplete` outranks `synced`; manual `sync` exits 1 on `incomplete` (A7). Test: `test_a_write_next_to_a_skipped_home_is_incomplete_not_synced`; the shared `sync()` helper now asserts the exit code of every manual sync in the suite |
| P2 `hooks/AGENTS.md` says a held lock is recorded in the last-result file | Fixed: the contract says a contending hook run leaves the last completed result in place |
| P2 a change to the unit test file does not select `test_session_start.sh`, which imports its fake | Fixed: `scripts/select-affected-tests.py` maps it to both suites |

### Round 7 challenge (local controller)

Reviewer: codex through `review_gate.sh`, tracked chain index 2, on the round-6 fixes (commit `1d897b46`), packet `3556e8e3bc82…`, result `evidence/round2-challenge.json`: 4 P1, 3 P2. New tests were RED before the fixes; a mutation undoing each fix turns its test red with the control green.

| Finding | Disposition |
| --- | --- |
| P1 a bundle rollback between the final `hooks/list` reply and `config/batchWrite` still replaces the target's own approval | Not patched further; see Method checkpoint. Bounded consequence: the target was not trusted at the final judgment, the copy never grants trust Codex did not judge, and the worst case is one extra approval prompt after a plugin rollback inside one RPC. Codex offers no write conditioned on trust state, so a further check only moves the window. Recorded as residual risk next to the A5 one, for the user's acceptance at merge |
| P1 a directory replaced at the same path inherits consent | Not adopted: consent is per real path by design (A2); a home re-created at a consented path (for example a reinstalled `~/.codex`) is still the home the user listed, and it can only receive values Codex judges valid for the same bundle it runs. Binding directory identity would refuse that legitimate case and add no protection against the same-user writer the threat model excludes |
| P1 SIGTERM to the sync leaves its app-server (own session) running | Fixed: SIGTERM and SIGHUP raise `SystemExit`, so open sessions close and stop their group (A6). Test: `test_terminated_helper_stops_its_app_server` (real subprocess, server blocked in a request) |
| P2 one planned key dropping out leaves the other copied and the home `updated`; confirmation ignores the planned hash | Fixed: all planned keys or none (`busy`), and confirmation requires `trusted` with the planned `currentHash` (A5). Tests: `test_a_planned_key_that_drops_out_blocks_the_home`, `test_confirmation_requires_the_planned_hash` |
| P2 an empty or malformed `hooks/list` answer reads as "no ccl-skills hooks" | Fixed: refused as `bad-response` (A6). Test: `test_incomplete_hooks_list_answers_are_refused` |
| P2 a stale home without a source is reported `in-sync`/`synced`; invalid consent exits 0 unrecorded | Fixed: `needs-approval` per home and overall; `consent-invalid` is recorded and exits 1 (A7). Tests: `test_a_stale_home_without_a_source_is_not_reported_in_sync`, `test_invalid_consent_fails_a_manual_sync_and_is_recorded`; two existing tests now expect `needs-approval` |
| P1 the round-6 evidence row claimed final-candidate validation | Fixed: that row now points to Final validation below; the committed results are labelled with the candidate they reviewed |

### Method checkpoint after round 7

Seven review rounds on this change returned blocking findings (five before the handover, two after), past the five-round limit for high-risk work, so the method was re-examined before any further fix.

- What recurred: (a) windows between a check and Codex's write (rounds 3, 4, 6, 7). Each fix narrowed one window and the next round found the remaining one, because Codex has no write conditioned on trust state, only on the file version. (b) Result reporting that claimed more than happened (rounds 4, 6, 7). (c) Process lifecycle under failure (rounds 3, 4, 7).
- Root cause of (a): the only atomic precondition Codex offers is `expectedVersion`, and a plugin change does not change the file. No client-side check can close that; it can only move the window. Every remaining window has the same bounded consequence: an approval for a bundle that was not current at the last judgment may be replaced, so the user sees one prompt they would otherwise have avoided. No path grants trust Codex did not judge, and none writes outside consent.
- Decision: keep the design (Codex judges and writes); stop adding window checks; record (a) as residual risk for the user's acceptance at merge. Fix (b) and (c), which are deterministic and testable, and treat any further report-or-lifecycle gap the same way. The simpler alternatives were rejected again for the same reasons as before: filling only absent entries removes the main use case (every update leaves existing, stale entries), and direct `config.toml` writes were the abandoned first design.
- What would change this decision: a Codex API that writes conditioned on trust state or bundle identity (then bind the write to it), or field reports of approvals lost to the window. For Orca users, the sync becomes unnecessary if Orca refreshes stale shared plugin approvals from `~/.codex` when it regenerates an account home (Context). For a launcher that controls Codex's arguments, the session-flag form in Context avoids writing at all.

### Delta review over the round-7 fixes (last external pass)

Reviewer: codex through `review_diff.py` (local host), diff `1d897b46..816f5086`, result `evidence/round3-delta-review.json`: 1 P1, 10 P2, 3 P3. An earlier attempt was inconclusive (`candidate_changed`: the evidence `AGENTS.md` was added while it ran) and is not counted. This was the last external review; each finding below was settled with a test that was RED before its fix (a mutation undoing the fix turns it red again, control green) or with the cited requirement.

| Finding | Disposition |
| --- | --- |
| P1 termination during a normal `close()` skips the group's SIGKILL | Fixed: `close()` holds SIGTERM/SIGHUP until cleanup ends, then delivers them. Test: `test_termination_during_close_still_kills_the_group` |
| P2 termination between `Popen` and the cleanup `try` leaks the server | Fixed: both signals are held from before the launch until inside the cleanup `try`; the server starts with them unblocked. Test: `test_termination_right_after_launch_still_stops_the_server` |
| P2 an interrupted write leaves the previous result recorded | Fixed: `interrupted` is recorded, on the run and on the home being written. Test: `test_an_interrupted_write_is_recorded` |
| P2 `hooks/list` for another cwd, or with load errors, passes | Fixed: exactly one entry for the requested home and no `errors` (verified against real Codex 0.174.0: `cwd` equals the requested home, `errors` empty). Test: `test_incomplete_hooks_list_answers_are_refused` |
| P2 contradictory, duplicate or unknown-status ccl-skills rows pass | Fixed: refused; `managed` (Codex schema `HookTrustStatus`) is accepted and needs no approval. Same test |
| P2 a target with a copied hook and an uncovered one reports `updated` | Fixed: `updated-needs-approval`, judged from the post-write view. Test: `test_a_home_left_with_an_uncovered_hook_after_its_copy_needs_approval`. A separate pre-write check was tried and removed: its mutation survived, because the post-write view already covers the case |
| P2 a hook that appears during the write session is ignored | Fixed by the same post-write check. Test: `test_a_hook_that_appears_during_the_write_session_is_reported` |
| P2 the equal-tables shortcut reports `no-difference` while a home on another bundle still needs approval | Not adopted: A6 requires that identical entries start no Codex (the per-session-start cost), and with identical entries nothing can be copied. A7 now states that `no-difference` claims nothing about trust and `status` asks Codex |
| P2 the smoke copies could follow a symlink into the installed plugin | Fixed: `cp -RL` makes independent copies |
| P2 the smoke printed instead of asserting statuses, the steady state and preserved settings | Fixed: every row of Final validation is an assertion in `evidence/real-codex-smoke.sh` |
| P2 Final validation was referenced but missing; the smoke could label a dirty checkout | Fixed: the section below; the smoke refuses an uncommitted checkout |
| P3 a relative work directory breaks the smoke's plugin links | Fixed: the work directory is made absolute |
| P3 the smoke's import could write bytecode into the checkout | Fixed: `-B` and `PYTHONDONTWRITEBYTECODE` |
| P3 the termination test could leak its server on failure | Fixed: the test kills the server's whole group in `finally` |

### Final validation

Candidate `44ea1007` (clean checkout). The commit after it touches only documentation: this section, wording in this spec, and the README paragraph.

| Layer | Command | Result |
| --- | --- | --- |
| Unit | `python3 hooks/test_codex_hook_trust_sync.py` | 64 tests OK |
| Integration | `bash hooks/test_session_start.sh` | 44 passed, 0 failed |
| Mutation | each fix of rounds 6, 7 and the delta undone in a copy, owning test run | every mutation RED, unmutated control green |
| Host smoke | `specs/codex-hook-trust-sync/evidence/real-codex-smoke.sh` with real Codex 0.174.0 | `smoke_ok`; status before A `in-sync`, B `stale`, C `stale`; `session-start.sh` alone gives `needs-approval`, 1 write (A `unchanged`, B `updated`, C `needs-approval`); status after A and B `in-sync`, C `stale`; the steady-state manual sync writes nothing and leaves B byte-identical; B changed only the two trust fields of 20 ccl-skills entries, mode 600; C byte-identical; a stale `expectedVersion` refused `configVersionConflict` |
| Repository gates | `make -k test-repo-gates` with `CCL_SKILL_BASE_REF=origin/main` | `repo_gates_ok: 39 suites`; the only failures are two `eval` permission assertions caused by this host's umask 0077. The same two modules pass (94 tests OK) from a `git archive` of the candidate extracted and run under umask 022, as CI checks out |
| CI repository-gates steps | `check_review_evidence_present.py --base origin/main`, `scripts/test_check_skill_count.py`, `scripts/check-skill-count.py` | `review_evidence_present_ok: 2 review, 1 challenge`; OK; `skill_count_ok` |
| R0 | `check-ccl-skills.sh` with the private alias audit | `ccl_skill_check_clean_ok` |

Open for the user at merge: the residual check-to-write window (Method checkpoint after round 7), alongside the A5 residual accepted on 2026-12-04.
