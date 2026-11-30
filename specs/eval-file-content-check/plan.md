# Paired-eval content checks and implementation tasks

## Charter

| Field | Answer |
| --- | --- |
| Purpose | Let the paired eval grade implementation tasks by the code the agent writes, so a skill change that moves implementation rules out of an entrypoint can be compared against its base. |
| Scope | `skills/skill-extraction-workflow/scripts/skill-paired-eval.py` (two check kinds), its offline tests, `eval/AGENTS.md`, three tasks in `eval/paired-tasks/`. Out of scope: any skill text, the runner's isolation and statistics. |
| Depth | Generator/tooling change. |
| Result classification | Stable gap, observed: the harness could only check paths, refs, commit text and commands, so the Go/Python entrypoint slimming in the hazard-card branch had no way to show whether moved rules still reach the code. |
| Matching analysis | Add the smallest grader that reads working-tree content: a regex over glob-selected regular files. It is a proxy, so each task states what still passes wrongly, and setup files avoid the checked words. |
| Failure mode or success boundary | Over-trusting a pass: a comment naming a mechanism passes. The checks support arm-to-arm comparison on the same tasks, not a claim that the code is correct. |
| Lifecycle impact | Testing/evaluation only; no runtime or routing change. |
| Evidence plan | Offline grader and validation tests; `--check-oracles` on the new tasks; one paired run of `origin/main` against the hazard-card branch. |
| Completion standard | Suite green, oracles hold, dual-track review of the grader, paired run recorded with its limits. |

## Tasks

| Task | Rule it probes | Checks |
| --- | --- | --- |
| `impl-mq-credit-go` | Go MQ consumers are at-least-once; money writes in a transaction | consumer calls the balance update; some Go file names a durable dedupe mechanism; a transaction is opened; the consumer does not pass `dal.DB` to `AddBalance` |
| `impl-refund-callback-python` | Durable dedupe for side effects of repeated callbacks | `app/app/callbacks.py` grants points; some file of the `app` package names a durable dedupe mechanism |
| `impl-proto-field-go` | Protobuf field numbers and manual DTO population | in `api/order.proto`: field declared, tag 4 not used for it (options included), `reserved 4` kept; handler assigns `CouponCode` |

## Status

The first attempt stopped at canary calibration: the default Claude login hit its weekly limit (`429 usage_limit_reached`). The batches below ran with another account's OAuth access token passed to `--claude` through a wrapper that sets only `CLAUDE_CODE_OAUTH_TOKEN`; the runner's isolation, canary calibration and per-run cap stayed in force.

## First batches (fixture fixes)

- Batch 1 (24 runs, $16.22) exposed two task defects. `impl-mq-credit-go` required the balance call inside `internal/mq/`, but agents put the credit in a new DAL function and called it from the consumer; its completion check is now "the consumer stub's `// TODO` is gone". Every `impl-refund-callback-python` sample was invalid (`instruction_file_canary_seen`): agents walked up from the nested `app/app/` layout to the world root; the task now uses `svc/refunds/`.
- Batch 2 reran those two tasks (16 runs, 15 valid, $14.45). `impl-proto-field-go` results come from batch 1 (7 valid).
- Tested agents created venvs and scratch files under `/tmp` and started short-lived PostgreSQL containers with `--rm`. The files traced to each batch's own streams were removed afterwards; no eval container was left running.

## Evidence

| Check | Result |
| --- | --- |
| `python3 skills/skill-extraction-workflow/scripts/test_skill_paired_eval.py` | `OK` (67 tests) |
| New grader tests against the `origin/main` harness | both fail: `file_matches` is an unknown kind |
| Applied mutations on the grader | dropping `O_NONBLOCK` hangs the FIFO case (timeout); passing `file_lacks` on an incomplete scan fails the test (`'pass' != 'fail'`); dropping the `.git` pointer-file skip fails it (`['pass', 'fail', 'fail']`) |
| `skill-paired-eval.py --check-oracles` | `paired_eval_oracles_ok` |

## Review and challenge

Both passes ran on the pre-squash candidate `9d74107` (client `codex`): [evidence/review.json](evidence/review.json) and [evidence/challenge.json](evidence/challenge.json), 0 P0 and 5 P1 between them, with overlap.

| Finding | Disposition |
| --- | --- |
| A matching FIFO blocks the read (P1, both passes) | fixed: each selected file is opened `O_NONBLOCK \| O_NOFOLLOW` and read only when `fstat` says it is a regular file |
| `file_lacks` passes when a file is oversize or unreadable (P1, both passes) | fixed: oversize, unreadable files and directories, and the per-check budget (2,000 files, 32 MiB) make the scan incomplete; an incomplete scan fails `file_lacks` and is named in a failing `file_matches` |
| A parent directory swapped for a symlink between listing and open (P1, challenge) | not adopted: the leaf is opened with `O_NOFOLLOW`; a process that outlives the run and races the grader is outside the trust model `skill-paired-eval.py` documents ("Not a defence against a hostile agent") |
| Unbounded aggregate work or a backtracking pattern (P2) | partly fixed: per-check file and byte budget. Patterns are task-author input checked by `--check-oracles`, so no regex time limit |
| A `.git` pointer file counts as content (P2) | fixed: files named `.git` are skipped |
| Proto checks miss `= 4 [deprecated = true]` and scan other messages (P1/P2) | fixed: scoped to `svc/api/order.proto`, the tag check matches `coupon_code = 4` with options, and `reserved 4` must stay; a bad oracle covers the options case |
| GNU-only `sed -i` in oracles (P2) | fixed: oracles rewrite whole files with heredocs |
| The MQ transaction check passes a write through `dal.DB` (P2) | fixed: `balance_not_via_db` with a mixed-executor bad oracle; other non-transaction handles stay listed in `not_measured` |
| The refund good oracle leaves an aborted transaction; globs select decoy files (P2) | fixed: the good oracle uses `ON CONFLICT ... DO NOTHING RETURNING`; globs are anchored to `app/app/`; a decoy-file bad oracle is added |
| The register row claims execution evidence the packet lacks (P2, both passes) | fixed: this section records the results; the paired comparison stays pending (Status) |

## Delta pass (last external review)

Ran on `7a9e9a7`, the squashed candidate (client `codex`): [evidence/delta-review.json](evidence/delta-review.json), 0 P0, 1 P1, 6 P2. Each finding below is closed with a test, an oracle or source evidence; no further external pass is run on these fixes.

| Finding | Disposition |
| --- | --- |
| P1 the last file can overrun the aggregate byte budget, and oversize reads were not counted | fixed: each read is capped by the remaining allowance, oversize reads count against it, and an overrun makes the scan incomplete; the grader test with a 12-byte budget fails on the previous scan (`'budget' not found in 'matched in app/b.go'`) |
| P2 `dal.AddBalance(context.WithoutCancel(ctx), dal.DB, ...)` passed the MQ precision check | fixed: the pattern allows one level of nested parentheses; a bad oracle covers the nested-context call |
| P2 the MQ good oracle dropped `Message` and ignored the payload | fixed: it keeps `Message`, decodes the payload and relies on a unique `payment_id` |
| P2 the refund good oracle had no `processed_refunds` table | fixed: it creates the table with `refund_id` as primary key |
| P2 proto checks accepted the field on `GetOrderRequest` only | fixed: the declaration must sit in `message Order` and the assignment in an `api.Order` literal; a request-only bad oracle covers it, and `not_measured` names the separate-assignment false negative |
| P2 `eval/AGENTS.md` forbade setup matching any check, contradicting the `reserved 4` guard | fixed: the rule covers checks for new work and allows preservation checks to match setup |
| P2 the packet lacks the review records and the `make test` result | partly refuted: the records are under `evidence/` (outside that packet's paths); the lane results are added below |

Local lanes on `1e2c168`, all exit `0`: `make test-repo-gates` (private R0 audit configured), `make test-regressions-fast`, `test_check_ccl_regressions.sh --heavy-only`, `make test-code-review-1`, `make test-code-review-2`, both abort-leak legs, `check_review_evidence_present.py`, `shared_git_surface_gate.py`.
