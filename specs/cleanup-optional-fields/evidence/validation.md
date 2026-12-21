# Validation

## Reproduction

The two cleanup logs record `kept <tree>: KeyError` 9 and 11 seconds after scheduling, with no `terminal exited` line. In both session transcripts, the final reply carrying the receipt is followed about 0.4 s later by a `Stop hook feedback:` user entry, and the `KeyError` is logged 1–2 s after that.

Orca's installed server code builds the terminal `agent read` result with `state` only when its transcript reader can confirm a completed turn whose last message is assistant text. Otherwise the key is absent. The same code shows that the other fields covered here are optional. The key that fired was not logged, so the `state` key is the strongest-supported cause, not an observed one.

On base 477613ad, the new fixture cases `unknown-state` and `sent-back` reproduce the production line exactly: `kept <tree>: KeyError`, right after the `agent read` call.

## Tests

`skills/worktree-isolation/scripts/test_orca_cleanup.py`, `Cleanup.test_optional_fields`, plus two `test_mutations` entries. A suite-wide assertion now fails any case whose log contains an exception name, except the one case that checks the named-error format.

- RED on base 477613ad: `unknown-state`, `no-message`, `sent-back`, `no-pty`, `no-address`, `close-shape`. All logged a bare `KeyError` or `TypeError`.
- RED on e8bf8b27, after the review: `null-state` passed an explicit null as done, `no-output-time` removed the tree, and `late-unknown` kept the tree on a brief unknown during the quiet recheck.
- RED on a2884e35, after the challenge: `changed-unknown` and `chat-unknown` removed the tree, and `stale-wait` gave a stale timeout reason.
- RED on bc125528, after the delta review: `changed-unknown`, with the newer output time limited to the unknown recheck, removed the tree.
- Mutation walk: with `history["state"] == "done"` or the known-field comparison replaced by `True`, the tree is removed.
- GREEN on 7125bc8a: `python3 -I skills/worktree-isolation/scripts/test_orca_cleanup.py` ran 15 tests, OK.

## Independent checks

Each pass ran `skills/code-review/scripts/review_diff.py` with `--snapshot`. Claude was excluded as the implementer's family, so Codex reviewed every pass.

- Review, `review1.json`, on e8bf8b27, base `origin/main`:
  - P1, an explicit `"state": null` passed as done: fixed. Only `"done"` passes, and a null or missing state waits.
  - P1, a missing `lastOutputAt` in both snapshots compared equal: fixed. It must be a number, or the tree is kept.
  - P2, an unknown state at the quiet recheck kept the tree: fixed. The worker waits.
- Challenge, `challenge1.json`, on a2884e35, base `origin/main`:
  - P1, the retry discarded the confirmed snapshot: fixed. The recheck must equal the confirmed snapshot.
  - P1, a wrong transcript without a state was waited on: fixed. Session and kind are checked first.
  - P3, a stale wait reason survived a working snapshot: fixed.
- Delta review, `delta1.json`, on bc125528, base a2884e35. This is the last external pass. Its findings were handled with tests or source evidence:
  - P1, fields still known on an unknown recheck were ignored: fixed. They must equal the confirmed snapshot. RED then GREEN with `changed-unknown`, which is also in the mutation walk.
  - P1, the retry took its snapshot before the tree scan: fixed by ordering. The scan now runs before each retry snapshot, as on the first recheck, so no scan sits between the last snapshot and the close. Source evidence only, because no fixture can pause the scan.
  - P2, the `changed-unknown` fixture changed the output time too late: fixed as described in the first bullet.

## Local lanes

All runs used umask 022, with `~/.cache/ccl-test-venv/bin` first on `PATH`. Tracked files were reset to their Git modes first, because the worktree was checked out under umask 0077.

- `make -k test` on 7125bc8a: rc=0. `test_worktree_self_cleanup.sh` and `test_orca_cleanup.py` both report status=0. The only `FAILED` and `spec_reference_check_failed` lines come from fixtures whose suites expect them (status=0).
- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` with the private alias audit: `alias_audit_ok`, `ccl_skill_check_clean_ok`, `r0_status=private-ok`.
- `python3 scripts/test_check_skill_count.py` and `python3 scripts/check-skill-count.py .`: OK, 33 skills.
- `CCL_SKILL_BASE_REF=origin/main python3 scripts/check-release-version.py .`: `release_version_ok: 0.26.0 at or above released 0.25.0`.
- `python3 scripts/check-spec-references.py .`: `spec_reference_check_ok`.
- `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main`: ok on the code commits.
- `git diff --check origin/main...HEAD`: clean.
