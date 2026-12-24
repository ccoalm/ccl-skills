# S3: hooks that refused harmless actions

Three hook rules got in the way for no benefit. They refused `--help` on a merge command, refused the first edit even when the right language skill was loaded, and demanded that files be read in chunks on a host that already reports truncation. This slice relaxed each of them and kept the refusals that matter.

## The false refusals before the change

A one-off script counted these in the maintainer's local Claude Code sessions.

- **Merge commands that only ask for help:** 548 refusals in 21 days. In every command that could be identified, `--help` directly follows the merge subcommand, usually with `2>&1`.
- **First edit:** the edit tools were refused 1,102 times in 14 days. Each session record was cut off at the moment of the refusal and judged again by the new code: 488 would now pass and 614 would still be refused. The final code, after the review fixes, also passes 488. Many working directories no longer exist, so their `package.json` is unknown; the count treats them as having none. If all of them are treated as unreadable instead, 315 pass: for script files such as `.ts` and `.js`, the hook then accepts only the TypeScript skill, because it cannot tell the stack.
- **Reading in chunks:** this instruction was sent with every user message, even in Claude Code.

## Claude Code says when it truncates

Measured in a local Claude Code:

| Tool | Action | Message shown |
| --- | --- | --- |
| Bash | About 80 KB of output | `Output too large (79.7KB). Full output saved to: …` |
| Bash | Output slightly over the limit | `[19958 characters truncated]` |
| Read | A file of 482 lines, about 36,000 tokens | `PARTIAL view … showing lines 1-283 of 482 total`, with the position to continue from |
| Skill | An entry of about 39 KB | The full text, not truncated |

A headless session showed what a hook receives: the environment variable `CLAUDECODE=1` and a transcript path of the form `projects/<directory>/<session id>.jsonl`. `CODEX_HOME` was set as well, so it cannot be used to rule out Claude Code.

## Tests that failed before and pass now

The cases ran on the old code first, before the code was changed:

| Suite | Old code | New code |
| --- | --- | --- |
| `hooks/test_guard_merge_authorization.sh` | 14 ways of asking for help were refused; the other 316 passed, including the new cases of real merges that must still be refused | All 330 pass |
| `hooks/test_skill_loading.py` | 29 failures in the new cases and one rewritten old case | All 78 pass |
| `hooks/test_task_entry.py` | The 1 new case failed | All 9 pass |
| `hooks/test_merge_guard_grant.py` | Passed; the new case is a counterexample: an authorized merge combined with a help request is still refused | All 55 pass |

Two old cases were changed. They asserted that a first edit is refused even with the language skill loaded, which is the behavior this slice removes.

More cases were added after the reviews; the [review section](#reviews) has the final counts.

## Breaking the code on purpose

Each change below was made in a copy. Every one made a case fail, and the unchanged control passed.

- **Merge authorization guard:** do not check the end of the command; allow redirection to any file; treat a single `&` as an end; replace only the first match; remove each of the 12 quote-pairing rules in turn.
- **First edit:**
  - accept any language skill, or let one covered file stand for several;
  - ignore `package.json`, or treat an unreadable one as missing;
  - reject skill names without the plugin prefix (`ccl-skills:`);
  - look only at the session's repository, or skip nested repositories;
  - do not require `skill-extraction-workflow` for shared skills;
  - let an allowed edit use up the one refusal that the hook makes per context;
  - lose the reminder to read the reference for the current stage, or show it twice.
- **Reading in chunks:** look only at the environment variable, look only at the path, or do not check the session id.

## Reviews

Codex ran all three rounds: `s3-review.json`, `s3-challenge.json` (a second review that tries to break the change) and `s3-delta.json`. All 18 findings were valid and were fixed. For each one, except a text-only finding, a case that failed on the old code was added first.

| Round | Level | Problem | Fix |
| --- | --- | --- | --- |
| Review | P1 | A merge written with a backslash continuation after a help command got through | Refuse as before if there is a continuation |
| | P2 | Redirection was allowed more widely than described | Accept only `2>&1` and `/dev/null` |
| | P2 | Changing a shared skill did not accept `skill-extraction-workflow` without the plugin prefix | Accept both forms |
| | P2 | For a file in another repository, that repository's `package.json` was not read | Look in the repository that holds the file |
| | P2 | The message said a skill file can simply be read, but reading it does not count as loading | The message names only the Skill tool |
| | P3 | The stage reminder appeared on both the allow and the refuse path | Both paths share one marker, so it is shown once |
| | P3 | An empty session id still counted as Claude Code | Neither the id nor the directory may be empty |
| | P3 | One sentence in the reference still told every host to read in chunks | Claude Code is excluded |
| Challenge | P1 | The apostrophe in `"Bob's"` paired with a later one and hid a real merge between them | Pair quotes by the shell's rules, and refuse as before when the pairing is not certain |
| | P2 | A `package.json` that is too large or a symbolic link was treated as having no stack | If it is unreadable, accept only the TypeScript skill |
| | P2 | OpenCode lost the stage reminder | The adapter lets this line through |
| | P2 | In OpenCode, when a patch covers several files and a later one is refused, the risk notice for an earlier one was lost | Included in the refusal |
| | P2 | A nested repository used the outer `package.json` | Stop at the nearest repository |
| Incremental | P1 | A command substitution over several lines inside double quotes was hidden as a whole, with any real merge in it | Refuse a substitution that spans lines, as before |
| | P1 | `main` written with a backslash continuation inside double quotes was not seen | Refuse a continuation inside quotes as well |
| | P2 | When the session directory is the root of the file system, the `package.json` of the file's own repository was not read | Look in the repository that holds the file |
| | P2 | OpenCode's own worktree check also dropped the earlier notice when it refused a later file | Included in the refusal |
| | P3 | `gh pr merge "--help"` was refused again | Accept the help argument in quotes |

The incremental round covered only the fixes to the challenge. The fixes that followed it are covered by cases and were not reviewed again.

The stricter quote rules hardly affect real commands: of all 714 merge commands with a help argument in 21 days, 20 would still be refused because the guard cannot be certain how their quotes pair.

**After the fixes, everything passes:** `hooks/test_guard_merge_authorization.sh` 353, `hooks/test_skill_loading.py` 82, `hooks/test_task_entry.py` 9, `packages/ccl-skills-npm/test/opencode-hooks.test.mjs` 58, `npm test` 533 and `npm run test:pack` 27.

The local default umask is 0077, which makes 5 file-permission cases in `npm test` fail. With `umask 022`, as in CI, they all pass.
