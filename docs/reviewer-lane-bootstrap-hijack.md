# Closed: did the session-start text break the independent reviewers?

Status: closed on 2026-08-10. The failure could not be reproduced, and the cause first given for it was wrong. Nothing is left to fix. This page keeps what was observed, why the first explanation failed, and one real defect found on the way.

## What was reported

A change to a shared skill needs a review and a challenge from a model of another family than the author's. With Claude as the author, every other reviewer failed through the `code-review` runner:

| Reviewer | Result | Reason given |
| --- | --- | --- |
| Codex, twice, the second time with a smaller diff | inconclusive | `invalid_model_output`, not eligible for handing over to the next reviewer |
| Kimi | inconclusive | `tool_boundary_violation` |
| OpenCode | inconclusive | `transport_unverifiable` / `review_run_failed` |

A later run on another change failed in the same way for both modes (packets `6d6e2e86…` and `a7495373…`). Because Codex had returned bad content, not a transport error, the runner stopped and never tried Kimi or OpenCode.

Calling the tools directly did not help. `codex exec` announced which skill it would use and stopped, or returned nothing with exit code 0, even outside the repository. `kimi -p` spent its answer discussing which skill the task belonged to. All three tools were installed and logged in (`codex-cli 0.147.0`, `kimi 0.34.0`, `opencode 1.18.15`).

While it lasted, no change to a shared skill could get the independent review the rules require.

## The explanation that was wrong

The report blamed the ccl-skills plugin. Its hooks add routing instructions to every session, so a reviewer would treat "review this diff" as a task to route and would answer with a routing statement.

That cannot be the mechanism. `codex_review.sh` already started the reviewer with `codex exec --disable hooks`, and it refuses to run (`codex_hook_disable_unavailable`) when Codex does not support switching hooks off. That code was there from the first commit, `fb5da95`, so it was active when the failures happened.

## What the check on 2026-08-10 showed

The condition for closing was fixed in the report: with same-family reviewers excluded, `review_gate.sh` returns a result that matches the schema, with `findings` as a list and a status other than `inconclusive`. On commit `f3b18cf` it did:

| Input | Mode | Result |
| --- | --- | --- |
| A 19-line test diff, `codex_review.sh` directly | review | 1 finding, P0 |
| The same diff through `review_gate.sh` | review | 3 findings and 5 concern results |
| A real change (47 files, 189 KB) | review | 2 findings, P1 (packet `ed862d10…`) |
| The same change | challenge | 1 finding, P1 (same packet) |

All three runs through the runner chose Codex and correctly skipped Claude as `same_family_as_implementer`.

**Why it failed earlier cannot be determined.** The inputs and outputs of the failed runs were never saved; only their hashes appear in text. It may have been the model or version at the time, or the way the tool was called. This page does not guess.

The lesson: save the input and the result of every review. Otherwise nobody can investigate a failure afterwards.

## A real defect in the runner

Challenge mode had three undocumented requirements. Missing any of them stopped the run with `next_action: stop_reviewer_lane`, which looks the same as a broken reviewer:

| Requirement | Message |
| --- | --- |
| `--focus` is not empty | `challenge mode requires a non-empty --focus` |
| `--challenge-budget` is positive | `challenge mode requires a positive challenge budget` |
| `--challenge-index` starts at 1 | `--challenge-index must be within the challenge budget` |

The third was a defect: the default was `0`, which challenge mode never accepts. It is fixed ([specs/012](../specs/012-challenge-index-default/plan.md)). Without the flag, the value now follows from the kind of run: `0` outside challenge mode, `1` for a challenge that is not part of a tracked series, and `autonomous_review_index - 1` for one that is. A value you pass yourself is still checked as before.

## Fixes that were considered

None is needed. Three were proposed: switch hooks off when starting the reviewer (already in place), have the wrapper set a variable that tells the hook to stay silent, or add a sentence to the injected text that exempts reviewers. The last was considered the weakest, because a reviewer that follows injected text by mistake cannot be trusted to follow one more sentence of it.
