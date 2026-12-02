# Handoff Evidence Reproducibility (`skill-extraction-workflow` evidence-claim gate)

## Context

A delegated executor handed back a shared-skill round (PR #249, `specs/wp3-extraction-entrypoint-slim/`) with two defects that the receiving side had to repair by hand (that round's `evidence/validation.md` sections 2, 3 and 7, and `plan.md` "Closeout Delta Charter"):

1. Three verification steps (extraction review/challenge, private R0 audit, npm checks) were recorded as "unrunnable inside a network-disabled sandbox" with no attempted command, no observed result and no escalation request. The receiving side ran all three on a credentialed host on the first try.
2. The RED and mutation tables were written from the plan, not from runs: they named identifiers absent from both the base and the candidate (`SAFE_GIT_ENV`; `Open3.capture2` — the only near match in the tree is `Open3.capture2e` in an unrelated script; `--base=--no-index`), claimed an oversized-receipt case the suite did not contain, and recorded a ledger stdout SHA-256 that does not reproduce.

The executor was a Gemini task agent running in a network-disabled sandbox. Its task directory holds a plan checklist and helper scripts but no transcript. No ccl-skills hook or installed skill was present in that host's Gemini configuration, so the only ccl-skills surfaces it could reach were the repository files (`AGENTS.md`, the skill text it was editing) and the repository's own scripts (`make test` lanes, `check-ccl-skills.sh`), which it ran and recorded.

## Extraction Charter

The charter was written after a first read of the cited evidence (the PR #249 validation record and the executor's task directory), before any design or edit.

| Field | Answer |
| --- | --- |
| Purpose | Prevent a handoff or validation record from (a) closing a verification step as unavailable without a recorded attempt and (b) citing code identifiers, script paths or script flags that exist nowhere in the repository. The prevention must fire on the executor's side before the record is committed or pushed, for every agent host that works in this repository. |
| Scope | In: `skill-extraction-workflow` (`SKILL.md` evidence rules, `scripts/check-ccl-skills.sh`, a new evidence-claim checker and its regression), `scripts/check-repo-hygiene.py` (git-environment parity list) and root `AGENTS.md` (completion-report clause). Out: re-executing recorded commands, digest reproduction (see residual risk), product-repository analogs, other skills' text. No iterative-program watermark applies. |
| Depth | Generator/tooling change: a deterministic checker plus firing-path pointers in the owning rules. |
| Result classification | `failure/correction` — user correction ("agent autonomy got worse") over a reproduced defect; disconfirming observation would be that the cited identifiers exist at either commit, which the probes below rule out. |
| Matching analysis | Deep RCA below. |
| Failure mode or success boundary | Weak extraction would add a third prose rule next to the two that already existed and did not fire, or a Claude-only hook that the Gemini executor never loads. |
| Lifecycle impact | Implementation handoff and verification records (executor side), review intake (receiving side), CI repository gates. Product intent, design/UX, release: not affected. |
| Evidence plan | Produced artifacts first: the handoff commit `14335366` (its `validation.md` and `obligation-preservation.md`), the closeout record on `main`, the executor's task directory (plan checklist, helper scripts; no transcript exists). Then the owning rules (`SKILL.md` evidence group, `source-to-skill-extraction.md` blocked-verification ladder and deferred-registration rule), the gates the executor did run (`check-ccl-skills.sh`, `make test-repo-gates`), and the existing evidence corpus (evidence Markdown under the specs tree (`<round>/evidence/*.md`), 154 files) as the premise check for any new predicate. External standards: not applicable (internal record-integrity gate, no state-of-the-art claim). |
| Completion standard | RED: the new checker fails on the `14335366` handoff diff against `16bcb6d7` for both defect classes; GREEN on the closeout record and on this round. Corpus false-positive rate measured before wiring. Regression suite with applied single-guard mutations. `check-ccl-skills.sh` clean with the private R0 audit, `make test` lanes, review + challenge through `extraction_review_gate.sh`, `check_review_evidence_present.py`. |

## Deep RCA

Previous wrong behavior: the executor recorded three steps as unrunnable without an attempt, and wrote RED/mutation rows from the plan rather than from runs; no gate it ran objected.

| Contributing factor (category) | Active / Latent | Why it made sense | Counterfactual | Control | Owner | Verification |
| --- | --- | --- | --- | --- | --- | --- |
| No mechanical check reads evidence records; both rules ("A blocked verification item is not closed by naming the blockage", "A landed CONCLUSION is a hypothesis until …") are prose only (missing control) | Latent | The executor ran every gate the repository offers and they were green; nothing distinguishes a run-derived row from a planned one | Necessary: with a check that fails on an unattempted "unrunnable" line and on unresolvable identifiers, the handoff could not pass `check-ccl-skills.sh`, which the executor did run | `check_evidence_claims.py` wired into `check-ccl-skills.sh` (blocking), covering added lines in Markdown under any `<round>/evidence/` directory of the specs tree, tracked or untracked | `skill-extraction-workflow` | RED on `14335366`; regression suite; corpus measurement |
| The rules lived in the file the executor was editing, which it read as the object of the edit, not as its own operating instructions; its host loads no ccl-skills hook or installed skill (trigger / reachable surface) | Latent | Slimming `SKILL.md` means moving its sentences, not applying them | Probabilistic (one trace): hosts that do load the skill still depend on recall to apply these two rules at write time, so loading alone is not shown to prevent the class | Place the control in a repository script that every host runs (`make test-repo-gates`, `.githooks/pre-push`, CI `repository-gates`), not in a host hook | `skill-extraction-workflow` | The executor's own validation record lists `check-ccl-skills.sh` among the commands it ran |
| Evidence tables have no required provenance field: a row can state `FAIL`/`PASS` with an explanation and no command, exit code or output excerpt (missing feedback) | Latent | The plan already said what each test should show; restating it reads as complete | Secondary: with a required field the row would still be forgeable, but an identifier that never existed fails resolution | Identifier, script-path and flag resolution against the repository at base and candidate; `attempted:` field for unavailability lines | `skill-extraction-workflow` | Regression cases per class |
| The sandbox truly had no network; "unrunnable here" was a true statement about that sandbox, and the escalation path in the ladder needs a user approval the executor could not get mid-task (process model) | Active | Handing the steps to a human looked like the honest outcome | Probabilistic (one trace): an attempt would likely still have failed in that sandbox, but the record would then carry the command, the denial and the unblock action instead of a bare claim, and the receiving side would not need to rediscover it | `attempted:` with a command and `rc=` on the same block; `SKILL.md` names the check | `skill-extraction-workflow` | Regression case |
| Nothing checks a recorded output digest against a rerun; the obligation-ledger audit only regenerates ledgers that have a mapping file (detection gap) | Latent | — | Secondary (detection only; the receiving review found it) | Not landed: re-executing commands named in Markdown would run repository-controlled text inside CI. Residual risk recorded; the receiving side reproduces digests as before | — | Residual-risk row |

Discipline gap is not a cause here: the executor ran the gates it had. The next question — why nothing made the existing rules fire — is answered by the first row.

## Design

`skills/skill-extraction-workflow/scripts/check_evidence_claims.py --repo <root> [--base <ref>]`, wired into `check-ccl-skills.sh` as a blocking step. The final behavior is specified in the gate's docstring and in `references/validation-and-landing.md` (Step 6 checklist, evidence-claim gate); this section records the decisions.

- Base resolution matches `source-register-pending-status.rb`. An unresolvable merge base skips with rc 0, because the impact-chain gate in the same run already fails it.
- Scope is the lines a change adds to Markdown under any `<round>/evidence/` directory of the specs tree, against the working tree (uncommitted edits count) plus untracked files and files moved in from outside evidence scope. Pre-existing lines never fire. CI checks out the pushed commit, so there the working tree is the commit; locally the check sees what is about to be committed or pushed, like the other working-tree gates.
- Markdown is parsed enough to separate prose from code: fenced blocks are skipped, inline code spans are matched across the lines of a paragraph, and a table row is its own block.
- Identifiers resolve against repository files at the merge base and in the working tree, excluding specs-tree Markdown and review receipts (a receipt quotes the record it reviewed). Captured run output and code under the specs tree still count.
- Scripts: an interpreter invocation with a directory in the path, or a `./` path, is always checked; a bare path only under an existing top-level directory; bare scratch names, globs, elisions and placeholders never. Flags resolve in either revision of the script or its siblings, so a truthful RED record of a removed flag passes.
- Markers on a code span — `(external)`, `(absent)`, `(not committed)` — exempt that span; they are author declarations under the repository's existing trust model.
- Reads never follow a symlink in any path component; an unreadable changed evidence file is a finding.
- Trust model, fixed after the challenge showed a second round of same-class bypass findings: the gate targets records written from a plan or from memory by a cooperating executor, which is what both observed handoffs were. It is not a security boundary against a deliberate forger, who can already cite real names. Findings that need a crafted record, a locally configured Git filter, or a concurrent writer racing the check are recorded against this model instead of patched.

Declined after measurement: commit-id resolution (94 of 358 backticked commit ids in existing records name pre-squash commits that reviews ran on, so the check would block honest records a quarter of the time), and count or digest verification (no generic binding from a count to an artifact; reproducing a digest means executing record text in CI). These stay with the receiving side, and `SKILL.md` keeps the rule that it reruns inherited claims.

Self-review before the external review dropped a first-table-cell label exemption, stopped review receipts from vouching, moved diff parsing to hunk counts, read non-ASCII paths unquoted and made unreadable evidence a finding. The external review's dispositions are in `evidence/validation.md`.

## Target-Output Map

| Owner | Direction | Status | File or reason |
| --- | --- | --- | --- |
| `skill-extraction-workflow` | owner | updated | `scripts/check_evidence_claims.py`, `scripts/test_check_evidence_claims.sh`, `scripts/check-ccl-skills.sh`, `scripts/test_check_ccl_regressions.sh` registration, `SKILL.md` (both rules name the check), `references/source-register.md` row |
| Root `AGENTS.md` | downstream (all hosts) | updated | One clause in 验证与完成: unavailability lines need `attempted:` + `rc=`, and the check enforces it |
| `scripts/check-repo-hygiene.py` | sibling gate | updated | New git-invoking script joins `GIT_ENV_TARGETS` |
| `product-rd-workflow` | coordinator | unchanged | Its pre-final continuation and verification gates already require run-before-claim in product repositories; the mechanical check depends on this repository's evidence layout and does not transfer as written |
| `code-review` | review intake | unchanged | `dual-track-review-gate.md` already requires the reviewer to rerun inherited falsification; the receiving review in PR #249 did so |
| `multi-agent-delegation` | delegation intake | unchanged | Its verify-agent-output rule covers the receiving side; this round adds the executor-side check |
| `testing-strategy` | test discipline | unchanged | Mutation-walk discipline is intact; the defect was record fidelity, not test design |
| Host hooks (Claude, Codex, Antigravity) | entry surfaces | not-applicable | The control sits in the repository gate every host runs; the observed executor host loads no ccl-skills hook |

Sibling mini-map: not stack-specific (single Python checker in the owning skill's scripts, same language as its neighbor `check_review_evidence_present.py`).

## Pre-Cover Axes

1. Security / data-loss: the checker never executes text from evidence files; it only reads files and runs fixed `git` commands with scrubbed routing variables. Negative case: a backticked `rm -rf` command in evidence is resolved as a path, never run.
2. Concurrency / lifecycle: read-only; no state.
3. Resource bounds: only added lines are tokenized; the repository index is built once per run and only when a candidate token exists.
4. Rollout ordering: diff-scoped, so the existing corpus does not fire; measured before wiring.
5. Over-broad absolute: the phrase list fires on prose outside backticks only; gate output tokens such as `alias_audit_unavailable` are inside backticks and do not fire.
6. Enumeration completeness: identifier shapes covered are SCREAMING_SNAKE and dotted; lowercase single words and flags outside script commands are not checked (stated above).
