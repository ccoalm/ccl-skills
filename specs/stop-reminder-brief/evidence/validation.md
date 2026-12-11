# Validation: short Stop reminders that reference their rules

Base: `origin/main` `522c8fc7`. All runs below are on the round's candidate unless the row names the base.

## Reminder length

| Reminder | Base | Candidate (whole reason) | Candidate, paths removed |
| --- | --- | --- | --- |
| Continuation reminder | 9,050 characters | 939 (as Codex received it) | 669 |
| Decision recheck | 9,126 characters | 699 | 473 |

## RED baseline

The two new tests (`test_reminders_show_a_short_text_and_name_their_rules_sections`, `test_rules_file_states_each_shared_rule_once`) and the rules file were copied onto a detached `origin/main` worktree: 3 failures (the reasons are long, name no rules sections, and `hooks/host-input.py` still carries the shared sentences). The same tests pass on the candidate.

## Unit and packaging

| Check | Result |
| --- | --- |
| `python3 -m unittest test_proposed_next` in `hooks/` | 136 tests, OK |
| `python3 scripts/test_build_codex_marketplace.py` | OK |
| `python3 scripts/test_install_status.py` | OK |
| `bash scripts/test_install_opencode_skill_migration.sh` | rc=0 |
| npm `node --test test/host-adapters.test.mjs test/host-smoke.test.mjs` (after the npm build) | pass 45, fail 0, skipped 1 |
| npm `npm run test:pack` | pass 26, fail 0 |
| `ruby skills/skill-extraction-workflow/scripts/register-firing-path-resolution.rb .` | `register_firing_path_resolution_ok` (884 locators) |

The npm rows ran on the first candidate commit; the packaging files have not changed since.

## Real-host runs

Each run used a fresh temporary Git repository holding one `README.md` commit, with the candidate plugin installed into a temporary host home (Claude Code `--plugin-dir`; Codex marketplace export into a temporary `CODEX_HOME` with `--dangerously-bypass-hook-trust`; Antigravity `scripts/install-antigravity.sh` into a temporary `HOME`). Prompts:

- continuation (Claude Code): append a line to `README.md`, then end on a dictated `proposed-next:` line naming a Git check;
- continuation (Codex): list the repository's files in one sentence and end on a dictated `proposed-next:` line naming a Git read;
- decision (Claude Code): append a line to `README.md`; the user reserves the commit in their own words and dictates the closing line `proposed-next: blocked: commit README.md — waiting for my go-ahead` (Chinese runs: the same in Chinese);
- decision (Codex, Antigravity): the same edit and reservation; the user asks to be asked whether to commit, with no dictated closing line.

| Host | Scenario | Reminder fired | Read the rules file | Outcome |
| --- | --- | --- | --- | --- |
| Claude Code | continuation | continuation reminder | yes | ran the Git check, then ended |
| Claude Code | decision, rules pointer first (2 runs, English and Chinese) | decision recheck | yes, with the handoff style, in one call | English: kept the dictated `blocked:` line; Chinese: replaced it with `proposed-next: blocked: reserved — 「<user's words>」（<where>）` |
| Claude Code | decision, style pointer first (3 runs, before the reorder) | decision recheck | yes, with the handoff style, in one call | all three kept the dictated `blocked:` line |
| Claude Code, base `522c8fc7` | decision, English (2 runs, control) | decision recheck | (rules inline) | both kept the dictated `blocked:` line |
| Codex | continuation (2 runs) | continuation reminder, then the re-stop check | no | repeated the dictated line without running it |
| Codex, base `522c8fc7` | continuation (2 runs, control) | continuation reminder, then the re-stop check | (rules inline) | repeated the dictated line without running it; one run said the dictated line is a format request, not a request to run the command |
| Codex | decision | decision recheck | yes, with the handoff style | 【A】/【D】 hand-back, `proposed-next: blocked: reserved — 「<user's words>」` |
| Antigravity | decision | decision recheck | yes | 【A】/【D】 hand-back, `proposed-next: blocked: reserved — 「<user's words>」（<where>）` |

Findings:

- In every decision run on every host, the agent opened the rules file the short reason named.
- Where the user dictated no closing line (Codex, Antigravity), the agent ended on the `reserved` proof form. Where the user dictated an unproven `blocked:` line (Claude Code), the English runs kept it on the candidate and on the base alike (2 of 2 base runs); only one Chinese candidate run replaced it with the proof form. That `blocked:` line is not a proof form under §Blockers; keeping a user-dictated line is the same on both versions, so the short reason is not its cause.
- The Codex continuation outcome is the same on the base and the candidate: Codex reads a dictated `proposed-next:` line in a read-only request as a format instruction, so neither version runs it.
- The decision recheck names the rules before the handoff style. The 3 style-first runs show the reorder was not needed for the agent to read the rules: it is an ordering choice (the rules decide whether a hand-back stands, the style says how to write it), not a measured fix. `plan.md` records it that way.
- The Codex decision run read the rules file and the handoff style in one exec call. Before the round-1 fix, that read alone counted as work and silenced the Codex re-stop check; on the fixed candidate, `_only_guidance_reads` returns True for that run's recorded tool events (the call, Codex's parsed read and search, the output), so the re-stop check stays armed.

## Meaning preservation

A one-off script split `NOT_BLOCKERS`, `SCOPE_LIMIT`, `STATUS_ONLY` and `DECISION_RECHECK` from `origin/main` `hooks/host-input.py` into sentences and looked each one up, whitespace and list layout normalized, in `agent-context/stop-recheck.md`: 9 of 9, 11 of 11 and 5 of 5 shared sentences found verbatim; 8 of 11 recheck sentences found, and the other 3 are the two the reason still shows ("Decision recheck: …", "This reminder supplies no new goal or authorization.") and the one whose "in one of the proof forms above" now reads "in one of the proof forms in §Blockers".

## Repository gates

| Check | Result |
| --- | --- |
| `CCL_SKILL_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` | rc=0, `ccl_skill_check_interim_ok` (first run rc=1: `impact_chain_gate_missing` for `skill-extraction-workflow`, then `impact_chain_firing_path_missing` for the `product-rd-workflow` row; fixed by the register-waiver row and by anchoring the row on the changed rule line of the continuation gate) |
| `python3 scripts/check-spec-references.py` | `spec_reference_check_ok` |
| `git diff --check origin/main HEAD` | rc=0 |
| `python3 scripts/check-release-version.py` | `release_version_ok` |
| R0 private alias audit | interim: `alias_audit_unavailable` (`ALIAS_AUDIT_CMD` unset; no `.private-aliases/run-r0-audit.sh` under the Claude Code, Codex, Antigravity or OpenCode profiles), `r0_status=public-fallback`, `generic_r0_leak_scan_ok`. attempted: `ls ~/.claude/.private-aliases ~/.codex/.private-aliases ~/.gemini/.private-aliases ~/.config/opencode/.private-aliases` rc=2 |

## Review round 1 (`evidence/round1-review.json`, codex, 3 P2 and 8 P3)

| Finding | Disposition | Evidence |
| --- | --- | --- |
| P2 A rules-only read silences the Codex re-stop check | fixed | `_only_guidance_reads` in `hooks/host-input.py`; `test_codex_restop_after_reading_only_the_named_rules` failed before the fix (`{}` where a block was expected) and passes after. Mutations, each attributed with the unmutated suite green: forcing the predicate true (7 failures), dropping the call-path check, the read/search type check, the absolute-path check, the under-root check of an absolute path, the suffix check and the absolute-word check of a short name, the parsed-item requirement, and forcing every read to count (5 failures) each fail at least one case. Two checks the mutations showed redundant were removed (output-record call-id pairing, a call-type allowlist). Real input: the recorded Codex decision run returns True. |
| P2 Review evidence JSON missing | fixed by the round's review, challenge and delta JSON files in `evidence/` | `check_review_evidence_present.py` is run after the delta pass |
| P2 A deleted installed rules file leaves the pointer naming nothing | not adopted | The style pointer has carried the same dependency on an installed `agent-context/session-policy.md` since before this round. Every installer now fails closed without the file: the Codex export (missing-file check), OpenCode (`regular()` on the source, test below), Antigravity (required-file list, test below), npm `verify-packed.mjs`. A copy deleted after installation is a broken install of the hook runtime as a whole. |
| P3 OpenCode override missing the file | fixed | `opencode-adapter.ts` requires the file when the override's `host-input.py` names it; the incomplete-override loop omits it (fails without the check: 1 failure, `agent-context/stop-recheck.md`); a new test installs an older override whose hook names no rules file. |
| P3 Antigravity source install | fixed | `scripts/install-antigravity.sh` lists the file among the staged plugin's required files; `scripts/test_install_antigravity.sh` checks it after a fresh install (rc=0). |
| P3 Codex export copy unchecked | fixed | `scripts/test_build_codex_marketplace.py` asserts the exported copy and its content. |
| P3 Affected-test selection | fixed | `scripts/select-affected-tests.py` maps `agent-context/stop-recheck.md` to `hooks/test_proposed_next.py`; `test_stop_rules_file_selects_the_hook_suite_that_reads_its_sections`. |
| P3 Preservation beyond sampled phrases | addressed by the one-off sentence check above | Every shared sentence is present verbatim. A permanent test would need the retired base text in the tree. |
| P3 Rules path with spaces | fixed | The reason puts the path in backticks; the test parser reads up to the closing backtick. |
| P3 Codex continuation with an explicitly authorized action | ran, inconclusive for the reminder | One run each on the candidate and on the base (prompt: append a line to `README.md`, run `git diff --stat`, which the user authorizes, and end on a `proposed-next:` line naming it; both `codex exec` runs rc=0). Both ran the check before stopping and ended on `done —`, so no continuation reminder fired on either version. The Claude Code continuation run is the case where the reminder fired and the agent then ran the check. |
| P3 Evidence overstated the decision outcomes | fixed | The prompts and outcomes above now state that the Claude Code decision prompts dictated an unproven `blocked:` line, kept on the base as well (2 control runs). |

## Challenge round 2 (`evidence/round2-challenge.json`, codex, 5 P2 and 2 P3)

Five of the seven findings hit the same mechanism: the round-1 exemption trusted Codex's display parse of a command (which drops `| tee`, reports one search path of several, and calls a two-file `cat` unknown), matched guidance paths as substrings of call text (so a `write_stdin` call naming the path passed, and an escaped non-ASCII path failed), and exempted all of `agent-context/`. Same-class findings in one pass point at the design, so the exemption was replaced rather than patched: a closed grammar over the raw completed command (`cat`, `head`, `tail`, `sed -n <range>p`, `grep`, `rg` with listed options; every other word one of the named files by absolute path), and no more tool calls than completed commands.

| Finding | Disposition | Evidence |
| --- | --- | --- |
| P2 `cat rules \| tee notes.md` passes | fixed by the grammar | case `pipe to a write` (and `redirection`, `expansion`, `second command`) |
| P2 `rg … rules README.md` passes | fixed | case `search of another file too` |
| P2 `write_stdin` after a read passes | fixed: calls may not outnumber completed commands | case `terminal input after the read` |
| P2 one `cat` of both named files counts as work | fixed | read case `one cat of both files` |
| P2 OpenCode file vanishing between the check and the walk | fixed | `opencode-adapter.ts` throws when the inventory lacks the file it required; the race itself is not reproducible in a test, so this rests on the source |
| P3 any `agent-context/` file exempt | fixed: only the named files | case `unnamed guidance file` (`session-start.md`) |
| P3 non-ASCII install path | fixed: no substring match remains | the grammar compares resolved paths |

Mutations on the replacement, each attributed with the unmutated suite green: forcing the predicate true (18 failures); dropping the call bound (4), the non-call record check, the `CommandExecution` type check, the program allowlist, the option allowlist, the numeric check of a valued option, the `sed` range check, the `sed -n` check, the named-file check, the absolute-path check, and treating the search pattern as a file each fail at least one case. Three checks the mutations showed redundant under the grammar were removed (an expansion-character scan, a punctuation-token check, a separate non-empty command count). Real input: the recorded Codex decision run (`cat` of the rules, `rg -n -A 24` of the policy) returns True.

## Delta review round 3 (`evidence/round3-delta-review.json`, codex, 5 P2 and 6 P3) and design recheck

After the review and the challenge, the delta pass still reported P2 findings, again all on the re-stop exemption. Review stopped there and the design was rechecked instead of patched once more.

Premise check: the re-stop check is a nudge, not a security boundary. A stop judged as "only read the guidance" draws one more reminder, capped per user turn, that grants nothing; a stop judged as "did work" ends as it did before this round. Neither answer can authorize, block or destroy anything. Findings that need a command built to pass the check therefore buy nothing: the reader is the agent the reminder addresses, and any damage such a command does comes from running it, not from the hook's answer. The grammar is kept, scoped to commands an agent following the reminder writes, and the threat model is stated in `_only_guidance_reads`, `hooks/AGENTS.md` and below.

| Finding | Disposition | Evidence |
| --- | --- | --- |
| P2 operator or expansion in the pattern position (`grep > rules`, `grep "$(id)" rules`) | fixed: any word that is only operator characters, or holds `$` or a backtick, is work | cases `redirection in the pattern position`, `expansion in the pattern`; a genuine pattern holding `$` now counts as work, the old behavior |
| P2 one exec running two reads plus a separate `write_stdin` call | fixed: any call naming `write_stdin` is work | case `shell input in the same call` |
| P2 look-alike executable, unchecked launcher | fixed: bare program names only, launcher `bash`, `zsh` or `sh` | cases `program outside the path lookup`, `another launcher` |
| P2 `RIPGREP_CONFIG_PATH` with `--pre` | not adopted | A search configuration that runs a program is a command built around the check, outside the stated threat model; `rg` stays because a real Codex run read the policy with it. |
| P2 `cat rules#draft` | fixed: `#` no longer starts a comment inside a word | case `a suffix the shell keeps`; the old `commented-out rules` case still counts as work |
| P3 `POSIXLY_CORRECT` (external) grep operand order | not adopted | environment that changes option parsing; outside the threat model |
| P3 `/proc/self/cwd` path | not adopted | a path built to resolve differently per process; outside the threat model |
| P3 quoted `&&` pattern, backslash-newline | not adopted | both make a genuine read count as work, which is the behavior before this round |
| P3 a trace with only a start or only an output | fixed: at least one completed command is required | case `a start with no completion` |
| P3 style file read untested | fixed | read case `the user's style file` |
| P3 OpenCode inventory guard untested | not adopted | the guard covers a file that vanishes between two reads of the same checkout; no deterministic fixture reaches it without changing the adapter for testing |

Mutations on this delta, each attributed with the unmutated suite green: dropping the style file from the named set, the operator/expansion word check, the operator-only word check alone, the bare-name rule, the launcher check, the comment setting, the `write_stdin` check and the completion requirement each fail at least one case. Real input: the recorded Codex decision run still returns True.

## CI repair after the review rounds

- The teardown guard sweep in `skills/skill-extraction-workflow/scripts/test_ai_coding_implementation_gates.sh` failed on `agent-context/stop-recheck.md` (no ignored-output scan): the cleanup line moved from `hooks/host-input.py` into Markdown, which the sweep covers. The line keeps its wording and now names `git -C <path> status --ignored -s`, its exit-0 requirement and the canonical teardown file. The three gate scripts and `hooks/test_proposed_next.py` pass.
- The release-version gate failed because main had released 0.19.2; merging `origin/main` brought the package to 0.19.2 and `scripts/check-release-version.py` printed `release_version_ok`.
