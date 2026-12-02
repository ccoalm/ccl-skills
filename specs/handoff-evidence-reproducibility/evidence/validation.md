# Handoff Evidence Reproducibility — Validation

Branch `ccoalm/handoff-evidence-reproducibility` on `origin/main` `0c6fe41`. Section 6 names the commit each pass and lane ran on.

## 1. RED baseline on recorded handoffs

Each probe runs the final gate in a fresh clone checked out at a historical commit: `python3 skills/skill-extraction-workflow/scripts/check_evidence_claims.py --repo . --base <base>`.

| Probe | Result |
| --- | --- |
| WP-3 handoff `14335366` against `16bcb6d7` | `rc=1`, 5 findings: line 54 cites `SAFE_GIT_ENV` (absent) and `Open3.capture2` (absent; the tree has only `Open3.capture2e`, in an unrelated script), line 69 repeats `SAFE_GIT_ENV` (absent), line 97 runs `scripts/test_hook_field_reads.py` (absent; the suite is under `hooks/`), and line 103 records three closeout steps as impossible in the sandbox with no attempt |
| Batch-2b handoff `ccf74f7` against `58cd178` | `rc=1`, 1 finding: line 78 records `bash scripts/test_public_sanitization_leak_cases.sh` (absent; `git log --all -S` finds no commit with it) as passed |
| WP-3 closeout `09c8055` against `16bcb6d7` | `rc=1`, 3 findings: line 48 quotes the two absent identifiers without the `(absent)` marker this round adds, and line 99 keeps the handoff's wrong suite path |

The two handoffs came from two different delegated executors, so the class is not a one-off. The closeout's line-99 path is a residual defect on `main`; this round does not rewrite past records.

## 2. Corpus premise check

Every line of the 175 existing evidence Markdown files (14,337 lines), treated as added and resolved against `HEAD` through `check_file` from a scratch harness that imports the gate (not committed): 28 findings. Each identifier finding was then checked against the revision that introduced its line (`git blame` for the commit, `git grep -w` for every segment in that commit's tree, excluding specs-tree Markdown and review receipts).

| Class | Count | Reading |
| --- | --- | --- |
| Identifier present at its line's introducing revision | 21 | Removed by later rounds; a diff-scoped run at the time would not have fired |
| Identifier absent at its line's introducing revision | 3 | The closeout's two quoted names (need `(absent)`) and one third-party host variable (needs `(external)`) |
| Script absent at both revisions | 2 | The Batch-2b script and the closeout's wrong suite path |
| Unavailability claim with no attempt | 2 | Environment claims in two older rounds |

Predicate changes driven by this measurement: phrases inside a conditional or relative clause stopped firing (16 hits down to 2), bare paths count as scripts only under an existing top-level directory, and globs, elisions, placeholders and bare scratch names (five older records run inline-shown scratch scripts as `bash probe.sh`) are not scripts.

## 3. Regression suite and mutation walk

- `bash skills/skill-extraction-workflow/scripts/test_check_evidence_claims.sh` -> `rc=0`, `test_check_evidence_claims_ok (71 cases)`. The last case runs the shipped `check-ccl-skills.sh` on a clone of this repository with the default (upstream) base and asserts `rc=1`, `evidence_claims_blocking_failed` and the finding.
- `python3 specs/handoff-evidence-reproducibility/evidence/mutation_walk.py` -> `rc=0`, `mutation_walk: 49/49 killed by their owning case` (the control child's own run is `rc=0`). Each mutant removes one guard from a temporary copy of the gate; a kill counts only when the first failing case is the guard's owner. Survivors in earlier walks were fixed before this run: a case whose code span never held a matching phrase, a redundant early return (the mutant now targets the real table-row guard), a case-order mask, and an untracked-file case that never exercised the quoted-path branch. In the last walk `core.quotePath=false` survived its mutant because decoding Git's quoted paths already covers non-ASCII names; the redundant setting was removed rather than kept without a killing case.

## 4. Review dispositions

Self-review before the external pass found five bypasses: a first-table-cell label exemption, review receipts vouching for names they quote, prefix-based diff parsing (an added line starting with `++` read as a header), quoted non-ASCII paths (now decoded), and unreadable changed evidence skipped silently. All were fixed with a case and a mutant each.

External review of `0ed51c4` (Codex through `extraction_review_gate.sh --mode review`, receipt `reviews/review.json`): 7 × P1, 9 × P2.

| Finding | Disposition | Evidence |
| --- | --- | --- |
| P1: fixture commands inherit Git routing and could act on the caller's repository | Fixed: the suite unsets routing and config variables first; the decoy runs only in the gate's process | suite header |
| P1: checks the working tree, not the staged or pushed snapshot | Not changed: CI `repository-gates` runs `make test-repo-gates` on the checked-out commit, so the pushed snapshot is what CI checks; locally the gate matches the other working-tree gates (`source-register-pending-status.rb`) | `.github/workflows/ci.yml` job `repository-gates` |
| P1: counts and SHAs are not checked | Declined after measurement: 94 of 358 backticked commit ids in existing records name pre-squash commits; counts have no generic artifact binding; digest reproduction would execute record text in CI. Stated as residual risk in `plan.md` and the gate docstring | `plan.md` Design |
| P1: a `-diff` attribute hides added lines | Fixed: `--text --no-textconv` | case + `M28` |
| P1: a symlinked tracked directory lets outside files vouch; check-then-read race | Fixed: reads walk every component with `lstat`, open with `O_NOFOLLOW`, check the descriptor and read at most the bound plus one byte | case + `M34` |
| P1: per-line backtick heuristic mishandles multi-line spans and fenced blocks | Fixed: paragraph-level span matching, fenced blocks skipped. The comma-as-clause-break point is kept: it errs toward firing, and the author can rephrase | cases + `M08`, `M09`, `M11` |
| P1: quoted script paths, `./`-prefixed scripts and misspelled first directories escape | Fixed: `shlex` tokenizing; interpreter or `./` invocations checked regardless of top-level directory | cases + `M21`–`M23` |
| P2: `rc=1x` accepted, `rc=` inside code accepted, fields on separate lines rejected | Fixed: numeric `rc` outside code, anywhere in the block after the command span | cases + `M04`–`M06` |
| P2: line-wide "uncommitted" exempts every script on the line | Fixed: exemption is a marker on the span only | case + `M17` |
| P2: flags of a base-only script searched only in current files | Fixed: both revisions of the script and its siblings | case + `M19` |
| P2: a rename inside evidence re-checks old lines | Fixed: `--find-renames`; a file moved in from outside evidence scope is still checked whole | cases + `M30`, `M31` |
| P2: the non-execution test ignores the gate's result | Fixed: asserts `rc=0` and the terminal line before checking the sentinel | suite |
| P2: negative test literals vouch for the bad names | Fixed: the suite assembles rejected names at runtime and contains none whole (checked with `grep -c`); the closeout probe in section 1 now reports both quoted names | section 1 |
| P2: "resolved when written" was asserted from `git log --all -S` | Fixed: verified per line against its introducing revision | section 2 |
| P2: validation sections were placeholders | Fixed in this revision | sections 5–6 |
| P2: root `AGENTS.md` clause contradicts the markers | Fixed: the clause names the three markers and points to the reference | `AGENTS.md` |

External challenge of `04820bc` (Codex through `extraction_review_gate.sh --mode challenge`, receipt `reviews/challenge.json`): 13 × P1, 3 × P2. Same-class findings in a second round triggered the design checkpoint: decision **keep, narrowed** — the gate targets records written from a plan or from memory by a cooperating executor (both observed handoffs), not deliberate forgery (`plan.md` Design, trust model).

| Finding | Disposition | Evidence |
| --- | --- | --- |
| P1: `diff.noprefix` drops every hunk; a quoted rename into evidence disappears | Fixed: prefixes pinned; a quoted evidence rename target is an error | case + `M37` |
| P1: Python line splitting disagrees with Git on U+2028 | Fixed: LF-only split | case + `M38` |
| P1: configured clean or process filters run during the diff | Not changed: every working-tree gate in `check-ccl-skills.sh` runs `git diff` under the user's configuration; a filter that hides text is the crafted-input case outside the trust model, and CI has no such configuration | `plan.md` trust model |
| P1: a bare `unavailable` status cell passes | Fixed: a table cell starting with a status word is a claim; 3 such cells exist in older records, two genuine | case + `M39` |
| P1: adjacent list items share one attempt | Fixed: each list item is its own block. Tables without a leading pipe are not recognized; no existing record uses them | case + `M40` |
| P2: "confirmed that … was unavailable" passes; commas break relative-clause scope | Not changed: the clause heuristic is a measured precision trade-off (16 hits down to 2 on the corpus); both misses need specific phrasing | `plan.md` Design |
| P1: a record beside a script vouches for its own flag | Fixed: flag lookup ignores specs-tree records | case + `M41` |
| P1: a qualified name resolves when its parts exist on unrelated owners | Not changed: stated in the gate docstring; an exact-match rule would reject unittest ids and attribute chains that honest records cite. The observed shape (a member name absent everywhere) is caught | docstring |
| P1: `env python3` and versioned interpreters escape | Fixed | cases + `M42`, `M43` |
| P1: a dangling tracked symlink counts as a script | Fixed: candidates must be regular files at either revision | case + `M44` |
| P1: an ancestor swapped for a symlink between check and open | Not changed: needs a concurrent writer in the checkout during the run (same residual as the review-evidence gate) | `plan.md` trust model |
| P1: span-to-line mapping is quadratic | Fixed: forward cursor and `bisect`; markers matched by position | case (40,000-line paragraph under `timeout 60`) + `M45` |
| P2: the base-blob batch is buffered whole | Not changed: bounded by the repository's non-spec tree (the `origin/main` tree is 38.7 MB in total) and only built when a candidate token exists | `git ls-tree -r -l origin/main` |
| P1: the suite bypasses the shipped wrapper and default base | Fixed: end-to-end wiring case through `check-ccl-skills.sh` with an upstream base | suite, last case |
| P2: validation placeholders and missing candidate-bound results | Fixed in section 6 | section 6 |

Delta review of `e5ee048` against `1ace781` (Codex, `extraction_review_gate.sh --mode review --base 1ace781`, packet SHA-256 `13db5151f9f9…`; the last external pass). The delta receipt is not committed: it quotes a fixture path in backticks that `check-spec-references.py` reads as a dead citation, receipts are never edited, and that checker waives only reviewed ledger lines. Its findings are reproduced in full below: 3 × P1, 6 × P2. Each fix below was written test-first: the case failed on the pre-fix gate (`EVIDENCE_CLAIMS_ONLY=<case> EVIDENCE_CLAIMS_GATE=<pre-fix copy>`) and passes now.

| Finding | Disposition | Evidence |
| --- | --- | --- |
| P1: `env -u NAME` stops the parser at the operand | Fixed: `-u`, `--unset`, `-C`, `--chdir` consume their operand | case RED then GREEN + `M46` |
| P1: counts and commit ids requested by the requester are not checked | Not changed: the request left the trade-off to this round ("候选方向（自己判断取舍）"); commit ids measured at 94 of 358 unresolvable in honest records, counts have no generic binding, digests need execution. Surfaced to the requester in the closeout | section 4 challenge table |
| P1: the packet lacks the Make, pre-push and CI callers | Source evidence: `Makefile` target `test-repo-gates` runs `check-ccl-skills.sh .` first; `.github/workflows/ci.yml` job `repository-gates` runs `make test-repo-gates`; `.githooks/pre-push` sets `gate` to `check-ccl-skills.sh`. The end-to-end case drives that script with the default base; the decoy case covers routing variables; an unresolvable base fails the same run through `impact_chain_merge_base_missing`, pinned by `test_check_ccl_register_pending_exclusion.sh` | section 5 |
| P2: a leading status word used descriptively blocks | Fixed: a status cell is the word alone or followed by a reason delimiter; a delimiter case guards against over-fitting | cases + `M47` |
| P2: a quoted rename target crashes the gate | Fixed: Git's C-quoted paths are decoded. Root cause found while fixing: git ends a `+++` header with a TAB when the path holds a space, so plain paths with spaces were skipped too | cases (quoted rename, quoted move, path with a space) RED then GREEN + `M48`, `M49` |
| P2: whole-file counts include a phantom final line | Fixed: one LF splitter for scanning and counting | case RED then GREEN + `M50` |
| P2: the 40,000-line case asserts only exit 0 | Fixed: an unresolved name at the end must be reported at its exact line within the bound | case |
| P2: section 6 is a placeholder | Fixed below | section 6 |
| P2: result rows lack the top-level exit status | Fixed: rows in section 3 record the command's `rc` | section 3 |

## 5. Entry points

The gate runs inside `check-ccl-skills.sh`, which every host reaches through `make test-repo-gates` (`Makefile`, first command of the target), the opt-in `.githooks/pre-push` hook, and CI `repository-gates`. No host-specific hook is involved; the observed executor host loaded no ccl-skills hook.

## 6. Passes and lanes

Commit ids below are local checkpoints that were squashed before push (the impact-chain gate splits a round at each commit that touches the source register); the tree each pass covered is given so it can be matched.

| Pass | Commit (tree) | Packet SHA-256 | Result |
| --- | --- | --- | --- |
| review | `0ed51c4` | `1587753cb89e…` | 7 × P1, 9 × P2 (`reviews/review.json`) |
| challenge | `04820bc` (tree `4fff9e34117d…`) | `00cc6123c2b8…` | 13 × P1, 3 × P2 (`reviews/challenge.json`) |
| delta review | `e5ee048` against `1ace781` | `13db5151f9f9…` | 3 × P1, 6 × P2 (section 4) |

Lanes on `66e23ce` (the final code; every later change is to evidence records and the regenerated ledger), run with the test virtualenv first on `PATH`, `umask 022` and `CCL_BROAD_TEST_REASON=repo-required`:

| Command | Result |
| --- | --- |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | `rc=0` |
| `make test-code-review-1`, `make test-code-review-2` | `rc=0`, `rc=0` |
| `make test-code-review-abort-leak-1`, `-2` under `unshare --user --map-current-user --pid --fork --mount-proc` | `rc=0`, `rc=0` |
| `make test-regressions-fast` | `rc=2`: `test_obligation_ledger_repo_audit.sh` reported `STALE_LEDGER` for `specs/065-uiux-evidence-delivery/obligation-preservation.md` (this round moved lines in `validation-and-landing.md`); regenerated with the command the audit printed, then `test_obligation_ledger_repo_audit_ok` |
| `make test-repo-gates` | `rc=2`: `check-spec-references.py` refused the delta receipt's quoted fixture path; the receipt was removed from the commit |

The two failing lanes were rerun on the final commit; results are in the pull request description.
