# Slice 5: the extraction lane on the diff-first runner

Row 5 of the slices table in [plan.md](plan.md):
`extraction_review_gate.sh` runs `review_diff.py --mode review|challenge`
instead of the packet controller, with the host fixed to local and the client
order taken from `CODE_REVIEW_CLIENT_ORDER`. Its callers, the
`skill-extraction-workflow` dual-track text and the `code-review` entry line
move to the runner's flags and exit contract.

Baseline: `92fe153c` (`main` after slices 0–4, 4b and 6).

## What the baseline does

Read on `92fe153c`:

- `extraction_review_gate.sh` refuses `--challenge-b*`, `--challenge-i*` and
  the chain options, then runs `code-review/scripts/review_gate.sh
  --review-lane extraction` with the challenge budget fixed. Every packet
  control applies: the 200,000-byte packet cap, the per-client inline limits,
  the Codex packet tool boundary, derived `skill-extraction-workflow`
  ownership, a non-empty `--focus` for a challenge, envelope on stdout with
  exit 0 for `passed` and `findings`. Without `--review-plan-file` the
  controller synthesizes a `derived-default` plan; the explicit self-review is
  a rule of the skill text, not of the parser.
- `review_diff.py` has every control the plan moves with the lane (C5–C7,
  C9, C11's receipt rule, C12, C13; slices 4, 4b, 6). Four of its behaviors
  would be wrong for this lane:
  - `--host` falls back to `$CODE_REVIEW_HOST`, so a developer who set `orca`
    for daily review would send extraction passes to Orca workers, whose
    answers carry no C12 evidence (plan, Layering). argparse accepts
    abbreviations, so `--ho=orca` selects Orca too.
  - `--client-order` defaults to `codex,claude,opencode,kimi,gemini,grok` and
    ignores `CODE_REVIEW_CLIENT_ORDER` (C1).
  - `--client-order` only strips whitespace and skips a name it does not know,
    so `Claude, codex` runs Codex first, and a typo silently drops a client;
    the packet controller lower-cases the list and refuses an empty entry, a
    duplicate or an unknown client.
  - A challenge without `--focus` runs as a generic challenge.
  - Exit 1 means findings and the result JSON is a file; stdout carries a
    one-line summary and one line per finding. A run that stops before a
    reviewer (bad `--base`, unreadable repository) exits 2 with no summary
    and no result file.
- `--help` through the wrapper exits 2 ("pass --mode review or --mode
  challenge"), although `references/validation-and-landing.md` tells callers
  to run it to prove the gate is available.

## Boundary record

| Field | Value |
| --- | --- |
| Active baseline | `plan.md` slice 5 row, Decision 1, C1, C2, C8, C10, Verification rows "integration, 5" and "live, 5"; this file; the plan review below |
| Scope | `skill-extraction-workflow/scripts/extraction_review_gate.sh` and its test; two runner changes in `review_diff.py`, for every caller, with their cases in `test_review_diff.sh`: the `--client-order` parse (normalize and refuse a malformed list) and the read-page bound in the prompt (added after the first live run, "Live acceptance"); the callers' text: `skill-extraction-workflow` `references/dual-track-review-gate.md`, `references/extraction-quickstart.md`, `references/validation-and-landing.md`; `code-review/SKILL.md` (entry line), `code-review/references/development-completion.md` (the entry-point sentence), `code-review/references/staged-review-contract.md` (the paragraph that says the wrapper selects the controller's extraction lane), `code-review/references/diff-first-runner.md` (a caller note and the client-order rule); one source-register row |
| Out of scope | `review_gate.py` code. The controller's `--review-lane extraction` loses its only caller and stays until slice 9 reorganizes what remains of the controller; its probes in `test_extraction_review_gate.sh` call the controller directly. The wording-only lane (generic controller, proof file) is unchanged. The runner's other behavior, including Git timeouts during candidate binding (plan review finding 13). Slices 7, 8, 9 |
| Implementation owner | `terminal-cli-dev` (loaded) for the wrapper's flags, help, stdout/stderr and exit codes; `python-service-dev` for the `--client-order` parse in `review_diff.py` |
| Delegation | single slice: the docs restate the wrapper's contract and must match it, so nothing is independent; no `multi-agent-delegation` decision owed |
| Visible UI | no rendered or interactive surface. The command contract below is the terminal record (`terminal-cli-dev`), checked by transcripts in the test |
| Risk tags (`feature-risk-router`, loaded) | `shared-gate`: the wrapper is how every non-wording extraction gets its review and challenge, and the evidence checker credits what it writes; review, challenge and delta before push. `security-review` change arm: the extraction reviewer now reads the checkout instead of a packet; that trust-boundary change was decided in `plan.md` (C2, Threat model) and reviewed there, and this slice applies it without widening it (host fixed local, Orca refused). `external-integration`: reviewer CLIs, faked in tests, run live in the acceptance below |
| Test-case first | register below, RED on `92fe153c` before the wrapper changes |
| Artifact class | `gate implementation` (the wrapper, the client-order parse) and `spec/plan` (skill text) |

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Stop extraction review and challenge passes from ending without a verdict for packet-lane reasons (packet cap, inline limits, Codex tool boundary) and stop large extraction changes from being reviewed only in partitions, without letting the lane inherit a daily-review default (Orca host, unlisted clients, an unfocused challenge) |
| Scope | The extraction wrapper, the client-order parse it relies on, and the `skill-extraction-workflow` and `code-review` text that tells a caller how to run it. Out: other skills, routing `description`s (unchanged), the wording-only lane, the controller's code. The program's slice table is the watermark |
| Depth | generator/tooling change, with the caller docs it drives |
| Result classification | failure/correction: `plan.md` "Current state" records packet-cap partitions (33 records across 12 specs), Codex tool-boundary stops (11 across 10) and a challenge where every client timed out, most of them in extraction rounds |
| Matching analysis | cause: the extraction lane rides the packet controller, whose limits exist only because its reviewer may see nothing but the packet. Prevention: run the lane on the runner without a packet (Decision 1), now that it carries the controls that keep a verdict honest; pin the lane's own choices (host, client order, single shot, a focused challenge) in the wrapper so a daily-review default cannot leak in |
| Failure mode | a weak move would let `CODE_REVIEW_HOST=orca` or `--ho=orca` run the lane on Orca, run a client the developer did not list or in another order, report a challenge whose prompt was the review brief or had no focus, feed the review's result to the challenge through the candidate, or leave the docs telling callers to pass `--review-plan-file`, which the runner refuses |
| Lifecycle impact | implementation verification of every non-wording shared-skill change; onboarding (the dual-track runbook). Product intent, design, launch: unaffected |
| Evidence plan | produced artifacts first: `plan.md`, `slice-3.md`, `slice-6.md` and `evidence/slice-6/`. Then the wrapper, its test and the caller docs on `92fe153c` (read for this plan); `review_diff.py` argument parsing and selection; the independent plan review; the live run below |
| Completion standard | register green with RED recorded; `make test`, `make eval-routing`, `regression-heavy`; review, challenge and delta under `evidence/slice-5/`; the live acceptance below |

Target-output map:

- `updated`: `extraction_review_gate.sh` and `test_extraction_review_gate.sh`;
  `review_diff.py` (`--client-order`) and `test_review_diff.sh`;
  `dual-track-review-gate.md`, `extraction-quickstart.md`,
  `validation-and-landing.md`; `code-review/SKILL.md` entry line,
  `development-completion.md`, `staged-review-contract.md`,
  `diff-first-runner.md`; the source register.
- `unchanged`: `skill-extraction-workflow/SKILL.md` (it says "a single-shot
  `scripts/extraction_review_gate.sh` call", still true);
  `dual-track-debug-prompts.md` (points at the wrapper and the client
  adapters, still true); `check_review_evidence_present.py` (reads schema-3
  results, which the runner writes); routing `description`s.

## Command contract

`extraction_review_gate.sh --mode review|challenge [runner arguments]`

| Input | Behavior |
| --- | --- |
| `--mode review` or `--mode challenge` (also `--mode=VALUE`) | required; anything else, or none, exits 2 with `extraction_review_gate_error:` on stderr, runner not started |
| `--mode challenge` | needs a `--focus` (any spelling the runner accepts: `--focus X`, `--focus=X`, an abbreviation) whose last value is not blank; otherwise exit 2, runner not started |
| `-h`, `--help` | prints the wrapper's usage and fixed choices on stdout, then runs `review_diff.py --help`; exit 0 only when the runner and its sibling modules load, else the runner's exit 2 |
| a chain or completion option (`--challenge-b*`, `--challenge-i*`, `--review-c*`, `--review-l*`, `--au*`, `--prio*`, `--pre*`, `--com*`, `--fi*`) | exit 2 naming the option, runner not started |
| any argument starting `--ho` | exit 2 naming it: the lane runs reviewers locally |
| any argument starting `--cl` | exit 2 naming it: the lane's client order is `CODE_REVIEW_CLIENT_ORDER` |
| everything else | passed to `review_diff.py` unchanged, so `--cwd`, `--intent`, `--implementer-family`, `--base`, `--focus`, `--timeout`, `--total-timeout`, `--out`, `--watch` keep the runner's meaning and an unknown flag (`--review-plan-file`, `--diff-file`, `--paths`, `--stage`) is the runner's usage error, exit 2 |

The runner is started as
`python3 review_diff.py <caller arguments> --host local [--client-order "$CODE_REVIEW_CLIENT_ORDER"]`,
the fixed values last so that even an argument the wrapper did not foresee
cannot override them. `--client-order` is added only when the variable is
set; unset, the runner's default order applies (C1: the variable records the
developer's choice; no variable is no choice).

The runner's `--client-order` parse changes for every caller: entries are
trimmed and lower-cased, and an empty list, an empty entry, a duplicate or a
client the runner does not have is a usage error (exit 2) before any
reviewer starts. So `Claude, codex` tries Claude first, and a typo never
silently drops a client the developer listed. Within a valid list the
runner tries only the listed clients, in order.

Output and exit are the runner's: stdout is one JSON summary line (`status`,
`reason_code`, `result` path, `reviewer`, `elapsed_seconds`) and one line per
finding; progress goes to stderr; the result envelope (schema 3, `mode`,
`runner: review_diff`, `host: local`, `base`) is the file named by `--out`,
else under the Git directory. Exit 0 is `passed`, 1 is `findings`, 2 is
anything that is not a verdict. Exit 2 may come with no summary line and no
result file (a usage error, a bad `--base`, a wrapper refusal), so a caller
gives each pass its own `--out` path and never reads a file an earlier pass
left there.

## Caller text

What changes in each caller, and nothing else:

- `dual-track-review-gate.md`:
  - "Primary Reviewer Unavailable" step 1: the self-review is persisted
    before the pass; the non-wording pass runs the wrapper with `--intent`,
    `--implementer-family` and, for a challenge, `--focus`; the
    `--review-plan-file` and the Claude host rerun stay with the wording-only
    (controller) lane.
  - "Run the two passes single-shot": the wrapper runs the diff-first runner
    with the host fixed local and the order from `CODE_REVIEW_CLIENT_ORDER`,
    refuses chain, completion, host and client-order flags and an unfocused
    challenge; the exit contract; each pass writes `--out` outside the
    worktree (untracked files are part of the reviewed change, so a result
    written into the round's `evidence/` before the challenge would show the
    review's findings to the challenge), and the results are copied into
    `evidence/` after the last pass.
  - What the passes must cover (C8): the `--intent` quotes the requester and
    names the round's acceptance; the challenge `--focus` names the
    load-bearing invariants from the self-audit, and for a rule, gate, status
    or verdict change the gate-fireability probe (item 9); a `shared-gate` or
    other high-risk round names the boundary the controller's stage profile
    would have required.
  - "Compose the packet": for the extraction lane the reviewer reads the
    checkout, so the inclusion list is named in `--focus` or `--intent` (or
    committed as a file in the checkout) rather than packed (C10). Packet
    binding and packet-only fallback rules apply to the controller lanes.
  - The "caller owns these checks" sentence names both runners.
  - The extraction lane section: step 3 records each pass's result file;
    step 5's delta pass is the wrapper with `--base <reviewed commit>` and the
    finding in `--focus`, for any delta, since the runner derives no
    ownership (C8) and so no longer refuses a delta without a file this skill
    owns; the generic-controller detour is removed.
- `extraction-quickstart.md` 3e: the review-plan and packet/profile-binding
  wording applies to the wording-only lane; the non-wording pass names its
  evidence (conclusive status, reviewer and family, `mode` equal to the pass,
  `host: local`) and exit codes.
- `validation-and-landing.md` "Bounded Independent Review Packet": the
  non-wording path has no packet; the reviewer reads the candidate with the
  diff the runner saves; `--help` now proves the wrapper and the runner load.
- `code-review/SKILL.md` entry line: the skill-extraction lane runs
  `review_diff.py` through its wrapper; high-risk work and complete mode use
  `review_gate.sh`, which the rest of that section describes.
- `development-completion.md`: the same split in its entry-point sentence.
- `staged-review-contract.md`: the wrapper no longer selects
  `--review-lane extraction`; the lane has no caller and stays until slice 9.
- `diff-first-runner.md`: the client-order rule, and one line naming the
  extraction wrapper as a caller and what it fixes.

## Acceptance and test register

RED = fails on `92fe153c`. Cases are in
`skills/skill-extraction-workflow/scripts/test_extraction_review_gate.sh`
unless named otherwise. "Real runner" cases run the wrapper against the real
`review_diff.py` in a throwaway repository with fake reviewer CLIs that record
their prompt; the others use a fake runner that records its argv.

| # | Point | Layer | Expected on baseline |
| --- | --- | --- | --- |
| A1 | `--mode review`: the result's `mode` is `review`, and the prompt the reviewer received carries the review brief and not the challenge brief (real runner) | integration | fail |
| A2 | `--mode challenge --focus F`: the result's `mode` is `challenge`, and the prompt carries the challenge brief, not the review brief, and `F` (real runner) | integration | fail |
| A3 | exit contract: a clean answer exits 0, a finding exits 1 with `"status": "findings"` on stdout's first line; neither prints the envelope on stdout; an unknown `--base` exits 2 with no result file (real runner) | integration | fail |
| A4 | every chain and completion option (including `--finding-dispositions-file` and `--fi=x`), full, abbreviated or `=VALUE`, exits 2 naming it before the runner starts | unit | fail (the completion option; the rest pass-existing) |
| A5 | `--host orca`, `--host=local`, `--ho=orca`, `--ho orca`, `--host-remediation-attempted`, and `--mode --ho=orca`, exit 2 naming the option before the runner starts; with `CODE_REVIEW_HOST=orca` in the environment the result's `host` is `local` and no Orca CLI is called (real runner) | unit, integration | fail |
| A6 | client order, real runner, with an unlisted reviewer installed in each case: `claude` alone with Claude not installed ends `no_eligible_reviewer` with Claude skipped `not_installed`; `codex` alone with Codex failing at runtime ends inconclusive; `claude,codex` with Claude failing runs Codex second; an empty list is refused before any reviewer; the unlisted reviewer never starts | integration | fail |
| A7 | `--client-order X` and `--cl X` exit 2 naming the option before the runner starts | unit | fail |
| A8 | the runner's argv ends with `--host local` and, when the variable is set, `--client-order <value>` after every caller argument; with the variable unset no `--client-order` is passed | unit | fail |
| A9 | `--help` exits 0 with the wrapper usage and the runner's help; with a runner sibling module missing it exits 2 | unit | fail |
| A10 | a missing runner exits 2 with "review_diff.py is unavailable" | unit | fail |
| A11 | a missing or unsupported mode exits 2 before the runner starts | unit | pass-existing |
| A12 | a review result and a challenge result written through the wrapper, committed under a round's `evidence/` with a `skills/` change, make `check_review_evidence_present.py` report one review and one challenge (a cross-check; A1–A3 are the direct checks) | integration | fail |
| A13 | the owner docs: each routes non-wording work through the wrapper; in a paragraph that names the wrapper, `--review-plan-file`, `--diff-file` and `--paths` appear only in a sentence about the wording-only lane or the controller; the delta pass no longer sends a delta to the generic controller; dual-track states the exit contract and where `--out` goes; the `code-review` entry line and `development-completion.md` send the extraction lane to the wrapper and `review_diff.py`; `staged-review-contract.md` no longer says the wrapper selects `--review-lane extraction` | docs probe | fail |
| A14 | a delta pass: `--base <earlier commit>` gives the reviewer only the later change, in a file the extraction skill does not own, and the result records that base (real runner) | integration | fail |
| A15 | a challenge with no `--focus`, `--focus ""`, `--focus "  "` or `--focus=` exits 2 before the runner starts; `--fo X` and `--focus=X` are accepted | unit | fail |
| A16 | `review_diff.py --client-order`: ` Codex ` runs Codex; `codex,codex`, `codex,`, `""` and `codex,bogus` exit 2 before any reviewer starts | unit (`test_review_diff.sh`) | fail |
| A17 | the prompt gives the saved diff's size in bytes and lines, asks for pages of at most 16000 bytes and says a read over 32768 bytes does not count | unit (`test_review_diff.sh`, case 1) | fail |

The controller probes now in this test (the extraction lane through
`review_gate.sh` directly for build, release and shared-gate, the ownership
refusal, the staged risk guard) stay, pointed at the controller with the
single-shot flags written out: they test controller code this slice keeps.

Test layers:

| Layer | Decision | Command | Reason |
| --- | --- | --- | --- |
| unit | add, run | `bash skills/skill-extraction-workflow/scripts/test_extraction_review_gate.sh`, `bash skills/code-review/scripts/test_review_diff.sh` | argv handling with a fake runner; the client-order parse |
| integration/contract | add, run | the real-runner cases; `make test` (all three lanes) | the wrapper→runner→fake client path; `check_review_evidence_present.py` and the PR reminder read what the runner writes |
| E2E/host smoke | run | the live acceptance below; this slice's own review, challenge and delta through the new wrapper | real reviewer CLIs |
| manual/exploratory | not applicable | — | no interactive surface |

## Live acceptance

The plan's live row: one extraction review and one challenge through the new
path on a real candidate over 200 KB.

The candidate is the code pull request #249 landed: `d665786c` against its
base `16bcb6d7`. `git diff 16bcb6d7 d665786c` is 477,745 bytes over 33 files,
23 of them in `skill-extraction-workflow`, with no review results in the tree.
The packet lane reviewed it only in partitions (its
`specs/wp3-extraction-entrypoint-slim/evidence/validation.md`), and records
its implementer family as `gemini`.

Both passes run the wrapper from this branch on a detached worktree of
`d665786c` in the scratch directory, with the default client order, and write
their results outside that worktree and outside this branch:

```sh
SCRATCH="$(mktemp -d)"
W="$SCRATCH/live-249" && git worktree add --detach "$W" d665786c
G=skills/skill-extraction-workflow/scripts/extraction_review_gate.sh
INTENT="the pull request's stated goal"
FOCUS="its load-bearing invariants"
bash "$G" --mode review --cwd "$W" --base 16bcb6d7 --implementer-family gemini \
  --intent "$INTENT" --watch none --out "$SCRATCH/live-review.json"
bash "$G" --mode challenge --cwd "$W" --base 16bcb6d7 --implementer-family gemini \
  --intent "$INTENT" --focus "$FOCUS" --watch none --out "$SCRATCH/live-challenge.json"
```

The record, in `evidence/slice-5/validation.md`, is each pass's conclusion
(exit code, status, reviewer, model, family, elapsed time, findings count,
result SHA-256), not a disposition of that historical change's findings. The
raw results stay out of the branch, so the evidence checker cannot count
another candidate's passes as this slice's review. A pass that ends
inconclusive is recorded with its reason, rerun once when the reason is
transient, and otherwise reported as the acceptance failing.

The first run of both passes ended inconclusive, `diff_not_read`: Codex's
reads returned 1,781 and 2,411 of the diff's 2,453 distinct lines. A probe
that kept Codex's event stream (`evidence/slice-5/validation.md`) showed the
cause: the prompt asked for pages without the byte bound the runner judges a
Codex read by (32,768 bytes), so Codex paged by line count, its first pages
ran to 35–54 KB and were discounted, and its re-reads in ~17 KB pages began
at diff line 83, leaving lines 2–82 unread in any counted page. The runner
was right to refuse the answer; the prompt left the reviewer to guess the
rule. A17 fixes the prompt, and both passes run again on the fixed runner.

## Verification

Local: the test layers above, `make eval-routing`, `regression-heavy`
(`test_check_ccl_regressions.sh --heavy-only`), `check_review_evidence_present.py`
after fetching `origin/main`, the impact chain with
`CCL_SKILL_BASE_REF=origin/main`, the CI `repository-gates` run steps. CI: the
same lanes on the PR. No deploy stage.

Stop conditions: a case that can only pass by changing `review_diff.py`
beyond the client-order parse and the read-page bound; a caller doc that cannot state the new
contract without changing the wording-only lane; a live pass that is
inconclusive for a reason other than a transient one.
