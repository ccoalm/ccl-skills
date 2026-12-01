# Applied mutation walk

Each mutation was applied to a disposable copy of `hooks/` (plus the
`product-rd-workflow` skill the tests read), then the new
`CodexCodeModeTests` and `test_diagnosis_scope_and_question_turn_are_named_in_both_reminders`
ran. The unmutated control passed before the walk and again after the file was
restored. Every mutation failed only tests that own the mutated predicate.

| Mutation in `hooks/host-input.py` | Failing tests |
| --- | --- |
| M1 `FileChange` records ignored | structured events, unlabelled repair report, push permission ask, malformed directory |
| M2 non-`completed` items accepted (failed patch, running command) | unapplied patches and unproven reads |
| M3 command output not compared with the skill bytes | unapplied patches and unproven reads |
| M4 non-zero exit code accepted | unapplied patches and unproven reads |
| M5 a `defect-diagnosis` read alone makes a stop a delivery | answers without project edits, unapplied patches and unproven reads |
| M6 `defect-diagnosis` eligibility removed | unlabelled repair report, malformed directory |
| M7 edits outside the session `cwd` count | answers without project edits |
| M8 Chinese push/MR question pattern removed | push permission ask |
| M9 any argv accepted as a shell command | unapplied patches and unproven reads |
| M10 push-wording clause removed from the recheck text | labelled stops, push permission ask |
| M11 a non-shell argv naming `SKILL.md` not reported unverifiable | unapplied patches and unproven reads (added after the first walk, where M11 survived) |
| M12 the finished-push lookbehind removed from the Chinese pattern | finished push status question |
| M13 a malformed `file://` directory not caught | malformed directory leaves later records usable |
| M14 a successful command with missing or truncated output not reported unverifiable | unapplied patches and unproven reads |
| M15 a non-local command directory falls back to the session `cwd` | unapplied patches and unproven reads |
| M16 the named-condition clause removed from the recheck text | push permission ask |
| M17 a `FileChange` entry that is not an object still counted | unapplied patches and unproven reads |
| M18 a command directory containing NUL accepted | unapplied patches and unproven reads |
| M19 required reviews dropped from the recheck's push reading | push permission ask |
| M20 a raw NUL in the directory record accepted (query or fragment) | unapplied patches and unproven reads |

M12 to M16 cover the review fixes, M17 to M19 the challenge fixes and M20 a
delta-pass fix. The walk was rerun in full on the final candidate, and all
twenty mutations failed.
