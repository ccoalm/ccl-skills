# Finding and fixing bugs

> **When to come here**: a bug, an error, a regression, a flaky test, a production problem, or a root cause to find. Start with [`defect-diagnosis`](../skills/defect-diagnosis/SKILL.md).
>
> The rule that matters most: **read first-hand evidence of the failure before you say what caused it**. That means the assertion's Expected/Actual and the real stack trace. Do not name a root cause from a guess, or because an AI said so.

## When to use it

- You have a bug, an error, a problem to reproduce, a production issue, a failing or flaky test, or something that "worked yesterday".
- You have a stack trace, a red CI run or a description of odd behavior, even if nobody said "debug".
- You are about to act on a cause or fix that an LLM or agent proposed ("Cursor says it's because of X", "the AI suggests changing this"). **A cause from an LLM is a hypothesis, not a verdict**, so you still reproduce the failure and verify it.

**Skip it** when the user has **verified the root cause first-hand** (an LLM's claim does not count) and only wants the patch.

## The steps at a glance

| Step | What you do | Hard rule |
|---|---|---|
| 1 Reproduce | Find steps that trigger the failure reliably | If you cannot reproduce it, you have not located it |
| 2 First-hand evidence | Read the assertion's Expected/Actual and the real stack trace | Do not name a cause from a guess or from "the AI said" |
| 3 Isolate | Narrow it to the smallest trigger | — |
| 4 Hypothesize | Propose root causes, or assess ones you were given, an LLM's included | An LLM's hypothesis is a hypothesis, not a conclusion |
| 5 Instrument and verify | Confirm cause and effect with logs, breakpoints or a minimal experiment | Change code only after the real cause is verified |
| 6 Minimal fix | Change as little as possible, with no extra polish | Do not hide the failure behind a workaround |
| 7 Prove it is closed | Run tests that show it is fixed and nothing else broke | No evidence, no claim that it is fixed |
| 8 5 Whys | Keep asking until you reach something you can prevent | "The agent was careless" is not a root cause |
| 9 Route the prevention | Send reusable lessons to the extraction skill and regression cases to test-artifact-management | — |

The table lists what each step produces. The diagram adds the loops and the mitigation branch:

```mermaid
flowchart TD
  BUG["Bug / error / flaky test / production issue"] --> REP{"Can you reproduce it reliably?"}
  REP -->|"No, and production is still on fire"| MIT["Mitigate first: roll back / flag off / shed traffic (allowed before the cause is known)"]
  MIT --> REP
  REP -->|"No, it comes and goes"| FORCE["Rebuild the conditions of the failing run, or deliberately slow down the suspect step"]
  FORCE --> REP
  REP -->|"Yes"| EV["Read first-hand evidence: the assertion's Expected/Actual, the real stack trace"]
  EV --> HYP["Form a hypothesis (yours or an LLM's: both are only hypotheses)"]
  HYP --> INS["Instrument / run a minimal experiment"]
  INS --> VER{"Cause confirmed?"}
  VER -->|"No"| CNT{"About 3 hypotheses rejected in the same frame?"}
  CNT -->|"Not yet"| HYP
  CNT -->|"Yes"| RE["Stop and reassess: change the frame or escalate<br/>The same hypothesis in new words is not a new frame"]
  RE --> HYP
  VER -->|"Yes"| FIX["Minimal fix, no refactoring on the side"]
  FIX --> CLO{"Reproduction now passes and related tests are green?"}
  CLO -->|"No"| FIX
  CLO -->|"Yes"| WHY["5 Whys, down to something you can prevent"]
  WHY --> RT["Route the prevention: regression case → test-artifact-management / rule → extraction skill"]
```

## Pick a technique by symptom

The steps above are the skeleton. This table says how to look, with the most effective technique for each symptom:

| Symptom | Most effective technique |
|---|---|
| A regression (it worked yesterday, and you have a good and a bad commit) | Let `git bisect run <script>` do the binary search. The script must be **deterministic**, because a flaky one leads bisect to the wrong commit. Exit codes: 0 = good, 125 = skip (cannot be built), any other code from 1 to 127 = bad |
| It looks flaky | Read the assertion's Expected/Actual first, then **rerun N times and measure the pass/fail ratio**. A test that fails 100% of the time is a deterministic bug. The ratio says only how often it fails, **not why**, and a green rerun does not finish the investigation. Next, list what the test or the code takes for granted: which one finishes first, that names are unique, that a file is complete once it exists. Break each assumption on purpose until the same error appears. After the fix, run again under the same conditions |
| Slower, costlier or worse than before | Measure the good and the bad version several times each with the same input, split the result by stage, and start with the largest difference. Knowing which stage is slow gives you only the location; you still have to find **which change** caused it. Undo one change at a time and measure its share. After the fix, compare with **the number from when it was healthy**. If a gap remains, there is another cause |
| Production has telemetry | Start from the bad **metric or alert**, follow the trace (exemplar) back through its spans, then go to the logs. **Do not read the code bottom-up first**: nothing wastes more time |
| You are working with an AI | Ask it for **ranked hypotheses, each with the command that would test it**. You run the commands and read the real output. Save the prompt and the output as evidence. "Fixed" from an AI does not count; **a test that failed before and passes now** does |

> **For an incident** (a production outage, damaged data, a security event or a regression that keeps coming back), the 5 Whys are not enough. Add a **blameless postmortem and close the hole in every layer that had one**: tests, review, alerts, runbook, on-call. Do not fix only the layer closest to the bug.

## When the cause counts as found

All four must hold. If one is missing, you still have a hypothesis:

1. **You can switch it on and off.** Create the condition and it fails; remove the condition and it works. If the run cannot be repeated, its records must contain a trace that only this cause would leave.
2. **It explains everything**: every symptom, how large the difference is, why it started when it did, and why only these cases fail.
3. **You can say what is wrong**, not only what happened: which code, config or data breaks which contract.
4. **You have checked what else it did.** The same cause often writes wrong data or drops records without anyone noticing. Tell the user what has already been affected.

Once all four hold, go on and fix it, even if the user only asked "can this be merged?" or "did it affect anything?". If you only suggest a separate fix for later, the defect is still there. The user's limits still apply, so stop where they say: diagnosis only, no push at all this time, a spending cap, or a point where you must ask first. The same goes for merging, deploying and production operations.

"Intermittent", "high load", "environment issue" and "it has always done that" are symptoms, not causes. While your access still lets you investigate, keep going. Hand it over only when access was actually refused, the remaining options are unsafe, the user limited the scope, or you have reached the end of the rules below.

## When you are stuck

The loop of hypothesis and verification cannot run forever. Three rules bound it:

| Rule | When it applies | What to do |
|---|---|---|
| **After three rejections, change the frame** | Evidence has rejected about 3 hypotheses in the same frame: same layer, same source of evidence, same reproduction | Stop and reassess. The same kind of hypothesis in new words, another tool that reads the same signal, or a different owner's name is not a new frame and does not reset the count. To stay in the frame, the next hypothesis needs **a different way to be proven false** and new, deeper evidence |
| **Escalating does not close it** | You hand it over, "instrument and wait", or change the scope | The defect is **still open**. The handoff packet carries the symptom, the reproduction, the rejected hypotheses with their evidence, the current mitigation, the next owner, and the verification and regression evidence still owed |
| **"Let's watch it" must pass a severity check** | You want to park it and watch | Allowed only when you have explicitly determined that there is no impact on users, data integrity, security, compliance or SLA, and that a mitigation does not apply or would be riskier. Someone who owns the defect also has to accept that you only watch it, and an alert, a deadline and that owner have to be recorded. If the severity is unknown, mitigate or escalate |

## Rules to keep

- **First-hand evidence comes first**: read the real failure output, then form a hypothesis. The most common waste is a round of changes aimed at a guessed cause.
- **You can mitigate before you know the cause**: while production is on fire, roll back, flag off or shed traffic to limit the damage. This does not break the rule of finding the cause first. What the rule forbids is **treating an unconfirmed cause as confirmed, then choosing and applying a fix for it**. Mitigation eases the problem; it is not the fix.
- **Keep the fix minimal**: once the root cause is clear, change as little as possible. Do not use the fix as a chance to refactor. That is a separate delivery and goes through product-rd-workflow.
- **Prove it is closed**: after the fix you must have verification evidence from the current round. The reproduction now passes and the related tests are green.
- **Never delete or weaken a failing test to get green**: fix the code, or use evidence to correct a test that is invalid. Do not skip the test.

## Handing over to testing and extraction

- The bug shows that test coverage is missing → `testing-strategy` adds the layer.
- The bug becomes a regression case (a P0 TC labeled `[regression]`) → `test-artifact-management`; the test code carries `tc("TC-XX")`.
- The postmortem of an incident or regression yields a **reusable prevention rule** → `defect-diagnosis` → `skill-extraction-workflow`. The bug fix goes into the code and the prevention rule goes into a skill.

## Worked example: an endpoint that sometimes returns 500

1. Reproduce: it fails now and then under load and never on a single request. That makes it flaky, probably a concurrency problem.
2. First-hand evidence: the stack trace shows that the DB connection pool ran out. Business logic is not at fault.
3. Isolate: it fails every time concurrency is higher than the pool size.
4. Hypothesize: some path does not release its connection. Instrumentation confirms that an error branch never calls close.
5. Minimal fix: release the connection in the error branch (with defer or a context manager). Leave the pool configuration alone.
6. Prove it is closed: add a concurrent test that reproduces the failure (RED); after the fix it is green.
7. 5 Whys: why was the release missed? Nothing checks that every acquired resource is released → route it to the stack skill or testing strategy to add the rule.

## Further reading

- [The `defect-diagnosis` skill](../skills/defect-diagnosis/SKILL.md)
- [Writing tests and test cases](testing-handbook.md)
- [Retrospectives, lasting lessons and improving skills](skill-extraction-handbook.md)
