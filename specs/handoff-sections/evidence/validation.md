# Validation — handoff-sections

## Review rounds

| Round | Reviewer | Candidate | Result | Disposition |
| --- | --- | --- | --- | --- |
| 1 review | Grok (Orca worker) | `32cd2b47` | 1 P1, 2 P2 | All fixed in `19f3daea`: the re-stop check carries the section note and claims the format allowance; a colon no longer ends a sentence; PR/MR mentions are read from the raw text. |
| 2 challenge | Grok (Orca worker) | `19f3daea` | 3 P2 | All fixed in `40d380b0`: sections count only as heading lines; code spans are single-line; a popup ask needs a state sentence before it. |
| 3 delta review | Codex (`round3-delta-review.json`) | `40d380b0` | 8 P2, 7 P3 | Fixed 7 items in `f8a01ba1`; remaining heuristic boundaries triaged below. |
| 4 review | Codex (`round4-review.json`) | `0acf5c23` | 0 P0, 0 P1, 8 P2, 7 P3 | Fixed longer closing fences, fenced sample PR exclusion, shared per-turn section claim across `Decision recheck:`, and two-word concise English state sentences (`CI OK.`) in `a3877b5f`. |
| 5 challenge | Codex (`round5-challenge.json`) | `a3877b5f` | 0 P0, 0 P1, 6 P2, 4 P3 | Fixed linear line-by-line fence stripping (CRLF included), linear popup quote and comma scanning, multi-backtick code span stripping, and close-conflict claim preservation in `671b7896`. |
| 6 delta review | Codex (`round6-delta-review.json`, packet `a3877b5f..671b7896`) | `671b7896` | 0 P0, 0 P1, 1 P2, 5 P3 | Zero P0/P1; remaining P2/P3 edge cases documented under residual boundaries below. |

## Dual-track gate summary

### Review pass
- Reviewed commit: `0acf5c23aaef8c21da87f21f42c617735640e0fd` (`specs/handoff-sections/evidence/round4-review.json`)
- Findings: 15 total (0 P0 / 0 P1 / 8 P2 / 7 P3)
- R0 evidence: `alias_audit_ok` (`ccl_skill_check_clean_ok`)
- Dispositions: no P0/P1 findings; P2/P3 fixes landed in `a3877b5f`.

### Challenge pass
- Reviewed commit: `a3877b5f0f129bcf086a556895b8d7a4c4be0867` (`specs/handoff-sections/evidence/round5-challenge.json`)
- Findings: 10 total (0 P0 / 0 P1 / 6 P2 / 4 P3)
- R0 evidence: `alias_audit_ok` (`ccl_skill_check_clean_ok`)
- Gate-fireability applicability: yes — change adds Stop and PreToolUse runtime enforcement checks; Item 9 exercised: `specs/handoff-sections/evidence/round5-challenge.json`
- Dispositions: no P0/P1 findings; quadratic regex scan and close-conflict claim findings fixed in `671b7896`.

### Delta pass 1 (post-challenge delta)
- Reviewed commit: `671b7896cd8d6b483c24546288bf14de965b1984`; packet: `a3877b5f0f129bcf086a556895b8d7a4c4be0867..671b7896cd8d6b483c24546288bf14de965b1984` (`specs/handoff-sections/evidence/round6-delta-review.json`)
- Findings: 6 total (0 P0 / 0 P1 / 1 P2 / 5 P3)
- Dispositions: no P0/P1 findings; remaining items deferred under the design bound below.

### Post-review delta
- Only non-executable evidence records under `specs/handoff-sections/evidence/` changed after `671b7896cd8d6b483c24546288bf14de965b1984`.

### Behavioral evidence
- Status: `RED-baseline`
- Artifact + outcome: `hooks/test_proposed_next.py` (`test_a_proven_reserved_wait_owes_its_sections_once`, `test_decision_recheck_names_missing_handoff_sections`) and `hooks/test_host_input.py` (`QuestionContextTests`) plus `specs/handoff-sections/evidence/live-hosts.md` · first-stop proven reserved wait after skill/edit work without `【A】当前进展` / `【B】MR/PR 摘要`, bare popup asks (`要现在合并，还是等明天？`, `5 a.m. or 8 p.m.?`), and concise 4-character CJK state sentences (`构建通过。是否合并？`) · failed before `0acf5c23` (first-stop reserved wait returned `{}`, bare comma/abbreviation asks allowed, 4-char CJK state denied) and passed after `0acf5c23` / `671b7896`.

## Design bound and residual boundaries

Every prose detector in this change is a bounded heuristic over free text: a miss leaves the stop as it was before this change, and a false block costs at most one extra block per user turn (`handoff-sections` claim, shared across `Decision recheck:`, `Re-stop check:`, and `Handoff format check:`). Both checks fail open on hook or input errors and turn off when a non-empty user `handoff-style.md` exists.

Residual boundaries, not fixed:

- OpenCode Stop: `packages/opencode-plugin/ccl-skills.ts` supplies `last_assistant_message: null` on `session.idle`, so Stop prose checks do not fire there; only the PreToolUse `question` check runs on OpenCode.
- Unnumbered MR/PR prose (`PR 已开`, `the pull request is open`) does not require `【B】MR/PR 摘要`, avoiding false blocks on generic discussion.
- Status-labelled option questions (`proposed-next: none — status only` beside a choice) and non-Chinese/non-English localized headings without `【A】`/`【B】` markers are not classified as missing sections.
- Popup punctuation heuristics: semicolons or exclamation marks inside a single question (`Should we send this to staging; or to production?`) and nested same-kind CJK brackets (`「Confirm? 「OK」」`) remain heuristic boundaries; pathological multi-hundred distinct-length unmatched backtick runs on a single 800 KB line are bounded by the 5-second fail-open hook timeout.
- Antigravity runs the shared Stop hook, so its hand-backs receive the section note; only `guard-question-context.sh` is listed as unsupported in `hooks/agy-bridge.py`.

## Local checks

- `python3 hooks/test_host_input.py`: 48 passed.
- `python3 hooks/test_proposed_next.py`: 152 passed.
- `python3 hooks/test_agy_bridge.py`: 74 passed.
- `python3 hooks/test_hook_field_reads.py`: 576 passed.
- `python3 hooks/test_hook_remaining_field_reads.py`: 532 passed.

## Real-host runs

See `live-hosts.md`.
