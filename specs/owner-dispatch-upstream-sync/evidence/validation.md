# Validation — owner-dispatch upstream sync

Branch `ccoalm/fix-owner-dispatch-upstream-sync`, rebased on `origin/main` `90749dd` (confirmed with `git ls-remote origin refs/heads/main` at 2026-12-02T19:29Z). Section 5 names the commit each review pass ran on. Those are the round's working commits (`7bbc3d8`, `40fba97`, `61374b4`, then one commit with the delta fixes); before pushing they were squashed into the single branch commit, whose tree equals the last working commit's.

## 1. RED

| Engine under test (candidate `scripts/owner-dispatch/test.sh`) | Result | Failing cases |
| --- | --- | --- |
| `origin/main` | `rc=1`, `PASS=138 FAIL=25` | Every sync allow case (12a, 12b, 12g, 12n, 12o, 12q, 12t, 12w, 12x first half, 12ad, 12ae, 12ag, 12ah, 12am), the 12v and 12aa controls, and nine retention reads (the function does not exist there). Raw list: `red-baseline.txt` |
| Design 4 from the deferred round | `PASS=136 FAIL=1` (run before 12ac existed) | 12ab: the round-five retention P1 reproduces |
| Candidate `7bbc3d8` (before review 1's fixes) | `PASS=141 FAIL=3` (run before 12ag existed) | 12ac, 12ad, 12ae: review 1's P1 and two P2s reproduce |
| Candidate `40fba97` (before challenge 1's fixes) | `PASS=155 FAIL=3` (run before 12am existed) | 12aj, 12al and the linked-worktree retention read: challenge 1's two P1s and the self-review clock finding reproduce |
| Candidate `61374b4` (before delta 1's fixes) | `PASS=159 FAIL=4` | 12am and three linked-worktree retention reads (shared value, default, include): delta 1's two P1s and the parentheses P2 reproduce |

Fixture correction found while taking the first baseline: the 12aa control ran in the session that had just been blocked, and a repeat Stop in a blocked session allows, so the control passed on `origin/main` too. The control now uses its own session (F32).

## 2. GREEN

Final candidate: the squashed branch commit.

| Command | Result |
| --- | --- |
| `bash scripts/owner-dispatch/test.sh` | `rc=0`, `PASS=163 FAIL=0` (twice) |
| `python3 hooks/test_hook_field_reads.py` | `576 cases, 0 failures` |
| `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` with the private R0 audit (`ALIAS_AUDIT_CMD`, `R0_BASE=origin/main`) | `rc=0`, `ccl_skill_check_clean_ok` |
| `git diff --cached --check` | `rc=0` |

The local lanes on the squashed commit (before this sentence was added) all returned `rc=0`: `make test-repo-gates`, `make test-regressions-fast`, `make test-code-review-1`, `make test-code-review-2`, `make test-code-review-abort-leak-1` and `-2` (each under `unshare --user --map-current-user --pid --fork --mount-proc`), and `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`. They had also passed on `7bbc3d8`. `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --repo-root . --base 90749dd` returned `review_evidence_present_ok: 2 review, 1 challenge`, and `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main` (with and without the proposed pull-request text) returned `shared_git_surface_gate_ok`.

## 3. Mutation walk

Each guard of `effective_base`, `retention_values` and `reflog_retention_cutoff` was mutated once on a temporary copy of `scripts/owner-dispatch/` and the whole suite run (script mutate.py (not committed)). The unmutated suite passes; every mutant fails.

| Mutant | Guard removed | Failing cases |
| --- | --- | --- |
| R1 | no reflog entry counts as a creation | 12e, 12i, 12i-2, 12k, 12l, 12m, 12m-2, 12x, 12z, 12aj, 12ak |
| R2 | move-only messages not anchored at the start | 12z |
| R3 | entries before the first touch also counted | 12q |
| R4 | newest reflog entry must be HEAD | 12y |
| R6 | every commit on a remote-tracking ref | 12f, 12p |
| R7 | baseline must be an ancestor of HEAD | 12s |
| R8 | reflog read checked for failure | 12v |
| R9 | first-touch time required (fallback to the current time) | 12aa |
| R10 | HEAD never returned | every allow case and both controls (16) |
| R11 | a created commit reachable from HEAD keeps the baseline | same as R1 |
| R12 | the reflog read must reach the first touch | 12ab |
| R13 | the first touch must be later than the retention cutoff | 12ac |
| R14 | fast-forward arguments may not contain `:` (URL) | 12ad |
| R15 | `gc.<pattern>` keys applied without matching HEAD | 12af (another ref's pattern) |
| R16 | "now" not mapped to the current time | 12af (HEAD-matching pattern and the linked-worktree reads) |
| R17 | a created commit already in the baseline still counts | 12ah, and 12a when its clone and first touch share a second |
| R18 | a discarded created commit still counts | 12ag, and 12ah when 12ag's commit shares its second |
| R19 | a fast-forward argument may start with `(` | 12aj |
| R20 | worktree configuration not consulted at all | 12af (four linked-worktree reads) |
| R22 | parentheses anywhere in a fast-forward argument rejected | 12am |
| R23 | git's default not counted for other worktrees | 12af (this worktree's never) |
| R24 | the shared config not read | 12af (value overridden only here) |
| R25 | `include.path` not followed | 12af (included file) |
| R21 | an older entry dated at or after the first touch is not checked | 12al |

No R5 (the number was retired in the deferred round). Without a behavioral case: the 1,000-entry reflog read limit and the 200-candidate bound (resource bounds), and the error exits of the per-candidate ancestry reads, which fall to the baseline side and which no git operation on an existing object reaches. R9 is phrased as a fallback to the current time because a fallback to an empty or zero time is also caught by R12's guard. A first attempt that dropped the "already in the baseline" check outright broke 12a (its clone entry shares the first-touch second); the check was restored and 12ah pins it without depending on timing.

## 4. Real baseline (private, read-only)

Session B's repository and its recorded `.basehead` (not committed): the functions were sourced from the candidate engine and `effective_base` called on that baseline. Result: HEAD. The baseline is 76 commits behind, all on remote-tracking refs; `extensions.worktreeConfig` is unset; the first touch is about 29 days newer than the 30-day retention cutoff; 3 reflog entries since the first touch, all `merge origin/main: Fast-forward`, and 105 older ones, so the read reaches the first touch. The `.basehead` mtime was unchanged afterwards.

A rejected alternative for the retention findings: treating a reflog file whose creation time is after the first touch as pruned. `git reflog expire` and a full `git gc` recreate the file even when nothing is pruned, and session B's HEAD log was recreated after its first touch, so that test would have kept blocking the motivating case.

## 5. Review passes

Receipts of the three conclusive passes: `reviews/review-1.json`, `reviews/challenge-1.json`, `reviews/delta-1.json`.

| Pass | Candidate | Reviewer | Result |
| --- | --- | --- | --- |
| Review, attempt 1 (`extraction_review_gate.sh --mode review --base 90749dd`) | `7bbc3d8` | none | Inconclusive, wrapper `rc=2`: Codex `timeout` (provider reported the model at capacity), Kimi `timeout`, OpenCode `invalid_model_output`; not counted |
| Review, attempt 2 (same command, packet `871d6335cb64…`) | `7bbc3d8` | Codex | 1 × P1, 4 × P2 |
| Challenge (`extraction_review_gate.sh --mode challenge --base 90749dd`, packet `a4e2a1cdd6bd…`) | `40fba97` | Codex | 2 × P1, 1 × P2 |
| Delta (`extraction_review_gate.sh --mode review --base 40fba97`, packet `591a3b17ca0d…`) | `61374b4` | Codex | 3 × P1, 3 × P2 |

The delta pass is the last external pass of this round. Its findings were handled with RED-then-GREEN cases and the mutation walk, or declined with the evidence in section 6. Three passes in, every P1 was in one class: telling which reflog entries came after the first touch, and whether any were pruned, from evidence other than the entries themselves (clock, configuration). Before handling the delta findings the design was reviewed again: the reflog-based authorship check stays; what can be closed without changing the baseline record is closed; the system clock and context-dependent configuration are environment under the engine's trust boundary.

## 6. Dispositions

| Source | Finding | Disposition | Proof |
| --- | --- | --- | --- |
| Round five of `specs/stop-recheck-ops-turns/` | P1: reflog retention drops the creation entry, the later fast-forward stays visible | Fixed: advance only when a read entry is at or before the first-touch second | 12ab, R12 |
| Round five | P1: forward reset onto a published descendant, or a fast-forward from a published local branch made in another worktree, is excused | Accepted residual by the user's choice of authorship semantics; pinned as intended allows | 12t, 12w; `plan.md` Design |
| Round five | P2: `rev-list` buffers every commit before the 500 check | Fixed first with a 501-commit read, then superseded by review 1's P2: no commit list is read | 12ae |
| Review 1 | P1: unreachable-entry expiry drops the entry that created a reachable commit (amend), while a pre-touch entry survives | Fixed: advance only when the first touch is later than the reflog retention cutoff; the earlier code comment claiming unreachable expiry never drops such an entry was wrong and is replaced | 12ac (real `git reflog expire`), 12af; R13, R15, R16 |
| Review 1 | P2: a pull from a URL is read as a creation | Fixed: any argument text without parentheses between the anchored `pull`/`merge` and `: Fast-forward` | 12ad, R14; 12z still blocks |
| Review 1 | P2: a sync of more than 500 commits keeps the baseline | Fixed: no size cap; publication is counted without buffering and each creation candidate is checked by ancestry (at most 200) | 12ae, 12ag, 12ah; R11, R17, R18 |
| Review 1 | P2: 12v's single-line shim lets the read-failure mutant survive when the sync lands a second later | Fixed: the shim returns the newest and the oldest entry, and a control session gets the same output with exit 0 and is allowed | 12v and control; R8 |
| Review 1 | P2: `red-baseline.txt` has whitespace-only lines and no case labels | Fixed: regenerated with the failing case labels and the exit status | `red-baseline.txt` |
| Challenge 1 | P1: `pull --rebase (pick): Fast-forward` (a replayed commit titled "Fast-forward") reads as a fast-forward | Fixed: fast-forward arguments exclude parentheses | 12aj, R19 |
| Challenge 1 | P1: with `extensions.worktreeConfig`, another worktree's stricter retention prunes this worktree's HEAD log | Fixed: every worktree's `config.worktree` counts toward the cutoff. Conditional includes that differ by context are environment, out of scope per `scripts/owner-dispatch/AGENTS.md` | 12af (linked worktree), R20 |
| Challenge 1 | P2: an own commit made just before the first touch in the same second counts as the session's | Not changed: the error is on the blocking side (today's behavior), and ordering entries within that second needs a change to the baseline record, which this round keeps byte-identical (`hooks/test_hook_field_reads.py`). Pinned as a residual | 12ak |
| Delta 1 | P1: a value overridden only in this worktree, under `extensions.worktreeConfig`, hides the shared value other worktrees inherit | Fixed: the shared config and git's defaults count too | 12af, R23, R24 |
| Delta 1 | P1: an `include.path` in another worktree's config is not followed | Fixed: every file is read with `--includes` | 12af, R25 |
| Delta 1 | P1: the clock went back before a session commit, dating its creation between the last pre-session entry and the first touch | Not changed: the system clock is environment, out of scope per `scripts/owner-dispatch/AGENTS.md`, and forging `GIT_COMMITTER_DATE` is deliberate evasion. Ordering entries by reflog position needs a baseline-record change, which this round keeps byte-identical (`hooks/test_hook_field_reads.py` compares engine state against a fixed baseline). Recorded as a residual in `plan.md` | `plan.md` Design |
| Delta 1 | P2: a ref name with parentheses reads as a replay | Fixed: only an argument starting with `(` is replay syntax | 12am, R19, R22 |
| Delta 1 | P2: the delta packet lacks the whole function and both callers | Not changed: a packet-composition limit of the delta lane, not a candidate defect; the whole function and its callers were in the review and challenge packets | section 5 |
| Delta 1 | P2: the full lanes are recorded for an earlier candidate | Fixed: the lanes were rerun on the final candidate (section 2) | section 2 |
| Self-review after challenge 1 | A clock set back after a session commit dates the later entries before the first touch and hides the creation | Fixed: past the first pre-touch entry, any entry dated at or after the first touch keeps the baseline | 12al, R21 |

## 7. Document readback

`scripts/owner-dispatch/README.md` (Stop paragraph), `plan.md` and this file were reread against the tighten-doc closeout rubric after each change round. Defects found and fixed: the README sentence carried two sentences inside one parenthesis (split into its own sentences after the actor rules), `plan.md` cited a backup branch a reader at HEAD cannot resolve (removed) and stated publication as a double negative (rewritten), and this file named the wrong section number.
