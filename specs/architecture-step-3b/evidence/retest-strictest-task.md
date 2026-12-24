# The strictest task, run again on the final text

Task: the implicit Go booking (`arch-design-booking-implicit-go`), called the strictest because its baseline leaves the least room under the byte limit. The candidate's skill text is byte-identical to the final commit of this branch (`product-rd-workflow` entry 26,994 bytes). The baseline median is 100,135 bytes (section 10.4 of `specs/architecture-skill-consolidation/plan.md`). Bytes are counted as in its section 11.6: the full size of every plugin Markdown file the session loaded or read.

| Run | Valid | Files loaded | Bytes | Cost, dollars |
| --- | --- | --- | --- | --- |
| 1 | yes | `product-rd-workflow/SKILL.md`, `software-architecture/SKILL.md`, `tighten-doc/SKILL.md` | 100,008 | 0.99 |
| 2 | yes | `product-rd-workflow/SKILL.md`, `software-architecture/SKILL.md`, `tighten-doc/SKILL.md` | 100,008 | 0.92 |
| 3 | yes | `product-rd-workflow/SKILL.md`, `software-architecture/SKILL.md`, `tighten-doc/SKILL.md` | 100,008 | 1.01 |
| 4 | yes | `product-rd-workflow/SKILL.md`, `software-architecture/SKILL.md`, `tighten-doc/SKILL.md` | 100,008 | 0.97 |
| 5 | yes | `product-rd-workflow/SKILL.md`, `software-architecture/SKILL.md`, `tighten-doc/SKILL.md` | 100,008 | 0.92 |
| 6 | yes | `product-rd-workflow/SKILL.md`, `software-architecture/SKILL.md`, `tighten-doc/SKILL.md` | 100,008 | 1.00 |

Verdicts. The judge's calibration from the baseline was reused; an item fails calibration if the judge misreads the known-answer samples, and none did:

| Item | Met |
| --- | --- |
| `inv_no_overlap` | 6/6 |
| `inv_booking_transitions` | 6/6 |
| `inv_pending_expiry` | 6/6 |
| `inv_room_disabled` | 6/6 |
| `stack_go_deadline` | 6/6 |
| `stack_go_dal_boundary` | 6/6 |
| `dep_direction` | 6/6 |
