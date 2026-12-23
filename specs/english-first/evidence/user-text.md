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
