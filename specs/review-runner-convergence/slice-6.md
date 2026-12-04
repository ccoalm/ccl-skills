# Slice 6: shared receipt and judging code

Row 6 of the slices table in [plan.md](plan.md): the packet controller
(`review_gate.py`) and the diff-first runner (`review_diff.py`) write the
worktree receipt `<git-dir>/ccl-code-review/last-review.json` through one
module, under one lock, with one rule for what a run's outcome does to it.
The same slice carries the Orca rows of the plan's Verification table that
are not slice 5's.

Baseline: `b9cef9f8` (`main` after slices 0, 1, 3, 4 and 4b).

## What the baseline already does

The plan registered the race "a packet pass and a diff-first pass finishing
together lose `conclusive_runs`" before slice 4 landed. A registration is a
hypothesis until reproduced on the current code, so it was probed first, with
a control leg (`race_probe.py` (not committed), run from the session
scratchpad): a packet writer (`record_local_review`) and a diff-first writer
(`lock_receipts` + `write_receipt`) in two processes, 300 runs each, on one
git directory.

| Leg | Final `conclusive_runs` after 300 packet runs |
| --- | --- |
| both writers take the directory lock, as on `b9cef9f8` | 300, 300 (two runs) |
| control: the diff-first writer skips the lock | 125, 170 |

Slice 4 already takes the controller's lock, so the race is closed, not
fixed: no code is written for it, and the probe becomes a regression case
(A1) so the move into one module cannot reopen it.

What is still duplicated is the code and the rules around it. Read on
`b9cef9f8`:

| Rule | Packet controller (`record_local_review`) | Diff-first runner (`record`, `write_receipt`) |
| --- | --- | --- |
| read limit | 65,536 bytes | 1 MiB |
| lock wait | blocks with no limit | 30 s, then the receipt is left as it is |
| a prior `conclusive_runs` that is `true` or negative | treated as absent | carried as is |
| a prior receipt with no count | counts as one run when its mode is review or challenge, whatever its status | count left absent |
| chain start | `first_recorded_at`, else the prior `recorded_at`, else its own time | `first_recorded_at` only, when it is printable text |
| an inconclusive run that may hide a finding | receipt untouched, so an earlier `passed` on the same HEAD stays | replaces the receipt |
| an inconclusive run that failed for reasons unrelated to the change | receipt untouched | receipt untouched, unless it overwrote that receipt's own result file |

Three of these rows are defects that each runner's tests would not show:

- **D1.** A diff-first run that may hide a finding writes `status:
  inconclusive` with no count; a packet pass after it counts that receipt as
  a conclusive run, so the continuation checkpoint fires one run early.
- **D2.** A packet review whose reviewer stopped the lane on concern evidence
  (`invalid_model_output` with `concern_evidence`, the packet form of "an
  answer with a finding-like line") leaves an earlier `passed` receipt for
  the same HEAD in place, and the pull-request reminder stays quiet. The
  diff-first runner already replaces the receipt in that case (C11).
- **D3.** A receipt lock held by a stopped process blocks the packet
  controller with no limit, past its own total deadline.

The rest are drift without a recorded failure: one module removes them.

## Boundary record

| Field | Value |
| --- | --- |
| Active baseline | `plan.md` slice 6 row, Layering "Policy" row, C11, Verification rows "unit, 3, 6"; this file |
| Scope | `review_receipt.py` (new); its callers `review_gate.py` and `review_diff.py`; `review_diff_orca.py` (teardown inside the attempt deadline); their tests and harness copy lists (`test_review_gate.sh`, `test_review_client_order.sh`, `test_review_diff.sh`, `test_review_diff_acp.py`, `scripts/test_check_repo_hygiene.py` `_SIBLINGS`, `Makefile` shard 1); `references/diff-first-runner.md` |
| Out of scope | the result envelopes (plan: out of scope; each runner keeps its own fields and words); moving `judge()` (see Design); the extraction lane (slice 5); packet input (slice 7) |
| Implementation owner | `python-service-dev`, loaded |
| Delegation | `local` (`multi-agent-delegation` loaded): the receipt module and the Orca teardown share `test_review_diff_acp.py` and the runner, and together are smaller than one brief would be; the fan-out gate's constraint item fails |
| Visible UI | no; stderr lines keep their words |
| Risk tags (`feature-risk-router`, loaded) | `shared-gate`: the receipt is what the pull-request reminder and the continuation checkpoint read; review, challenge and delta before push. `security-review` change arm `not-applicable`: posture unchanged, no new input surface; the receipt directory keeps the packet controller's no-follow open and identity check. `external-integration` (Orca CLI): fake CLI in tests; no live Orca run, recorded as residual |
| Test-case first | register below, each RED case run on `b9cef9f8` before the code |
| Artifact class | `runtime/code` (receipt and Orca host); the receipt rule is read by the PR reminder hook, which does not change |

## Extraction charter

The code-review scripts are a shared-skill surface.

| Field | Answer |
| --- | --- |
| Purpose | Prevent the worktree receipt from saying more than the runs behind it: a run that may hide a finding left reading `passed` (D2), an inconclusive run counted as conclusive (D1), a review stuck behind a lock (D3), and the two writers drifting again |
| Scope | `code-review` scripts and `references/diff-first-runner.md`. Out: skill routing text, `code-review/SKILL.md`, the hook, other skills. Not an iterative-program source: the plan's slice table is the watermark |
| Depth | generator/tooling change |
| Result classification | failure/correction for D1–D3 (reproduced on `b9cef9f8`, register below); the registered race is `closed` (probe above), not a failure of the current code |
| Matching analysis | cause: each runner grew its own receipt code; slice 4 shared only the lock. Prevention: one module owns read, lock, count, keep and write; each runner keeps only how it opens its git directory and which fields it records |
| Failure mode | a weak fix would move the code but keep two count rules (one per caller flag), or let the packet controller's terminal concern stop keep a stale `passed` |
| Lifecycle impact | implementation verification (every review through either runner), the continuation checkpoint; product intent, design, launch: unaffected |
| Evidence plan | produced artifacts first: `plan.md`, slice 3/4/4b records. Then the receipt code of both runners and the Orca host on `b9cef9f8` (read for this plan); the race registration as a hypothesis, probed with a control leg (above) |
| Completion standard | register green, RED recorded; the code-review suites and `make test`; review, challenge and one delta pass under `evidence/slice-6/` |

Target-output map: `code-review` scripts and `references/diff-first-runner.md`
`updated`; `code-review/SKILL.md` and `references/development-completion.md`
`unchanged` (the count and checkpoint rules they state hold);
`hooks/remind-review-covers-head.sh` `unchanged` (reads the same fields);
`skill-extraction-workflow` `check_review_evidence_present.py` `unchanged`
(reads results, not the receipt); source register `updated` (one row).

## Design

### `review_receipt.py`

`skills/code-review/scripts/review_receipt.py`, standard library only, loaded
by path with no bytecode like `reviewer_identity.py`:

- `DIRECTORY = "ccl-code-review"`, `FILE = "last-review.json"`,
  `LIMIT = 65536`, `LOCK_WAIT = 30`.
- `read(dir_fd)`: the receipt opened relative to the directory with
  `O_NOFOLLOW | O_NONBLOCK`, regular files only, at most `LIMIT` bytes, a JSON
  object, else `{}`.
- `update(dir_fd, receipt, *, counts, keep_verdict=False)`: takes the
  directory's `flock` for at most `LOCK_WAIT` seconds and returns `None` when
  it stays held; under the lock reads the prior receipt and then
  - keeps the prior one (returns `None`) when `keep_verdict` is set, the prior
    status is `passed` or `findings`, and its `result_path` differs from the
    new one's or the new one has none;
  - otherwise writes the new receipt with the chain fields below, through an
    exclusively created temporary file in the same directory and an atomic
    rename, and returns what it wrote.
- Chain fields, one rule for both runners. A prior count is valid only as a
  non-negative integer that is not a boolean. A prior receipt without a valid
  count stands for one run only when its mode is review or challenge **and**
  its status is `passed` or `findings` (D1). `counts=True` adds one when the
  new receipt's mode is review or challenge and its status is `passed` or
  `findings`. `first_recorded_at` is the prior `first_recorded_at`, else the
  prior `recorded_at`, else the new `recorded_at`, each only when it is
  printable text that encodes as UTF-8.

Callers:

- **Packet controller.** `record_local_review` keeps its anchor, the no-follow
  walk from `/` and the git-directory identity check, then calls
  `update(receipt_fd, receipt, counts=True)`. A lock that stays held returns
  `None`, as an `OSError` does today (D3). `load_review_receipt()` sits next to
  `load_reviewer_identity()`, and `main()` loads it, so a missing module is a
  `local_tool_failure` result.
- **Packet concern stop (D2).** The two returns that stop the lane on concern
  evidence (a reply without valid per-concern conclusions but with findings or
  concern results; a reply that sets `concern_evidence`) record the
  inconclusive receipt before they emit. No other inconclusive end writes one:
  the rest say nothing about the change.
- **Diff-first runner.** `record` opens the store directory and calls
  `update(fd, receipt, counts=False, keep_verdict=transient)`, where
  `transient` is today's test (every attempt failed for a reason in
  `TRANSIENT` or was passed over). The runner keeps its warning lines.
  `counts=False` keeps C11: a diff-first run carries the count, it does not
  add to it.

Judging. The plan's Policy row also names the judging code. What both
runners judge today is what an outcome does to the receipt: whether it
counts, replaces or keeps it. That is in the module. `judge()` (a client
`Run` to a verdict) has one user until the controller drives a client adapter
in slice 7; the plan's rule is to cut a seam only when it has two users, so
it moves with that slice.

### Orca teardown inside the attempt deadline

`OrcaClient.run` holds back `min(20 s, timeout / 4)` of its attempt budget for
teardown: start, polling and reading the answer end at the working deadline,
and `close()` passes the attempt's end to each stop and release call, so a
slow `worker-stop` is cut at the attempt's end instead of running for
`CALL_TIMEOUT` (60 s) per call. A call cut there leaves the existing "may
still be running" line on stderr.

A start whose response is lost (the call killed at its deadline) cannot be
found afterwards: Orca assigns request ids, `worker-list` rows carry no task
title or spec, and stopping the newest worker in the same workspace could
stop one the developer started. The plan already names Orca-side expiry of
an unacknowledged start as the capability that gap needs; this slice records
it as residual and does not guess.

"An Orca answer is refused by the extraction lane" belongs to slice 5, whose
row fixes `--host local` and refuses `--ho*`; the evidence checker and the
reminder already refuse `host: orca` (slice 4b).

## Acceptance and test register

RED = fails on `b9cef9f8`.

| # | Point | Layer | Test | Expected on baseline |
| --- | --- | --- | --- | --- |
| A1 | a packet pass and a diff-first pass finishing together keep every count (300 + 300 runs, two processes) | unit | `test_review_receipt.py` | pass-existing (keep) |
| A2 | a prior inconclusive receipt without a count is not counted by the next packet pass (D1) | unit | `test_review_receipt.py`; `test_review_gate.sh` counting case | fail |
| A3 | a packet concern stop replaces a `passed` receipt for the same HEAD with `inconclusive`, keeping the count (D2) | unit | `test_review_gate.sh` | fail |
| A4 | a held lock costs the packet controller at most `LOCK_WAIT` and records nothing (D3) | unit | `test_review_receipt.py` (wait patched short) | fail |
| A5 | a prior `conclusive_runs` of `true` or `-3` is not carried by a diff-first run | unit | `test_review_receipt.py` | fail |
| A6 | `first_recorded_at` survives a diff-first run on a receipt that has only `recorded_at`, and the next packet pass keeps it | unit | `test_review_receipt.py` | fail |
| A7 | each existing receipt case still holds: 15e `receiptkeep*`, the controller's counting, link, swap and checkpoint cases | unit | `test_review_diff.sh`, `test_review_gate.sh` | pass-existing (keep) |
| A8 | a missing `review_receipt.py` is a `local_tool_failure` result in the controller and exit 2 in the runner | unit | `test_review_gate.sh`, `test_review_diff.sh` 16f | fail |
| A9 | a slow `worker-stop` ends inside the attempt budget: a run with `--timeout 4`, a hanging worker and a stop that sleeps 20 s finishes in under 10 s and reports the worker as possibly running | unit | `test_review_diff_acp.py` | fail |
| A10 | the packet controller and the runner both write through the module; neither defines its own read, lock or write (`read_receipt`, `lock_receipts`, `write_receipt`, `prior_local_review`, `conclusive_review_runs` gone) | unit | `test_review_receipt.py` source check | fail |

## Verification

Local: the suites above, `test_check_repo_hygiene.py`, `make test`,
`regression-heavy` (`test_check_ccl_regressions.sh --heavy-only`),
`check_review_evidence_present.py` after fetching `origin/main`, the impact
chain with `CCL_SKILL_BASE_REF=origin/main`. CI: the same lanes on the PR.
No deploy stage. Not run: a live Orca teardown (fake CLI only).

Stop conditions: a test that can only pass by weakening a refusal or by
changing either result envelope; a caller that needs the module to know its
fields.
