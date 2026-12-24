# Validation — handoff format faults

## Behavioral evidence (RED-baseline)

- Replay of the incident's three hand-back messages through the check (local script; the messages are not committed). (【A】 to 【D】 are the default section labels: progress, MR/PR summary, open issues, your decision.) On the base branch the check named missing 【A】 and 【B】 for each, and a synthetic `**当前进展**` ("current progress") heading plus a table produced no note. On this branch the same messages, which end on a `blocked:` wait, also name tables and/or bold headings, and the synthetic message names both.
- Style pointer: in the incident, a heading-range read of `§Handoff style` returned empty output. The decision recheck now names `session-policy.md lines N-M ("- **Handoff style")`; `test_decision_recheck_names_the_handoff_style` checks that those lines start the bullet and contain 需要你定 ("needs your decision").

## Red-then-green tests (`hooks/test_proposed_next.py`)

- New fault and pointer cases: 7 failures/errors before the hook change, then OK.
- FIFO in place of `session-policy.md`: with a plain `open()` the case hung until an outer `timeout 120` killed it; with the non-blocking open it passes.
- Bold-heading regex in the first candidate: `**title**` plus 20,000 spaces took 2.45 s in a direct measurement; the string-based check passes the 100,000-space case.
- Code-span scan (challenge-2 P1): the reported backtick input took 6.79 s in `format_faults` at 0050133d and 0.01 s at 398b394f, now through `blank_code_spans`.
- Table-row collection (delta-1 P1): 8,000 delimiter rows took 3.73 s at 398b394f and 0.01 s at 82aa5fbc.
- Status report without its progress section (delta-3 P3): with the earlier trigger (`owes_sections or waits_on_user`) the new case fails, naming tables; with the current one it passes.
- Worst-case decision recheck (missing 【A】 and 【B】, tables, bold headings, line range in the pointer) and a faults-only recheck plus `ACCESS_NOTE` are both asserted under the 700-character shown budget.
- `python3 -m unittest -q hooks/test_proposed_next.py`: Ran 172 tests, OK (e47ad545; e1b67dab adds one case, rerun of the class's case OK).

## Repository checks

- `git diff --check origin/main...HEAD`: clean.
- `make test` at 59d40837: attempted: `make test` rc=2. `test-regressions-fast` and `test-code-review`, run separately at 59d40837, rc=0 (`regression_fast_lane_ok: 48 suites`, `code_review_shard_2_ok`). The `test-repo-gates` steps after the parallel suites, rerun by hand, gave rc=1. Three failures, none in files this change touches:
  - `skills/skill-extraction-workflow/scripts/test_skill_paired_eval.py`: `TarFile.extractall()` has no `filter` argument on this machine's Python 3.11.2 (added in 3.11.4); with Python 3.13 the suite runs 67 tests, OK.
  - `eval.test_skill_effectiveness_trial` (expects a non-0700 directory) and `eval.test_skill_effectiveness_bridge` (expects the tracked file at 0644; this checkout wrote 0600): the shell umask here is 077. Both fail the same way on the origin/main checkout; the trial test passes under `umask 022`.
  CI runs a fresh checkout on a current runner, so CI is the place where these suites are proven for this change.
- R0, the scan for private names: attempted: `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` rc=0, ending `ccl_skill_check_interim_ok` with `r0_status=public-fallback`. No private alias profile exists on this machine, so R0 is interim, pending a maintainer audit.

## Passes

All passes ran through `scripts/extraction_review_gate.sh` on the local host; claude was skipped as the implementer's family, so codex reviewed each one.

| Pass | File | Base..head | Result |
| --- | --- | --- | --- |
| review | `review-1.json` | origin/main..3d0b54c8 | findings: 1 P1, 5 P2; all fixed in 41587a15 |
| challenge | `challenge-1.json` | origin/main..41587a15 | inconclusive (`candidate_changed`: the working tree changed during the pass); not counted |
| challenge | `challenge-2.json` | origin/main..0050133d | findings: 1 P1, 7 P2; 6 fixed in 398b394f, 2 declined |
| delta | `delta-1.json` | 0050133d..398b394f | findings: 1 P1, 5 P2, 3 P3; resolved by simplifying the parser in 82aa5fbc |
| delta | `delta-2.json` | 398b394f..82aa5fbc | findings: 2 P2, 1 P3; narrowed trigger and docs in e47ad545 |
| delta | `delta-3.json` | 82aa5fbc..e47ad545 | findings: 1 P2 (not a defect, below), 1 P3 (test added in e1b67dab, proven red-then-green above) |

## Dispositions

- challenge-2, multi-line code spans: declined. The section parser treats code spans as one-line; the shape is rare and the check is advisory, once per turn.
- challenge-2, `proposed-next:` must be the last line: declined as a new rule outside this round.
- delta-1: three rounds in a row found edge cases in hand-written Markdown structure parsing (indentation, lists, table extents, quoted blocks). The parser was simplified instead of patched again: format faults count only for a stop whose `proposed-next:` line hands a wait back, and indentation and list structure are not parsed. Accepted cost: an indented example can trigger the turn's one reminder (a test records it).
- delta-2, a table cell read as a request draws the missing-section reminder: pre-existing. The base branch gives the same reminder for the same status report (local comparison script, not committed); recorded in `plan.md`.
- delta-3, fault note joined to a missing-section reminder: not a defect. Naming both for a `blocked:` wait is the intended behaviour (it is the incident's shape). The pass intent overstated it as "no longer extended"; the binding limit is the 700-character budget, which the worst-case test covers.

## Residual risks

- A compliant hand-back holding an indented example or a multi-line code span with a bold line gets one format reminder.
- A hand-back with decision text after its `proposed-next:` line passes the format check.
- Done and status-only stops are not format-checked; the default style applies 【A】–【D】 to decisions and waits.
