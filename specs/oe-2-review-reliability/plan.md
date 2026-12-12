# Review reliability

Batch 2 of [the evolution plan](../oss-evolution-plan/plan.md) starts at
055cbaf1. It covers OE-2.3, OE-3.4 and OE-6.1 only. The goal is to avoid
unearned exemptions, repeated reviews caused by unrelated edits and wasted
evaluation calls. The review workflow owns the completion decision, the
receipt consumer and both runners. The evaluation script owns its seven-day
guard. No model routing, severity, launch or release changes.

## Design and acceptance

* For TC-SEC-05b the daily completion walk runs a detector against the
  challenged commit and clean HEAD. Only an unchanged Python unittest
  module with a new trailing equality check on a local result in an
  existing test can qualify. Check the entire delta, require actual
  discovery, execution of the added assertion and a green run on the
  candidate. Run tests only as an explicit local test step on trusted
  code. The PR reminder never executes repository tests or grants an
  exemption on its own. Only a positive detector result tied to the challenged
  object ID and the tested HEAD object ID qualifies. Missing runs,
  unsupported forms, no trusted runner, stale evidence, errors, timeout,
  skips, absent collection or absent assertion execution require review.
  Check these cases alongside the passing control. Keep the
  high-risk and extraction gates. Both challenge prompts check for
  implementations that special-case test inputs.
* Compare one change at a time with a passing control. Remove an assertion,
  add skip, xfail or only, relax tolerance or accepted statuses, rename
  out of collection, short-circuit via fixture, mix in production code,
  fail the new check or dirty the candidate. Require renewed review for
  each and preserve the original receipt.
* Resolve location arguments once. Preserve repository-relative path
  selectors and no-follow reads of protected inputs. Compare a diverged
  branch at its merge base and its explicit tip by object ID. Verify
  both patches, including a literal repository-relative path.
* The opt-in local snapshot binds HEAD A and the resolved base once. Read
  only regular Git blobs into private, size-bounded read-only scratch
  space, without checkout filters or links. Generate the patch between
  those objects. Verify the snapshot and patch before crediting a verdict,
  clean up on failure and retain the live runner's drift check by default.
  Advance the target and change a live sentinel before reviewer launch.
  Require frozen content, exact patch and a receipt accepted for A alone.
  An uncommitted edit or a later commit still owes review. Reject mutation
  of the snapshot. No new authority comes from the branch name, path,
  result file or the caller's assertion of test success.
* Read the seven-day window observed in [round 163](../163-paired-behavior-eval/evidence/validation.md)
  and retain the legacy fallback and strict threshold. Use synthetic
  streams to check other windows, malformed events, repeated events and
  the next sample and judge calls.

## Verification

Local unit checks cover parsing and negative controls. Integration tests
use disposable Git histories and real argument parsing. End-to-end tests
exercise the completion decision and receipt consumer with an offline
reviewer. Inspect CLI diagnostics, time and cleanup on success and failure.
Measure snapshot cost against live binding on the same tree. No service
metrics or interactive UI are affected. Run make test, heavy regressions,
skill count, review evidence and shared Git checks. Review independently,
challenge the fixes and check any subsequent delta. CI verifies the pushed
candidate. No deployment.
