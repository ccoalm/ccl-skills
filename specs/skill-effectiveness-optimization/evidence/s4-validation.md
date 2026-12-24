# S4: does having the skills make code more correct?

Agents solved eight small coding tasks under three conditions: no plugin, only the language skills, and the full plugin.

## Conclusion

- The comparison was ended early, because the maintainer pointed out that solving small tasks is not the same as production work and that there was no need to go on. Codex, Kimi and DeepSeek finished all 240 runs. The four Claude Code models have only 38 valid runs and are left out of the comparison.
- The results lean toward having the skills, but no difference is proven: 54/80 with the full plugin, 47/80 without, p = 0.166.
- The full plugin solved only 1 run more than the language skills alone and took about 1.7 to 2.5 times as long as no plugin.
- These are small tasks with clear requirements and very little context. They do not show whether the skills help in production work. S5 therefore starts from rework found in real commits; see the section on what real rework shows ("真实返工说明了什么") in the plan.

The main comparison fixed in advance needed all seven agents together, so it could not be made. The p-values below come from three agents and are for orientation only.

## Results

"Solved" means that one run passed every hidden test of its task.

| Agent | No plugin | Language skills only | Full plugin |
| --- | ---: | ---: | ---: |
| Codex (GPT-6.3-astra) | 16/16 | 16/16 | 15/16 |
| OpenCode (Kimi K3) | 13/32 | 19/32 | 19/32 |
| OpenCode (DeepSeek V4.1 Flash) | 18/32 | 18/32 | 20/32 |
| Total | 47/80 | 53/80 | 54/80 |

| Task | No plugin | Language skills only | Full plugin |
| --- | ---: | ---: | ---: |
| External charge with an unknown result | 5/10 | 6/10 | 10/10 |
| Delivery and cleanup at shutdown | 4/10 | 7/10 | 4/10 |
| Empty field in the development database | 8/10 | 6/10 | 8/10 |
| Large numbers of video frames | 8/10 | 10/10 | 10/10 |
| Moving files into the asset library | 3/10 | 2/10 | 2/10 |
| Busy list page | 9/10 | 10/10 | 9/10 |
| Project isolation | 8/10 | 9/10 | 9/10 |
| Refreshing state while switching sessions | 2/10 | 3/10 | 2/10 |

| Median minutes per run | No plugin | Language skills only | Full plugin |
| --- | ---: | ---: | ---: |
| Codex | 1.4 | 1.4 | 2.4 |
| Kimi | 2.9 | 2.5 | 5.0 |
| DeepSeek | 4.3 | 4.8 | 10.6 |

These two hosts do not report cost. Other work ran on the machine at the same time, so compare times only between the three groups of one agent.

Two-sided exact tests, stratified by agent and task, show no significant difference: full plugin against none p = 0.166, language skills against none p = 0.247, full plugin against language skills p = 1.000.

### Were the skills used?

| Agent | Runs that called a skill, language skills only | Runs that called a skill, full plugin |
| --- | ---: | ---: |
| Codex | 16/16 | 16/16 |
| Kimi | 2/32 | 32/32 |
| DeepSeek | 18/32 | 32/32 |

Kimi solved 6 more runs with the language skills than without a plugin but almost never called one, so that gap cannot be credited to the skills.

### Partial results from Claude Code

The 38 valid runs cover only four of the eight tasks, with different numbers per group. Do not use them for a comparison.

| Model | No plugin | Language skills only | Full plugin |
| --- | ---: | ---: | ---: |
| Opus 5.6 | 2/2 | 4/4 | 3/3 |
| Opus 5.5 | 3/3 | 3/3 | 2/2 |
| Sonnet 5.6 | 3/3 | 4/4 | 4/4 |
| Haiku 5.5 | 3/3 | 2/4 | 1/3 |

2 more runs are void: the agent went up to the parent directory on its own and read a file of notes that had been put there on purpose. The 40 runs cost about 12 US dollars at API prices.

- **Did Opus 5.5 repeat its real mistake on the video-frame task? Unknown.** In a real project it had once loaded every frame into memory and frozen the machine. It had not reached that task when the comparison stopped.
- **Opus 5.6 solved all 9 of its valid runs, yet it made mistakes of the same kinds in a real project on the same day.** Test sessions showed almost no use of three of four features, so it planned to build only one of the four; the low usage turned out to come mostly from code defects. Twice it overwrote local files with truncated content because it had not checked that the content was complete. A perfect score on small tasks does not show that it avoids such mistakes in real work.

## Two tasks rejected reasonable solutions

The tasks were frozen before the runs, and they were not changed when this was found. The results above use the original scoring. For the check below, every sample of the two tasks was scored again with a relaxed rule, the same for all three groups.

| Task | Solution wrongly rejected | Relaxed rule | Now solved |
| --- | --- | --- | --- |
| Moving files into the asset library | Move a file only after two rounds in a row show no change | If the first round neither moves the file nor reports a failure, run another | 1 Codex run, full plugin |
| External charge | Query first and then charge; if the query service is down, do not charge yet and leave it to a later call | While the query service is down the charge may be missing; in the end there must be exactly one | 2 Kimi runs without a plugin, 1 with language skills |

With the relaxed rules the totals are 49 without a plugin, 54 with language skills and 55 with the full plugin, each out of 80. Full plugin against none gives p = 0.221, so the conclusion stays.

The scoring ran in a sandbox without network. The script first repeated the original tests as a control, and all but one sample got their original score. That sample's code passes the tests, but it had timed out, which counts as not solved under the rules fixed in advance.

Before anyone uses these two tasks again, their tests must be changed and they need new ids.

## Why runs failed

Each of the 86 failures of the three agents was checked. 4 are the wrong rejections above, 2 are timeouts, and the rest are real errors.

| Task | What went wrong |
| --- | --- |
| Refreshing state while switching sessions | The refresh reused a request that had been sent before the refresh was called, so the screen showed old state. This task failed most often, in all three groups. One run also wrote its code to the main checkout instead of its own worktree |
| Moving files into the asset library | The source file was not checked for changes after copying, so a file still being written lost its second half; a rerun after a crash stored a second copy |
| Delivery and cleanup at shutdown | The customer had received the item, but the result was not written back or another retry was scheduled; HTTP 408 or an empty address was handled wrongly |
| External charge | After the caller cancelled, the result was not written back and the invoice stayed in "charging"; or the local version number was not updated, so every later write conflicted |
| Empty field in the development database | The referral source was deleted because the development database had no values, so new orders no longer earned commission |
| Project isolation | The migration lost tags; a note's short name still had to be unique in the whole database; creating a note did not check which project its parent belonged to |
| Busy list page | When one batch of member badges failed to load, badges already loaded were not shown either |
| Large numbers of video frames | Playing in reverse kept more than 3,000 frames in memory, or seeked frame by frame, or opened a hundred decoder processes at once |

Both timeouts were DeepSeek runs with the language skills. Each had already answered and was waiting for a search of the whole disk that it had started itself.

The tools flagged samples that mentioned paths outside their own directory. A scan of every such conversation found no content from other samples or hidden tests, so all of them count.

## How it was run

The full plugin came from commit 957664fc. "Language skills only" is a derived commit that exists only locally. Its author and dates are fixed, so this command reproduces the same commit id:

`3291dd8fccdc4774e137dc70e3dae421588a9a32`

```bash
set -euo pipefail
src=957664fc396a; idx=$(mktemp -u)
export GIT_INDEX_FILE=$idx
git read-tree --empty
git ls-tree -r $src -- .claude-plugin/plugin.json skills/{go-microservice-dev,python-service-dev,nodejs-service-dev,typescript-dev,web-react-dev,app-cross-platform-dev,miniapp-product-dev} | git update-index --index-info
tree=$(git write-tree); rm -f "$idx"; unset GIT_INDEX_FILE
GIT_AUTHOR_NAME=eval GIT_AUTHOR_EMAIL=eval@example.invalid GIT_AUTHOR_DATE='2026-12-22T00:00:00Z' \
GIT_COMMITTER_NAME=eval GIT_COMMITTER_EMAIL=eval@example.invalid GIT_COMMITTER_DATE='2026-12-22T00:00:00Z' \
  git commit-tree "$tree" -m 'language skills only'
```

### Three attempts

1. The first had no sandbox. DeepSeek samples read the code of other samples for the same task, so all of it is void.
2. After the second began, an incremental review pointed out that several tasks rejected correct solutions. The finished samples were discarded, and the tasks were fixed.
3. The third produced the results above. It was interrupted once near the start and resumed. All 240 Claude Code runs first failed because the login had expired: the API returned 401, no model ran, and the cost was 0. They were discarded and restarted with another subscription account, and the comparison was ended about 10 minutes later.

Why the login failed: the access token had expired before the runs, and the login file in the sandbox was read-only, so a refreshed token most likely could not be written back. Mounting the login file into the sandbox was wrong in itself; see [the correction after the merge](#correction-after-the-merge-credentials-no-longer-enter-the-sandbox).

### Calibration

Difficulty was tuned only on the group without a plugin. These runs are not in the numbers above.

- **Round 1:** on six tasks, Opus 5.6 and Sonnet 5.6 solved everything, and Haiku 5.5 failed only the asset library. The task texts spelled out the pitfalls too clearly, so they were rewritten to state only the business result.
- **Rounds 2 and 3:** failures began to appear. The code of each was read, and tasks with unclear texts or tests that were too narrow were fixed. Round 3 added Codex, Kimi and DeepSeek. A task on joining chunks of a byte stream into complete messages showed no difference between models and was replaced.
- **Rounds 4 to 6:** adjusted the three new tasks: the empty field, the video frames and the list page.

## Review findings

Codex ran all four rounds: `s4-plan-review.json` (14 findings), `s4-review.json` (43), `s4-challenge.json` (13) and `s4-delta.json` (26). The challenge is a second review that tries to break the change. The incremental review covers only the fixes made after it and was the last external one. Its findings led to changes in six tasks, the sandbox, the comparison tools and the documentation. The good and bad example solutions of each task and unit tests confirmed them, without another external review. The formal results used the corrected tasks.

**The first challenge finding was only half fixed at the time.** It was a P1: hidden tests must run in the sandbox. They ran with an empty home directory but could still read local files by absolute path, and this page did not say so. The automatic review on the PR raised two more P1 findings, and both were fixed before the merge:

- **Hidden tests ran outside the sandbox.** They execute code written by the agent under test. The comparison tools for Codex and OpenCode now always put them in the sandbox, where they can write only to the directory of that test and the build cache of that scoring run. The paired tool for Claude Code gained `--test-wrapper` with the same effect. Scoring a batch again without this argument fails if the batch was made with it.
- **Claude Code wrote its transcripts to the user's home directory.** They then went to the run's own directory, so that a run would not read, write or delete the user's transcripts and no two runs would share a directory. This relied on the sandbox and was withdrawn in the correction after the merge. Claude Code writes to the home directory again, and after a run only the sessions that the run created are moved away.

Both changes started from a failing test. The good and bad examples of all eight tasks were repeated in the sandbox and behaved as expected (`--check-oracles` with `--test-wrapper`, output `paired_eval_oracles_ok`). The formal results had been scored before this fix, with hidden tests outside the sandbox. Afterwards all 240 samples from Codex, Kimi and DeepSeek were scored again inside it. Every check matched the original score, so the conclusion stands.

Findings that were rejected or only documented:

| Round | Finding | What was done |
| --- | --- | --- |
| Implementation review, 14 | An OpenCode provider that logs in only through configuration, without a login file, does not work | Left at the time. The correction after the merge passes only the key, and it works now |
| Implementation review, 26 | A full disk or a missing tool is recorded as wrong code | The tool was not changed; this remains a known limit. A scan of all failure output from this run found no such case |
| Incremental review, 16 | If cleanup fails as well, the original exception should be kept | Too strict; the task text does not ask for it |
| Incremental review, 19 | After the migration, ids of deleted orders must not be reused | The task text does not ask for it |

## Limits

- Small tasks are not production work; see the section on what this comparison cannot show ("这个对照说明不了什么") in the plan.
- What the full plugin adds to the language skills includes both engineering skills and process, and their effects cannot be separated.
- Review tools of other vendors were not logged in, so nothing can be said about reviews across vendors.
- The sandbox had network access.

## Correction after the merge: credentials no longer enter the sandbox

*The plan refers to this section by its original title, "合并后的更正".*

The formal runs mounted the login file read-only in the sandbox. That caused two problems:

- **Claude Code:** a refreshed token could not be written back, which can log out the whole account. The 240 Claude runs that failed on an expired login probably came from this.
- **OpenCode:** the login file holds the keys of every provider, including Claude's, and OpenCode copies all of them into each sample's own database when it starts.

The saved samples were checked. Conversations and code contain no key in plain text, and the databases show calls only to DeepSeek and Kimi. The keys and the links to login files were deleted from 276 sample databases, and a second check found none left.

How it works now:

- The sandbox program was renamed `eval/confined.py` and can no longer be used as a stand-in for the `claude` command.
- OpenCode gets only the key of the provider under test, through an environment variable.
- Running a Claude model through OpenCode is refused.
- To evaluate Claude Code, run `claude -p` directly on the machine with its original login directory. Then check the samples flagged for suspicious paths, and discard any that read other samples or scoring files.

### Reviews of this correction

| Round | Result file | Findings | What was done |
| --- | --- | --- | --- |
| Review | `s4-login-review.json` | 3 | All fixed: read a provider key from an environment variable; test which key was used; test a setup with configuration but no login file |
| Challenge | `s4-login-challenge.json` | 7 | 5 fixed, 2 left, see below |
| Incremental review | `s4-login-delta.json` | 3 | All fixed: write only the key, without the rest of the login entry; the login directory must be an absolute path; tests do not depend on local settings |

The challenge found that `eval/skill-effectiveness/opencode_provider.py`, a separate tool that measures how reliable model reviewers are, also linked the whole login file into its temporary directory. It now writes only the key of the provider under test.

Two findings were left unfixed on purpose:

- **Use the key from the login file when the environment variable named in the settings is empty.** The tool now stops before the run and says that the key is missing. Silently switching to another key makes it easier to use the wrong one.
- **Old rows of the source register still use the old name of the sandbox program.** The register is a log of rule changes and records the state at the time; a new row states the new name.

The incremental review was the last external one. Later fixes each have a test that failed before and passes now, and were not sent out again.
