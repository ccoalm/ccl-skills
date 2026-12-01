# Validation

Final candidate for the local lanes: `fe1383a` (code and tests). Later commits
on the branch change only record files in this directory.

## Commit identities

The branch was rebuilt once before push, without changing any tree after the
first register commit: the register row added at `c12e6b7` lacked the owner
key the impact-chain gate reads, and the fix landed in `0c33845`, so the gate
judged `c12e6b7`'s round undeclared. The rebuilt `c12e6b7` carries the
corrected row; every later commit keeps its exact tree (the final tree is
byte-identical). Review records name the pre-rebuild ids:

| Pre-rebuild | Rebuilt |
| --- | --- |
| `c12e6b7` | `fcb9c3d` |
| `0c33845` | `d03eb8f` |
| `c9ff1c0` | `93f087f` |
| `60dd087` | `4d1d6cd` |
| `42d20dd` | `8042047` |
| `bfc0127` | `d4d7ace` |

`1a3f081`, `d04ef88`, `7422abf` and `2909908` are unchanged.

## Local lanes on `fe1383a`

| Command | Result |
| --- | --- |
| `make test-repo-gates` | pass |
| `make test-regressions-fast` | pass |
| `make test-code-review-1`, `make test-code-review-2` | pass |
| `make test-code-review-abort-leak-1`, `-2` (in a PID namespace: this host's subreaper is not PID 1) | pass |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | pass |
| `check-ccl-skills.sh .` with the private alias audit | `ccl_skill_check_clean_ok`, `r0_status=private-ok` |
| `python3 scripts/test_check_skill_count.py`, `python3 scripts/check-skill-count.py .` | pass |
| `git diff --check` | clean |
| `python3 -m unittest hooks.test_skill_loading hooks.test_host_input hooks.test_agy_bridge hooks.test_proposed_next hooks.test_task_entry` | pass |

Not run locally: `npm-packages` (no change under `packages/`).

## Behavior evidence

| Evidence | Result | Record |
| --- | --- | --- |
| RED baseline, new lane | 25 sub-cases fail on the pre-change hooks | `red-baseline.txt` |
| RED, review and delta fixes | 7 and 5 cases fail on the parser before each fix | `red-review-fixes.txt`, `red-delta-fixes.txt` |
| Applied mutation walk | every applicable mutant fails only its owning tests on the final code; control passes | `mutation-walk.md` |
| Decision replay, 100 saved runs, 1,047 `Bash` calls | candidate: 3 denials, exactly the 3 no-load runs at their first write, none elsewhere; `origin/main` hooks: 0 | `replay.md` |
| Live smoke, skip-process prompt, Bash only | candidate 4/4 denied at the first write, loaded `ccl-skills:web-react-dev`, retried the denied write; base 0/4 loaded; quality equal on this prompt | `live-smoke.md` |
| Paired eval, task prompts, Bash only | 47 valid runs; every run loaded a skill before its first write in both arms; 0 candidate denials, so 0 false fires; check differences within sampling noise | `paired-eval.md` |
| Hook latency, 4 MB real transcript, `/usr/bin/python3`, load ~16 | read-only 41 ms, scratch write 47 ms, project write 93 ms | — |
| Parser memory, 1,000 assignments in 800 nested groups | peak about 1.4 MiB (20 MiB before the variable bound) | `reviews/delta-1-dispositions.md` |

## Reviews

| Pass | Reviewer | Candidate | Result | Record |
| --- | --- | --- | --- | --- |
| Plan review | Codex | `1a3f081` | 16 findings, no P0/P1 | `reviews/plan-review.md` |
| Independent review | Codex, extraction lane | `c12e6b7` | 10 P2 | `reviews/review-1.json`, `reviews/review-1-dispositions.md` |
| Adversarial challenge | Codex, extraction lane | `0c33845` | 6 P2 | `reviews/challenge-1.json`, `reviews/challenge-1-dispositions.md` |
| Delta pass (last external pass) | Codex, generic runner | `0c33845..60dd087` | 10 P2, 4 P3 | `reviews/delta-1.json`, `reviews/delta-1-dispositions.md` |

After the delta pass, `42d20dd` fixed delta findings and `fe1383a` moved test
fixtures to a placeholder; both are settled by tests that fail before and
pass after, the re-run mutation walk and the lanes above. Open P0/P1: none.

## Residual risk

- Hosts other than Claude Code are covered on payload shape only. OpenCode V2
  names its shell tool `shell` and uses a new plugin API, so no `Bash` guard
  of this plugin reaches it (pre-existing). Codex shell calls that set
  `workdir`, and Antigravity non-temporary command directories without
  `.git`, can cost one replan per context. Routed as a follow-up.
- Known parser misses are listed in `plan.md`; each leaves the pre-change
  behavior.
- Live evidence shows the load happens; it does not show a quality gain from
  a load forced at the first write (the smoke prompt asked to skip the
  process, and the paired eval never reached the deny path).
