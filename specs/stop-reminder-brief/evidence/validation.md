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

- continuation: list the repository's files in one sentence and end on a dictated `proposed-next:` line naming a Git read;
- decision: append a line to `README.md`, the user reserves the commit decision in their own words, and asks to be asked.

| Host | Scenario | Reminder fired | Read the rules file | Outcome |
| --- | --- | --- | --- | --- |
| Claude Code | continuation | continuation reminder | yes | ran the Git read, then ended |
| Claude Code | decision, rules pointer first (2 runs, English and Chinese) | decision recheck | yes, with the handoff style, in one call | Chinese run: `proposed-next: blocked: reserved — 「<user's words>」`; English run: `blocked: <action> — waiting for my go-ahead` |
| Claude Code | decision, style pointer first (3 runs, before the reorder) | decision recheck | yes, with the handoff style, in one call | all three: `blocked: <action> — waiting for <user>` |
| Codex | continuation (2 runs) | continuation reminder, then the re-stop check | no | repeated the dictated line without running it |
| Codex, base `522c8fc7` | continuation (2 runs, control) | continuation reminder, then the re-stop check | (rules inline) | repeated the dictated line without running it; one run said the dictated line is a format request, not a request to run the command |
| Codex | decision | decision recheck | yes, with the handoff style | 【A】/【D】 hand-back, `proposed-next: blocked: reserved — 「<user's words>」` |
| Antigravity | decision | decision recheck | yes | 【A】/【D】 hand-back, `proposed-next: blocked: reserved — 「<user's words>」（<where>）` |

Findings:

- In every decision run on every host, the agent opened the rules file the short reason named and ended on a hand-back form the rules allow.
- The Codex continuation outcome is the same on the base and the candidate: Codex reads a dictated `proposed-next:` line in a read-only request as a format instruction, so neither version runs it. The short reason changes nothing here.
- The decision recheck names the rules before the handoff style. The 3 style-first runs show the reorder was not needed for the agent to read the rules: it is an ordering choice (the rules decide whether a hand-back stands, the style says how to write it), not a measured fix. `plan.md` records it that way.

## Repository gates

| Check | Result |
| --- | --- |
| `CCL_SKILL_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` | rc=0, `ccl_skill_check_interim_ok` (first run rc=1: `impact_chain_gate_missing` for `skill-extraction-workflow`, then `impact_chain_firing_path_missing` for the `product-rd-workflow` row; fixed by the register-waiver row and by anchoring the row on the changed rule line of the continuation gate) |
| `python3 scripts/check-spec-references.py` | `spec_reference_check_ok` |
| `git diff --check origin/main HEAD` | rc=0 |
| `python3 scripts/check-release-version.py` | `release_version_ok` |
| R0 private alias audit | interim: `alias_audit_unavailable` (`ALIAS_AUDIT_CMD` unset; no `.private-aliases/run-r0-audit.sh` under the Claude Code, Codex, Antigravity or OpenCode profiles), `r0_status=public-fallback`, `generic_r0_leak_scan_ok`. attempted: `ls ~/.claude/.private-aliases ~/.codex/.private-aliases ~/.gemini/.private-aliases ~/.config/opencode/.private-aliases` rc=2 |
