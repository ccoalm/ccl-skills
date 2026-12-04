# Slice 5 validation

Slice 5 of `../../plan.md`, planned in `../../slice-5.md`: the extraction
review wrapper on the diff-first runner.

## Plan review

`plan-review.json`: `review_diff.py --mode review` on `d1c0a923` against
`92fe153c`, Codex (`gpt-6.2-sol`), 19 findings (14 P2, 5 P3), 4 min 10 s.
Dispositions follow the plan's threat model (daily development on the
developer's own machine).

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | PR #241's change was 196 KB before its review records; the merge only crosses 200 KB with them | adopted: measured, the non-evidence part is 164,192 bytes. The live candidate is now `d665786c` against `16bcb6d7` (PR #249's code), 477,745 bytes with no review results in the tree, reviewed only in partitions back then |
| 1 | the historical implementer family is unverified | adopted: PR #249's own validation records implementer family `gemini`; the live passes use it |
| 2 | live results committed under `evidence/` would count as this branch's review | adopted: the raw results stay in the scratch directory; `validation.md` records each pass's conclusion and result hash |
| 3 | the live commands are incomplete | adopted: both commands are written out, with `--cwd`, `--intent`, the challenge `--focus` and `--out` outside the checkout |
| 4 | the runner skips `Claude` and silently drops typos that the controller refuses | adopted: `review_diff.py --client-order` trims and lower-cases entries and refuses an empty list, an empty entry, a duplicate or an unknown client (A16), for every caller |
| 5 | A6 can pass on an unrelated inconclusive result | adopted: A6 asserts the reason and the skip, and covers a listed client failing at runtime, a two-client order and an empty order, each with an unlisted reviewer installed |
| 6 | an unfocused challenge would be credited | adopted: the wrapper refuses a challenge whose last `--focus` is missing or blank (A15) |
| 7 | callers get no replacement for the stage and risk concerns | adopted: the caller text says what `--intent` and the challenge `--focus` must name, including the gate-fireability probe and the high-risk boundary (C8 puts this in the skill text) |
| 8 | `development-completion.md` still sends the extraction lane to `review_gate.sh` | adopted: in scope |
| 9 | packet-only instructions remain in the caller docs | adopted: packet binding and packet-only fallback are scoped to the controller lanes; the `code-review` entry line says the rest of that section describes `review_gate.sh` |
| 10 | a result written into `evidence/` before the challenge is part of the challenge's candidate | adopted: passes write `--out` outside the worktree; results are copied into `evidence/` after the last pass |
| 11 | A12 can pass with zero challenges or no `skills/` change | adopted: A12 commits a review and a challenge with a `skills/` change and asserts "1 review, 1 challenge" |
| 12 | nothing tests a delta pass through the new path | adopted: A14 |
| 13 | candidate binding calls Git without a timeout, so setup can outlive `--total-timeout` | recorded: runner behavior for every caller, outside this slice's scope; no stall has been observed, and a stalled local `git status` is a broken repository the developer sees |
| 14 | `--finding-dispositions-file` is not refused at the wrapper | adopted: `--fi*` refused (A4) |
| 15 | wrapper-only `--help` proves nothing about the runner | adopted: `--help` runs the runner's help after the wrapper's usage (A9) |
| 16 | exit 2 can leave no result file, or a stale one | adopted: documented; each pass gets its own `--out` (A3 covers a bad `--base`) |
| 17 | the baseline section misstates the review-plan requirement | adopted: the controller synthesizes a derived-default plan; the explicit self-review is a skill-text rule, which the caller text keeps |
| 18 | the controller profile probes must call the controller directly | adopted: they do, with the single-shot flags written out |
