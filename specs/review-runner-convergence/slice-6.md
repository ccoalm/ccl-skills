# Slice 6: shared receipt and judging code

Row 6 of the slices table in [plan.md](plan.md): the packet controller
(`review_gate.py`) and the diff-first runner (`review_diff.py`) write the
worktree receipt `<git-dir>/ccl-code-review/last-review.json` through one
module, under one lock, with one rule for what a run's outcome does to it.
The slice also covers the Orca items in the plan's Verification table that
do not belong to slice 5.

Baseline: `b9cef9f8` (`main` after slices 0, 1, 3, 4 and 4b).

## What the baseline already does

The plan recorded the race "a packet pass and a diff-first pass finishing
together lose `conclusive_runs`" before slice 4 landed. A recorded defect is
a hypothesis until it reproduces on the current code. A probe (not
committed) ran a packet writer (`record_local_review`) and a diff-first
writer (`lock_receipts` + `write_receipt`) in two processes, 300 runs each,
on one git directory, with a control leg.

| Leg | Final `conclusive_runs` after 300 packet runs |
| --- | --- |
| both writers take the directory lock, as on `b9cef9f8` | 300, 300 (two runs) |
| control: the diff-first writer skips the lock | 125, 170 |

Slice 4 already takes the controller's lock, so the race is closed. No code
is written for it; the probe becomes regression case A1, so moving the code
into one module cannot reopen it.

What is still duplicated is the code and its rules. Read on `b9cef9f8`:

| Rule | Packet controller (`record_local_review`) | Diff-first runner (`record`, `write_receipt`) |
| --- | --- | --- |
| read limit | 65,536 bytes | 1 MiB |
| lock wait | blocks with no limit | 30 s, then the receipt is left as it is, with a warning |
| a prior `conclusive_runs` that is `true` or negative | treated as absent | carried as is |
| a prior receipt with no count | counts as one run when its mode is review or challenge, whatever its status or host | count left absent |
| chain start | `first_recorded_at`, else the prior `recorded_at`, else its own time | `first_recorded_at` only, when it is printable text |
| an inconclusive run that may hide a finding | receipt untouched, so an earlier `passed` on the same HEAD stays | replaces the receipt |
| an inconclusive run that failed for reasons unrelated to the change | receipt untouched | keeps a verdict when the final status is inconclusive, the overall reason is transient and every attempt failed transiently or was passed over, unless the run overwrote that receipt's own result file; with no verdict to keep, it writes its own receipt |

Three of these rows are defects that neither runner's own tests catch:

- **D1.** The packet controller counts any prior receipt without a count as
  one conclusive run. A diff-first run that may hide a finding writes
  `status: inconclusive` with no count, and an Orca worker's pass is written
  with no count; the next packet pass counts either one, so the continuation
  checkpoint fires a run early.
- **D2.** The packet controller leaves an earlier `passed` receipt for the
  same HEAD in place when the run that followed may hide a finding: the
  reviewer stopped the lane on concern evidence (`invalid_model_output` with
  `concern_evidence`, through either of its two returns), or validated
  findings arrived after the gate's deadline (`gate_timeout` with
  `unbound_findings`). The pull-request reminder stays quiet. The diff-first
  runner already replaces the receipt in its own form of this case (C11).
- **D3.** When a stopped process holds the receipt lock, the packet controller
  waits forever, past its own total deadline.

The other rows are drift with no recorded failure. One module removes them.

## Boundary record

| Field | Value |
| --- | --- |
| Active baseline | `plan.md` slice 6 row, Layering "Policy" row, C11, Verification rows "unit, 3, 6"; this file |
| Scope | `review_receipt.py` (new); its callers `review_gate.py` and `review_diff.py`; `review_diff_orca.py` (teardown inside the attempt deadline); their tests and harness copy lists (`test_review_gate.sh`, `test_review_client_order.sh`, `test_review_diff.sh`, `test_review_diff_acp.py`, `scripts/test_check_repo_hygiene.py` `_SIBLINGS`, `Makefile` shard 1); `references/diff-first-runner.md` |
| Out of scope | the result envelopes (out of scope in the plan; each runner keeps its own fields and words); moving `judge()` (see Design); the extraction lane (slice 5); packet input (slice 7); what `--mode complete` checks before it records a pass (staged-chain semantics, out of scope in the plan) |
| Implementation owner | `python-service-dev`, loaded |
| Delegation | `local` (`multi-agent-delegation` loaded): the receipt module and the Orca teardown share `test_review_diff_acp.py` and the runner, and together they are smaller than one brief; the fan-out gate's constraint item fails |
| Visible UI | no; stderr lines keep their words |
| Risk tags (`feature-risk-router`, loaded) | `shared-gate`: the receipt is what the pull-request reminder and the continuation checkpoint read; review, challenge and delta before push. `security-review` change arm `not-applicable`: posture unchanged, no new input surface; the receipt directory keeps the packet controller's no-follow open and identity check. `external-integration` (Orca CLI): fake CLI in tests; no live Orca run, recorded as residual |
| Test-case first | register below, each RED case run on `b9cef9f8` before the code |
| Artifact class | `runtime/code` (receipt and Orca host); the PR reminder hook reads the receipt and does not change |

## Extraction charter

The code-review scripts are a shared-skill surface.

| Field | Answer |
| --- | --- |
| Purpose | Stop the worktree receipt from saying more than the runs behind it: a run that may hide a finding left reading `passed` (D2), an inconclusive or informal receipt counted as a conclusive run (D1), a review stuck behind a lock (D3), and the two writers drifting apart again |
| Scope | `code-review` scripts and `references/diff-first-runner.md`. Out: skill routing text, `code-review/SKILL.md`, the hook, other skills. Not an iterative-program source: the plan's slice table is the watermark |
| Depth | generator/tooling change |
| Result classification | failure/correction for D1–D3 (reproduced on `b9cef9f8`, register below); the recorded race is `closed` (probe above), not a failure of the current code |
| Matching analysis | cause: each runner grew its own receipt code, and slice 4 shared only the lock. Prevention: one module owns read, lock, count, keep and write; each runner keeps only how it opens its git directory, which fields it records and when it calls |
| Failure mode | a weak fix would move the code but keep two count rules (one per caller flag), or let one of the packet controller's finding-carrying stops keep a stale `passed` |
| Lifecycle impact | implementation verification (every review through either runner), the continuation checkpoint; product intent, design, launch: unaffected |
| Evidence plan | produced artifacts first: `plan.md`, the slice 3/4/4b records. Then the receipt code of both runners and the Orca host on `b9cef9f8` (read for this plan); the recorded race, probed with a control leg (above); the independent plan review (`evidence/slice-6/validation.md`) |
| Completion standard | register green, RED recorded; the code-review suites and `make test`; review, challenge and one delta pass under `evidence/slice-6/` |

Target-output map:

- `updated`: the `code-review` scripts, `references/diff-first-runner.md`,
  and the source register (one row).
- `unchanged`: `code-review/SKILL.md` and
  `references/development-completion.md` (the count and checkpoint rules they
  state still hold); `hooks/remind-review-covers-head.sh` (reads the same
  fields); `skill-extraction-workflow` `check_review_evidence_present.py`
  (reads results, not the receipt).

## Design

### `review_receipt.py`

`skills/code-review/scripts/review_receipt.py` uses only the standard
library and is loaded by path, with no bytecode, like `reviewer_identity.py`:

- `DIRECTORY = "ccl-code-review"`, `FILE = "last-review.json"`,
  `LIMIT = 1 MiB` (the larger of the two limits, so no receipt either runner
  could read becomes unreadable), `LOCK_WAIT = 30`.
- `read(dir_fd)`: the receipt, opened relative to the directory with
  `O_NOFOLLOW | O_NONBLOCK`, regular files only, at most `LIMIT` bytes, a JSON
  object; anything else reads as `{}`.
- `update(dir_fd, receipt, *, counts, keep_verdict=False, wait=LOCK_WAIT)`
  takes the directory's `flock`, waiting at most `wait` seconds (one try at
  `0`). Under the lock it reads the prior receipt. It returns `None` without
  writing when `keep_verdict` is set, the prior status is `passed` or
  `findings`, and the new receipt does not name the prior one's result path;
  otherwise it writes the new receipt with the chain fields below, through an
  exclusively created temporary file in the same directory and an atomic
  rename, and returns what it wrote. A lock that stays held raises
  `ReceiptLocked` (an `OSError`), so a caller can tell a kept verdict from a
  receipt it failed to update. Nothing is written or removed without the
  lock: a healthy writer holds it for milliseconds, so a held lock is a stuck
  process, and an unlocked write or removal could undo or be undone by the
  receipt that process is about to publish. The run's own result and exit
  code still carry its verdict, and stderr says the receipt is stale.
- Chain fields follow one rule for both runners:
  - A prior count is valid only as a non-negative integer that is not a
    boolean.
  - A prior receipt without a valid count stands for one run only when it is
    a packet verdict written before the count existed (D1): no `runner`
    or `host` field, mode review or challenge, status `passed`, `findings` or absent.
    A diff-first receipt names its runner and host and never stands for a run: its
    runs carry the count (C11), and an Orca worker's pass is not formal. An
    absent status is a legacy packet receipt (the controller has always
    written one; older fixtures omit it), never an inconclusive one.
  - `counts=True` adds one when the new receipt is a verdict: mode review or
    challenge, status `passed`, `findings` or absent.
  - `first_recorded_at` is the prior `first_recorded_at`, else the prior
    `recorded_at`, else the new `recorded_at`, each only when it is printable
    text that encodes as UTF-8.

Callers:

- **Packet controller.**
  - `record_local_review` keeps its anchor, the no-follow walk from `/` and
    the git-directory identity check. It then calls `update(receipt_fd,
    receipt, counts=True, wait=…)`, with the wait the shorter of `LOCK_WAIT`
    and what is left of the gate's deadline, but at least a 2 s grace, so a
    write past the deadline (late findings) still gets through a lock held
    for a moment (D3). A failed write, `ReceiptLocked` included, prints one
    stderr line (never to stdout) and returns `None`.
  - `load_review_receipt()` sits next to `load_reviewer_identity()`, and
    `main()` loads it, so a missing module is a `local_tool_failure` result.
- **Packet stops that may hide a finding (D2).** Each of these records an
  inconclusive receipt before it emits: the two returns that stop the lane on
  concern evidence (a reply without valid per-concern conclusions that still
  has findings or concern results; a reply that sets `concern_evidence`), and
  the deadline check that turns validated findings into `gate_timeout` with
  `unbound_findings`. A concern stop reads the clock once before it writes,
  so waiting for the lock never turns a timely stop into a gate timeout. No other inconclusive end writes a receipt, because the
  rest say nothing about the change.
- **Diff-first runner.** `record` opens the store directory and calls
  `update(fd, receipt, counts=False, keep_verdict=keep)`. `keep` is today's
  whole condition: final status inconclusive, the overall reason in
  `TRANSIENT`, and every attempt failed for a reason in `TRANSIENT` or was
  passed over. The runner keeps its warning lines and prints the lock warning
  only on `ReceiptLocked`. `counts=False` keeps C11: a diff-first run carries
  the count and does not add to it.

Judging. The plan's Policy row also names the judging code. What both
runners judge today is what an outcome does to the receipt: whether it
counts, replaces or keeps it, and that is in the module. `judge()`, which
turns a client `Run` into a verdict, has one user until the controller drives
a client adapter in slice 7. The plan cuts a seam only when it has two users,
so `judge()` moves with that slice.

### Orca teardown inside the attempt deadline

`OrcaClient.run` holds back `reserve = min(20 s, timeout / 4)` of its attempt
budget for teardown:

- Polling and reading the answer end at the working deadline, `end -
  reserve`.
- The start call may run until `end - reserve / 2`, so a start that creates a
  worker late still returns its dispatch id in time to stop it. On a start
  timeout or an interrupt, any dispatch id the call printed before it was
  killed is used; draining a killed call's pipes is bounded by its deadline,
  and every call speaks UTF-8 whatever the locale, decoding leniently, so
  neither a helper holding a pipe nor a cut character loses that id, and the
  spec reaches Orca as written.
- `close()` bounds each stop and release call by `end`. When the stop is cut
  there, the release is not tried, and the existing "may still be running"
  line goes to stderr. A slow `worker-stop` therefore ends near the attempt's
  end, instead of running for `CALL_TIMEOUT` (60 s) per call.

Two limits remain. Each Orca call still gets a 1 s floor plus up to 5 s of
pipe draining after a kill; the runner's existing 60 s host margin
(`references/diff-first-runner.md`) covers both. And a start that printed
nothing before it was killed cannot be found afterwards: Orca assigns request
ids, `worker-list` rows carry no task title or spec, and stopping the newest
worker in the same workspace could stop one the developer started. The plan
already names Orca-side expiry of an unacknowledged start as the capability
this gap needs, so it is recorded as residual, not guessed at.

"An Orca answer is refused by the extraction lane" belongs to slice 5, whose
row fixes `--host local` and refuses `--ho*`; the evidence checker and the
reminder already refuse `host: orca` (slice 4b).

## Acceptance and test register

RED = fails on `b9cef9f8`. The module does not exist there, so every module
test fails; the "behavior" column says whether the behavior itself differs.

| # | Point | Test | Behavior on baseline |
| --- | --- | --- | --- |
| A1 | a packet pass and a diff-first pass finishing together keep every count (300 + 300 runs, two processes) | `test_review_receipt.py` | same (probe above) |
| A2 | a prior inconclusive receipt, or an Orca pass, without a count is not counted by the next packet pass (D1) | `test_review_receipt.py` (module and `record_local_review`) | differs |
| A3 | each packet stop that may hide a finding replaces a `passed` receipt for the same HEAD with `inconclusive` and keeps the count: malformed concern conclusions, an explicit `concern_evidence`, late findings at the deadline (D2) | `test_review_gate.sh` | differs |
| A4 | a held lock costs `record_local_review` at most its wait, bounded by the gate deadline, and records nothing (D3); without the lock nothing is written or removed | `test_review_receipt.py` | differs |
| A5 | a prior `conclusive_runs` of `true` or `-3` is not carried by a diff-first run | `test_review_receipt.py` | differs |
| A6 | `first_recorded_at` survives a diff-first run on a receipt that has only `recorded_at`, and the next packet pass keeps it | `test_review_receipt.py` | differs |
| A7 | the existing receipt cases still hold: 15e `receiptkeep*`, the controller's counting, link, swap and checkpoint cases; a legacy fixture without a status keeps its one run | `test_review_diff.sh`, `test_review_gate.sh` | same |
| A8 | a missing `review_receipt.py`, with `reviewer_identity.py` present, is a `local_tool_failure` result in the controller and exit 2 in the runner | `test_review_gate.sh`, `test_review_diff.sh` (own case) | differs |
| A9 | a slow `worker-stop` ends near the attempt's end: `--timeout 4`, a hanging worker and a stop that sleeps 20 s finish in under 8 s, with no release tried after the cut stop and the worker reported as possibly running | `test_review_diff_acp.py` | differs |
| A10 | a start that creates its worker after the working deadline but before the start bound still has that worker stopped | `test_review_diff_acp.py` | differs |
| A11 | an Orca run writes a receipt with `runner: review_diff` and `host: orca` | `test_review_diff_acp.py` | same |
| A12 | the packet controller and the runner both write through the module; neither defines its own read, lock or write (`read_receipt`, `lock_receipts`, `write_receipt`, `prior_local_review`, `conclusive_review_runs` gone, no `flock`) | `test_review_receipt.py` source check | differs |

Test layers:

| Layer | Decision | Command | Reason |
| --- | --- | --- | --- |
| unit | add, run | `python3 skills/code-review/scripts/test_review_receipt.py`, `python3 skills/code-review/scripts/test_review_diff_acp.py`, `bash skills/code-review/scripts/test_review_gate.sh`, `bash skills/code-review/scripts/test_review_diff.sh`, `python3 scripts/test_check_repo_hygiene.py` | the receipt rule, both callers and the Orca host run in-process or through the real scripts with fake CLIs |
| integration/contract | run | `make test` (all three lanes) | the PR reminder hook reads the receipt (`hooks/` tests inside the lanes) |
| E2E/host smoke | run for the runner, not run for Orca | the slice's own review, challenge and delta passes through `review_diff.py`, which write real receipts | a live Orca teardown needs a disposable worker on the developer's Orca; recorded as residual |
| manual/exploratory | not applicable | — | no user-visible surface |

## Verification

Local: the test layers above, `regression-heavy`
(`test_check_ccl_regressions.sh --heavy-only`),
`check_review_evidence_present.py` after fetching `origin/main`, and the
impact chain with `CCL_SKILL_BASE_REF=origin/main`. CI: the same lanes on the
PR. No deploy stage.

Stop conditions: a test that can only pass by weakening a refusal or by
changing either result envelope; a caller that needs the module to know its
fields.
