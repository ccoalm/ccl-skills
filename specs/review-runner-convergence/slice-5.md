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
  the Codex packet tool boundary, a required `--review-plan-file`, derived
  `skill-extraction-workflow` ownership, envelope on stdout with exit 0 for
  `passed` and `findings`.
- `review_diff.py` has every control the plan moves with the lane (C5–C7,
  C9, C11's receipt rule, C12, C13; slices 4, 4b, 6). Three of its defaults
  would be wrong for this lane:
  - `--host` falls back to `$CODE_REVIEW_HOST`, so a developer who set `orca`
    for daily review would send extraction passes to Orca workers, whose
    answers carry no C12 evidence (plan, Layering). argparse accepts
    abbreviations, so `--ho=orca` selects Orca too.
  - `--client-order` defaults to `codex,claude,opencode,kimi,gemini,grok` and
    ignores `CODE_REVIEW_CLIENT_ORDER` (C1).
  - Exit 1 means findings and the result JSON is a file; stdout carries a
    one-line summary and one line per finding.
- `--help` through the wrapper exits 2 ("pass --mode review or --mode
  challenge"), although `references/validation-and-landing.md` tells callers
  to run it to prove the gate is available.

## Boundary record

| Field | Value |
| --- | --- |
| Active baseline | `plan.md` slice 5 row, Decision 1, C1, C2, C8, C10, Verification rows "integration, 5" and "live, 5"; this file |
| Scope | `skill-extraction-workflow/scripts/extraction_review_gate.sh` and its test; the callers' text: `skill-extraction-workflow` `references/dual-track-review-gate.md`, `references/extraction-quickstart.md`, `references/validation-and-landing.md`; `code-review/SKILL.md` (entry line), `code-review/references/staged-review-contract.md` (the paragraph that says the wrapper selects the controller's extraction lane), `code-review/references/diff-first-runner.md` (a caller note); one source-register row |
| Out of scope | `review_diff.py` and `review_gate.py` code. The controller's `--review-lane extraction` loses its only caller and stays until slice 9 reorganizes what remains of the controller; its own tests stay in `test_review_gate.sh`. The wording-only lane (generic controller, proof file) is unchanged. Slices 7, 8, 9 |
| Implementation owner | `terminal-cli-dev` (loaded): the wrapper is a command whose flags, help, stdout/stderr and exit codes change. No Python changes |
| Delegation | single slice: the docs restate the wrapper's contract and must match it, so nothing is independent; no `multi-agent-delegation` decision owed |
| Visible UI | no rendered or interactive surface. The command contract below is the terminal record (`terminal-cli-dev`), checked by transcripts in the test |
| Risk tags (`feature-risk-router`, loaded) | `shared-gate`: the wrapper is how every non-wording extraction gets its review and challenge, and the evidence checker credits what it writes; review, challenge and delta before push. `security-review` change arm: the extraction reviewer now reads the checkout instead of a packet; that trust-boundary change was decided in `plan.md` (C2, Threat model) and reviewed there, and this slice applies it without widening it (host fixed local, Orca refused). `external-integration`: reviewer CLIs, faked in tests, run live in the acceptance below |
| Test-case first | register below, RED on `92fe153c` before the wrapper changes |
| Artifact class | `gate implementation` (the wrapper) and `spec/plan` (skill text) |

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Stop extraction review and challenge passes from ending without a verdict for packet-lane reasons (packet cap, inline limits, Codex tool boundary) and stop large extraction changes from being reviewed only in partitions, without letting the lane inherit a daily-review default (Orca host, unlisted clients) |
| Scope | The extraction wrapper, the three `skill-extraction-workflow` references and the `code-review` text that tell a caller how to run it. Out: other skills, routing `description`s (unchanged), the wording-only lane, the runners' code. The program's slice table is the watermark |
| Depth | generator/tooling change, with the caller docs it drives |
| Result classification | failure/correction: `plan.md` "Current state" records packet-cap partitions (33 records across 12 specs), Codex tool-boundary stops (11 across 10) and a challenge where every client timed out, most of them in extraction rounds |
| Matching analysis | cause: the extraction lane rides the packet controller, whose limits exist only because its reviewer may see nothing but the packet. Prevention: run the lane on the runner without a packet (Decision 1), now that it carries the controls that keep a verdict honest; pin the lane's own choices (host, client order, single shot) in the wrapper so a daily-review default cannot leak in |
| Failure mode | a weak move would let `CODE_REVIEW_HOST=orca` or `--ho=orca` run the lane on Orca, fall back to a client the developer did not list, report a challenge whose prompt was the review brief, or leave the docs telling callers to pass `--review-plan-file`, which the runner refuses |
| Lifecycle impact | implementation verification of every non-wording shared-skill change; onboarding (the dual-track runbook). Product intent, design, launch: unaffected |
| Evidence plan | produced artifacts first: `plan.md`, `slice-3.md`, `slice-6.md` and `evidence/slice-6/`. Then the wrapper, its test and the four caller docs on `92fe153c` (read for this plan); `review_diff.py` argument parsing and selection; the live run below |
| Completion standard | register green with RED recorded; `make test`, `make eval-routing`, `regression-heavy`; review, challenge and delta under `evidence/slice-5/`; the live acceptance below |

Target-output map:

- `updated`: `extraction_review_gate.sh` and `test_extraction_review_gate.sh`;
  `dual-track-review-gate.md`, `extraction-quickstart.md`,
  `validation-and-landing.md`; `code-review/SKILL.md` entry line,
  `staged-review-contract.md`, `diff-first-runner.md`; the source register.
- `unchanged`: `skill-extraction-workflow/SKILL.md` (it says "a single-shot
  `scripts/extraction_review_gate.sh` call", still true);
  `dual-track-debug-prompts.md` (points at the wrapper and the client
  adapters, still true); `check_review_evidence_present.py` (reads schema-3
  results, which the runner writes); `code-review/references/development-completion.md`
  (names the lane, not its flags); routing `description`s.

## Command contract

`extraction_review_gate.sh --mode review|challenge [runner arguments]`

| Input | Behavior |
| --- | --- |
| `--mode review` or `--mode challenge` (also `--mode=VALUE`) | required; anything else, or none, exits 2 with `extraction_review_gate_error:` on stderr, runner not started |
| `-h`, `--help` | prints the usage and the fixed choices on stdout, exit 0, runner not started |
| a chain option (`--challenge-b*`, `--challenge-i*`, `--review-c*`, `--review-l*`, `--au*`, `--prio*`, `--pre*`, `--com*`) | exit 2, runner not started (unchanged) |
| any argument starting `--ho` | exit 2: the lane runs reviewers locally |
| any argument starting `--cl` | exit 2: the lane's client order is `CODE_REVIEW_CLIENT_ORDER` |
| everything else | passed to `review_diff.py` unchanged, so `--cwd`, `--intent`, `--implementer-family`, `--base`, `--focus`, `--timeout`, `--total-timeout`, `--out`, `--watch` keep the runner's meaning and an unknown flag (`--review-plan-file`, `--diff-file`, `--paths`, `--stage`) is the runner's usage error, exit 2 |

The runner is started as
`python3 review_diff.py <caller arguments> --host local [--client-order "$CODE_REVIEW_CLIENT_ORDER"]`,
the fixed values last so that even an argument the wrapper did not foresee
cannot override them. `--client-order` is added only when the variable is set;
unset, the runner's default order applies (C1: the variable records the
developer's choice; no variable is no choice). A name the runner does not know
is skipped by its selection, so an order with no usable client ends
inconclusive and never reaches a client outside the list.

Output and exit are the runner's: stdout is one JSON summary line (`status`,
`reason_code`, `result` path, `reviewer`, `elapsed_seconds`) and one line per
finding; progress goes to stderr; the result envelope (schema 3, `mode`,
`runner: review_diff`, `host: local`) is the file named by `--out`, else under
the Git directory. Exit 0 is `passed`, 1 is `findings`, 2 is anything that is
not a verdict. The wrapper's own refusals use exit 2 and go to stderr.

## Caller text

What changes in each caller, and nothing else:

- `dual-track-review-gate.md`:
  - "Primary Reviewer Unavailable" step 1: the self-review is persisted
    before the pass and the non-wording pass runs the wrapper with
    `--intent`, `--implementer-family` and, for a challenge, `--focus`; the
    required `--review-plan-file` and the Claude host rerun stay with the
    wording-only (controller) lane.
  - "Run the two passes single-shot": the wrapper runs the diff-first runner
    with the host fixed local and the order from `CODE_REVIEW_CLIENT_ORDER`,
    and refuses chain, host and client-order flags; the exit contract.
  - "Compose the packet": for the extraction lane the reviewer reads the
    checkout, so the inclusion list is named in `--focus` or `--intent` (or
    committed as a file in the checkout) rather than packed (C10).
  - The "caller owns these checks" sentence names both runners.
  - The extraction lane section: step 3 records each pass's result file
    (`--out` into the round's `evidence/`); step 5's delta pass is the
    wrapper with `--base <reviewed commit>` and the finding in `--focus`, for
    any delta, since the runner derives no ownership (C8) and so no longer
    refuses a delta without a file this skill owns; the generic-controller
    detour is removed.
- `extraction-quickstart.md` 3e: the review-plan wording applies to the
  wording-only lane; the non-wording pass names its evidence (conclusive
  status, reviewer and family, `mode` equal to the pass, `host: local`) and
  exit codes.
- `validation-and-landing.md` "Bounded Independent Review Packet": the
  non-wording path has no packet; the reviewer reads the candidate with the
  diff the runner saves; `--help` now proves availability.
- `code-review/SKILL.md` entry line: the skill-extraction lane runs
  `review_diff.py` through its wrapper; high-risk work and complete mode use
  `review_gate.sh`.
- `staged-review-contract.md`: the wrapper no longer selects
  `--review-lane extraction`; the lane has no caller and stays until slice 9.
- `diff-first-runner.md`: one line naming the extraction wrapper as a caller
  and what it fixes.

## Acceptance and test register

RED = fails on `92fe153c`. Every case is in
`skills/skill-extraction-workflow/scripts/test_extraction_review_gate.sh`.
Cases marked "real runner" run the wrapper against the real `review_diff.py`
in a throwaway repository with fake reviewer CLIs that record their argv and
prompt; the others use a fake runner that records its argv.

| # | Point | Layer | Expected on baseline |
| --- | --- | --- | --- |
| A1 | `--mode review`: the result's `mode` is `review`, and the prompt the reviewer received carries the review brief and not the challenge brief (real runner) | integration | fail |
| A2 | `--mode challenge --focus F`: the result's `mode` is `challenge`, and the prompt carries the challenge brief, not the review brief, and `F` (real runner) | integration | fail |
| A3 | exit contract: a clean answer exits 0, a finding exits 1 with `"status": "findings"` on stdout's first line; neither prints the envelope on stdout (real runner) | integration | fail |
| A4 | every chain option, full, abbreviated or `=VALUE`, exits 2 before the runner starts | unit | pass-existing (kept, now against the runner) |
| A5 | `--host orca`, `--host=local`, `--ho=orca`, `--ho orca` and `--host-remediation-attempted` exit 2 before the runner starts; with `CODE_REVIEW_HOST=orca` in the environment the result's `host` is `local` and no Orca CLI is called (real runner) | unit, integration | fail |
| A6 | with `CODE_REVIEW_CLIENT_ORDER=claude`, Claude not installed and a working Codex installed, the run exits 2 inconclusive and Codex is never started (real runner) | integration | fail |
| A7 | `--client-order X` and `--cl X` exit 2 before the runner starts | unit | fail |
| A8 | the runner's argv ends with `--host local` and, when the variable is set, `--client-order <value>` after every caller argument; with the variable unset no `--client-order` is passed | unit | fail |
| A9 | `--help` exits 0 with the usage on stdout and the runner not started | unit | fail |
| A10 | a missing runner exits 2 with "review_diff.py is unavailable" | unit | fail |
| A11 | a missing or unsupported mode exits 2 before the runner starts | unit | pass-existing |
| A12 | the result each pass writes satisfies `check_review_evidence_present.py` when committed under a round's `evidence/` (a cross-check; A1–A3 are the direct checks) | integration | fail |
| A13 | the owner docs: each routes non-wording work through the wrapper; none tells a non-wording caller to pass `--review-plan-file`, `--diff-file` or `--paths`; the delta pass no longer sends a delta to the generic controller; the `code-review` entry line names the wrapper and `review_diff.py` for the extraction lane; `staged-review-contract.md` no longer says the wrapper selects `--review-lane extraction` | docs probe | fail |

The controller probes now in this test (the extraction lane through
`review_gate.sh` directly, the ownership refusal, the staged risk guard) stay:
they test controller code this slice keeps.

Test layers:

| Layer | Decision | Command | Reason |
| --- | --- | --- | --- |
| unit | add, run | `bash skills/skill-extraction-workflow/scripts/test_extraction_review_gate.sh` | argv handling with a fake runner |
| integration/contract | add, run | the same suite's real-runner cases; `make test` (all three lanes) | the wrapper→runner→fake client path; `check_review_evidence_present.py` and the PR reminder read what the runner writes |
| E2E/host smoke | run | the live acceptance below; this slice's own review, challenge and delta through the new wrapper | real reviewer CLIs |
| manual/exploratory | not applicable | — | no interactive surface |

## Live acceptance

The plan's live row: one extraction review and one challenge through the new
path on a real candidate over 200 KB. The candidate is the change merged by
pull request #241 (`58cd1784`, a merge into `main`): 22 files, 8 in
`skill-extraction-workflow`, `git diff 58cd1784^1 58cd1784` is 240,620 bytes,
over the packet lane's 200,000-byte cap, so the packet lane could only have
reviewed it in partitions. Each pass runs the wrapper from this branch on a
detached worktree of `58cd1784` with `--base` set to its first parent (a
commit id, diffed directly), `--implementer-family claude` and `--out` into
`evidence/slice-5/`. The record is the conclusion of each pass (status,
reviewer, family, elapsed time, findings count), not a disposition of that
historical change's findings. A pass that ends inconclusive is recorded with
its reason, rerun once when the reason is transient, and otherwise reported as
the acceptance failing.

## Verification

Local: the test layers above, `make eval-routing`, `regression-heavy`
(`test_check_ccl_regressions.sh --heavy-only`), `check_review_evidence_present.py`
after fetching `origin/main`, the impact chain with
`CCL_SKILL_BASE_REF=origin/main`, the CI `repository-gates` run steps. CI: the
same lanes on the PR. No deploy stage.

Stop conditions: a case that can only pass by changing `review_diff.py`'s
defaults for daily callers; a caller doc that cannot state the new contract
without changing the wording-only lane; a live pass that is inconclusive for a
reason other than a transient one.
