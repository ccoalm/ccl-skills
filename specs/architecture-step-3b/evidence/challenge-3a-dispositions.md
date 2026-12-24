# Findings of `challenge-3a.json`

The review package was a diff against the latest `origin/main`. PR #218 had been merged into `main` before the review and the branch was not yet rebased, so everything #218 had added looked as if this branch had deleted it. The first two findings come from that. The entry is the `SKILL.md` of `product-rd-workflow`. "The plan" is `specs/architecture-skill-consolidation/plan.md`.

| Finding | What was done | Basis |
| --- | --- | --- |
| P1 `product-ui-ux-design/references/delivery-contract.md`: the visual-source fields and comparison criteria are deleted | Not a change of this branch | The branch never touched the file. After the rebase onto #218, `git diff origin/main...HEAD` does not contain it |
| P2 `source-register.md`: two new rows replaced three rows on visual consistency | Not a change of this branch | The rebase kept the rows of both sides: the three of #218 first, then the two of this branch |
| P2 `product-rd-workflow/SKILL.md`: the summary of the technical design gate lost the trigger "two or more accountable teams" | Fixed | A design-only session does not read `stage-plan-and-design.md`, so the qualifier was out of reach during design. It is back in the entry (end of plan 11.12). The parenthetical notes of the three stage references were then compared with the entry summaries, to find other triggers loosened in the same way. There were none |
| P2 `hooks/skill-loading.py`: the review package shows no context on dispatch, state and error handling, so changes to configuration or documents only, or code written only through Bash, cannot be judged | Recorded as a limit; the hook was not changed for this finding | From the source: the checkpoint stops only Edit, Write, MultiEdit, NotebookEdit and apply_patch on files with a source extension. A session that changes only configuration or documents, or writes code only through Bash, never triggers it. The checkpoint always had that scope. Plan 11.10 and 11.12 state it among their limits |

Checks of the first two, added at the request of the incremental review:

- `git diff origin/main...HEAD -- skills/product-ui-ux-design skills/testing-strategy` is empty.
- In the source register, relative to `origin/main`, 0 table rows are deleted and 2 are added, both from this branch. The three rows of #218 are unchanged before them.
- The obligation ledger in `specs/065-uiux-evidence-delivery` lists rules and the text that now states each one. `obligation-ledger.py audit` printed `audit_ok domain=53 rows=1240 unresolved=0`, and `test_obligation_ledger_repo_audit.sh` passes.

Check of the fourth: in `hooks/skill-loading.py` the branch only added two constants and, where the hook already refuses an edit, one more sentence in the reason it gives (when `PRODUCT_WORKFLOW in loaded`). Tool dispatch, normalization of loaded skills, checkpoint state and error handling are unchanged. `hooks/test_skill_loading.py` and `hooks/test_task_entry.py` pass with 37 tests, one of which is new and fails on the hook as it was before this branch (plan 11.10).
