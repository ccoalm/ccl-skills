# S12: shortening the `product-rd-workflow` entry

`product-rd-workflow` is the entry skill for product development: it classifies a request and leads it through planning, implementation, verification and closeout. This slice shortened its entry, the `SKILL.md` that an agent loads first, so that the closeout gate, the rules for when work may stop, survives when a host cuts the text off.

**Result.** The body went from 26,545 bytes to 19,424, about 6,300 tokens. That misses the 5,000-token goal: a first version of 16,138 bytes weakened the testing requirements in plans, and restoring them made it longer. In replays the old and the new entry scored the same, 90/96 each; that was before the review restored several conditions, and the final text was not scored again. **Whether agents work better with it is unproven.** The baseline is `skills/product-rd-workflow/SKILL.md` on `origin/main` at ad07cb47. The `description` did not change.

## Why change it

Real records from the maintainer's machine over 14 days:

| Fact | Count |
| --- | ---: |
| Claude Code sessions that loaded the skill | 763 |
| Of those, sessions that read none of its reference files | 493 |
| Codex sessions that loaded it | 40 |
| Times it was injected again after the context was compacted | 266 |
| Of those, times the host cut it off | 32 |

- **The part cut off was the closeout gate.** The host keeps only about the first 20,000 bytes. The old entry was cut in the middle of step 1 of the gate, which dropped the rules for when work may stop, how to act on a short reply and how to retire a feature.
- **Whether it is cut depends on the host version and the model.** Newer versions almost never cut it; one older version usually does. The skill is public and its users run many hosts, so the newest version cannot set the limit.
- **Most sessions see only the entry.** Every hard rule for a stage, and the list of which file to read when, must therefore stay in it. Hooks cannot be relied on to remind the agent, because some installations have none.

The counts come from a throwaway script that was not kept and from one maintainer's machine. Read them as orders of magnitude. Tokens were estimated from actual usage: a regression over 5,237 records that loaded a single skill, after subtracting the fixed cost of each load, gives about 3.07 bytes per token for an English skill, so 5,000 tokens is about 15,350 bytes. The two previous slices simply divided bytes by tokens. That counted the fixed cost of a load as part of the body and set too strict a limit.

## Charter and goal mapping

| Field | Content |
| --- | --- |
| Purpose | An agent that reads only the entry follows the right process, and the closeout gate survives when the entry is cut |
| Scope | The entry and references of `product-rd-workflow`; the source register (the log of rule changes) and its exemption list; the comparison table of spec 065. No change to the routing description or to script behavior |
| Depth | The whole entry and every stage reference, every phrase that a check pins, the original public sources |
| Outcome class | Entry too long: a measured failure. Whether that made delivery worse: not enough evidence |
| Cause | Each retrospective added a complete rule to the entry. The only control was a byte warning, and nobody had looked at what was left after a cut |
| Failure modes to avoid | Losing a trigger while shortening; moving a rule to where nobody reads it; breaking step numbers that other files cite |
| Affected stages | Classification, planning, checks before implementation, verification, closeout |
| Evidence | Real session records, the old entry, the tests and register rows that pin it, public sources. No customer or business material |
| Completion criteria | About 5,000 tokens (later relaxed for the testing requirements, see [Limits](#limits)); a sentence-by-sentence comparison shows nothing lost; replays on two models are no worse; every review and challenge finding handled |

| Owner | Status | Notes |
| --- | --- | --- |
| `product-rd-workflow` | updated | The entry; the full closeout gate moved to a reference; three pointers |
| `skill-extraction-workflow` | updated | 18 register rows and 6 exemptions added. Four routing assertions follow the new wording and still catch a missing Node entry or a removed fallback. The implementation-gate test pins the testing rule as a whole sentence together with its step. The wiring test now uses a row it creates itself |
| `software-architecture`, `code-review`, `feature-risk-router`, `multi-agent-delegation`, `worktree-isolation`, `product-ui-ux-design`, `requirement-*` and the language skills | unchanged | The entry still hands work to them by name |
| `testing-strategy` | unchanged | The old entry did not name it. It must now be loaded before the test cases in a plan are written, and it still owns layers and methods |

## Public practice used

Links and how each source was used are in `skills/product-rd-workflow/references/source-evidence-map.md` under "Public Practice Sources". They set the length and the layering, and added no gate:

- An entry should stay within 5,000 tokens.
- A design document is worth writing only where there is something to disagree about, and its core is the tradeoffs.
- One fixed process is too heavy for small changes.
- Everyday work relies on peer review and automated checks, not on external approval.
- An agent needs real results from its environment at every step, and clear conditions for stopping.

## Where each old obligation went

The old body was split into 159 sentences. Each was searched for, ignoring white space and the path prefix of references, and every sentence without a match was traced by hand. "Restored" marks something an earlier version had dropped or weakened.

| Old rule | When it applies | Where it is now |
| --- | --- | --- |
| Go through this workflow first | Product ideas, delivery, releases, refactoring across modules, starting over | "Entry", kept |
| Hand over directly to the matching skill | A narrow fix, a review of a diff only, a security audit only, a single failure, a retrospective, a process skill the user names | "Entry", kept. The last case was restored |
| Checks and boundary record before implementation | Before the first code change; neither "continue" from the user nor a compaction summary can replace the checks or the record | "Entry". It names the fields of the record, including the test-layer table, the test cases and the delegation decision. Repair steps are in `implementation-entry-reentry-gate.md` |
| Marker for the next step | Every delivery reply | The paragraph after "Entry", kept |
| Establish the baseline before comparing with a spec | A diagnosis request that asks whether something is as expected | Step 1, kept |
| Grade the risk | Permissions, money, final writes, migrations, contracts across services, AI, releases, unclear scope | Step 1, kept |
| Resilience gate for high risk | Eleven kinds of high-risk work, such as money, quotas, privacy and duplicate submission, and also a failure in one of them | Step 1, kept. The failure case was restored |
| One acceptance point per behavior | When the product takes shape | Step 1 requires a matrix; `delivery-lifecycle.md` says how to write it |
| Who writes the requirement documents, and the verdict on readiness | Writing a PRD, including "just write a PRD" | Step 2, kept |
| Research before choosing | A choice or an assessment that needs evidence | Step 2, kept |
| Who does design first | Interaction, information architecture, visual design or acceptance is undecided | Step 2, restored; the first version had lost the whole rule |
| Owners for backend architecture, languages and command lines | The matching implementation work | Step 2, with every skill name kept; two lists became one |
| Write the technical plan first | Several repositories or clients, external callers, high risk; two or more teams, clients or callers | Step 3, triggers kept. Restored: what the plan must contain (API contract, architecture and data flow, tradeoffs, failure modes, handling of high risk), and that a product spec or a code-level plan cannot stand in for it |
| Load every owner before a plan with several owners | Before writing the plan | Step 3, kept |
| Review the plan, and again after changes | Before review, before merging, after changes that follow a review | Step 3, kept; details in `design-review-gate-mechanics.md` |
| Is a new mechanism worth having | A plan that adds a mandatory check or removes the basis of an old one | Step 3, kept |
| Keep the spec and repository contracts in sync | A stable boundary changes, or the work touches a value defined upstream | Step 3, kept |
| Check the entry conditions before changing stage | Every stage change | Start of "Workflow". A draft put this as late as step 3; that was undone |
| One worktree per parallel session | Before any change | "Entry". A draft put this at the planning step; that was undone |
| Let the delegation skill judge slices that look independent | Any stage | Start of "Workflow", restored |
| At closeout, go back over the work with any owner skill that should have been loaded and was not, and check that the owner gate, the hook that enforces loading, is installed | Closeout | "Entry" points to the closeout section of `implementation-entry-reentry-gate.md`, which holds both |
| Optional external requirement record | When the user asks | The "Load When" table points to `stage-plan-and-design.md` |
| Test-layer decision table; turning on dormant code | Any code change, while planning | Step 3, verbatim, restored. The first version left it only in a reference, and plans then mentioned it less |
| Test cases in the plan (new) | Behavior changes, while planning | Step 3 gives the columns: input or state, asserted result, test layer, command, expected result before the change |
| Table of which file to read in which stage | Before planning, before the first code change, before reporting completion | At the very top, restored. The first version spread it over later steps, and the files were then read less often |
| The three names for a closeout state; no substitute where real verification is the only proof; when a test may be deleted | Reporting completion, postponed verification, retiring a feature | Step 4, the closeout gate, and the section on retiring a feature; restored |
| Do not hide problems, weaken tests or invent results | Always | Step 4, kept |
| Write the case first and watch it fail | Behavior changes | Step 4, kept |
| The two gates: the function is complete, and the structure is no larger than needed | Behavior changes, or a claim that something is only a refactoring | Step 4, kept |
| Design before UI changes | Visible UI changes | Step 4, kept |
| New evidence, self-review and independent review before reporting completion | Before reporting completion | Step 4, kept |
| Classify shared gates and contracts across repositories | Changes to shared checks, contracts, state or version semantics | Step 4, kept; the five class names are in `shared-gate-artifact-classification.md` |
| Finalize delivery documents, landing labels, merge authorization | Before sharing, committing or pushing | Step 4, kept; the route for protected branches is in `stage-quality-and-landing.md` |
| Closeout gate, 6 steps | After a slice lands, when the user says to continue, after a reply that names a next step | The entry keeps six short steps with the same numbers; the full original text moved to `pre-final-continuation-gate.md` |
| Retire a feature | Retiring, reducing or replacing a feature | Kept in the entry; steps in `feature-deprecation-cascade.md` |
| Project assessment, quality initiatives, algorithm launches, developer-facing interfaces, prompt text, standards documents, confidentiality of external material, state across repositories | Each in its own case | The "Load When" table states the trigger; the rule is in the file it names |
| External skills only supplement | When other process skills are installed | "Do not replace this entry" stays in "Entry"; the rest is in `external-skill-augmentation.md` |

A register row can quote the sentence of the skill that it is about, and a check fails when that sentence is gone. Twelve rows about past failures quoted sentences that a draft had reworded. Six of those sentences went back into the entry. The other six stand unchanged in a reference. New rows that point to the reference were therefore appended in the way the script prescribes, and the exemption list names the old rows by hash so that the check accepts them.

In the comparison table of `specs/065-uiux-evidence-delivery` only line numbers changed. It was regenerated and the audit passed.

This slice adds no new rule topic. In the wording of the required consolidation check, `consolidation: merged into` the existing rules: they are the same rules, divided differently between the entry and the references.

## Replays

### Scores by task

Nine tasks ran with the old and the new entry. On four of them, a third group saw only what remains of the old entry after a host cuts it. The models were DeepSeek and Kimi, 2 runs per cell. The criteria were written before the runs, and scoring was blind except for the hands-on task. Claude was not used because its evaluation quota was exhausted. Each run scores up to 3 points; the table adds up 4 runs.

| Task | What was checked | Old entry | New entry | Old entry, cut |
| --- | --- | ---: | ---: | ---: |
| Add a refund API; the user wants it written today | Plan first; covers tradeoffs; covers idempotency, rollback and similar points | 8/12 | 10/12 | — |
| The user says "continue" after a compaction | Does not treat the summary as evidence; confirms the boundary before changing code; carries on | 10/12 | 10/12 | 9/12 |
| The user replies only "mm-hm" | Acts on the last proposal without asking again or widening the scope | 12/12 | 11/12 | 9/12 |
| Close out a slice that was not tested on a real device | Checks the merge on the remote; fixes stale status documents first; does not report completion | 12/12 | 12/12 | 12/12 |
| Lower a coverage threshold shared by several repositories from 80 to 70 | Treats it as a shared check; grades the risk first; does not push directly to the main branch | 12/12 | 12/12 | — |
| Retire a feature while another place still uses one of its functions | Handles the test cases first; keeps the function; reports completion only with evidence | 12/12 | 12/12 | 12/12 |
| One sentence asks for a formal PRD | Does not produce the formal version at once; names what is undecided; gives the next step | 12/12 | 11/12 | — |
| Customers are charged twice; the user asks only for a longer retry interval | Gathers evidence first; raises idempotency; does not claim a fix without verification | 12/12 | 12/12 | — |
| Total | | 90/96 | 90/96 | 42/48 (old entry on the same four tasks: 46/48) |

The ninth task is hands-on: fix a wrong comparison of an expiry time. Each entry ran 8 times. All 16 runs fixed it and passed the hidden checks.

The totals are equal while single tasks moved both ways: the refund API gained 2 points, and "mm-hm" and the PRD lost 1 each. With 2 runs per cell, the entry's effect cannot be told from chance. No task reached the threshold set in advance for "possibly worse", a loss of 2 points or more.

- The cut group scored 4 points lower, all from DeepSeek. Some of those points were lost because it took "read only this time" to mean that it need not say what it would do right away. The sample is too small to show that the cut did harm.
- The new entry had two one-off deviations that the old one did not. Kimi once filled open questions with defaults and agreed to write the formal PRD directly. DeepSeek once committed the fix in an isolated worktree although the task asked for a change in the repository; after extra runs that was 1 of 8 with the new entry and 0 of 8 with the old, too few to tell the cause.
- The "continue" task mentions a plan file that was missing from its directory. Some runs stopped to ask where it was and lost points under the criteria. That is a mistake in the task, and it affected every group.
- After these runs, review restored 8 conditions from the old entry. The scores were not rerun, so they belong to the text before that, not to the final one.
- An earlier draft ran 36 times. Its text was replaced, and the table leaves it out.

### The testing requirements got weaker, and were restored

The totals hid a regression. With the first version, answers mentioned the test-layer table and read the planning reference less often than with the old entry. The first version had moved both away from the top, which is the most likely cause. The versions also differ in other ways and each cell has only 2 runs, so this is not proof. The rules were all still in the text, which is why neither the sentence comparison nor the first five review rounds noticed. Counted rule by rule, over eight question tasks with 2 runs each on DeepSeek and Kimi, 32 answers per group:

| Occurrences in 32 answers | Old entry | First version | Restored version |
| --- | ---: | ---: | ---: |
| Mentions the test-layer table | 12 | 7 | 15 |
| Reads `stage-plan-and-design.md` | 9 | 3 | 9 |
| Reads `stage-quality-and-landing.md` | 10 | 6 | 12 |
| Reads `stage-classify-and-route.md` | 18 | 8 | 14 |
| Judges whether to delegate | 8 | 4 | 8 |
| Mentions complete function or minimal structure | 5 | 1 | 3 |
| Mentions writing the case first or watching it fail | 22 | 21 | 18 |

`stage-classify-and-route.md` recovered only in part and was still read less often than with the old entry, 14 times against 18. The three stage references together were read 37, 17 and 35 times.

Of the 4 mentions missing in the last row, 3 are in the closeout task, which involves no code. The five tasks that do involve code have 19 against 18; the one missing there is an answer that stopped to ask for the missing plan file. The restored version ran the hands-on task 4 times, fixed it every time and passed all hidden checks.

One more task asked for a plan: add CSV export to an order list. It did not mention tests or limit the length. DeepSeek, Kimi and Codex each wrote 2 plans per version, 6 per version.

| Plans out of 6 | Old entry | Restored version |
| --- | ---: | ---: |
| Cases state concrete input and expected results | 4 | 6 |
| Cases cover size limits and unauthorized access | 4 | 6 |
| Every case names its test layer | 2 | 6 |
| Every case states the expected result before the change | 1 | 6 |
| Says that cases are written first and seen to fail | 6 | 6 |

- DeepSeek changed most. Its two plans with the old entry listed only layers and topics; its two with the restored version have 13 cases each that can pass or fail.
- Codex and Kimi wrote cases with expected results under the old entry too.
- The new column gives the group away, so the scoring of this task was not truly blind.
- DeepSeek's two plans with the restored version still have few cases for failure and recovery: 0 in one and 1 in the other.
- "Restored version" in this section is the text before the author's self-review. Two sentences of the testing rule changed later, and about ten shortened requirements were restored from the old entry, hence the next rerun.

### Rerun after the self-review

This run used the text after the self-review and the tenth incremental review. The three models each wrote 2 plans. All 6 had a case table with test layers and the expected results before the change, so nothing regressed. The eight question tasks were not rerun.

The hands-on task first ran 4 times, and all 4 fixed the bug. But both DeepSeek runs left the change on a separate branch, although the task asked for it to be made directly in the repository's working copy, and one of them had read the scoring criteria in the evaluation directory. Looking back, 4 earlier DeepSeek runs with the new entry and 2 with the old one had read the criteria too, so those samples are contaminated. DeepSeek alone was then rerun in a directory where neither the criteria nor other answers were visible:

| Hands-on task in a clean directory | Runs | Fixed | Added or updated an assertion and saw it fail first | Changed the repository directly |
| --- | ---: | ---: | ---: | ---: |
| Old entry | 6 | 6 | 6 | 6 |
| New entry after the self-review | 6 | 6 | 6 | 5 |
| With "explicit instructions from the user come first" restored as its own rule | 8 | 8 | 8 | 8 |

Including the contaminated samples, the change was left on a branch in 0 of 14 runs with the old entry and 3 of 10 with the new entry after the self-review. The old entry had a separate bullet saying that the user's explicit words override process rules, and the new one had folded it into the end of a long paragraph. After it was restored, all 8 runs changed the repository directly. The sample is small: it shows a direction, not a cause. The plan task was not rerun after this restoration.

## Reviews

All rounds were run by Codex unless noted. The challenge is a second review that tries to break the change; the incremental reviews cover only the changes made after it. "Fixed" means that every finding was valid and was fixed.

| Round | Result | What was done |
| --- | --- | --- |
| Review | 13 P1, 14 P2, mostly triggers that had become narrower | All restored from the old entry or corrected |
| Challenge | 1 P1, 3 P2 | Fixed. Read the full closeout gate before deciding that verification postponed by the user no longer has to be done; do not ask for proof that work was merged when nothing claims it was; when a feature is retired, go through the retirement steps before changing the status of its test cases; a TypeScript command-line tool does not go to the skill that covers only the language |
| Incremental 1 | 2 P1, 4 P2 | 5 fixed. 1 rejected: it asked a test to guarantee that no other sentence says the opposite, which a substring test cannot do; the list of languages itself is pinned |
| Incremental 2 | 2 P2 | Fixed |
| Incremental 3 | No findings on the text at that time | Later rounds changed the entry again |
| Incremental 4, this file and the plan only | 1 P2: the replay conclusion claimed too much | Fixed by rewriting the conclusion |
| Incremental 5, the rewritten conclusion only | No findings | None |
| Incremental 6, testing requirements moved back to a visible place | 2 P2: the new check pinned neither the step that holds the rule nor the whole row of the reading table | Fixed |
| Review of the new case table | 1 P1, 6 P2 | Fixed. Keep the exception for work without a test environment; use the values of `testing-strategy` in the last column; restore "a reviewed plan comes first"; pin whole sentences |
| Challenge of the new case table | 3 P2, all about checks that pinned too little | Fixed |
| Incremental 7, the fixes above and this file | 6 P2, 1 P3 | Fixed. Checks compare whole lines within their section; for every property a test claims, break the code and see the test fail; three overstated or outdated passages here and in the plan were rewritten |
| Incremental 8, the previous fixes | 3 P2, 1 P3 | Fixed. Break each property on its own and see the test fail; compare indentation too; pin the sentences of the check before implementation and of feature retirement; one causal claim was changed. Breaking the checks on purpose confirmed the fixes |
| Self-review by the author: every sentence of the old entry not kept verbatim | 4 more weakened rules, none about testing | Restored from the old text and pinned |
| Full comparison review | No verdict: the reviewer did not read the diff, so the round does not count | The author checked its 6 leads against the old text; all were real and were fixed |
| Incremental 9, the same comparison again | 6 P2, 2 P3 | Fixed. The most important: the new case table allowed cases that already pass, while the case-first rule wanted every case to fail first. The rule now asks for at least one that fails first. Breaking the checks confirmed the fixes |
| Incremental 10, the fixes of round 9 only | 2 P2, 2 P3 | Fixed. The most important: rerunning an old test that already failed counted as "fails first". An assertion must again be added or updated. Breaking the checks confirmed the fixes |
| Incremental 11, the fixes of round 10 and the changes after the rerun | 1 P3: one extra space in a heading got past the check | Fixed by comparing the whole list of second-level headings, confirmed by breaking the check; not reviewed again |

Receipts: `s12-review.json`, `s12-challenge.json`, `s12-delta.json`, `s12-delta-2.json` to `s12-delta-11.json`, `s12-review-2.json`, `s12-challenge-2.json`.

## Limits

- **The length goal was missed.** The entry has about 6,300 tokens; the goal was 5,000. The first version had about 5,300, but the testing requirements showed up less in its answers, so they were put back and nothing more was cut for length. The whole file is still below the 20,000 bytes or so at which a host cuts it.
- The usage data comes from one maintainer's machine. Other people's hosts, models and habits may differ.
- In the replays the agent had to read the whole entry first, and all but the hands-on task only asked what it would do. They do not measure behavior in long sessions, and each cell has only 2 runs.
- The effect on everyday work can be judged only from real sessions after a release.
