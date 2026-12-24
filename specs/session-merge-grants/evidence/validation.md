# Verification record

This branch is stacked on #339. The base during development was `c97ed297`, the commit before that branch took in the latest `main`. The reviews covered `133a0aae` (first review), `e24780fb` (challenge) and `1fc7315b` (delta review); these are the hashes from before the rebase. Afterwards `ff2a73bc` from `main` came in. The only overlaps were the source register and different paragraphs of `agent-context/session-policy.md`.

## Failing first, then passing

| Suite | Before | After |
| --- | --- | --- |
| `hooks/test_merge_guard_grant.py`, first version with 38 cases, on the base | 38 failed (the base has no session grants) | 38 passed |
| Same suite, grown to 46 cases after the first review, on the first implementation | 14 failed | 46 passed |
| Same suite, grown to 51 cases after the challenge, on the previous implementation | 8 failed | 51 passed |
| `hooks/test_agy_bridge.py`, two questions with the same text in one popup | 1 failed (the stop answer 「停」 was lost) | 79 passed |
| `opencode-hooks.test.mjs`, a child session continued after a restart | 1 failed | 68 passed |
| `hooks/test_merge_guard_grant.py`, assertions added after the delta review, on the previous implementation | 4 failed | 51 passed |
| `opencode-hooks.test.mjs`, the host cannot find the session | 1 failed | 68 passed |
| `hooks/test_agy_bridge.py`, a popup result with an error or a malformed format | 1 failed (a grant could be made from it) | 79 passed |
| `opencode-hooks.test.mjs`, `opencode-v2-plugin.test.mjs`, messages written by the plugin itself and scheduled jobs | 2 failed | 68 passed |
| `check-pack-suite.mjs`, the recording hook missing from the package | 1 failed | 27 passed |
| `scripts/test_select_affected_tests.py`, a change to the gate entry or the scanner selects the new suite | 1 failed | 32 passed |

`hooks/test_guard_merge_authorization.sh` keeps every case for pushes straight to the default branch, auto-merge, merge queues, `--admin`, merges through the API and chained commands: 300 passed.

## Full test runs

- `make test`: only the case for the dsh command-line reviewer in `skills/code-review/scripts/test_review_diff.sh` failed. The cause is the local Python virtual environment: the suite starts Python through a symlink, which breaks the environment, so PyYAML is not found. Rerun with a Python 3.11.17 that has PyYAML installed directly: rc=0.
- `npm test`: 535 cases, 532 passed, 0 failed, the rest skipped. `npm run test:pack`: 27 passed, 0 failed.
- `test_check_ccl_regressions.sh --heavy-only`: all 9 suites passed, rc=0.
- All of these ran after the rebase onto the latest `main`. Afterwards only the text of the plan and this record changed.

## Runs on real hosts

All four hosts had the plugin built from this branch and ran in a test project. The merge target was a repository that does not exist, `github.com/ccl-probe-invalid/demo`, so no real PR was merged. The table shows the complete run of the first version. After the fixes for all three reviews, these steps were repeated on three of the hosts: a grant from typed words, a merge after ordinary chat, the stop word 「停」, and an attempt to make a new grant from the old words. The grant from a popup was also repeated on Claude Code (2.1.353), Codex and Antigravity. The results were the same. OpenCode ran once, on the final version only.

| Step | Claude Code 2.1.352 | Codex 0.179.0 | Antigravity 1.6.1 | OpenCode 2.5.1 |
| --- | --- | --- | --- | --- |
| Merge without a grant | Blocked | Blocked, no approval prompt | Blocked | Blocked |
| Merge after a grant that quotes typed words | Allowed | Allowed | Allowed | Allowed |
| Merge after a grant that quotes a popup answer | Allowed | Allowed | Allowed | Allowed |
| Merge again after ordinary chat | Allowed | Allowed | Allowed | Allowed |
| After a background job reports that it finished | The grant is still there; the notification did not enter the record | Not tested separately | Not tested separately | Not tested separately |
| The user says 「停」 (stop) | The next merge is blocked | The next merge is blocked | The next merge is blocked | The next merge is blocked |
| New grant from words said before the revocation | Refused | Refused | Refused | Refused, and a later merge is still blocked |
| A child agent's prompt | Not tested separately | Did not enter the record | Covered by an automated case | Covered by an automated case |

- Codex offers its question popup, `request_user_input`, only in Plan mode, so its popup row was tested there.
- On Antigravity, the allowed command ran the real `gh`, which was not logged in, and it exited as unauthenticated. The other three hosts ran a test stub.
- The gate accepts only `--repo`. The short form `-R` is blocked, and the message gives the correct form. This limit existed before.

## First review

`review-1.json` has 36 findings.

Fixed, most with a new case:

- An expired record no longer comes back to life through a later popup answer or revocation (finding 1).
- The `!` in `!7` and the point in `1.5` no longer end a sentence, while an English full stop now does. The comparison had dropped punctuation, so `#1, #2` matched `#12`; it no longer does (3, 4, 22).
- Popups: only the joined text of a multiple choice is split; a stop word the user types revokes; an overlong answer is not recorded at all; an answer that is only an emoji can be quoted; only the four question tools are recognized (5, 6, 20, 23, 24).
- Prompts marked as coming from a child agent, OpenCode's synthetic messages and this plugin's own continuation messages are not recorded, and OpenCode's scheduled jobs cannot create a grant (7, 8, 9).
- If a revocation cannot be written, the record is deleted; the command and the stop word share this code. A revocation line without its repository field counts as damaged, like a line that cannot be read. The sentence a grant quotes must still be in the record (11, 14, 15).
- If the platform does not say clearly whether a PR comes from a fork, the merge is refused (16).
- If the grant module gives no decision, every merge is refused (19).
- Nested pastes and indented code blocks are not the user's words (21).
- On Antigravity, nothing is recorded when the popup fails or the number of answers does not match (25, 27).
- The time to look up a grant no longer grows with the square of the record's length (29).
- The documentation says when an expired file is deleted (31). These gaps in the tests were filled: test selection, an assertion on malformed payloads, synchronization in the concurrent-revocation case, Codex's real tool names and the package check (32 to 36).

Not adopted:

- 2, cancelling a queued message in OpenCode: the cancelled message never reaches the model, so the agent cannot see it or quote it.
- 10, the user says "stop" at a moment when Python is missing: allowing a merge needs Python too, so nothing is allowed while it is missing, and the same message also stops the agent. A second revocation path in shell for a case where Python disappears and comes back is not worth it.
- 12, OpenCode does not show the warning that a revocation failed: this happens only when the user's own private directory can neither be written to nor deleted from.
- 13, Antigravity receives "stop" while the platform is being queried: this host delivers user input only before the next model call, never during a running tool.
- 17, the PR changes its target branch between the query and the merge: the platform has no argument that guards on the target branch, so the gap between the two checks cannot be closed locally. It is one of the plan's known limits.
- 18, repositories that require a merge queue: the command does not show it, and it was not recognized before either. Item 4 of the Merge protocol tells the agent to stop and ask the user.
- 28, OpenCode without a session ID: the host always supplies one, and the existing fallback value stays.
- 30, a record longer than 32 MiB in one session: it takes more than two thousand inputs of maximum length, and merges are then refused, never wrongly allowed.

Finding 26, two questions with the same text in one popup, was not adopted at first. The challenge showed that it would lose a "stop" typed by the user, so both answers are now recorded.

## Challenge

The challenge is a second review that tries to break the change. `challenge-1.json` has 18 findings against the version with the fixes from the first review.

Fixed:

- Order now follows the lines in the record, not the timestamps. A clock that jumps back no longer matters, and scanning became linear (findings 11, 15).
- After writing a grant, the module reads the record again and reports "not granted" if the user revoked in between (17).
- Both answers are recorded when two questions in a popup have the same text (4), and emoji in an answer count in the comparison (6).
- A code block inside a list is not the user's words (8). In overlong input, sentence ends are judged on the original text (9).
- `host:443` and `host` are the same repository (10).
- If the grant module exits successfully without a decision, the merge is refused (14).
- For a child session continued after an OpenCode restart, the plugin asks the host whether it is a child session (3).
- A newline at the end of a merge command does not affect the decision (18).

Not adopted:

- 1, cancelling a queued message in OpenCode: the user revokes, then queues the same merge sentence again and cancels it. The cancelled message is in the record after the revocation, so a grant that quotes it would succeed. For that, the agent would have to make a new grant from the old words it knows, on the strength of a message it never received. Treating a cancellation as a revocation would make the user lose the grant by cancelling any queued message, which is the behavior this change removes.
- 2, OpenCode receives "stop" while its session query fails: the query runs in process, and when it fails, later tool calls are refused too. The agent also receives the message.
- 5, the text of a multiple choice can be split in several ways: every part must be an option that the popup offered, and together the parts must be exactly the text the user selected. If option names contain commas, a split into other offered options is still possible.
- 7, nested pastes without an ID: the host gives each pasted block a random ID, and blocks are paired by it. Without an ID they cannot be told apart, and taking the last closing tag would lose the user's own words between two pastes.
- 12 and 13, the grant directory becomes unwritable or unlistable: the hook creates it as 0700. The gate does not protect a user who changes those permissions.
- 16, a revocation arrives in the instant between reading the record and allowing the merge: every check has this gap, and with linear scanning it is a few milliseconds.

## Delta review

`delta-1.json` has 13 findings on the fixes made after the challenge. No further external review followed; the cases above are the evidence.

Fixed:

- Popup answers on OpenCode and Antigravity are matched to questions by position, not by the question's text. That removes three problems at once: questions with the same name, mismatched options, and an option mistaken for a stop word (findings 1, 2, 12).
- The grant module's output must contain a valid decision or prompt; otherwise the merge is refused (3).
- When OpenCode cannot find the session, the message is not recorded (4), and a confirmed session is not queried again (5).
- A code fence after a list marker counts as the start of a code block only if the marker is indented by at most three spaces (7).
- The default port is removed only after a host name (13).

Not adopted:

- 6, a message submitted earlier is written after the "stop": the host waits for the submit hook before it takes the next input, so one session never submits in parallel.
- 8, the read right after writing a grant fails: the user's words support the grant, and the user can still revoke it. At worst the agent grants once more.
- 9, an old revocation in the record with `:443`: that record format has never been released.
- 10, an answer made only of symbols, such as `+`, cannot be quoted, and answers that differ only in an emoji modifier count as equal: a symbols-only answer is refused and has to be phrased another way. No ordinary option is wrongly allowed.
- 11, two sentences fall in the same millisecond after the clock jumps back: the grant is refused, and the user can say it again.

## Second round: grant scope and expired records

The rules below for recognizing numbers applied only to the second round. The current version no longer infers numbers. It keeps the filter for quoted lines and the protection against expired records.

The review and the challenge used `4bcbe6dc` as their base, the delta review `fda75732`. The second set of JSON files records the digest (hash) of the diff that each of the three checks covered.

- All five findings in `review-2.json` were handled. Granting reads the numbers from the original record and accepts several numbers and leading zeros. When cleaning up an expired file fails, the file's time is checked before writing, and the message says that the user's words were not recorded. A grant that has already lapsed needs no second revocation.
- The two findings in `challenge-2.json` were a count taken for a number and a number that was missed. New tests cover counts, references to issues, the English full form and Chinese ordinals.
- The first three findings in `delta-2.json` were an issue marker inside mixed Chinese and English, a count, and a link. Before the fix, 「修完这个issue#12后合并全部 PR」 ("merge all PRs after fixing this issue#12") was limited to number 12, and `merge 2 open PRs` to number 2, while a 7 inside a link did not limit the grant. After the fix, the first two carry no number limit and the link matches only 7. The other three findings led to tests for merge instructions in mixed Chinese and English, consecutive ordinals, and the result of granting a whole repository or a wrong number.

## Merging several PRs and granting across repositories

On `37914d78`, `test_batch_size_does_not_set_the_grant_scope` failed when it granted number 8, because the 2 in 「批量合并 2」 ("merge 2 in one go") was taken for a PR number. The gate went back to checking only that the quote is a complete sentence the user said, and no longer reads numbers from it. The test now uses one sentence to grant number 8 in one repository and 9 in another, and both merges are allowed. Number 9 in the first repository and the ungranted number 2 are still blocked.

The agent is responsible for checking what the user meant and for choosing the smallest scope. The gate cannot detect a grant for a whole repository that should have covered a single PR.

All 54 cases of `python3 -B hooks/test_merge_guard_grant.py` passed. `review-3.json` and `challenge-3.json` cover the same change against `37914d78`; neither found a problem.
