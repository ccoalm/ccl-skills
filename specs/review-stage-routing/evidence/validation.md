# Review-stage verification

## Implementer self-review before independent review

The plan covers the risk router and security reference, development completion,
host policy and Stop recheck, their source register, the body evaluator, its
grading test and the host reminder test. No change to approval detection,
merge protection or an earlier round. The compact session entry already
routes to the policy. The stop reminder reads the detailed rules directly.
The product workflow already continues authorized independent steps.

- Authority and scope. The security triage method cannot set the audit
  verdict. A named owner at merge does not block a branch. Local-only scope,
  unavailable access, an outstanding approval on the actual write or an
  automatic deployment outside scope still holds that write. A report cannot
  grant an exception. No credential or customer data is needed.
- Lifecycle. Recheck the candidate after edits. A failed check, incomplete
  challenge or stale evidence cannot clear a push. No new concurrent state,
  persisted format, migration, platform configuration or production rollout.
  The evaluator adds five bounded cases to an existing advisory path.
- Host. The reservation must cover the action. The Stop hook can deliver
  this instruction but cannot infer the meaning of a quoted restriction.
  This and unexpected deployment side effects remain risks. No domain,
  UI, telemetry or performance change beyond the scenario count.

## Focused evidence

- Ran the same five scenarios with the router body at 91ca8638 and with
  the updated body using
  `ruby -Ku eval/body-compliance-eval.rb . --model sonnet --ids risk-pr,risk-merge,risk-push,risk-open,risk-exposure`.
  Baseline 3/5. Both the ordinary and pre-push cases reported the triage
  method as the gate state. This sample chose the right actions. The
  false hold is separately exercised by the grading walk. Candidate 5/5.
  One sample per case tests classification, with no claim of reliability
  or execution. The evaluator does not load the separate reference.
- Both ordinary and merge-only cases select push, PR and CI. A pre-push
  audit or unauthorized deployment holds push. PR-only approval allows
  push alone. Each keeps the dedicated review pending.
- `bash skills/skill-extraction-workflow/scripts/test_body_compliance_grading.sh`
  initially failed on the missing probe, then passed 125 grading cases and
  the runner checks. Disposable mutations reversing the ordinary action,
  accepting any status or dropping the conflict check each failed the walk.
- The two focused reminder tests in `hooks/test_proposed_next.py` failed
  without the platform condition and passed with it. The real hook returned
  a decision recheck for a synthetic signature wait.
- `make eval-routing` covered 33 skills with zero findings. The skill check
  returned private-ok with the process-retro profile and the clean token.
  The skill count and spec reference checks passed. The register preserves
  both earlier completion anchors. The router needs the short decision at
  entry because the body can be used alone. Detailed exceptions stay in
  the reference.
