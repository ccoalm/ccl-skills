# Validation — install-gates engine hardening

Source: an external review of the engines as vendored into a product repository (13 items,
plus 3 reproduced by the installing session). Every item was treated as a hypothesis and probed
on synthetic repositories in the suites below before any code changed.

## RED baseline

The final test files run against the base engines (`git archive origin/main`, engines unchanged):

- `bash scripts/owner-dispatch/test.sh`: PASS=177 FAIL=24. Failing: R1, R1b, R1c, R1e, R2, R3,
  R3b, R4, R4c, R4d, R5, R5e, R6, R6b, R6c, R6e, R7, R8 (five option forms, all hung to the 5 s
  timeout), R9b, R9d. Passing on base, and kept as regression guards: R1d, R2b, R2c, R4b, R4e,
  R4f, R5b, R5c, R5d, R6d, R7b, R9, R9c.
- `bash skills/product-rd-workflow/scripts/test_check_agent_contract_coverage.sh` with `GATE`
  set to the base script: 17 passed, 8 failed (7a, 7b, 8a, 8c, 8e, 8f, 8h, 9). 8b, 8d and 8g pass
  on base.
- `bash scripts/control-plane/test.sh`: 48 passed, 1 failed (requirements.in).
- E731: an AST scan of the base `hooks/host-input.py` finds one lambda bound to a name, line
  1944; `ruff check --isolated --select E4,E7,E9,F` (external) reports the same single error.

## Dispositions

| Item | Verdict | Change | Proof |
| --- | --- | --- | --- |
| Bash heuristic drops root-level globs (`**/*.go`) | confirmed | literal suffix after the last `*` when the prefix is empty; all-wildcard globs always match | R1, R1b, R1c; control R1d |
| `**/*.md` always excluded | confirmed | opt-in key `gate_markdown` (default off, excludes still apply) | R9–R9d |
| E731 in `hooks/host-input.py` | confirmed | lambda → def | `scripts/test_install_gates_runtime.py` VendoredLintTests |
| Explicit false for `gate_bash` ignored | confirmed | `cfg_get` defaults only on null | R2; R2b/R2c keep strict defaults |
| Valid boundary skipped the Bash marker | confirmed | marker written before allowing, as on the Edit path | R3, R3b |
| Failed Skill loads counted | confirmed | verifier reads `completed_skills`; jq fallback requires a non-error result | R4, R4b; existing VI cases now use realistic id+result transcripts |
| Stop diffed the cwd checkout, not the worktree with the edits | confirmed | linked-worktree baselines record their root; Stop judges that checkout | R5, R5b, R5c |
| apply_patch hard deny without Python, before opt-in | confirmed | without the normalizer: not opted in or disabled → allow, non-strict → advisory, strict → deny | R6–R6d |
| `status` reports opt-in that enforcement rejects | confirmed | `opted-in: yes` only via `opt_in_root` | R7, R7b |
| Missing option value loops forever | confirmed | `need_value` guard; `--ttl` must be digits | R8 (5 argv forms) |
| Coverage `--fix` writes through a symlinked parent | confirmed | parent-component check; reported as symlinked | case 7a, 7b |
| `--enforce` accepts unstaged contracts | confirmed | `--enforce` reads the index only | case 8a–8d; 1e, 3, 5c fixtures now staged |
| Generated RPC/HTTP dirs get contract stubs | confirmed | `kitex_gen hertz_gen` added to default excludes | case 9 |
| Verification/deploy scripts classified product-only | narrowed | `requirements*.in` added (generic toolchain manifest); root `check.sh` and `deploy/...` are repository-specific names, configured through `extend_globs` as `scripts/control-plane/README.md` documents | control-plane suite |
| Codex skill reads unverifiable in the vendored copy | not changed | see below | source |
| Concurrent sessions overwrite `boundary.json` | not changed | see below | source |

### Not changed

- **Codex skill-read evidence in the vendored copy.** The finding is accurate for the copy under
  a product repository: `hooks/host-input.py:227` compares a read against `skills/` next to the
  helper, which a product repository does not have. It does not reach the gate: both host hooks
  run the plugin's own engine (`hooks/owner-dispatch-stop.sh:9`, `hooks/owner-dispatch-guard.sh:10`
  resolve `ENGINE` from the plugin root), and that engine's `HOST_INPUT`
  (`scripts/owner-dispatch/owner-dispatch.sh:62`) sits beside the plugin's `skills/`. Only a manual
  `verify-invocations` run from the vendored copy loses Codex evidence, and that command reports
  it as "(or unverifiable)", its documented fail-open. Judgement: trusting reads from other
  install roots would widen what counts as a load, which a manual command does not justify.
- **Concurrent sessions share one `boundary.json`.** Per-actor binding is the accepted residual
  written at `scripts/owner-dispatch/owner-dispatch.sh:308`. Binding a record to a session would
  need the session id at `record` time, which the command only takes from two environment
  variables (line 1234 of the engine) that hosts do not reliably set. The
  false-block direction (another session's owners checked against this transcript) is capped at
  one block per actor.

## Review round 1 (extraction review, Codex, candidate 03272f25)

18 findings, all accepted. Each fix has a case that fails on 03272f25 and passes now
(03272f25 run: owner-dispatch 194/201 with R1e, R4c, R4d, R4f, R5d, R5e, R6e failing; coverage
21/25 with 8e, 8f, 8g, 8h failing).

| Finding | Fix | Case |
| --- | --- | --- |
| jq fallback `index([.id])` errors, silently passing | id bound before lookup | R4d |
| Only failed loads → empty set → fail-open | "requested but all failed" is evidence | R4c |
| Request without id/result counted as never invoked | count requests minus explicitly failed ones; normalizer adds Codex reads | R4f |
| Slurped transcript in the jq fallback | two streaming passes | source |
| Worktree redirect hid a second worktree | Stop judges cwd and the recorded worktree | R5d |
| Disabled cwd config stopped Stop before the worktree | each checkout's own config decides | R5e |
| Advisory unread patch left no activity | marker written before advisory | R6e |
| `**/go.mod` stem kept a leading `/` | stripped | R1e |
| Contract emptiness/mode read from the working copy | `--enforce` reads mode and blob from `git ls-files -s` | 8e, 8f |
| Untracked symlink at a contract path skipped | index-only check in `--enforce` | 8g |
| Intent-to-add contract counted | its empty blob reports it as empty | 8h |
| Per-directory scan of the contract list | one sorted `comm` | source |
| R8 accepted any non-zero exit | asserts exit 2 | R8 |
| No-Python PATH dropped jq outside `/usr/bin` | built from every PATH directory | R6, R4d |
| `sed -i` fixture not portable | fixture written with printf | R1b |
| R5c could pass without the fallback | asserts removal; a cwd change must block | R5c |
| VI-14 spoof had no result | id and successful result added | VI-14 |
| RED counts recorded from an earlier test version | rerun with final tests (above) | — |

## Challenge (extraction challenge, Codex, candidate a4bab47b)

16 findings. Five hit one design: a single session baseline shared by every checkout.
Replaced, not patched: each checkout gets its own baseline (`base_pfx`; the main checkout
keeps the original state names), Stop judges every baselined checkout and checks the boundary
against the checkout that changed. 14 cases fail on a4bab47b and pass now (owner-dispatch PB1,
PB2, PB3, PB3b, PB4, PB5, PB6, PB7, PB8, PB9, PB9b; coverage 8i, 8j, 8k, 8l).

| Finding | Disposition | Case |
| --- | --- | --- |
| Boundary checked against cwd, not the changed checkout | fixed | PB3, PB3b |
| Later checkout touched after the first baseline not recorded | fixed (per-checkout baselines) | PB1 |
| Shared baseline compared both checkouts to one HEAD | fixed (per-checkout baselines) | PB2 |
| Subagent paths not tied to a checkout | fixed (per-checkout touched lists) | PB4 |
| Worktree removed and recreated at the same path | not changed: needs a removal and recreation inside one session; documented in `scripts/owner-dispatch/README.md` | — |
| Patch fallback used `$PWD`, not the payload cwd | fixed | PB7 |
| Normalizer start-up failure hard-denied | fixed: same policy as no normalizer | PB8 |
| Failed-id list re-split per event | fixed: one lookup object; 20,000 events with 3,334 failed ids ran in 1.1 s | source, timing |
| `mktemp` failure read as "all loads failed" | fixed: unreadable evidence fails open | PB5 |
| Character-class and extglob globs | fixed: literal cut at the first glob character | PB6 |
| Gitlink accepted as a contract | fixed: only regular-file modes count | 8i |
| Intent-to-add sources demanded contracts | fixed: `--enforce` reads `git write-tree` | 8j |
| Unresolved contract conflict passed | fixed: `write-tree` fails, run fails | 8k |
| `sort`/`comm` failure ignored | fixed: each step checked | 8l |
| `--fix` races a concurrent directory swap | not changed: a process that swaps directories during the scan already has write access to the repository; the check stops writes through an existing symlink | — |
| Option value that is another option | fixed | PB9, PB9b |

## Delta review (Codex, a4bab47b..a7c01170; last external pass)

17 findings (12 P2, 5 P3; no P0/P1). Nine cases fail on a7c01170 and pass now (owner-dispatch
PD1–PD7; coverage 8m, 8n). PB3D (two changed checkouts) and the fresh-session PB3b passed on
a7c01170 too and stay as guards. PD3 and 8m first failed on the fix itself for fixture reasons
(a raw tab in hand-built JSON is invalid, `jq` rc=4; `--git-path` is relative to the repo, not
the test's cwd); both fixtures were corrected.

| Finding | Disposition | Case |
| --- | --- | --- |
| Worktree names that sanitize alike share state | fixed: worktree id is a hash of its name | PD1 |
| Long worktree names overflow a file name | fixed by the same fixed-length id | source |
| Worktree moved after its baseline | fixed: the recorded path follows the move | PD2 |
| Tab or newline in a checkout path | fixed: NUL-delimited enumeration | PD3 |
| Main checkout with a separate git dir | fixed: cwd is used when it is the main checkout | PD4 |
| Two checkouts covered by two different records | fixed: one copy of the record serves every check | PB3D, source |
| Lookup-object read failure | fixed: it fails open like other unreadable evidence | source |
| Normalizer exits 0 with no output | fixed: treated as unavailable | PD5 |
| Symlinked payload cwd | fixed: resolved physically | PD6 |
| Replacement refs during `ls-tree` | fixed: disabled | 8n |
| `write-tree` failures all reported as conflicts | fixed: runs on a private index copy; conflicts come from `ls-files -u`, other failures print git's error | 8m, 8k |
| Extglob alternatives with wildcards | fixed: any extglob group matches every write | PD7 |
| PB3b reused a capped session | fixed: fresh session | PB3b |
| No two-checkout boundary case | added | PB3D |
| 8l accepted any non-zero exit | requires the comparison diagnostic | 8l |
| State left by an older engine during an upgrade | not changed: no released engine wrote per-worktree state; a released engine's single baseline is judged as before | — |
| Dirty-only fallback per checkout when its baseline write failed | not changed: a checkout without a baseline was not touched by this session as far as the state shows, and judging its pre-existing dirt would block sessions that never edited it; the main session keeps the fallback when no baseline exists at all | — |

## Constraint honoured

`hooks/test_hook_field_reads.py` compares every engine state file with a fixed baseline. The new
`baseroot` file is written only for linked-worktree baselines, so that pin stays green; the
malformed-patch deny pinned by `hooks/test_skill_loading.py` is kept.

## GREEN

- `bash scripts/owner-dispatch/test.sh`: PASS=221 FAIL=0
- `bash skills/product-rd-workflow/scripts/test_check_agent_contract_coverage.sh`: 31 passed, 0 failed
- `bash scripts/control-plane/test.sh`: 49 passed, 0 failed
- `python3 scripts/test_install_gates_runtime.py`, `python3 hooks/test_hook_field_reads.py`,
  `python3 hooks/test_hook_remaining_field_reads.py`, `python3 hooks/test_skill_loading.py`,
  `python3 hooks/test_host_input.py`: rc=0

## Local lanes on the final candidate

Host load average stayed between 90 and 270 (other workloads) through these runs.

- `make test`: `test-repo-gates` passed (46 suites), `test-regressions-fast` passed (48 suites),
  `test-code-review-1` passed (12 suites).
- `test-code-review-2`: every suite passed except `skills/code-review/scripts/test_review_gate.sh`,
  whose wall-clock budget cases timed out at load 110 and 250. Run alone at load 93 it passed on
  the candidate (rc=0) and on a `main` worktree (rc=0) side by side.
- `test-code-review-abort-leak-1`: attempted: `make test-code-review-abort-leak-1` rc=124 on the
  candidate and rc=124 on a `main` worktree at load 190, both stopped by the probe's 420 s budget
  while setup was still rebuilding its scenario. This diff does not touch `skills/code-review/`;
  the CI abort-leak jobs are the signal for this lane.
- Heavy regression lane (`test_check_ccl_regressions.sh --heavy-only`): rc=0.
- Private R0 audit: `alias_audit_ok`, `r0_status=private-ok`.
- Environment notes: the default `python3` here lacks pytest, so the lanes ran with a venv that
  adds pytest to the default interpreter's packages; this worktree had been checked out under
  umask 077, so tracked file modes were reset to what git records before the runs.
