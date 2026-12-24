# The review controller's size limit for one file of a skill package

## Problem

The review controller hashes the files of each skill selected to guide a review; those files together are the skill package. It applied a limit of 1,048,576 bytes to every file. `skills/skill-extraction-workflow/references/source-register.md`, the log of skill changes, only ever grows and was already 1,048,226 bytes on `main`. Any change that added a row made the review end with `selected skill file exceeds 1048576 bytes`. A change to an upstream skill (one that other skills build on) must add a row, so the next round of skill changes could not have been reviewed.

To reproduce: on a candidate with two new rows, `extraction_review_gate.sh --mode review` returned `inconclusive` for that reason.

## Cause

The limit only bounds how much is read for hashing; the files do not go into the review package, the material sent to the reviewer. The skill package has its own total limit of 8,388,608 bytes. The per-file limit was too small for a file that only grows, and the package limit is the one that is needed.

## Change

Each file of a selected package may now be read up to the package limit minus what was already read. A file that goes over makes the package be refused as oversized. An accepted package therefore holds at most the package limit. At most 1 byte more is read, because the reader takes one extra byte to notice a file that grew after the check. Before, a file was read under its own limit and added to the total afterwards, so up to one whole file more could be read.

The 1,048,576-byte limit on other inputs stays, such as the files the controller itself runs from and the proof that a change is wording only.

Rejected: an exemption for the register, which is a special case by path; and archiving old rows in another file, which is not possible because other files cite the rows under the register's path.

## Verification

The candidate is this branch compared with `origin/main` 0feefb0.

| Check | Command | Result |
| --- | --- | --- |
| Before: a skill file of 1,048,577 bytes | `_hash_skill_package` in the unchanged `review_gate.py` | Raises `selected skill file exceeds 1048576 bytes` |
| After: the same file, then with one byte changed beyond the first MiB (same length) | New case in `bash skills/code-review/scripts/test_review_gate.sh` | Two different hashes |
| After: one file over the package limit; nine files that together exceed it | Two existing cases of that suite | Both refused with reason `local_tool_failure` |
| After: a package of three files, the entry file `SKILL.md`, a second one that brings the total exactly to the limit, and an empty one; then 1 byte in the empty file | New case that also records the limit of each read | The first passes. The three reads had as limits the package limit, the package limit minus the entry file, and 0. The second is refused |
| Controller suite | `bash skills/code-review/scripts/test_review_gate.sh`, macOS | 310 passed |
| Structure gate | `CCL_SKILL_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` | Passed |
| Full lane | `make test`, Linux | See `evidence/validation.md` |

**Quality checks.** Domain model, observability and user experience do not apply. For performance, the most that is read for one package drops from the package limit plus one file to the package limit plus 1 byte. For security, a read still checks type and size on the file descriptor first, and the checks for links and file types are not loosened.

## Reviews

| Pass | Result | What was done |
| --- | --- | --- |
| Independent review, `evidence/review.json` | 3 P2 | All fixed: the read limit became what is left of the package limit, the new case changes a byte and keeps the length, and the section above gained commands and results |
| Challenge, a second review that tries to break the fixed version, `evidence/challenge.json` | 2 P2 | All fixed: the new case records the limit of each read and covers exactly the limit, an empty file after it, and one byte more. This plan states "accepted content" and "bytes read" separately |
| Incremental review of the fixes after the challenge, `evidence/delta.json` | No P0 or P1; 2 P2 about content the review package did not show: the function that reads the files, and the test results | Answered from the source and the test results, without a code change. `read_bounded_regular_file` did not change: it checks type and size on the open descriptor, reads at most the limit plus 1 byte, and refuses a file that grew after the check. The suite's existing cases for a sparse oversized file and for a read race cover that path and pass. The suite results are in the table above, and those of the full lane in `evidence/validation.md` |
