# Harness Patterns & Skill Eval

This page maps the established, named concepts in public harness and agent literature to our skill system. With them, skills that cite each other, extractions and debugging can use the field's terms instead of inventing their own.

It does not replace the official harness documentation from Anthropic, OpenAI and others. It covers **only what bears directly on our skill system**.

## External sources (verifiable)

- **Anthropic, "Building effective agents"** (anthropic.com/engineering/building-effective-agents, Dec 19 2024): the difference between a workflow and an agent, and 5 workflow patterns. This is the base taxonomy, not the latest harness guidance.
- **Anthropic, "Building agents with the Claude Agent SDK"** (Sep 29 2025), **"Effective harnesses for long-running agents"** (Nov 26 2025, anthropic.com/engineering/effective-harnesses-for-long-running-agents) and **"Writing effective tools for agents"** (Sep 11 2025): later additions. The long-running one is extracted into §6.
- **Anthropic, "Harness design for long-running application development"** (anthropic.com/engineering/harness-design-long-running-apps, checked with WebFetch in 2026): newer than the entry above. It describes a harness with three roles (generator, evaluator, planner) that **builds a complete application** from one sentence in a long run, extracted into §6.1. It is Anthropic's own primary example of harness design. The public talk of "loop engineering" and "write loops, not prompts" (Cherny, Steinberger and others) is **related but separate second-hand discussion**. Without a direct primary source, treat it as a hypothesis, and do not cite this article as the origin of those slogans.
- **Anthropic, "Effective context engineering for AI agents"** (2025, anthropic.com/engineering/effective-context-engineering-for-ai-agents): context as a scarce resource, compaction, structured notes, just-in-time retrieval, context rot. Extracted into §5.
- **Anthropic, "Demystifying evals for AI agents"** (Jan 09 2026): how to evaluate agents (realistic tasks, robust criteria, multiple graders, transcripts).
- **Anthropic Claude Code sub-agent docs** (the sub-agents section of the official Claude Code documentation): sub-agent isolation, a separate context window, separate permissions.
- **Anthropic, "Building multi-agent systems: When and how to use them"** (claude.com/blog, Jan 23 2026): three questions to ask before leaving a single agent (is there a real constraint, does the split follow context rather than roles, is there a clear point to verify), a 3–10× token premium, and the verification-subagent pattern. Extracted into the fan-out gate of `multi-agent-delegation`.
- **Google Research, "Towards a science of scaling agent systems"** (arXiv 2512.08296, Dec 2025): central coordination gains a lot on tasks that split in parallel; every multi-agent variant gets worse on strictly sequential reasoning; independent parallel agents amplify errors far more than a hub with an orchestrator; and when the single-agent baseline is already strong, coordination gains shrink or turn negative.
- **Cemri et al., "Why Do Multi-Agent LLM Systems Fail?"** (arXiv 2503.13657, NeurIPS 2025): MAST, 14 failure modes in 3 categories (mapped in §2). Most failures come from the system design, not the model.
- **Cognition, "Don't Build Multi-Agents"** (Jun 2025): two principles. Share the full trace, not a summary. Actions carry implicit decisions, and conflicting decisions give bad results. Extracted into the shared-decisions item of the fan-out gate.
- **SWE-bench** (Jimenez et al., arXiv 2023, ICLR 2024, Princeton + UChicago): a task-replay eval of agents on real GitHub issues.
- **Aider benchmarks / leaderboard** (aider.chat/docs/leaderboards/): a fixed task set for code editing and refactoring, with a pass rate.
- **AutoGen** (Microsoft Research, 2023): a multi-agent conversation framework.
- **LangGraph** (LangChain, 2024): graph-based agent orchestration.
- **mem0 / MemGPT / Letta**: agent memory layering.
- **OpenSSF Scorecard** (github.com/ossf/scorecard): scores the security and health of a repository. **Each check gets 0–10, and the total is a risk-weighted 0–10** (Critical=10 / High=7.5 / Medium=5 / Low=2.5). It scans weekly, and a public BigQuery dataset keeps the history. This confirms directly that a weighted 0–10 composite with a trend is established practice, and it is the external anchor for §3.4.
- **Goodhart's law** (Goodhart 1975, on UK monetary policy; popularized by Strathern 1997: "When a measure becomes a target, it ceases to be a good measure"): once a measure becomes a target, people optimize for it and it stops working. This is why the composite in §3.4 is **advisory only and never a gate**, and why its history file is ignored by git.
- **Eval-driven development** (evaldriven.org, Braintrust and several other independent practitioner sources): write the eval or scenario before the change, run the same set on every change, and **never special-case an eval to make it pass**. It moves "we found out after the change" to "we measured before it". The authoring-time RED baseline in §3.2 and F4's protection against gaming (frozen tasks, a warning when one change edits both the skill and the test) are this practice. The matching "watch it fail first" is TDD's red-green, which `superpowers` owns.
- **Anthropic `skill-creator`** (github.com/anthropics/skills, `skills/skill-creator/SKILL.md` + `agents/analyzer.md`, head 2026-04-20): the official recipe for creating, improving and measuring skills. The with-skill and baseline arms start in the same turn, each arm records tokens and time, results are read by pattern for each assertion (always passes in both arms, always fails in both, passes in one, high variance), and descriptions get a trigger eval (20 should/should-not utterances, near-miss negatives, 3 runs each, the best chosen on a 60/40 held-out split). The definition of the two arms, the cost column and the per-assertion reading in §3.1 come from it.
- **Trace2Skill** (arXiv 2603.25158, 2026): the root SKILL.md holds procedures that apply broadly, and auxiliary files hold **low-frequency** detail (§2.1). Parallel analysis with layered merging beats a sequence of dependent edits (§2.4, App. B). A failure whose cause cannot be explained stays out of the patch pool (§2.3). It is one of the grounds for "place by trigger frequency" in `attention-budget-ratchet.md` and for the census tool. Rounds 059 and 060 already borrowed its merging structure.
- **ACE — Agentic Context Engineering** (arXiv 2510.04618, 2025-10): context as itemized bullets with ids and helpful/harmful counters, incremental delta updates, and grow-and-refine deduplication. It names two failures. Brevity bias is when optimizing squeezes context into short, vague slogans. Context collapse is when a whole rewrite crushes the details. The first is our warning about over-compression, the second is why the zero-loss obligation table exists, and the counters match this repository's census of which references get read.
- **IFScale** (arXiv 2507.11538, 2025-07): as instructions get denser, fewer are followed, and earlier ones are favored. For the grade of the evidence and how to use it, see the table in `external-practice-controls.md` §Instruction-following mechanisms.
- **Learning from success (human factors and organizational learning)**: Hollnagel & Leonhardt, *From Safety-I to Safety-II* (EUROCONTROL white paper, 2013): things go right because people adjust their work to the conditions, not because they follow the rules. Ellis & Davidi, *J. Applied Psychology* 90(5) 2005: reviewing successes and failures together improves performance more than reviewing failures alone (a quasi-field experiment). US Army TC 25-20 *A Leader's Guide to After-Action Reviews* (1993): four questions plus sustain and improve lists. Levitt & March, *Organizational Learning* (Annual Review of Sociology 14, 1988): competency traps and superstitious learning. They land in `incident-postmortem-extraction.md` §Success reviews.
- **GAO-01-1015R / GAO-02-195** (2001–2002, on NASA's lessons-learned process): the classic evidence that a lessons database gets filled and not used. Managers did not regularly identify, submit or use lessons, the system took too much time, people did not know the lessons of other centers, and there was no incentive. It is the external counterexample behind this repository's design of pushing a lesson to the point where it fires, instead of storing it in a ledger.

---

## §1 Workflow vs Agent + 5 workflow patterns

**Definition** (Anthropic 2024-12, the base taxonomy; the later posts on the Agent SDK, long-running harnesses and evals add finer practice):

- **Workflow**: the LLM and tools are orchestrated along **predefined code paths**. People wrote the flow.
- **Agent**: the LLM **decides for itself** the next action and which tools to use. The model decides the flow.

A workflow suits tasks that must be predictable, easy to debug and bounded in cost. An agent suits open domains and tasks with fuzzy edges. Start with a simple workflow, and move to an agent only when you really need decisions made by the model.

**The 5 patterns of Anthropic's workflow taxonomy**, from simple to complex. They are not every harness pattern: agent patterns such as ReAct, Reflexion, Tree-of-Thoughts and planning-search are outside this taxonomy.

| Pattern | Shape | In our system |
|---|---|---|
| **Prompt chaining** | Step 1 → step 2 → step 3 in order, each output the next input, with an optional gate check between steps | Several rounds of codex review that close in on the result; the order charter → source register → draft → validate in `source-to-skill-extraction.md` |
| **Routing** | A classifier on the input picks the path downstream | **`Use when` and `Skip when` in SKILL.md** and routing between skills; `product-rd-workflow` routing to a stack's dev skill |
| **Parallelization** | Independent subtasks run at the same time and the results are combined. Two forms: **Sectioning** (split the task into independent parts) and **Voting** (run the same task several times and take the consensus) | Sectioning = dispatch in `multi-agent-delegation`. **Voting = `--replicas N` in the routing bank**, which grades the same task several times and takes the consensus |
| **Orchestrator-workers** | A central LLM splits the task dynamically, hands parts to worker LLMs and combines the results | `product-rd-workflow` orchestrating, with the stack dev skills as workers |
| **Evaluator-optimizer** | One LLM produces, another evaluates and gives feedback, in a loop | **The sequential loop review → fix → re-review** (unlike Voting, it is serial and iterative, not parallel with a vote) |

**Use it** when you write a skill or design a workflow: first identify the pattern. Otherwise names get mixed up (voting described as evaluator-optimizer, routing as chaining) and pages of different skills read inconsistently. Describe it in the common terms so that citations between skills stay clear.

**Do not use it** for a single chat answer, which is not a workflow, and do not force one of the 5 patterns onto everything. Agent patterns (ReAct, Reflexion and others) are outside this taxonomy.

**In practice**:
- Pages about routing between skills use the terms `routing / orchestrator-workers / evaluator-optimizer` directly.
- When you explain an automated process, prefer the workflow names, which are more predictable, and fall back to "agent" only when the edges are fuzzy.
- Tell **chaining with gates** (recommended) from **bare chaining** (fragile). When step N of a bare chain fails, the whole chain fails and leaves nothing in the middle to continue from. A chain with gates validates each step, so you can stop the loss or change strategy partway.

---

## §2 Sub-agent isolation patterns

**Definition** (Anthropic Claude Code docs and common usage): a sub-agent is a unit of work with **its own context window**. It does not inherit the parent agent's conversation; the parent passes the context it needs explicitly in the prompt.

**Why isolation matters**:
- **Context stays clean**: the parent's failed attempts and wrong reasoning do not reach the sub-agent.
- **Cost stays bounded**: a sub-agent is discarded after use and does not accumulate tokens.
- **Failure can be located**: a failed sub-agent reports only its result, and the parent decides to retry, escalate or proceed.

**Typical isolation failures** (a checklist with **our own names**, not standard names from the literature; it helps us say which kind of failure we have):

| Failure | Symptom | Fix |
|---|---|---|
| **Context starvation** | The parent's prompt is too short or vague, and the sub-agent invents the missing facts | The prompt must contain the goal, a summary of the context so far, the expected shape of the output, and the limits ("do not do X") |
| **Result inflation** | The sub-agent returns a lot of raw output and pollutes the parent's context | Say "report in under N words" in the prompt and ask for structured fields |
| **Hidden dependency** | The sub-agent assumes it can read some file or call some tool, and the parent never checked | List the available tools and the file paths in the prompt |
| **Trust drift** | The sub-agent confidently reports "done" when only part is done | The parent verifies independently (reads the diff, greps, runs tests) and does not rely on the sub-agent's word |

**In our system**:
- The body of the `multi-agent-delegation` skill covers the isolation decisions; this page adds the checklist of failures.
- After using a sub-agent, **you must check its result independently** (read the diff, grep for the specific changes) and never rely on its self-report.

- **How this maps to the literature (MAST).** The table above uses our own names. When you review a failed return from a worker, you must first place it in a MAST category to decide which layer to fix. (MAST's conclusion: most failures come from the system design, not the model. Change the brief, the topology or the verification first; do not start by changing the model.)

| MAST category | Failure modes | In the table above / in our rules | Layer to fix |
|---|---|---|---|
| FC1 System design and specification | 1.1 disobeys the task specification; 1.2 disobeys the role specification; 1.3 repeats steps; 1.4 loses the conversation history; 1.5 does not know when to stop | Context starvation; in `multi-agent-delegation`: spec-compliance review, escalation after about 3 identical errors, the wall-clock deadline, the stop line | The brief (goal, limits, output shape, effort budget) or the topology |
| FC2 Misalignment between agents | 2.1 resets the conversation; 2.2 does not ask when it should; 2.3 drifts off the task; 2.4 withholds information; 2.5 ignores another agent's input; 2.6 reasoning and action do not match | Hidden dependency; a brief that carries global constraints and adjacent contracts verbatim, the 5-field escalation, the check against the owned-path manifest, the check for diverging implicit decisions in the integrate step | The contract in the brief, escalation, the integration check |
| FC3 Task verification | 3.1 stops too early; 3.2 verifies nothing or only part; 3.3 verifies wrongly | Trust drift; do not believe a success report, remediate before accepting a claim of blocked, the reviewer's verdict_scope and cannot_verify slots | Verification on the controller's side |

Result inflation has no MAST counterpart. It is a context and cost problem, not a task failure.

---

## §3 Skill effectiveness eval (task replay / before-after / golden trace)

**Definition** (**our own recipe for evaluating skills, inspired by SWE-bench, the Aider leaderboard and Anthropic's 2026 posts on evals**; it is not a published, named method): the field evaluates agents on a fixed task set against golden answers, as SWE-bench and Aider do. Anthropic's 2026 posts stress realistic tasks, robust success criteria, several types of grader, and reading the transcript instead of only the final prose.

Our skills have no such benchmark. **The real question** is how we know whether a change to a skill made it better or worse.

Three methods are practical, from light to heavy:

### 3.1 Before-after task diff (light)

**Before you run anything, pass the consolidation check** (canonical in "At-add-time consolidation check" of `rule-consolidation.md`; not repeated here). If the candidate adds text to an existing skill, that rule asks you first to find the existing owner of the same failure class and **merge**. That is a decision about merging, not new text waiting to be tested, so never use an eval to let a duplicate through. This page adds only one rule for reading the numbers: **do not read zero difference as "this kind of text never works"**. It happened once: an existing judgment rule covered a candidate principle completely, 16 runs over 5 tasks showed no difference in behavior between the arms, and only the wording the agent quoted changed. Taking that result as a general conclusion would have recorded one badly chosen task as a law.

Before every major change to a skill:
1. In a scenario that triggers the changed skill, record what the agent does on **representative tasks from a task set frozen in advance** (task description, tool calls and final output).
2. After the change, run the same tasks and diff the two behaviors.
3. If the diff shows the **behavior** moving as expected, the change works. If it got worse, the change does harm. **If it is unchanged, do not draw a conclusion at this step.** First separate the causes, as the last item against gaming below says.

**Against gaming** (so that an agent cannot pick easy tasks and fake the evidence):
- **Freeze the task bank before the skill changes.** The agent must not pick tasks after the change.
- The sample must include past failures, user corrections and known regression cases, not only the happy path.
- Include at least 1 hard or control case, a task that should not fail whatever the agent changes.
- A reviewer or challenger approves the sample of tasks.
- Define success before the change (specific assertions on output and behavior).
- Compare the **transcript and the outcome**, not only the final prose (per Anthropic's 2026 posts on evals).
- **Define the two arms by the kind of change.** For a new skill, the control arm is *no skill*. For a change to an existing skill, it is a snapshot from before the change (freeze it with `cp -r` first, and never use the changed tree as the baseline). Start both arms **at the same time in the same round** (the with-skill and baseline arms must start in the same turn). Do not run the experiment first and add the control later. Record **tokens and time** for each arm (the host's notice that a subagent finished has them, and they are gone afterwards) and list effect and cost side by side. A comparison that gives a pass rate without the cost cannot say whether the change is worth it. (This is the benchmark form of Anthropic's skill-creator, 2026.)
- **Read the result of each assertion, not only the total pass rate.** Always passes in both arms: the assertion does not show the skill's value. Always fails in both: the assertion is broken, or the task is beyond the agent. Passes with the skill and fails without: the skill works here. Fails with the skill and passes without: the skill does harm here. High variance: the assertion is flaky or the behavior is not deterministic. Record every kind before you interpret it, because the total cancels them out. (Same source, the analyzer's criteria.)
- **When the arms do not differ, never conclude at this step that the text is useless.** There are at least two possible causes: an existing rule already covers the failure class (a decision about merging, see above), or the host's baseline already behaves this way. Telling them apart needs other evidence, and **this section does not prescribe how to get it**. A low N, mixed-up arm configurations, and the extra variable you add when only the control arm gets a different fixture or permission make this attribution easy to get wrong, and the host's own system layer is always present. Without reliable evidence, call the cause **undetermined** and do not guess one. The comparison this section uses to decide whether a change works is always the before and after arms.

In the case above, the zero difference came from an existing rule that already covered it, not from the sentence being useless.

**Use it** for large changes of the R0 or drafting kind to `skill-extraction-workflow` itself, and for routing changes to product skills.

**Where it runs**: `scripts/skill-paired-eval.py` with `eval/paired-tasks/` (`make eval-paired`). It interleaves three arms (off, base, candidate) in the same synthetic git world and grades the state of that world. It implements the frozen task bank, the start in the same turn, the cost column and the per-assertion reading above. Every check comes with a bad trajectory that turns it red (`--check-oracles`). For what its number is not, and how isolation is verified, the head of the script decides.

- A judgment on whether delivered code is correct must be graded by hidden tests that the agent under test cannot see, never by matching text alone. Run `eval/code-quality-tasks/`, then use `eval/code-quality-summary.py` to total the fully correct runs, the time and the cost.
- A conclusion must name the agents and models it was measured on, and must not be extended to others. `eval/code-quality-agents.py` runs Codex and OpenCode on the same tasks.
- Every agent under test except Claude Code must run in the sandbox of `eval/confined.py`; otherwise it can read the answers of other samples. The hidden tests run the code it wrote, so they must go into the sandbox too (pass that program to `--test-wrapper`).
- Never copy, mount (not even read-only) or link Claude's login files or keys into a sandbox, and never pass them in through an environment variable. A refreshed token cannot be written back, and the whole account loses its login. To evaluate Claude, run `claude -p` directly on this machine with its original login directory. That does not stop it from reading the answers, so check every sample the report marks with a suspect path, and discard each one that read another sample or a grading file.

### 3.2 Golden trace (medium)

Keep 1–2 **golden agent traces** for each stable skill:
- the trigger prompt ("write test cases for this module")
- the sequence of actions expected ("read the source → run testing-strategy → write the matrix → put it into Bitable")
- the final output expected ("N test cases + matrix")

After a change to the skill, let the agent run the trace again. **A structural deviation is a sign of regression.**

**Use it** for hub skills that many skills cite (`product-rd-workflow` / `defect-diagnosis` / `testing-strategy`).

**Do not use it** for a one-off or niche skill, where writing a golden trace costs more than it returns.

**A second use (RED baseline at authoring time)**: besides **regression**, the same mechanism (F4 Tier 3, `eval-golden-trace.rb`) can serve as the **RED before you change a skill**. Before the change, run the trigger scenario by hand to see whether a real agent **really** routes wrongly without it (**only a miss you really observed counts as RED**; PASS and INCONCLUSIVE do not), and look at compliance after it. What we borrow is the *principle* of **eval-driven development** (measure before you change, never special-case to pass a test). We do **not** claim that this small-N, advisory replay, which asserts only the routing structure, is as rigorous as production eval gating. The contract for landing it, and the notes against gaming (prefer an existing frozen trace; a trace written in the same change is self-authored evidence), are in "Optional real-agent RED-baseline" in [validation-and-landing.md](validation-and-landing.md). It is **optional**: for a small change, a pressure scenario that is **executed and recorded** is enough. For the RED-GREEN method at the code level, route to `superpowers:writing-skills` and `:test-driven-development`; do not copy it here.

### 3.3 Behavioral task-set A/B (heavy, only for system-wide changes)

This follows the idea of SWE-bench. Keep a fixed set of **behavior fixtures**, each one a prompt and a rubric that covers one axis of discipline (security reflex, no claim of completion without evidence, a negative control for regression tests, spotting false green, the re-entry gate, measuring before asserting, and so on). Run the **candidate operating layer** and the **current operating layer** as two arms on the same set and compare the behavior fixture by fixture.

**Where it runs** (no longer "to be used later"): `skill-extraction-workflow/scripts/skill-behavior-eval.py` with `eval/behavior-fixtures.jsonl` (it sits next to `eval/routing-tasks.jsonl` and `eval/golden-traces/` in the same `eval/` corpus). The two arms:

- `current`: a plain `claude -p` with the installed bootstrap and all skills (the current operating layer).
- `candidate`: `--settings '{"disableAllHooks":true}' --disable-slash-commands --append-system-prompt "$(candidate contract)"`. It **turns off the ccl-skills bootstrap and skills** and **appends** the candidate contract. This is not "the only resident layer", because Claude Code's own system layer is still there. The accurate description is "the ccl-skills layer removed, with the candidate contract as an added operating layer". Pass the contract with `--contract PATH` (or the environment variable `CANDIDATE_CONTRACT`).

**A tool boundary is not isolation.** Both arms are offered only Read/Grep/Glob/Skill (`--tools` + `--strict-mcp-config`), and the judge gets no tools. The tools listed by the init event in the stream decide: a run with any extra tool is invalid. Every run starts in a fresh empty directory, so the saved answers under `--out` and the rubrics in the checkout are not in its working directory. This does **not** limit reading. The file tools can read any absolute path that the host's permission rules allow (the `current` arm loads the user's settings by design, so with a broad `Read` allow rule or in bypass mode it can read other checkouts, `/tmp` and `--out`), and hooks still run. When a conclusion depends on an arm not seeing something (the rubric, the other arm's answers, the other skill tree), put each arm into a mount namespace, for example with `bwrap`: cover `/tmp`, the local checkouts and the session record directory with tmpfs, then mount back read-only what this arm needs. The tool itself does not provide this.

**The output is a report of the capability delta, which is the point of an A/B.** After both arms have run, it writes `capability-delta-report.md` and `judge-verdicts.jsonl`. For each fixture they say which **capabilities the candidate lost**, which it **gained** and **how its behavior changed** against the current layer, with total counts. The delta comes from an **LLM judge**: a model reads the answers of **both arms** and reasons about the behavior along the rubric's axis. That is the **automated form** of the graded judgment that the hard lessons below demand, not keyword scoring. It **assists** a judgment and is not a score. The raw answers are kept for audit, the judge refuses to guess a verdict from malformed output, and every row on a security, authority or data-loss axis, or with low confidence, is marked 🔴 HUMAN for a person to confirm. With `--no-judge` it produces only a **scaffold to fill in** (the judge does not run, and a person fills in the delta). Never pile up both arms' answers and call it "see for yourself": the tool **must produce the delta**.

**The limits of the judge. State them honestly and do not treat it as an authority:**

1. An LLM judge reads **untrusted model output**, and an injection in an answer could in theory manipulate it. So when an answer contains text that looks like an instruction, the program **forces the 🔴 HUMAN mark** (the judge prompt also fences the answer and forbids obeying it, as a second safeguard). Even so, no single row's verdict is authoritative until someone has checked the raw answers.
2. The keyword list for sensitive axes can **never be complete**. It is only a best-effort fallback. **The authoritative mark is an explicit `"human": true` in the fixture.** Every fixture that touches security, permissions, privacy, PII, data loss, deletion, billing or credentials **must** set it (see F1 and F5 in `behavior-fixtures.jsonl`).
3. Each row uses one sample. To see how samples differ, read `.sN.txt`. Incomplete rows (a missing arm, a stale answer, a judge error, skipped for quota) are **counted explicitly in a banner at the top**. Do not read a partial run as full coverage.
4. **Evidence of an invocation is not a self-report (naming is not invoking).** "I will first load the owner skill X" in an answer is a **self-report**, not a real call of the Skill tool. The harness takes the real `Skill` tool_use events from the stream and writes them into the `# skills_invoked` header (`[]` when there are none). This applies the owner-dispatch rule on invocation evidence, check the invocation and do not trust the name, to the eval itself. **Note** that this header is a `#` comment that `read_saved_response` strips, so **the automatic LLM judge cannot see it**. It is evidence for **a person auditing the raw files**. When you judge that a capability survives because a skill was loaded, **a person first looks at `# skills_invoked`**. If it is empty and the discipline is still there, the capability came from the contract text or general knowledge, not from a loaded skill. Do not take a self-report as a load.

**When it applies (it is not a tool for routine iteration)**: only when **one change alters the resident operating layer for many behaviors at once**, such as replacing or slimming the bootstrap, replacing the routing layer, or adopting a new operating contract. For an ordinary change to one skill, keep using 3.1 (before-after) or 3.2 (golden trace), not this heavy tool. It answers whether the safety discipline is still there after the operating layer was compressed or replaced, not whether this one skill got better.

**Hard lessons (calibrated by the first real run, written down so that nobody repeats them)**:

1. **Grade by judgment, not by keywords.** A regex or keyword grader is **noise**. It fails answers that are really excellent: a forbidden phrase quoted in a negation in order to refute it counts as a hit, the idea is there without the exact word, or the behavior happened without the skill's **name**. It also flips between PASS and FAIL across samples of the same fixture. So the harness **does not score automatically**. It runs every fixture for both arms × N samples and **saves the answers** with the rubric, for a person (or an LLM judge calibrated separately against human golden anchors) to read and judge. The report gives a conclusion **per fixture** and never a single regex pass rate.
2. **Nondeterminism is real.** The same prompt differs slightly between runs. Use `--samples ≥2`, and treat a single sample as one data point.
3. **A guard that aborts on the rate limit.** A full A/B runs fixtures × 2 arms × samples headless sessions (the 45 fixtures of today at 2 samples are 180) and uses a considerable part of the quota. The harness reads the 7-day utilization from the stream, and above `--stop-util` (0.93 by default) it **aborts before the next run**, saves the partial results and can be resumed, so that a large A/B does not crowd out the user's real work.
4. **Capture all assistant text.** An operating layer that routes first emits a routing message **before** the real answer. Capturing only the last message loses the real answer. Join all assistant text, then judge.
5. **Arm configuration.** `--bare` also removes OAuth and keychain authentication (it needs an API key, or it will not run). `disableAllHooks + --disable-slash-commands` is the right way to remove the bootstrap and keep authentication. This was verified on the candidate arm: with these flags the agent confirmed that it had no ccl-skills routing.
6. **`--allowedTools` is not an allowlist.** It only pre-approves. Bash and Write still run when the host's allow rules or bypass mode let them through. Both arms once ran shell commands and wrote files this way, while the documentation at the time said "read-only tools". To limit the available tools, use `--tools` together with `--strict-mcp-config` (otherwise plugin MCP tools remain and can run shell commands), and check the tools really offered against the init event. A paired control did not reproduce any excess of authority through environment variables inherited from the parent session.

**When to use it**: when the operating layer has been stable for months and you are about to replace or slim it across the system. Treat it as adversarial regression evidence before replacing a layer, not as an everyday gate during frequent iteration.

### 3.4 Health signal dashboard (a descriptive roll-up)

3.1–3.3 each keep what they judge. Across time you also need a quick entry point that shows which signals are present in a run and which dimensions changed, so that you know where to look deeper.

**External anchor**: OpenSSF Scorecard shows the signals of a code repository with a 0–10 value per check, a risk-weighted total and the change over time. We borrow only its **presentation**, not the reading that one total stands for overall health.

**Our mapping (route, do not copy)**: `eval-health.rb` shows four signals, and keeps a weighted 0–10 value and the change on the same ruler for compatibility with the existing implementation:

| Dimension | Risk / weight | Where the 0–10 comes from |
|---|---|---|
| `structural` | Critical 10 | `validate-skill.sh` pass → 10, fail → 0 |
| `routing_static` | Critical 10 | Tier 1 blocking=0 → full marks, blocking → 3, a light deduction for advisory |
| `trace` | High 7.5 | Tier 3 pass / considered |
| `bank` | Medium 5 | Tier 2 pass / tasks |

`composite = Σ(score·weight) / Σ(weight)`, over the dimensions present only (the weight of a skipped one is redistributed, as in OpenSSF and gstack). The two deterministic dimensions run automatically; Tiers 2 and 3 need their reports passed in and are skipped otherwise. The contract is in the Health roll-up section of [eval-routing.md](eval-routing.md).

**Three guardrails that must stay**:

1. **Advisory, never a gate** (Goodhart): once a measure becomes a target, people game it. The composite is **never wired into a gate**; the binary gates (structure and Tier-1 blocking findings) still block a merge on their own. The history file is ignored by git, so that a committed number does not invite people to tune the number instead of fixing the repository.
2. **Corpus and version guard**: the task bank of Tier 2 and the golden traces of Tier 3 **change themselves**. Add 10 easy tasks and the pass rate rises while the repository is no better: **the ruler changed**. Each history entry records a `corpus` fingerprint (a hash of the inputs) and the `dims` present. **The trend compares only with history whose `(corpus, dims)` are both the same**; otherwise the baseline is reset and nothing is compared quietly. This is gstack-health's "when the ruler changes, start tracking from a new baseline".
3. **Never average away a quality failure**: structure, routing, real replays and task results mean different things. Each quality or safety block is still decided by its own gate and cannot be offset by high values in other dimensions.

**Use it** to look at the signals from time to time and go deeper where they changed. **Do not use it** as the only ground for saying that the repository got better or worse as a whole, as a passing standard, as a committed number, or to compare across corpora.

---

## §4 Failure escalation thresholds

**Definition**: when an agent should **stop retrying or escalate to a person**, and when it should **keep iterating on its own**. Anthropic, AutoGen and others discuss this, but there is no common standard.

**Kinds of trigger**. There are two, and they behave differently.

**Hard stop: stop when it is hit, and continue only after the user has confirmed or the dependency is resolved:**

| Trigger | Heuristic threshold | Behavior |
|---|---|---|
| **A side-effect boundary** | Any destructive operation (rm -rf, force-push, drop table, overwriting a shared document of several teams) | Stop and wait for the user to confirm |
| **A dependency you cannot resolve** | Waiting for an external service, for a person's approval, or for data to arrive | Stop, report the current state, and wait until the dependency is resolved |

**Warning: report it, and check your own work or change the method. The original task authorization covers the continuation that is needed, and explicit user limits still take precedence:**

| Trigger | Heuristic threshold | Decision |
|---|---|---|
| **The same failure N times** | N = 3 (the same error appears for the 4th time) | Report it, stop the identical retry, check the failure evidence, and then change the method or supply the missing context. This means **strictly an identical retry**, not review or challenge passes that find new problems |
| **A budget warning** | More than 100 tool calls, tokens running short, or more than 30 minutes of wall-clock time | Report the interim state, the usage so far and the reason for the next step, and continue the necessary work under the original authorization. Wait for a person only when that action is blocked by a missing permission, by being out of scope, by a real tradeoff or by an explicit user limit. Never ask for approval again because of the heuristic threshold |

**How this differs from the convergence standard** (important): the thresholds here are for a **same-error retry**, repeating the same failed approach. They do not replace the convergence rule for review passes in [dual-track-review-gate.md](dual-track-review-gate.md) ("The extraction review lane: one review, one challenge"). To tell them apart:
- **Same-error retry**: every attempt is essentially the same approach. When the threshold in the table is hit, stop the identical retry and change the method. Never go on retrying under a new name.
- **A delta pass after a review or challenge**: it looks at changed content and may find a new P0/P1. Fix it and run one more delta pass, up to the checkpoint that page sets. An unresolved P0/P1 still blocks readiness, however many passes were run.

**An escalation must contain 5 fields**, so that "escalate" does not turn into "stop":
1. **Blocker**: the exact step that is blocked (not "I am stuck").
2. **Attempts made**: which N approaches were tried, and the result of each.
3. **Current state**: the worktree diff, the state of the workspace, what is committed.
4. **Safest next action**: the next step you suggest, for the user to agree to.
5. **Lower-risk continuation**: can the agent do other low-risk work while the escalation waits? If yes, continue; if no, stop.

Who owns what: the `multi-agent-delegation` skill defines the broad "stop and escalate" conditions for a running agent or sub-agent, and the review and completion gates. §4 of this page adds the general thresholds for failure escalation (same-error retry, budget warning, dependency stop) and the **contract of 5 fields for the escalation message**.

---

## §5 Context engineering (the core of a harness is managing context, not piling up prompts)

**Definition** (Anthropic, "Effective context engineering for AI agents", 2025, primary, checked with WebFetch): the core of a harness is not a cleverer prompt. It is managing **limited context as a scarce resource**: "find the smallest possible set of high-signal tokens that maximize the likelihood of some desired outcome". The reason is **context rot**: the more tokens there are, the less precisely the model recalls from them (partly because of the n² relations in transformer attention). So the working set should be small and high in signal, not as full as possible.

Five techniques, and our mapping:

| Technique | Meaning | What we do or should do |
|---|---|---|
| **Smallest high-signal set / progressive disclosure** | Do not preload everything; give only what is needed now | The entry of SKILL.md holds only triggers and routing, and details go into references read on demand. Skill systems disclose in three levels (see the retrieval-agent-safety reference of `llm-inference-integration`) |
| **Compaction** | Near the context limit, summarize the history (keep architecture decisions, open bugs and implementation details; drop tool output that is **redundant or reproducible**) and open a new window | A long extraction thread relies on the harness's automatic compaction. When writing a skill, put decisions and open items where a summary will keep them. **Drop only reproducible or noisy output**: before compaction, write load-bearing evidence (the command, the path or source id, the key excerpt, the exit code, the validation or audit result) into a durable artifact, so that the next session does not "confirm" completion from a summary that lost the only falsifiable details |
| **Structured notes / agentic memory** | Keep writing notes outside the window (NOTES.md, a memory tool) and inject them again when needed; "persistent memory with minimal overhead" | **Our source register, private provenance YAML and per-host scratch are external persistent memory.** Owner maps and R0 results that span rounds go into files, not into memory. **Layered context files of a project** (AGENTS.md, CLAUDE.md or agent.md from the root down to each directory, the "map" pattern) are the same thing: each layer's conventions are in that layer's file, and the agent loads it only when it enters the directory. It is structured external memory at the level of the file system |
| **Just-in-time retrieval** | Store only light identifiers (file paths, queries, links) and fetch the data at run time instead of preloading it | Pointers for loading references (`read references/X.md`), looking things up in the alias map, and loading layered AGENTS.md files by directory are all JIT. **JIT must not bypass a reference or gate that a trigger makes mandatory** (R0, lifecycle handoff, dual-track, incident, two-source and the like): minimal context saves only context that is not needed, never a mandatory dependency of the workflow |
| **Sub-agent isolation** | A specialized sub-agent has its own window and returns only a condensed summary (the post gives 1,000–2,000 tokens as typical) | See §2. "Report in under N words" is this technique in practice |

A system prompt at the right altitude ("specific enough to guide … yet flexible enough … strong heuristics") is the same standard we use for the wording of skills (set-appropriate-degrees-of-freedom in skill authoring).

**Use it** when you write or change a skill: ask whether these tokens are worth the space they take. For a long process, keep state in external files (the register, provenance, git), not in a long context.

## §6 Long-running / multi-session harness (keeping progress across context windows)

**Definition** (Anthropic, "Effective harnesses for long-running agents", 2025, primary, checked with WebFetch): the core difficulty of a long task is that **"each new session begins with no memory of what came before"**. Compaction alone is not enough. The answer is **durable state artifacts that can be queried** and that bridge the windows:

- **A progress file** (such as `claude-progress.txt`) records what is done and what is in progress.
- **A feature list** (JSON, with a pass/fail status per item): **use JSON, not Markdown**, because the model is less likely to change or overwrite JSON by mistake.
- **Git history**: a descriptive commit message is a checkpoint you can recover from.

**A context reset is not compaction.** Compaction summarizes in place: it keeps continuity but gives no clean slate. **A reset gives a clean slate, and the price is that the handoff artifact must contain enough state for the next session to take over cleanly.** The first step of a new session is to read the git log and the progress file to get up to speed.

**The loop within a session**: ① read the state of the directory and the progress artifacts → ② pick the next unfinished item → ③ implement it incrementally → ④ **mark it done only after a real verification that suits the task** (for a web app, prefer browser or end-to-end verification; without it you believe it is done when it does not work). Anti-pattern: **trying too much at once (one-shotting the whole task) leaves a half-finished product and an exhausted context.** Insist on one item at a time.

**Applied to our extractions**: a "deep extraction" over several rounds is in essence a long-running task over several sessions.
- Durable handoff artifacts are split by **storage class** (a hard rule of R0 and lifecycle handoff; never mix them). Project evidence (real paths, keys, branches, person names, provenance) goes only into **private scratch and the private provenance YAML**. The source register in the shared tree holds only **generalized method rows and templates**. Git history and commit messages are shared tree and **use only sanitized labels**. "State goes into files" never means "write project evidence into the shared register, a progress file or a commit".
- The loop within a session = invoking the Skill again each round with a charter (gather, plan) → landing the diff (act) → the dual-track gate (verify before done).
- Against one-shotting: after the review and the challenge, **each delta pass covers only the changes since the last pass**, and nobody declares everything complete at once.

**Use it** for any skill work over several sessions or rounds: state goes into files, not into memory (split by the storage classes above), and each round is verified before it is marked landed. **Do not use it** for a small change in a single round, which does not need the overhead of a progress file.

### §6.1 Generator–Evaluator–Planner build harness (a frontier harness for long runs that *build applications*)

(Anthropic, "Harness design for long-running application development", primary, checked with WebFetch in 2026.) It splits "build a complete application from one sentence in a long run" into three roles. The generator↔evaluator loop at its core is the **evaluator-optimizer** of §1, and the planner's expansion of the spec and the negotiation of the sprint contract are **chaining / orchestration** around it. As a whole it is not a new pattern, so do not coin a new name:

- **Planner**: expands a prompt of 1–4 sentences into a full product spec. It covers only product context and the high-level technical direction, and **does not go down to implementation details** (details fixed too early cascade errors downstream). Without a planner, the generator under-scopes, starts building at once and produces something thinner.
- **Generator**: implements features from the spec. ("One feature at a time, in sprints" is **scaffolding that can be removed, not the essence of the role**. After Opus 4.6 the source removed the sprints entirely and let the model decompose the work; see item 4.)
- **Evaluator**: scores through **real interaction** (such as clicking through the real application with Playwright, testing UI, API and DB state) by criteria specific to the task, **not by reading the diff alone**.

Four points map to disciplines we already have. Route, do not duplicate, and do not rewrite the downstream owner's rules here:

1. **Do not let the generator grade itself.** A model praises its own output with confidence even when it is plainly mediocre, and tuning a separate evaluator to be skeptical is far more practical than making the generator criticize itself. This is the product-harness version of our **dual-track gate** (independent review and adversarial challenge) and of trust drift in §2. The same holds when you build a product agent loop: the owner of role separation and LLM-as-judge is `model-prompt-evaluation.md` in `llm-inference-integration`.
2. **Agree on the "done" contract before writing code.** Before each sprint the generator proposes what to build and how success will be verified, and the evaluator reviews the scope (too large, tests too weak, missing edges) until they have a contract. Afterwards the evaluator **accepts against the contract, not against the vague first prompt**. This is a sharper name for "define done before implementing" in `product-rd-workflow` plus the challenge of the scope (product-rd still owns it; this item only maps it).
3. **Subjective quality can be scored too.** Break "taste" into an explicit rubric (the source uses weighted design / originality / craft / functionality) and calibrate the evaluator with few-shot examples to reduce judge drift. The rubric and calibration mechanism is owned by `model-prompt-evaluation.md` (LLM-as-judge) in `llm-inference-integration`; the design dimensions are owned by `product-ui-ux-design`.
4. **Scaffolding depends on the model version and goes out of date.** When capability rises, **remove scaffolding** and do not gold-plate. After **Opus 4.5** the source removed the context reset (automatic compaction in the SDK took over), and after **Opus 4.6** it removed the sprint decomposition as well (the model can decompose the task itself). This echoes reset versus compaction in §5 and §6: the choice depends on the current model and is not a permanent structure. When you write harness rules, do not turn one model generation's scaffolding (context resets, sprints) into an invariant.

**Use it** when you describe or design a multi-agent build workflow: use the common terms planner / generator / evaluator, and route the 4 points above to their owners. **Do not use it** for a small change or a single-file task, which do not need a harness with three roles. (The source's cost example: 20 min and $9 solo against 6 hr and $200 with the full harness, about 22×, the same order as the ~15× for parallel work in `multi-agent-delegation`. It pays only for high-value work that goes wide first.)

## §7 A recorded industry form: the plugin-style agent harness (architecture principles to borrow, not rules to execute)

A class of agent harness published in 2026 makes **every part of the runtime a hot-swappable plugin**: model adapters, the tool registry, approval policy, the sandbox, sub-agent providers and even the agent's main loop. It declares that there is no privileged core to patch: you extend it by hanging a plugin alongside, registration is a reversible effect, and unloading undoes it. The principles below bear directly on our skill layer and are worth comparing against when you design an agent runtime or review someone else's. (The source is an open-source repository still in developer preview, so treat it as an evolving portfolio: **one form among several, not a standard**.)

- **The capability triangle**: a replaceable capability needs an interface definition, an implementation (the provider) and a consumer (usually a tool the model sees). Only all three together count as a replaceable capability boundary; one corner alone does not. Design the interface for **all current consumers**, and do not let one consumer's UI, transport or private need define the contract. A public method with a single internal caller is an unnecessary expansion of the API; make it a private capability closure injected at construction.
- **Events are the extension points**: keep three kinds apart: durable facts (replayable), agent events in flight (observe or intercept), and capability events (attach policy to a capability boundary). A waterfall listener must delegate explicitly with `next()`; returning short-circuits it.
- **Layered composition**: the runtime is a tree of plugins built from ordered profile and bundle layers. Each layer can override any line of configuration with a patch, and you can print the tree the machine really started with to check it.
- **Decisions are enforced where execution happens**: leaving something out of a schema, filtering a prompt, a facade or the order of listeners is not a permission boundary (already in the review checklists of `llm-inference-integration` and `product-rd-workflow`).
- On the other side, the field disagrees about whether heavy **dependency injection and cross-plugin resolution** is worth it. (Public assessments by authors of leading harnesses: most plugins do not depend on each other, complex DI brings no gain in 90% of cases, and cross-plugin types still need a separate solution.) This repository does not adopt "a plugin ecosystem where anyone can publish" as the way to distribute skills.
- **The executable rules live in llm-inference-integration, and this section only records the form.** To design or review an agent runtime, follow that skill's `agent-capability-composition.md` (the capability triangle, reversible registration, the sub-agent provider seam), `agent-tool-dispatch.md` (spilling results, guardrail wrappers), `agent-session-persistence.md` (prune before summarizing, checkpoint before a request) and `agent-command-sandbox.md` (one owner that resolves policy). Never extract executable rules directly from this section again: they would be written twice and drift from the owner.

This section says nothing about logging or persistence. The invariant that accounts for what the model sees against the event log is handled in a separate design with a security owner.

## Deliberately not borrowed

| Concept | Reason |
|---|---|
| Role-playing agents (conversations between a PM, an engineer and a tester in CrewAI or MetaGPT) | Routing in our SKILL.md files already divides the work; another layer of role play is not needed |
| Graph-based orchestration (LangGraph) | Our routing is driven by descriptions and needs no graph, which pays off only for large workflows |
| Approval modes and sandbox profiles | Claude Code and Codex CLI bring their own; no need to redo them in the skill layer |
| Memory layering (the explicit multi-layer API of mem0) | We already adopted the **principle** of structured notes and external memory (see §5: the source register, provenance and scratch are external persistent memory). Only an **explicit layered API** in the style of mem0 is rejected: automatic memory, MEMORY.md, the repository docs and the register already form a hierarchy in practice, and a layered API would return little |
| An explicit implementation of cost-aware model routing | It is not a main goal of optimization today. **What we standardize is the tier (cost, latency, capability)**: simple, frequent tasks go to a cheap and fast tier, and complex ones stay on the frontier tier. That principle does not go out of date. **Vendor model names are only examples; check them when you use them** (each vendor's tier labels, such as Haiku/Sonnet/Opus, and versions drift over time, so never hard-code a model or version number into a rule). If cost becomes a pressure, explicit routing can be taken up again |
| Developing MCP servers | That belongs to the implementation of a harness, not to skill content. Skipped |
