# eval Agent Contract

Measurement surfaces for agent behavior: fixtures consumed by the behavior-eval
harness, plus standing audits that read real host transcripts. Nothing here
enforces repository changes. These produce machine-readable advisory evidence
and next actions that an agent learning loop can consume; human reading or
intervention is optional.

Rules:

- **Advisory by construction.** Nothing in this directory may become a merge
  gate. An automated eval controller may continue, repair, reject or roll back
  an isolated candidate, but it cannot authorize merge, push, release or deploy.
  These tools classify free-text briefs and prompts with heuristics, and
  heuristics over open semantics do not converge reliably.
  Standing measurement tools exit non-zero only when the scan itself broke,
  never because the measured population looked bad. The causal synthetic smoke
  is the explicit exception: contract-complete but provider-unevaluated exits
  `3` so automation cannot promote it as a green gate.
- **`frozen_at_sha` is an ancestry/batch marker, not a "validated at" stamp.**
  Use `root` for fixtures that belong to the initial public snapshot. An
  explicit SHA must resolve to an ancestor of HEAD; otherwise the fixture is
  drifted and excluded from regression judgement. The marker does **not** claim
  that the expected behavior was already implemented at that revision.
  `test_routing_bank_integrity.sh` (registered in the regression runner) is what
  actually enforces the ancestry property at commit time; it deliberately does
  not evaluate routing, because the grader needs a live model and therefore
  cannot be a deterministic lane.
- **State what the number is NOT.** Every tool documents its blind spots at the
  top of the file, in the same place a reader looks before citing it: what it
  cannot classify, what it counts as a proxy for something it cannot measure
  directly, and which conclusions it does not support. A measurement that
  overstates its own scope is worse than no measurement, because it gets quoted.
- **Isolate what you count.** Host transcripts interleave injected context with
  authored content — the routing block itself contains skill names and
  contract field names, so scanning raw transcript text reports fabricated
  numbers. Count structured events (`tool_use` nodes), and isolate the authored
  brief before matching against it. Three separate measurements of one defect
  can otherwise be misleading.
- **Version event topology.** Skill evidence uses a named event contract and a
  field-topology fingerprint. Unknown Skill/tool-result shapes are
  `unverifiable` and visibly degraded; add a sanitized known-answer fixture
  before registering a new shape. `skill-event-fixtures-v1.json` and
  `skill-event-fixtures-v2.json` are separate pinned contracts: v2 adds the
  per-invocation index, `tool_use_id` and completion semantics that matched-call
  evaluation and external extractors bind to. Neither file may be regenerated
  from parser output.
- **Read-only against host state.** Tools here inspect `~/.claude/projects` and
  similar; they never write to, prune, or reshape it.
- **Trial runners write only to explicit private output roots.** Causal-eval
  code may create isolated task checkouts and 0700/0600 artifacts under the
  caller's `--out` path, but it must not write to host transcripts, the runner
  source checkout, the committed fixture tree, or a sibling trial. Every
  causal-core path needs both an allowlisted file-access audit and separate
  session/provider-memory evidence; neither substitutes for the other.
- **Keep held-out truth outside the repository.** Committed held-out manifests
  contain content-addressed `corpus://` references and metadata only. Actual
  prompts, hidden tests, grader truth, arm assignments, model outcomes and
  identity-bearing access events stay in the private corpus/output root.
- **Synthetic smoke is runner evidence only.** Fixture-only E10 completion proves
  deterministic scheduling, artifacts and gate evaluation. It does not prove
  a real provider is isolated, a grader is calibrated, or CCL skills
  improve quality, so the expected not-evaluated result exits `3` rather than
  masquerading as a green gate. Pending active-control arms remain non-runnable
  until the pre-registered independent-candidate and blinded-selection rules are
  met.
- **Paired tasks carry their own proof.** `paired-tasks/*.json` are synthetic
  worlds for `skills/skill-extraction-workflow/scripts/skill-paired-eval.py`:
  every check must fail on at least one bad oracle trajectory and pass on the
  good one (`--check-oracles`), a world never references a real repository,
  and run output stays under a private `--out` outside every checkout.
- **Content checks are text proxies.** `file_matches` and `file_lacks` match a
  regular expression against working-tree files a glob selects (fnmatch, so
  `*` crosses directories; `.git` and symlinks skipped). They see words, not
  behavior: a mechanism named in a comment passes. Each task's `not_measured`
  must say which wrong implementations still pass. Setup files must not already
  satisfy a check that stands for new work; a check that guards something the
  setup holds (for example a reservation that must stay) may match it.
- **Code quality tasks are graded by hidden tests.** `code-quality-tasks/*.json`
  run on the same runner (`--tasks-dir`). `hidden_files` are written into a copy
  of the agent's work after the run, and each `hidden_test` check names one test
  and the output line that proves it ran. The brief states outcomes and interface
  facts, not the mistakes to avoid: a brief that lists the pitfalls is passed by
  every model. Every behavior a hidden test asserts must still follow from the
  brief or an interface comment, and the test must accept any other sound design.
  Each task needs a do-nothing
  bad trajectory, and `after_good` trajectories that put one mistake into the
  good solution and fail only the checks they name. `code-quality-summary.py`
  counts a run as right only when every check passed. The skills serve many
  agents: `code-quality-agents.py` runs the same tasks with Codex and OpenCode,
  and a claim about the skills must name the agents and models it was measured
  on. Codex and OpenCode run confined (`confined.py`), because an unconfined
  agent was seen reading other samples and searching for the graders. The hidden
  tests run the agent's code, so they are confined too: with
  `skill-paired-eval.py`, pass the program as `--test-wrapper`.
- **A Claude login never leaves its place.** Never copy, mount (read-only
  too) or link one into a sandbox, a temporary home or a sample directory, nor
  pass its key in a variable: `claude -p` runs outside with its own login
  directory, never through `confined.py`. Nothing then hides the answers from
  it, so read every sample `skill-paired-eval.py` marks with suspect paths and
  discard those that opened another sample or a grader. OpenCode's login file holds every provider's
  key, so only the tested provider's key is passed. Python tests run
  with `-b`, so that what the work logs cannot hide the line that proves a test
  passed. Read every failure before trusting it: a careful solution the test did
  not foresee is a fault of the task. After a formal run, change
  a task only under a new id, or its results stop being comparable.
- **Design documents are judged against a calibrated rubric.** The
  `arch-design-*` paired tasks only check that a design document exists.
  `design-judge.py` reads the saved runs afterwards, excludes a run that changed
  a file the task set up or added one outside `docs/`, and judges each remaining
  document against `design-rubrics/<task>.json` with a language model. A
  positive verdict needs a quote found verbatim in the document, and a rubric
  item is counted only after the judge reproduced the expected verdict on every
  known-answer document next to the rubric (`--calibrate`). Each rubric item
  needs a known answer where it holds and one where it does not. Changing the
  rubric items, a known answer, the prompt, the parsing and voting functions
  listed in `JUDGING`, the judge model or the vote count voids earlier
  calibration and judgments; a change to a function that decides a verdict
  belongs in `JUDGING`.
- **No project, person, or repository identity in committed output or fixtures.**
  Sample rows printed for diagnosis carry a truncated path and an agent id, never
  brief bodies — a dispatch brief may contain proprietary or personal content.

Validation:

- `python3 -m unittest eval/test_subagent_owner_audit.py`
- `python3 -m unittest eval/test_skill_effectiveness_bridge.py`
- `python3 -m unittest eval/test_skill_effectiveness_trial.py`
- `python3 skills/skill-extraction-workflow/scripts/test_skill_paired_eval.py`
- `python3 -m unittest eval/test_design_judge.py`
- `python3 eval/design-judge.py --check-fixtures`
- `python3 -m unittest eval/test_code_quality_summary.py`
- `python3 -m unittest eval/test_code_quality_agents.py`
- `make test-code-quality-tasks` (needs Go and Node 22.18 or later)
- `python3 skills/skill-extraction-workflow/scripts/skill-paired-eval.py --check-oracles`
- `python3 eval/skill-effectiveness/run.py smoke --fixture
  eval/skill-effectiveness/fixtures/e10-smoke.json --out
  /private/tmp/ccl-skills-e10-smoke` (only exit `3` is expected for the
  contract-complete fixture; exit `0`, `1`, `2` or any other status is a
  validation failure)
- `python3 eval/subagent-owner-audit.py --days 1` (runs clean on any machine;
  prints a no-data line when there are no transcripts)
- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`
- `git diff --check`
