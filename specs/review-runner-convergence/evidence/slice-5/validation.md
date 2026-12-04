# Slice 5 validation

Slice 5 of `../../plan.md`, planned in `../../slice-5.md`: the extraction
review wrapper on the diff-first runner.

## Plan review

`plan-review.json`: `review_diff.py --mode review` on `d1c0a923` against
`92fe153c`, Codex (`gpt-6.2-sol`), 19 findings (14 P2, 5 P3), 4 min 10 s.
Dispositions follow the plan's threat model (daily development on the
developer's own machine).

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | PR #241's change was 196 KB before its review records; the merge only crosses 200 KB with them | adopted: measured, the non-evidence part is 164,192 bytes. The live candidate is now `d665786c` against `16bcb6d7` (PR #249's code), 477,745 bytes with no review results in the tree, reviewed only in partitions back then |
| 1 | the historical implementer family is unverified | adopted: PR #249's own validation records implementer family `gemini`; the live passes use it |
| 2 | live results committed under `evidence/` would count as this branch's review | adopted: the raw results stay in the scratch directory; `validation.md` records each pass's conclusion and result hash |
| 3 | the live commands are incomplete | adopted: both commands are written out, with `--cwd`, `--intent`, the challenge `--focus` and `--out` outside the checkout |
| 4 | the runner skips `Claude` and silently drops typos that the controller refuses | adopted: `review_diff.py --client-order` trims and lower-cases entries and refuses an empty list, an empty entry, a duplicate or an unknown client (A16), for every caller |
| 5 | A6 can pass on an unrelated inconclusive result | adopted: A6 asserts the reason and the skip, and covers a listed client failing at runtime, a two-client order and an empty order, each with an unlisted reviewer installed |
| 6 | an unfocused challenge would be credited | adopted: the wrapper refuses a challenge whose last `--focus` is missing or blank (A15) |
| 7 | callers get no replacement for the stage and risk concerns | adopted: the caller text says what `--intent` and the challenge `--focus` must name, including the gate-fireability probe and the high-risk boundary (C8 puts this in the skill text) |
| 8 | `development-completion.md` still sends the extraction lane to `review_gate.sh` | adopted: in scope |
| 9 | packet-only instructions remain in the caller docs | adopted: packet binding and packet-only fallback are scoped to the controller lanes; the `code-review` entry line says the rest of that section describes `review_gate.sh` |
| 10 | a result written into `evidence/` before the challenge is part of the challenge's candidate | adopted: passes write `--out` outside the worktree; results are copied into `evidence/` after the last pass |
| 11 | A12 can pass with zero challenges or no `skills/` change | adopted: A12 commits a review and a challenge with a `skills/` change and asserts "1 review, 1 challenge" |
| 12 | nothing tests a delta pass through the new path | adopted: A14 |
| 13 | candidate binding calls Git without a timeout, so setup can outlive `--total-timeout` | recorded: runner behavior for every caller, outside this slice's scope; no stall has been observed, and a stalled local `git status` is a broken repository the developer sees |
| 14 | `--finding-dispositions-file` is not refused at the wrapper | adopted: `--fi*` refused (A4) |
| 15 | wrapper-only `--help` proves nothing about the runner | adopted: `--help` runs the runner's help after the wrapper's usage (A9) |
| 16 | exit 2 can leave no result file, or a stale one | adopted: documented; each pass gets its own `--out` (A3 covers a bad `--base`) |
| 17 | the baseline section misstates the review-plan requirement | adopted: the controller synthesizes a derived-default plan; the explicit self-review is a skill-text rule, which the caller text keeps |
| 18 | the controller profile probes must call the controller directly | adopted: they do, with the single-shot flags written out |

## RED on the baseline

The register's tests were added before the wrapper changed. On `92fe153c`
(a disposable worktree with the new `test_extraction_review_gate.sh` copied
in, run once fail-fast and once with every assertion non-fatal through a
local copy, `t_all.sh` (not committed)):

| Cases | Result on the baseline |
| --- | --- |
| A8 argv order and client-order pass-through, A9 help, A10 missing runner, the exit-status pass-through | fail: the wrapper runs the controller, which is absent in the fake tree, and exits 2 |
| A5 and A7 host and client-order refusals | fail: exit 2, but for the missing controller, not naming the option (the refusal must name the option) |
| A1–A3, A5 real runner | fail: no result file at `--out`, no prompt reached the fake reviewer; the controller printed its envelope on stdout with `mode: null` |
| A13 docs probe | fail: "dual-track hands the non-wording lane --review-plan-file" |
| A11 bad modes, the chain options of A4 | pass-existing |

`test_review_diff.sh` with case 4a (A16) on the baseline runner: every 4a
assertion failed (` Codex ` was skipped as unknown and ended inconclusive;
`codex,codex`, `codex,` and `codex,bogus` ran Codex and recorded a result);
no other case failed.

## Live acceptance, first run

Candidate `d665786c` against `16bcb6d7` (477,745-byte saved diff, 2,840
lines, 2,453 distinct), implementer family `gemini`, default client order,
through `extraction_review_gate.sh` on `6a3130ab`:

| Pass | Exit | Status | Reviewer | Elapsed | Read coverage | Result SHA-256 |
| --- | --- | --- | --- | --- | --- | --- |
| review | 2 | inconclusive, `diff_not_read` | Codex `gpt-6.2-sol` | 397 s | 1,781 of 2,453 | `3f0d2841d2bb` |
| challenge | 2 | inconclusive, `diff_not_read` | Codex `gpt-6.2-sol` | 310 s | 2,411 of 2,453 | `024d1d28ec92` |

Both answers carried findings, so the runner stopped at Codex instead of
trying another client, as C7 requires.

Diagnosis. Hypotheses: H1, pages over the Codex read bound (32,768 bytes,
`CODEX_PAGE`) were discounted; H2, reads named the diff by a relative path,
which `mentions_file` does not count; H3, Codex skipped lines. A probe,
`probe_stream.py` (not committed), ran the same challenge with `codex_turn`
wrapped to keep the event stream and the saved diff. Every read named the
diff's full path (H2 rejected). Codex first read lines 1–824 in pages of
35–54 KB, all over the bound; it then sized ~17 KB pages with `awk` and read
lines 83–2840 again. Replaying the stream through `codex_turn` gives 67
distinct lines missing, all within diff lines 2–82: the part of the first
discounted page that no counted page covered (H1 confirmed, H3 rejected as
the cause). The runner's refusal was correct; the defect is that the prompt
asked for pages without the bound a read is judged by. Fix: A17, the prompt
gives the diff's size and asks for pages of at most 16,000 bytes.

Open question for the runner (not this slice): Codex chose ~17 KB pages
itself, which suggests the model sees less than 32 KB of a command's output.
If so, a page between that size and 32 KB counts as read although the model
saw part of it. The event stream does not show what the model saw.

A17 on `6a3130ab` (the runner before the fix, new `test_review_diff.sh`
copied in): `findings-prompt-size`, `findings-prompt-page` and
`findings-prompt-cap` fail; no other case fails.

## Live acceptance, second run

The same candidate and commands, with A17 in the runner (the working tree
that became this slice's code commit):

| Pass | Exit | `mode` | Status | `host` | Reviewer, family | Elapsed | Findings | Result SHA-256 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| review | 1 | `review` | `findings` | `local` | Codex `gpt-6.2-sol`, `codex` | 328 s | 13 (1 P1, 4 P2, 8 P3) | `bc782f536a36` |
| challenge | 1 | `challenge` | `findings` | `local` | Codex `gpt-6.2-sol`, `codex` | 323 s | 9 (1 P1, 6 P2, 2 P3) | `8ecbb97fe9a4` |

Both results name `base` `16bcb6d7` and `head` `d665786c`, and were checked
directly for `mode`, `host` and `runner`. The 477,745-byte candidate got one
conclusive review and one conclusive challenge, each from one reviewer that
read the whole diff, where the packet lane had reviewed it only in
partitions. The findings concern that historical change and are not
dispositioned here.

## Review

`review.json`: `extraction_review_gate.sh --mode review` on `c4427667`
against `92fe153c`, Codex (`gpt-6.2-sol`), 18 findings (13 P2, 5 P3), 5 min
25 s. The full local lane (`make -k test`) ran green on that candidate
before the review. Each adopted row with a behavior change has a case that
fails on `c4427667` (disposable worktree, new tests copied in) and passes on
the fix; doc and test-strength rows are checked by the docs probe or the
strengthened case.

| # | Finding | Disposition | Evidence |
| --- | --- | --- | --- |
| 0 | the plan review counts as an implementation review for the evidence checker | recorded: this round also commits the implementation review and challenge; the checker counts presence only, by design (its docstring) | — |
| 1 | a focus of Unicode spaces passes as non-blank | adopted: blank is judged by Python's str.strip | `test_extraction_review_gate.sh`, the no-break-space focus case, fails on `c4427667` |
| 2 | Git preflight is not bounded by the total deadline | recorded, as plan-review finding 13: runner behavior for every caller, outside this slice | — |
| 3 | ACP clients inherit the user's hooks and MCP servers | recorded: the accepted trade-off in `skills/code-review/scripts/AGENTS.md` ("The ACP clients ... trade inherited config for a copy"); the developer's own configuration | — |
| 4 | `KIMI_BIN` outside `PATH` is not honored by the runner | recorded: runner client discovery for every caller, outside this slice; an absent Kimi is skipped, never credited | — |
| 5 | the reviewer box still promises egress approval | adopted: it says the packet controller scans for credentials and the extraction lane's runner does not | docs (`dual-track-review-gate.md`) |
| 6 | the fallback ladder omits the local host and client order | adopted: step 4 names the input and, for the extraction lane, the local host and `CODE_REVIEW_CLIENT_ORDER` | docs |
| 7 | high-risk extraction matches both entry-line rules | adopted: "the skill-extraction lane, its high-risk changes included" in `code-review/SKILL.md`; "high-risk or not" in `development-completion.md` | docs |
| 8 | `repository_contract` and plan-intent wording read as if every review has them | adopted: scoped to `review_gate.sh`; `review_diff.py` departures go in `--intent` | docs |
| 9 | the exit mapping misreads the wording-only controller's findings | adopted: each lane's exit codes stated with it | docs |
| 10 | the landing recipe omits `--mode`, `--cwd` and a pinned base | adopted | docs |
| 11 | the runner doc's `--out` example writes into `evidence/` before the challenge | adopted: keep results outside the worktree until the last pass | docs |
| 12 | a line longer than the page bound cannot be read within it | adopted: the prompt makes such a line a page of its own | `test_review_diff.sh` `findings-prompt-longline` |
| 13 | `--help --ho=orca` exits 0 | adopted: every argument is checked before help | `test_extraction_review_gate.sh` `--help --ho=orca` case fails on `c4427667` |
| 14 | the order case does not prove launch order | adopted: the fakes log their order; the case asserts `claude codex` | test strength |
| 15 | stdout's finding line is not asserted | adopted | test strength |
| 16 | the developer's Claude model variables reach the fake Claude | adopted: unset for the real-runner cases | test strength |
| 17 | the live replay block is not valid shell | adopted: written with shell variables | `slice-5.md` |

## Challenge

`challenge.json`: `extraction_review_gate.sh --mode challenge` on `c66de851`
(the review's fixes applied) against `92fe153c`, Codex (`gpt-6.2-sol`), 7
findings (5 P2, 2 P3), 4 min 24 s. Its focus named the six load-bearing
invariants of this slice and asked for a bypass of each refusal by omission
or spelling (gate-fireability).

| # | Finding | Disposition | Evidence |
| --- | --- | --- | --- |
| 0 | the plan review counts as an implementation review | recorded, as review finding 0 (it recurred): the evidence checker counts presence by design; the implementation review and challenge results are committed in this round | — |
| 1 | identical lines in two hunks count once, so the second hunk can go unread | recorded: the runner's documented coverage rule ("A line that occurs twice counts once", `diff-first-runner.md`), for every caller since slice 4b; outside this slice | — |
| 2 | a no-break-space focus passes under a C locale with Python's UTF-8 mode off | adopted: the focus is decoded as UTF-8, as the runner decodes it, before the blank check | `test_extraction_review_gate.sh` C-locale case: on `c66de851` the focus reached the runner |
| 3 | the prompt forbids the single long read a non-Codex reviewer can make | adopted: only a read of several lines over 32 KiB does not count; a longer line is its own page | prompt text checked by `findings-prompt-cap` and `findings-prompt-longline` |
| 4 | the fallback paths can pick a client out of the listed order | adopted: the alternate lane and the third-party fallback use only listed clients, in order | docs |
| 5 | a repeated `--client-order` keeps only the last value | recorded: argparse's last-wins on a direct call; the value that runs is validated, and the wrapper passes the option once after refusing the caller's | — |
| 6 | `--pri=` and `--co=` reach the runner | adopted: refused at the wrapper | `test_extraction_review_gate.sh`: both ran the fake runner on `c66de851` |

## Delta, the last external pass

`delta.json`: `extraction_review_gate.sh --mode review` on `747223ac`
against `c66de851` (the challenged commit), Codex (`gpt-6.2-sol`), 3
findings (3 P2), 1 min 54 s, with the challenge's adopted findings as open
items. No further external pass follows; each finding is dispositioned by
source evidence or with a reason.

| # | Finding | Disposition | Evidence |
| --- | --- | --- | --- |
| 0 | the prompt's read limit does not match each client's coverage rule (a 33 KB line for Codex, a 35 KB multi-line read for Claude) | recorded: the runner's coverage check decides what counts and the prompt is conservative guidance; a line over 32 KiB is already documented as unreadable for Codex ("one with a line over 32 KiB has none", `diff-first-runner.md`) | source |
| 1 | a value starting with a refused prefix (`--focus '--co ...'`) is refused | recorded: fails closed before the runner starts, with a message naming the argument; the caller rewords the value. Listed as a residual in the self-review before the review | — |
| 2 | with `CODE_REVIEW_CLIENT_ORDER` unset, the fallback rule names no client | adopted: both fallback sentences say the runner's default order applies when it is unset | `dual-track-review-gate.md` |

## Deltas after the folded candidate

The two edits made after the delta pass changed skill text, so each got a
delta pass of its own (`references/dual-track-review-gate.md`, extraction
review lane, step 4):

| Pass | Candidate | Result | Disposition |
| --- | --- | --- | --- |
| `delta2.json` | `ba912f9b` against `747223ac` | 1 finding, P1: a `CODE_REVIEW_CLIENT_ORDER` scoped to the wrapper command is unset in the shell that launches a fallback, so "the runner's default order when it is unset" could send the candidate to a client the failed pass did not list | adopted: both fallback sentences bind the fallback to the clients and order of the pass that failed |
| `delta3.json` | the fix, against `ba912f9b` | `passed`, no findings | — |

## Commits

The reviewed candidates were local commits, folded before push into one
code commit and one evidence commit:

| Pass | Candidate | Kept on |
| --- | --- | --- |
| plan review | `d1c0a923` | this branch |
| review | `c4427667` | `backup/slice5-post-review` (local) |
| challenge | `c66de851` | `backup/slice5-post-review` (local) |
| delta | `747223ac` | `backup/slice5-post-review` (local) |
| delta2 | `ba912f9b` | the first push of this branch |
| delta3 | `ba912f9b` plus the fix | `backup/slice5-pre-final-fold` (local) |

The landed code is the delta3 candidate's code. Of the edits after the first
delta pass, a rewording in `extraction-quickstart.md` (where `pass: "Run the
two passes ..."` matched the packet controller's credential scan as a
password assignment; the scan over the branch diff against `origin/main` is
empty after it) was covered by delta2, and the fallback fix by delta3.
