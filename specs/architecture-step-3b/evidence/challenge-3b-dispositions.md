# The finding of `challenge-3b.json`

| Finding | What was done | Basis |
| --- | --- | --- |
| P2, plan 11.12: after the entry grew by 85 bytes, only its size was computed. The median of loaded bytes in the strictest task was not measured again on the final text | Fixed | The implicit Go booking ran 6 more times on the final text. All were valid and loaded 100,008 bytes, below the baseline of 100,135. The result is at the end of 11.12 in `specs/architecture-skill-consolidation/plan.md` |

Two earlier attempts gave no conclusion and do not count as reviews. In one, the package exceeded 200,000 bytes, because it contained the 369 KB of generated 065 ledger files. In the other, the reviewer called something outside the tools the package defines. The third attempt left out the generated ledger files, which `test_obligation_ledger_repo_audit.sh` audits by machine.
