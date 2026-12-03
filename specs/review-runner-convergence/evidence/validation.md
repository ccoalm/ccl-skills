# Validation

## Plan review

Runner: `review_diff.py --mode review --implementer-family claude --base HEAD~1`
on candidate `270cd93d` (the first draft). Reviewer: Codex, 5m12s. Result:
`plan-review.json`, 23 findings (8 P1, 12 P2, 3 P3).

Each finding was checked against the code before it changed the plan. Spot
checks run on `acab10ca`:

| Finding | Check | Observed |
| --- | --- | --- |
| client allowlist ignored | `grep -n CODE_REVIEW_CLIENT_ORDER` over both runners | only `review_gate.py` reads it |
| inherited Orca host | `review_diff.py` argument defaults | `args.host` falls back to `CODE_REVIEW_HOST` |
| `AGENTS.md` read in candidate | `review_diff.py` prompt text | the prompt names `AGENTS.md` files |
| diff without `--text` | `Candidate.save_diff` git call; `review_gate_packet.py` | `--text` only in the packet builder |
| merge base replaces `--base` | `Candidate` construction | `merge-base HEAD <base>` |
| exit contract | `entry()` docstring | exit 1 means recorded findings |
| total deadline | `review_gate.py` `--total-timeout` | default 2400, range 5–3600 |

Disposition: every finding's fact was confirmed and recorded in the plan
(controls C1–C11, the identity table). What each one requires depends on the
threat model, which the requester set as daily development on the developer's
own machine and accounts:

| Findings | Disposition |
| --- | --- |
| diff without `--text`, merge base replacing `--base`, empty candidate, dropped malformed answer, no total deadline, per-client prompt limits (C4–C7, C9) | adopted: slice 4, for every caller |
| wrapper parsers, explicit family set, reviewer family from its model, declared-implementer trust, parity test scope | adopted: slice 3 and the security questions |
| measurement before moving, baselines, historical Kimi record, process-bound cleanup, challenge mode checked directly, no whole-candidate confidential path | adopted |
| provider allowlist, ignored files and inherited host, candidate text addressing the reviewer, ownership and risk-profile checks, old flags and exit contract, receipt counter (C1–C3, C8, C10, C11) | recorded, not preconditions: they defend against a hostile candidate, environment or provider; C3 keeps one prompt line, C10 becomes a caller update in slice 5 |

## Plan challenge

Runner: `review_diff.py --mode challenge --implementer-family claude --base acab10ca`
on candidate `3758294e` (the plan revised for the threat model, the renamed
ACP tests and the register row). Reviewer: Codex. Result:
`plan-challenge.json`, 11 findings.

| Findings | Disposition |
| --- | --- |
| Kimi answer without proof the whole input arrived; OpenCode answer from a turn cut off at `length` | adopted as C12, slice 4 |
| unstaged new symlink listed but invisible to the reviewer | adopted as C13, slice 4 |
| inconclusive run overwriting the conclusive receipt | adopted as the receipt part of C11, slice 4 |
| absolute diagnostics path in committed result files | adopted: both result files here carry the path relative to the Git directory; the runner fix is in slice 4 |
| explicit `CODE_REVIEW_CLIENT_ORDER` ignored; inherited `CODE_REVIEW_HOST` | adopted cheaply: the variable is honored as the developer's own choice and the wrapper passes `--host local` (slice 5) |
| identity table compared the controller's implementer path with the diff-first reviewer path | adopted: the table separates implementer and reviewer rows, and the slice 3 test covers every entry point |
| this record covered only the first draft | adopted: this section records the challenge on the revised candidate |
| high-risk boundary conclusion; extra context through `--diff-file` | recorded, not preconditions: what a pass must cover stays in the skill text and `--focus`, and extra context goes in `--intent`, `--focus` or a checkout file |

## Delta review

Runner: `review_diff.py --mode review --implementer-family claude --base 3758294e`
on candidate `84823ed9` (the challenge fixes). Reviewer: Codex, 3m35s, 12
findings. This was the last external pass; its findings were settled against
the code and the plan text, not sent for another review.

| Findings | Disposition |
| --- | --- |
| C12 named only Kimi and OpenCode; OpenCode rejecting `length` but accepting a missing finish | adopted: C12 applies to every client, requires that client's success event and a read of the saved diff, and OpenCode needs a positive `stop` |
| C13 named only symlinks | adopted: every non-regular untracked entry, nested repositories included |
| a later `--ho=orca` overriding the fixed host | adopted: `--host local` goes after the caller's arguments and `--ho*` is refused |
| an explicit client list falling back to other clients | adopted: no fallback outside the list, with a test |
| a conclusive diff-first run resetting `conclusive_runs` | adopted: the count is carried forward |
| the OpenCode packet parser missing from the identity table | adopted: added to the reviewer row |
| a `<git-dir>` placeholder that does not resolve | adopted: the paths are relative to the Git directory and resolve when joined to it |
| an absolute path in earlier branch commits | adopted: the branch's commits after `acab10ca` are one commit, so no published blob carries it |
| extra context through ignored files; the high-risk concern reaching the prompt; the PR hook not checking a receipt's base | recorded, not preconditions: under the threat model extra context may live in the candidate and coverage stays in `--focus` and the skill text; the hook's base check is outside this plan |

## Layering review

The review of the layering section ran against the wrong candidate: its
working directory was a checkout of `main`, so its saved diff was the
controller split already on `main`. It is not counted as a review of the
layering. The reviewer read the plan itself, and its points on the plan were
adopted:

| Findings | Disposition |
| --- | --- |
| packet input through an adapter that can still run a shell or read outside the packet | adopted: an adapter takes over the packet lane only once it can be restricted as the wrapper is |
| staged per-concern verdict checks lost when judging is shared | adopted: they stay in the controller |
| Kimi's parser and packet server deleted with Codex; consult left without an entry point | adopted: shared pieces stay until their last user moves; consult gets a replacement first |
| Orca read evidence, model switch and teardown time | adopted: the Orca host is held to C12, model-bound identity and the total deadline, with tests |
| concurrent receipt writers losing `conclusive_runs` | adopted: slice 6 writes the receipt under one lock; slice 4 carries the count without one |
| charter excluding the wrapper replacement; wrapper size | adopted: the charter names the replacement; 197,342 bytes |

Four findings concern the controller part loading that is already on `main`
(digest of the executed part bytes, callable exports, redaction when only the
packet part is missing, the ownership check under `-OO`). They are outside
this plan and are handed to the `WP-4b` program.

## Layering review, rerun

Runner: `review_diff.py --mode review --implementer-family claude --base HEAD~1`
on candidate `bf32d606` (the layering section on the rebased branch).
Reviewer: Codex, 3m40s, 11 findings.

| Findings | Disposition |
| --- | --- |
| a local ACP client choosing the checkout | adopted: a local ACP client always runs in a scratch copy |
| Orca read evidence and answer-model provenance; Orca is its own execution path, not a host over the local transports | adopted: the Layering table says so, and an Orca answer stays opt-in for daily review and out of the extraction lane and staged chain until the worker interface gives that evidence |
| Orca teardown inside the deadline; a start that times out after creating a worker | adopted: stated, with a test row |
| packet tool violations, `native_skill_binding`, the consult exit and provenance contract and its recipes | adopted as cutover conditions, checked in each client's own PR |
| receipt race reachable once the extraction lane moves before the shared locked writer | adopted: slice 5 depends on slice 6 |
| a Codex cutover landing during the baseline measurement | adopted: slice 7 depends on slice 2 |
| no candidate-bound evidence for the layering | adopted: this section and the challenge below |

The plan stops at decisions and cutover conditions; how each adapter meets
them is left to that client's PR and its own review.

## Layering challenge

Runner: `review_diff.py --mode challenge --implementer-family claude --base d569ca8a`
on candidate `69e4b528` (the layering section with its Orca limits and
cutover conditions). Reviewer: Codex, 3m12s, 6 findings.

| Findings | Disposition |
| --- | --- |
| an opted-in Orca result counted by the evidence checker and the PR reminder | adopted: the result records the host and neither consumer counts an Orca result as a formal pass |
| new untracked files not in the saved diff | adopted: C13 saves them into the reviewed diff (slice 4b) |
| a model checked at selection but read again at launch | adopted: each path checks the model from the same config read that launches it |
| receipt race between slice 4 and slice 6 | adopted: slice 4 takes the controller's receipt lock |
| an Orca start that is never acknowledged | recorded: Orca-side expiry is a capability the Orca host needs before an Orca answer counts formally |
| evidence binding for the layering | adopted: this section |

## Self-review after six external passes

The plan drew review, challenge, delta, two layering reviews and this
challenge. The later findings were each about how a future slice meets a
cutover condition, not about the decisions. The decisions held across those
passes: single-shot lanes move to the diff-first runner once it stops
crediting uncovered or unfinished reviews; one client layer replaces the
packet wrappers client by client; an Orca answer stays out of formal review
until the worker reports its evidence. The plan therefore stops at decisions
and cutover conditions, and each slice's own review settles its mechanism.
C4 was dropped on the same pass: it defends against a hostile candidate and
costs readable patches when genuinely binary files change.

## Measurement review

Runner: `review_diff.py --mode review --implementer-family claude --base origin/main`
on candidate `58d3e58c` (the first draft of `measurement.md`). Reviewer:
Codex, 2m30s. Result: `measurement-review.json`, 14 findings (13 P2, 1 P3),
its diagnostics path rewritten relative to the Git directory as above.

Each finding was checked against the extracted data before the evidence
changed:

| Findings | Disposition |
| --- | --- |
| bounds for unknown outcomes understated; plan decision 6 stating the rates as rates over all runs | adopted: the bounds were recomputed (27.5%, 49.2%, 54.8% for review, tracked chain, extraction) and the plan names the rates as rates over recovered outcomes |
| one Bash call can hold several runs | adopted: 316 calls that start more than one runner or start one in a loop are left out |
| a file recovery bound only by time | adopted: a file also needs the run's mode and no other run naming the same path started while it ran |
| all three metrics per caller; tracked chains told apart from risk-tagged single passes; complete mode and consult out of pass counts | adopted: callers are assigned by flag in a stated order, each gets every column, and pooled figures leave out complete mode, consult and extraction |
| worktree used as the change; timing boundaries | adopted: tables say worktree, with the bias in both directions; wall time uses the Bash-call boundary for both runners and the runner's own clock is given apart |
| time parity drawn from different workloads | adopted: the rows describe each caller's traffic, and the plan no longer states a time comparison |
| reviewer failures erased; attempt-level failures | adopted: the 4 runs reviewer failures ended are named, and 16 of 1,182 captured attempts (1.4%) failed |
| a later rate rise charged to slices 4 and 4b | adopted: their cost is counted by their own reason codes |
| tool-boundary failures attributed to Codex without checking | adopted, then corrected by the challenge below: 2 are Codex's by the envelope, the rest are inferred from the client order |
| runner revisions in the window | adopted: 16 installed plugin revisions plus checkout copies, ending before the ACP and Orca clients merged |

## Measurement challenge

Runner: `review_diff.py --mode challenge --implementer-family claude --base origin/main`
on candidate `a63bce06` (the review's fixes). Reviewer: Codex, 3m35s.
Result: `measurement-challenge.json`, 11 findings (9 P2, 2 P3), its
diagnostics path rewritten as above.

| Findings | Disposition |
| --- | --- |
| attempt counts that exceed the runs | adopted: the count double-read runs whose output was captured twice; attempts are now read only up to each run's first summary line (11 of 1,072 failed) |
| a file outcome taken from a path an earlier run also wrote | adopted: a file counts only when no other run names its path; 25 outcomes became not recovered |
| tool-boundary failures credited to Codex by order alone | adopted: 2 are Codex's by the envelope; the other 12 are reported as unattributed |
| extraction calls with `--risk-tag` | refuted from the analysis: extraction is assigned by script before any flag rule; the text now says so |
| a 5-second cut that could drop real reviewer attempts | adopted: wall time leaves out only runs whose recovered outcome is a pre-reviewer refusal |
| no timing or pass counts for risk-tagged and harness calls; tracked chains grouped only by worktree | adopted: each caller has its own row, and tracked chains are also grouped by chain id |
| 83% stated for all traffic | adopted: the share is of the runs analyzed |
| new reason codes counted as cost | adopted: the cost is the runs a new code turns from a verdict into an inconclusive result |
| runs from the ACP branch before it merged | adopted: those 9 runs are left out |
| the plan's missing-outcome claim applied to every caller | adopted: the plan gives the recovered share per runner |

## Measurement delta review

Runner: `review_diff.py --mode review --implementer-family claude --base a63bce06`
on candidate `9342bc25` (the challenge's fixes), with the challenge's finding
titles as the focus. Reviewer: Codex, 3m07s. Result: `measurement-delta.json`,
11 findings (5 P2, 6 P3), its diagnostics path rewritten as above. This was
the last external pass; its findings were settled against the extracted data
and the runner code, not sent for another review.

| Findings | Disposition |
| --- | --- |
| 1,072 attempts but 1,069 outcomes; failures that ended a run | adopted: 5 attempts have no outcome line; 9 failures were followed by a later answer and 3 runs ended on a failure |
| egress refusals dropped from wall time though a reviewer may have run | adopted: only controller input and chain refusals leave wall time; egress refusals stay in |
| a shared result path written by a left-out call or under another spelling | adopted: the path check counts left-out calls and compares resolved paths; one more outcome became not recovered |
| successor chains split one change | adopted: 18 runs carry succession flags; the text says chain-id grouping counts a succession as a second chain and worktree grouping keeps it |
| packet coverage range leaving out complete mode | adopted: 12% for complete mode and 58.5% across all packet runs are stated, and the plan says "packet review runs" |
| failed attempts versus successful fallbacks | adopted: as in the first row |
| runner revision of retained runs | adopted: no installed plugin revision in the window carries the ACP runner; the 460 variable-path runs are named as unresolved |
| excluded Bash calls versus runs | adopted: the 9 left-out calls are 7 runs and 2 consults |
| which cohort holds the confirmed Codex failures | adopted: both confirmed ones are in the tracked chain, 2 of its 13 |
| the cost of new reason codes needs comparable runs | adopted: the cost is read from the result's attempt list, counting runs where an attempt that answered was refused by the new rule |
| timing for callers with many unrecorded refusals | adopted: the text says those rows compare over time only under the same recovery rules |
