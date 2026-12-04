# Scratch directory cleanup validation

The "Scratch directory cleanup" section of `../../plan.md`: the diff-first
runner's scratch directories under `$XDG_CACHE_HOME/ccl-code-review/` record
the process that owns them, and a run removes the ones whose owner is gone.

## Charter

| Field | Answer |
| --- | --- |
| Purpose | Stop runs that end by a signal the runner cannot catch (SIGKILL, a host crash, an outer timeout that kills the group) from leaving private Codex/Kimi homes, OpenCode roots, ACP copies and saved diffs in the user's cache for good. |
| Scope | `review_diff_clients.py` (`scratch_dir` and a new sweep), its test, `diff-first-runner.md` (Boundary), the scripts' `AGENTS.md` validation list, the Makefile shard, `select-affected-tests.py`, a source-register row. Out: the receipt, the verdict and the shared judging code (slice 6 of the plan), `review_diff.py`, packet wrappers. No watermark: not an iterative-program source. |
| Depth | Generator/tooling change: deterministic runner code with tests; reference text only describes the new behavior. |
| Result classification | Failure/correction: the plan records eight leftover directories and about 900 files on one host; reproduced on this host at `b9cef9f8` (ten `codex-home-*`/`diff-*` directories in `~/.cache/ccl-code-review/`, none belonging to a live run). |
| Matching analysis | Each scratch directory's only cleanup is a `finally` in the process that made it; an uncatchable signal skips it and nothing else ever looks at the directory. The prevention: the directory name records the owner, and the next run removes directories whose owner is gone. Age is not a signal, because one run's saved diff lives as long as all of its retries (up to `--total-timeout` plus setup). |
| Failure mode | Weak work would delete by age (a long run loses its diff mid-retry), delete a directory of a live concurrent run, follow a symlink out of the cache dir, delete on a host that cannot see the owner's process (a cache shared over a network home), or fail the review because cleanup failed. |
| Lifecycle impact | Implementation verification only (every diff-first review run). Product intent, design, launch, onboarding: unaffected. |
| Evidence plan | The plan section (a deferred registration, hypothesis-grade: reproduced above against the current code); `scratch_dir` and its six callers in `review_diff_clients.py`, `review_diff.py` and `review_diff_orca.py` at `b9cef9f8`; existing tests that look at the cache dir (`test_review_diff.sh` `codex-home-place`, `test_review_diff_acp.py` `acp-copy-*`). |
| Completion standard | RED on `b9cef9f8` and green after for: dead owner removed, a SIGKILLed run's directories removed by the next run; plus live owner kept, concurrent live runs kept, other-host / unowned / symlink entries kept; the in-suite mutant probe; code-review suites and `make test` pass; review, challenge and one delta pass through `review_diff.py` dispositioned. |

## Target-output map

| Owner | Status |
| --- | --- |
| `code-review` `review_diff_clients.py`, `references/diff-first-runner.md`, `scripts/AGENTS.md` | updated |
| `testing-strategy`, `product-rd-workflow`, `python-service-dev` | unchanged: no rule about layers, gates or Python practice moves |
| `code-review/SKILL.md` | unchanged: routing is the same |

## Boundary

| Field | Record |
| --- | --- |
| Baseline | `../../plan.md` §Scratch directory cleanup on `main` at `b9cef9f8` |
| Scope | as in the charter |
| Implementation owner | `python-service-dev`, loaded; `terminal-cli-dev` not triggered: no flag, output or exit change |
| Delegation | `local`: one function and its test |
| Risk tags | deletion of local files under the user's own cache; no money, permission, tenant or shared-gate surface (what counts as a review is unchanged), so `feature-risk-router` not-applicable |
| Visible UI | no: a runner library function |
| Test-case first | the register below, run RED before the change |
| Review | `review_diff.py` review, challenge on the fixed candidate, one delta pass |

Security questions (deletion): (1) caller-controllable inputs are entry names
in `<cache>/ccl-code-review/`, which any process of the same user can create,
and `XDG_CACHE_HOME`; (2) a forged name with a dead process id and this host's
tag gets that one entry of that directory removed, which the same user could
remove anyway; a symlink is never followed, so nothing outside it is reached;
(3) ownership comes from the kernel's process table, checked at sweep time,
and the name is written by `mkdtemp` in the owning process itself;
(4) negative cases: live owner, other host, legacy name without an owner,
symlink to an outside directory, regular file.

## Design

- `scratch_dir(prefix)` names the directory `<prefix><pid>.<tag>.<random>`:
  `pid` is `os.getpid()` and `tag` the first 12 hex digits of SHA-256 over the
  host name, the kernel boot id (`/proc/sys/kernel/random/boot_id`) and the
  inode of `/proc/self/ns/pid`. Two processes with the same tag share one
  kernel boot and one PID namespace, so `os.kill(pid, 0)` in one says whether
  the other's owner exists. Where the boot id or the namespace cannot be read
  or is empty, nothing is removed: the initial PID namespace has the same
  inode on every Linux host, so the boot id is what tells hosts apart. The owner is
  in the name, so there is no window where the directory exists without it (a
  marker file written after `mkdtemp` would have one). `prefix` must be one of
  the runner's own (`codex-home-`, `kimi-home-`, `opencode-`, `acp-copy-`,
  `diff-`, `orca-answer-`).
- Before its first directory, each process sweeps the parent once. It opens
  the parent once and lists and removes through that descriptor
  (`shutil.rmtree(name, dir_fd=...)`, which never follows a symlink), so a
  cache path that is repointed during the sweep cannot redirect a removal.
  An entry is removed only when all hold: its whole name matches
  `^(<one of the prefixes>)([1-9][0-9]{0,9})\.([0-9a-f]{12})\.[a-z0-9_]{8}$`;
  the tag equals the one the sweep read once at its start; it is a directory,
  not a symlink; and `os.kill(pid, 0)` raises `ProcessLookupError`. Any other
  answer (permission, overflow) means "maybe alive" and keeps it.
- The sweep never fails or stalls a review: every error in it (listing,
  a racing sweeper removing the entry first, an unremovable or very deep
  tree) is swallowed and left to the next run, except the runner's interrupt,
  which is raised, also from inside `rmtree` (its error handler re-raises only
  that). After 10 s it checks no further entry and starts no removal; the
  clock is read before each entry and again just before each removal. Before
  Python 3.11 (no `rmtree(dir_fd=)`) the sweep does nothing.
- Not removed, by design: names without an owner (directories from earlier
  runner versions, which may still be running from another installed copy),
  and directories from another boot, host or PID namespace (the owner's
  liveness cannot be seen from here). The reference says these can be removed
  by hand. Process-id reuse only delays removal; it never removes a live run's
  directory, since a live owner's id is never free.
- The sweep runs once per process, not per directory: a run makes several
  scratch directories, and its own are never candidates (it is alive).

## Plan review

`plan-review.json`: `review_diff.py --mode review` on `0e226dc4` against
`origin/main` (`b9cef9f8`), codex, 14 findings.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P1 containers sharing cache and host name in separate PID namespaces | fixed: the tag includes the PID-namespace inode; case 5 |
| 2 | P1 two hosts with one host name on a shared home; a renamed host strands its directories | fixed: the tag includes the boot id; a rename now only keeps the old directories (kept, never removed wrongly) |
| 3 | P2 the broad pattern could match a user's own directory | fixed: fixed prefix set and a whole-name match; case 6 |
| 4 | P2 a repointed cache link between listing and removal | fixed: list and remove through one parent descriptor |
| 5 | P2 a reviewer child that outlives a SIGKILLed runner still uses the scratch path | not adopted: nothing reads that reviewer's output once its runner is gone (the runner is the only reader of the answer, and the result is never written); removing its home makes it fail sooner, and the credential links inside are removed as links, never followed (case 9) |
| 6 | P2 a long backlog of removals eats the review's time budget | fixed: no new removal after 10 s; case 10 |
| 7 | P2 `RecursionError` from a very deep tree escapes `ignore_errors` | fixed: every error in the sweep is swallowed; case 11 |
| 8 | P3 PID reuse after a reboot keeps an orphan | partly: another boot now has another tag, so its directories are kept, never checked against an unrelated process; removing them needs a machine identity that cloned images and containers share, which could remove a live run's directory, so they are left for manual removal (documented) |
| 9 | P3 an implementation that also deletes by age passes | fixed: case 3 backdates the live directory |
| 10 | P3 case 4 needs ordering and reaping | fixed: case 4 waits for each run's directory before the next starts and reaps the killed run |
| 11 | P3 two sweepers racing on one orphan | fixed: case 11 removes the entry while the sweep is on it |
| 12 | P3 inject `PermissionError`, `OverflowError`; listing failure by mock, not mode bits | fixed: cases 7 and 12 |
| 13 | P3 a link inside a removed directory must not be followed | fixed: case 9 |
| 14 | P3 register the suite in `select-affected-tests.py` | fixed |

## Test-case register

New file `test_review_scratch_cleanup.py` (unit layer; real processes, a temp
`XDG_CACHE_HOME`; registered in `make test-code-review-1`, `select-affected-tests.py`
and the scripts' `AGENTS.md`).

| # | Scenario | Assertion | Expected on `b9cef9f8` |
| --- | --- | --- | --- |
| 1 | a new scratch directory | its name carries this pid and this process's tag | fail |
| 2 | entry whose owner exited | removed by the next process's first `scratch_dir` | fail |
| 3 | entry whose owner is alive (a sleeping child), backdated a day | kept | pass-existing |
| 4 | two concurrent runs (real processes), each holding its directories, then one SIGKILLed and reaped | while both live, the second's sweep keeps the first's; after the kill, a third run removes the killed run's and keeps the live one's | fail (kill leg) |
| 5 | dead owner, other tag | kept | pass-existing |
| 6 | legacy name with no owner, an unknown prefix in the owner shape, a regular file, a symlink with an owner-shaped name pointing to an outside directory | all kept, the outside directory's content intact | pass-existing |
| 7 | listing the parent fails | `scratch_dir` still returns a directory | pass-existing |
| 8 | mutant probe: liveness forced dead, liveness never gone, tag check dropped, sweep call dropped, time cap dropped, prefix set widened, whole-name match dropped, hidden namespace ignored, removal by path, an entry's error ends the sweep | each mutant of the source fails exactly its owning cases and no other | fail (no sweep to mutate) |
| 9 | dead owner's directory holding a link to an outside file | directory removed, outside file intact | fail |
| 10 | removals past the time cap | no new removal once the cap has passed | pass-existing (nothing removed yet); its sensitivity is the probe's time-cap mutant |
| 10b | an entry's lookup returns after the cap | that entry is not removed | pass-existing (no sweep) |
| 10c | the first liveness check runs past the cap | no second entry is checked | fail (no sweep) |
| 11 | the first entry the sweep checks vanishes, or the first removal raises `RecursionError` | `scratch_dir` still returns a directory, and the other orphan is still removed | fail (no sweep) |
| 12 | `os.kill` raises `PermissionError` or `OverflowError` | kept | pass-existing |
| 13 | the runner's interrupt is raised inside the real `rmtree`, from `os.unlink` and from its first `os.open` of the entry | it propagates, not swallowed with the sweep's other errors | fail |
| 14 | the PID namespace is unreadable, or the boot id is empty | kept | pass-existing (no sweep) |
| 14b | the namespace turns unreadable after the sweep's first identity read; an orphan carries the tag a namespace-less process would make | kept | pass-existing (no sweep) |
| 15 | the cache link is repointed between listing and removal | the entry under the old target is removed, the same name under the new one kept | fail (no sweep) |

Test-layer table: unit `add` (above); integration/contract `run` (existing
`test_review_diff.sh` and `test_review_diff_acp.py`, which make scratch
directories through the real runner); E2E/host smoke `not applicable`: the live
reviewer CLIs add nothing the fakes do not, the sweep runs before them;
manual: one look at this host's cache before and after a real run.

## RED and GREEN

`python3 skills/code-review/scripts/test_review_scratch_cleanup.py` with the
test file alone on `0e226dc4` (runner unchanged from `b9cef9f8`): 13 tests,
6 failures, all assertion failures, none an error: cases 1 (`diff-zs0wjujl`
carries no owner), 2, 4 (the killed run's `diff-*` still there), 9, 13
(`Interrupted not raised`) and the probe (the unmutated cases do not all
pass). The other seven pass, as the register expects.

After the change: 13 tests OK (about 9 s), including the probe: each of the
six mutants fails exactly its owning cases. Also green on the change:
`test_review_diff.sh`, `test_review_diff_acp.py`,
`test_review_client_compat.py`, `scripts/test_check_repo_hygiene.py`,
`check-repo-hygiene.py`.

## Self-review

- Every `scratch_dir` caller (`review_diff.py`, `review_diff_orca.py`, four in
  `review_diff_clients.py`) passes a prefix in `SCRATCH_PREFIXES`; an unknown
  one raises before anything is made.
- The sweep catches `Exception` per entry and around the listing, but
  re-raises `Interrupted`, the runner's signal exception, so cleanup never
  swallows a stop (case 13).
- A name whose pid overflows `pid_t` raises `OverflowError`, read as alive.
- Process ids are only compared on one tag, so a container sharing the cache
  and host name but not the PID namespace never reads another's ids as dead.
- Path length grows by at most 24 characters (pid and tag); the deepest paths
  are inside ACP copies, which were already bounded by the candidate's own.

## Implementation review

`review.json`: `review_diff.py --mode review` on `5b15da4c` against
`origin/main` (`b9cef9f8`), codex, 15 findings (2 P1, 4 P2, 9 P3).

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P1 with `/proc/self/ns/pid` hidden, two containers sharing cache and host name get one tag | fixed: no sweep unless the boot id and the namespace are both readable (`owner_checkable`); case 14 failed on `697a74b3` and passes |
| 2 | P1 the lane-isolation gate flags the suite's docstring | fixed: reproduced with `scripts/test_lane_isolation.py` (`shared-config-root` on the docstring), docstring reworded, gate passes |
| 3 | P2 one large `rmtree` can stall past the deadline | not adopted: the time cap bounds the number of removals; one entry is at most an ACP copy (bounded at 512 MiB by `COPY_LIMIT`) or a private home, seconds on a local disk against a default 2400 s budget; a fd-walking remover with its own deadline would add a second deletion routine to protect that margin |
| 4 | P2 Python 3.10 never sweeps and the suite fails there | partly: the sweep stays off before 3.11, which has no `rmtree(dir_fd=)`; a path-based removal would reopen finding 4 of the plan review; the suite skips the removal cases where the sweep is off |
| 5 | P2 `rmtree` crosses a mount inside an orphan | not adopted: the runner mounts nothing there; reviewer sandboxes mount in their own namespaces, invisible to the host; a mount inside the user's own cache needs the user to make it |
| 6 | P2 a crash and reboot strands directories | not adopted, as plan-review finding 8: another boot cannot be told from another host or cloned image sharing the home, and guessing wrong removes a live run's diff; documented for manual removal |
| 7 | P3 `$` also matches before a trailing newline | fixed: `fullmatch`; the newline name in case 6 failed on `697a74b3` and passes |
| 8 | P3 PID reuse within one boot keeps an orphan | not adopted: it delays removal for the reusing process's lifetime, never removes a live run's directory; telling instances apart needs a start time in every name for a leak-only case |
| 9 | P3 a very deep orphan is never removed | not adopted: the sweep survives it (case 11); depth comes from the candidate's own tracked paths |
| 10 | P3 longer names push near-`PATH_MAX` copy paths over | not adopted: the name grows by at most 24 characters (10-digit pid, 12-digit tag, two dots) against a 4096-byte limit |
| 11 | P3 removal by path would pass the suite | fixed: case 15 repoints the cache link between listing and removal; the "removal by path" mutant fails it |
| 12 | P3 the sweep must continue after a vanished entry | fixed: case 11 checks that a later orphan is still removed |
| 13 | P3 the live case leaves `change.diff` fresh | fixed: case 3 backdates the file too |
| 14 | P3 a space in the temp path splits the printed paths | fixed: one path per line |
| 15 | P3 no implementation review recorded | resolved by this result |

New mutants in the probe: whole-name match dropped, hidden namespace ignored,
removal by path; each fails exactly its owning case. Suite: 15 tests OK.

## Challenge

`challenge.json`: `review_diff.py --mode challenge` on `853a8b36` against
`origin/main` (`b9cef9f8`), codex, 5 findings (2 P2, 3 P3).

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P2 an empty boot id (bound to `/dev/null`) passes as readable, and the initial PID namespace has one inode on every host; identity was read twice | fixed: an empty part counts as missing, and the sweep reads identity once and compares that tag; the empty-boot-id leg of case 14 failed on `853a8b36` and passes |
| 2 | P2 a directory swapped for a FIFO after `lstat` hangs Python 3.11's `rmtree` | first fixed by requiring Python 3.12; withdrawn after delta findings 1 and 2 (see Delta review) |
| 3 | P3 a slow lookup can start one removal past the cap | fixed: the cap is checked just before each removal |
| 4 | P3 an interrupt inside the real `rmtree` is swallowed by `ignore_errors` | not reproduced: `rmtree` catches only `OSError` in 3.11.2, 3.12.13 and 3.14.5, and `Interrupted` is not one; case 13 now raises it from `os.unlink` inside the real `rmtree` and it propagates |
| 5 | P3 the vanished-entry case depends on scan order | fixed: whichever entry the sweep checks first vanishes, through `os.lstat`, so the other must still be removed; new mutant "an entry's error ends the sweep" fails it |

Suite after the fixes: 15 tests OK, ten mutants each failing exactly their
owning cases.

## Delta review

`delta.json`: `review_diff.py --mode review --base 853a8b36` on `4af6c462`,
codex, 8 findings (2 P2, 6 P3). This was the last external pass; each finding
is settled by a test that fails first or by source.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P2 the 3.12 gate admits 3.12.0 to 3.12.2, whose `rmtree` still opens blocking | resolved with 2: the version gate for the FIFO race is gone |
| 2 | P2 3.11.9 already opens with `O_NONBLOCK`, and the 3.12 gate dropped cleanup there | fixed: the gate is back to 3.11, the release that added `rmtree(dir_fd=)`. The FIFO race needs a process of the same user swapping a directory in that user's own cache between two system calls; the runner is a local development tool whose threat model covers what distorts a verdict, not a hostile local process, so the race is accepted rather than gated per release |
| 3 | P3 the cap was checked only before a removal, so a cache of live or failing entries kept being looked up | fixed: checked before each entry as well; case 10c failed on `4af6c462` and passes |
| 4 | P3 3.12.3 wraps `rmtree`'s first lookup and open in `except Exception`, so `ignore_errors` drops the interrupt | fixed: `rmtree` gets an error handler (`onexc`, or `onerror` before 3.12) that re-raises only `Interrupted`; the `os.open` leg of case 13 failed under CPython 3.12.3 on `4af6c462` and passes under 3.11.2, 3.12.3, 3.12.13 and 3.14.5 |
| 5 | P3 a check moved back to the loop top would pass the cap tests | fixed: case 10b advances the clock inside the entry's lookup; mutant "cap not checked before removal" fails it |
| 6 | P3 no test that identity is read once | fixed: case 14b; mutant "identity read twice" fails it |
| 7 | P3 the vanished-entry entries could collide on a reused pid | fixed: distinct suffixes |
| 8 | P3 the `RecursionError` leg never checked that the sweep continued | fixed: two orphans, the first removal raises, the other must be gone |

Suite: 18 tests OK on CPython 3.11.2, 3.12.3, 3.12.13 and 3.14.5; thirteen
mutants each fail exactly their owning cases (the probe's expected sets
include cases whose fixture rests on the mutated check, such as the cap case
under "sweep call dropped").

## Commits

The reviewed commits (`0e226dc4` plan, `5b15da4c` review, `853a8b36`
challenge, `4af6c462` delta) and the delta fixes are squashed into this
branch's two commits, the code with its source-register row and the evidence
under this directory, so the register row and the code land in one round.
