# Review findings of step 2 and what was done about them

Step 2 of `specs/architecture-skill-consolidation/plan.md` merged two architecture skills into one. In this file, the challenge is a second review that tries to break the candidate once the first review's findings are fixed. `(absent)` marks a file that is not in the repository.

## Who reviewed what

| Round | Reviewer | Result | Notes |
| --- | --- | --- | --- |
| First pass, 6 partitions | OpenCode, deepseek-flash | Most partitions invalid | This client reads only about 50 KB at a time. It read just the first part of any larger partition and reported the truncation itself. A review that did not read its package is not evidence, so these results are not in the directory. Their valid findings were handled like any other; see the "OpenCode" rows below |
| Review, R1–R6 | Codex, OpenAI | Conclusions for all 6 partitions | `review-R1.json` to `review-R6.json`. The new skill was not yet installed in the local Codex, so the review used a temporary `CODEX_HOME` with the candidate's `skills/`. Its credentials were a link to the user's own file, and the user's global Codex configuration was not changed |

The partitions follow file groups of at most 200 KB each and together cover every file the candidate changed. Two kinds of change are in no review package and were verified by script instead: the 6 deleted mirrored references (`migrate_refs.py` rebuilds the merged files from them byte for byte) and the 30 references that were only renamed. R6 was sent as a rename-aware diff with only the 13 changed files.

## Findings of the first review

| Source | Severity | Finding | What was done |
| --- | --- | --- | --- |
| Codex R2 | P1 | The content check behind `retires:` counted boilerplate files that the successor package already had, identical to those of the deleted package, as "content brought over" | Fixed: only blobs that are new in the successor in this round count. The counterexample (copy a boilerplate file in one round, delete and declare in the next) went red on the unchanged gate first and green after the fix |
| Codex R2 | P1 | Folding consecutive mentions of one owner also applied to HEAD, so a duplicated path or value such as `a/a` could fold into a legal rename | Fixed: folding applies only to the rewritten baseline, HEAD is not normalized at all, and a bare slash no longer separates list items. In a counterexample where a skill that is not part of the merge writes a duplicated path, the gate without these two fixes lets it through (rc=0) and the fixed gate refuses it (rc=1) |
| Codex R2 | P2 | The Markdown citation exemption matched only file and cited path, so a new line reusing the same dead path would pass | Fixed: the key now includes the SHA-256 of the citing line. Test added: a new line with the same dead path is blocked, the historical line stays exempt |
| Codex R2 | P2 | The installer grepped for the name anywhere in `SKILL.md`, so an example line in the body counted as frontmatter | Fixed: it reads only `name:` in the frontmatter. The test, a personal directory with another name in the frontmatter, the same name in the body and a marker file with that name, failed on the old script first |
| Codex R1 | P2 | Node.js data modelling was sent to Go and Python references, and the RPC defaults of the shared method applied to Node.js too | Fixed: the data-modelling references are chosen by stack, and Node.js goes to `nodejs-service-dev`. The RPC/gRPC defaults are limited to Go and Python; Node.js uses the transport its platform contract names |
| Codex R1 | P2 | The old Go entry's "external dependency bootstrap contract" had no trigger in the new entry | Fixed: one line in step 4. The full text is still in the rules file under "Architecture defaults" |
| Codex R1 | P2 | The source table said that the outbox page supports "every durable side effect needs an outbox" | Fixed: limited to a state change that also sends a message, with a note that the audit and repair alternatives are a local rule |
| Codex R3 | P2 | The row of `python-service-dev` in the source register, the log of skill changes and their evidence, declared RED-baseline (a check that failed before the change) without a firing-path (the text or script that puts the rule into effect) | Fixed: the pointer sentences of that skill and of its counterpart `go-microservice-dev` now have a normative verb, and the row quotes that sentence |
| Codex R3 | P2 | The migration script did not compare the grep gate on the Python side | Fixed: it asserts that both gates are identical line by line once the stack names and sibling sentences are removed |
| Codex R3 | P2 | The coverage of the entry-rules script was not exhaustive | Fixed: it asserts that every second-level heading of the old entries is either migrated or in an exclusion table with a reason, that the core workflow has exactly 5 steps, and that only the title and one introduction precede the first heading |
| Codex R3 | P2 | The validation record still lacked per-case routing results and lane results | Added; the retest and the lane results on the final commit are in the last two sections of `validation.md` |
| Codex R5 | P2 | The grep pattern of the multi-tenant file missed `golang\.org/x/time/rate`, which its list names | Fixed: the migration script adds it to the pattern, which already lacked it on the baseline. `pika` in the list now matches the pattern's `\bpika\b` |
| Codex R5 | P2 | All three grep gates scanned from the top of the file, so the header text would be reported | Fixed: the scan runs from `## When this applies / does not apply` to the first stack part. No hits in any of the three |
| OpenCode | P2 | Step 1 named playbooks for Go and Python only | Fixed: chosen by stack; Node.js uses the layering and dependency rules of the step itself |
| OpenCode | P2 | In the shared region of `data-platform-architecture.md`, the name `data-modeling-and-migrations.md` became ambiguous after the merge | Fixed through the migration script: both stack files are named |
| OpenCode | P2 | The bodies of the three `platform-*` skills still said to look for a service-architecture skill per language | Fixed: all three point to `software-architecture`; register rows added |
| OpenCode | P2 | `docs/SKILLS.md` lost "platform selection" and "cross-repository" in the merge | Fixed |
| OpenCode | P2 | The `why_expected` of one bank case still used an old skill name | Fixed; the field is not used for judging |
| OpenCode | P2 | The source table (`method-grounding.md`) said that Fowler's article "Monolith First" reports "most" cases | Fixed: "almost all" of the cases Fowler had heard of, marked as a personal observation |
| OpenCode | P2 | The vendor list in `data-platform-architecture.md` is incomplete | Deferred: the text is from the baseline and has nothing to do with the move. Recorded as follow-up |

## Findings of the challenge

Codex challenged commit da1d184, after the review fixes, in 6 partitions: `challenge-R1.json`, `challenge-R2.json` and `challenge-R4.json` to `challenge-R6.json`. R3 was refused at first because the review receipts in the same directory pushed it over 200 KB. It ran without them on commit 3d4ddb3: `challenge-R3.json`.

| Source | Severity | Finding | What was done |
| --- | --- | --- | --- |
| R2 | P1 | The retirement-rename class looks only at changed paths, so "rename plus delete one reference" could slip through | Rejected by experiment: the gate before the challenge already refuses that case, because the deleted file is among the changed paths and the entries of baseline and HEAD do not match. An explicit check that both sides of the package have the same files and modes was added anyway, with the case as a regression test |
| R2 | P2 | Folding had no identifier boundary, so `x and x-extra` could fold into `x-extra` | Fixed: only whole identifiers count, and only lists that contain a retired name in the baseline are folded. The two-round counterexample (first write the retired name and "successor-extra", then change it to "successor-extra") passes the old gate (rc=0) and is refused by the new one (rc=1). A valid rename passes both |
| R2 | P2 | The installer could still move a personal skill with the same name and a marker file to the backup directory | Fixed: for the two architecture directories, `SKILL.md` must also be byte-identical to a version in this repository's history. Without Git history to compare, the directory stays and the user is told. The old installer moves the test directory; the new one leaves it in place |
| R1 | P2 | The "shared" column of the rules file read as if it applied to every stack, so Node.js would inherit the RPC defaults | Fixed: it says the column holds rules common to the old Go and Python entries, and that Node.js/TypeScript inherits none of them, the RPC/gRPC defaults in particular |
| R5 | P2 | If the start heading was renamed, the gate command scanned nothing and reported no hits | Fixed: it first checks that each boundary heading occurs exactly once and otherwise reports that the scan did not run. Checked: no hits in the three files, a forbidden word in the shared region is found, the same word in a stack part is not reported, a renamed heading is an error |
| R3 | P2 | The gate command checked that each heading occurs once but not their order; with the headings swapped it scanned nothing | Fixed with a single awk script: missing, repeated or swapped headings report that the scan did not run and exit non-zero. Checked on each of the three files: a clean file has no hits, a forbidden word in the shared region is found, swapped headings are an error, and so is a renamed start heading |
| R3 | P2 | The migration check skipped the content comparison for a dangling `.md` symlink and passed | Fixed: every expected file must be a regular file. With a migrated file replaced by a dangling link, the check reports `NOT_A_REGULAR_FILE` and fails; restored, it passes |
| R3 | P2 | The routing retest and lane results promised for the final commit were not there | Added in the last two sections of `validation.md` |
| R1 to R6 | P2 | Evidence gaps: a partition cannot see the others | See "Findings about missing evidence" |

## Incremental reviews

Codex reviewed the fixes in rounds. The first round covered every fix after the challenge, against the commit that the challenge had reviewed. Its first attempt called a tool with arguments outside the package and was void for that reason (`delta-toolviolation.json` (absent), recorded only here).

| File | Scope | Findings and fixes |
| --- | --- | --- |
| `delta.json` | All fixes after the challenge | Two P2, both fixed. When the scan did not run, grep also returned 1, the same as "clean": the command now extracts the shared region first and exits 1 for clean, 0 for a hit and 2 for not run, checked with five cases on each of the three files. The rename class did not allow any executable file in the package, so an unchanged script disqualified a pure rename: now the files and modes on both sides must match, and only changed files must be plain, non-executable text. The new positive case is refused by the old gate (rc=1) and passes the new one (rc=0) |
| `delta2.json` | Those two fixes | Only a note about missing evidence |
| `delta3.json` | The installer rewritten in pure bash (see "The installer's commands" below) | Two P2, both fixed. An empty first `name:` field was skipped in favor of a later one: the first one now decides, even if empty, and a test covers this that fails on the earlier code. `grep -q` exiting early could send SIGPIPE to `git`: the stream is now read to the end. This one is a precaution, because the installer does not set pipefail |
| `delta4.json` | The installer after that | Only a note about missing evidence. The SIGPIPE case cannot be reached there, so it has no regression test |
| `delta5.json` to `delta8.json` | `delta5`: the first version of two test fixes, `test_eval_runtime` and the OpenCode retry suite. `delta6` to `delta8`: later versions of the `test_eval_runtime` fix | `delta5`: keeping the parent alive lost the original boundary, and a zombie counted as alive. `delta6`: nothing confirmed that the group leader had exited. `delta7`: the time the leader reports is not the time it exits. All fixed; `delta8` has only a note about missing evidence |
| `delta9.json` | The `test_skill_paired_eval` fix | Only a note about missing evidence |
| `delta10.json` to `delta12.json` | The Kimi timing fix | See the last section |

After `delta2.json` the record calls the review converged: no P0 or P1 was open, and every P2 was fixed or marked as deferred. The later reviews cover fixes made after that point.

**The installer's commands.** On the final commit, `make test-repo-gates` failed in `scripts/test_install_status.py`. That test lets the installer use only a fixed set of external commands, and `awk` is not one of them. `frontmatter_name` and the lookup of historical fingerprints used `awk`, so an old `claude-code-review` directory was not recognized. The installer now reads frontmatter in pure bash and searches history with `grep`, and both installer tests pass.

## Findings about missing evidence

Every partition reported that it could not see the others: the gate implementation, the migration script or the full text of other skills. That comes with reviewing in partitions and is not a defect of the candidate. The partition that held each property reviewed it directly: gates and installer in R2, migration script and records in R3, pointers in R4, merged references in R5, renamed references in R6. Scripts prove zero loss and byte equality, and the per-case measurement proves routing.

R6 noted that byte-identical text does not prove that links still work after a move. The Markdown citation check resolves every `references/` link, and all pass.

Of the skills selected to guide the reviewer, only `software-architecture` had its text in the packages. The script that runs Codex calls the others by name, as installed on the machine. `native_skill_binding=established` in the results records that call; it does not prove that the model read each skill.

## Baseline test failures found in the local lanes

Three tests failed in the local lanes on the final commit. Two of them, `test_eval_runtime` and the OpenCode retry suite, were confirmed to fail on the baseline tree `origin/main` 2126c9d as well. `test_skill_paired_eval` has the same kind of cause but was not rerun on the baseline. The repository's rules require baseline failures to be diagnosed and fixed too; they cannot be waived.

All three gave a real process start-up too little time on a loaded machine. The budget belonged to the test fixture and not to the contract under test.

| Test | Failure | Diagnosis | Fix and proof |
| --- | --- | --- | --- |
| `test_timeout_stops_descendant_with_inherited_stdout` in `skills/skill-extraction-workflow/scripts/test_eval_runtime.py` | "fixture never reached the descendant path": 3/3 on the candidate, 2 of 3 on the baseline | A 0.5 s timeout has to cover starting two levels of Python processes, which took 0.59–1.07 s at a load of about 30. The group was killed before the grandchild started | Timeout raised to 6 s. The parent exits once the grandchild has reported, which keeps the original boundary: the leader is gone and the grandchild still holds the inherited stdout. The grandchild itself observes the leader's real end (a zombie counts as ended) and records it on the monotonic clock; the test asserts that this was before the timeout. The grandchild is reaped in `finally`. At a load of about 45, 6 parallel copies passed. Killing only the leader instead of the group turns the test red, and so does a leader that never exits; neither leaves a grandchild behind. `test_cli_signals_stop_detached_child` in the same file could fail at load peaks while waiting 3 s for the child to report; it now waits up to 15 s and stops as soon as the child reports |
| `test_timeout_kills_the_whole_process_group` in `skills/skill-extraction-workflow/scripts/test_skill_paired_eval.py` | `FileNotFoundError: child.pid` | In a 1 s timeout the leader has to start and write the child's PID. That took 0.47–0.89 s at a load of about 55, and longer at peaks | Budget raised to 6 s, an assertion that names the failed precondition, and the child reaped on failure. 4 parallel copies passed. Signalling only the leader turns the test red and leaves no child behind |
| 9 timeout cases in `skills/code-review/scripts/test_opencode_review_retry.sh` (absent) | 9 failures each on candidate and baseline, almost the same set, with `events_bytes=0` and `session_id_observed=false` | The wrapper has a 5 s total budget and the stub sleeps 8 s after its events. Under load the wrapper's own preparation used most of the budget, and the stub was killed before it printed. The last 5 CI runs of `main`, at low load, were green | Time scale enlarged to a 15 s budget and a 24 s sleep, with the reason in the stub's comments. At a load of 28–57 that alone took the failures from 9 to 0. The lane takes about two minutes longer in CI |

## A fourth timing failure, found on 9cc1a4a

`make test-code-review` on 9cc1a4a failed 3 Kimi cases in `test_cli_review_wrappers.sh` (absent). The script under test, `kimi_review.sh` (absent), and the test file were both identical to `origin/main` 2126c9d, so the failure came from the baseline; the last 3 CI runs of `main` were green.

**Goal and limits, written before the edit.** Timing tests must not fail because of the wrapper's own start-up time on a loaded machine, and must still catch a probe without a time limit and a budget from which the probe's time is not deducted. Only the 3 failing Kimi cases in that file were in scope. `kimi_review.sh` was not changed, and the `probe_elapsed` cases of other clients did not fail and were left alone. Simply raising the fixed threshold could hide a broken limit, so the bounds subtract the start-up time measured in the same run and keep the original 2 s of slack. If the probe had still exceeded its limit without the start-up time, the limit itself would have been broken and not the fixture. The budget case had already been changed once before this was written down; the other two were edited only afterwards. The fix was complete only when the unchanged version passes under high load, each mutated version goes red because of its matching assertion, Codex has done an incremental review, and the local lanes have run again on the new commit.

| Test | Failure and diagnosis | Fix |
| --- | --- | --- |
| `Kimi bounds a capability probe that ignores its timeout signal`, `Kimi reports a capability probe that exits on its timeout signal` | rc, reason and exit codes (137, 124) were right; only the elapsed-time assertions (≤8 s, ≤7 s) failed, and an instrumented rerun at a load of about 18 took 9 s in both. At a load of about 27, even a probe that fails at once (`capability_emfile`) took 6–7 s, one that ignores TERM 11–13 s and one that times out normally 10 s, 3 runs each. That is the baseline plus about 5 s and 3–4 s, which fits the 5 s limit and the 1 s kill-after | Measure the start-up baseline with `capability_emfile`, then assert at most baseline + 8 s and baseline + 7 s. The baseline is the faster of two samples |
| `Kimi charges the capability probe against the MCP lane timeout` | `kimi_timeout`, rc=2. The lane budget runs from the start of the script (line 74 of `kimi_review.sh`), and under load the start-up plus the stub's 2 s probe delay used up all 10 s | Budget 30 s, probe delay 8 s. The `timeout` stub also logs the time of each call in `timeout_times`; `timeout_args` is unchanged. The test asserts that the formal timeout is at most 22, and at most 30 minus the time used before the formal call plus 6. A wrapper that deducts everything is off only by the few seconds outside its own timing. One that forgets the probe is off by 8 s, which the 6 s of slack cannot absorb at any load |

Three incremental reviews shaped this fix:

- `delta10.json`, first version. A single slow baseline sample loosened both bounds, hence the faster of two. The remaining risk: if both samples are slow, a regression smaller than that error can go unnoticed. Every timing test that tolerates load pays this price; the old fixed limit failed the other way, with false alarms under load. The assertion `formal < 30` did not prove that the probe's time was the part deducted, hence the bounds in the table.
- `delta11.json`, second version. With 8 s or more of start-up, a wrapper that deducts only the start-up also satisfies "at most 22", hence the second bound, tied to the measured time.
- `delta12.json`, third version. Only a note that the package did not show the last line of `timeout_times` to be the formal call. In `kimi_review.sh`, `timeout` is called at line 867 (doctor), line 906 (probe) and lines 1020 and 1027 (formal review), so the formal call is always last, and both logs are cleared before each case.

Mutation check of the third version, which breaks the wrapper on purpose to see which case fails: the test file cut after the third case, 7 copies of `skills/code-review` in parallel at a load of about 24–27. G is the number of seconds by which the formal timeout exceeds "30 minus the time used".

| Variant | Result |
| --- | --- |
| Unchanged | 0 failures, G=0 |
| `ctlslow`: correct wrapper with 9 s more start-up | 0 failures, G=0, so slow start-up causes no false alarm |
| M1: probe kill-after 10 s instead of 1 s | Only the "ignores its timeout signal" case red |
| M2: probe limit 5 s longer | The probe timeout case red. In the check of the previous version, the "ignores" case went red too; the reason for the difference was not recorded |
| M3: formal timeout does not deduct the time used | Only the budget case red, G=16 |
| M4: deducts the start-up and adds the probe's time back | Only the budget case red, G=8 |
| `m4slow`: M4 with 9 s more start-up | Only the budget case red, G=9. Its formal timeout is 16, so the assertion "at most 22" alone would have passed it |

Each mutation made only its matching assertion fail; the others were not affected.

That the full file passes under load is shown by the complete local lanes on the fixed commit, in `validation.md` under "Repository lanes".

**Open.** This was the fourth time in one round that the same lesson came up: a timing test should subtract a start-up baseline measured in the same run instead of using a fixed wall-clock limit. The lesson belongs in `testing-strategy`. This delivery covered only the repair of the failing test lane, so the lesson is recorded here as `pending`, for a separate change.
