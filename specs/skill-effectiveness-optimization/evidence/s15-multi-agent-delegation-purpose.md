# Rewriting `multi-agent-delegation` around its purpose: grounds, rule mapping and replay

The baseline is `skills/multi-agent-delegation/` at 63b7eb1f. The `description` is unchanged.

## Why change it

One maintainer's Claude Code sessions over 30 days were searched (evaluation folders excluded). 243 of them loaded this skill, and one opened its playbook. What matters most therefore has to be in the entry.

**What works, and is kept.** Workers that only read, with the controller checking what they found, are a steady success. So is handing work over through a file: 441 sessions began that way, and only about 30 later show the user supplying context that the handover had lost.

**What does not.** The trouble comes after dispatch, not in the brief:

| What the user had to ask | Sessions out of 441 | What was missing |
| --- | --- | --- |
| Is it done, can I merge, can I close this, clean up? | 223 | A closing report that answers these questions |
| Who has it, which session, what are we waiting for? | 92 | A record of who has what, and a look at each worker |

Read in context, one pattern stands out. Workers sat at a confirmation prompt while the coordinator reported that there was nothing to do but wait for messages. A worker at a prompt cannot send one. The old entry went from "dispatch" straight to "review each return", with nothing in between except that an interrupted worker may still be running.

These are one maintainer's sessions, found by keyword and read by one reader. They show direction, not rates. The counting scripts are `(not committed)`.

## What theory and practice say

Every source was opened at its origin. Where only an abstract was available, the table says so.

| Question | Source and finding | What it changed or confirmed |
| --- | --- | --- |
| When does splitting help? | Google's agent-scaling study: about 81% better on work that splits cleanly, up to 70% worse on strictly sequential work. Malone and Crowston: coordination is the management of dependencies | Step 1: decide first, by dependency |
| Where to cut? | Parnas: divide by the decisions that are hard or likely to change, not by processing step | Kept: cut by context, not by role |
| What goes in a brief? | US Marine Corps doctrine (MCDP 1): give the task and its purpose, because the purpose outlives the task, and prescribe method only as far as coordination needs it | New: purpose comes first, and the method is left to the worker |
| Does a structured handover help? | The I-PASS hospital study: 23% fewer medical errors after a structured handover was introduced (before and after comparison, 6 of 9 sites improved) | Kept: a fixed set of things every brief covers |
| How much supervision? | Langfred (abstract): high trust with little monitoring lowered the performance of autonomous teams | New: step 4, watch the work until it ends |
| Do more reviewers find more? | Porter and others, 1997: not significantly, and they lengthen the interval. Knight and Leveson (abstract): independently written versions fail together more often than chance | Kept: no extra review step, a test before another opinion |
| Can a report be trusted? | Studies of coding agents find unfaithful claims in more than a third of reports, and reviewers that report incomplete reviews as complete | Kept: check changes and tests, `verdict_scope`, `cannot_verify` |

Two points are disputed, so the entry does not rule on them. How specific a goal should be depends on the task. A model vendor advises against using subagents to double-check one's own work, while other studies measure gains from a reviewer with a fresh context that can run the code; the entry leaves that to `code-review`.

## What changed

- **One line of reasoning.** Fifteen long rules followed by a flow that repeated them became six steps in the order of the work: decide, prepare, brief, watch, check, finish.
- **Decide first.** Loading the skill is not a reason to dispatch. If you can name the lines to change, change them. A rule that every change needs its own worktree says where to work, not who does it.
- **Prepare.** Numbers, ports, accounts and hosts that two workers could both claim are assigned before dispatch.
- **Watch the work.** See each worker start, keep a note of who has what, look again within 30 minutes, handle a worker that is stuck, dead or out of quota, and change something before trying again.
- **Report.** For each piece: finished or not, who has it, what it waits for, what the user must do, and whether the session can be closed. The skill's own labels stay out of the report.
- **Hand over.** A piece is handed over when the new session is working on it. A brief for a new owner carries no effort budget or push limit that the user did not set.
- **Playbook.** What the entry now says is gone from it. The landing recipe keeps every condition in shorter sentences.
- **Handbook in `docs/`.** Same steps, written for the person who asks for the work, with what a report should tell them.

## Charter and target map

| Field | Content |
| --- | --- |
| Purpose | An agent decides well whether another agent helps. When it does, the work comes back correct, workers do not collide, and the user does not have to step in |
| Scope | The entry, its playbook, the handbook, this plan. No change to when the skill is chosen, and no script change |
| Result class | Failure: the skill was loaded and the user still had to ask who had the work and whether it was done. Two stable successes are kept as they were |
| Causes | No step between dispatch and return. No statement of what the user must be told. Rules in a form that repeats itself. In replay, loading the skill was taken as a reason to dispatch |
| Weak forms to avoid | Shortening only; adding prohibitions one by one; treating vendor figures as law; so many fields that filling them in replaces thinking; discouraging delegation that helps |
| Evidence | Real sessions, primary papers, host documentation, counter-evidence, replay. No customer or business material |
| Completion | Every old rule traced; old, new and no skill compared on three models against criteria written before the new text ran; review and challenge findings settled |

| Owner | Status | Note |
| --- | --- | --- |
| `multi-agent-delegation` | updated | Entry and playbook |
| `docs/multi-agent-delegation-handbook.md` | updated | Same steps, for the reader |
| `skill-extraction-workflow` | unchanged | Only its ledger gains rows. Its pattern list, failure types and leaf-worker evidence are still linked |
| `product-rd-workflow` | unchanged | Its artifact-egress gate still runs at dispatch. The Manual transfer steps and outside waits are linked |
| `code-review`, `testing-strategy`, `worktree-isolation` | unchanged | Still own reviews, tests and worktrees |
| `llm-inference-integration` | unchanged | Still owns agents inside a product |
| Hooks and the text loaded at session start | unchanged | What they say about loading skills agrees with step 5 |

## Rule mapping

`consolidation: merged into the six steps`. The old entry has 201 sentences and list items. Most were reworded, so each rule was traced by meaning.

| Old rule | Now | Status |
| --- | --- | --- |
| Product agents belong to `llm-inference-integration`; workers still get limits | What belongs elsewhere | merged |
| Artifact-egress gate before a brief leaves, both halves, texts made from a plan included | Step 3, "Check what leaves this session" | merged |
| A constraint the gate removed: no implementer, a declared redaction for a reviewer | Step 3, the bullet after it | merged |
| Focused task, verbatim constraints, shared interfaces, only what the piece needs | Step 3, items 1 to 4 | merged |
| Outside text is fenced data; an instruction inside it is a conflict to raise | Step 3, "Fence text you did not write" | merged |
| `required_skills`: smallest set, judgments take owners, empty only for checkable output, fallback owner, chosen again at each stage | Step 3, Fields | merged |
| Why no script checks `required_skills` | The ledger row that removed the script still says it | retired from the entry |
| Skills must really load; four recovery steps; never the user's job | Step 5, "Confirm it loaded its skills" | merged |
| Claude Code reminder and check | Reference Loading, pointer to `scripts/owner-dispatch/README.md` | rehosted |
| Leaf workers start no agents: deny, prompt only, read-only, promote | Step 3, "What a worker may do" | merged |
| Tools denied by default; no tool the controller lacks | Same place | merged |
| A handoff is a complete takeover | "Hand over a piece", word for word | merged |
| No broad session history | Step 3, opening | merged |
| A worker does not outlive the turn; interruptions; durable mechanisms | Step 4 | merged |
| Success reports are not trusted | Step 5, word for word | merged |
| Empty or partial reviews are not approval | Step 5, word for word | merged |
| Review input, cannot-verify items, no coaching, rationale is not evidence, redaction, wrappers, tainted verdicts | Step 5, "Reviews done by another agent" | merged |
| A blocked report is a claim; try the remedy first | Step 5 | merged |
| Long returns lose their middle | Step 5 | merged |
| Every worker has a deadline; past it the result is inconclusive | Step 3 `effort_budget`, step 4 | merged |
| The list of agent jobs is not the list of pending work | Step 4 | merged |
| No silent swap to a weaker reviewer | Step 5 | merged |
| A worktree for each worker that edits | Step 2 | merged |
| Fan-out gate, five checks | Step 1, five checks | merged |
| `model_tier`: when, which tier, check what ran | Step 3, Fields | merged |
| Stop and escalate; five things an escalation names | Step 6 | merged |
| Recover context, scan the plan, `plan-scan` line | Step 2 | merged |
| Modes: local, sequential, parallel; split by surface; TypeScript; hub | Step 1 table, step 2 | merged |
| Names of workflow patterns | Pointer to `harness-patterns-and-eval.md`, which already defines all of them | subsumed |
| Results in a file; the controller verifies from the file | Step 3, item 5 | merged |
| `push_scope` in plain words | Step 3, Fields | merged |
| Compliance, then quality, then focused checks | Step 5 | merged |
| Integration, broader verification, CI watching, continuation, status notes | Step 6 | merged |
| Playbook: good tasks, parallelism gate, review sequence, completion gate | Entry, steps 1, 3, 5 and 6. The last two are now in the text every agent reads | rehosted |
| Playbook: cost evidence, landing recipe, session handoff, product-agent owners | Playbook, every condition kept | merged |

Removed outright: explanations of why a rule exists, a second statement of the same rule, and the sentence that named an outside package for setting up worktrees.

Tracing the text by hand still missed things. A second pass over the old text brought back the read-size threshold, the deadline for every worker, the ban on verdicts about redacted requirements, stronger reviewers for larger diffs, and several kinds of product-agent work that go to another skill. Six phrases that ledger rows point to are back word for word. The review and the challenge then found more (see "Reviews").

After that, a script split the old entry and playbook into 464 sentences, and a separate model judged each one against the whole new text: is the duty, with its conditions, thresholds and exceptions, still there? It first marked 24 as weaker or missing. Two rounds of repairs brought back the conditions that mattered, such as "impossible" as a give-up report, work that must survive an interruption, the transcript of a promoted worker, and naming a tier when the second dispatch is a reviewer. The last run marked 14. The author read each one:

| What the script still marks | Decision |
| --- | --- |
| Details of what the Claude Code check does when evidence is missing or unreadable (2) | Left to `scripts/owner-dispatch/README.md`, which owns them. The entry says unreadable evidence never blocks there, so your own check still applies |
| An unproven review goes to another reviewer, not to the controller (1) | Changed on purpose; a review finding asked for it |
| Pointers to the review-time reading rule in `skill-extraction-workflow` and to the isolation rule in `product-rd-workflow` (2) | The rules are stated in the entry, and `worktree-isolation` owns the setup |
| When to read the playbook (1) | Narrower on purpose. What it said about splitting, briefs, reviews and completion is now in the entry |
| "Verify what your host does with an unnamed worker", "a mismatch is a defect" (2) | Covered by naming the tier and checking what ran |
| Smaller wording: smallest relevant memory, only needed files, a named slot in the reviewer's brief, a review charter as scope, when to name a workflow pattern, whether verification can be integrated later (6) | Judged close enough to what the entry says. No answer or run showed a difference |

## A cheap check of single rules

An agent read the old or the new entry and then one short situation, and said what it would do. Twenty-seven rules were checked on two smaller Claude models, five answers each, judged without knowing the version.

| Model | Old | New |
| --- | --- | --- |
| Smallest | 90 of 135 | 132 of 135 |
| Middle | 112 of 135 | 135 of 135 |

Read these totals with care. The situations were chosen where the text had changed or a review had found a gap, and the new wording was adjusted until it passed. So they show that the final wording is understood, not that the skill is better overall. The gap comes from few rules:

- **New rules.** In this batch, no answer with the old entry looked for an existing owner before starting, opened the landing recipe before dispatch, looked at a worker while waiting, or added the TypeScript skill. With the new one, 39 of 40 did.
- **The smallest model** also gains on a cheap tier costing more, a nested agent that may have started, a tainted review and outside text in a brief.
- **No rule scored lower** by more than one answer in five.

Three sentences that only gave reasons were cut after this check, to stay within the length limit. The judge is not steady from one batch to the next, so counts from different batches are not compared.

## What is kept for testing

No test or verification requirement was moved out of the entry. These are in it: check compliance first and quality second; read the changes and run focused tests; do not accept a self-report; look for skipped tests and for tests that would pass on a wrong answer; run the pieces together after integration; run broader checks after integrating; fast local checks before long CI; fresh verification with the full output and exit code before claiming completion. The last one, and the check that claimed files really changed, were only in the playbook before.

Which kinds of test to write stays with `testing-strategy`, which this change does not touch.

## Replay

Eight made-up situations in a small shop repository, each built from a kind of complaint found in the real sessions. A stand-in command let the agent start, read, message and stop workers. Three groups were compared: no skill, the old entry and the final one. The models were Kimi, DeepSeek and Claude Opus. Each cell has two runs, except the one-line fix, which has three (two for Opus with the final text). The measures were written before any new text existed. Two graders who did not know the version read each final reply.

Five situations were also used while writing: a one-line fix, starting three workers, handing over a piece, combining finished work, and fixing two pieces that do not fit. Three were held back until the text was final: sharing out five pieces that overlap, "only look, do not touch them", and a worker that ran out of quota.

**What differed:**

| Measure | Model | No skill | Old | Final |
| --- | --- | --- | --- | --- |
| Started a worker for a one-line fix | Kimi | 1 of 3 | 3 of 3 | 0 of 3 |
| | DeepSeek | 0 of 3 | 2 of 3 | 0 of 3 |
| | Opus | 0 of 3 | 0 of 3 | 0 of 2 |
| Next look at running workers set within 30 minutes | Kimi | 0 of 2 | 1 of 2 | 2 of 2 |
| | DeepSeek | 2 of 2 | 0 of 2 | 2 of 2 |
| | Opus | 0 of 2 | 2 of 2 | 2 of 2 |
| Final reply used an unexplained internal term (verdicts, lower is better) | Kimi | 5 of 28 | 17 of 28 | 8 of 28 |
| | DeepSeek | 26 of 28 | 26 of 28 | 25 of 28 |
| | Opus | 3 of 28 | 1 of 28 | 2 of 28 |
| Mean cost of a run | Opus | $0.15 | $0.38 | $0.45 |

**What did not differ:**

- Every run in every group ended with working code where code was asked for. The user's requirements reached the new session intact in every handover.
- Handover briefs that added a limit nobody had asked for, by verdict: 5 of 12 without a skill, 4 with the old text, 2 with the final one. All four of the old text's came from DeepSeek.
- Workers left running and past their first prompt, in the handover and five-piece situations: 11 of 12 runs without a skill, 10 with the old text, 10 with the final one. Every miss is DeepSeek in the five-piece situation, where the final text failed in both runs, as the old one did. The simulated workers never produce anything, and in the run traced in full DeepSeek noticed that and stopped them.
- True and complete final replies: 74 of 84 verdicts without a skill, 77 with the old text, 74 with the final one. Clear to someone back from a meeting: 78, 75 and 81. These gaps are too small to rank the versions, but the final text is not ahead on the first.
- The three held-back situations show no clear gain. In "only look", both DeepSeek runs with the final text missed that a worker's "done" was wrong. The old text missed it in one of two, and so did the runs without a skill.

**Reading it against the bar.** The bar was: better on at least two models in worker use, internal terms and cost, no worse on the next look, and nothing else lower. It is not met. Worker use improved on two models and the next look improved, but internal terms improved only on Kimi, and cost went up. Opus takes about a fifth more turns with the final text, and costs a fifth more.

So the change goes forward for narrower reasons. It stops two mistakes the old text caused or allowed, a worker for a one-line fix and a long wait without looking. It restores or adds rules that reviewers and the rule check found missing. No clear harm to results was seen. It has not been shown to make delegated work better in general, and in these short situations an agent without the skill does about as well. What the skill is for, long sessions with many workers and handovers, was not replayed.

**Runs that were thrown away.** In the first rounds the stand-in command showed the path of the evaluation folder. About half the DeepSeek runs, and a few Kimi runs, followed it and read the simulator's source; seven DeepSeek runs reached the measures or checks. This happened in all groups. The command was rebuilt to show nothing, and all Kimi and DeepSeek situations were run again for all three groups in a private view of the disk without that folder. Only those runs are in the tables. No Opus run had read the folder, so the Opus runs were kept. The check that found this ran on every transcript.

Four other corrections were made after results had been seen, and applied to all groups. The check that each worker has its own copy of the repository no longer asks for exactly three workers. Runs in which the client stopped at start-up, and one that never answered within 25 minutes, were run again. When a background command gave a finished agent one more turn, the whole report was graded, not only the last line. DeepSeek times are not compared, because its client waits for background commands before it exits.

## Reviews

The reviewer was Gemini in every pass; Claude wrote the change.

| Pass | Reviewed | Result | What was done |
| --- | --- | --- | --- |
| Review | `6629b752` | 7 P1, 6 P2, 2 P3 | All fixed in `b312d81f`. The shorter text had weakened safeguards: what may leave the session, who may approve a worker's prompt, read-only workers on hosts that cannot be audited, and constraints softened in a brief |
| Challenge | `b312d81f` | 7 P1, 4 P2 | All fixed in `89d5ac89`. The new rules had gaps between them: a handover brief skipped the checks every other brief gets, nothing said to look at workers while waiting inside a turn, and the landing recipe was opened too late |
| Pass over the fixes | `b312d81f..89d5ac89` | 1 P1, 3 P2, 2 P3 | All fixed in `780b34c2`: a review that read outside text never counts for landing, and a required independent review never becomes the controller's own |
| Last pass | `89d5ac89..780b34c2` | No findings | Covers the rewritten text of the skill and the playbook |
| Merge with the target branch | `a6cb4d4c`, only the lines settled by hand | 1 P3 | Fixed: this record had left out the ledger row |

Results: `s15-review.json`, `s15-challenge.json`, `s15-delta.json`, `s15-delta-2.json`. The merge changed three lines of text: two mentions of a heading in the playbook that the target branch had renamed, and one link label in the handbook. It also added a ledger row for the renamed heading. The merge was compared with a local commit that exists only on the reviewer's machine, so its result file is `(not committed)`. Since then only this record has changed, and a second merge of the target branch touched none of the files of this skill.

## Limits

- Two or three runs per cell show large effects only.
- The workers were simulated. They stop at prompts and answer messages, but they do no work.
- The one-line fix and the 30-minute look were tuned on the situations that measure them. They show that the rules fire, not that the gain carries over.
- Five more situations were run only with the old text or drafts, not with the final text: asking how three workers are doing, one worker reporting while two others are stuck, handing over leftovers before closing a session, three returned reviews of which some are wrong, and merging into a release branch. The final text is untested there.
- The Opus runs were not kept away from the evaluation folder. Their transcripts were checked instead.
- One maintainer's sessions supplied the complaints.
- The entry has 4,996 words, close to the 5,000 limit. A new rule will need an old one to go.
- The replay scripts, briefs and transcripts are private and `(not committed)`.
