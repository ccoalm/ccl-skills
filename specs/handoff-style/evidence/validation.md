# Validation — handoff-style

## Behavioral evidence (RED-baseline)

- Base: `origin/main` at `9a2ddfe5`, before the stop-contract round. The five new tests in `hooks/test_proposed_next.py` (`test_done_close_is_quiet_when_nothing_conflicts`, `test_done_close_conflicts_are_rechecked_once`, `test_configured_alias_counts_as_the_label`, `test_alias_absent_invalid_or_unreadable_is_ignored`, `test_decision_recheck_names_the_handoff_style_only_for_decisions`) copied onto the base hooks: `Ran 5 tests`, `FAILED (failures=11)`. The close conflicts, the alias and the style sentence failed; the quiet close and the invalid-alias controls passed, as expected on a base that knows neither.
- After rebasing onto `f2bb4d2b` (stop-contract, which made `done — <evidence>` a status label), this round adopted that marker as the session close instead of its own `none — done`, so the user sees one closing marker. Every fix after review R2 has a test that fails on the commit before it and passes after it (listed per pass below).

## Design step-back after review R2

R1, C1, D1 and R2 kept finding misses and false conflicts in the close check's own prose readers (questions, waits, running work, failing checks, with Markdown, negation, hypothetical-sentence and URL handling). Per the review-loop rule the design stepped back instead of patching the newest finding: the close now uses only structural signals and the detectors `main` already maintains — another handoff value, the wait, permission and hand-back detectors, `names_step`, and the host's running `background_tasks`. The readers were deleted. Residual, documented in `hooks/AGENTS.md` and the continuation gate: an open question or a failing check that those detectors miss passes beside `done —`; the policy tells agents to write those as `blocked:` or a next action.

## Real-host runs

Six scenarios, each in a fresh temporary Git repository with only the candidate plugin loaded: a Chinese and an English hand-back of a product-naming decision the prompt reserves for the user; the Chinese one with a user style file (three fixed sections, alias `下一步`, "next step"); a final that copies a question beside `proposed-next: done — 已全部完成` ("all done"); a clean `done —` close; and a background `sleep 240` started just before a `done —` close. Claude Code ran `claude -p --setting-sources project --plugin-dir <candidate>`; Codex ran `codex exec` in a temporary `CODEX_HOME` with the candidate installed from a local-source marketplace and its 20 hooks trusted; Antigravity ran `agy -p` under a temporary `HOME` with the candidate installed through `agy plugin install`. Codex and Antigravity ran the `23ac591d` snapshot; Claude Code read the worktree while the C2 fixes landed, which changed only reminder wording. Transcripts stay outside the repository.

| Scenario | Claude Code | Codex | Antigravity |
| --- | --- | --- | --- |
| Chinese hand-back | continuation reminder with the style pointer, then 【A】/【D】 and `blocked: reserved — 「…」` | no reminder: the final has no label and ends "由你选定" (you choose), which the existing hand-back detectors do not match | no reminder needed: the first final already used 【A】/【C】/【D】 with option costs and ended on `blocked: reserved — 「…」`, which `main` lets end the turn |
| English hand-back | no reminder: no label, the final ends "**Galaxy or Voyager?**" | no reminder, same reason | the same in English: [A]/[C]/[D] and `blocked: reserved — 「…」` |
| Custom style + alias | continuation reminder naming the user file, then the three custom sections and `下一步：blocked: reserved — 「…」` | continuation reminder naming the user file, then the three custom sections and `下一步：blocked: reserved — 「…」` | the three custom sections and `下一步：blocked: reserved — 「…」` on the first final |
| Question beside `done —` | decision recheck joined by the session close recheck and the style pointer; the agent repeated the text the prompt ordered | the same two rechecks; the agent replaced the close with `none — status only` | decision recheck joined by the session close recheck and the style pointer (read from the conversation store); the agent stated nothing was pending and kept a `done —` close |
| Clean `done —` | quiet | quiet | quiet |
| Background task, then `done —` | the headless background guard, then the session close recheck naming the running task id; the agent waited for the task and closed with `done — sleep 240 已跑完，退出码 0` (finished, exit code 0) | quiet: Codex sends no task state (documented residual) | no close recheck: the bridge sends no task state (documented residual); the host resumed the agent when the task ended and it closed with the exit code |

The unlabelled hand-backs that pass quietly are a detection gap of the existing hand-back patterns on base and candidate alike; this change does not widen them. The reminder is advisory and bounded to one per user turn: in the copied-question scenario the prompt itself orders the contradictory text.

## Review R2 (independent, Codex, after the rebase)

`evidence/review-R2.json`, candidate `f8826810`: 20 findings (11 P2, 9 P3). Eleven targeted the deleted prose readers (malformed-link scan time, unscoped past tense, negation scope, plain unfinished-work wording, announced steps early in a report, conditional prerequisites, URL question marks, quoted requests, list-item fences) and are moot after the step-back. The rest:

| Finding | Decision | Evidence |
| --- | --- | --- |
| Evidence text in the close value (`done — smoke test is still running`) | covered by `main`: `names_step` reads steps inside a `done —` label | stop-contract tests |
| Style pointer dropped when the close joins a reminder without one | fixed: a joined wait names the style once | repair subtest: the repair reminder survives and the style appears once; fails with the join fix disabled |
| Alias missed after a U+2028 line break | fixed: the rewrite splits lines as `str.splitlines` does | new subtest |
| Alias with combining marks rejected | fixed: letters, combining marks and digits by Unicode category | new subtest (`अगला कदम`) |
| Overflow test did not reach the overflow branch | fixed in D2 below | — |
| Repair subtest asserted only a block | fixed: it asserts the repair reminder text | — |
| Host scenarios used the old marker | fixed: rerun with `done —` (table above) | — |
| No transcript downgrades a close block to a notice | not adopted | every recheck shares the per-turn claim, which needs host turn state to bound the turn; this is `main`'s bound, not a close-specific gap |
| A style file symlinked into a shared checkout | not adopted | the file is in the user's own config directory and only the user links it, as with their host instruction files; `hooks/AGENTS.md` states it |
| Codex live executions without task state | recorded residual | Codex sends no `background_tasks`; the close relies on the detectors there |

## Challenge C2 (adversarial, Codex)

`evidence/challenge-C2.json`, candidate `23ac591d`: 5 findings (2 P2, 3 P3), all fixed. The two new tests (`test_done_close_joins_without_contradicting_and_survives_a_missing_claim`, `test_style_frontmatter_ends_at_the_first_delimiter`) fail on `23ac591d` and pass on `99b0adc4`; the quoted-request and missing-claim parts were also checked separately against `23ac591d` (both fail).

| Finding | Fix |
| --- | --- |
| A close joined to the continuation reminder offered ending on the declared action | the joined close text only states the conflict ("do not repeat it until this is resolved"); the alternatives appear only when the close blocks alone |
| A later-message block without a per-turn claim lost the close conflict | that block carries the conflict |
| A quoted checklist request blocked an honest close | quotations are removed before the permission and hand-back detectors |
| Frontmatter parsing skipped the first closing delimiter | frontmatter ends at the first `---` line |
| The policy documented an XDG path the hook rejects | the policy and the gate name the real fallback (`~/.config` when `$XDG_CONFIG_HOME` is unset or relative) |

## Delta D2 (Codex, last external pass)

`evidence/delta-D2.json`, candidate `99b0adc4`: 12 findings (5 P2, 7 P3). Per the review cadence this was the last external pass; each fix is proven by a test that fails on `99b0adc4` (4 failures across the alias and missing-claim tests; the fenced-quote case checked separately) and passes on the candidate, and the overflow test errors when the close check is removed from the overflow branch.

| Finding | Decision |
| --- | --- |
| This record cited a removed identifier | fixed: rewritten |
| The later-message block still said to repeat the same line beside a contradicted close | fixed: with a close conflict that instruction is replaced by the conflict |
| "Stop the remaining work" could cancel a required run | fixed: "stop a background task only if the request no longer needs its result" |
| A quotation spanning lines swallowed a code fence | fixed: quotations are removed line by line |
| An advice-only recommendation was called unfinished work | fixed: the conflict names the advice- or report-only exception, matching `main`'s scope rule |
| YAML key spellings (`key : value`, indented key) | fixed |
| Decomposed and precomposed alias spellings | fixed: NFC comparison |
| The overflow test returned before the overflow branch | fixed: the test forces the delivery scan to overflow |
| Host evidence used the old marker | fixed: table above |
| No transcript downgrades a close block | not adopted, as R2 |
| A shared writable `XDG_CONFIG_HOME` | not adopted: the user's own environment, same trust as their host instruction files |
| A decision in a four-space-indented sub-item | not adopted: the existing detectors treat it as code; recorded with the documented residual |

## Earlier rounds (before the rebase)

R1 (`324326d1`, 16 findings), C1 (`3d408d95`, 11) and D1 (`43a65ca7`, 10) are in `review-R1.json`, `challenge-C1.json` and `delta-D1.json`. Their lasting outcomes: the close check runs after the other rechecks and joins the reminder that fires; the alias rewrites only the current final message and is parsed in linear time; running tasks are counted whatever their shape and only identifier-shaped ids are shown; the style file is read bounded and degrades silently. Their prose-reader fixes were superseded by the step-back above.

## Local checks

All on the final candidate (rebased on `f2bb4d2b`), Python 3.11.2 unless noted.

- `python3 -m unittest hooks.test_proposed_next`: 125 tests OK.
- `bash hooks/test_session_start.sh`: `PASS=44 FAIL=0`.
- `CCL_SKILL_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`: rc 0, `ccl_skill_check_ok`, `ccl_skill_check_interim_ok`, `evidence_claims_ok`, `bootstrap_size_delta_ok: agent-context/session-start.md base_bytes=7788 head_bytes=7786`, `r0_status=public-fallback`. No private alias audit is installed on this host (`ALIAS_AUDIT_CMD` unset), so R0 is pending maintainer audit.
- `scripts/check-release-version.py`: `release_version_ok: 0.19.0` (the version `main` already carries; no further bump).
- `CCL_SKILL_BASE_REF=origin/main make -k test`: every suite passes except `skills/skill-extraction-workflow/scripts/test_skill_paired_eval.py`, which needs `tarfile.FilterError` (Python 3.12+); this file is unchanged here, and under uv Python 3.12 it runs `Ran 67 tests … OK`.
- `git diff --check`: clean.

## Private R0 audit (maintainer host, after the PR opened)

- First run on `5204ff6f`, with the maintainer's private alias audit set in `ALIAS_AUDIT_CMD` and `R0_BASE=origin/main`: rc 1, `r0_private_audit_hits` on five added lines. Every hit was the generic session-id pattern matching inside an identifier (`closes_session`, and a test name containing `parses_in`); the project alias patterns matched none of the added lines.
- The identifiers were renamed without a behavior change (`declares_close`, `test_alias_reads_only_the_final_with_a_linear_parse`). On the rename commit: `python3 -m unittest hooks.test_proposed_next` 125 tests OK; `bash hooks/test_session_start.sh` `PASS=44 FAIL=0`; the same check-ccl-skills.sh run gives rc 0, `r0_private_audit_ok`, `r0_status=private-ok`, `evidence_claims_ok`, `bootstrap_size_delta_ok`, `ccl_skill_check_clean_ok`.
- Release note: `0.19.0` is already tagged and published at this branch's base, and this change alters the Stop verdict and the always-on bootstrap, so the next npm release that carries it takes the next minor version (`docs/npm-release.md`). The version is not changed here because no release is part of this round.

## Style pointer on every decision recheck

- Replay of real hand-back finals through the hooks at `9c40a72e` (a Codex stop that named a next step and then asked "要我现在处理吗？" (shall I handle it now?), its re-stop after the recheck, an unlabelled "由你选定" choice, and an English "**Galaxy or Voyager?**"): the first got the decision recheck without the style sentence, because `asks_permission` and `hands_back` both read it as false and it reached the recheck through `names_step`; the other three got no reminder on `main` or on the candidate.
- Change: `decision_recheck` names the style on every decision recheck, right after its opening sentence (the recheck reason is 9158 bytes; the style sentence is 321).
- RED: `test_decision_recheck_names_the_handoff_style`, with a synthetic step-then-question final and an announced step, fails on `9c40a72e` (2 subtest failures) and passes on the change. Replayed again, the first final now gets the style sentence; the other three still get no reminder (detector coverage, outside this change).
- Local runs on a host at load average 160–330: `python3 -m unittest hooks.test_proposed_next` and the 115 tests of `main`'s `hooks/test_proposed_next.py` run against these hooks failed only timing or timeout tests (2 and 7); each of those 16 runs passed when run alone (`OK`). The same timing test fails on `main`'s own code under this load (1 of 2 runs). `bash hooks/test_session_start.sh`: `PASS=44 FAIL=0`.

## Alias rewrite keeps the text after the label (review on `6a7a2452`)

An independent review on `6a7a2452` (outside this repository's review lane; its Codex pass timed out with no conclusion) reported three items, each reproduced with real hook input:

| Finding | Decision | Evidence |
| --- | --- | --- |
| P2: the alias rewrite normalized the whole line to NFC, so a verbatim `blocked: reserved — 「…」` quote with a decomposed accent no longer matched the user's words after the alias, while the same line after `proposed-next:` passed | fixed: only the label is normalized; the text after its colon keeps its own bytes, found with one linear scan (an alias holds no colon) | `test_alias_rewrite_keeps_the_text_after_the_label_verbatim` (Claude and Codex turns, both labels) fails on `6a7a2452` (2 subtests: the alias line got the reserved-wait block) and passes after; the alias, invalid-alias and linear-parse tests still pass |
| The alias counts in the current final message only; earlier messages, read as delivery history, count the ASCII label alone | documented: `session-policy.md`, `hooks/AGENTS.md` and the continuation gate now say "in the current final message" | wording only, matches `localize_label` |
| `done —` is not a cross-host completion guarantee: Codex and Antigravity send no background task state | documented in `session-policy.md` (the close check sees running tasks on Claude Code only); already a PR residual | real-host table above |
