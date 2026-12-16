# Count a Codex read that names the saved diff by a relative path

## Problem

`skills/code-review/scripts/review_diff.py` ends `inconclusive` / `diff_not_read` for a Codex reviewer that read the whole saved diff and answered with grounded findings. The private diagnostics say `codex read coverage: 0 of N distinct diff lines returned`.

Improved task outcome: a review or challenge that Codex really completed is no longer thrown away, so the caller does not rerun it by hand or fall to another client.

## Diagnosis

- Symptom and reproduction: from the repository at commit c9e5d63a, `python3 skills/code-review/scripts/review_diff.py --cwd . --mode challenge --snapshot --base c9e5d63a^1 --implementer-family claude --client-order codex --watch none --host local --intent <one sentence>` with codex-cli 0.177.4 (external) ended `diff_not_read`, coverage 0 of 913, on the first try.
- Immediate cause: `codex_turn()` in `skills/code-review/scripts/review_diff_clients.py` counts a `command_execution` item only when `mentions_file()` finds the diff's absolute path (or its realpath) as a substring of the command. Under `--snapshot` the runner starts Codex in the frozen tree (`-C <run dir>/<tree>`) and saves the diff next to that tree, so Codex names it `../change.diff`. No command matches and every page is discarded.
- Falsifying check that was run: the recorded stream of that run holds eight `sed -n 'A,Bp' ../change.diff` commands, each exit 0 and under 16 KiB. Feeding those eight outputs to `Coverage` for the same diff gives 913 of 913. The cause predicts exactly this pair (runner 0, content 913); a reviewer that had not read the diff would give neither.
- Why the rule is wrong against its contract: the contract in `references/diff-first-runner.md` is "commands that name the diff and exit 0 printed it". A relative name from the directory the runner itself chose is a name. Every other client's read check already resolves a relative path from the client's directory (`names_file()`); Codex is the one client without it.
- Complexity: simple. One local cause, one missing test: every Codex fixture names the diff by absolute path.
- The failure was reproduced only under `--snapshot`. The change does not depend on that: a relative name is also possible without `--snapshot`, where the diff sits in the runner's scratch directory under the user's cache directory and is reachable from the checkout by a longer relative path.

## Classification and route

- Artifact classification: `gate implementation` (the runner's read check decides whether a review counts), with its reference text.
- Risk tags (`feature-risk-router`): `shared-gate`. No other tag: no identity, money, data, API contract or rollout path is touched.
- Required gates: this plan before the first edit; a test that fails before the change; `make test`; one independent review and one adversarial challenge through `skills/skill-extraction-workflow/scripts/extraction_review_gate.sh` before push, a delta pass for later non-evidence changes; the private leakage audit through `check-ccl-skills.sh`.
- Skippable: design brief (no visible surface), technical design gate (one repository, one consumer, no external contract), delegation (one slice), terminal contract (no option, output or exit code changes).
- Security questions: no security-sensitive input. The command text is written by the reviewer model; a forged name can only make the runner take an output into account, and that output still has to contain the diff's own lines.
- Implementation owner: `python-service-dev` (loaded); triggered rules: none beyond focused tests and the nearest contract check (`skills/code-review/scripts/AGENTS.md` describes no read rule, unchanged).
- Verifier discovery: `make test` (`test-repo-gates`, `test-regressions-fast`, `test-code-review`) is the authoritative lane named by the root contract; `test_review_diff.sh` is the suite for this file.

## Charter (shared-skill change)

| Field | Answer |
| --- | --- |
| Purpose | Stop the diff-first runner from discarding a Codex review that read the whole saved diff, when Codex names the diff by a relative path. |
| Scope | `code-review` only: the Codex read check in `scripts/review_diff_clients.py`, its suite, and the read rule in `references/diff-first-runner.md`. Source classes: the runner source, its suite, the reference text, one recorded reviewer stream of a failing run. Out of scope: other clients, the prompt, the long-line coverage case, routing surfaces, release. Not an iterative-program source; no watermark. |
| Depth | Tooling change (one check and its test) plus a targeted reference edit. |
| Result classification | Failure/correction: a run ended `diff_not_read` with coverage 0 of 913 while its recorded reads return 913 of 913. |
| Matching analysis | See Diagnosis: the name check knows one spelling of the diff's path; the fixtures only ever used that spelling, so no test could see the gap. Controllable prevention: also match the diff's path from the start directory, and pin the relative spelling in the suite at both the function and the runner level. |
| Failure mode | A weak fix would either stay blind to relative names in a second place (the runner not passing the directory) or accept reads of another file. The decision table rows A8 and A10 to A15 pin both. |
| Lifecycle impact | Review stage only (the runner's verdict). No product intent, design, launch or onboarding change; use without source access is unaffected. |
| Evidence plan | Produced artifacts first: the failing run's result and reviewer stream (kept outside the repository; only counts are cited). Then the runner source, the suite's Codex fixtures, the reference text. External sources: none needed, no public practice is claimed. |
| Completion standard | The new cases fail before and pass after; `make test`; one review and one challenge through the extraction gate with dispositions; the private leakage audit clean; one live Codex run under `--snapshot` that ends conclusive. |

Tier: L2 by shape (a verification gate's verdict), so the three mandatory gates apply in full. This is a defect fix, not a new rule: nothing is added to any skill's instructions, and the reference edit states what the runner does.

Owner map:

| Owner | Direction | Status | Changed file or reason |
| --- | --- | --- | --- |
| `code-review` | owner | updated | `scripts/review_diff_clients.py`, `scripts/test_review_diff.sh`, `references/diff-first-runner.md` |
| `skill-extraction-workflow` | downstream (its gate wraps the runner) | unchanged | `scripts/extraction_review_gate.sh` passes options through and reads no stream |
| `testing-strategy` | sibling | unchanged | no test-layer rule changes; its RED-first rule is applied here |
| `defect-diagnosis` | sibling | unchanged | method applied, nothing new to record |
| `product-rd-workflow` | upstream | unchanged | the shared-gate route is applied as written |
| `review_diff_orca.py` (Orca host path) | sibling path | not-applicable | it never calls `codex_turn`; `--snapshot` is local only |
| Other clients' read checks | sibling | unchanged | they already resolve relative paths through `names_file()` |

## Design

`mentions_file(text, diff_file, cwd)` keeps the absolute-path substring match and adds one more. It computes the diff's path from the directory Codex was started in, both as given and with links resolved, and counts a command in which that path stands as a whole path: not preceded or followed by a character that would make it part of a longer path, a leading `./` aside. `codex_turn()` takes the start directory as a third argument and `Codex.run()` passes its `cwd`. Without a directory the relative match is off.

Nothing the reviewer typed is run, split into shell words or looked up in the file system. Everything else is unchanged: exit code 0, the 32 KiB page bound, and coverage by content (a line counts only when it comes back whole).

### Loosening check

The change widens what the read check accepts, so the accepted class is stated and bounded:

- Newly accepted: a command that holds the diff's path from the start directory as a whole path. The evidence the gate asks for is still supplied in full: every distinct diff line must appear whole in the outputs of matching commands.
- Not weaker than what is accepted today: the absolute rule is a substring match anywhere in the command, so `echo <absolute diff path>; cat other` already matches. In both forms a match only selects an output for content matching and cannot add a line that was not printed.
- The match is on the name, not on the file the shell opened. After a `cd`, or inside a longer quoted name that puts a space before it, the same text can belong to a read of another file. Such a match selects that command's output; it counts for exactly the diff lines the output contains and for nothing else.
- Still not counted, as today: another spelling of the path (`.././change.diff`), a bare name after `cd ..`, a path built from a variable or a glob, and a link to the diff under another name. These reviews end `diff_not_read` as before.

### Alternatives

- Prompt only (tell the reviewer to use the absolute path in every read): keeps the check but depends on the model following it; the prompt already gives the absolute path and Codex still chose the relative one.
- Drop the name requirement and judge by content alone: larger loosening than the defect needs.
- Interpret `cd`, variables or globs: a shell interpreter for a case not observed.
- Split the command into words and ask the file system whether a word is the saved diff. This was built first and went through the review and the challenge. Both passes returned the same two classes of finding: where a word ends when a path holds a comma, an equals sign or a space, and a lookup of reviewer-typed paths that can stall on an unreachable mount. The whole-path text match removes both: a path with punctuation matches as written, and nothing is looked up. The cost is that other spellings of the path no longer count.

## Acceptance (decision table)

Inputs: the command of a Codex `command_execution` item with exit 0 and an output within the page bound, the start directory, the saved diff. Verdict: whether the output is counted toward coverage.

| # | Command holds | Output | Counted | Run verdict when it is the only read |
| --- | --- | --- | --- | --- |
| A1 | the diff's absolute path | whole diff in pages | yes | read (unchanged) |
| A2 | the diff's path from the start directory | whole diff in pages | yes | read (new) |
| A3 | that path inside quotes or a call, as in `open("../change.diff")` | whole diff | yes | read (new) |
| A4 | that path after a leading `./` | whole diff | yes | read |
| A5 | that path where the start directory is reached through a link, written from the link or from its target | whole diff | yes | read |
| A6 | that path with a comma and a space in a directory name | whole diff | yes | read |
| A7 | that path, one page of several | first page | yes | `diff_not_read` while a distinct line is missing |
| A8 | runner with and without `--snapshot`, fake Codex naming the diff relative to its working directory | whole diff | yes | `passed` |
| A9 | that path after a `cd`, so the shell read another file | other content and one diff line | selected; counts that one line | `diff_not_read` |
| A10 | another spelling of the path (`.././change.diff`) | whole diff | no | `diff_not_read` |
| A11 | a longer path that holds it (`sub/../change.diff`, `missing/../../change.diff`, `$d/../../change.diff`, `../change.diff.orig`) | text equal to the diff | no | `diff_not_read` |
| A12 | a path that only looks like it (`ab/change.diff`, `../changeXdiff`) | text equal to the diff | no | `diff_not_read` |
| A13 | a same-name file by any route (`./change.diff`, `../tree/change.diff`, its absolute path) | text equal to the diff | no | `diff_not_read` |
| A14 | a bare name after `cd ..`, or a link to the diff under another name | whole diff | no | `diff_not_read` |
| A15 | the relative path that does not contain the absolute one, no start directory given (omitted or empty) | whole diff | no | `diff_not_read` |
| A16 | the relative path, exit code 1 | whole diff | no | `diff_not_read` |
| A17 | the relative path, output over the page bound | whole diff | no | `diff_not_read` |
| A18 | first page by the relative path, the rest by a command naming the same-name file | whole diff across both | first page only | `diff_not_read` |

## Tests

| Layer | Decision | Command | Cases |
| --- | --- | --- | --- |
| unit | add | `bash skills/code-review/scripts/test_review_diff.sh` (direct `codex_turn` calls, run from inside the start directory so a fallback to the process directory would show) | A2 to A7 and A9 to A18; A1 is covered by the existing page cases |
| integration | add | same suite, fake `codex` under the real runner | A8 |
| E2E / host | run once | the reproduction command above against the live Codex, after the change, with the reviewer's stream and the saved diff captured | a conclusive result; the captured stream replayed through `codex_turn` against the captured diff gives full coverage with the start directory and less without it, which shows the relative match was what counted |
| manual | not applicable | | no visible surface |

RED first: A8 is added before the change and must end `diff_not_read`; the unit cases call the three-argument form and fail before it exists. After the change each new case is walked with its killing mutation; the mutants and the cases that catch them are in `evidence/validation.md`.

Quality checks: domain model, user experience and performance budgets are not applicable (no business state, no visible surface; the added work is two regular-expression searches per command). Observability: the private diagnostics line with the coverage count is unchanged; it is written only for a `diff_not_read` attempt, so the E2E run reads coverage from the replay.

## Changes

- `skills/code-review/scripts/review_diff_clients.py`: `mentions_file`, `codex_turn`, `Codex.run`.
- `skills/code-review/scripts/test_review_diff.sh`: the cases above.
- `skills/code-review/references/diff-first-runner.md`: the Codex read rule.
- `skills/skill-extraction-workflow/references/source-register.md`: the impact-chain row for `code-review`.
- This directory: plan and evidence.

## Out of scope

The read that misses one very long line (coverage N-1 of N), the prompt text, other clients, and any version or release change.

## Status and landing

Status-sync target: the pull request against `main` and `evidence/validation.md` here. Merge stays with the user.
