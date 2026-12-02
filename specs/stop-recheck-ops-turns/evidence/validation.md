# Stop rechecks for operations turns — Validation

Branch `ccoalm/fix-stop-recheck-ops-turns` on `origin/main` `f9026d3`. Section 5 names the commit each review pass ran on. The owner-dispatch defect (defect 4) is deferred; its design record is in `plan.md` (Owner-dispatch baseline), and this record covers it only where review rounds touched it.

## 1. RED baseline

The new cases were added first and run against the unchanged `hooks/host-input.py`. Output: `red-baseline.txt`, which also holds the RED run of the deferred owner-dispatch cases.

| Command | Result |
| --- | --- |
| `python3 hooks/test_proposed_next.py` | `rc=1`, 86 tests, 17 failures, all in the five new tests: both backticked `blocked:` labels, the backticked current action, all 11 hand-back texts, both operations owners, the missing-default restatement. The quiet controls inside the same tests passed. |

Cases added after each review pass were run against the revision that pass reviewed:

| Case | Revision | Result |
| --- | --- | --- |
| Prior backticked handoff, now its own subtest | base `f9026d3` | fails on its own |
| Soft-wrapped optional offers (2), legacy permission and step shapes after a skill load only (3) | reviewed `fba2162` | 5 quiet controls fail |
| Reply-and-I-will request, soft wrap inside `请提供`, conditional list introduction, labelled status with a hand-back and no work | challenged `f484edd` | 16 failures in the two hand-back tests |
| Numbered optional-input list, `1) Reply with …` | delta-reviewed `4c98900` | 2 failures |
| "Please confirm …", a bold conditional lead-in, a long optional list | final-pass `92d18dc` | 2 failures and 1 error (the long list exceeds the hook timeout) |
| Optional sentence before a mandatory list, two inline-code quotes, scoped restatement and formatting text | round-five `aa521cd` | 6 failures |

## 2. Candidate runs

| Command | Result |
| --- | --- |
| `python3 hooks/test_proposed_next.py` | `rc=0`, 87 tests OK |
| `python3 hooks/test_host_input.py` | `rc=0`, OK |
| `bash scripts/owner-dispatch/test.sh` | `rc=0`, `PASS=98 FAIL=0` (engine unchanged from base) |

One existing case changed meaning. `test_quoted_examples_and_commentary_do_not_establish_eligibility` pinned a whole line `` `proposed-next: run checks` `` as an example; it came from the commit that first added the hook, with no recorded reason. Real sessions write their own handoff that way, so the case now pins a label inside a sentence and a backticked placeholder, both still non-handoffs.

## 3. Applied mutation walk

Each mutant changes one guard in a temporary copy of the hook, and the named tests run from that copy. Scripts: `mutation_walk.py` (not committed) and inline follow-ups for later guards. Unmutated controls had no failures, and each failing list was the owning case alone.

| Mutant | Guard removed | Failing case |
| --- | --- | --- |
| M1 | inline-code unwrap in `handoff_line` | `test_backticked_handoff_line_is_a_handoff` |
| M2 | hand-back detection | `test_hand_back_requests_after_skill_work_are_rechecked` |
| M3 | `CONDITIONAL_OFFER` exclusion | same |
| M4 | completed-skill evidence for hand-backs | same |
| M5 | evidence check always true | `test_hand_back_requests_without_any_work_stay_quiet` |
| M6 | `OPERATION_OWNERS` emptied | `test_release_owner_turn_without_a_label_gets_the_formatting_reminder` |
| M7 | restatement clause in `NOT_BLOCKERS` | `test_decision_recheck_names_a_missing_default_as_a_restatement` |
| M8 | look-up sentence in the formatting reminder | `test_release_owner_turn_without_a_label_gets_the_formatting_reminder` |
| M9 | three-block window narrowed to one | `test_hand_back_requests_after_skill_work_are_rechecked` (request three blocks from the end) |
| M10 | `OPERATION_OWNERS` dropped from `delivery_eligible` | `test_release_owner_turn_without_a_label_gets_the_formatting_reminder` |
| M11 | "把" branch accepts "我就" | `test_hand_back_requests_after_skill_work_are_rechecked` (quiet control) |
| M12 | "once you …" branch without "I'll" | same (quiet control) |
| M13 | soft-wrapped lines not joined | same (two wrapped optional offers) |
| M14 | permission and step shapes use the wider evidence | same (three legacy quiet controls) |
| M15 | list items do not start a block | same (bulleted condition, then request) |
| M16 | clause-initial "reply … and I will" form | same |
| M17 | CJK soft wrap joined with a space | same (`请` / `提供` wrap) |
| M18 | conditional list introduction not carried | same (optional-inputs list) |
| M19 | labelled hand-back rechecked without work evidence | `test_hand_back_requests_without_any_work_stay_quiet` |
| M20 | list marker kept in the block text | `test_hand_back_requests_after_skill_work_are_rechecked` (`1.` and `1)` cases) |
| M21 | "please confirm/approve" | same |
| M22 | emphasis not stripped before the colon check | same (bold lead-in) |
| M23 | conditional flag never set | same (optional lists) and `test_long_optional_lists_and_wraps_finish_within_hook_timeout` |
| M24 | the whole introduction, not its last clause, decides | `test_hand_back_requests_after_skill_work_are_rechecked` (optional sentence, then mandatory list) |
| M25 | inline code spans matched | same (two quoted examples) |
| M26 | restatement not scoped to authorized choices | `test_decision_recheck_names_a_missing_default_as_a_restatement` |
| M27 | formatting reminder not scoped to authorized choices | `test_release_owner_turn_without_a_label_gets_the_formatting_reminder` |

Mutants that failed for the wrong reason were redone: a first M16 broke the pattern's syntax. The owner-dispatch designs had their own walks (each guard killed by its owning case); they are kept with design 4 on the local backup branch named in `plan.md`.

## 4. Private replay

Material: two real Codex sessions (labels A and B), truncated at each stop and passed to `delivery_reminder`. Not committed; script `replay.py` (not committed).

| Stops | Base | Candidate |
| --- | --- | --- |
| A: 16 stops, release support, owners loaded, no edits | 16 silent | 10 decision rechecks (hand-back requests and two backticked `blocked:` labels), 6 formatting reminders |
| B: 3 stops, configuration hand-over, diagnosis and rollout owners, no edits | 3 silent | 3 formatting reminders, including the "what is missing is the channel" stop |

Session B's repository also supplied the evidence that retired owner-dispatch design 3: 63 of the 76 commits synced since its first touch carry the local committer identity.

## 5. Review passes

| Pass | Candidate | Client | Result |
| --- | --- | --- | --- |
| Review (`extraction_review_gate.sh --mode review`, receipt `reviews/review-1.json`) | `fba2162` | Codex | 2 × P1, 6 × P2 |
| Challenge (`extraction_review_gate.sh --mode challenge`, receipt `reviews/challenge-1.json`) | `f484edd` | Codex | 3 × P1, 5 × P2 |
| Delta (`review_gate.sh --mode review --base f484edd`, receipt `reviews/delta-1.json`) | `4c98900` | Codex | 2 × P1, 5 × P2 |
| Final, attempt 1 (`extraction_review_gate.sh --mode review --base origin/main`) | `92d18dc` | none | inconclusive, wrapper `rc=2`: Codex `codex_installed_skill_unavailable`, Kimi answered before reading the packet, OpenCode timed out; not counted |
| Final, attempt 2 (same, `CODEX_HOME` built from the branch's skills, `--host-remediation-attempted`; receipt `reviews/final-1.json`) | `92d18dc` | Codex | 1 × P1, 9 × P2 |
| Round five, attempt 1 (same) | `aa521cd` | none | inconclusive, wrapper `rc=2`: packet over 200,000 bytes because stored receipts were in the diff; not counted |
| Round five, attempt 2 (same, `--paths` without the receipts; receipt `reviews/final-2.json`) | `aa521cd` | Codex | 2 × P1, 7 × P2 |

Every P1 across the five rounds was on the owner-dispatch baseline (defect 4): the walk start, local-branch sources, reflog expiry, pull sources, branch deletion, identity, other-worktree commits and reflog retention. Rounds one to three narrowed and then replaced the design; round four replaced it again after the session B data; round five still found P1s. The root contract stops external review there, so defect 4 left this change and is deferred with its record in `plan.md`.

Hook findings and their dispositions:

| Round | Finding | Disposition | Evidence |
| --- | --- | --- | --- |
| Review | P2: a soft wrap separates a condition from its request | Fixed: soft-wrapped lines join into one block | M13 |
| Review | P2: the wider evidence also reached legacy permission and step shapes | Fixed: only hand-back requests use it (`decision_due`) | M14 |
| Review | P2: the RED row credited the prior-handoff case without isolating it | Fixed: separate subtest, failing on its own at base | section 1 |
| Review, challenge, final | P2: the reminders' disclaimer is not visible in the packet | Fixed: asserted on the skill-only and backticked-action paths | tests named in section 3 |
| Challenge | P2: "Reply with X and I will …" | Fixed; quiet control for "The server will reply …" | M16 |
| Challenge | P2: a soft wrap between `请` and `提供` | Fixed | M17 |
| Challenge | P2: a conditional list introduction does not govern its items | Fixed | M18 |
| Challenge | P2: a labelled status stop with a hand-back rechecks without work | Fixed | M19 |
| Delta | P2: `1.` ends a clause and `1)` hides a clause-initial request | Fixed: list markers are stripped | M20 |
| Final | P2: "Please confirm the deployment window." | Fixed | M21 |
| Final | P2: a bold conditional lead-in | Fixed | M22 |
| Final | P2: introductions copied into every item, repeated joins | Fixed: per-item flag, one join per block | M23, long-list test |
| Final | P2: a prior handoff or visible contract makes a hand-back eligible without a skill load | Not changed: those are the existing delivery evidence the formatting reminder uses, and a hand-back during an ongoing delivery is the target | plan, Eligibility |
| Round five | P2: an optional sentence before a mandatory list silences the list | Fixed: only the introducing clause decides | M24 |
| Round five | P2: an inline-code quote of a hand-back phrase rechecks | Fixed: inline code is not matched | M25 |
| Round five | P2: "any recommendable option is not a blocker" could override an approval or tradeoff | Fixed: both texts cover only choices the agent is already authorized to make and the evidence settles; approval, access and material tradeoffs stay blockers | M26, M27 |
| Round five | P2: M9 had no case with the request three blocks from the end | Fixed: case added | M9 |
| Round five | P2: the firing-point lesson was broader than the evidence | Fixed: scoped to reminder branches whose only signal is an owner list; replay described as how this gap was found | `references/firing-point-placement.md`, register row |
| Round five | P2: lanes and attempts not recorded | Recorded here and in section 6 | sections 5, 6 |

Round-five fixes were closed with RED-then-green tests and mutants (sections 1 and 3); the contract allows no further external round on this line.

## 6. Local lanes and gates

All on the final tree (commit `53998dc`; this record is the only later change), target `origin/main` `f9026d3` fetched before the review-evidence check.

| Command | Result |
| --- | --- |
| `make test-repo-gates` | `rc=0` |
| `make test-regressions-fast` | `rc=0` |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | `rc=0` |
| `make test-code-review-1` | `rc=0` |
| `make test-code-review-2` | `rc=2`: one case in `test_cli_review_wrappers.sh` ("Kimi reports a capability probe that exits on its timeout signal") at load average 66–78; `skills/code-review/` is identical to the target. Rerun alone: `bash skills/code-review/scripts/test_cli_review_wrappers.sh` `rc=0`, 246 ok, that case included |
| `make test-code-review-abort-leak-1`, `-2` (each under `unshare --user --map-current-user --pid --fork --mount-proc`) | `rc=0`, `rc=0` |
| `python3 hooks/test_agy_bridge.py` | `rc=0` |
| `python3 hooks/test_hook_field_reads.py` | `rc=0` |
| `python3 scripts/test_check_skill_count.py`, `python3 scripts/check-skill-count.py .` | `rc=0`, `rc=0` |
| `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --repo-root . --base <merge-base>` | `rc=0`, `review_evidence_present_ok: 4 review, 1 challenge` |
| `check-ccl-skills.sh` with the private R0 audit | `rc=0`, `ccl_skill_check_clean_ok`, `r0_status=private-ok` |
| `shared_git_surface_gate.py --base-ref origin/main`, with and without `--pr-text-file` | ok |
