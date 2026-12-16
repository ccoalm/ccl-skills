# Validation: Codex relative-path read

Candidate: commit 063e1216 on base c9e5d63a, one commit so that the register row travels with the change.

## Self-review (before each external pass)

- Acceptance: the plan's decision table. A Codex command counts when it holds the diff's path from the start directory as a whole path. Exit code, page bound and coverage by content are unchanged.
- Changed-file scope: `skills/code-review/scripts/review_diff_clients.py`, `skills/code-review/scripts/test_review_diff.sh`, `skills/code-review/references/diff-first-runner.md`, `skills/skill-extraction-workflow/references/source-register.md`, `specs/codex-relative-diff-read/plan.md`, this directory.
- Edge and failure paths checked: no start directory (omitted and empty, with the process inside the tree); a start directory reached through a link; a path with a comma and a space; other spellings; longer paths that hold the form; lookalikes; a same-name file reached directly, through a subdirectory, through a sibling path and by absolute path; a link under another name; a failed command; an oversized page; a mixed turn; a `cd` before the read.
- Six axes: security and authority (nothing the reviewer typed is run or looked up); concurrency and lifecycle (only the runner's own two paths are resolved); resource bounds (two searches per command); rollout (none; the new argument defaults to the old behaviour); over-broad absolute (the reference says what does not count); enumeration (the path-character set is pinned by the longer-path and lookalike cases).
- Residual risks: after a `cd`, or after a space inside a longer quoted name, the same text can belong to a read of another file; that output counts only for the diff lines it prints. Other spellings of the path stay uncounted.

## Behavioral evidence

Status: RED-baseline.

- Recorded incident: a challenge run at c9e5d63a with `--snapshot` and codex-cli 0.177.4 (external) ended `diff_not_read`, coverage 0 of 913, while the reviewer's eight page reads, fed to the coverage check, give 913 of 913. The stream is kept outside the repository.
- Constructed scenario, without the change: `bash skills/code-review/scripts/test_review_diff.sh` on the base runner with the new cases gives two failures, both `expected 'passed/', got 'inconclusive/diff_not_read'` (runner with and without `--snapshot`), and the direct cases fail on the two-argument signature.
- With the change: the same command gives `test_review_diff: ok`, rc=0.
- Live run with the change: the challenge pass below ran with `--snapshot`. Its captured reviewer stream holds six commands naming the diff, all as `../change.diff`. Replayed through the candidate's check against the captured diff, it gives 287 of 287 distinct lines with the start directory and 0 of 287 without, so the relative match is what counted. The delta pass also ran with `--snapshot` on the candidate and ended conclusive.

## Mutation walk

Eleven mutants of the read check on the candidate, each run against the direct cases in a scratch copy; the worktree was not edited. All were caught.

| Mutant | Cases that turn red |
| --- | --- |
| relative match removed | pages, one page, quoted, leading dot-slash, punctuated, linked start, after-cd line, mixed turn |
| no check of the character before | longer path, through a subdirectory, missing component, unexpanded variable |
| no check of the character after | longer path |
| leading dot-slash not allowed | leading dot-slash |
| path not escaped in the pattern | lookalike |
| only the resolved start directory | linked start |
| only the start directory as given | linked start |
| any command holding the file name | other spelling, longer path, sibling path, same-name file, bare name, mixed turn |
| start-directory guard removed | omitted and empty start directory |
| exit-code check removed | failed command |
| page bound removed | oversized page |

## External passes

| Pass | Reviewed commit | Lane | Result |
| --- | --- | --- | --- |
| Plan review P1 (`plan-review-P1.json`) | 6e1ab803 (plan and failing cases) | extraction gate, review mode, Codex, host local | findings: 6 (3 P2, 3 P3) |
| Review R1 (`review-R1.json`) | b9d5b027 | extraction gate, review mode, snapshot, Codex, host local | findings: 6 (3 P2, 3 P3) |
| Challenge C1 (`challenge-C1.json`) | c965515c | extraction gate, challenge mode, snapshot, Codex, host local | findings: 2 (2 P2) |
| Delta D1 (`delta-D1.json`) | 063e1216 against c965515c | extraction gate, review mode with that base, snapshot, Codex, host local | findings: 3 (2 P2, 1 P3) |

No pass returned a P0 or P1. The commits before 063e1216 were local and are folded into it; R1 and C1 read the first version of the check, which split the command into words and asked the file system whether a word was the saved diff. An earlier plan-review run ended `candidate_changed` because the worktree was edited while it ran; it is not counted, and its answer was read only as input to the plan.

### P1 and R1 dispositions

Their fixes went into the first version: file-system resolution instead of text normalisation, the comma, relative words only, the file-name condition in the reference, more direct cases, a fake reviewer that derives its relative name from physical paths. The cases that still apply are kept; the after-`cd` case carries one diff line and asserts exactly that line counts.

### C1 dispositions and the method change

- P2, an equals sign inside a path component, and P2, a file lookup of reviewer-typed paths that can stall on an unreachable mount. Both classes had already come up in P1 and R1 (where a word ends; lookups). The same class returning a third time was taken as a reason to narrow the check, not to patch it again: the check now matches the diff's path from the start directory as a whole path and looks nothing up. A genuine read through a directory whose name holds a comma, an equals sign or a space now counts, and no reviewer-typed path reaches the file system.

### D1 dispositions (last external pass)

- Declined, P2: the relative path directly after a comma or an equals sign in a longer file name (`./fixtures,../change.diff`) is matched although the shell read another file. This is the stated limit of a name-based check: the match selects that command's output, which counts only for the diff lines it prints, as a match of the absolute path anywhere in a command already does. The equals sign has to stay a boundary because it ends option words such as `if=`.
- Refuted from source, P2: resolving the start directory after the reviewer exits can stall if the checkout's mount is gone. The runner already works on the checkout after every attempt: it resolves the saved diff per command in this same function, and `review_diff.py` runs git on the checkout to see whether the candidate changed. A checkout that cannot be reached stalls those first; this change adds no new dependency on it.
- Deferred, P3: a case that fails if a file-system call receives reviewer-typed text. The check has no such call; a guard against one being added later is a separate test.

No code changed after D1.

## Deterministic checks

- The skills checker with the private leakage audit, on the candidate: `alias_audit_ok`, `r0_status=private-ok`, `ccl_skill_check_clean_ok`. Profile used: both (process-retro and the project aliases).
- `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main`: ok.

## Local lanes

Run with a umask of 022 and the test virtual environment (Python 3.12) first on the path.

- `make -k test-regressions-fast test-code-review` on 063e1216: rc=0. Both code-review shards passed, and the abort-leak probe passed for leg 1 and for leg 2 with both clients. The probe ran with `ABORT_LEAK_PROBE_REACH=1500`: with the default of 420 seconds, an earlier run of both legs on this branch at a load average between 40 and 58 never reached the probe point (`abort_leak_probe_unreached`, three setup attempts each). The suite the probe drives does not use the changed check.
- `make test-repo-gates` on the commit that adds these records: rc=0, with `alias_audit_ok`, `r0_status=private-ok` and `ccl_skill_check_clean_ok`. A first run failed on the reference line budget (505 lines against 500), which is why the Codex read rule is written in six longer lines; a second failed because the register row sat in a later commit than the first change to the skill, which is why the change is one commit.
- `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --repo-root . --base c9e5d63a`: ok.
- `python3 scripts/check-skill-count.py .`: ok.
