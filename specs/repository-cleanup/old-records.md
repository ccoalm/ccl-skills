# Removing records that nothing uses

## Decision

Every finished round of work leaves a folder under `specs/`. Five of the 218 folders, 37 files, are removed because nothing depends on them any more. The other 213 stay. Git history keeps the removed folders; there is no copy elsewhere in the tree. Rewriting the records that stay is separate work.

| Removed folder | Files | Why it can go |
| --- | --- | --- |
| `106-npm-0.11.0-release` | 9 | Reviews of the 0.11.0 release. Their open points concern scripts that have been deleted, and a version check that `scripts/check-release-version.py` already makes. The plan of round 107 mentions this release, but takes its figures from Git and not from this folder |
| `118-owner-dispatch-diff-config` | 6 | Reviews of a fix to the `ci` command of `owner-dispatch.sh`. That command has been removed |
| `120-writing-decisions-release` | 11 | Reviews of writing rules that have been rewritten since. Every finding was answered from the text of the rules |
| `npm-0.17.0` | 6 | Reviews of the 0.17.0 release. They ask only for proof of facts about that release |
| `session-handoff-delegation` | 5 | Plan and reviews of the rule that a session handoff is a complete takeover. The rule and its reason are in the `multi-agent-delegation` skill and the source register, and a test pins the wording |

A folder stays when at least one of these is true:

- Something that stays refers to it: a script, test, CI job, skill, guide, row of the [source register](../../skills/skill-extraction-workflow/references/source-register.md) or another record. A reference by number, name pattern or file name counts, and so does a description such as "the round evidence directory".
- It is the only record of an accepted risk, an open question, a rejected proposal or another decision about code that is still in use.
- It holds the release notes of the version now in `packages/ccl-skills-npm/package.json`.
- It could not be settled.

## How the folders were judged

Every tracked text file was searched for the path or name of each folder, and references between records were followed until nothing changed. That left 51 folders that nothing names. Of these:

- 20 are cited in another way.
- 25 hold the only record of a decision, a limit or an open question. To find them, every line and every review verdict about an accepted, rejected, deferred, open or remaining item was read and compared with the current code and guides. Items about tools that no longer exist do not count.
- [One](../handoff-progress-purpose/) holds the release notes of version 0.27.0. Notes of older versions are not needed here: the release script reads them from the tagged commit.
- Five meet none of the conditions and are removed.

A search for names alone is not enough. Three earlier versions of this list, with 46, 31 and 20 folders, still contained folders that are needed.

## Kept: cited without a path or a name

| Folder | What refers to it |
| --- | --- |
| Six of the seven folders that start with `oe-` | [The evolution plan](../oss-evolution-plan/plan.md) uses the folders with that prefix as its record of finished batches |
| [156](../156-stop-recheck-escape-terms/) | [Round 157](../157-merge-grant-consumption/plan.md) says that some of its reviews are recorded there |
| [109](../109-llm-delegation-benchmark/) | Rows of the source register name its files |
| [122, measurement records](../122-measurement-record-integrity/) and [123](../123-candidate-packet-containment/) | Rows of the source register rely on their review results |
| [127](../127-review-lane-simplify/) | A row of the source register cites it by number |
| [084](../084-review-budget-third-round/), [108](../108-defect-diagnosis-benchmark/), [112](../112-landing-round-chain/), [117](../117-round-shape-chain-evidence/) and [126](../126-gate-cost-narrowing/) | Rows of the source register only describe the round or its records, for example "the round evidence directory" or "a prior round's frozen closeout" |
| [085](../085-p1-disposition-debt/), [107](../107-landing-partition-manifest/) and [110](../110-npm-0-13-0-release/) | The plans of rounds 107 and 112 cite them by number |
| [Terminal cleanup](../terminal-cleanup/) | The plan for [automatic cleanup](../agent-auto-cleanup/plan.md) replaces part of "the previous terminal cleanup plan" |

## Kept: the only record of a decision, a limit or an open question

| Folder | What only it records |
| --- | --- |
| [Codex approval and inheritance](../122-codex-mcp-approval-and-inheritance/) | Open question: can Codex load skills or hooks from outside its private home during a review? Also why a replaced login link is reported and not repaired |
| [Decision recheck](../152-decision-recheck/) | Accepted false positive: quoted speech such as "Users often ask: should I proceed?" can trigger one extra reminder |
| [Short confirmation of a decision](../decision-recheck-confirm/) | Why three detectors were tried and dropped, and that the short reply uses up the turn's one format check |
| [Short confirmation in long sessions](../short-confirm-large-record/) | Accepted: a wrongly offered short reply costs one message |
| [Format check on hand-backs](../handoff-format-faults/) | Three accepted gaps, such as decision text after the last line passing the check |
| [Waiting for a background task](../stop-wait-named-task/) | Accepted: the check cannot tell a permanent service from a task that ends, if the reply names it as the thing it waits for |
| [Follow-up on a repair](../remediation-followup/) | Accepted: a forged request can cause one unneeded reminder. Open: only the hook's decision was tested, not how the model in a real session responds |
| [Git index at session start](../session-context-index-stability/) | Limit of the fix: other processes can still change the plugin's files. Also why a cleanup test had to be run again elsewhere: the boot time of the Linux virtual machine shifted by one second |
| [Gate portability](../154-gate-portability-and-continuation/) | Open gap: nothing checks that a plan was activated |
| [Finishing and merging](../121-delivery-continuation/) | Accepted gap: no evaluation case covers a vague request to finish, which does not authorize a merge |
| [Scope of review findings](../158-review-finding-scope/) | Accepted: the tool cannot verify that a quoted requirement is word for word |
| [Local and CI review checks](../159-verification-path-gaps/) | Open gap: the local check can pass where CI fails, on a branch reused after a squash merge |
| [Automatic cleanup](../agent-auto-cleanup/) | Accepted race: input that arrives after the last check can still meet a closing terminal |
| [Snapshot grace](../snapshot-grace/) | Accepted corner cases of installing, uninstalling and locking at the same time |
| [Antigravity installer](../agy-installer-bytecode-ownership/) | Open: the npm installer still treats Python cache files as foreign. Accepted: a file that copies a real cache header is replaced |
| [Wording of the obligation ledger](../069-gate-effect-vocabulary/) | Rejected: allowing old and new labels side by side, and a fourth "mixed" label |
| [Measurements as conclusions](../150-measurement-landed-conclusion/) | Rejected: a separate rule for tests whose data cannot prove what their name says. Breaking the code on purpose for each property already caught all three cases |
| [Installers](../119-quality-release/) | Accepted limits: retired OpenCode commands are not deleted, child processes of a timed-out host check are not stopped, and extra files are reported by skill and not by name |
| [Codex failures during review](../124-codex-transport-error-classification/) | Accepted: an error message written by the client can still repeat a credential |
| [GitHub releases](../auto-github-release/) | Rejected twice: guarding against a tag that moves while the release is created |
| [Release workflow](../unified-distribution/) | Why releases run one at a time: with one queue per tag, npm `latest` could go back to an older version. Also why each release generates its own Antigravity catalogue |
| [Scheduled updates](../stable-marketplaces/) | Rejected: a separate downloader or marketplace, which would duplicate the npm package and its ownership checks |
| [Helper processes during cleanup](../cleanup-claude-context-mode/) | Rejected: requiring a `bun` child process, which would break hosts that run the helper under `node` alone |
| [Handing over cleanup](../cleanup-handoff/) | Accepted: the hook cannot tell a pasted handoff that says "keep the worktree" from the user's own words |
| [Cleanup reminder](../cleanup-recheck/) | Accepted: other wording can evade the check. Also a test failure whose cause was never found |

Inside the folders that stay, 233 files, mostly saved review results, are not named one by one anywhere. They are the evidence for records in use, so they stay too.

## Looks open, but is settled

[Review reliability](../oe-2-review-reliability/evidence/validation.md) says that a security review was still pending, and that the maintainer had to decide whether to go ahead without it. That decision was made on 2026-12-12: the description of pull request #314 said that the review was pending, and the maintainer merged it. The record lists what was checked and which risk remains. Since then, the [risk rules](../../skills/feature-risk-router/SKILL.md) say that this status alone does not call for anyone's signature.

## Guides and evaluation data

- `docs/`: all 34 files stay. One is the index, and it links to 31 of the others. The last two are closed records that rows of the source register cite by path. Two pairs of guides cover neighboring topics (launching an algorithm service, automated testing). They stay separate, because each page has content the other lacks.
- `eval/`: every entry is used by a test, a script, a source-register row or a record that stays.

## Checks

| Case | Expected | Check |
| --- | --- | --- |
| A page links to a removed folder | None does | `check-markdown-links.py` |
| A file cites a removed path in backticks | None does | `check-spec-references.py` |
| A test or script reads a removed file | None does | `make test-affected`, then CI |
| A file that stays names a removed folder, its number or one of its files | Only unrelated matches, such as line numbers, counts and timeouts | Search of all tracked files |
| A row, plan, guide or code comment means a removed folder when it says "the previous round" or "the round's evidence" | None does | Every such phrase in the source register, plans, guides and code comments was read |
| Release notes of the current version | Found | `create-github-release.sh notes` |

This is a change to records only. It changes no behavior, interface, data model, log or performance path. Undo it by reverting the commit.
