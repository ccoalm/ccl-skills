# Validation of batch 2

## Text

| Check | Result |
| --- | --- |
| Chinese left in the hooks | Only in patterns that recognize Chinese input and in comments that quote such input. Every hook line with a Chinese character is byte-identical to a line of the old file. The section labels keep their Chinese brackets, `【A】` to `【D】`, because the hand-back check looks for them |
| Chinese left in the Makefile, the installers, `stable-update.py` and `opencode.json` | None |
| Chinese left in the 24 translated pages | Values a script writes or matches (field names, status values, the `[回归]` mark, the source grades of figure rules), examples of Chinese labels, and links to three headings that are still Chinese |
| Headings, links, tables, lists, code blocks and inline code of the 24 pages | Same as before. The two pages about automated testing now also link to each other |
| `check-markdown-links.py` | rc 0. A second script found no broken section link in the changed pages |

`docs/defect-diagnosis-handbook.md` and the two closed records in `docs/` are not part of this batch. The plan says which batch takes them.

## Tests

The updated tests fail against the old hooks: `test_guard_edit_isolation.sh`, `test_guard_broad_local_test.sh` and `test_merge_guard_grant.py` each ended with rc 1 when the matching hook was put back to its version on `main`. `test_check_ccl_skill_catalog.sh` ended with rc 1 against the old catalog check.

| Command | Result |
| --- | --- |
| The 23 suites in `hooks/` | rc 0 each. The two suites that compare a hook with its earlier version ran with the baseline required |
| `test_install_opencode_skill_migration.sh`, `test_install_status.py`, `test_stable_update.py`, `test_check_markdown_links.py` | rc 0 each |
| `test_check_ccl_skill_catalog.sh`, `test_uiux_delivery_contract.sh` | rc 0 each |
| `npm --prefix packages/ccl-skills-npm test` | 565 passed, 0 failed, 3 skipped |
| `npm --prefix packages/ccl-skills-npm run test:pack` | rc 0 |

To see whether the tests notice a changed message, one phrase was altered in each of four hooks, in a throwaway copy. Altering the edit guard and the review reminder made a suite fail. Altering one phrase in a merge refusal and one in the cleanup reminder did not: those suites check the decision and the key instructions, not every phrase. The full text of both was reread by hand instead.

## Real use

- A Claude Code session with this version of the plugin tried to write a file in the main checkout of a repository with a `.worktree-only` marker. The write was refused and the agent received the English message, with the command to create a worktree.
- The installers and `make help` ran in a temporary home folder. Their output is in English.
- No session was started in Codex, OpenCode or Antigravity. The npm tests cover the hook output that OpenCode receives.

## Independent review

Gemini reviewed the change; the Codex attempt stopped with an error after 4 seconds. `user-text-review.json`, `user-text-challenge.json` and `user-text-delta-review.json` hold the full results.

| Pass | Commit | Finding | Result |
| --- | --- | --- | --- |
| Review | `111c2ac5` | None | Passed |
| Challenge | `111c2ac5` | The short hand-back reminder asked for "all the user must decide" where the old text asked for everything the user needs in order to decide | Fixed; `test_proposed_next.py` now checks for it |
| Challenge | `111c2ac5` | The section template no longer said that a progress item's title states the task and purpose | Fixed; the same test checks for it |
| Last review, of the fixes | `9ba09265` | None | Passed |

Both losses came from fitting the English text into the 700-character limit of the reminder. After the fix, every changed hook message was compared with its Chinese version once more, sentence by sentence. No other condition was missing.

After the fix, `test_proposed_next.py`, `test_hook_remaining_field_reads.py` and `opencode-hooks.test.mjs` ended with rc 0. The affected-test run, `make test-affected`, ended with rc 0 on `111c2ac5`.

## First CI run

On `8c28b9b3`, eight of nine CI jobs passed and `code-review-regressions-1` failed. `test_review_reliability.py` still looked for a Chinese word in the output of `hooks/remind-review-covers-head.sh`. The search for tests to update had covered `hooks/`, and the local test selection did not list this suite for that hook.

The test now looks for the English sentence: rc 1 before the change, rc 0 after. `scripts/select-affected-tests.py` now selects the suite when the hook changes, and `test_select_affected_tests.py` checks that: rc 1 before, rc 0 after. Every other suite that runs a hook passed in the same CI run.

Gemini reviewed this fix on `14838bc9` and found nothing; see `user-text-ci-fix-review.json`.
