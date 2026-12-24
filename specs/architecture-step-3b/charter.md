# Step 3b: goals and limits, written before the first skill change

The design and results are in section 11 of `specs/architecture-skill-consolidation/plan.md`, called "the plan" below. The first part of this file was written before the first change to a skill, and the part on the third version before the first change to the `product-rd-workflow` entry. An entry is a skill's `SKILL.md`. The byte limit is the condition of plan 10.6 on how much skill text a session loads.

## Charter

| Field | Content |
| --- | --- |
| Purpose | Prevent two observed failures. A design request enters `product-rd-workflow` and the design is written without loading `software-architecture` (12 of the 25 baseline runs that loaded the workflow). With the architecture skill loaded, the document still leaves out call deadlines (stated in 2 of the 7 Go runs that loaded it), client wiring (1 of 5 Python runs) and dependency direction (3 of all 15) |
| Scope | The routing line in `agent-context/session-start.md`, the architecture routing line in the `product-rd-workflow` entry, and step 6 of `software-architecture`. Out: the order in which high-risk requests enter `product-rd-workflow` first, `tighten-doc`, the rubrics, the stack development skills |
| Depth | Targeted check: records, tool calls and design documents of the 57 valid baseline runs, and the relevant lines of the three entries |
| Result classification | failure/correction, based on the baseline counts split by whether the skill was loaded (plan 11.1) |
| Matching analysis | Trigger and routing: the always-on routing block had no architecture line. The `product-rd-workflow` entry mentioned the architecture skill once, and its hand-off gate covered only designs with several owners. Missing control: the architecture entry stated the stack constraints as implementation rules and asked nothing of the design document. The candidate arm tests this explanation, because it changes only these two things: the routing and what the design document must contain |
| Failure mode | A poor fix adds another paragraph to the entry that repeats constraints already there, or optimizes for rubrics that score only part of what the plugin changes in a document (plan 11.1) |
| Lifecycle impact | Design only. The owners of implementation, testing and release do not change |
| Evidence plan | Outputs first: the baseline run directory (verdicts, run records, tool calls, design documents). Then the three entries. The rubrics and samples are read and not changed |
| Completion standard | The pass criteria of plan 10.6 and 11.3; no blocking item in static routing analysis; one independent review and one challenge, a second review that tries to break the fixed change; the full lane (`make test`) passes on Linux |

## Target map

| Owner | Relation | Status | File or reason |
| --- | --- | --- | --- |
| Always-on routing | Upstream | updated | First line of entry routing in `agent-context/session-start.md` |
| `product-rd-workflow` | Upstream, coordinates | updated | The "Architecture routing" line of the entry; the repeated mention in the next line removed |
| `software-architecture` | Target | updated | Step 6 gets the runtime-contract checklist for design documents |
| `go-microservice-dev`, `python-service-dev`, `nodejs-service-dev` | Downstream | unchanged | The checklist governs only what a design document states. The implementation rules are already in their entries and in the stack defaults |
| `testing-strategy` | Downstream | unchanged | The choice of test layer does not change |
| `tighten-doc` | Peer | unchanged | Its closeout, the last pass over a finished document, is out of scope |
| `skill-extraction-workflow` | Process | unchanged | This step showed no gap in the extraction process itself |
| Installed external skill packages | — | not-applicable | None of them owns routing for backend architecture design |

The five items of the checklist are the same for Go, Python and Node.js/TypeScript. Only item 1 uses Go's way of passing a deadline as its example.

## Second version: what was added to the scope

The first version missed the byte limit, and the evaluation records showed that design documents written with the plugin leave more open questions for the requester and name more invented roles, such as approvers the request had not mentioned (plan 11.5). The scope therefore grew by two items. The owners in the target map stay the same.

| Owner | Status | File or reason |
| --- | --- | --- |
| Always-on routing | updated | Design-only backend requests start from `software-architecture`; the designer answers the four security questions of the design phase (what a caller controls, the damage if it is forged, where trust comes from, one negative test) |
| `software-architecture` | updated | Routing: a design-only request does not load `product-rd-workflow` first. Step 6: three items the designer settles without asking (security questions, defaults for open points, a hand-off without invented approvers) |
| `product-rd-workflow` | unchanged since the first version | The text of the high-risk gate did not change; it already said "before implementation or release" |
| `requirement-doc-writer` | unchanged | The full rule for the four security questions is in its reference and does not tell the agent to ask the requester |
| `tighten-doc` | unchanged | The replacement of skill names by roles happens in its closeout, but the cause is a design document that contains skill names, so the fix is at the source |

## Third version: enter through `product-rd-workflow` and shrink its entry

The requester decided that every backend design request enters through `product-rd-workflow`, and that its cost is reduced by improving that skill, not by going around it. This decision is the reason for the third version. The routing change of the second version was withdrawn. The runtime-contract checklist and the three items the designer settles stayed.

| Field | Content |
| --- | --- |
| Purpose | A design request that enters through `product-rd-workflow` reads far fewer entry bytes, still states the three stack constraints as in the first version (plan 11.4), and still does not stop to ask, as in the second (plan 11.6) |
| Scope | Undo what the second version changed in the first routing line of `agent-context/session-start.md` and in the Routing section of `software-architecture`. Restructure `product-rd-workflow/SKILL.md`: the entry keeps routing, the trigger of each stage and the pinned rules, and the stage details move word for word to references loaded at their trigger. Out: `tighten-doc`, the rubrics, the sign-off section of `design-review-gate-mechanics.md` (left for another round) |
| Depth | Targeted check: tool calls and agent text after the load in the 25 valid `base` runs that loaded `product-rd-workflow`; the whole entry, block by block; everything in the repository that depends on exact text of the entry: scripts, anchors (quoted phrases) in the source register and in contracts, and pointers in other skills |
| Result classification | failure/correction: with everything entering through `product-rd-workflow`, the first version loaded about 25 KB more than the baseline and missed the byte limit of 10.6 (plan 11.4) |
| Matching analysis | The entry is 75,578 bytes. Its Workflow section is 40 KB, mostly rules for implementation, verification and landing, which design does not need. Most of them already have their own reference, so the entry only repeats them. None of the 25 runs read a reference after loading the entry, and the only entry content visible in the agent's text is the `proposed-next` closing convention (25/25). Prediction to test: if the entry keeps only what design needs, the bytes read by a design session should be close to its new size |
| Failure mode | A careless reduction deletes rules pinned by a check or a register row, or moves hard rules for implementation to a place nobody opens and the entry no longer names. It could also move the design gate itself to meet the byte limit |
| Lifecycle impact | Every stage that goes through `product-rd-workflow`: the entry is shorter and the details load when the stage changes. The rules stay the same and are checked against the zero-loss table (`evidence/zero-loss.md`) |
| Evidence plan | Outputs first (the counts above). Then the whole entry and the existing references, confirming item by item that the moved text exists word for word in a reference. Find pinned text with `git grep -F` by path |
| Completion standard | Nothing missing in the zero-loss table; `check-ccl-skills.sh` and the suites that pin the entry pass; the candidate is judged by the original pass criteria of plan 10.6; one independent review, one challenge and one incremental review of later changes; the full lane and the heavy lane pass on Linux |

| Owner | Relation | Status | File or reason |
| --- | --- | --- | --- |
| Always-on routing | Upstream | updated | The first line is again "backend design also loads **software-architecture** before drafting" |
| `software-architecture` | Target | updated | High-risk requests again enter `product-rd-workflow` first; the checklist and the three items of step 6 stay |
| `product-rd-workflow` | Coordinates | updated | Smaller entry; stage details in references; triggers and loading pointers stay in the entry |
| Stack development skills, `testing-strategy`, `code-review` | Downstream | unchanged | The rules only changed place inside `product-rd-workflow`. Every mention of one of its sections in these skills has to be checked |
| `tighten-doc` | Peer | unchanged | Out of scope |
| `skill-extraction-workflow` | Process | unchanged | The round followed its existing rule, to place text where it is triggered, and showed no gap in the process |
