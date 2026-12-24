# Evolution of `ccl-skills`: more rules in scripts, smaller entries, gaps between hosts

**Status:** written as a proposal against `main` `bc158a94`; much of it has landed since. Batches 1a, 1b and 2 and the mechanisms OE-1.2, OE-5.1 and OE-5.4 have their own folders under `specs/`, named `oe-…`, and `specs/session-merge-grants/plan.md` later replaced batch 1a. Batches 2r and 3 and the rest of batch 4 have none. The text below describes the state when it was written, except where it says otherwise. Mechanisms are numbered `OE-*` to keep them apart from earlier rounds that shrank skill entries, such as `specs/wp1-hazard-cards-and-slim`. Each batch opens its own folder under `specs/`, named `oe-…`, when it starts and is delivered with its own charter, tests and reviews.

Outside sources and how far each was checked: [evidence/external-sources.md](evidence/external-sources.md). Review findings: [evidence/plan-review.md](evidence/plan-review.md). Checks of this document: [evidence/validation.md](evidence/validation.md). Read section 9 before you start a batch.

## 1. Problems

| # | Problem | Evidence |
| --- | --- | --- |
| P1 | 10 skill entries (`SKILL.md` files) are over `24,000 B` and 7 are over `30,000 B`. `24,000 B` is Antigravity's cap for activating a skill, but it is not enforced: above it `agy plugin validate` only warns, and the content can still be read in full | Measured with `skills/skill-extraction-workflow/scripts/check-size-budget.sh`; `specs/wp1-hazard-cards-and-slim/plan.md:164` |
| P2 | Failure and error paths make up 42% of the P0/P1 review findings, and the hazard cards (short hints shown while editing) have no such class. `hooks/hazard_cards.py` does not map `nodejs-service-dev` | `specs/product-rd-usage-audit/proposal.md:67`; `hooks/hazard_cards.py:23-37` |
| P3 | In OpenCode 2.x the Stop check cannot get the final reply of the turn, so the continuation and hand-off checks have no effect there | `packages/opencode-plugin/ccl-skills.ts:982`; `skills/product-rd-workflow/references/pre-final-continuation-gate.md:112` |
| P4 | The `target-goal` of a merge authorization holds one PR number, so approving several PRs at once means authorizing each. `-h/--help` is already refused before anything is deducted and uses up no authorization; that stays | `hooks/merge-authorization-prompt.sh:180`; `hooks/guard-merge-authorization.sh:217` |
| P5 | A pipe such as `make test \| tail` hides the exit code, and `test ; git push` pushes even when the test fails | Only session records on the maintainer's machine, outside the repository. Reproduce it in the repository before implementing |
| P6 | "No second review if you only strengthened tests" relies on the implementer's own judgment. Nothing mechanical checks for deleted assertions, added `skip` or looser tolerances | `skills/code-review/references/development-completion.md:28` |
| P7 | Reviewers assume hostile outside input for purely internal calls, which leads to rounds of defensive wrapping | Only session records on the maintainer's machine. Replay it in the repository before implementing |
| P8 | The median `make test` in this repository takes 22 minutes, 28.7% of active time | `specs/daily-dev-review-budget/plan.md:59` |
| P9 | `review_gate --base <branch>` does not resolve to the merge base, and any change in the main tree during a review voids the result | `skills/code-review/scripts/review_diff.py:178-191` resolves it, `review_gate.py` does not; the maintainer's review records |

Earlier rounds already brought the Go, Python and React entries under `15,000 B` and four others under `24,000 B`. Paired evaluation found no difference, on tasks where the baseline was already at the ceiling, and rules moved to `references/` were rarely opened (`specs/wp1-hazard-cards-and-slim/evidence/validation.md`, `specs/wp2a-client-entrypoints-slim/evidence/validation.md`). The only certain benefit of a smaller entry is that Antigravity's warning goes away. There is no evidence yet that behavior improves.

## 2. Mechanisms

If "In repo" says no, first add evidence that can be reproduced in the repository (a script, a replay result or a test). Without it the mechanism does not go into a batch.

| ID | Mechanism | Problem | In repo | Main change | Acceptance |
| --- | --- | --- | --- | --- | --- |
| OE-1.1 | OpenCode reads the turn's final reply when idle | P3 | yes | First a spike, S1: compare with the OpenCode 2.4.x source and run it in an isolated `HOME`, to find out whether some API gives the final `assistant` text of the turn at idle time, in order and bound to the session. None of those tested in `specs/opencode-2-plugin/plan.md:52-60` does. If there is one, fill `last_assistant_message`. If not, keep `null` and the "not verified" wording, and fix only the early-stop branch of `hooks/host-input.py` | The S1 record has commands and output. End-to-end cases: two turns in one session use only the current reply, an overlong reply keeps its closing hand-off line, and a missing reply is reported as not verified |
| OE-1.3 | Several numbers in one merge authorization | P4 | yes | `target-goal` takes 1 to 10 numbers and keeps the current binding to repository, platform and command syntax. Each allowed merge removes its number atomically under the session lock and keeps the original expiry. The policies for deleting source branches and fast-forwarding the default branch do not change | TC-SEC-01 to 03 in section 5 |
| OE-1.4a | Guard for test pipes that hide the exit code | P5 | no | A new PreToolUse guard. A command without `\|` and `;` passes at once, without starting `jq`. Otherwise it flags test or lint commands piped to `tail/head/grep/tee` without `pipefail`, and a `;` right before `git push` or a merge command. D5 decides whether it refuses them. If the guard itself fails, the command passes. Register it on all four hosts | Positive and negative cases for every command form; the hot-path latency gate passes |
| OE-1.4b | More diagnosis in `ccl-skills doctor` | Adoption friction | no | Read-only: give the recovery command when all Codex hooks are `untrusted`; list the available review clients and their model families | One case per state in an isolated `HOME` |
| OE-2.1 | A fifth hazard card, and recognizing Node.js services | P2 | yes | `hazard_cards.py` gets a card for failure and timeout (swallowed errors, outside calls without a timeout, strings concatenated into an injection sink). Inside the repository root it reads the nearest `package.json` to tell a Node.js service, React and mobile apart, the way `hooks/skill-loading.py:275-278` reads (`O_NONBLOCK`, regular files only, `<= 32 KiB`), and refuses symlinked parent directories. After the first-edit checkpoint, which makes the agent load the owning skill, the first file in a new language gets a one-line skill hint | TC-SEC-05a; `p95 < 2 ms`, after measuring the current baseline |
| OE-2.3 | Detect weakened tests | P6 | yes | A new detector decides whether a tests-only change deletes assertions, adds `skip/xfail/only`, loosens tolerances or accepted status codes, takes tests out of collection, or changes a fixture so that an assertion is never reached. The no-second-review clause applies only if the detector can positively show that the affected tests still run and only got stronger; if it cannot tell, a review is required. The challenge checklist gains "special cases hard-coded for test input" | TC-SEC-05b; end to end, the completion flow really asks for a review once weakening is found |
| OE-3.2 | Severity depends on whether outside input can reach the code | P7 | no | Only for findings that assume hostile outside input: the reviewer must name the path by which untrusted input arrives, otherwise the finding is at most `P2`. Confirmed internal defects, such as a broken transaction or retry contract that loses data, keep their severity | Before landing, replay a sample of historical P0/P1 findings. The number of real defects among the downgraded ones must be `0`; otherwise narrow the rule and replay again |
| OE-3.4 | Friction when running reviews | P9 | yes | Apply `realpath` only to arguments that name a location, such as `--cwd` and `--out`. `--paths` stays relative to the repository, and symlinks are not expanded before protected files are read. `review_gate --base <branch>` resolves to the merge base. `review_diff.py` can review a committed candidate in a read-only snapshot tree | One regression case each. Snapshot: change a sentinel file in the live tree after freezing and before the reviewer starts; assert that the reviewer reads the frozen version, that the saved patch equals the diff of the frozen commit against the frozen base, and that a review is still owed once the live tree changes. `--base`: on a forked history, use the branch name and then the SHA of its tip, and assert that the two give the different patches expected (merge base for the branch, direct comparison for the SHA) |
| OE-4.1 | Shrink the 10 large entries | P1 | yes | Under `24,000 B` without losing an obligation (a rule the text imposes) and with `name` and `description` unchanged byte for byte. Exact formats, numeric thresholds and hard rules for follow-up turns stay in the entry; step-by-step recipes move to `references/` | `governing-chain-diff.py` shows `carrier_count == 1` for 100%: every obligation is stated in exactly one place. The ledger that lists them is committed. A check that rules still load at their trigger, like `specs/wp2b-doc-release-entrypoints-slim/evidence/verify_wp2b_firing_order.py`. No blocking item in `make eval-routing`. Going under `15,000 B` also needs a paired evaluation with at least one task whose baseline is below the ceiling, and no regression in the candidate |
| OE-4.2 | Fast lane for low-risk changes | Process overhead | no | To enter: three machine-checked conditions (control-plane check exits `0`, no hazard card hit, `<= 2` source files changed) and two the agent judges and justifies at closeout (no high-risk label, no change to a public contract). Then the plan and process are shorter; D2 decides the number of reviews | Unit tests of the entry conditions; one real small change goes through |
| OE-4.3 | Fast test lane for Markdown-only changes in this repository | P8 | yes | See D3 | See D3 |
| OE-6.1 | Rate-limit field in the paired-evaluation script | Usable evaluation | yes | Fix the rate-limit field that `skill-behavior-eval.py` cannot read | Closes the follow-up in `specs/163-paired-behavior-eval/plan.md:25-27` |

Three more mechanisms adjust process text and have evidence only in session records outside the repository, so they too need evidence in the repository before they are scheduled: OE-1.2 (a JSON ledger of acceptance items for long sessions, and handing over to a new one), OE-5.1 (a closing line for hand-offs between sessions, and conventions against sessions getting in each other's way) and OE-5.4 (closeout names unconfirmed assumptions, maps acceptance to evidence and states what was not measured). The hand-over threshold of OE-1.2 is a share of the context window, `35%` by default, and opening a new session automatically is off by default (since replaced: `specs/oe-4-long-session-handoff/plan.md` turned it on by default). OE-5.4 does not override a user's personal `handoff-style.md`.

## 3. Open decisions

Each of these would change a settled rule or a current default, so the maintainer decides. Until then, the "Default" column applies.

Settled since: **D1**, hook messages are in English and there is no language switch; **D3**, for every change and not only Markdown, `make test-affected` picks the local checks and CI runs the full suites; **D5**, the guard only warns. D2 and D4 are open.

| ID | Decision | Default until decided | Alternative | What it affects |
| --- | --- | --- | --- | --- |
| D1 | Default language of hook messages | Keep the current language and add `CCL_LOCALE=en` | English by default, `CCL_LOCALE=zh` to switch back | Every refusal and reminder that current users see; hook tests that assert Chinese text |
| D2 | External reviews in the fast lane | Keep both: a review, then a challenge, which tries to break the fixed version | One run of `review_diff.py` | The rule that every change gets a review and then a challenge |
| D3 | Move `test-code-review` out of the required local checks for Markdown-only changes and leave it to CI | Do not move it; first measure how long that shard takes | A blocking run in CI | "Verification and completion" in the root `AGENTS.md` |
| D4 | Settings that make reviews less independent or let agents do more alone | Not introduced until someone needs them | B-1 and B-2 in section 4 | The minimum independence of a review; how far an agent goes without confirmation |
| D5 | Whether the pipe guard refuses commands | It only warns | It refuses by default; `CCL_DISABLE_PIPE_GUARD=1` turns it off temporarily | Every Bash call of every agent on four hosts |

The other mechanisms change no existing contract. OE-1.3 only goes from one number to several, with the current binding and revocation rules. The merge-base resolution of OE-3.4 follows what `review_diff.py` already does.

## 4. Mechanisms waiting for demand

These serve external users we only assume; nothing in the repository shows a need. Do not build them until there is an issue, a request from an outside user or a gap in our own use:

- **B-1: isolated review by the same model family, for people with one subscription.** Its setting is read only from committed files at the merge base of the candidate and the real merge target (the target branch of the PR, not a `--base` the caller gives), and its receipts say `isolated-same-family`. A formal receipt is the saved result that proves a review took place. Everything that relies on one, such as the gate that requires a reviewer from another model family and the review reminder before a PR, must reject these. If the record of who reviewed whom is missing or inconsistent, the change counts as not reviewed. It only unblocks a user who has no reviewer; it is not equivalent to a cross-family review.
- **B-2: levels of autonomy per branch**, `Conservative`, `Balanced` (today's behavior) and `Autonomous-Dev` (only for a non-production integration branch that was configured explicitly). No level allows merging or pushing to the default branch.
- **B-3:** a GitHub Actions template in `scripts/install-gates.sh`, and framework-neutral architecture gates (dependency direction, no external calls inside a transaction, no swallowed errors, a ratchet on file length).
- **B-4:** `scripts/verify-sandbox/` for Node.js and TypeScript.
- **B-5:** a script for a separate runtime environment per worktree, and a recipe for differential tests with random sequences across repositories.
- **B-6:** local offline clustering of the corrections users make in sessions, paired evaluation on three hosts, a scan for drift in `AGENTS.md`, and ablation when the model generation changes.

## 5. Security limits and negative test cases

OE-1.3 changes what a merge authorization means, and OE-3.4 changes how review evidence is bound to a candidate. `feature-risk-router` classes both as `shared-gate`, `permission-access` and `security-review`, and OE-1.3 also as `write-finality`. Their batches need a dedicated security review. OE-2.1 and OE-2.3 are `shared-gate`.

A caller can control these inputs:

- The text of `UserPromptSubmit`. The host does not tell a `<task-notification>` from human input; see `hooks/test_merge_authorization_prompt.sh:216-225`.
- The command string an agent submits, including a `VAR=1 cmd` prefix and the arguments.
- Files in the worktree: symlinked parent directories, FIFOs and other special files, `package.json`, test files, and `refs/remotes/*`, which can be written locally.

What is trusted:

- Only human input can authorize a merge, and a new message revokes it under the rules in force at the time (`specs/session-merge-grants/plan.md` has the current ones).
- Fast-forwarding the default branch allows only the literal `origin/<default>`, which resolves a local tracking ref. An agent that rewrites that ref with `git update-ref` is outside what the guard protects against. The header of `hooks/guard-merge-authorization.sh` puts it, like a forged authorization file, in the class of deliberate bypass. This proposal does not move that limit.
- Reading repository files stops at the repository root, accepts only regular files and refuses symlinked parent directories.

The cases below are the minimum for each batch. Each starts from a valid command or input, changes one field only, and asserts what is left of the authorization or receipt. When a batch starts, its own spec derives the full set of negative cases from the invariants in section 6 and covers the known boundaries listed in [evidence/plan-review.md](evidence/plan-review.md) under "Boundaries each batch must cover":

| ID | Scenario | Expected |
| --- | --- | --- |
| TC-SEC-01 | After the existing counted authorization `批量合并 3` (allow any 3 merges) is given, a notification arrives that contains `<summary>先别合并</summary>` (do not merge yet). With `123` and `124` authorized: allow `123`, then replay `123`; send a valid command for `125`, which was never authorized; use an authorized number with another repository, another platform and an unsupported command | The counted authorization is cleared at once. The replay, `125` and the three out-of-bounds commands are refused, and the remaining number is not affected. A valid command for `124` is allowed once, and then the authorization is deleted |
| TC-SEC-02 | After part of a multi-number authorization is used: the original expiry is reached; a revoking message arrives while a number is being used (interleaved as in the current single-number regression test); two concurrent requests use the same number | The remaining numbers expire at the original time. The command in progress is refused and the remaining numbers are unusable. Only one of the concurrent requests is allowed |
| TC-SEC-03 | `--ff-only <unreviewed commit>` into the default branch; `-h/--help` | Refused. The help argument is refused and the authorization kept (this preserves current behavior) |
| TC-SEC-04 | Only if B-1 is built. An environment variable, a setting that is not merged, or one committed only on the topic branch, with a `--base` chosen by the caller, tries to enable same-family review. A same-family receipt, one without the independence mark, and one whose mark contradicts the recorded family go to every consumer of formal receipts, with a valid cross-family receipt as a control | None of them enables it. Every consumer rejects the first three receipts and accepts the control |
| TC-SEC-05a (batch 1b) | A symlinked parent directory in the worktree leads to a `package.json` outside the repository; `package.json` itself is a symlink to a regular file outside; the parent directory is replaced by a symlink between the check and the open; a FIFO in the repository is named `package.json` | Files outside the repository are never read. The FIFO neither blocks nor is read |
| TC-SEC-05b (batch 2) | A test change after the challenge deletes an assertion, adds `skip`, takes a test out of collection, or changes a fixture so that the test is collected but its assertion is never reached; plus a control that only strengthens assertions | The detector finds the first four and the completion flow asks for a review. It does not flag the control, which needs no second review |

## 6. Quality checks

| Check | Applies to | Goal and how to verify it |
| --- | --- | --- |
| Domain model | The `target-goal` authorization state | `active`, then numbers removed one by one, then deleted. Invariants: a number is allowed only once, using one does not refresh the expiry, and a revocation covers the remaining numbers. Covered by TC-SEC-01 and 02 |
| Observability | The new guard | A warning, a refusal and a pass after an internal error each print one line, and the three lines are different. `doctor` reports whether the guard is registered. No telemetry over the network |
| User experience | Messages, `doctor` output | Every refusal or warning has one line with a command that fixes it. Trigger each once in Claude Code and once in Codex |
| Performance | The PreToolUse hot path | Keep the latency and memory gate in `hooks/test_hook_field_reads.py`. Measure the current baseline of the hazard cards before deciding whether to tighten them to `p95 < 2 ms` |

## 7. Batches and verification

Every batch meets the local requirements of "Verification and completion" in the root `AGENTS.md`, as they stood when this was written:

- `make test`.
- `test_check_ccl_regressions.sh --heavy-only` when shared skill text or a validator changes.
- `npm --prefix packages/ccl-skills-npm test` and `run test:pack` when `packages/` changes.
- When `skills/` or `hooks/` changes, commit the review results to the round's `evidence/`. Before pushing, run `git fetch origin <target>` and then `check_review_evidence_present.py` with `--base origin/<target>`.

If D3 is accepted, the only exception is the Markdown-only scope it approves. The table lists what each batch needs in addition.

| Batch | Content | Also required |
| --- | --- | --- |
| 1a | OE-1.3 | TC-SEC-01 to 03 failing first, then passing; security review; cross-family review and challenge |
| 1b | Spike S1, then OE-1.1; OE-1.4a and b once the evidence is in the repository; OE-2.1 | The S1 record; the end-to-end cases of OE-1.1; TC-SEC-05a; tests on four hosts; cross-family review and challenge |
| 2 | OE-2.3, OE-3.4, OE-6.1 | TC-SEC-05b; security review of OE-3.4; cross-family review and challenge |
| 2r | OE-3.2, only on a host with access to the maintainer's session records (section 9) | Replay statistics in `evidence/`; cross-family review and challenge |
| 3 | The first 5 entries of OE-4.1, OE-4.2, and whatever D3 decides | 5 entries `< 24,000 B`; obligation ledger and load-order check |
| 4 | The other 5 entries of OE-4.1; OE-1.2, OE-5.1 and OE-5.4 once the evidence is in the repository | No entry in the repository `> 24,000 B`; net growth of `agent-context/session-start.md` `<= 0` |

Batches 1a, 1b, 2 and 2r do not depend on each other. Land them before the shrinking batches 3 and 4 if possible, to avoid conflicts in the `code-review` text. Each batch has its own worktree and PR and can be reverted alone.

## 8. Rejected alternatives

| Topic | Rejected | Why |
| --- | --- | --- |
| Getting OpenCode's final reply | Assemble it from the event stream | The stream is not ordered against tool calls and mixes the sessions of all projects (`specs/opencode-2-plugin/plan.md:200`) |
| Giving an authorization back when the merge command fails | Restore it after a non-zero exit | If the client times out, the remote may already have merged |
| Relaxing the rule on deleting source branches | Allow it if the local branch is not protected and `--sha` equals the local `HEAD` | The local branch and the source branch of the MR can have different names and different protection rules. A local check cannot prove which remote branch gets deleted |
| Fast-forwarding the default branch | Allow any commit that is an ancestor of `origin/<default>` | It allows more, and the local tracking ref can be rewritten |
| Friction at the first edit | Drop the first-edit checkpoint in repositories without `.owner-dispatch.json` | It never prompts the user, and in this repository it is the only gate that makes the agent load `skill-extraction-workflow` before the first edit |
| Subagents without `required_skills` | A mechanical hint in the dispatch hook | That check was built and removed: the hint had no effect, and refusing led to empty lists (`skills/multi-agent-delegation/SKILL.md:24`) |
| Turning on review with one subscription | An environment variable or command-line argument | An agent could set it and bypass cross-family review |

## 9. For whoever takes a batch

### Assignment and completion

- The maintainer assigns each batch, to one person or agent at a time, and decides on any reassignment. Unpushed work is pushed to its branch first, so that it is kept.
- Before starting, check for duplicates: no branch on `origin` starts with `oe-<batch>`, `gh pr list --state open` shows no PR for the batch, and no folder under `specs/` on `main` starts with `oe-<batch>`. If any of them matches or a query fails, ask the maintainer before starting.
- The branch and the spec folder of the round start with the batch number, as in `oe-1a-multi-target-merge-grants`.
- A batch is complete when its PR is merged into `main`. Its spec folder on `main`, with `evidence/`, is the record.

### Where to find the evidence

| Material | Where | Available to others |
| --- | --- | --- |
| Evidence for P1 to P4, P6 and P8, and for the `--base` difference in P9 | The files and lines named in section 1 | Yes |
| The part of P9 about changes during a review voiding the result | The maintainer's review records, outside the repository | No. Reproduce it in the repository first |
| Papers and articles | Links in [evidence/external-sources.md](evidence/external-sources.md) | Yes, they are public |
| Tools and precedents of the earlier shrinking rounds | `specs/wp1-hazard-cards-and-slim`, `specs/wp2b-doc-release-entrypoints-slim` and others | Yes |
| Historical P0/P1 findings for the OE-3.2 replay | Counted from session records on the maintainer's machine (evidence plan in `specs/product-rd-usage-audit/plan.md`); the repository has only totals | Only with access to those records. Confirm it before accepting `oe-2r`. When rebuilding the set, keep the text of each finding, its diff fragment and the human judgment, enough to check each downgrade on its own. The set may contain proprietary code, so it stays in a controlled place on the maintainer's host. The repository's `evidence/` holds only the counting script, the totals and a digest of the set. An independent reviewer with the same access works on that host, checks the digest first and then samples the downgraded findings |
| Basis for P5, P7, OE-1.2, OE-5.1 and OE-5.4 | Session statistics cited in the first draft; neither script nor results were kept | No. Add evidence in the repository first (section 2) |
| Numbers marked `[private archive]` in [evidence/external-sources.md](evidence/external-sources.md) | Not kept | No. They are not a basis for any acceptance |
