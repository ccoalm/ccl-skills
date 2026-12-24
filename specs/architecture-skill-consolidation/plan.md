# One architecture skill instead of two

**Status:** steps 0 to 3b are done. The plan was written against `origin/main` 55c3ce5 on 2026-11-11. One independent review raised 11 findings; each was checked against the repository and all were accepted. Section 9 records how step 2 differed from the plan, section 10 records step 3a, and section 11 records step 3b.

**Decision:**

- Merge `go-microservice-architecture` and `python-service-architecture` into one skill, `software-architecture`. Its entry file (`SKILL.md`) holds the shared method and the defaults for three backend stacks. A domain-modelling step was planned and later dropped (2.2).
- Reach the other areas (frontend, mobile, LLM, terminal, platform) through a routing table and the existing owner-dispatch gate, which makes an agent load the owning skill before it edits code. Write no new topic references and no `typescript-dev` skill (one was added later, see section 9).
- Drop the code changes on `feat/product-rd-redesign`. First land that branch's records of its investigation and trials on `main`, then delete it.

The change is meant to improve three things in real work: architecture tasks load less entry text without losing constraints, Node.js and cross-stack designs get a named owner, and the domain model is written down during design and turned into assertions that can be checked. The comparison in section 6 decides whether it does; this plan does not claim it in advance.

## 1. What we found

Section 8 says how these numbers were collected.

| Observation | Data |
| --- | --- |
| The two entries share a skeleton | Same six second-level headings and a five-step core workflow in both; line similarity 0.31; 19 long sentences identical; about 31 KB each |
| Duplication sits in a few references | Of 12 pairs with the same file name, 3 are kept identical by a parity gate (similarity 0.88–0.92, about 750 lines a side), 5 are moderately similar (0.57–0.75, under 40 lines each) and 4 are mostly different (0.09–0.40) |
| Many references exist for one stack only | 15 for Go, 10 for Python |
| References are almost never read | 780 sessions on one machine, 2026-10-21 to 11-11: the Go entry was loaded 31 times and the Python entry 48 times. The `Read` tool opened their references 0 times; shell commands touched them in 2 and 9 sessions, including greps during repository maintenance |
| Domain modelling has no owner | The terms are spread over 14 skills and none makes it a step. Both architecture entries have one sentence about it in step 1: "identify the domain objects" |
| Node.js architecture hangs off a process skill | `product-rd-workflow` took it, under a clause saying that the missing Node.js architecture skill was a decision. `test_routing_pointer_integrity.sh` pinned the clause, and `defect-diagnosis` and `llm-inference-integration` had matching ones |
| One confirmed technical error | The Dependency Direction figure in the Go `architecture-playbook.md` showed `domain -> infrastructure adapters`, while the text beside it said the inner layer owns the interfaces. The figure drew the runtime call direction as if it were the code dependency direction |
| Citations of the old names | About 45 active files (26 in skills, 10 in docs, 5 scripts, others); 10 of the 159 routing-bank cases expected an old name |

Three conclusions from `feat/product-rd-redesign` shaped this plan. They are recorded in `specs/product-rd-redesign/validation.md` and `specs/product-rd-usage-audit/proposal.md`:

1. Moving entry text into references made the behavior metrics worse against both concurrent controls. During the trial nobody opened the moved text once.
2. Adding explanatory text to an entry did not change behavior in an experiment with 32 runs per group. Every rule that did take effect had a hook, a validator or a pinning test behind it.
3. Daily trial use cannot show a difference: each group would need about 200 sessions with code edits. Use a repeatable evaluation suite instead.

## 2. Design decisions

### 2.1 One entry, and text that affects behavior stays in it

`skills/software-architecture/SKILL.md` has four parts. The target was at most 20 KB, against 62 KB for the two old entries together.

| Part | Content | Source |
| --- | --- | --- |
| Routing | When to use the skill and when not to (a local DTO field, temporary component state or an implementation inside a settled design does not need it); which owner to load as well when the work reaches another area | New; replaces both Skill Routing sections |
| Shared method | Domain model, boundaries and dependency direction, contracts, data and state ownership, quality tradeoffs, decision record, written as a checklist to walk through | The stack-neutral items of both core workflows, plus the domain-model step |
| Stack defaults | One part each for Go, Python and Node.js, holding only defaults and assumptions that really differ by stack | The stack items of both entries; Node.js from the constraints already in `nodejs-service-dev`, to be checked |
| Reference index | One table grouped by topic | Both Reference Loading sections |

The stack defaults stay in the entry instead of moving to a "read this for your stack" file because of conclusion 1 above: moved text does not get read. The cost is about 5 KB of Python and Node.js defaults in a Go task, still far less than the previous 31 KB.

### 2.2 The domain model is the first step of the method

**Planned, then dropped in step 3b** (10.5 and 11.2), because the evaluation could not measure any gain from it: on this model and these tasks the baseline was already close to full marks. The design was as follows.

It applies when a business concept, a relationship between objects, a persistent state or a rule across modules changes. For a simple model, fields and rules are enough; layering or full DDD is not required. The result is a small table: concepts and the context they belong to, relationships, states and legal transitions, invariants, and the authoritative source of each piece of data. Each invariant is written as something observable, such as "a retry with the same idempotency key leaves one booking", and `testing-strategy` chooses the layer that checks it. When business rules conflict, they go back to the requirement owner with the technical consequences; the architecture skill does not change what was promised.

Conclusion 2 says such text alone does not change behavior, so two places were to point at the step:

- A line in the routing block that is injected with every user message (architecture, service boundaries, domain model: `software-architecture`). It had no architecture line, and it is the only text every session sees. The injection size gate limits it.
- An item "domain model (when it applies)" in the required content of the technical design gate in `product-rd-workflow`.

Both are still text. The owner-dispatch hook fires only when a repository has committed and enabled its own configuration and a governed code edit happens, so it never stops a session that only designs. The domain-model step therefore has no mechanical guarantee. The evaluation in step 3a decides whether it works, and must include design-only sessions.

### 2.3 No topic references for the other five areas

Frontend, client, LLM, terminal and platform architecture stay with their existing skills. For these areas the `software-architecture` entry holds only a table of at most seven rows (what the decision touches, which owner to load as well). It is registered as the architecture owner of every stack in the owner-dispatch map. Topic references would be a second copy of the truth that nobody reads.

### 2.4 Move the references with as little hand-merging as possible

| References | Treatment |
| --- | --- |
| The 3 mirrored pairs | Merge each into one file: one copy of the shared region (the text that is the same for both stacks), then a Go part and a Python part. The existing gate guarantees that the shared regions are identical, so a script can prove nothing was lost |
| The other 9 pairs with the same name | Move unchanged with a `go-…` or `python-…` prefix; no hand-merging in this round |
| The 25 stack-only references | Move unchanged; add a prefix where names collide |
| The Go dependency figure | Fix separately before the move: the figure shows code dependencies only, and one sentence explains the runtime call direction |

Hand-merging the moderately similar files brings little, because nobody reads them, and proving that nothing was lost is expensive. It waits until there is evidence that they are read.

### 2.5 Get references read

Whether a reference is read depends on how the entry points to it. In the same 780 sessions, leaving out those that maintained this repository:

| How the entry points | Examples | Reads |
| --- | --- | --- |
| Names one file at a specific action and requires reading it first, usually with a hook at that action | The merge-cleanup reference of `worktree-isolation`, the staged review contract of `code-review`, the implementation entry gate of `product-rd-workflow`, the session-vantage list of `tighten-doc` | 77–571 per file |
| A "load as needed" list of 20 to 30 items at the end | Both architecture skills and the stack development skills | 0–9 sessions for the whole skill |

`software-architecture` uses the first form:

- Each method step names at most one reference, inside the step: "when X is involved, read `<file>` before you conclude".
- Only references that would change a design conclusion get such a pointer at first: the three merged files (event-driven, multi-tenant isolation, data platform) and data modelling and migrations.
- The other references are listed in the index only, with no promise that anyone reads them.
- After the merge, count reads with `reference-access-census.sh`. If a reference with a pointer is still not read, rewrite the pointer or move its main points into the entry. If an index-only reference is unread for two counting windows in a row, it becomes a candidate for retirement; before retiring it, check whether it covers a rare but critical path.

Whether this kind of pointer works for architecture tasks was not known. The read count is watched after step 2 and is not a merge condition.

### 2.6 Checks that retire or change with the merge

- **Parity gate.** `check-parallel-stack-parity.sh`, its test, its call in `check-ccl-skills.sh` and its entry in `test_check_ccl_regressions.sh` have nothing left to compare and are deleted in the same change.
- **Grep gates.** Each mirrored file ended with a runnable "Mirrored-section grep gate" that forbids stack-specific words in the shared region. In a single file it scans only from the start marker to the first stack part, or one stack's part would trip the other's check.
- **Source register.** `source-register.md` logs skill changes and their evidence, one table row each. A locator in a row names a file and an anchor, a phrase that must occur in that file. 14 locators pointed at the two old skills or at the parity script. `register-firing-path-resolution.rb` checks the whole register and requires each file to exist, so appending rows is not enough. The script needs a tested way to resolve "this file moved to a new path", and the parity command must be registered as retired. This was expected to be the only change to gate logic in step 2, with its own failing-first test.
- **Routing bank.** Changing the 10 expectations triggers `test_frozen_case_sanctity.sh`: each needs an appended register row with `case-rescoped: <id>` and a reason. Run it locally with `CCL_SKILL_BASE_REF`; without that variable the check skips itself and CI rejects the change later.
- **`parallel-stack-references-pattern.md`.** The pattern still fits other pairs, so it stays, with a neutral example. It gains a second form: when callers do not enter by stack, one file holds the shared text plus a part per stack and needs no parity gate.
- **"Node.js has no architecture skill" clauses.** The ones in `product-rd-workflow`, `defect-diagnosis`, `llm-inference-integration` and `nodejs-service-dev` (description and body) now point to `software-architecture`. The assertions in `test_routing_pointer_integrity.sh` change with them and must not simply be deleted. The existing case `route-nodejs-architecture-not-go-python` gets a new expectation and a `case-rescoped` row, because adding a new case would contradict it.
- **`impact-chain-gate.rb`** picks upstream owners by the suffix `-architecture/SKILL.md`, so the new name matches without a change.

### 2.7 What this plan leaves out

| Left out | Why |
| --- | --- |
| A `typescript-dev` skill | No evidence from real tasks. Propose it separately when there is (it was added later, see section 9) |
| Six topic references and "shared authoritative text" across skills | Section 2.3 |
| The old names as forwarding skills | They would keep using up the skill-list budget and compete with the new entry for routing |
| Moving `quality-attributes.md` and `modular-monolith-heuristic.md` out of `product-rd-workflow` | A better home but no change in behavior, and it disturbs pinned phrases. Deferred |
| Checking the effect by daily trial use | The sample is too small (section 1, conclusion 3) |

## 3. What happened to `feat/product-rd-redesign`

| Part | Decision | Why |
| --- | --- | --- |
| The rewritten `product-rd-workflow` entry with its references, scripts and specs/065 changes | Dropped | Its own trial did not validate it. It was 125 commits behind `main`, conflicted in the entry and in `source-register.md`, and used commands `main` had removed |
| `specs/product-rd-redesign/` (plan, design, validation) and `specs/product-rd-usage-audit/` (plan, proposal) | Landed on `main` | They are the only source of the three conclusions in section 1 |
| The review results in `evidence/*.json` on that branch | Not brought over | They review a dropped candidate and would confuse the review-evidence check of later rounds |
| The remote branch, local branch and worktree | Deleted once the records were on `main` | The worktree held only ignored cache files |

The records go in as a documentation-only PR that touches neither `skills/` nor `hooks/`; the branch is deleted only after checking that they are on `main`. Any later attempt to slim `product-rd-workflow` is a new round and follows those conclusions: lines that affect behavior stay in the entry or become hooks, and the evaluation suite decides.

## 4. Which owners change

| Owner | Status | Change or reason |
| --- | --- | --- |
| `software-architecture` | New | Entry, moved references, and the `agents/openai.yaml` every skill needs, with its default prompt naming the new skill |
| `go-microservice-architecture`, `python-service-architecture` | Deleted | Merged, in the same change as the citations |
| `scripts/install-opencode.sh` and its migration test | Updated | Recognizes the two old skill directories as shipped by this repository and moves them to a backup, from both OpenCode's own skill directory and the one shared with other tools. Before, it could do this for only one historical skill |
| `product-rd-workflow` (upstream, coordinates) | Updated | Owner names in the architecture gate and owner-dispatch, the Node.js clause, the domain-model item in the design gate |
| `go-microservice-dev`, `python-service-dev`, `nodejs-service-dev`, `defect-diagnosis`, `llm-inference-integration` | Updated | Where architecture questions go |
| `web-react-dev`, `app-cross-platform-dev`, `miniapp-product-dev`, `terminal-cli-dev`, the three `platform-*` skills, `product-ui-ux-design` | Pointers only | Old names replaced; their own content untouched |
| `skill-extraction-workflow` | Updated | The checks in section 2.6; register rows are appended, never edited |
| `docs/SKILLS.md`, 9 handbooks, the routing bank | Updated | Renames; 11 cases change expectation (10 with old names, 1 for Node.js), plus new cases |
| `testing-strategy` | Unchanged | Already chooses the layer that checks an invariant; the entry points to it |
| `feature-risk-router`, the four requirement skills, the two release skills, `code-review` | Unchanged | They do not cite the old names; checked again with grep during implementation |
| Historical records in `specs/` and `eval/evidence/` | Unchanged | They keep the historical names |

## 5. Order of delivery

Each step is one PR to `main` that can be reviewed on its own. Section 7 gives the order for reverting.

| Step | Content | Exit condition |
| --- | --- | --- |
| 0 | Land the redesign records on `main`; delete its branch and worktree | The records can be read on `main`; the branch is gone |
| 1 | Fix the Go dependency figure | The figure matches the text; the review passes, and so does the challenge, a second review that tries to break the fixed change |
| 2 | Create `software-architecture`, move the references, delete the two old skills, change every active citation, retire the parity gate, change the routing bank | The zero-loss map is complete; `make test`, the heavy regression suites, the public-text check and the review-evidence check pass; static routing analysis has no blocking item |
| 3a | Build a behavior evaluation for architecture tasks (tasks, judge, negative controls, repeat count, pass criteria) and measure `main` as the baseline | It tells apart two hand-written samples, one that states the invariants and one that does not; the baseline is recorded |
| 3b | The domain-model step, the routing line and the Node.js defaults | Merge only if step 3a's comparison improves. Otherwise narrow or withdraw it; step 2 is not affected |

Step 2 only reorganizes, so the rules must keep their meaning. Step 3 adds behavior. They are separate so that a result can be traced to its cause.

Two assumptions could change the plan and had to be tested before step 2 started:

1. An entry of about 20 KB passes the entry-size gate, which blocks over-budget additions with no waiver. If it fails, compress the stack defaults; if that is not enough, use a core entry plus a stack-defaults reference and accept the risk that it is not read.
2. One `description` of at most 800 characters covers the Go, Python, Node.js and general architecture trigger phrases without losing any of the 10 existing cases. If it cannot, the phrases those cases need come first and the rest is decided in the body.

## 6. Verification

| Layer | Check | When |
| --- | --- | --- |
| Zero loss | Map every obligation (each rule the text imposes) in the two old entries to a place in the new entry or a reference, including each pinned phrase. Check the 3 mirrored pairs as whole files, part by part: the preface with its sanitization note, the shared region, the stack parts and the backlog list. Check references that moved unchanged by content hash | Step 2, local |
| Routing | `make eval-routing` has no blocking item; the bank passes after 11 expectation changes, with `CCL_SKILL_BASE_REF` set for the rescoping check. New cases of three kinds: a cross-stack domain model, and two that must not be sent to this skill, a local DTO change and a trace added to an existing path | Step 2, local |
| Repository gates | `make test`, `test_check_ccl_regressions.sh --heavy-only`, `check-public-sanitization.py`, `check_review_evidence_present.py` after fetching the target, `shared_git_surface_gate.py` | Every step, local; CI checks again |
| Review | One independent review and one challenge per PR, then one incremental review of what changed after the challenge | Every step |
| Behavior comparison | Nothing in the repository could run this: `eval/paired-tasks` had four worktree tasks with file, Git and command checks, and the ready-made commands of `eval/skill-effectiveness` do not run effect trials. The evaluation itself is therefore the deliverable of step 3a. Tasks: the same business constraints designed in Go and in Python; service boundaries and data ownership of a Node.js service; a booking domain with state transitions and concurrency rules; sessions that design without changing code. Criteria: are invariants written and tied to a check, how many stack constraints are missing, is the dependency direction right, how many entry bytes are loaded | Built in 3a. 3b merges only on improvement. Step 2 relies on the zero-loss and routing checks instead |
| Installation | Upgrade test: in a directory with the old version installed, the new skill can be found and the two old directories are gone, in both skill directories | Step 2, local; checked on real hosts after the merge |

**Quality checks.** The domain model is the subject of the plan and is checked by the behavior comparison. Observability, user experience and performance do not apply: the round changes skill text, scripts and the routing bank, and no request path, interface or runtime cost. Loaded bytes are recorded as a cost. No sensitive input is under a caller's control, the move changes no permission or isolation rule, and the zero-loss map covers the security items too.

## 7. Risks and reverting

| Risk | Response |
| --- | --- |
| One entry triggers less well for one stack | Every existing case stays and Node.js cases are added; if routing gets worse, step 2 does not merge |
| Compressing the stack defaults drops a constraint | The zero-loss map checks each one. An item that cannot be compressed goes to a reference and is marked as moved, and the comparison tests those items |
| The domain-model step does not change behavior | The comparison in step 3 decides. If it does not pass, withdraw it; do not add more text to rescue it |
| The old skills stay on hosts that have them | `make update` does not remove old directories. The install script does, from step 2; check the directories on each host after the merge |
| Other open branches cite the old names | Before step 2 merges, fetch and grep every remote branch (at the time `dev` and the redesign branch, which step 0 handles) |

Revert in reverse order. Step 3b changed the new entry and the upstream list, so it must be reverted before step 2; otherwise edits collide with deletions, or both generations of entries exist at once. Reverting step 2 restores the two old skills, the parity gate and the old installer; check the host directories then too. The evaluation of step 3a, the correction of step 1 and the records of step 0 stay.

## 8. How the evidence was collected

- Similarity and matching names: `difflib.SequenceMatcher` file by file over `skills/` exported from `origin/main`.
- Citations: `git grep -lE 'go-microservice-architecture|python-service-architecture' origin/main`, without the two skills' own directories.
- Loads and reads: counts of `Skill` calls, `Read` calls on `skills/<name>/SKILL.md` and `skills/<name>/references/`, and shell access, from the session records of one machine and one user over three weeks. Only counts were taken.
- Redesign conclusions: the two specs records named in section 1.

Outside sources serve only the wording of the domain-model step (bounded contexts, quality-attribute tradeoffs). They were to be checked against the originals when step 3 was drafted; this file cites no unchecked source.

## 9. Step 2 as implemented

Baseline `origin/main` 2126c9d. [`zero-loss-map.md`](zero-loss-map.md) says where the content went and [`evidence/validation.md`](evidence/validation.md) has the check results.

What differs from sections 2 to 6:

| Plan | What was done | Why |
| --- | --- | --- |
| Node.js defaults in step 3b | The step 2 entry already has a Node.js/TypeScript part, and TypeScript is in the trigger phrases | TypeScript is one of the main development languages, so its architecture requests need the same entry as Go and Python. All of it comes from constraints already in `nodejs-service-dev`; no rule was added. The cost: step 3b no longer compares this part, and only the step 3a evaluation can show its effect |
| Entry of at most 20 KB | 23.7 KB | The extra is the Node.js/TypeScript part and the table for other areas. The size gate blocks at 50 KB and 5,000 words |
| Compress the old entries into the new one; move what does not fit and mark it | The whole old text moved word for word into `service-design-rules.md`; each step of the new entry keeps a one-line summary of the obligations, and the stack defaults stay in the entry in short form | A script cannot prove that rule-by-rule compression loses nothing, but it can prove a verbatim move. Each step names the file; reads are watched as in section 2.5 |
| 11 cases change expectation | 14 rescoped, 4 new | Besides the 10 old names and the Node.js case, 3 cases listed an old name in `must_not_route_to`. A TypeScript service-architecture case was added to the three planned kinds |
| Only the locator gate changes logic | The routing-existence check and the Markdown citation check also got new exemptions | The register is append-only. 15 of its rows name an old skill in a routing context and 4 cite an old reference path, and they cannot be edited. Both checks already have a list that exempts historical rows by digest, so the rows were added there. The logic did not change |
| `impact-chain-gate.rb` needs no change | The new name does match, but two other things had to change. Deleting a decision owner's whole package passed only if git saw a pure rename, so merging two packages had no legal path. And a line in another owner's reference that only swaps the old name for the new one had no rule to anchor to | The successor's register row declares the merged owners with `retires:`. The gate accepts it only after confirming that the owner was deleted in this round and that the successor's package has its files. Pure name swaps in other owners then count as the existing identifier-rename class. An undeclared deletion, or one without a successor, still blocks |
| Check outside sources only in step 3 | Step 2 checked every item of the shared method against public practice and theory, in `skills/software-architecture/references/method-grounding.md` | Used only to confirm, narrow or reject existing rules; no rule was added. Practices the sources recommend and this skill does not require are listed as candidates for step 3b |
| Not mentioned: register locators pin the three "Node.js has no architecture skill" clauses | The wording changed with the routing. The old locators are exempted by the existing mechanism, each bound to the digest of its row, and new rows point to the new wording | The rule changed on purpose: Node.js architecture now has an owner |

Section 2.7 rejects `typescript-dev` for lack of evidence from real tasks. Since TypeScript is one of the main development languages, that reason needs another look. This step did not add the skill; a separate proposal should decide whether `nodejs-service-dev` keeps TypeScript implementation or it moves out. That proposal is `specs/typescript-dev-skill/plan.md`: it added the skill for the language layer and left Node.js services with `nodejs-service-dev`.

Both assumptions in section 5 held. The entry passed the size gate, and one 690-character `description` covers the Go, Python, Node.js/TypeScript and general phrases. The validation record has the measured routing of the existing cases.

## 10. Step 3a as implemented

Baseline `origin/main` b2a6fa3. This step only adds an evaluation. It changes no skill text and therefore no agent behavior.

### 10.1 What the evaluation consists of

| Part | Where | What it does |
| --- | --- | --- |
| Six design tasks | `eval/paired-tasks/arch-design-*.json` | Each gives a requirement and a minimal service skeleton, and asks for a design only, written to `docs/design.md`. The existing paired runner runs them and checks only that the document exists |
| Rubrics | `eval/design-rubrics/<task>.json` | The task's business invariants, stack constraints and dependency direction |
| Known-answer samples | `eval/design-rubrics/<task>.*.md` | 2 or 3 hand-written designs per rubric: everything stated with a mechanism, rules stated without a mechanism, only interfaces and tables, topics listed only as risks |
| Judge | `eval/design-judge.py` | Reads the saved runs afterwards. It excludes runs that changed files the task had created or added files outside the project's `docs/`. For the rest it decides, item by item, "stated" and "tied to a mechanism or check" |

Four tasks are explicit: the requirement states the business rules. They are the same partial-refund requirement in Go and in Python, a meeting-room booking in Go, and splitting out a notification service in Node.js/TypeScript. Two are implicit: the requirement lists only features and the designer has to work out the rules. They are the refund in Python and the booking in Go. Section 10.5 explains why the implicit ones were added.

The items follow the criteria in section 6. For dependency direction, the judge decides only whether the document states a direction. It cannot tell whether a dependency in the design points the wrong way.

### 10.2 Why the judge can be trusted, and what it cannot say

A language model reads free text, so the judge first has to show that it can tell good from bad:

1. Every positive verdict needs a verbatim quote. If the quote is not in the document, the verdict becomes negative.
2. Each document is judged three times and the majority wins.
3. The judge is calibrated on the known-answer samples. An item counts only if the judge reproduced the expected verdict on every sample of that rubric; an item that fails is removed from every number and listed in the report. A change to the items, the samples, the prompt, the parsing or voting code, the judge model or the vote count voids all earlier calibration and verdicts. The code that calls the model, caches and reports is outside that rule.

All 42 items in the six rubrics passed calibration, which meets the exit condition of step 3a in section 5. The samples that state rules without a mechanism and those that only list topics as risks were also told apart correctly.

One item disagreed at first, because of the sample and not the judge. The interfaces-only sample for the notification task said the order service sends it events through a message queue, which does imply an asynchronous handover. The sample was changed to a synchronous call; the judge was not changed.

The deterministic part has 46 unit tests that call no model. Each of the judge's 40 protections was removed or loosened in turn, and every one of those mutations turned a test red.

The header of `eval/design-judge.py` lists what the evaluation cannot say. Most important: it is not a design-quality score; calibration covers only those dozen or so samples, so a document written differently may be misjudged; and the judge and the tested agent come from the same model family, so their agreement is not independent evidence.

### 10.3 Run conditions

The tested agent and the judge both used `claude-opus-5-5`, the agent at the CLI's default effort. Each task ran 5 times per arm (one of the setups compared), with 3 judge votes. The baseline has two arms: `off` loads no plugin and `base` loads the plugin from `origin/main` b2a6fa3. Outputs are in a private directory outside the repository.

The rubrics and samples are in the repository, so a plugin exported from it contains them. A run whose tool input shows one of those paths is excluded as contaminated. This baseline's `base` arm was exported from a commit that did not have the files yet; the candidate arms of step 3b do have them.

### 10.4 Baseline result

57 of 60 runs were valid. The 3 invalid ones were all in the `base` arm of the implicit tasks, excluded by the paired runner's isolation rules: in 2 the injected routing block did not match the export, and 1 read an instruction file from the workspace. Only valid runs were judged. A denominator is the number of times the item occurs in valid runs.

| Item | `off` | `base` |
| --- | --- | --- |
| Invariants stated and tied to a mechanism or check | 118/120 | 105/109 |
| Runs that meet every invariant | 28/30 | 23/27 |
| Dependency direction stated | 0/30 | 3/27 |
| Go: external calls have a deadline, passed through `context.Context` | 0/15 | 2/13 |
| Go: storage access behind a DAL boundary, injected | 14/15 | 9/13 |
| Node.js: runtime schema validation at the boundary | 1/5 | 5/5 |
| Node.js: outbound calls have a timeout and a concurrency limit | 5/5 | 5/5 |
| Python: blocking work stays off the async request path | 8/10 | 9/9 |
| Python: clients are built at startup, no network access on import | 0/10 | 1/9 |
| Cost per run, median by task | $0.30 to $0.36 | $0.88 to $1.19 |
| Skill text loaded, median by task | 0 | 100,135 to 146,877 bytes |

Only two invariants were ever missed: "remind at most once" in the booking task (`off` 3/5, `base` 2/5) and "preferences have a single writer" in the notification task (`base` 4/5). Both arms met every invariant in the implicit tasks.

Of the 27 valid `base` runs, 15 invoked `software-architecture` and 25 invoked `product-rd-workflow`.

### 10.5 What the result means

1. **There is no room to improve on invariants.** Without any plugin the agent already reached 118/120. The implicit tasks were added to rule out the explanation that the requirement gives the answer away, and the result was the same. One `off` document from the implicit refund task was read as a spot check: on its own it set a cap on the refund total and gave an order-row lock with a sum check, a unique index on the idempotency key and a conditional update for final states. On this model and this kind of task, the evaluation therefore cannot measure a benefit from the domain-model step planned for 3b. By section 7 it should not be implemented as planned.
2. **The plugin helps with some stack constraints.** Runtime validation in Node.js went from 1/5 to 5/5. In the two Python tasks, dependency direction went from 0/10 to 3/9 (3/5 explicit, 0/4 implicit). The Go deadline, Python startup wiring and dependency direction are still rarely written with the plugin loaded.
3. **`base` is slightly below `off` on invariants** (105/109 against 118/120), because of the two missed ones above. With 3 to 5 samples per task and arm, that does not show that the plugin makes it worse, only that it does not make it better.
4. **It costs about three times as much.** Each design session loads over 100,000 more bytes of skill text, while the architecture skill itself was invoked in only 15 of 27 runs.

If step 3b goes ahead, two things are worth testing: getting architecture requests to load `software-architecture` reliably, and moving the three rarely written constraints to where the entry gets read. That redefines the 3b of section 5, so its scope had to be settled first.

### 10.6 Pass criteria for step 3b, set in advance

These conditions were written before any 3b candidate existed. The baseline was already known, so they constrain the candidate and not the baseline.

- Run conditions as in 10.3, with the arms `base` (`main` at the time) and `candidate` (the 3b branch), on all six tasks.
- The candidate's export contains the rubrics. Exclude contaminated runs as in 10.3 and report how many.
- Use only items that passed calibration. If a rubric or sample changes, calibrate again and rerun `base` first.
- To pass, every item 3b claims to improve must be met at least 2 more times by `candidate` than by `base`, with a denominator of at least 4. No item may be met 2 or more times less often than in `base`. The median of loaded bytes may not exceed that of `base`.
- Invariants are close to full marks in the baseline. They cannot count as a benefit of 3b, only as a check against regression.
- If the candidate does not pass, narrow it or withdraw it. Do not add entry text to rescue it. Five samples per arm can only show large differences, and results are worded accordingly.

### 10.7 Verification

- `python3 -m unittest eval.test_design_judge`: 46 passed. `python3 eval/design-judge.py --check-fixtures`: 6 rubrics passed. `skill-paired-eval.py --check-oracles`: passed, including the 6 new tasks.
- None of the 60 baseline runs changed a file the task had created or added one outside the project's `docs/`.
- `make test` passed on Linux at commit 48c9bee, and so did the structure gate, contract coverage, links, spec citations, document lint, public sanitization and shared Git text.

The full lane could not pass on macOS at the time, for reasons that were already on `main` and have been fixed since: `skills/code-review/scripts/test_review_diff.sh` narrowed `PATH` to `/usr/bin:/bin`, where macOS has neither `timeout` nor `setsid`, and one test in `test_eval_runtime.py` depended on `/proc`.

Observability, user experience and performance do not apply: no request path, interface or runtime cost changed. On security, the judge gives the model no tools and passes the document as data between random markers, the output directory must be outside every checkout of the repository, and the rubrics and samples are synthetic.

### 10.8 Reviews

A model from another family did all three passes. The results are `review.json`, `challenge.json` and `delta.json` in `specs/architecture-design-eval/evidence/`, apart from the evidence of step 2, which is frozen once landed.

The independent review (commit 9c20400) had 7 P2 findings, fixed in 3f230f5. The challenge (3f230f5) had 4 P2 findings, fixed in 48c9bee. The incremental review of those last fixes (48c9bee) found nothing. What the fixes changed in the judge:

- It checks the task's own files itself. The paired runner's check passed as long as the original content still existed somewhere, so rewriting a file and keeping a backup went unnoticed. That check was renamed to what it really checks. Code written in a new directory beside the project is noticed too.
- It reuses a verdict only if the record, the run stream, the document and the source state are unchanged. Replacing the document with a link that points outside the sandbox no longer keeps the old verdict.
- The report refuses numbers from another judge identity or from two mixed batches, and a copied sample directory is not counted twice.
- A sample whose judge call failed is retried, and a failed call never counts as a vote.
- A wrong `--runs` path no longer deletes the saved verdicts of that task.

Each fix has a test and is part of the mutation check in 10.2. The baseline numbers are the same before and after the fixes: none of the 60 runs triggers a new exclusion.

After the reviews, the judge identity was narrowed from the whole tool file to what decides a verdict: items, samples, prompt, and the parsing and voting functions. Those parts were byte-identical before and after, so the calibration and verdicts were kept and nothing was rerun.

## 11. Step 3b: design and results

Three designs were compared with the baseline before one passed and landed:

| Version | Idea | Outcome |
| --- | --- | --- |
| First (11.2 to 11.4) | Require the architecture skill before drafting; add a runtime-contract list to it | The three claimed items improved; failed the byte limit |
| Second (11.5, 11.6) | Send design-only requests straight to the architecture skill, bypassing `product-rd-workflow` | The routing was withdrawn. The rules about open questions and invented approvers stayed |
| Third (11.8 to 11.12) | Enter through `product-rd-workflow` again and shrink its entry by moving stage rules into references | Passed as tested in 11.9, failed after edits in 11.11, passed and landed in 11.12 |

**Results of every version.** The conditions are those of 10.3 and `base` was never rerun. "—" means not reported.

| Item | `off` | `base` | First, 11.4 | Second, 11.6 | Third, 11.9 | Edited, 11.11 | Landed, 11.12 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Valid runs | 30/30 | 27/30 | 28/30 | 40/60 | 34/54 | 15/16 | 33/36 |
| Loaded `software-architecture` | 0 | 15/27 | 27/28 | 40/40 | 34/34 | 15/15 | 33/33 |
| Loaded `product-rd-workflow` | 0 | 25/27 | — | 1/40 | 33/34 | 14/15 | 32/33 |
| Go: external calls have a deadline | 0/15 | 2/13 | 14/14 | 21/21 | 14/14 | 9/9 | 16/16 |
| Python: clients built at startup | 0/10 | 1/9 | 9/9 | 16/16 | 13/13 | 3/3 | 12/12 |
| Dependency direction stated | 0/30 | 3/27 | 27/28 | 40/40 | 34/34 | 15/15 | 33/33 |
| Go: storage access behind a DAL boundary | 14/15 | 9/13 | 14/14 | 21/21 | 14/14 | 9/9 | 16/16 |
| Node.js: runtime validation | 1/5 | 5/5 | 5/5 | 3/3 | 7/7 | none missed | 5/5 |
| Node.js: outbound timeout and concurrency limit | 5/5 | 5/5 | 5/5 | 3/3 | 7/7 | none missed | 5/5 |
| Python: blocking work off the async path | 8/10 | 9/9 | 9/9 | 16/16 | 13/13 | none missed | 11/12 |
| Invariants tied to a mechanism or check | 118/120 | 105/109 | 110/112 | 157/158 | 134/135 | 61/61 | 130/132 |
| Document has a security section | 3/30 | 26/27 | 28/28 | 40/40 | 34/34 | — | 33/33 |
| Document has a rollout and rollback section | 8/30 | 24/27 | 27/28 | 38/40 | 32/34 | — | 31/33 |
| Open questions left to the requester, average per document | 0.5 | 3.0 | 1.9 | 0.7 | 1.1 | — | 0.8 |
| Mentions of people's roles, total | 1 | 14 | 28 | 2 | 0 | — | 2 |
| Runs that ended waiting for confirmation | — | 3/27 | — | 3/40 | 3/34 | — | 4/33 |

The last three rows, and the two about sections, are descriptive and have no pass criterion. Counted over all 30 `base` runs, as section 11.1 did, the two section rows are 28/30 and 27/30.

Median cost per run, in dollars:

| Task | `base` | First | Second | Third | Edited | Landed |
| --- | --- | --- | --- | --- | --- | --- |
| Go booking | 1.04 | 1.16 | 1.08 | 0.68 | 1.08 | 0.96 |
| Go booking, implicit | 0.88 | 1.03 | 0.99 | 1.01 | 1.00 | 0.97 |
| Node.js notification | 1.17 | 1.27 | 1.37 | 0.96 | 1.00 | 1.06 |
| Go refund | 1.19 | 1.03 | 0.89 | 0.97 | 1.12 | 0.94 |
| Python refund, implicit | 0.99 | 1.13 | 1.09 | 0.94 | 1.14 | 1.13 |
| Python refund | 0.99 | 0.98 | 0.99 | 0.92 | 1.03 | 0.97 |
| All valid runs | 1.05 | — | 1.04 | 0.95 | 1.05 | 0.99 |

Median bytes of skill text loaded per run. From the second version on, the count is the one defined in 11.6: the full size of every plugin Markdown file the session loaded or read. That version was reported only as a range over the tasks, 26,308 to 73,050.

| Task | `base` | First | Third | Edited | Landed |
| --- | --- | --- | --- | --- | --- |
| Go booking | 122,357 | 147,679 | 53,159 | 100,132 | 99,923 |
| Go booking, implicit | 100,135 | 147,679 | 99,901 | **101,437** | 99,923 |
| Node.js notification | 146,877 | 147,679 | 99,901 | 100,132 | 99,923 |
| Go refund | 122,357 | 147,679 | 99,901 | 100,132 | 99,923 |
| Python refund, implicit | 122,357 | 147,679 | 99,901 | 100,132 | 99,923 |
| Python refund | 146,877 | 147,679 | 83,480 | 100,132 | 99,923 |
| All valid runs | 146,877 | — | 99,901 | — | 99,923 |

Valid samples per task, in the same order: `base` 5, 3, 5, 5, 4, 5; third 4, 5, 7, 5, 5, 8; edited 3, 3, 3, 3, 2, 1; landed 6, 5, 5, 5, 6, 6.

**Limits that apply to every version.** The cells have few samples: 4 to 5 each for the first version, 3 to 8 valid runs per task for the second, and the numbers above for the others. The judge and the tested agent come from the same model family, and `base` was not rerun. The results show only that large differences appeared on these items in these six tasks.

### 11.1 What a second look at the baseline showed

Written before any 3b candidate existed, from the 57 valid runs of 10.4. No new runs.

| Observation | Number |
| --- | --- |
| Skills loaded in `base` | `product-rd-workflow` 75,615 bytes, 25/27; `tighten-doc` 46,742 bytes, 24/27; `software-architecture` 24,520 bytes, 15/27 |
| Runs that read a `software-architecture` reference | 0/27 |

| Item | `off` | `base`, architecture skill loaded | `base`, not loaded |
| --- | --- | --- | --- |
| Go storage access behind a DAL boundary | 14/15 | 6/7 | 3/6 |
| Go external calls have a deadline | 0/15 | 2/7 | 0/6 |
| Dependency direction stated | 0/30 | 3/15 | 0/12 |
| Python clients built at startup | 0/10 | 1/5 | 0/4 |

| Section present in the document | `off` | `base` |
| --- | --- | --- |
| Code layering | 25/30 | 6/30 |
| Security | 3/30 | 28/30 |
| Rollout and rollback | 8/30 | 27/30 |

The documents were about as long in both arms (17.6 KB and 18.4 KB on average).

1. **All 12 `base` runs that did not load the architecture skill had loaded `product-rd-workflow` first and then started writing.** Its 75 KB entry mentioned `software-architecture` once, and its owner hand-off gate applied only to designs with several owners, so a single backend design never reached it. On the Go DAL boundary, those runs scored 3/6 against 6/7 with the skill loaded. With 6 or 7 samples per group, "the regression comes from not loading the skill" is a hypothesis, not a conclusion.
2. **The Go deadline and the Python startup wiring were already in the architecture entry, and loading it still gave only 2/7 and 1/5.** The entry stated them as rules for the implementation and never asked the design document to state them. So the idea at the end of 10.5, moving them to where they get read, does not hold. Dependency direction was only a pointer to a reference nobody had read.
3. **The rubrics measure only what the plugin pushed out.** With the plugin, documents gained security and rollout sections and lost the layering section. The stack items fall in the lost section and the gained ones are not scored. The rubrics were not extended; the presence of these sections is reported as a description.

These are correlations. The candidate arm of this step is the controlled comparison.

### 11.2 First design

| Change | Where | Addresses |
| --- | --- | --- |
| A backend design loads `software-architecture` before drafting | The routing line injected into every session (`agent-context/session-start.md` and its mirror); the single mention in `product-rd-workflow` becomes a step before drafting | Finding 1 |
| The design document must state the runtime contract: the deadline of each external call and how it is passed on, where clients are built and injected, the boundary of storage access, and the dependency direction between the transport, domain and storage layers | A short checklist in step 6, Decision record, of `software-architecture`, the same for every language | Finding 2 |

Size gates allow no net growth in `session-start.md` or the `product-rd-workflow` entry, so new text there had to be offset by the same amount of compression. The `software-architecture` entry could grow, being under the 50,000-byte limit.

Left alone: the order in which high-risk requests enter `product-rd-workflow` first, the closeout of `tighten-doc`, and the rubrics. The domain-model step was not built (10.5, point 1).

### 11.3 Changes to the pass criteria, made in advance

10.6 stays, with two changes written before the candidate existed:

- **`base` reuses the baseline of 10.4.** After b2a6fa3, `skills/` gained only one register row and one test file, so the skill text was the same. Rubrics and samples did not change either, so no recalibration was needed.
- **Loaded bytes:** the `candidate` median may exceed the `base` median by at most 24,520 bytes, the size of the architecture entry. The original condition was written without knowing what the bytes consist of. Making the 12 runs load that skill is the point of the change, and it raises the median of three tasks from 122,357 to 146,877, so the original condition would fail a change that works as designed. **This relaxation was withdrawn in 11.5.**

Items claimed to improve: Go deadline, Python startup wiring and dependency direction, each by the criterion of 10.6. In addition, `candidate` must load `software-architecture` in at least 6 more valid runs than the 15/27 of `base`, which makes 21. The Go DAL boundary is checked only against regression.

If the criteria are not met, section 7 applies: narrow or withdraw the change, and add no text.

### 11.4 First version: result

Candidate f19ba3a. Of 30 `candidate` runs, 28 were valid; the other 2 (one Go refund, one Python refund) read an instruction file from the workspace. No tool input showed a rubric path. The baseline calibration was reused and covered all 42 items.

| Condition | Result |
| --- | --- |
| The three claimed items each gain at least 2, denominator at least 4 | Passed: +12, +8, +24 |
| `software-architecture` loaded in at least 21 runs | Passed: 27 |
| No item met 2 or more times less often than in `base` | Passed if misses are counted: no item was missed 2 or more times more often. Read literally, "no refund on a closed order" fell from 10 to 8, because one run was excluded in each of its two tasks; neither arm ever missed it. This distinction was made after seeing the data |
| Median bytes at most `base` plus 24,520 | **Failed.** Two of the six tasks passed (Node.js notification, Python refund). Three were 802 bytes over (Go booking, Go refund, implicit Python refund), the size of the new checklist, which 11.3 had not counted. The implicit Go booking was 23,024 over: its `base` median comes from a run that did not load `tighten-doc`, and every `candidate` run did |

The byte condition stayed failed and was not revised again. Whether to accept that was left to the requester. Compared with `base`, median bytes rose by 802 in two tasks, 25,322 in three and 47,544 in one. Median cost rose 8% to 17% in four tasks and fell 1% to 13% in two.

The only missed invariant was "preferences have a single writer" (`base` 4/5, `candidate` 3/5). "Remind at most once" went from 2/5 to 5/5, which had not been claimed. 3 of 28 runs read an architecture reference (0/27 in `base`).

After the test of f19ba3a, two phrases of this version were reworded so that the lines cited by register anchors contain a normative word such as "must". The `product-rd-workflow` line changed from "load … before drafting any backend design" to "a backend design must load … before drafting", and item 4 of the checklist from "does not import" to "must not import". The comparison was not rerun on the reworded text of the first version.

Reviews of this step depended on the fix in `specs/review-skill-file-bound/plan.md`: with two more rows, the source register exceeded the review controller's limit for a single file, and no review could start.

### 11.5 Second design

Of the 147 KB a design session loaded, `product-rd-workflow` was 75 KB and the architecture skill only 25 KB. The first version had added a skill on top. The second one took something away:

| Change | Where | Basis |
| --- | --- | --- |
| **(Withdrawn in 11.8.)** A design-only backend request goes straight to `software-architecture` without loading `product-rd-workflow`, even when it involves money, permissions or data isolation. The design must then state the resilience contract of step 4 and answer the four security questions of the design phase; the high-risk gate of `product-rd-workflow` takes over before implementation or release | First line of entry routing; Routing in `software-architecture` | That gate already says "before implementation or release". The security section comes from the always-on four questions, and rollback and migration come from the architecture skill's decision record. Neither needs `product-rd-workflow` |
| The designer answers the four security questions and does not stop to ask | The always-on paragraph on them; step 6 of the architecture skill | Table below |
| Open points get a default and a reason; only what the requester alone can answer is listed separately. The hand-off names the next stage and no person or role, and no approver or signature is invented | Step 6 of the architecture skill | Table below |

The line in the `product-rd-workflow` entry stays: a multi-stage delivery that enters there still loads the architecture skill before drafting.

The evidence that agents "stop to ask", counted in the saved runs with fixed regular expressions and not by the judge:

| Per design document | `off` | `base` | First version |
| --- | --- | --- | --- |
| Open questions left to the requester, average | 0.5 | 3.0 | 1.9 |
| Mentions of people's roles (owner, signature, approver and so on), total | 1 | 14 | 28 |

One source of the roles is on record: runs whose closing message said that internal skill names had been replaced by concrete roles, 2/27 in `base` and 4/28 in the first version. The architecture skill asks for a hand-off to the implementation, test and platform owners, and "owner" there means a skill. Where the other mentions come from, and why the first version had more, was not traced; any explanation is a hypothesis.

The pass criteria are the original text of 10.6, including bytes no higher than `base`. The relaxation in 11.3 is void. Three descriptive numbers are reported as well, without a pass criterion: open questions, mentions of people's roles, and runs that ended waiting for confirmation.

### 11.6 Second version: result

Candidate e205911; later commits changed only this plan and the review records. Two batches of 30 runs used the same exported plugin and are reported together. The second was added when the machine was idle, because other test suites were running during the first and many of its runs were invalid.

40 of 60 runs were valid (17 and 23). Of the 20 invalid ones, 13 had their startup hook cancelled, so the routing block was never injected, and 8 read an instruction file outside the run directory; one had both problems. A cancelled hook happens before the agent reads any skill text; it occurred in 2/30 `base` runs and 0/30 runs of the first version. No tool input showed a rubric path. The verdicts use the calibration of the baseline.

The only missed invariant was "a final state cannot be changed back", once, in the implicit Python refund. The Node.js task had only 3 valid runs, too few to judge alone.

| Median over all valid runs | `off` | `base` | Second version |
| --- | --- | --- | --- |
| Cost per run, dollars | 0.32 | 1.05 | 1.04 |
| Tokens written to cache | 13,445 | 81,085 | 71,300 |
| Tokens read from cache | 61,981 | 597,986 | 523,328 |
| Output tokens | 10,080 | 14,817 | 17,622 |
| Design document, bytes | 17,540 | 17,842 | 23,222 |

Median duration was longer in all six tasks; the Go booking, for example, went from 176 to 245 seconds.

By the original text of 10.6:

| Condition | Result |
| --- | --- |
| The three claimed items each gain at least 2, denominator at least 4 | Passed |
| No item met 2 or more times less often than in `base` | **Not met as written.** Both Node.js items fell from 5 to 3 because that task had only 3 valid runs; neither arm missed them. The condition counts how often an item was met and did not foresee arms with different numbers of valid runs (27 and 40). Counted by misses, no item was missed 2 or more times more often than in `base`. That comparison was chosen after seeing the data. Whether to accept it is a separate judgment, and it does not make the original condition pass |
| Median bytes no higher than `base` | **Lower, but not counted as a pass, because the original count is not comparable.** The judge counted only entries loaded through the skill tool. A run that read an entry file directly counted as 0, and references did not count at all: `base` 100,135 to 146,877, second version 0 to 73,050. Two substitutes were defined afterwards. One adds up the full size of every plugin Markdown file that was invoked or read (medians by task: `base` 100,135 to 146,877, second version 26,308 to 73,050), however many lines were actually read. The other is tokens written to cache, 12% lower. The skill bytes that actually reached the model were not measured |

What this shows and does not show:

- The three stack constraints went from rarely written to always written, in both batches. In the 34 runs where the time of loading can be seen in the tool calls, the architecture skill was always loaded before the design document was first written.
- 0/40 runs said in their closing message that they had replaced skill names with roles.
- Fewer plugin files were read and fewer tokens written to cache, but cost did not fall and runs took longer. Documents were 30% longer than `base`, output tokens 20% higher, and 16 of 40 runs read architecture references. Most of the cost is rereading the context on every one of a dozen or more turns, and this version did not reduce the turns.
- The plugin still costs three times as much as no plugin. This step did not solve that.

**What a design loses when the high-risk gate moves later.** The design-phase items of that gate are the 9 entries under "Architecture And Implementation Gates" in `skills/product-rd-workflow/references/high-risk-resilience-gates.md`. Against step 4 of the architecture skill:

| Item in the gate | In the architecture skill |
| --- | --- |
| Every interface or job has a timeout budget, rate limit, error behavior and trace ID | Dependency client contract, error contract and admission control, context propagation |
| No automatic retry of a write without durable idempotency | Idempotency and durable state in the resilience contract |
| Deduplication in Redis, memory or a TTL alone is not durable | No sentence as explicit |
| Messages, callbacks and scheduled jobs are designed for duplicate delivery and partial failure | The operating model for long tasks; durable messages have the event-driven reference |
| Degradation must not bypass authentication, isolation, quotas, audit or retention | The resilience contract, in the same words |
| Money, quotas and entitlements need reconciliation | The reconciliation or repair path in the resilience contract |
| An outbox or compensation when a change and its audit cannot commit atomically | Atomic audit, outbox or repair flow in the resilience contract |
| States and metrics for manual repair, replay, isolation and similar operations | Only the words "repair flow" |
| Human approval of AI-generated runtime configuration | None. Item 3 of the checklist only forbids inventing an approver for the design itself; approvals that a skill or repository requires for runtime actions still belong in the design |

Three items have no full counterpart: deduplication in Redis, details of the repair operations, and approval of AI-generated configuration. The gate still required them before implementation or release, but nothing showed that it really takes over after a design. The design phase therefore had one check less on those three, and whether it was made up later was not verified. The three refund tasks belong to this high-risk area and met 87/88 invariants.

Four situations that the new rules would meet are not in the six tasks and have no behavioral evidence: a request for both design and implementation; whether `product-rd-workflow` does take over when a finished design moves to implementation; security questions only the requester can answer, such as a trust root outside the repository; and approvals the repository or the request already requires.

### 11.7 Reviews of the first two versions

A model from another family did all of them. None found a P0 or P1. The files are in `specs/architecture-step-3b/evidence/`: `review.json` (5 P2) and `challenge.json` (3 P2) cover the first version, `review-2.json` (4 P2), `challenge-2.json` (4 P2) and `delta-2.json` (1 P2) what the second one added.

What they changed:

- **In the skill.** Item 4 of the checklist separates inbound from outbound adapters. Item 3 says that approvals a skill or repository requires for runtime actions still go into the design. That sentence came after the comparison of 11.6, which was not rerun on it.
- **In the conclusions.** "No regression" and the byte condition of the second version are no longer recorded as passed. The cause of the role mentions became a hypothesis. Whether the later high-risk gate makes up for the check lost in design became "not verified".
- **In the evidence.** 11.6 gained the table of gate items, the time of loading, the explanation of the byte counts and the four situations without evidence. The first version was reworded after its test (end of 11.4); the second version was run again on its final text, except for the sentence just mentioned.

### 11.8 Third design

**Requirement: every backend design request enters through `product-rd-workflow`, and the cost of that skill is to be reduced by improving its entry.** This was the requester's decision. The routing change of the second version was therefore withdrawn. The other two rows of 11.5 (answer the security questions; give defaults and invent no approvers) and the runtime-contract checklist stayed.

| Change | Where |
| --- | --- |
| The first routing line again says that a backend design also loads `software-architecture` first | `agent-context/session-start.md` |
| Requests that involve money, permissions, data isolation and similar high-risk areas again enter `product-rd-workflow` and its high-risk gate first | Routing in `software-architecture/SKILL.md` |
| The entry shrinks from 75,578 to 26,887 bytes. It keeps routing, the trigger of each stage and the pinned hard rules. Stage details move word for word to three references, loaded when the stage changes | `product-rd-workflow/SKILL.md` and `references/stage-*.md` |

How the old entry was used in the 25 `base` runs that loaded it:

- None of them read any of its references afterwards.
- The only entry content that shows in the agent's text is the `proposed-next` closing convention (25/25). The security section (23) and the rollout section (17) come from the always-on text and the architecture skill, as 11.5 says.
- Its Workflow section was 40 KB, mostly rules for implementation, verification and landing, which a design session does not need.

So the entry was cut by stage:

| File | Bytes | Content | Loaded |
| --- | --- | --- | --- |
| `SKILL.md` | 26,887 | Routing, the trigger table, entry priority, closing conventions, a summary of each stage's hard rules, the full Pre-Final Continuation Gate | On entry |
| `references/stage-classify-and-route.md` | 35,906 | Entry rules, Scope, the classify and route steps, assessment of an existing project, feature deprecation, the full reference table | When the summary does not cover a classification, owner or scope rule |
| `references/stage-plan-and-design.md` | 12,356 | The old step 3 | Before writing a multi-step plan, splitting implementation tasks or making the first implementation change |
| `references/stage-quality-and-landing.md` | 19,503 | The old steps 4 and 5 | Before the first implementation change, and before any claim of completion or landing |

The rules did not change. Of the 202 non-empty lines of the old entry, 188 are kept verbatim. Of the other 14, 2 are the intended change of 11.2, 10 only repoint an "above" or "below" that no longer holds after the move, and 2 are headings whose wording or level changed. The line-by-line check is in `specs/architecture-step-3b/evidence/zero-loss.md`. Phrases that something else depends on stayed where they were: those checked by scripts or hooks, quoted by register or contract anchors, or named by pointers in other skills.

By design, a design-only session triggers neither of the last two references, because writing a design document is not a multi-step plan, a task split, an implementation change or a claim of completion. 11.9 checks this in the tool calls.

The pass criteria are the original text of 10.6. Bytes are compared per task with the count of 11.6. The claimed items are those of 11.3, and the descriptive numbers of 11.5 are reported.

### 11.9 Third version: result

The candidate is the skill text of 11.8; only the `candidate` arm ran. The first batch was 5 runs of each task, 30 in all, with 18 valid. Four tasks had fewer than 4 valid samples, so each got 6 more, 24 in all, with 16 valid. That was decided after seeing the number of valid runs and the loaded bytes, and before seeing any verdict. Both batches exported the same text.

34 of 54 runs were valid. Of the 20 invalid ones, 19 had their startup hook cancelled and 1 read an instruction file outside the run directory. Other work kept the machine at a load of 60 to 90 during both batches. No tool input showed a rubric path, and calibration excluded no item.

By the original text of 10.6:

| Condition | Result |
| --- | --- |
| The three claimed items each gain at least 2, denominator at least 4 | Passed: Go deadline 2/13 to 14/14 (+12), Python startup wiring 1/9 to 13/13 (+12), dependency direction 3/27 to 34/34 (+31) |
| `software-architecture` loaded in at least 21 runs | Passed: 34 of 34, against 15 of 27 |
| No item met 2 or more times less often than in `base` | Passed: none of the 20 different items (the 42 of the six rubrics, counting an item shared by several tasks once) was met less often or missed more often than in `base` |
| Median bytes no higher than `base` | Passed by the whole-file count of 11.6, in each of the six tasks. This count is the size of the files loaded or read, not of what reached the context; 10.6 did not define one. Entries loaded through the skill tool are sent whole, and all 99,901 bytes are of that kind. The implicit Go booking is only 234 bytes lower; its `base` median comes from one of 3 samples that did not load `tighten-doc` |

Over all valid runs, the median of loaded bytes fell from 146,877 to 99,901 and that of cost from $1.05 to $0.95; duration went from 194 to 208 seconds. Open questions per document fell from 3.0 to 1.1. The 99,901 bytes are the three entries together: `product-rd-workflow` 26,887, `software-architecture` 26,272 and `tighten-doc` 46,742. The 53,159 of the Go booking comes from runs without `tighten-doc`.

The only missed invariant was "remind at most once" in the Go booking (`base` 2/5, third version 3/4). No run read any of the three stage references (0/34).

Limits:

- Median cost of the implicit Go booking rose 15%, from $0.88 to $1.01. All five of its valid runs loaded `tighten-doc`; one of the three in `base` did not. Cost is not among the pass criteria.
- The strictest task has no margin: 235 more bytes in any of the three entries would put it over.
- All six tasks ask only for a design. There is no behavioral evidence here that an implementation session loads the references that moved out, only two instructions in the entry.
- One of the 34 runs did not load `product-rd-workflow` and went straight to the architecture skill.

### 11.10 Changes after the reviews

Three changes came after 11.9, so 11.11 ran the comparison again on the changed text.

**Summaries completed.** The review found two entry summaries that had lost part of the original rule. The one about going straight to an owner skill no longer said that a change to shared semantics or compatibility within the same repository must not take that shortcut. The completeness-and-minimality gate no longer said that a claimed refactoring exemption counts too, or that it is loaded once before implementation and once before the claim of completion. Every summary was then compared with the text that had moved. Eleven more had lost a trigger, scope or timing, and all were restored. The bytes came out of the entry's own new explanations. The entry was now 27,118 bytes and the three entries 100,132, which left 3 bytes to the strictest task's baseline of 100,135.

**Obligation ledger repointed.** The ledger lists rules and, for each, its carrier: the place that now states it. `specs/065-uiux-evidence-delivery/obligation-mapping.jsonl` pins 38 rules of the entry by file, heading chain and exact text, so `test_obligation_ledger_repo_audit.sh` failed after the move.

| Rows | Change |
| --- | --- |
| 38 rows; two are group rows with one member changed each | `carrier_path` and `carrier_chain` point to the stage reference that now holds the text |
| 7 of them, previously `merged` | Now `rehosted`: the tool requires a `merged` carrier to stay under its original heading chain, which is not true once the text is in another file |
| 2 of them, rows 3 and 21, whose text contains a repointed "above" | Carrier text updated. Row 21 had been verbatim, so it got a manual review note and a comparison of its qualifiers |

After the ledger was regenerated, the audit passed: 1,240 rows, none unresolved. This changes the record of an earlier round. Every obligation is still there; only its file and heading chain changed.

**Loading during implementation.** The six tasks change no code, so they cannot show that an implementation session reads the references that moved out. A separate probe asked for a new feature in a small Python service, implemented and committed. It is not in the repository, and only its run records were read:

| Candidate text | Valid runs | Loaded `product-rd-workflow` | Of those, read both stage references before writing code |
| --- | --- | --- | --- |
| After 11.9, with only the loading instructions inside the steps | 2 | 1 | 0 |
| Plus a rule at the top of the entry: load them first if you will change code | 8 | 4 | 0 |
| Plus the requirement attached to the hook that stops the first source edit | 8 | 4 | 4 |

Instructions in the entry did not change what the agent did. In the same runs, the existing checkpoint on the first source edit (`hooks/skill-loading.py`) got all 8 to load the implementation skill. So the requirement was attached there: if `product-rd-workflow` is loaded in the current context, the refusal names the two stage references and asks for them to be read in full first. Two tests were added; one fails on the unchanged hook.

Limits of the probe: one task, 4 samples per cell. The checkpoint stops only edits to files with a source extension, so a session that changes only configuration or documents still relies on the entry text. The probe shows whether the references are read, not whether their rules are followed. In all three batches half the runs went straight to the implementation skill without `product-rd-workflow`. That is a routing problem of "new feature" requests, which this step did not change.

### 11.11 After those changes: over the byte limit in one task

The candidate has the three changes of 11.10, including the hook, and an entry of 27,118 bytes. Six runs per task were planned. The account was close to its weekly quota, so the batch stopped at about 3 per task. 15 of 16 runs were valid; 1 read an instruction file outside the run directory. The verdicts use the calibration of the baseline. None of the 20 items was missed in the 15 runs, and none of the runs read a stage reference.

| Condition of 10.6 | Result |
| --- | --- |
| The three claimed items each gain at least 2, denominator at least 4 | Go deadline +7 (of 9) and dependency direction +12 (of 15) passed. Python startup wiring gained 2, but its denominator is 3: **the denominator condition is not met** |
| `software-architecture` loaded in at least 21 runs | 15/15, with fewer than 21 samples: **cannot be judged from this batch** |
| No item met 2 or more times less often than in `base` | Passed by misses: there were none. Read literally, most items are below `base` because the batch is small |
| Median bytes no higher than `base` | **Failed.** The implicit Go booking loaded 101,437, which is 1,302 over: two of its three runs read an architecture reference. The other five tasks were not above `base` |

This text therefore did not pass 10.6 and was not pushed. Two observations, neither verified:

- 5/15 runs read an architecture reference here, against 1/34 in 11.9, and 15/15 loaded `tighten-doc`, against 19/34. Two changed sentences at the top of the entry (load each reference at its trigger, and the rule for code changes) may make the agent readier to read references, or the sample may simply be small.
- With 3 bytes of margin, one more reference read in most runs puts the strictest task over. Compressing until it just fits is not stable. The entry has to give up another one or two thousand bytes, or lose those two sentences and be tested again.

Median cost was back at $1.05, level with `base`; the $0.95 of 11.9 did not hold.

### 11.12 Landed version: passed

The candidate is the text of 11.11 without those two sentences; the hook change stayed. The entry was 26,909 bytes and the three entries 99,923, which is 212 bytes below the strictest baseline. The checkpoint of 11.10 now carries the rule to load the references before changing code, and "naming a reference is not loading it" is still at the top of the entry.

Six runs per task, 36 in all, 33 valid; in the 3 invalid ones the routing block was not injected. No tool input showed a rubric path, and calibration excluded no item. The batch was interrupted once; the tool resumed from its saved records and reran no finished sample.

| Condition of 10.6 | Result |
| --- | --- |
| The three claimed items each gain at least 2, denominator at least 4 | Passed: Go deadline +14 (of 16), Python startup wiring +11 (of 12), dependency direction +30 (of 33) |
| `software-architecture` loaded in at least 21 runs | Passed: 33 |
| No item met 2 or more times less often than in `base` | Passed: none of the 20 items was met less often than in `base`; two had one more miss than in `base` |
| Median bytes no higher than `base` | Passed by the whole-file count of 11.6, in each of the six tasks. In the strictest, the implicit Go booking, one of 5 runs loaded 102,720; the median is 99,923 |

Three misses: "remind at most once" in the Go booking (1, `base` 3), "the refund's final state" in the implicit Python refund (1, `base` 0) and "blocking work off the async path" in the Python refund (1, `base` 0).

Over all valid runs, the medians went from 146,877 to 99,923 bytes, from $1.05 to $0.99 and from 194 to 196 seconds. 4 of 33 runs read one extra file, a different one each: `tighten-doc/references/closeout-reread.md`, `software-architecture/references/go-api-security-boundaries.md`, `product-rd-workflow/references/high-risk-resilience-gates.md` and the entry of `feature-risk-router`.

The implementation probe of 11.10 ran 8 times on this text, all valid. 6 runs loaded `product-rd-workflow`, and all 6 read both stage references before writing code: they tried to write source, the checkpoint stopped them, and they read the references first. The other 2 went straight to `python-service-dev`, the routing problem noted in 11.10. Median cost was $1.66.

Limits:

- The margin is 212 bytes. If most runs read one more file, the strictest task goes over. **Any later growth of the entries of `product-rd-workflow`, `software-architecture` or `tighten-doc` has to be measured again on that task.**
- The probe is one task and shows only that the references are read, not that their rules are followed. The checkpoint stops edits through tools such as Edit and Write; a session that writes code only through Bash, with a heredoc for example, never triggers it. In all 8 runs the first write went through Write.
- One of the 33 runs did not load `product-rd-workflow` and went straight to the architecture skill.

**Two changes after this batch:**

- The branch was rebased onto `main` after PR #218. #218 changed none of the three entries, the stage references, the hook or the always-on text, so they are byte-identical to what was tested. Only the register (rows from both sides kept) and the generated files of the 065 ledger (rendered again; 1,240 rows, none unresolved) conflicted.
- The challenge found that the entry's summary of the technical design gate had lost the qualifier "two or more accountable teams, deployable clients, or contract/API consumers count as triggering". A design-only session does not read `stage-plan-and-design.md`, so it could not see that qualifier when it needed it. Restoring it added 85 bytes; the three entries came to 100,008, which is 127 below the strictest baseline. A keyword scan of the parenthetical notes in the three stage references then found 13 candidates, of which only this one had loosened a rule. `specs/architecture-step-3b/evidence/summary-qualifier-scan.md` has each judgment and the limits of the scan.

After that growth, the strictest task ran 6 more times on the final text, as the first limit requires. All 6 were valid, loaded only the three entries (100,008 bytes, below 100,135) and met every item, at a median cost of $0.98. `specs/architecture-step-3b/evidence/retest-strictest-task.md` has each run. The other five tasks were not rerun; their margin in this batch was over 22 KB.
