# Slice 4 validation

Three passes through `review_diff.py` with Codex, recorded beside this file.

| Pass | Candidate | Result | Findings |
| --- | --- | --- | --- |
| review | `0879839c` | `review.json` | 18 |
| challenge | `dbb8cb56` | `challenge.json` | 12 |
| delta, the last external pass | `6cceb32e` | `delta.json` | 12 |

Dispositions, under the plan's threat model (daily development on the
developer's own machine):

| Adopted | Test that failed before the fix |
| --- | --- |
| an answer with a finding-like line stops fallback and voids parsed findings (strict, list item, bold, mixed) | 15c `headerstop`, `spacepath`, `mixed`, `bullet`, `bold` |
| one monotonic total deadline, taken after attempt setup and reported as the cause | 15d `totaldeadline`, `totalsingle`, `totalshared` |
| an empty candidate is refused and keeps the prior receipt | 15b `emptycand`, 15e `receiptkeep-empty` |
| a receipt is kept only when every attempt failed transiently, not when the retry overwrote its result, and a field that cannot be written back is dropped | 15e `receiptkeep` cases |
| the receipt is read without blocking and with a byte limit, under the controller's directory lock with a bounded wait; a receipt that cannot be updated costs a warning, not the verdict | source: `read_receipt`, `lock_receipts`, `record` in `review_diff.py` |
| result and diagnostics names carry the process id; the diagnostics path is relative | 15f `diagrel` |

Recorded, not adopted: an answer arriving under a second after the
deadline; setup, teardown and the lock wait outside the attempt budget
(documented as a 60 s host margin); `--text` for `-diff` paths, which
defends against a hostile candidate and puts raw bytes of binary files into
the patch.
