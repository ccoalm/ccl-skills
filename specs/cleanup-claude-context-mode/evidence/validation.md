# Validation

## Reproduction

In a live Orca Claude Code session on base d2c522df, the session's context-mode processes were:

- `node <plugins>/cache/context-mode/context-mode/1.0.169/start.mjs`, with a socket on stdin and the cwd set to that version directory;
- a `bun` child running the same script, with the same stdin type and cwd.

Calling `tool_transport()` from `orca_cleanup.py` on the node (parent `claude`) and on the bun (parent node) returned `False False`. With the candidate, the same calls return `True True`.

## Tests

`skills/worktree-isolation/scripts/test_orca_cleanup.py`, class `Transport`. The cases run real processes, which are renamed copies of bash, so `/proc` reports their exe as `node`, `bun` or `deno`.

- RED on base: the allowed node and bun pair, `own_processes()` accepting the pair, and the named refusals. The near-miss refusals passed on base, because base refuses every such shape.
- RED on the first fix commit, for two review findings:
  - `..` used as the version directory was allowed;
  - a stdin-closed occupant raised `FileNotFoundError` instead of being named.
- RED on the second fix commit, for the delta finding: a password containing `@` left a tail visible after redaction.
- Mutation walk inside the suite: each predicate of the new rule is replaced with `True`, and the near miss that differs from the allowed shape only in that input is then allowed. The predicates are exe, argv count, layout, name, cwd, absolute path, `..` and inside-the-tree.
- GREEN: `python3 skills/worktree-isolation/scripts/test_orca_cleanup.py` ran 14 tests, OK, with the existing Orca cleanup probes included. The `Transport` class is also OK under Python 3.14.
- `bash skills/worktree-isolation/scripts/test_worktree_self_cleanup.sh`: 48 passed, 0 failed.

## Independent checks

Each pass used `skills/code-review/scripts/review_diff.py` with `--snapshot`. Claude was skipped as the implementer's family, so Codex reviewed every pass. Each result file under this directory records the commit it reviewed.

- Review, `review1.json`, on fb0bdd06:
  - P1, `..` as the version: fixed.
  - P2, a closed stdin made the refusal generic: fixed.
  - P3, the release notes named the wrong refusal destinations: fixed.
  - P1, require a node and bun parent-child pair: declined. A process running the plugin's own `start.mjs` from the plugin directory, as a child of the session, is the plugin. Requiring a bun child would refuse hosts where context-mode runs under node alone.
- Challenge, `challenge1.json`, on 8977fd14:
  - P1, a copy of the plugin layout inside the tree being removed was allowed: fixed. The tree is now passed to the rule.
  - P2, credentials in argv[1]: URI userinfo is now redacted.
  - P1, the parent-child pair again: declined, for the same reason as in the review.
  - P2, a transient `/proc` failure is retried in the next loop: declined. A retried process is allowed only when a real read then matches an allow rule. A process that stays unreadable stays refused, and is now named.
- Delta review, `delta1.json`, on 8cca75f1:
  - P2, a password containing `@`: fixed. The match now runs to the last `@` before the host. A RED-then-GREEN assertion covers it.
  - P3, the plugin directory equal to the tree root: a near-miss case was added.

## Local lanes

All runs used umask 022 with the repository test virtualenv first on `PATH`.

- `make -k test`: rc=0. The only `FAILED` line comes from a deliberately failing test that a fixture generates, and its suite expects that failure.
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`: `regression_heavy_lane_ok: 9 suites`.
- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` with the private alias audit: `alias_audit_ok`, `ccl_skill_check_clean_ok`. The first run flagged two new test names, which were then renamed.
- `python3 scripts/test_check_skill_count.py` and `python3 scripts/check-skill-count.py .`: OK, 33 skills.
- `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --repo-root . --base <merge base with origin/main>`: `review_evidence_present_ok`.
- `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main`, also run with `--pr-text-file` on the proposed PR text: ok.
- `CCL_SKILL_BASE_REF=origin/main python3 scripts/check-release-version.py .`: `release_version_ok: 0.25.0 at or above released 0.24.1`.
- `git diff --check origin/main...HEAD`: clean.

An earlier `make -k test` run in this worktree failed `eval.test_skill_effectiveness_bridge` with `420 != 384`. The checked-out files were mode 600, because the worktree had been created under umask 0077. The same test passes in the main checkout, where the file is mode 644. After resetting the tracked files to their Git modes, the lane above passed.
