# Install-gates engine hardening — plan

Artifact classification: `gate implementation` (shared deterministic gates vendored into product
repositories by `scripts/install-gates.sh`). Risk route: `feature-risk-router` `shared-gate`
(review + challenge before push; merge stays with the user).

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Prevent the vendored gate engines from silently skipping real product work (missed Bash writes, invisible worktree edits, failed skill loads counted as loads) and from false or noisy outcomes in a product repo (hard deny outside opt-in, hangs on bad CLI input, a red product lint). |
| Scope | In: `scripts/owner-dispatch/owner-dispatch.sh`, `scripts/control-plane/control-plane.sh`, `skills/product-rd-workflow/scripts/check-agent-contract-coverage.sh`, `hooks/host-input.py`, their READMEs and test suites. Out: skill prose and routing surfaces, the installer's file layout, any product repository. |
| Depth | Generator/tooling change: deterministic engine fixes with regression tests; no skill-text rule. |
| Result classification | failure/correction: an external review of a vendored install reported 16 engine issues; each was probed here, with dispositions in `evidence/validation.md`. |
| Matching analysis | Each finding is reproduced by a test that runs the engine on a synthetic repository (RED), then fixed at the line that produces the wrong value, or rejected with a source citation. |
| Failure mode or success boundary | A weak pass would accept the reviewer's remedies as written, or "fix" by-design behaviour (documented residuals, repo-specific globs) and widen the gates' trust surface. |
| Lifecycle impact | implementation (engine code), testing (suites), launch acceptance (installer re-run in product repos), onboarding (README config keys). Product intent, design/UX: not-applicable. |
| Evidence plan | Produced artifacts first: the vendored engine copies are byte-identical to this branch's sources, so the sources here are the artifact. The review result is a hypothesis-grade source class; each item gets a probe plus a control leg (the same probe with the trigger absent). |
| Completion standard | Every RED test passes after the fix; `make test`, the touched suites, the extraction review and challenge are conclusive; rejected items carry source evidence in `evidence/validation.md`. |

## Acceptance decision table

| ID | Input | Expected verdict | Test |
| --- | --- | --- | --- |
| R1 | Bash write to `pkg/x.go` with glob `**/*.go`, or to root `go.mod` with `**/go.mod` | `.bashwrite` recorded; Stop blocks | owner-dispatch R1, R1b, R1e |
| R1c | Bash write, glob `**` | `.bashwrite` recorded | R1c |
| R2 | `gate_bash: false` | no Bash marker | R2 |
| R3 | valid boundary, then Bash write, owner never loaded | marker recorded; Stop blocks once | R3/R3b |
| R4 | Skill call whose result is an error | owner reported not invoked (exit 3); all-failed still reports; request without a result still counts | R4–R4f |
| R5 | gated edits across the main checkout and linked worktrees, Stop from any of them | each checkout judged against its own baseline; boundary must cover the checkout that changed; reverted → allow; removed worktree drops out; a disabled cwd config does not hide an enabled worktree | R5–R5e, PB1–PB5 |
| R6 | `apply_patch`, no Python | not opted in / disabled → allow; non-strict → advisory context plus activity marker; strict → deny | R6–R6e |
| R7 | untracked config | `status` says not opted in | R7 |
| R8 | value option without value | non-zero exit, no hang | R8 |
| R9 | `gate_markdown: true` + `prompts/**` | Markdown gated; default unchanged; excludes honoured | R9–R9d |
| C1 | `requirements*.in` changed | control-plane | control-plane suite |
| A1 | `--fix` with a symlinked parent dir | refuse, nothing written outside repo | coverage suite |
| A2 | `--enforce`, staged source dir; contract untracked, staged empty, intent-to-add or an untracked symlink | gap reported; staged contract passes even with the working copy deleted | coverage suite 8a–8h |
| A3 | `kitex_gen/`, `hertz_gen/` dirs | not in scope | coverage suite |
| L1 | vendored Python under ruff `E4,E7,E9,F` | clean | install-gates runtime test |

Rejected or narrowed items and their source evidence are recorded in `evidence/validation.md`.

## Test/register coverage

Suites: `bash scripts/owner-dispatch/test.sh`, `bash scripts/control-plane/test.sh`,
`python3 scripts/test_install_gates_runtime.py`, the coverage gate's existing test, then `make test`.

## Status-sync target

This plan plus `evidence/validation.md`; READMEs for new config keys.

## Review/challenge gate

One extraction review and one adversarial challenge (`scripts/extraction_review_gate.sh` under
`skills/skill-extraction-workflow/`), then one delta pass on later fixes.
