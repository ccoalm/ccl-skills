# Parenthetical notes of the stage references compared with the entry summaries

Method: in the three stage references of `product-rd-workflow`, find every parenthetical note that contains "treat", "count", "including", "even", "also", "any" or "or". Take its content words and look for them in the entry. If half or more of them are missing there, list the note and judge it by hand.

The question is whether the entry summary **loosens** the rule because the note is missing, so that a case that should trigger looks as if it does not. A missing note that only makes the entry stricter (by narrowing an exemption) or that only gives examples does not count.

| Reference | Note | Judgment |
| --- | --- | --- |
| `stage-plan-and-design.md` | treat two or more accountable teams, deployable clients, or contract/API consumers as triggering | **Loosened.** A design-only session does not read this file, and without this note the entry summary does not show that two teams are enough to trigger the gate. Restored in the entry |
| `stage-plan-and-design.md` | one bug fix, implementation-only, or visible-UI-only change | An exemption. The entry states none, so following the entry is only stricter |
| `stage-plan-and-design.md` | a CI/merge gate, pre-commit hook, schema/signature/checksum validator, evidence or attestation apparatus, migration guard | Examples. The entry has the general term "new mechanical enforcement or verification machinery" |
| `stage-plan-and-design.md` | restating, freezing, or quoting | Examples |
| `stage-plan-and-design.md` | or separate clone | An alternative way to isolate. The entry requires a worktree, which is stricter |
| `stage-classify-and-route.md` | `local status`, `MR-ready`, `landed`, `release-ready`, or `shared-status-ready` | A list of status labels, in the reference about the ledger for deliveries across repositories; the entry points to it |
| `stage-classify-and-route.md` | → `skill-extraction-workflow` first — only a resulting lifecycle-routing or gate policy change comes back here | When to return to this workflow. The entry already sends retrospectives and skill changes straight to `skill-extraction-workflow` |
| `stage-classify-and-route.md` | including a listed entry skill's own self-invocation mandate | An example. The entry says that skills from optional packages do not replace this entry |
| `stage-classify-and-route.md` | immediately after any genuine host-mandated preflight | The entry says "only a host-authored preflight runs first", which means the same |
| `stage-classify-and-route.md` | Feishu/Bitable writeback, shared/public docs, MR/issue body or review comment, external trackers | Examples of outward-facing surfaces; the rule itself is in the reference |
| `stage-quality-and-landing.md` | output-only changes may use a PTY transcript or cell-buffer snapshot … | Details about terminal evidence, loaded for implementation and acceptance |
| `stage-quality-and-landing.md` | code ready for named runtime/device handoff but not merge-ready, release-ready, or complete | Details about status wording, loaded before a claim of completion |
| `stage-quality-and-landing.md` | workspace verifier, conformance script, contract-coverage gate … | Examples |

`stage-plan-and-design.md` and `stage-quality-and-landing.md` are loaded before the first implementation change and before any claim of completion, by the entry's trigger table and by the checkpoint on the first source edit in `hooks/skill-loading.py`. So their details are already loaded when they are needed. `stage-classify-and-route.md` is loaded when the entry's summaries leave a rule open, before a verdict on whether a PRD is ready, and before a project assessment. The technical design gate in `stage-plan-and-design.md` also triggers in design-only sessions, which do not read that file, so its note was the only one that had to be restored in the entry.

The scan finds candidates by keyword and may not be exhaustive. It does not cover notes without those words or qualifiers outside parentheses.
