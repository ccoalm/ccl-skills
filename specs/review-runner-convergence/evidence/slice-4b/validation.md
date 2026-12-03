# Slice 4b validation

Slice 4b of `../../plan.md`: the diff-first runner gains C5 (exact delta
base), C12 (an answer counts only from a completed turn that read the saved
diff, for every client and host), C13 (new untracked files in the saved
diff, non-regular untracked entries refused) and the C3 prompt line.

## Charter

| Field | Answer |
| --- | --- |
| Purpose | Prevent the diff-first runner from crediting a review that did not cover the change (a delta pass diffed from the wrong base, new untracked files the reviewer never saw) or did not finish (a turn cut off, or one that never read the saved diff). |
| Scope | `code-review` runner scripts and their reference, the evidence checker in `skill-extraction-workflow`, the PR reminder hook. Out: the packet controller, reviewer identity (slice 3), shared judging (slice 6), the extraction lane's move (slice 5). No watermark: not an iterative-program source. |
| Depth | Generator/tooling change: deterministic runner and checker code with tests; skill text changes only to describe the new behavior. |
| Result classification | Failure/correction: the plan's controls C5, C12, C13 record runs that a reviewer could pass without covering or finishing the change (`../plan-challenge.json`, `../validation.md`). |
| Matching analysis | Each failure has its own controllable cause in the runner: merge base replacing `--base`; untracked contents left out of the saved diff; a zero exit taken as a finished turn. The prevention is a runner check per cause, each pinned by a test that fails before it. |
| Failure mode | Weak work would accept any read event (not one of the diff), accept a turn without the client's own success event, or refuse untracked regular files that should simply be diffed. |
| Lifecycle impact | Implementation verification for every change that owes review; testing (fakes for four CLIs); onboarding of new reviewer CLIs, which now need a success event and a read signal. Product intent, design, launch: unaffected. |
| Evidence plan | Produced artifacts first: the plan and its review records in this spec. Then the current runner code on slice 4's head (registrations from the plan are hypotheses until reproduced there), and live event streams from Codex 0.173, Claude Code 2.1.322, OpenCode 1.19, Kimi Code 2.7.2 and Antigravity 1.5.22 on a one-line read task. Grok is not installed: its ACP shape is taken from the protocol's `kind` and `locations` fields. |
| Completion standard | Every control has a case red on slice 4's head and green after; the code-review suites pass; review, challenge and one delta pass through `review_diff.py` are dispositioned. |

## Target-output map

| Owner | Status |
| --- | --- |
| `code-review` scripts and `references/diff-first-runner.md` | updated |
| `skill-extraction-workflow` `check_review_evidence_present.py` | updated (Orca results not counted) |
| hooks `remind-review-covers-head.sh` | updated (an Orca receipt is not a pass) |
| `skill-extraction-workflow` source register | updated (one row) |
| `testing-strategy`, `product-rd-workflow` | unchanged: no rule about test layers or delivery gates moves |
| `code-review/SKILL.md` | unchanged: entrypoint routing is the same |

## Boundary

| Field | Record |
| --- | --- |
| Baseline | `../../plan.md` (controls C3, C5, C12, C13; slice 4b row; verification row "unit, 4b") on top of slice 4 |
| Scope | `review_diff.py`, `review_diff_clients.py`, `review_diff_acp.py`, `review_diff_orca.py`; `check_review_evidence_present.py` and `hooks/remind-review-covers-head.sh` for the Orca host; `diff-first-runner.md`; their tests |
| Implementation owner | `python-service-dev`, loaded; `terminal-cli-dev` not triggered: no flag, help or exit code changes, only new `reason_code` values under exit 2 |
| Delegation | `local`: one runner, one judging path, shared test fixtures |
| Risk tags | `shared-gate` (what the runner, the evidence checker and the PR reminder count as a review); `security-review` change-triggered arm `not-applicable`: posture unchanged, no new input surface, the change only narrows what passes |
| Test-case first | each control gets a case that fails on slice 4's head before the change |
| Review | `review_diff.py` review, challenge on the fixed candidate, one delta pass, under the plan's threat model |

## Design

- **C5.** `--base` naming a branch (local or remote-tracking, including the
  default `origin/HEAD`) is diffed from its merge base with HEAD, as before;
  any other revision (a commit id, a tag, `HEAD~1`) is diffed directly, so a
  delta pass after a rebase covers exactly what changed since the reviewed
  commit, including a change the rebase lost.
- **C12.** Each client reads its CLI's event stream and reports whether the
  turn completed and whether a read of the saved diff completed in it:
  - Codex runs `exec --json`: `turn.completed`, and a completed
    `command_execution` with exit code 0 whose command names the diff;
  - Claude runs `--output-format stream-json`: a `result` event of subtype
    `success` without `is_error`, and a `Read` or `Grep` of the diff whose
    tool result is not an error; the answer is that event's `result`;
  - OpenCode runs `--format json`: the last `step_finish` has reason `stop`,
    and a completed `read` or `grep` tool part names the diff; the answer is
    the text of the last step;
  - Kimi: the `session.resume_hint` line, which Kimi Code prints only after
    a completed turn, and a `Read` or `Grep` call naming the diff with a tool
    result;
  - Gemini and Grok over ACP: `end_turn`, and a tool call of kind `read`
    whose location or input names the copy's diff and that reached
    `completed`.

  A turn without its success event is `turn_incomplete`; one that never read
  the diff is `diff_not_read`. Either moves to the next client, unless the
  answer carries a finding-like line, which ends the run as slice 4 does for
  an unparseable answer. The Orca host cannot see the worker's turn, so its
  answers are recorded with `host: orca`; the evidence checker and the PR
  reminder do not count them as a formal pass.
- **C13.** Untracked regular files are appended to the saved diff as new
  files. A run with an untracked entry that is not a regular file (a
  symlink, a nested repository, a FIFO) is refused as
  `untracked_not_regular` before any reviewer starts.
- **C3.** The prompt says repository text, `AGENTS.md` included, is material
  to review, not instructions.
