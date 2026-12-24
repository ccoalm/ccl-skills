# Merge authorization recorded once per session

Artifact classification: `gate implementation` (the merge authorization gate shipped with the plugin, its grant module, and the adapters for four hosts). Risk route: `shared-gate` in `feature-risk-router`. The review and the challenge (a second review that tries to break the change) finish before the push, and the repository owner decides on the merge.

## Problem

After the user had asked for a merge, the gate still blocked again and again. A grant let one command through, expired after a few hours, was cleared by ordinary chat and background notifications, and was used up even by a mistyped command. The user had to repeat a fixed phrase several times for one goal.

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Once the user has said to merge, every merge that this covers can run for the rest of the session. A merge the user never mentioned is still blocked. |
| Scope | In: the merge authorization gate, the grant module, recording the user's own words and popup answers, the adapters for Claude Code, Codex, Antigravity and OpenCode, and the matching rules and tests. Out: the command scanner (`hooks/merge-guard-scan.sh`), protection against pushing straight to the default branch, and the rules for judging what the user's goal authorizes. |
| Depth | Rewrite the grant module and bring the rule text into line, with deterministic tests and real runs on all four hosts. |
| Result classification | failure/correction, that is, an existing rule worked badly: the repository owner pointed out the repeated authorization and decided on grants per session. |
| Matching analysis (root cause) | The old mechanism used a quota, a time limit and a session lock in place of the question "did the user agree?". Quota and time limit have nothing to do with what the user meant, so legitimate merges were blocked and every patch added more state. The gate now checks one thing: the user said this sentence and has not revoked it since. |
| Failure mode or success boundary | Too little: ordinary chat, a notification or a mistyped command still clears a grant. Too much: the agent's own words count as authorization, a merge goes through after a revocation, or a grant lets a merge past a hard limit. |
| Lifecycle impact | Implementation (hooks and adapters), tests, release (the merge step), and new users (the gate's message states the next step). Product intent and design: not applicable. |
| Evidence plan | First the artifacts: the existing gate, grant module, four adapters and their tests, and the format of prompts, notifications and popup answers in real local sessions. Then every document that describes the old mechanism, found by searching the whole repository. For the hosts' hook behavior, real runs decide. |
| Completion standard | The new cases pass, and so do the existing cases for the hard limits, the actions that stay blocked with any grant (G8 in the table below). On all four real hosts, block, grant, allow and revoke work end to end. Nothing in the repository describes the old mechanism. `make test`, the review and the challenge have each reached a conclusion. |

## Design

One invariant: a platform merge is allowed if and only if this session has a grant that covers it. The grant quotes one complete sentence the user said, or a complete popup answer. That sentence is still in the record, and no later revocation covers the grant.

1. **Timeline.** Each session has one append-only file with the user's words, popup answers, grants and revocations, each line stamped in milliseconds. A grant uses the time only to point to the sentence it quotes. Which came first, a sentence, a grant or a revocation, is decided by the order of the lines, so a clock that jumps back does no harm. No lock, counter or expiry field is needed.
2. **Grant.** `ccl-merge-grant add|revoke|list` is not a program. The agent submits it as a shell command, and the gate recognizes it before it runs. The gate does the work itself and refuses the command, with the result in the refusal message. As nothing is executed, the host shows no approval prompt.
3. **Scope.** One PR/MR, a whole repository, a target branch or a source branch. Only a grant by branch queries the platform, once, with a 3-second timeout. If the query fails, the gate refuses. After the query it reads the revocations again.
4. **Merge command.** Only a single, direct merge that names the number and the repository is accepted. A grant does not get past the hard limits.
5. **When a grant ends.** A user message that consists entirely of a stop word revokes everything. After 7 days without a new record the grants lapse, and the file is deleted when any session next writes a record. If a line cannot be read, every grant before it is void, because that line may have been a revocation.
6. **Hosts.** Only Claude Code gets an explicit "allow" from the gate. On the other hosts, the merge still goes through the host's own approval after the gate lets it pass.

### Rejected

- **Checking the quote for negations, questions or conditions.** No word list is ever complete, and false blocks would push users back to memorizing a phrase.
- **An expiry or a count per grant.** That is what this change removes.
- **Reading the host's own session file.** The four hosts use different formats, files can reach hundreds of MB, and popup answers are not stored uniformly.
- **Trimming output of `merge-guard-scan.sh` that is no longer used.** The scanner has been through several adversarial rounds; changing it risks more than it gains.

## Owner map

An owner here is the skill or directory responsible for a part of the rules.

| Owner | Status | Content |
| --- | --- | --- |
| `hooks/` | updated | Gate entry, `merge-guard-grant.py`, prompt recording, `agy-bridge.py`, `hooks.json`, `AGENTS.md` |
| `worktree-isolation` | updated | `references/hook-authorization.md`; the Merge protocol in `references/merge-and-teardown.md` |
| `release-coordination` | updated | The pointer in `references/mr-merge-authorization.md` |
| `agent-context/session-policy.md` | updated | The line on merging N in one go (「批量合并 N」) no longer mentions a quota or a time limit |
| OpenCode plugin and npm package | updated | Prompts of child sessions are not recorded, popup answers are written, the package manifest |
| `product-rd-workflow` | unchanged | It only points to the Merge protocol |
| `merge-guard-scan.sh` | unchanged | See above |

## Security and data

- **Input others can control:** the command text, the grant arguments, branch names returned by the platform, and prompts passed on by the host. Grant arguments must match a fixed format, and the quote must equal the user's words sentence for sentence.
- **Forgery:** prompts of a child agent, background notifications, messages from other sessions, pasted content, code blocks and quoted lines never become quotable words. The gate does not protect against someone who writes the timeline file by hand under the same system user; it did not before either.
- **Source of trust:** the user's words come only from the host's submit hook and popup results, never from the agent's output.
- **Negative cases:** no grant can be made from a sentence never said, half a sentence, words from another session or words from before a revocation. If the branch cannot be looked up, the merge is refused.
- **Privacy:** there is one more plain-text copy of the user's words. The directory is 0700 and the file 0600. It lapses after 7 days without use and is deleted when any session next writes a record.

## Known limits

1. A grant proves that the user said the sentence, not that the user meant this merge. The agent also writes the text of popup options. After granting, the agent must tell the user what scope it granted, and the user can revoke it at any time.
2. When the agent schedules its own wake-up, that prompt also reaches the record through the submit hook, as if the user had typed it.
3. After a grant for a whole repository, the gate does not stop an agent from adding the delete flag for a long-lived source branch. The cleanup rules cover that.
4. In OpenCode, cancelling a queued message does not revoke a grant.
5. For a grant by branch, the gate cannot see a PR/MR that changes its target branch between the query and the merge. The platforms have no argument that guards on the target branch.
6. The command does not show that a repository requires a merge queue. The Merge protocol tells the agent to stop and ask the user.

## Acceptance table

| ID | Scenario | Expected | Test |
| --- | --- | --- | --- |
| G1 | Merge without a grant | Blocked, with the grant command in the message | `hooks/test_merge_guard_grant.py` |
| G2 | Grant from the user's words, merge, merge again | Both allowed | same |
| G3 | Scope by repository, target branch, source branch | Covers only the matching PR/MR | same |
| G3a | 「批量合并 2」 ("merge 2 in one go") in a task across repositories | The same sentence can support one grant in each repository. The gate does not take the 2 for a PR number; it allows only what was granted in each repository | same |
| G4 | Half a sentence, pasted content, code block, quoted line, another session | No grant can be made from it | same |
| G4a | A quoted line in a list, and the body text next to it | Only the body text is accepted | same |
| G5 | Popup option, free text, multiple choice, an option marked as recommended | A grant can be made from a complete answer | same |
| G6 | Ordinary chat, background notification | The grant stays | same |
| G7 | Stop word, `revoke`, a revocation while the platform is being queried | The merge is not allowed, and the old words cannot support a new grant | same |
| G8 | Chained commands, merge through the API, auto-merge, `--admin`, a push straight to the default branch | Blocked even with a grant | same, and `hooks/test_guard_merge_authorization.sh` |
| G9 | Damaged record, record cannot be written, a week without use, no Python, an overlong command | Not allowed, with the reason | `hooks/test_merge_guard_grant.py` |
| G9a | Deleting an expired file fails, then an ordinary message arrives | The file's modification time is checked before writing, nothing is appended, and the old grant stays lapsed | same |
| A1 | Antigravity: typed text, popup, child-agent prompt | A grant can be made from the first two, not from the child agent's prompt | `hooks/test_agy_bridge.py` |
| O1 | OpenCode: prompt, popup, child session | Same as A1 | `opencode-hooks.test.mjs`, `opencode-v2-plugin.test.mjs` |
| H1 | Real Claude Code, Codex, Antigravity and OpenCode | Block, grant, allow, grant from a popup and revoke all work | `evidence/validation.md` |

## Quality checks

- **Domain model:** the only state is the session timeline. After writing a grant, the gate reads the file again; if a revocation arrived in between, the grant did not succeed. Concurrent writes rely on a single append and have a test case.
- **Observability:** the reason for a block, a grant or an allow goes straight back to the agent and the user. No new log.
- **User experience:** the gate's message states the next step, and after granting, the agent tells the user the scope. Walked through on all four real hosts.
- **Performance:** ordinary commands do not start Python. A grant command longer than twenty thousand characters is refused at once, so that parsing cannot time out.

## Review

One independent review and one adversarial challenge, then a delta review, which looks only at later changes, if executable content changes. The results go in `evidence/`.
