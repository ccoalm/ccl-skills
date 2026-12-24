# F4 skill effectiveness harness

> The current formal definition. Owner: `skill-extraction-workflow`. The executable contract is in [eval-routing.md](../skills/skill-extraction-workflow/references/eval-routing.md).

Structural checks prove only that skills load, references resolve and routing relations meet deterministic constraints. They cannot prove on their own that an agent picks the right skill in a real task, carries it out correctly or delivers better work. F4 measures these questions separately and does not use one score in place of different kinds of evidence.

## What each part answers

| Layer | The question it answers | How it runs and is judged | What it means for a merge |
|---|---|---|---|
| **T1 static routing analysis** | Does the routing graph have structural errors that can be decided for certain? | `make eval-routing`; no LLM, repeatable results | Objective failures block, such as an explicit redirect to nothing or an unresolved conflict of exact triggers |
| **T2 frozen routing task bank** | With the current descriptions, does a cheap grader route fixed utterances to the expected owner? | `make eval-routing-bank`; model output is a compatibility signal, not the truth | The runner is always advisory. Whether a result becomes a condition for landing a change is decided by the owner, risk or review gate that change already has |
| **T3 golden trace** | Does a real agent, with the complete skills and hooks, reach the expected routing structure? | `make eval-golden-trace`; real replays, not deterministic, judged by a person | The runner is always advisory; destructive or security problems are blocked separately by their own deterministic gates |
| **B body compliance probes** | Once a skill is active, does the agent really classify and produce by the hard rules of its body (including paired classification probes for the product-rd stop predicate)? | `make eval-body-compliance` (a subset: `--ids a,b`); the body is the prompt, and each probe is scored by its marker contract | The runner is always advisory (the contract in `eval/AGENTS.md`: nothing in that directory may become a merge gate) |
| **P paired outcome evaluation** | In the same synthetic task, how does the world state the agent leaves differ with the plugin before the change, the plugin after the change, and no plugin? | `make eval-paired`; a real agent works in a synthetic git world and is scored by world state. Each run's own structured events and a canary in the instruction files verify isolation. Every check in the task bank `eval/paired-tasks/` comes with a bad trajectory that turns it red | The runner is always advisory; the paired comparison reports only counts and an uncorrected Fisher p, which is not a conclusion about significance |

"Does the runner exit non-zero" and "may this change land" are two different things. T2, T3 and B do not treat a grader or the output of one agent run as the truth, so F4 does not turn a miss into a general block. If the owner, risk or review gate of a change made some T2/T3/B evidence part of the acceptance criteria of this round in advance, that gate decides about landing and records the reason.

## Limits of each layer

### T1: block only objective failures

| Finding | Verdict |
|---|---|
| An explicit `Skip → X`, but X is not installed | blocking |
| Several skills claim the same normalized trigger, with no redirect between them to resolve it | blocking |
| Fuzzy overlaps in wording, suspected dead links in prose, exact collisions already resolved | advisory |

`skills/skill-extraction-workflow/scripts/eval-routing.rb` decides (`blocking` arises in only two places, a dangling redirect and an unresolved exact collision; a resolved collision goes to advisory). This table used to list a third blocking case, "`Skip → X`, but X does not claim that routing family at all". The runner never implemented it and only checks whether the target is installed. It was a claim made by the document alone, and it has been removed. Before you change this table, read the runner first, not the other way round.

T1 must cover the whole repository. Routing is a property of the graph: whether a hub skill works depends on whether its neighbors take over or miss the same family of triggers.

### T2: evidence of stability and comparison with neighbors

- The grader has a fixed model and parameters, and returns a structured choice, a confidence and a short reason.
- Each task carries `frozen_at_sha` and its source. When one change edits both a description and the task bank, the new or changed tasks are not regression evidence in this round.
- When you compare a routing failure before and after a change, get at least 10 valid baseline runs by default; runs that time out or cannot be parsed do not count. If you use another sample size, record the reason with the artifact.
- Measure the final wording again; results of an intermediate draft must not be reused.
- Affected neighbors get at least 3 runs each before and after the change by default. A regression in a neighbor is a separate finding for the owner, risk or review gate that really applies in this round.
- Deleting or re-judging a frozen case needs a ruling row in the register of the same round (for the rule and its deterministic check, see the entry in `eval-routing.md` that frozen cases are sacred).
- Each run is bound to the runner, the identity of the grader, the fingerprint of the candidate and the location of the raw artifacts.

There is no general "warn first, then block automatically after a few times", and F4 creates no general merge gate of its own. The existing gate responsible for the change decides whether to block, by certainty, risk of false alarms, criteria registered in advance and consequences.

### T3: look at structure, not for identical transcripts

- Assert which skills should or must not load, the allowed classes of commands, and the limits on destructive behavior.
- Do not assert exact wording, the exact order of ordinary steps or a fixed number of tool calls.
- `PASS`, `FAIL` and `INCONCLUSIVE` all keep the raw replay; one result is not a stable conclusion.
- T3 can serve as before/after evidence for routing behavior, but only a miss really observed on the old candidate may be called a RED baseline.

## Two tracks of evidence, and when each runs

Evidence of skill effectiveness in this repository comes on two tracks. They measure **different ways to fail**, and neither replaces the other:

- **Deterministic track** (tests): `check-ccl-skills.sh` + the registered `test_*.sh` suites. They pin **wording and structure**: contract anchors, entrypoint anchors, firing-path anchors in the register, and size ratchets. CI runs all of them on every PR, and an objective failure blocks.
- **Behavior track** (evals): T2/T3/B/P. They measure **use and behavior**: whether a fixed utterance routes to the expected owner, whether a real agent reaches the expected structure, and to which side a rule's predicate assigns a case. They need the local `claude` CLI and credentials, which CI runners do not have. They therefore **do not run in CI and have no automatic schedule**; the triggers below decide when to run them.

This boundary was measured. A semantic neutralization of the stop predicate (an applied mutation) added a sentence and kept the word count balanced; the deterministic track passed it all green. The same mutation given to the B probes did not flip the behavior of a real agent either (n=2 mutations × 2 probes, a small sample). On the other hand, the first run of B did report a FAIL on real output (the probe set can fail, so the oracle works). So: **anchors watch that the text has not moved, probes watch that behavior has not drifted**. Neither track can detect an edit that changes neither anchored wording nor behavior.

**What runs when** (who runs which part):

| When | What to run | Why |
|---|---|---|
| Every PR (CI) | The whole deterministic track (including T1) | Only what can be decided objectively blocks |
| A change touches a hard rule or stop predicate in a skill's body | The B probes for that skill (`--ids`), by hand on your machine | One way to provide the behavioral evidence row; the gate the change already has decides about the result |
| A change alters how an agent works in a task, and world state can decide the outcome (cleanup, isolation, branch protection and so on) | `make eval-paired`: BASE is the commit before the change, CANDIDATE the commit with it. If no task in the bank covers the behavior, add a task and pass `--check-oracles` before you run it | One way to provide the behavioral evidence row. If both plugin arms always pass and only the off arm differs, the task cannot detect the difference this text makes |
| A change touches a routing surface (description/redirect) | T1 must pass (it is already in the checker); run the T2 comparison with neighbors and the T3 golden trace as the existing terms of eval-routing.md say | See [eval-routing.md](../skills/skill-extraction-workflow/references/eval-routing.md) |
| Periodically (locally, optional) | The whole behavior track + `make eval-health` | A descriptive dashboard for finding "where to look" |

**The only way from advisory to deterministic**: a finding of the behavior track does not become "an LLM verdict that blocks" (`eval/AGENTS.md` forbids it, because judging open meaning with heuristics does not converge). To strengthen it, **distill the finding into a deterministic invariant** in the tests track (a wording anchor, a structural gate or a registered test), with the predicate anchored to an invariant this repository owns.

## A minimal record for measuring

Before you claim that a change to a skill is "better", record at least the following (`plan.json` and `report.md` of `make eval-paired` cover the first five; the owner of the change records the decision):

| Field | What it must answer |
|---|---|
| Unit of comparison | What is the same task, the same input and the same candidate boundary? |
| Baseline / candidate | Versions, configuration, model and run conditions of both candidates |
| Quality result | Correctness, acceptance result, defects or regressions; quality is judged first |
| Efficiency and autonomy | Time, turns, tool calls and human involvement; compare only what is measured the same way |
| Confounders | Did the corpus, model, permissions, environment or tool versions change? |
| Decision | Keep, revert or keep observing, and who decides |

Quality, efficiency, autonomy and human involvement cannot be traded for each other freely. When quality misses the bar, fewer tokens, more speed or a higher combined score cannot make up for it.

## Using the health roll-up correctly

`make eval-health` combines the signals present from the structural checks, T1, T2 and T3. It keeps one weighted value from 0 to 10 and its history for the same corpus and the same dimensions, so that you can quickly find "where to look". It is a **descriptive dashboard**, not a final verdict on the repository:

- A skipped dimension does not count as passed; the report must show which dimensions this run really included.
- When the task bank, the golden traces or the dimensions present change, reset the baseline for comparison; you cannot read a trend across different rulers.
- The combined value does not go into `check-ccl-skills.sh`, and does not replace T1, structural checks, behavioral evidence, acceptance or human judgment.
- Do not claim from it alone that "the repository got better or worse overall"; go back to the dimension, the task results and the minimal record above.

## How to run it

```bash
make eval-routing
make eval-routing-bank
make eval-golden-trace
make eval-health
make eval-paired BASE=<ref> CANDIDATE=<ref> OUT=<private directory outside the repository>
```

For inputs, exit codes, anti-gaming fields and the report schema, the [routing eval contract](../skills/skill-extraction-workflow/references/eval-routing.md) decides.
