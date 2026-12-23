# Review passes and dispositions

All passes were answered by Gemini. Codex was tried first and exited within seconds, and was then no longer offered. Before the second delta pass the branch was rebased onto a newer main, so the earlier commit ids are no longer on it.

| Pass | Commit reviewed | Result file | Findings |
| --- | --- | --- | --- |
| Review | `80c9abbd` | `review.json` | 4 P1, 3 P2, 1 P3 |
| Challenge | `c25efce6` | `challenge.json` | 3 P1, 1 P2 |
| Delta 1 | `fb7ae173`, changes since `c25efce6` | `delta-1.json` | 3 P1 |
| Delta 2 | `4f9901e2`, changes since `0d6060f7`, which is `fb7ae173` after the rebase | `delta-2.json` | 3 P2 |
| Delta 3 | `8c7458e8`, changes since `4f9901e2` | `delta-3.json` | none |

The result files are as the reviewer returned them, except that the local diagnostics path is removed and one citation in `delta-1.json` is split so that the reference check can resolve it.

An earlier challenge of `3112ad92` gave no verdict, because the working tree changed while it ran. Its notes were read as leads and led to the fixes in `285d3472`.

Gate-fireability applicability: yes. The challenge focus asked for commands that reach a main checkout without a refusal.

## Review

| Severity | Finding | Disposition |
| --- | --- | --- |
| P1 | A failing guard is silent for shell writes | fixed: a warning is returned; tests for timeout, crash, bad output and a missing tool |
| P1 | Any mention of creating a worktree excuses a write to a new directory | fixed: the exception was removed |
| P1 | The skill told agents to write an ignore file that the guard refuses | fixed: the instruction was replaced |
| P1 | Scratch repositories are refused from a session outside any repository | fixed, with tests |
| P2 | Shared skill text is not checked while another policy asks; `workdir` is not used to recognise a temporary repository | first part fixed; second part rejected, because repositories in a temporary directory count as scratch by design |
| P2 | A symlinked parent directory breaks the ignored-file exception | false positive: probes p12 and p12b pass on the guard as it was reviewed; the probes were kept |
| P2 | The handbook and the evidence claim more about other hosts than was tested | fixed: both were reworded |
| P3 | A test helper does not check for a refusal | fixed |

## Challenge

| Severity | Finding | Disposition |
| --- | --- | --- |
| P1 | Many directories in one command can exceed the time limit; the branch check runs twice | fixed: the second branch check is gone. The rest is accepted: before that fix, 100 directories took 4.7 s on a machine under heavy load, within the 6 s limit, and a timeout gives a warning |
| P1 | A command that creates a worktree in an ignored place is not refused | the behavior is right for a feature branch and now tested; the text said otherwise and was corrected. The one case left, a new worktree on the default branch edited in the same command, is listed in the plan |
| P1 | OpenCode and Antigravity pass the command's directory as the session's | the text was corrected: what counts is the repository the command starts in, on every host |
| P2 | A temporary repository with a separate git directory is not recognised from its worktrees | deferred: it affects temporary directories only; listed in the plan |

## Delta 1

| Severity | Finding | Disposition |
| --- | --- | --- |
| P1 | The text promises a check by the directory a command starts in, but the code used the session's | fixed, with a test |
| P1 | More checkouts in a temporary directory count as scratch than the plan lists | fixed: the plan now lists them |
| P1 | The exception for ignored places does not apply with a marker or a second worktree | fixed: the text was corrected |

## Delta 2

| Severity | Finding | Disposition |
| --- | --- | --- |
| P2 | The skill names only one of the two ways on from a refusal | fixed |
| P2 | The README claims too much for the marker | fixed |
| P2 | The new test misses the ordinary path | fixed: it covers both, and fails when the start directory is not passed on |
