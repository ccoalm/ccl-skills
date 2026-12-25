# Closed: did the session-start text break the independent reviewers?

Status: closed on 2026-08-10. The failure could not be reproduced, and the cause first given for it was wrong. Nothing is left to fix. This page records what was observed, why the first explanation was wrong, and one real defect found along the way.

## What was reported

A change to a shared skill that goes beyond wording needs two passes by a model from a different family than the author's: a review, and a challenge that tries to break the change. With Claude as the author, every other reviewer failed through the `code-review` runner:

| Reviewer | Result | Reason given |
| --- | --- | --- |
| Codex, twice, the second time with a smaller diff | inconclusive | `invalid_model_output`, which does not allow a switch to the next reviewer |
| Kimi | inconclusive | `tool_boundary_violation` |
| OpenCode | inconclusive | `transport_unverifiable` / `review_run_failed` |

Later, both passes on another change failed the same way with Codex (inputs `6d6e2e86…` and `a7495373…`). Because Codex had returned bad content, not a transport error, the runner stopped there and never tried Kimi or OpenCode.

Calling the tools directly did not help. `codex exec` announced which skill it would use and stopped, or returned nothing with exit code 0, even outside the repository. `kimi -p` used its whole answer to discuss which skill the task belonged to and was then cut off. All three tools were installed and logged in (`codex-cli 0.147.0`, `kimi 0.34.0`, `opencode 1.18.15`).

While it lasted, changes to shared skills landed without the independent review that the rules require.

## The explanation that was wrong

The report blamed the ccl-skills plugin. Its hooks add routing instructions to every session, so a reviewer would treat "review this diff" as a task to route and would answer with a routing statement.

That cannot be the mechanism. `codex_review.sh`, the script that ran Codex at the time and has since been removed, already started the reviewer with `codex exec --disable hooks`. It refused to run (`codex_hook_disable_unavailable`) when Codex did not support switching hooks off. That code was already there when the failures happened: the check on 2026-08-10, described below, found it in `fb5da95`, the first snapshot of an earlier history that is not part of this repository. This repository's own first commit, `206facb3`, contains it too.

One observation in the report does not depend on that explanation: at every start Codex said `Skill descriptions were shortened to fit the skills context budget`, so the list of skills alone was already crowding the reviewer's context.

## What the check on 2026-08-10 showed

The report itself named the only condition for closing it: with same-family reviewers excluded, `review_gate.sh --mode review` returns a result that matches the schema, with `findings` as a list and a status of `passed` or `findings`, not `inconclusive`. Anything that merely looks as if it works again does not count. On 2026-08-10 the condition was met:

| Input | Mode | Result |
| --- | --- | --- |
| A 19-line test diff, `codex_review.sh` directly | review | 1 finding, P0 |
| The same diff through `review_gate.sh` | review | 3 findings, and answers on all 5 risk areas it was asked about |
| A real change (47 files, 189 KB) | review | 2 findings, P1 (input `ed862d10…`) |
| The same change | challenge | 1 finding, P1 (same input) |

All three runs through the runner chose Codex and correctly skipped Claude as `same_family_as_implementer`. Kimi and OpenCode were not tested again.

**Why it failed earlier cannot be determined.** The inputs and outputs of the failed runs were never saved; only their hashes were written down. It may have been the model or version at the time, or the way the tool was called. This page does not guess.

The lesson: save the input and the result of every review. Otherwise nobody can investigate a failure afterwards. (`review_diff.py`, the runner used for daily reviews today, writes its result to a file by default.)

## A real defect in the runner

Challenge mode had three undocumented requirements. Missing any of them stopped the run with `next_action: stop_reviewer_lane`, which looks the same as a broken reviewer:

| Requirement | Message |
| --- | --- |
| `--focus` is not empty | `challenge mode requires a non-empty --focus` |
| `--challenge-budget` is positive | `challenge mode requires a positive challenge budget` |
| `--challenge-index` starts at 1 | `--challenge-index must be within the challenge budget` |

The third was a defect: the default was `0`, which challenge mode never accepts. It is fixed ([specs/012](https://github.com/ccoalm/ccl-skills/blob/5d02059a75c5d46042b41763550dcc4ae7624636/specs/012-challenge-index-default/plan.md)). Without the flag, the value now follows from the kind of run: `0` outside challenge mode, `1` for a single challenge, and one less than `--autonomous-review-index` for a challenge in a recorded series, where round 1 is the review. A value you pass yourself is still checked as before.

## Fixes that were considered

None turned out to be needed. Three were proposed: switch hooks off when starting the reviewer (already in place), have the wrapper set an environment variable that keeps the hook from injecting anything, or add a sentence to the injected text that exempts reviewers. The second was considered the easiest to control, because the script decides which sessions are exempt, not the host's configuration. The last was considered the weakest, because a reviewer that follows injected text by mistake cannot be trusted to follow one more sentence of it.
