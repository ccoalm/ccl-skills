# F4 skill effectiveness harness

> This page is the current official definition of F4. Owner: `skill-extraction-workflow`. The executable contract is in [eval-routing.md](../skills/skill-extraction-workflow/references/eval-routing.md).

Structural checks prove only that skills load, references resolve and routing relations meet deterministic constraints. On their own, they cannot prove that an agent picks the right skill in a real task, carries it out correctly or delivers better work. F4 measures each of these questions separately, because one score cannot stand in for different kinds of evidence.

## What each part answers

| Layer | The question it answers | How it runs and is judged | What it means for a merge |
|---|---|---|---|
| **T1 static routing analysis** | Does the routing graph have structural errors that can be decided for certain? | `make eval-routing`; no LLM, repeatable results | Objective failures block, such as an explicit redirect to a skill that does not exist, or an exact trigger that two skills claim with nothing to resolve it |
| **T2 frozen routing task bank** | With the current descriptions, does a cheap grader route fixed utterances to the expected owner? | `make eval-routing-bank`; model output is a compatibility signal, not ground truth | The runner is always advisory. The owner, risk or review gate that a change already has decides whether a result becomes a condition for landing it |
| **T3 golden trace** | Does a real agent, with the complete skills and hooks, reach the expected routing structure? | `make eval-golden-trace`; real replays, not deterministic, judged by a person | The runner is always advisory; destructive or security problems have their own deterministic gates, which block separately |
| **B body compliance probes** | Once a skill is active, does the agent really follow the hard rules in its body when it classifies and produces work? (This includes paired classification probes for the product-rd stop predicate) | `make eval-body-compliance` (a subset: `--ids a,b`); the body is the prompt, and each probe is scored by its marker contract | The runner is always advisory (the contract in `eval/AGENTS.md`: nothing in that directory may become a merge gate) |
| **P paired outcome evaluation** | In the same synthetic task, how does the state the agent leaves behind differ between three cases: the plugin before the change, the plugin after the change, and no plugin? | `make eval-paired`; a real agent works in a synthetic git world and is scored by the state of that world afterwards. Each run's own structured events and a canary in the instruction files verify isolation. Every check in the task bank `eval/paired-tasks/` comes with a bad trajectory that turns it red | The runner is always advisory; the paired comparison reports only counts and an uncorrected Fisher p, which is not a conclusion about significance |

"Does the runner exit non-zero" and "may this change land" are two different things. T2, T3 and B do not treat a grader or the output of one agent run as ground truth, so a miss never makes F4 block a change by itself. A change's own owner, risk or review gate may decide in advance that some T2/T3/B evidence is part of this round's acceptance criteria. That gate then decides whether the change lands, and records the reason.

## Limits of each layer

### T1: block only objective failures

| Finding | Verdict |
|---|---|
| An explicit `Skip → X`, but X is not installed | blocking |
| Several skills claim the same normalized trigger, and no redirect between them resolves it | blocking |
| Fuzzy overlaps in wording, suspected dead links in prose, exact collisions already resolved | advisory |

The script `skills/skill-extraction-workflow/scripts/eval-routing.rb` decides. It reports `blocking` in only two places, a dangling redirect and an unresolved exact collision; a resolved collision is advisory. This table used to list a third blocking case, "`Skip → X`, but X does not claim that routing family at all". Only the document ever said so: the runner never implemented it and checks only whether the target is installed. The row has been removed. Before you change this table, read the runner; do not work the other way round.

T1 must cover the whole repository, because routing depends on the whole graph: a hub skill works only if its neighbors neither take over nor miss the same family of triggers.

### T2: evidence of stability and comparison with neighbors

- The grader has a fixed model and parameters, and returns a structured choice, a confidence and a short reason.
- Each task carries `frozen_at_sha` and its source. When one change edits both a description and the task bank, the new or changed tasks are not regression evidence in this round.
- When you compare a routing failure before and after a change, get at least 10 valid baseline runs by default; runs that time out or cannot be parsed do not count. If you use another sample size, record the reason with the artifact.
- Measure the final wording again; results of an intermediate draft must not be reused.
- By default, run each affected neighbor at least 3 times before the change and 3 times after it. If a neighbor regresses, that is a separate finding for the owner, risk or review gate that actually applies in this round.
- To delete or re-judge a frozen case, you must add a row with the ruling to the register in the same round. For the rule and its deterministic check, see the `regressions-are-sacred` entry in `eval-routing.md`.
- Bind each run to the runner, the identity of the grader, the fingerprint of the candidate and the location of the raw artifacts.

Nothing here warns a few times and then starts to block automatically, and F4 creates no general merge gate of its own. The gate already responsible for the change decides whether to block. It weighs how certain the result is, the risk of a false alarm, the criteria registered in advance and the consequences.

### T3: look at structure, not for identical transcripts

- Assert which skills should load and which must not, which classes of commands are allowed, and where destructive behavior stops.
- Do not assert exact wording, the exact order of ordinary steps or a fixed number of tool calls.
- Keep the raw replay for `PASS`, `FAIL` and `INCONCLUSIVE` alike; one result is not a stable conclusion.
- T3 can serve as before/after evidence for routing behavior, but you may call a miss a RED baseline only if you really observed it on the old candidate.

## Two tracks of evidence, and when each runs

Evidence of skill effectiveness in this repository comes on two tracks. They measure **different ways to fail**, and neither replaces the other:

- **Deterministic track** (tests): `check-ccl-skills.sh` + the registered `test_*.sh` suites. They pin **wording and structure**: contract anchors, entrypoint anchors, firing-path anchors in the register, and size ratchets. CI runs all of them on every PR, and an objective failure blocks.
- **Behavior track** (evals): T2/T3/B/P. They measure **use and behavior**: whether a fixed utterance routes to the expected owner, whether a real agent reaches the expected structure, and which side of a rule a case falls on. They need the local `claude` CLI and credentials, which CI runners do not have. They therefore **do not run in CI and have no automatic schedule**; the triggers below tell you when to run them.

We tested where each track stops. We applied a mutation that added a sentence to cancel the meaning of the stop predicate, and kept the word count the same. Every check in the deterministic track still passed. The B probes, given the same mutation, did not see a real agent change its behavior either (n=2 mutations × 2 probes, a small sample). The first run of B, on the other hand, did report a FAIL on real output, so the probe set can fail and the oracle works. In short, **anchors tell you whether the text was touched, and probes tell you whether behavior has drifted**. Neither track can detect an edit that changes neither anchored wording nor behavior.

**What runs when** (who runs which part):

| When | What to run | Why |
|---|---|---|
| Every PR (CI) | The whole deterministic track (including T1) | A check may block only if it can be decided objectively |
| A change touches a hard rule or stop predicate in a skill's body | The B probes for that skill (`--ids`), by hand on your machine | One way to fill in the behavioral evidence row; the gate the change already has decides what to do with the result |
| A change alters how an agent works in a task, and the state left behind shows the outcome (cleanup, isolation, branch protection and so on) | `make eval-paired`: BASE is the commit before the change, CANDIDATE the commit with it. If no task in the bank covers the behavior, add a task and pass `--check-oracles` before you run it | One way to fill in the behavioral evidence row. If both plugin arms always pass and only the off arm differs, the task cannot detect the difference this text makes |
| A change touches a routing surface (description/redirect) | T1 must pass (it is already in the checker); choose T2 comparisons with neighbors and T3 golden traces by the existing terms of eval-routing.md | See [eval-routing.md](../skills/skill-extraction-workflow/references/eval-routing.md) |
| Periodically (locally, optional) | The whole behavior track + `make eval-health` | A descriptive dashboard for finding "where to look" |

**There is only one way to turn an advisory finding into one that blocks.** A finding from the behavior track never becomes an LLM verdict that blocks; `eval/AGENTS.md` forbids that, because judging open meaning with heuristics does not converge. Instead, **turn the finding into a deterministic invariant** in the tests track: a wording anchor, a structural gate or a registered test. Its predicate must rest on an invariant this repository owns.

## A minimal record for measuring

Before you claim that a change to a skill is "better", record at least the following (`plan.json` and `report.md` of `make eval-paired` cover the first five; the owner of the change records the decision):

| Field | What it must answer |
|---|---|
| Unit of comparison | What is the same task, the same input and the same candidate boundary? |
| Baseline / candidate | Versions, configuration, model and run conditions of both candidates |
| Quality result | Correctness, acceptance result, defects or regressions; quality is judged first |
| Efficiency and autonomy | Time, turns, tool calls and human involvement; compare only numbers counted the same way |
| Confounders | Did the corpus, model, permissions, environment or tool versions change? |
| Decision | Keep, revert or keep observing, and who decides |

You cannot freely trade quality, efficiency, autonomy and human involvement for each other. If quality misses the bar, fewer tokens, more speed or a higher combined score cannot make up for it.

## Using the health roll-up correctly

`make eval-health` combines whatever signals it has from the structural checks, T1, T2 and T3. It keeps one weighted value from 0 to 10, and shows how that value changed for the same corpus and the same dimensions, so that you can quickly see where to look. It is a **descriptive dashboard**, not a final verdict on the repository:

- A skipped dimension does not count as passed; the report must show which dimensions this run really included.
- When the task bank, the golden traces or the dimensions present change, reset the baseline for comparison. A trend means nothing once the ruler has changed.
- The combined value does not go into `check-ccl-skills.sh`, and does not replace T1, structural checks, behavioral evidence, acceptance or human judgment.
- Never claim from it alone that the repository got better or worse overall. Base the conclusion on the dimension concerned, the task results and the minimal record above.

## How to run it

```bash
make eval-routing
make eval-routing-bank
make eval-golden-trace
make eval-health
make eval-paired BASE=<ref> CANDIDATE=<ref> OUT=<private directory outside the repository>
```

The [routing eval contract](../skills/skill-extraction-workflow/references/eval-routing.md) defines the inputs, exit codes, anti-gaming fields and report schema.
