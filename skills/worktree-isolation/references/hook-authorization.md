# Merge authorization guard: registering a grant

The guard refuses platform merge commands by default. It lets one through only after this session has registered a grant that covers the PR/MR; one registration stays valid for the whole session. Whether to merge, and how far the authorization reaches, is decided by the [Merge protocol](merge-and-teardown.md). The guard only checks the registration.

## After a refusal

1. The user has asked for the merge in this session: register it, without asking again.
2. The user has not: ask, naming the repository, the number, the source branch and the target branch, and wait for the answer. A plain-language reply or a choice in a dialog is enough; do not make the user recite a phrase.
3. After registering, tell the user what scope you registered, then run the merge command.

`ccl-merge-grant` is not a real program. The guard sees the command, does the work, and returns "Merge authorization registered: …" or "Not registered: reason" in the form of a refusal. "Merge authorization registered" means success: do not retry, and do not go looking for the program.

## Registration commands

Write one call per command, not combined with any other command:

- Register: `ccl-merge-grant add --project <host/owner/repo> <scope> --quote '<the user's whole sentence>'`
- Revoke: `ccl-merge-grant revoke [--project <host/owner/repo>]`; without a repository it revokes everything
- List: `ccl-merge-grant list`

Choose one scope, the smallest that the user's words support:

| Argument | Covers |
| --- | --- |
| `--mr <number>` (same as `--pr`) | This one PR/MR. Register several numbers one by one; they can quote the same sentence |
| `--all` | Every PR/MR of the repository |
| `--target-branch <branch>` | PRs/MRs that merge into this branch |
| `--source-branch <branch>` | PRs/MRs from this branch of this repository, forks excluded |

You judge the scope from the context. When the user authorized only specific PRs/MRs, register them one by one with `--mr` or `--pr`. A task across repositories can register each repository with the same sentence. The guard checks the quote, and at merge time it allows what the registered repository and scope cover; it does not infer numbers from the quote.

`--quote` takes one complete sentence the user said, or a complete dialog answer, not a fragment, a splice or a paraphrase. Differences in punctuation, spaces and letter case, and a "(Recommended)" or 「（推荐）」 at the end of an option, do not matter. Pasted content, code blocks (four-space indents included), `>` quotations (also inside lists), background notifications and messages from other sessions are not the user's words. You judge what the user meant: if they said "don't merge yet", do not use that sentence to register a grant.

## Commands the guard lets through

The whole command must be one direct merge that names the number and the full repository address:

- `gh pr merge <number> --repo <host/owner/repo>` with `--squash`, `--merge` or `--rebase`; `--match-head-commit <full SHA>` and `--delete-branch` are optional.
- `glab mr merge <number> --repo https://<host/group/repo> --auto-merge=false --yes`; `--sha <full SHA>`, `--squash`, `--rebase` and `--remove-source-branch` are optional.

These are refused even with a grant: a direct push to the default branch, auto-merge, a merge queue, `--admin`, a merge through the API, several merges in one command, and `--help` mixed into merge arguments. `gh pr merge --help` and `glab mr merge --help` on their own only read help and do not count as merges. They may be followed by `2>&1` or a pipe and combined with other commands, as long as the whole command has no backslash continuation, heredoc, or escaped quote outside quotes. A refusal caused by a mistyped command does not affect the grant; correct it and retry.

A grant by branch makes the guard ask the platform for the PR/MR's branches. If it cannot get them within 3 seconds, for any reason, the merge is refused; the grant still stands.

## When a grant ends

- The user's whole message is a stop word (`stop`, `pause`, `cancel merge`, `revoke merge authorization`, 「停」「停一下」「停止」「不要合并」「别合并」「取消合并」「撤销合并授权」), or the user types one into a dialog: every grant is revoked. Choosing "don't merge yet" in a dialog answers only that one question and leaves other grants alone.
- The user withdraws it in other words, such as "don't merge 12 after all": run `revoke` at once, before anything else.
- Words said before a revocation cannot be used to register again; the user has to say it anew.
- A session with no new record for 7 days: the grant expires, and the file is deleted the next time any session writes a record.

Ordinary chat, notices that a background task has finished, new commits and CI changes do not affect a grant.

## Where the records are

User input and dialog answers are recorded with timestamps in `$TMPDIR/ccl-skills-merge-auth-<uid>/<session>.jsonl`, readable only by this user. Do not read or write that file directly, and do not get around the guard by disabling it, switching tools or rewording the command.

Hosts differ. Only Claude Code runs the command as soon as the guard allows it; Codex, Antigravity and OpenCode still apply their own approval afterwards. Codex can open a question dialog only in Plan mode; at other times, ask in text. A subagent's prompt was written by an agent and does not count as the user's words.
