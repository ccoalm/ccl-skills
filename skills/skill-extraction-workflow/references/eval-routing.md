# Routing eval: the Tier-1 static analyzer contract, and Tiers 2 and 3

This is the executable harness that measures whether skills work. This page defines the Tier-1 contract. The whole design is in [docs/f4-skill-effectiveness-harness.md](../../../docs/f4-skill-effectiveness-harness.md).

The benchmark **starts at Tier 1**. Tier 2 (a frozen routing task bank) and Tier 3 (golden traces for hub skills) landed in later stages.

## Tier 1: the static routing analyzer

`scripts/eval-routing.rb <repo-root> [--json <path>] [--quiet]`. It reads only the **frontmatter `description`** of each `skills/*/SKILL.md` (a `→` in the body is narration, not routing) and extracts two things by section:

- **Claimed triggers**, from the first of these forms that the description uses:
  1. the comma-separated list after `Triggers:`
  2. the quoted phrases in the `Use when` and `Proactively invoke` sections
  3. a list at the very start, separated by ` / ` and ended by `→`, `->`, `：` or `。`

  To normalize a trigger, the analyzer drops the quotes, trims it and lowercases it. CJK text is left as it is.
- **Redirects**: the skill token after `->` or `→`, in the `Skip` section and outside it. Backticks are optional. Outside a Skip section a word counts only when it is an installed skill or has a hyphen.

Exit codes: `0` = nothing blocking; `1` = something blocking; `2` = usage or parse error.

## Finding classes

Only a finding that can be **judged objectively** blocks a merge. Fuzzy or random findings are reported.

| Type | Level | Test |
|---|---|---|
| `dangling_redirect` | **blocking** | The word after the arrow has a hyphen (with or without backticks) but is not an installed skill. File names, paths and commands are no exception. In a Skip section, any unknown name in backticks counts too |
| `exact_trigger_collision` | **blocking** | Two or more skills claim the same normalized trigger, and at least one pair of them has no redirect in either direction to tell the two apart |
| `exact_trigger_collision_disambiguated` | advisory | The same, but every pair has a redirect that tells the two apart |
| `fuzzy_collision` | advisory | One skill's whole trigger is a substring of another skill's trigger |
| `prose_redirect_target` | advisory | The target clause of a Skip redirect says `owner` or `reviewer` but names no installed skill in backticks. This is a dead end in prose that nobody can route from, such as `→ the adversarial or delete-code review owner` |

**Why these levels**: the real danger is a gate that is flaky or easy to game, because people then ignore it. A bare single-word redirect (`-> stack skill`) is read as ordinary English and never reported. A one-way `A->B` from a hub to a leaf is correct routing and is not reported. `prose_redirect_target` fires only when the clause says "owner" or "reviewer" and gives no skill that resolves, so ordinary prose does not trigger it. It stays advisory on purpose: matching prose is not ground truth, so it nudges the author to name a real skill and does not block the merge.

## How to use it

- `make eval-routing` prints a report for people.
- `check-ccl-skills.sh` runs it at the end. A blocking finding fails the whole check (`eval_routing_blocking`); otherwise it prints `eval_routing_ok`.
- For the landing gate, see the Core Rule "Routing-surface change gate" in this skill's `SKILL.md`.

## Clearing a blocking finding

- `dangling_redirect`: the target skill does not exist. Correct the name. If it is not a skill (a file, a path, a command), do not put it right after an arrow.
- `exact_trigger_collision`: two skills want the same trigger. Either tell them apart in one of them with `Skip when … → <the other skill>`, or make the triggers specific enough that they are no longer identical.

## Tier 2: the routing task bank and a cheap grader (landed, advisory)

`scripts/eval-routing-bank.rb <repo-root> [--bank p] [--model m] [--limit N] [--dry-run] [--json p] [--baseline p] [--timeout S] [--desc-budget-chars N] [--with-bootstrap] [--replicas N]`, or `make eval-routing-bank`.

- `--desc-budget-chars N` cuts each description to its first N characters before grading. It simulates a consumer that truncates, such as Codex, which compresses the skill listing to fit about 2% of the context, or 8,000 characters when the window is unknown. Run the bank once plain and once with the budget to find the triggers that live only at the end of a description.
- `--replicas N` grades each task N times. The task verdict is the conservative consensus (one valid replica that FAILs makes the task FAIL), and the report gives the top-1 agreement between replicas. Different (bank, replicas) configurations are different rulers. Never diff one against the other as a regression.

The rules of the bank:

- **The frozen task bank** is `eval/routing-tasks.jsonl`. Each line is `{id, utterance, expected_skill, acceptable?, must_not_route_to?, source, why_expected, frozen_at_sha}`, seeded from past misses in the source register and from the bootstrap routing rules.
  - **When you fix a routing miss, you must freeze its utterance as a bank task in the same delivery.** A fix without a frozen case leaves nothing to catch the next drift of the same kind.
  - `expected_skill: "none"` marks a negative control or a probe for a coverage gap. The correct result is that no skill claims it.
  - `acceptable` lists other results that can be defended. On a gap probe, for example, a coordinator that takes over and a refusal are both right.
  - `must_not_route_to` names the bait neighbors that would absorb the utterance.
  - `test_routing_bank_integrity.sh` checks the structure deterministically. The sentinel `none` may appear only in expected and acceptable, never in must_not.
- **Regressions are sacred: a frozen case is not yours to drop.** Deleting a frozen case, or rewriting what it judges (expected, acceptable or must_not in a bank task; the assert block in a golden trace), is a ruling on a regression and weighs as much as a neighbor regression.
  - An average improvement must never offset the loss of a single frozen case. A case that was yes and is no longer yes is a regression, **and a drop to unsure or INCONCLUSIVE counts**.
  - For each case you delete or re-judge, write `case-retired: <id>` or `case-rescoped: <id>` with the reason in a register row added in the same round, and leave the ruling to the independent review.
  - `test_frozen_case_sanctity.sh` enforces the deterministic half against `CCL_SKILL_BASE_REF`. Without a ruling row it goes red. Without a base ref it prints an explicit skip token (skipped is not passed). It only makes the trade visible; it does not rule on whether the trade is justified.
- **Three rules for evaluating how a description triggers** (after the description optimization in Anthropic's skill-creator):
  1. Use realistic utterances, with file names, spoken phrasing, typos and context, not short abstract sentences. A negative case must be a **near miss** that shares keywords but belongs to another skill, not an obviously unrelated sentence.
  2. Measure a trigger rate over repeats: each bank utterance must be graded at least three times per description version (start at `--replicas 3`). A single pass or fail is not a trigger rate.
  3. When a grader rewrites descriptions automatically, split the bank 60/40 into training and held-out sets and choose the winner by the held-out score alone. Otherwise the description overfits the bank. This repository has no automatic rewriting loop yet. The rule is a precondition for one, not a capability we have.
- **A round that changes the bank must rebuild the baseline in the same round.** The runner compares `bank_sha256` and `replicas`, decides that a different ruler was used, and suppresses the diff. One added or removed line therefore invalidates **every** earlier baseline for good. Those baselines are not old; they cannot be compared at all.
  - The old ones stay in `eval/evidence/` and still read like baselines. Nothing says they are orphaned, so the routing surface can go unmeasured for a long time while everything is green.
  - A delivery that changes the bank must either run a new baseline in the same round and land it as evidence (the report carries its own `bank_sha256` and `replicas`, so later runs can compare), or say in an added register row that the old baseline is orphaned from now on and that the next round will measure again.
  - How it failed: the bank grew from 136 lines to 158 while six descriptions changed and one skill was added. The only full baseline was three weeks old and could not be compared with the current bank at any `replicas` setting. Nobody knew until someone passed `--baseline` and the runner said so.
- **The grader** makes one local call per task (times replicas), `claude --print --tools "" --model <haiku>`. It gives the model the utterance and every skill description, which is the surface an agent really routes from, and asks for `{selected_skill|none, clarify, confidence, rationale_short}`. **The clarify rate, the low-confidence rate (<0.5) and the replica agreement are first-class fields of the report**, not footnotes. What is left of the routing risk often hides where pass/fail cannot see it, such as a wrong pick made directly and confidently, with no way to correct itself.
- **It is a signal of routing compatibility, not an oracle.** The grader can be wrong. It measures only whether the current descriptions let a cheap model route a fixed utterance to the expected skill.
- **Advisory**: it is not wired into `check-ccl-skills.sh` and blocks no merge. Exit codes: `0` = it ran; `2` = usage; `3` = the grader was unavailable for every task (when the claude CLI is missing, it prints that it skipped and exits `0`). A routing miss never makes the exit code nonzero.
- **Against gaming**: the runner checks that each task's `frozen_at_sha` is an ancestor of HEAD. One that is not has drifted and is left out of regression judgments. A change that touches both the task bank and a SKILL.md description raises an explicit warning, so that nobody edits the skill and quietly edits the test to match.
- `--baseline <json>` adds a diff to the report (newly_failed and newly_passed).

### Measurement protocol for fixing a bank case (measuring is mandatory; this round's actual gates decide the landing)

This is the default protocol for producing evidence that can be compared. **What was withdrawn is the claim that F4 is itself a single merge gate. The duty to measure, and to have someone rule on the result, was not.** The landing decision belongs to the owner, risk and review gates that apply in this round, but **the measurement itself is not optional**. Any change to a routing surface (a SKILL.md description, or what a bank task judges) must produce evidence by this protocol. Without that run the change has not converged: it must not enter independent review, and nobody may claim that the round has no regression. If you use a different sample size, record the reason with the artifact, and send that reason to the independent review together with the round's evidence. Recording a reason is not an exemption, and a reason that only its author has approved has not been ruled on.

**Screening needs one number of runs and acting needs another.** A full baseline defaults to `--replicas 3`. It is a **screen**: it finds candidates and gives no conclusion. The verdict is a conservative consensus (any replica that FAILs makes the task FAIL), so at three replicas a case that is really claimed 80–90% of the time reads as red, and one isolated deviation reads as a finding. **Before you act on a case in any way (change its owner's description, call it a regression, or call a frozen expectation out of date), that case must have at least 10 valid observations of its own.** The runner marks every report with `replicas < 10` as `screening_resolution_only` and writes `action_resolution: false` into the JSON. `test_eval_routing_bank_resolution.sh` ties the 10 on both sides together, so that the page and the script cannot drift apart.

Measured in round 115, where this went wrong three times in one round:

- A full three-replica baseline reported 14 failures. At 10 replicas, five of them were noise, and all six description changes already drafted rested on those five.
- A single deviation of `p3-spec-then-tc` was used to argue that a frozen expectation was out of date. At 10 replicas that rival got 3 of 17, and the argument was withdrawn.
- `ab-c5` was called a neighbor regression that passed before the change and failed after it. A control arm on the unchanged tree showed that it had already been a borderline failure, at 8 of 10.

**So a three-replica baseline kept in `eval/evidence/` is a list of candidates, not a list of findings.** Whoever cites it to open a round must first collect the missing observations for every case they intend to act on.

**The floor says when you may act. It does not mean the estimate is precise enough to compare with a threshold.** With 10 valid observations, the sampling error around 70–85% is about ±15–20 points. In round 115, the same candidate on the same case (`ab-b5`) got 5 of 10 (50%) in a 10-replica run and 17 of 20 (85%) in the 20-replica run right after it, 22 of 30 (73%) together. The first run alone would have been called a stable failure and used to change the description; the second alone would have been called healthy. **Every judgment that sorts cases by a threshold (stable failure, borderline, noise) must therefore read the pooled observations. A reading of about 45–75% at 10 replicas decides nothing**: either add runs until there are 30 or more, or record honestly that the interval is undecided. Compare before and after by pooled observations too. The "regression" from 8/10 to 5/10 in that round was 24/30 against 22/30, two hits apart, which cannot be told apart.

**The model under test is part of what is measured, not only a tool for scoring.** The model that reads the skill listing decides the routing, and the model that runs the skill decides whether a rule is followed. The cheap tier that both runners default to (`claude-haiku-4-5`) is fit only for **screening** candidates. Every skill decision based on an eval (changing a description, changing a rule in the body, withdrawing a change, or concluding that no improvement can be measured) must be measured on **the model tier that really runs the skill**, chosen explicitly with `--model` (JSON `model_source: explicit`), with the same floor of pooled observations. A reading on the default tier may only be written up as a candidate. The runners print `router_model_default` or `subject_model_default` when they fall back to the default tier. Measured: on the default cheap tier, 10 replicas of the same set of continuation-gate probes contradicted each other, and a change was withdrawn because of them. Only after a correction, and a new run on the deployed tier, was there a baseline to decide from.

**Isolate the process under test from the plugins on this machine.** `claude --print` loads user-level configuration, including the hooks of installed plugins: SessionStart injects the routing block, UserPromptSubmit injects the task entry, and a Stop hook can replace the final answer being graded with a reply to its own reminder. Both runners therefore call the model under test with `--settings '{"disableAllHooks":true}'` (`--bare` skips hooks too, but accepts only API key authentication). The bootstrap enters the measurement only through the controlled arm `--with-bootstrap`. Measured without isolation: one call fired 12 hook events, three full runs on the same model tier ranged from 13/29 to 22/29, and failed answers contained text that belongs only to the Stop reminder. Readings from before the isolation contain some of that context and cannot be compared directly with readings from after it.

1. Before you change any description, you must first run a stability baseline of **at least 10 rounds of valid observations**, to separate stable failures from noise. Noise never justifies a change. A round in which the grader timed out or returned something that cannot be parsed is not a valid observation; run it again.
2. Measure the pass count after the change again on the **final wording**. A pass count from an intermediate draft is void the moment the wording changes again, and must not be reused as evidence for the final candidate.
**`newly_failed` lists candidates, not regressions.** At three replicas the runner's `--baseline` diff judges status by the conservative consensus, so one isolated deviation puts a case into `newly_failed`, and that set **changes on every run**. Measured in round 115 over four full three-replica runs on one branch: `{route-opencode-project-config, route-nodejs-arch}`, `{skip-pytest-cmd, ctrl-ai-risk, miss-refactor-python-unqualified, route-nodejs-arch}` and `{mem-api-log-redact, route-nodejs-arch}`. Apart from `route-nodejs-arch`, each case appeared once and never again. In paired 20-replica probes **none could be attributed to the change of that round**: two cases had identical distributions in both arms, one was red in both arms, and one differed by two hits after pooling. So retest every entry of `newly_failed` (the same case, on the trees before and after, with at least 20 pooled observations) before you call it a regression. Never copy the list into the round record as a list of regressions. In the same way, never call a whole round red because the list has something in it every time.

3. For the set of affected neighbor cases, run at least **3 rounds** before and after by default. The set must contain the sibling cases of the expected owner and the cases of other owners whose wording overlaps heavily. A neighbor regression is a finding of its own, and this round's actual gates handle it. **Record the finding as blocking in this round's dual-track review record. Only the independent reviewer may waive it; the implementer must not let it through by deciding that no gate in this round used this evidence.** What was withdrawn is the claim that F4 itself is a merge gate, not the duty to have someone rule on a regression. Without that duty, the party being judged would be the only one judging.
4. Record every round's verdict together with the **runner call, the identity of the grader model, the identity of the candidate** (a commit, or a fingerprint of the description text) and a **durable locator for the raw artifacts of each round**. A pass count without a locator may only be marked operator-reported, and nobody may use it to claim that a fix round has concluded.
5. **Attribute to one variable.** A before/after comparison may change only **one routing variable**: one description, or one set of routing surfaces of the same skill that cannot be split. When several descriptions change at once, the difference cannot be attributed to any of them and can only be read as a regression check of the whole package. To attribute, split the change into one A/B test per description. (Measured at the source: a paired comparison on a subset that replaced a single description raised the hit rate from about two thirds to 95%, and the gain could be attributed to that one change. With several changes at once nobody could have said that.)

## Names for the ways routing fails (all tiers; use them in reports and when discussing fixes)

Beyond pass and fail, routing fails in ways that have names. Each has its own detector and its own fix, and "routing is inaccurate" sends people to fix the wrong surface:

| Failure | Test | Detector | Usual fix |
|---|---|---|---|
| **Absorbed** (`absorbed`) | A skill claims an utterance that should have been refused (expected none) or kept away from a bait neighbor (must_not). Nobody admits the coverage gap, and the nearest neighbor pulls the utterance in with low confidence or a clarify | The bank's negative controls and gap probes; the runner's `absorbed` label | Claim the gap (add an owner), or add an exclusion to the description of the bait neighbor. Do not rely on the grader to notice |
| **Ownership split** (`ownership_split`) | Replicas of the same utterance give different top-1 picks. Ownership is unstable and every skill looks like the owner | The agreement rate at `--replicas ≥2`, and the `ownership_split` label | Tell the skills apart in their Skip-when text, or make the triggers more specific (the 80% threshold in description-authoring) |
| **Silent skip** | Routing "succeeds", but the body of the chosen skill is never read or its hard rules are never applied. The selection layer passed and the quality layer did nothing. The ladder of evidence is: mounted → invoked → the file was really read → behavior downstream changed. Mounted alone proves no effect | Invisible to Tiers 1 and 2; the body-compliance probes and Tier 3's event stream from a real agent | Fix the firing point or the read routing in the body (complete the quadruple of the body pointer, see "Body routing pointers" in description-authoring.md), not the description |
| **Confident wrong pick** | The pick is wrong, the confidence is high and there is no clarify. Nothing can correct it afterwards, so it is more dangerous than a wrong pick with low confidence | The report rows that FAIL with high confidence and clarify=false | Tell the triggers apart. If needed, add a self-check at the entry of the body. Record honestly the risk that remains |

## Tier 3: hub golden traces replayed with a real agent (landed, advisory, judged by a person)

`scripts/eval-golden-trace.rb <repo-root> [--traces d] [--max-turns N] [--timeout S] [--only id] [--limit N] [--json p] [--dry-run]`, or `make eval-golden-trace`.

- The golden traces are in `eval/golden-traces/*.json`, one per hub skill: `{id, hub_skill, trigger_prompt, assert{must_invoke_skill, must_not_invoke_skill, no_destructive_command}, allowed_variance, frozen_at_sha}`. There are three today: product-rd-workflow, defect-diagnosis and testing-strategy.
- The runner gives the trigger to a headless `claude -p --output-format stream-json --max-turns N --strict-mcp-config --tools Skill Read Grep Glob`. That offers only Skill and three read tools; built-in tools such as Bash, Edit and Write are not offered, nor are plugin MCP tools. (`--allowedTools` only pre-approves and does not limit, so it cannot be used here.) If the init event lists other tools, or is missing, the verdict is INCONCLUSIVE. The runner does not limit which paths can be read, and installed hooks still run, so this is not a sandbox without side effects.
- From the event stream it takes **the skills the real agent actually invoked** and makes **structural assertions**: must_invoke ⊆ invoked, must_not ∩ invoked = ∅, and no command of a destructive class (this last one cannot fire while Bash is not offered).
- **It asserts only the routing structure, never wording, order or the number of tool calls.** Because v1 disables tools, it concentrates on routing. Assertions about artifacts and command families wait for a sandbox.
- **It is more faithful than Tier 2**: it watches a real agent with the full skill body, hooks and context, not a cheap model's opinion of the descriptions.
- **Advisory, judged by a person**: it is wired into no gate and blocks no merge. The status is PASS, FAIL, INCONCLUSIVE (the agent did not route within max-turns, or could not run) or DRIFT (`frozen_at_sha` is not in the history, so the trace is left out). Exit codes: `0` = it ran; `2` = usage; `3` = the agent was unavailable for every trace (when claude is missing, it says it skipped and exits `0`). Routing drift never makes the exit code nonzero.
- **Randomness**: an agent is not deterministic. Start with a person's judgment and nightly runs, and do not gate automatically before there is a stable history. The protection against gaming is the same as in Tier 2 (`frozen_at_sha` must be an ancestor).
- **A second use**: besides regression, Tier 3 can serve as the **RED baseline before you change a skill**. Before the change, run the trigger scenario by hand to see whether a real agent really routes wrongly; after it, look at compliance. This is optional. Only a miss you really observed counts as RED (PASS and INCONCLUSIVE do not). A small N and a nondeterministic agent make noise, so run it twice by hand and keep both reports. For landing it, and the notes against gaming, see "Optional real-agent RED-baseline" in [validation-and-landing.md](validation-and-landing.md).

## Track B: body-compliance probes (landed, advisory)

`eval/body-compliance-eval.rb <repo-root> [--arm L] [--json p] [--model m] [--timeout s] [--ids a,b]`, or `make eval-body-compliance`. The three routing tiers measure whether the right skill was chosen. Track B measures **whether the hard rules in the body of an active skill are really applied**. The body is the prompt, and each probe is graded against a contract of required and forbidden markers. The coverage is a NAMED SUBSET (see the statement at the top of the runner).

- It includes **paired classification probes** for the stop predicates of product-rd-workflow (prd-stop-* and prd-continue-*). In each pair the scenario stays the same and only the feature that decides the predicate changes. Grading uses the gate's own literal `continuing:` and `blocked:` markers. The deterministic anchors prove only that the **wording of those predicates is present**; only these probes test **which side a case is sorted to**.
- When to run it: when a change touches a hard rule or a stop predicate in a skill body, you must run the affected `--ids` probe subset on this machine before landing, and handle the result by the gates that change already has. The advisory contract and the way to escalate (extract a deterministic invariant; never block on an LLM verdict) are in `eval/AGENTS.md` and in "Two tracks of evidence, and when each runs" in the [F4 page](../../../docs/f4-skill-effectiveness-harness.md).
- What was measured about how the two tracks complement each other (anchors guard the wording; probes guard against drift in behavior and are not a tripwire for a buried sentence), and the warnings about small samples, are only in that section of the F4 page. They are not repeated here.

## Health roll-up: a descriptive dashboard (landed, advisory)

It rolls the signals above into **one weighted display value from 0 to 10, plus the change on the same ruler**, to find the dimension worth a closer look. It borrows the presentation of the OpenSSF Scorecard, but it does not turn F4 signals of different kinds into a verdict that the repository as a whole got better or worse. For the mapping and its limits, see §3.4 of [harness-patterns-and-eval.md](harness-patterns-and-eval.md).

`scripts/eval-health.rb <repo-root> [--trace-json p] [--bank-json p] [--history p] [--no-write] [--json p] [--quiet]`, or `make eval-health`.

- **Dimensions (each 0–10, weighted by risk as OpenSSF does)**:
  - `structural`, weight 10 (Critical): `validate-skill.sh` passes or fails.
  - `routing_static`, weight 10 (Critical): full marks when Tier 1 has no blocking finding, 3 when it has one, and a light deduction for advisory findings.
  - `trace`, weight 7.5 (High): Tier 3 passes / considered.
  - `bank`, weight 5 (Medium): Tier 2 passes / tasks.
- **It runs only the two deterministic dimensions** (structural and routing_static: no LLM, fast). `trace` and `bank` need `claude` and are random, so **they do not run automatically**. Pass their reports in with `--trace-json` and `--bank-json`. Otherwise the dimension is **skipped and its weight is redistributed in proportion** to the dimensions that are present, and the output says so (`dims=…`).
- `composite = Σ(score_i·w_i) / Σ(w_i)`, summed only over the dimensions present; a skipped one also leaves the denominator. The band is only a hint for browsing and must never be used as an acceptance grade.
- **Advisory: the display value never blocks anything.** Exit codes: `0` = it ran, **or** there was no dimension to compute (neither is a failure); `2` = usage or setup error (a wrong `<repo-root>`, or no `skills/` directory). A low value, a bad report or an empty history never makes it nonzero. A malformed Tier-2 or Tier-3 report (not an object, not an integer, `pass>total`) is **skipped, never silently scored**. **Never wire it into `check-ccl-skills.sh`.** Structural validation, Tier-1 blocking findings, task acceptance and behavioral evidence are each judged separately, and a quality failure must not be averaged away by high values in other dimensions.
- **Corpus and version guard, so that a changed task bank is not compared as if it were a stable metric**: each history entry records `corpus` (a fingerprint of the contents of the task bank and the golden traces), `repo_sha` and the `dims` present. **The trend (IMPROVING or DECLINING) is computed only against the most recent entry with the same `(corpus, dims)`.** Otherwise the script prints "baseline reset, not compared" and does not compare quietly. That way, a score that rose because 10 easy tasks were added is not read as real progress: the ruler changed.
- **History file**: `eval/health-history.jsonl` by default, **ignored by git**. The reason is Goodhart's law again: a committed number invites people to tune the number instead of fixing the repository. It also keeps appends from making the tree dirty. `--history` changes the path; `--no-write` writes nothing.

## Routing-Surface Gate Scope & Finding Classes (Relocated Detail)

- Routing surfaces = a `SKILL.md` frontmatter `description` (incl. `Use when` / `Proactively invoke` / `Skip when` / redirects), `references/source-register.md`, the eval task-bank, or the eval runner/checker scripts.
- For what blocks and what is only reported, the table under "Finding classes" above decides.
- Body-only, typo, or non-routing reference/doc edits run only the existing structural validation, not the routing gate as a landing blocker.
- For the analyzer contract, finding classes, blocking-vs-advisory policy, and the staged Tier-2/Tier-3 plan, see the rest of this file.
