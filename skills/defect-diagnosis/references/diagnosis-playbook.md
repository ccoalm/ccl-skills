# Diagnosis Playbook

Use this when choosing how to isolate a defect.

## Diagnosis Lenses

- Contract: request/response fields, protobuf/API compatibility, enum defaults, error envelope, HTTP/RPC mapping.
- State: database rows, transactions, cache entries, lock state, idempotency records, durable workflow status.
- Time: deadlines, retries, async delivery, job lease, clock/time zone, race conditions, eventual consistency.
- Dependency: RPC/HTTP status, domain status, timeout, malformed response, credential/config mismatch.
- Runtime: environment, feature flag, dynamic config, deployment version, generated file drift.
- Test: invalid fixture, over-mocked dependency, missing cleanup, order dependency, live-infra assumption.
- Human/agent workflow: unclear acceptance, skipped failing path, unverified assumption, missing handoff.

## Evidence Template

```markdown
## Defect Diagnosis Evidence

- Symptom:
- Reproduction:
- Failing command/test:
- Environment/config:
- Narrowed layer:
- Localization move used (commit bisection | input reduction | suite bisection | boundary walk | difference diff | upstream trace | telemetry walk):
- Hypothesis log (hypothesis | prediction | falsifier | probe cost/risk | result):
- Active-test changes made and reverted:
- Proven cause:
- Condition switched on and off (what was forced, failure seen; what was removed, failure gone):
- Whole failure accounted for (each symptom and its size; for a slowdown, the parts together explain the gap):
- Other effects of the same mechanism (what is already affected and must be checked or repaired):
- Complexity verdict (simple | complex; `simple` must name the complexity triggers checked and found absent; `complex` must name which trigger fired + contributing factors by playbook lens):
- Fix:
- Verification:
- Regression test:
- Prevention update:
```

## Profiler / Tracer Tool Routing By Symptom

When the failure is a performance / resource / runtime-behavior symptom rather than a logic bug, pick the tool by symptom shape, not by team familiarity:

| Symptom | Default tooling | Routing |
|---|---|---|
| CPU-heavy / hot loop / unexpected slowness with one process saturating a core | flame graph + sampling profiler — pprof (Go), `py-spy` / `scalene` (Python), `perf` + FlameGraph (Linux native), Chrome DevTools Performance panel (web) | stack dev skill owns config (build with profiler symbols, enable runtime profiling endpoint) |
| I/O-blocked / process appears stuck but CPU is low | system trace — `strace` (Linux syscall trace; overhead varies widely with syscall load and can be large on syscall-heavy workloads, so use briefly and on representative samples), `dtrace` (macOS / BSD; broader dynamic tracing, not just I/O), `bpftrace` (eBPF, typically low overhead BUT a badly-scoped probe still hurts; verify the probe before attaching to a production process) | platform-observability owns eBPF-based pre-installed observers (Beyla / Pixie / Tetragon); stack dev skill owns app-level instrumentation |
| Memory leak / heap growth | heap profiler — pprof heap mode (Go), `tracemalloc` (Python), Chrome DevTools Memory panel (web), Instruments / Allocations (macOS), Valgrind massif (Linux native) | stack dev skill owns "how to enable heap profiling endpoint" |
| Concurrency / race / deadlock | race detector + lock-graph capture — Go `go test -race`, Java `ThreadMXBean.findDeadlockedThreads()`, Helgrind (Linux native pthreads), Python `faulthandler.dump_traceback_later()` + thread dump | stack dev skill owns runtime config; this skill owns "look at all threads, not just the one that hit the breakpoint" discipline |
| UI lag / dropped frames | Chrome DevTools Performance for frame-level profiling + Lighthouse for audit-style triage (web); Android Studio CPU Profiler + GPU Inspector (Android); Xcode Instruments Time Profiler + Hitches (iOS) | product-ui-ux-design owns user-facing perception; stack dev skill owns tool config |
| Network latency / packet loss / TLS handshake | `tcpdump` + Wireshark for capture; `curl -v` / `httpstat` for HTTP-level; `mtr` / `traceroute` for path | platform-service-connectivity owns mesh / proxy debug; this skill owns "capture both sides of the wire" discipline |
| Distributed-system request-path mystery | OTel trace + exemplar walk per the SKILL.md Phase A observability-driven rule; do NOT default to single-service profiler when the symptom crosses service boundaries | platform-observability owns the trace UI; this skill owns the trace-first workflow |

The usual mistake is to reach for the profiler the team knows best, whatever the symptom: a Java team uses `jstack` on a Python service, a web team uses Chrome DevTools on server-side latency. Pick the tool whose data model matches what is broken, then load the stack dev skill to learn how to enable it.

## Localization Playbook

Locating the defect is usually the most expensive phase — harder than reproducing or fixing it (arXiv 2103.12447, a 2021 survey of 102 programmers' recently fixed bugs) — so choose the localization move by the failure's shape before forming hypotheses:

- The table condenses SKILL.md Phase A.2; a recipe here must never loosen a condition SKILL.md states (a safe rerun, redacted metadata, a pathspec only where the evidence confines the cause to it), and SKILL.md wins when the two disagree.

| Failure shape | Move | Recipe |
|---|---|---|
| Regression with a known-good and a known-bad commit | commit bisection | `git bisect start && git bisect bad <bad-sha> && git bisect good <good-sha> && git bisect run <script>`, with the exit codes in SKILL.md Phase A.2; stack-specific script idioms (`pytest -x`, `go test -run`, `npm test --bail`) belong to the stack dev skills; narrow with every known-good commit, and with `-- <paths>` only when evidence confines the cause to those paths — if the restricted search finds no commit that reproduces the cause, rerun over the full range; `--first-parent` for merge-introduced regressions; `git bisect log` / `replay` to hand off a half-finished search; alternate terms (`--term-old fast --term-new slow`) when the "bad" state is a slowdown or a fix rather than a bug |
| Failing input / config / dataset, no commit axis | input reduction (delta debugging) | halve the failing input; if neither half fails, keep cutting smaller chunks (quarters, eighths) until every remaining piece is needed; the minimal failing input is both the reproduction and a localization clue |
| Passes alone, fails in the suite. Only when the failure reproduces on every run in a fixed serial order. (If it is parallel or intermittent, keep the failing schedule and validate each kept or dropped subset over repeated runs per the flaky-test rule, or route it to concurrency diagnosis.) | suite bisection (order-preserving delta debugging) | halve the set of tests that run before the failing one, keeping the original order, and keep a failing half. When neither half fails on its own, remove one chunk at a time, and keep the reduced set whenever the failure persists without that chunk. Then halve the chunk size and repeat. Stop when every remaining chunk is needed (a minimal ordered subsequence that pollutes the test, e.g. A and D out of A–D), or when you find the shared fixture or state it leaves behind. Fix the isolation, not the victim test |
| Multi-component chain | boundary walk | only when the chain can be re-run safely and every boundary is reachable: in ONE run log allowlisted, redacted metadata at each boundary (ids, sizes, status codes, field presence, config keys received — never raw bodies, headers, secrets, PII, or env/config values); the first boundary whose output is wrong owns the search; otherwise use the telemetry walk, partial boundary evidence, or layer narrowing and record the visibility gap |
| A passing analog exists (sibling test, other endpoint, last-good build) | difference diff | enumerate every difference between working and broken; include executed-path differences — coverage, trace spans, or request attributes that only the failing population carries — not only inputs and config |
| Build or release-tool failure | smallest owning tool | shrink the failing command step by step: from app build to native build settings, compiler, asset/storyboard compiler, package resolver, code generator, or emulator/simulator runtime discovery |
| Wrong value observed downstream | upstream trace | follow the value backward to the first point where a correct input produced a wrong output; that transition is the defect and the observation point is only where it surfaced — fix there when it is owned and changeable, otherwise record the upstream cause and enforce the contract at the nearest owned boundary |
| Production symptom that cannot be re-triggered | telemetry walk | alert → exemplar trace → span tree → logs by trace-id (SKILL.md Phase A.4); group the failing population by attribute and compare it against the baseline to find what is different about failing requests |

## Red CI Cause Classes

A red CI pipeline or job is not by itself a defect in the code or a dependency. Read the failing job's own trace, not only the red or green summary, and classify the cause before you touch code.

Refining the test-evidence classes in the entrypoint's Phase A Isolate step, sort a red CI result into one of four classes. In some of them the code may be fine:

- **(a) Trigger-variant artifact.** The same job may run with more than one configuration: for a branch or push, for a merge request, or manually or on a schedule. The trigger can then decide the default variables or the ref that is checked out, so a red result on a non-gating trigger may be benign. Conclude that ONLY after you have confirmed that the *same failing check* ran on the gating path and is green there. A gating pipeline that is green overall but never runs that check does not clear it. If only the non-gating trigger covers the check, for example in a suite that runs only on a schedule or manually, treat the failure as genuine (d). In a repository with only one variant, skip this class; reading the trace first and classifying the cause still apply.
- **(b) Retriable infra flake,** for example a lock collision on a shared runner. Confirm it by the flaky-test rule in SKILL.md: rerun N times and record the ratio. A failure that reproduces 100% of the time is deterministic, not a flake. Still look for the signature of the collision in the trace of the red run, because green reruns cannot tell an infra flake from a genuine intermittent bug in the code. Without that signature it is not an infra flake but an open intermittent failure: force it (next section) or treat it as (d).
- **(c) Deterministic non-code infra fault:** toolchain or runner-image drift, a stale cache or vendored artifact, an expired credential or quota. It reproduces identically, so it is NOT a flake. Before you rule out the code, you must also show that the failure is **code-independent**: confirm that the same failure reproduces on a known-good baseline (the parent or last good commit, or a build without the change) under the same runner and toolchain. If the failure appears only *with* the change, it is (d), however much it looks like drift. Route it to platform or infra only after that baseline check, and then do not attribute it to the code.
- **(d) Genuine code or dependency failure.**

## Forcing An Intermittent Failure

Start from what the failing run shows and what the code assumes. Work on a disposable copy with synthetic data, never against a live system. Force one assumption at a time, and look for the *same* error, not just any error. Then remove only that change and see the failure go.

| The code or test assumes | Force it by |
|---|---|
| One worker, thread or request reaches a point before another | a delay inside each of them in turn, at the gap between the check and the use |
| All parallel jobs have started, or none has finished yet | one job made much slower, then one much faster, than the rest |
| A file, row or message is complete once it exists | a pause between creating it and writing it |
| A name, id or timestamp is unique | many calls at the same moment; also compare the *contents* of the results, since a collision can overwrite data without an error |
| A wait or timeout is long enough | the awaited step slowed past it, or the process limited to little CPU; a longer timeout only makes this rarer |
| Tests or steps run in this order | the failing run's order, a shuffled order with a recorded seed, or suite bisection above |
| The machine is like this one | the failing run's CPU type, core count, memory limit, locale, time zone and tool versions |
| The other side reads all its input, or answers | a large input, an early exit, a dropped or slow reply |

If none of them reproduces it, add logging for the assumption that is hardest to force, redacted as in Phase A.2 and only where you may edit, and keep the defect open. Waiting for the next occurrence needs the severity gate in Convergence Control.

## Slower Or Costlier Than Before

1. Run the last good and the first bad version on the same input and machine, several times each. If the good version no longer runs, use its recorded numbers and say so.
2. Split both totals by stage or call count. Counts are steadier than times: calls per item, rows read, retries, model turns, cache hits.
3. Take the stage with the largest difference, not the largest total, and ask what makes it do more work or wait longer. Read every change between the two versions that touches it, including one described as an optimization.
4. Undo one change at a time and measure. Write down how much of the gap each explains.
5. Parts do not always add up. When two stages run in parallel, undoing either one alone may show no gain; when two causes interact, undoing one may recover most of the gap and hide the other. Undo them together as well, and compare counts per stage, not only total time.
6. Stop when the parts explain the gap. After the fix the number must be back near the last good one; if it is only better than the bad one, a cause is left.

## Probe Ordering And The Hypothesis Log

Order the probes; do not merely list hypotheses. For each candidate cause, record:

- the observation that only this cause produces;
- the observation that cannot occur if this is the cause: the falsifier. Collect this one first;
- what the probe costs, and what it risks.

Then apply the ordering rule in SKILL.md. Safety is a filter, not a rank, so first reject every probe outside the safety boundary. Rank the rest by how many alternatives each rules out per unit of cost. Break ties by likelihood, then by residual risk.

Watch for:

- **Confounders:** a probe run from the wrong host or network location, or with the wrong credential, fails for its own reasons.
- **Side effects of active probes:** more CPU changes race timing, and verbose logging makes latency worse. Revert the change before the next probe.
- **Probes that are only suggestive,** as with races and deadlocks: record the evidence grade next to the result.

Running log, kept while diagnosing and pasted into the evidence template at closeout:

| # | Hypothesis | Prediction (observation only THIS cause produces) | Falsifier (observation that cannot occur if it is true) | Probe (cost / risk / side effects) | Result | Conclusion |
|---|---|---|---|---|---|---|
| 1 | ... | ... | ... | ... | rejected / confirmed / suggestive | ... |

Check each new hypothesis against the rows above before spending a probe; a rejected class re-entered under a new name counts toward the three-strike reassessment in SKILL.md.

## Sources

Verified against the primary page when this playbook was written; for audit, not required reading.

- Google SRE Book, ch. 12 *Effective Troubleshooting* (`sre.google/sre-book/effective-troubleshooting/`): the hypothetico-deductive model; common pitfalls (irrelevant symptoms, unsafe tests, latching on to past causes, spurious correlation); simplify and reduce, bisection over components; "what touched it last"; test design — mutually exclusive alternatives, decreasing likelihood weighed against risk, confounders, side effects of active tests, suggestive tests; take clear notes; negative results.
- The Debugging Book (`debuggingbook.org`): *Introduction to Debugging* — the scientific-method loop, a fix requires a diagnosis showing both causality and incorrectness, keep a log; *Reducing Failure-Inducing Inputs* — delta debugging; *Statistical Debugging* — suspiciousness ranking of executed lines.
- `git-scm.com/docs/git-bisect`: run exit codes, skip, pathspec and multiple good commits, log/replay, alternate terms, `--first-parent`.
- *What we can learn from how programmers debug their code* (2021, arXiv 2103.12447): locating a bug is harder than reproducing or fixing it; memory and concurrency bugs consume disproportionate time.
- Agentless (Xia et al., 2024, arXiv 2407.01489): localization → repair → validation with reproduction and regression tests as a strong, simple baseline.
- Microsoft Research, *debug-gym* (2025): coding agents typically rewrite code conditioned on the error message; access to interactive debugging tools (breakpoints, value printing) improves repair, and current agents still under-use them.
- *Where Is the Bug and How Is It Fixed?* (Böhme et al., ESEC/FSE 2017): 97% of professional developers' patches passed the failing test, 63% were correct; regressions and incomplete fixes outnumbered symptom fixes.
- *An Empirical Analysis of Flaky Tests* (Luo et al., FSE 2014): async waits, concurrency and test order are the top causes, and 24% of the fixes changed the code under test, nearly all of those fixing a real product bug.
- *The Importance of Discerning Flaky from Fault-triggering Test Failures* (Haben et al., 2023, arXiv 2302.10594): in Chromium CI, dismissing failures predicted as flaky missed about three quarters of regression faults.
- *Simple Testing Can Prevent Most Critical Failures* (Yuan et al., OSDI 2014): 77% of the sampled production failures could be reproduced by a unit test, and 92% of the catastrophic ones came from mishandled errors the software had already signalled.
- Blameless postmortem: Google SRE Book, `sre.google/sre-book/postmortem-culture/`. Swiss Cheese model: James Reason, accident-causation research.
- *Beyond Fault Localization* (Lu et al., 2026, arXiv 2608.21310): in agents' wrong diagnoses, over half claimed a causal link they never tested, and 30-44% read missing data as healthy.

## When Stack-Specific Skills Take Over

- Use Go/Python backend development skills for concrete commands, package layout, DB/Redis/MQ/protobuf/schema tests, generated files, and code patterns.
- Use the relevant architecture skill when the prevention changes service boundary, source of truth, contract compatibility, auth, release runtime, or data ownership.
- Return here to finish root-cause evidence and prevention routing.
