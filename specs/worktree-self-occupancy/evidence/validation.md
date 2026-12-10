# Validation — worktree-self-occupancy

Base: `origin/main` at `8a4866c5`, confirmed with `git ls-remote origin refs/heads/main` at 2026-12-10T06:05Z and again before pushing; contained in HEAD. Commit ids below name the reviewed candidates.

## Behavioral evidence (RED-baseline)

- New cases in `hooks/test_proposed_next.py`, run with the candidate test file against the base hook (`git worktree add --detach … origin/main`, test file copied in): 13 subtest failures on the first candidate. The merge-then-stop test fails for the Claude `gh pr merge` fixture, the Claude `cd … && glab mr merge` fixture, the Codex `exec_command` fixture and the Codex code-mode fixture; the occupancy test fails on all four restatements under both event sets. The exceptions test passes on base, as it must (base never reminds).
- Mutation walk on every candidate, each mutant in a disposable copy with the unmutated suite green. On the final code every guard turns a named case red when removed: queued flags and queue output, `||`/`&` after the merge, the `cd` rule, here-document skipping, keep words (this turn and mid-turn), keep word with path or branch and its whole-name match, locked worktrees, permanent, release and `origin/HEAD` branches, the ancestor check, target other than source and not the default, the Codex code-mode exit check, the turn boundary, the overflow re-raise (claim already taken or unavailable), the spent-budget silence, and the read-only git set. Guards no mutant could reach were removed instead of kept untested.
- Replay of recorded private sessions (offline, not committed; fresh `TMPDIR` per stop): the 7 Codex post-merge stops ending on "blocked: … the current session still uses the worktree" from 5 sessions. Every one already received a Stop reminder live (continuation or decision recheck) and the stop was restated. Base reminders name the self-occupancy case 0/7; candidate 7/7.
- Replay of the Stop check's transcript half (detection code of `cfd71c51`; the later commits only add quiet cases) over the last 12 days of Claude transcripts and the December Codex rollouts. Repository state cannot be replayed, because those worktrees have been removed since, so a merge found in the turn counts as a firing when the agent did not run `worktree remove` itself in that turn:
  - Stops whose next user message was 「清理worktree」: Claude 98 of 141 fire, Codex 8 of 11. In the other 43 Claude and 3 Codex turns the agent had run `worktree remove` (repository state then decides).
  - Stops with a different next message: Claude 192, Codex 6 fire on the transcript half. Of the Claude ones, 11 merged only a remote-tracking ref (`origin/…`), which no linked worktree carries, so the repository half stays quiet; the rest are platform (126), local (33) or mixed (22) merges whose worktree may or may not have still existed. Under the teardown rule a surviving source worktree is owed cleanup in that turn either way; the cost of a firing is one bounded block per user turn.
- Added Stop-hook time of `post_merge_note` on the six largest transcripts (40–84 MB, none with a merge in the last turn): 23–55 ms. Git calls share one 1.5 s budget inside the hook's 5 s host timeout; a test with a fake clock pins that the budget is shared and a spent budget is silent.
- `hooks/remind-post-merge-cleanup.sh` was left unchanged: its text never mentions occupancy, and `hooks/test_hook_remaining_field_reads.py` compares its stdout with baseline `788470c` (an added line failed `stall/post-merge/nuls differs from baseline`).

## Review R1 (independent, Codex)

`evidence/review-R1.json`, reviewed commit `9e5b47ae` (code `28bce12a`), base `8a4866c5`: 19 findings (5 P1, 12 P2, 2 P3). Fixes landed in `92e025d4`; the shell-attribution rules among them were later replaced (see D1).

| # | Finding | Decision |
| --- | --- | --- |
| 1 | P1 platform merge bound to the cwd worktree, not the PR's source | addressed in the reminder: confirm the merged source is this worktree's origin repository and branch; "the merged source is another branch" is a reason to leave it |
| 2 | P1 merge queue or `--disable-auto` counted | fixed: `--disable-auto` joins the queued flags; queue or auto-merge output does not count |
| 3 | P1 `merge \|\| true`, `false && merge; true` | `\|\|` and `&` after the merge are skipped; the rest is a residual of the best-effort design (D1) |
| 4 | P1 "do not remove the worktree", "Merge only. No cleanup yet." | fixed: keep words cover them |
| 5 | P1 repository-specific permanent branches | fixed: `origin/HEAD`'s branch and names containing integration, stable or hotfix are protected |
| 6 | P2 an earlier keep instruction silences later merges | fixed: only this turn's prompt and mid-turn messages; earlier words are in the reminder's exception list |
| 7 | P2 mid-turn keep message | fixed: human `queued_command` attachments are read |
| 8 | P2 an overflowing delivery scan skips the check | fixed: the check runs first and the overflow path keeps its result |
| 9 | P2 an earlier block in the turn consumes the cleanup | not adopted: the requester asked that the `stop_hook_active` guard and per-turn claim apply as for the other reminders; changing them belongs to the default-continue contract round |
| 10 | P2 merge window vs claim window | fixed: both read the last 1 MiB |
| 11 | P2 subshell `cd` | superseded by the `cd` rule (D3) |
| 12 | P2 `refs/heads/` source | fixed |
| 13 | P2 already-integrated branch; default-branch evidence | an integrated worktree is owed cleanup; local merges into the default branch no longer count |
| 14 | P2 prefilter and `-S` | fixed |
| 15 | P2 `write_stdin` / `merge --continue` completion | not adopted: misses, never wrong blocks |
| 16 | P2 budget | fixed: shared budget from the check's entry, no filesystem calls before git |
| 17 | P2 other-process and integration checks missing from texts | fixed in the reminder and `NOT_BLOCKERS` |
| 18 | P3 bare main record, quoted porcelain paths | fixed: first record is the main checkout; `--porcelain -z` |
| 19 | P3 merges beyond eight, targets beyond three | fixed: 32 merges checked, "and N more" |

## Challenge C1 (adversarial, Codex)

`evidence/challenge-C1.json`, reviewed commit `92e025d4`: 13 findings (11 P2, 2 P3). Gate-fireability was in scope (item 5 of the focus). Fixes landed in `aaf9012d`: `cd`/subshell and quoting rules (later replaced, D1), platform `--repo` comparison (later removed, D3), local merge target other than source and not the default (kept), keep words "leave <path> checked out" and "do not touch the worktree" (kept), check order (kept), overflow re-raise (kept), "rescue costly or uncertain artifacts and list what you kept or dropped" (kept). Not adopted: other agents or deploys in the worktree and the platform default branch (the hook cannot observe them; both are in the reminder's exception list), and `write_stdin` or `merge --continue` completions (misses).

## Delta D1 (Codex) and the redesign

`evidence/delta-D1.json`, `92e025d4..aaf9012d`: 17 findings (10 P1, 7 P2). Ten of them, like R1 finding 3 and C1 findings 1–4, are about one inference: reading from shell text which worktree a platform merge belongs to and whether it completed. D1 finding 4 also showed the C1 fix requiring "merged" in the output was wrong: `gh pr merge` prints nothing when stdout is not a terminal.

Deep self-review after the same class recurred across three passes: the hook blocks one stop with a reminder and deletes nothing. A wrong guess costs one bounded pass, and removal stays behind the reminder's confirm step, `git worktree remove` refusing dirty trees and `git branch -d` refusing branches not merged into their upstream or `HEAD`. Precise attribution of a PR to its source needs the platform, which the hook must not call. So the attribution rules were removed rather than refined and the reminder was made conditional ("If that merge integrated this worktree's branch"). Landed in `cfd71c51`: any non-queued merge invocation in a successful call counts except one followed by `||` or `&`; no output requirement (silent `gh` counts); locked worktrees skipped; a prompt naming the worktree or branch with a keep word keeps it; overflow re-raised when the claim state is unavailable; budget 1.5 s.

## Delta D2 (Codex)

`evidence/delta-D2.json`, `aaf9012d..cfd71c51`: 11 findings (1 P1, 9 P2, 1 P3). Fixed in `bd733551`: here-document bodies are data; a merge after a separate `cd` has an unknown directory; locked worktrees stay valid merge targets; "remove <path>" without a keep word still reminds; a Codex call that exits 0 with empty output counts. The P1 (another repository with the same branch at the same SHA) got a `--repo` comparison, which D3 then took apart; see below. Residuals: an already-merged or queued PR whose silent `gh` call exits 0, `true || git merge`, a branch switch after a local merge, `--body '||'`, queue text from another command in the same call, total hook time on a slow filesystem.

## Delta D3 (Codex), last external pass

`evidence/delta-D3.json`, `cfd71c51..bd733551`: 11 findings (3 P1, 8 P2). The three P1s target the repository-selector parser added for D2's P1: selectors before the subcommand or after flags, paths containing `/pull/`, and the PR's source repository (a fork) differing from the destination the selector names. This was the fifth review round, so the round closed by evidence instead of another pass:

| Finding | Disposition | Evidence |
| --- | --- | --- |
| P1 source repository not checked; P1 selectors in other positions; P1 `/pull/` path truncation; P2 fork PR rejected | resolved by removal in `644985ea`: the selector parser is gone, so no selector decides anything; the reminder asks the agent to confirm that the platform merged from this worktree's origin repository and branch at the head SHA | positive subtest "another repository selected" (`gh -R other-org/project pr merge 7`) asserts the confirm sentence; `test_post_merge_check_runs_only_read_only_git_commands` pins that the check runs only `rev-parse`, `worktree list`, `symbolic-ref` and `merge-base`, red when a `worktree prune` is injected |
| P2 `(cd x); merge` suppressed; `cd x && git status; merge` attributed to the call's directory | fixed: any `cd` other than the one joined to the merge makes the directory unknown | quiet subtests "separate cd before the merge", "cd joined to another command"; mutant red |
| P2 "Keep feature/lane-v2" kept feature/lane; "Preserve <path>" not a keep word | fixed: whole-name branch match; preserve and retain added | positive subtest "another branch kept", quiet subtest "user preserves the path"; mutants red |
| P2 silent queued or already-merged `gh` result; `true \|\| git merge`; branch switch after a local merge; here-document edge forms (literal `<<EOF` in an argument, indented terminator); hook time on a slow filesystem | residuals of the best-effort design: each costs at most one conditional reminder, and teardown stays behind the agent's confirmation and git's refusals | read-only git test above |

Residual risk carried by the PR: the check is advisory and can remind about a worktree whose branch the merge did not integrate; the reminder tells the agent to confirm first and to leave it otherwise.

## Local checks

- `python3 -m unittest -q hooks.test_proposed_next hooks.test_host_input`: OK on every committed candidate.
- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` with `CCL_SKILL_BASE_REF=origin/main`, `R0_BASE=origin/main` and the private alias audit: `alias_audit_ok`, `r0_status=private-ok`, `ccl_skill_check_clean_ok`, rc=0 on `28bce12a`.
- `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main`: `shared_git_surface_gate_ok` on `aaf9012d`.
- Earlier full lanes ran on candidates that changed under them and are not counted. Final-candidate lanes are under "Final candidate".

## Final candidate

Code commit `644985ea`, records `c6c25c39`, version bump `bd28515d` (`@ccoalm/ccl-skills` 0.18.20: `package.json` and `package-lock.json` only). Runs on this host with umask 022, load average 70–185 from other sessions:

- `make -k test` on `c6c25c39`: rc=2. `repo_gates_ok: 40 suites`, `regression_fast_lane_ok: 48 suites`, `code_review_shard_1_ok: 11 suites`. Two suites failed on timing, neither reading a file this branch changes:
  - `hooks/test_hook_field_reads.py`: 4 owner-dispatch engine cases hit its 5 s stall timeout. Rerun alone: `576 cases, 0 failures`, rc=0.
  - `skills/code-review/scripts/test_review_gate.sh` (shard 2): two cumulative-budget deadline cases. Rerun alone: `review_gate_tests_ok`, rc=0.
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` on `c6c25c39`: `test_check_ccl_regressions_heavy_only_ok`, rc=0.
- `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --repo-root . --base "$(git merge-base origin/main HEAD)"` after `git fetch origin main`: `review_evidence_present_ok: 4 review, 1 challenge`, rc=0.
- `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main --pr-text-file <proposed PR text>`: `shared_git_surface_gate_ok`.
- On `bd28515d`: `python3 scripts/check-release-version.py .`: `release_version_ok: 0.18.20 at or above released 0.18.19`. After `npm ci --prefix packages/ccl-skills-npm` (this worktree had no `node_modules`; the first run failed with `tsc: not found`, attempted: `npm --prefix packages/ccl-skills-npm test` rc=127): `npm --prefix packages/ccl-skills-npm test` pass 459, fail 0, skipped 3, rc=0; `npm --prefix packages/ccl-skills-npm run test:pack` pass 26, fail 0, rc=0. `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` with the private alias audit: `alias_audit_ok`, `r0_status=private-ok`, `ccl_skill_check_clean_ok`, rc=0.
