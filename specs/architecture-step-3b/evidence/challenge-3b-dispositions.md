# The finding of `challenge-3b.json`

The strictest task is the implicit Go booking, the design task with the least room under the byte limit.

| Finding | What was done | Basis |
| --- | --- | --- |
| P2, plan 11.12: after the entry grew by 85 bytes, only its size was computed. The median of loaded bytes in the strictest task was not measured again on the final text | Fixed | That task ran 6 more times on the final text. All were valid and loaded 100,008 bytes, below the baseline of 100,135. The result is at the end of 11.12 in `specs/architecture-skill-consolidation/plan.md` |

Two earlier attempts were inconclusive and do not count as reviews. In one, the review package exceeded its limit of 200,000 bytes, because it contained 369 KB of generated ledger files from `specs/065-uiux-evidence-delivery`. In the other, the reviewer made a call that the package does not allow. The third attempt left out the generated ledger files, which `test_obligation_ledger_repo_audit.sh` checks automatically.
