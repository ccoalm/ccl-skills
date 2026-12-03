# Slice 4b validation

Slice 4b of `../../plan.md`: the diff-first runner gains C5 (exact delta
base), C12 (an answer counts only from a completed turn that read the saved
diff, for every client and host), C13 (new untracked files in the saved
diff, non-regular untracked entries refused) and the C3 prompt line.

## Charter

| Field | Answer |
| --- | --- |
| Purpose | Prevent the diff-first runner from crediting a review that did not cover the change (a delta pass diffed from the wrong base, new untracked files the reviewer never saw) or did not finish (a turn cut off, or one that never read the saved diff). |
| Scope | `code-review` runner scripts and their reference, the evidence checker in `skill-extraction-workflow`, the PR reminder hook. Out: the packet controller, reviewer identity (slice 3), shared judging (slice 6), the extraction lane's move (slice 5). No watermark: not an iterative-program source. |
| Depth | Generator/tooling change: deterministic runner and checker code with tests; skill text changes only to describe the new behavior. |
| Result classification | Failure/correction: the plan's controls C5, C12, C13 record runs that a reviewer could pass without covering or finishing the change (`../plan-challenge.json`, `../validation.md`). |
| Matching analysis | Each failure has its own controllable cause in the runner: merge base replacing `--base`; untracked contents left out of the saved diff; a zero exit taken as a finished turn. The prevention is a runner check per cause, each pinned by a test that fails before it. |
| Failure mode | Weak work would accept any read event (not one of the diff), accept a turn without the client's own success event, or refuse untracked regular files that should simply be diffed. |
| Lifecycle impact | Implementation verification for every change that owes review; testing (fakes for four CLIs); onboarding of new reviewer CLIs, which now need a success event and a read signal. Product intent, design, launch: unaffected. |
| Evidence plan | Produced artifacts first: the plan and its review records in this spec. Then the current runner code on slice 4's head (registrations from the plan are hypotheses until reproduced there), and live event streams from Codex 0.173, Claude Code 2.1.322, OpenCode 1.19, Kimi Code 2.7.2 and Antigravity 1.5.22 on a one-line read task. Grok is not installed: its ACP shape is taken from the protocol's `kind` and `locations` fields. |
| Completion standard | Every control has a case red on slice 4's head and green after; the code-review suites pass; review, challenge and one delta pass through `review_diff.py` are dispositioned. |

## Target-output map

| Owner | Status |
| --- | --- |
| `code-review` scripts and `references/diff-first-runner.md` | updated |
| `skill-extraction-workflow` `check_review_evidence_present.py` | updated (Orca results not counted) |
| hooks `remind-review-covers-head.sh` | updated (an Orca receipt is not a pass) |
| `skill-extraction-workflow` source register | updated (one row) |
| `testing-strategy`, `product-rd-workflow` | unchanged: no rule about test layers or delivery gates moves |
| `code-review/SKILL.md` | unchanged: entrypoint routing is the same |

## Boundary

| Field | Record |
| --- | --- |
| Baseline | `../../plan.md` (controls C3, C5, C12, C13; slice 4b row; verification row "unit, 4b") on top of slice 4 |
| Scope | `review_diff.py`, `review_diff_clients.py`, `review_diff_acp.py`, `review_diff_orca.py`; `check_review_evidence_present.py` and `hooks/remind-review-covers-head.sh` for the Orca host; `diff-first-runner.md`; their tests |
| Implementation owner | `python-service-dev`, loaded; `terminal-cli-dev` not triggered: no flag, help or exit code changes, only new `reason_code` values under exit 2 |
| Delegation | `local`: one runner, one judging path, shared test fixtures |
| Risk tags | `shared-gate` (what the runner, the evidence checker and the PR reminder count as a review); `security-review` change-triggered arm `not-applicable`: posture unchanged, no new input surface, the change only narrows what passes |
| Test-case first | each control gets a case that fails on slice 4's head before the change |
| Review | `review_diff.py` review, challenge on the fixed candidate, one delta pass, under the plan's threat model |

## Design

- **C5.** `--base` naming a branch (local or remote-tracking, including the
  default `origin/HEAD`) is diffed from its merge base with HEAD, as before;
  any other revision (a commit id, a tag, `HEAD~1`) is diffed directly, so a
  delta pass after a rebase covers exactly what changed since the reviewed
  commit, including a change the rebase lost.
- **C12.** Each client reads its CLI's event stream and reports whether the
  turn completed and whether its reads of the saved diff returned all of it
  (every line of the diff in some read's output, with or without the line
  number the tool prefixes; plan row C12, "received the whole input"):
  - Codex runs `exec --json`: `turn.completed`, and a completed
    `command_execution` with exit code 0 whose command names the diff;
  - Claude runs `--output-format stream-json`: a `result` event of subtype
    `success` without `is_error`, and a `Read` or `Grep` of the diff whose
    tool result is not an error; the answer is that event's `result`;
  - OpenCode runs `--format json`: the last `step_finish` has reason `stop`,
    and a completed `read` or `grep` tool part names the diff; the answer is
    the text of the last step;
  - Kimi: the `session.resume_hint` line, which Kimi Code prints only after
    a completed turn, and a `Read` or `Grep` call naming the diff with a tool
    result;
  - Gemini and Grok over ACP: `end_turn`, and a tool call of kind `read`
    whose location or input names the copy's diff and that reached
    `completed`.

  A turn without its success event is `turn_incomplete`; one whose reads did
  not return the whole diff is `diff_not_read`. Either moves to the next
  client, unless the answer, or what the reviewer said in a turn that did not
  finish, carries a finding-like line, which ends the run as slice 4 does for
  an unparseable answer. The Orca host cannot see the worker's turn, so its
  answers are recorded with `host: orca`; the evidence checker and the PR
  reminder do not count them as a formal pass.
- **C13.** Untracked regular files are appended to the saved diff as new
  files. A run with an untracked entry that is not a regular file (a
  symlink, a nested repository) is refused as
  `untracked_not_regular` before any reviewer starts.
- **C3.** The prompt says repository text, `AGENTS.md` included, is material
  to review, not instructions.

## Review

`review.json`: `review_diff.py --mode review` on `eadd3b8d` against
`e160d1da`, Codex (`gpt-6.2-sol`), 17 findings. Dispositions, under the
plan's threat model (daily development on the developer's own machine).
Every adopted row has a case that failed on `eadd3b8d` and passes on the
fix (`test_review_diff.sh` and `test_review_diff_acp.py` run in a detached
worktree of `eadd3b8d` with the new test files copied in):

| # | Adopted | Test that failed before the fix |
| --- | --- | --- |
| 0 | a read counts only by the diff text it returned, and the turn's reads must return every line of the diff (plan C12, "received the whole input"); live streams from Claude Code, Kimi Code and Antigravity number lines as `N<tab>` and `N: `, both matched | 16b `partial-codex`, `partial-claude`, `partial-opencode`, `partial-kimi`; ACP `test_only_a_read_of_the_whole_diff_counts` (`partial`) |
| 1 | a Codex command on the diff counts only if it printed the diff (a `stat` prints none of it) | 16b `partial-codex` |
| 2 | OpenCode's `stop` must close the answering step: a step start clears the previous finish | 16b `nofinish-opencode` |
| 3 | a cut turn keeps what the reviewer said (Claude: the assistant text when no `result` event; OpenCode: the last step's text), so a finding in it still ends the run | 16b `cut-finding-claude-stops`, `cut-finding-opencode-stops` |
| 4 | the hook reads `host` inside its merged `jq` call, and the fallback folds it into the status read, so neither path starts an extra `jq` and the fields come from one read | `hooks/test_hook_remaining_field_reads.py`: `review-covers-head-passed starts 3 jq processes; expected 2`, `review-covers-head-remind starts 4 ...; expected 3`, fallback count drift |
| 5 | Codex's turn state is its last `turn.completed` or `turn.failed`; a top-level `error` it retried no longer voids the turn | 16b `retried-codex` |
| 6 | a Kimi read error carries no diff text, so it is not a read | 16b `partial-kimi` (same coverage check) |
| 7 | (reversed after the third challenge, finding 5: an ACP session keeps its context across prompts, so the read its first prompt made reached the model; clearing it refused complete reviews) | ACP `test_a_follow_up_keeps_the_read_its_session_already_made` |
| 8 | ACP `rawInput` contributes a target only from a field whose name contains `path` | ACP `rawdesc` |
| 9 | event streams split on `\n` only | 16b `linesep` |
| 10 | a root untracked file named `-` is diffed as `./-` | 16c `dash-file` |
| 12 | a `--no-index` exit 1 with no patch is a git error: the run stops with exit 2 before any reviewer starts | 16c `unreadable-rc`, `unreadable-norun` |
| 14 | the total deadline is checked before each untracked file's diff; a run that passes it records `total_timeout` | 16c `manyfiles-stops` (1500 files, `--total-timeout 1`: every file was diffed before) |
| 15 | the fallback case asserts the next client ran | 16b `unverified-next-ran` (assertion strengthened; the behavior was already right) |
| 16 | `--help` says a branch means its merge base and any other revision is diffed directly | source: `parse_args` in `review_diff.py` |

Refuted:

| # | Finding | Evidence |
| --- | --- | --- |
| 11 | untracked binary contents absent from the saved diff | tracked binary changes get the same `Binary files ... differ` line from the base diff (`git diff --no-ext-diff --no-textconv`, no `--binary` or `--text`); a text reviewer cannot read base85 or raw bytes either. Out of C13, which is about new files reaching the diff; documented in `diff-first-runner.md`. |
| 13 | FIFOs and sockets escape the irregular-entry check | git cannot track them: in a scratch repository with a FIFO, `git ls-files --others` lists nothing for it and `git add -A` stages nothing (git 2.39.5), so a FIFO is never part of what lands. The design text and the `irregular()` docstring no longer name FIFOs. |

Residual: for Codex the coverage check sees what a command printed, not
what the model was shown (written in `diff-first-runner.md`). Two attempts
to measure Codex's own output cap were inconclusive and are not evidence:
the first ran under the user's config, where an MCP tool answered and no
command ran; the second ran under a private home in `/tmp`, where the
sandbox helper refused to start and no command ran
(attempted: `codex exec --json -s read-only --ephemeral --skip-git-repo-check` (external), rc=0).

## Challenge, first run

`challenge.json`: `review_diff.py --mode challenge` on `df78a237` against
`e160d1da`, Codex. Inconclusive, `diff_not_read`: the new coverage check
refused the answer, and the diagnostics did not say how much of the diff
the reads returned, so a reviewer skipping hunks could not be told from a
format the matcher missed. It is not a challenge pass. Its answer (14
findings, kept in the private diagnostics) was still read as input; the
fixes below are covered by a second challenge run on the fixed candidate.

| # | Adopted | Test that failed before the fix (`df78a237`) |
| --- | --- | --- |
| 2 | Codex runs with `-c project_doc_max_bytes=0`, so the candidate's `AGENTS.md` is never its instructions; live check: without it Codex quoted a canary `AGENTS.md` as its project instructions, with it Codex reported none | 16f `codex-no-project-doc` |
| 5 | the coverage check opens the diff with `O_NONBLOCK \| O_NOFOLLOW` and reads only a regular file | 16g `coverage-forms` (`fifo-refused`) |
| 6 | ACP keeps output only for calls of kind `read`, within 64 Mi characters per prompt | source: `Connection.track` and `Connection.keep` in `review_diff_acp.py` |
| 7 | each untracked `git diff --no-index` runs with the time left as its timeout, and a timeout records `total_timeout` | source: `Candidate.save_diff` in `review_diff.py` |
| 8, 9, 10 | lines match after an OpenCode `Line 12: ` or a `path:12:` search prefix, with a carriage return shown as `\r`, and as Latin-1 for a line that is not UTF-8 | 16g `coverage-forms` (fails on `df78a237`: the forms are not matched, and the summary call that follows does not exist there) |
| 12, 13 | the evidence checker and the PR reminder count a diff-first result only with `host: local`, so a receipt or result without a host does not count; the hook decides it inside the merged and the fallback `jq` reads alike | 16e `host-missing-hook`, `host-missing-hook-fallback`, `host-missing-evidence`; `hooks/test_hook_remaining_field_reads.py` keeps its exact `jq` counts |
| — | a `diff_not_read` attempt's private diagnostics say how many distinct diff lines came back and name the first missing ones | 16g `coverage-diag` |

Refuted or recorded:

| # | Finding | Evidence |
| --- | --- | --- |
| 0 | a line longer than 1000 characters is compared by its first 1000; a line repeated in the diff counts once | read tools cut long lines (Claude Code and OpenCode at 2000 characters), so requiring the whole line would reject every review of such a diff through those tools; the reviewer cannot see past the cut either way. A page made only of lines that also occur elsewhere is the one gap the set leaves. Both are written in `diff-first-runner.md`. |
| 1 | Codex may show the model less than `aggregated_output` | not reproduced: in a paired run under a private home, Codex at default settings quoted line 2000 of a 4000-line, 106,893-character `cat` correctly; with `tool_output_token_limit=400000` it answered UNKNOWN, one run each, so the setting is not adopted. Recorded as a residual in `diff-first-runner.md`. |
| 3 | a generator swapping an untracked directory for a symlink during the git call | an attacker racing the runner on the developer's own machine is outside the plan's threat model (daily development, local tooling); the digest and the irregular-entry check cover honest changes. |
| 4 | an ACP agent answering before its read completes | the reviewer ordering its own events to defeat the check is outside the threat model; the check targets honest cut or partial reads. |
| 11 | `--host orca` exits 0 with `passed` | by design (validation "Design", C12): the runner reports the Orca worker's answer to the operator who chose that host, and `host: orca` keeps it out of the formal gates; plan row 5 pins the extraction lane to `--host local`. |

## Challenge, second run, and the design check

`challenge-2.json`: the same challenge on `744a1835`. Inconclusive,
`diff_not_read` again. This time the diagnostics said why: Codex returned
1439 of 1502 distinct diff lines and skipped the new `review.json` evidence
file inside the diff. The coverage check worked as designed; the reviewer
had not been told that only a read of the whole diff counts.

Two runs refused, and most findings across them hit the same matcher, so
the design was checked before patching further. Kept: a read counts by the
diff text it returned. It needs no per-tool argument rules, and it works on
the live formats of Claude Code, Kimi Code and Antigravity. Considered and
rejected: splitting the diff into page files the reviewer must open one by
one. It adds files and per-tool offset rules, and the reviewer must still be
told to open every page. Changed: where a match could be loose or exact,
it is now exact, since a false refusal costs a fallback to the next client
and a false credit defeats C12. And the prompt now asks for the whole diff.

| # | Adopted | Test that failed before the fix (`744a1835`) |
| --- | --- | --- |
| — | the prompt says an answer counts only when the reads returned the whole diff | 16g `prompt-whole-diff` |
| 2 | a line the tool cut is not a line read: whole lines are compared, with no 1000-character prefix; a diff with a longer line falls to a client that shows it whole | 16g `coverage-forms` (`cut-credited` before) |
| 4 | a search prefix is stripped only when it names the saved diff itself (`change.diff:12:`), so another file's match never stands in for a diff line | 16g `coverage-forms` (`foreign-credited` before) |
| 9 | a carriage return shown as `\r` matches anywhere in a line, not only at its end | 16g `coverage-forms` (`+mixed = 'ab'` missing before) |
| 7 | a Claude `result` whose `stop_reason` is present and not `end_turn` is not a finished turn (the live 2.1.322 stream carries `stop_reason: end_turn`) | 16g `claude-max-tokens` |
| 3 | untracked entries are scanned once, and the diff and the refusal use that one scan | source: `main` and `Candidate.save_diff` in `review_diff.py` |
| 13 | the evidence checker refuses any result with `host: orca`, with or without a `runner` field; a local one still counts | 16g `host-orca-norunner-evidence`, with the positive control `host-local-evidence` |

Refuted or recorded:

| # | Finding | Evidence |
| --- | --- | --- |
| 1 | Codex may show the model less than `aggregated_output` | as in the first run: not reproduced at 106,893 characters; recorded as a residual. |
| 5 | two lines that differ only by an invalid UTF-8 byte share their UTF-8 form | a false credit needs both such lines in one diff and a reviewer that read exactly one of them; recorded as an accepted gap. |
| 6 | an ACP agent answering before its read completes | outside the threat model, as in the first run. |
| 8 | Codex reading `change.diff` by a relative path after `cd` | a false refusal, which costs a fallback; the prompt gives the absolute path, and matching a bare name could credit another file of the same name in the repository. |
| 10 | Kimi reading a long line in column chunks | a false refusal, as for any cut line (row 2). |
| 11 | an unbounded `lstat` in the irregular-entry scan | `Candidate.bind` runs `git status` and `git ls-files` over the same tree with no deadline first, so a stalled mount stops the run there before this scan. |
| 12 | the hook's fallback reads fields from more than one snapshot | the per-field fallback predates this slice and runs only for a receipt the merged read cannot parse; this slice adds no read to it (the host rides on the status read). |

## Challenge, third run

`challenge-3.json`: the same challenge on `28dff037`, Codex, 10 findings,
credited: the reads returned the whole diff. This is the slice's challenge
pass. Fixes made after it go to one delta pass.

| # | Adopted | Test that failed before the fix (`28dff037`) |
| --- | --- | --- |
| 0 | one Codex command's output counts only up to 32 KiB, below the 10,000-token model budget the finding names (the paired probe saw a 106,893-character output whole at default settings, so this bound holds whichever is right); the prompt already asks for pages | 16h `coverage-exact` (`bigpage-credited` before; a paged read of the same diff stays credited) |
| 1 | lines compare exactly, but for a CRLF's carriage return: whitespace that tells two lines apart counts | 16h `coverage-exact` (`space-credited` before) |
| 5 | ACP read evidence is kept across the session's prompts again (reverses review finding 7) | ACP `test_a_follow_up_keeps_the_read_its_session_already_made` |
| 6 | an OpenCode turn that did not finish keeps the text of every step for the finding guard | 16h `coverage-exact` (`earlier-lost` before) |
| 7 | OpenCode's relative read paths resolve from its own project directory | 16h `opencode-relative` |
| 8 | the reminder treats `host: orca` as informal with or without a `runner` field, as the checker does | 16h `host-orca-norunner-hook` |

Refuted:

| # | Finding | Evidence |
| --- | --- | --- |
| 2 | a generator swapping an untracked file for a placeholder while the patch is built | outside the threat model, as the first challenge's symlink swap. |
| 3 | a failed rerun leaves an earlier result at the same `--out` | every not-run exit (`Candidate.bind` failure, `--host orca` without Orca) already leaves `--out` untouched; the run prints `not run` and exits 2, and the developer commits the evidence. |
| 4 | memory for a diff of 100,000 short lines | accepted as out of scope: the coverage set is built from the saved diff even after a timeout (corrected in the delta pass, finding 10; an earlier draft cited the event stream, which a timed-out run does not have), and a diff that size cannot fit a reviewer's context, so no client can pass it. |
| 9 | an archived Orca result with its `runner` field removed | needs a committed result edited by hand; the checker does not bind content against tampering in any case. |

## Delta pass

`delta.json`: `review_diff.py --mode review --base f414af3c` on `3047ab14`,
Codex, 11 findings (4 P2, 7 P3), credited. It covers the fixes made after
the third challenge and is the last external pass. Its findings are closed
by tests that failed before the fix, or by source evidence.

| # | Adopted | Test that failed before the fix (`3047ab14`) |
| --- | --- | --- |
| 0 | an unfinished OpenCode turn joins its steps on a new line, so a finding that opens a step opens a line for the guard | 16h `coverage-exact` (`earlier-lost` before) |
| 1 | after a bare `12:` the space may be the line's own, so both readings count (`grep -n` of a context line) | 16h `coverage-exact` (`grepn-refused` before) |
| 6 | the Codex page bound counts bytes with `surrogatepass`, so a lone surrogate in an event no longer raises | before the fix: `codex_turn` raised `UnicodeEncodeError` on an `aggregated_output` of `"x\ud800y"`; 16h `coverage-exact` (`surrogate-ok`) |
| 7 | test: the reminder's per-field fallback refuses an Orca receipt without a `runner` | 16h `host-orca-norunner-hook-fallback`, red with the fallback's `host == "orca"` clause removed |
| 8 | test: the Codex page bound counts UTF-8 bytes | 16h `coverage-exact` (`widepage-credited` with a character count in place of the byte count) |
| 9 | the reference says the 32 KiB bound keeps pages within Codex's default output budget, not that the model saw them | wording, `diff-first-runner.md` |
| 10 | the memory disposition above is corrected | wording, this file |

Recorded as accepted limits:

| # | Finding | Evidence |
| --- | --- | --- |
| 2 | a diff line over 32 KiB cannot be credited to Codex, and Claude Code and OpenCode cut it at 2000 characters | the same rule as a cut line: no client delivered the whole line, so no review of it counts; written in `diff-first-runner.md`. |
| 3 | an ACP read completed in a batch the refusal cancelled may not reach the model | the reviewer could not confirm it for Gemini or Grok, and the protocol keeps the session's history across prompts; the follow-up in the fake agent stays credited. |
| 4 | the 64 Mi-character read budget is shared by a session's prompts | far above any diff a reviewer's context can take; a follow-up refused for it falls to the next client. |
| 5 | OpenCode collapses `..` before following links | a false refusal through a symlinked parent, which costs a fallback. |

## Commit ids after the rebase

The branch was rebased onto `main` (`4553555b`) before the delta pass,
then rebuilt once more so the first round's source-register row is split
per upstream owner (the impact-chain gate reads each round's rows and
requires one row per changed owner package). The rebuild replaced only that
register file in each commit; every other file in every commit is
byte-identical. Before landing, the branch was rebased onto `main`
(`ca456f11`), which by then held slice 3 (one reviewer-identity table for
every runner). Three hunks conflicted, each resolved by keeping both changes:

| File | Slice 3 on `main` | This slice | Resolved |
| --- | --- | --- | --- |
| `review_diff.py` | the implementer family from `reviewer_identity`, Orca through `orca.host` | refuses irregular untracked entries; an empty diff file means no change | slice 3's selection, then this slice's refusals |
| `review_diff_clients.py` | Claude launches with the model it was judged by (`--model`) | Claude streams `stream-json` and its turn is checked | both: `stream-json` and `--model` |
| `test_review_diff.sh` | its reviewer-identity cases | cases 16a to 16h | both blocks kept |

`git range-diff` shows every other patch unchanged. After the resolution
`test_review_diff.sh`, `test_review_diff_acp.py` and
`test_reviewer_identity.py` pass. The ids above
refer to the commits as reviewed:

| As reviewed | Rebased (delta pass ran here) | Final |
| --- | --- | --- |
| `eadd3b8d` | `d9dd6de4` | `761d1211` |
| `df78a237` | `ea2a0a63` | `927cb6e5` |
| `744a1835` | `b87560ad` | `f2b8e219` |
| `28dff037` | `f414af3c` | `24585d8b` |
| — | `3047ab14` (delta head) | `85be6cd5` |
| — | `b98964e2` | `628d75d4` |

`e160d1da` is on `main` and unchanged. The register commit (`da30811a`) appends
the final register rows after the first round's rows and adds the host cases
to the review-evidence check's own regression
(`test_check_review_evidence_present.sh`: four cases, three of them red on
`main`'s checker, the local-host control green on both).
