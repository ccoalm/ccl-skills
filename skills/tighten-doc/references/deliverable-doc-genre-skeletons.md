# Deliverable Doc Genre Skeletons

Deliverable documents are not one genre. **Choose the wrong family and the skeleton is wrong, and every later round of polishing only adds sections the first draft should have had.** This page covers three things: deciding the family, what the first draft of each family must answer and in which form, and acceptance criteria that can be decided.

This page owns **deciding the family**, **the form rules across families** (§0 §3 §4 §5 §6) and **the required sections of the proposal / architecture family**. The required sections of the research family and the current-state family belong to `multi-perspective-research` and `requirement-baseline`; this page only routes to them, does not repeat them, and does not judge completeness for them. The **substance** of a document still belongs to its owner. Not covered here: finalizing wording and sentences (this skill's `SKILL.md`), carrying out research (`multi-perspective-research`), and the record format for a single decision and the gate that syncs the levels of a standards family (both in `product-rd-workflow`, in its references adr-convention and rd-standards-doc-family-checklist).

> **A limit on every rule on this page**: this page describes **the shape a deliverable document should have**. It does not authorize changing a set of documents. Draft a new document in these shapes. When an **existing** document does not match, produce only **marks and suggestions**: creating, splitting, merging or rearranging sibling documents, or growing one document into a family, is always decided by the owner of the substance (for the spec / standards / guideline family, through the `owner-ready` gate of `product-rd-workflow`). Read "volume", "family" and "split" below in this sense: **they describe the target shape and give you no permission to act**.

## §0 Two axes of classification

The two axes are **not exclusive**, and a document can sit on both. A description of the current state, for example, describes a system that has been built and also supports a decision that has not been made. Judge by **the leading use**: do readers mainly take it to **use** the thing that exists, or to **decide on or carry out** something unfinished? When both are really there, **the skeleton of the delivery-side family wins** (it decides the required sections and the volumes), and the mode on the user side only decides how the relevant passages are written.

| Axis | What the reader is doing | Classes |
|---|---|---|
| User side | Using something that **already exists** | The four Diataxis modes: **tutorial** (learning by doing) · **how-to** (recipe for one task) · **reference** (look up exact facts) · **explanation** (understand why) |
| Delivery side | **Deciding on or carrying out something not finished yet** | The five families in §1: proposal / architecture, research, current state, review, plan |

Rules on the user side (moved here from `SKILL.md`, with the same obligations):

- **Every document keeps one leading mode.** Watch for a **muddled purpose**: a document that wants to be a complete tutorial *and* a complete reference serves neither kind of reader well. That is the failure, not a how-to with a compact table of options or environment variables.
- The four modes are **a test for finding a mix**, not a plan for forcing a document into four from the top down.
- The one-page manual that `SKILL.md` uses as its default belongs to how-to / reference. Tutorials and explanations are different by nature; do not force them into it.
- **This step stays within finalizing**: **only mark candidates for splitting by reader mode. Never create, split or rearrange sibling documents before the owner of the substance has settled the document set, and never route document generation either** (the owner of the spec / standards / guideline family is `product-rd-workflow`, through its `owner-ready` gate). A document-generating skill only executes and never replaces the owner.

The delivery side works the same way: deciding the family and the volumes is **a judgment about form**; the substance still belongs to the owner of each family.

## §1 Decide the family first

| Family | What the reader needs it for | Test |
|---|---|---|
| Proposal / architecture | To approve or reject a way of doing something that has not been built | It claims "this is how it should be done"; the implementation has not happened |
| Research / study | To form a judgment under uncertainty | It claims "this is what the outside world is like"; the strength of the evidence limits the conclusion |
| Current state / survey | To know how things work now and where the gaps are | It claims "this is how it already is"; the current system can prove it wrong |
| Review / findings | To judge whether each problem is real and whether to schedule it | It claims "this is what is wrong"; each item can be ruled on |
| Plan / remediation | To take on work and schedule it | It claims "who does what in which stage" |

A document mixes families not when it holds content of two of them, but when **two families have different readers and decisions and still share one skeleton**. This is the most common root cause of "readers cannot get through it and keep asking for a rewrite". Neighboring families on one chain of decisions may share a document (for example, review conclusions followed by remediation items that owners have taken on), but **each part follows the skeleton of its own family**, not one blended skeleton. When readers and decisions really diverge, write separate documents from the drafting stage on. For a document that already exists, the limit at the top applies: only mark it, do not change it yourself.

## §2 What the first draft of each family must answer (for drafting; a missing item usually books a round of rework)

**When this applies**: draft a new document from this list. **When you polish a finished document, use the list only to mark candidates for missing items** and hand them to the owner of the substance. Do not judge the document non-compliant by it, and do not grow a request for polishing into structural rework. Whether the substance is complete is for the owner of the proposal to rule on, not for a finalizing skill.

**Proposal / architecture family.** (These are the required items of a proposal that **carries several decisions and a path to implementation**. For a short text that records one decision, use an ADR; see the adr-convention reference of `product-rd-workflow`. While drafting, it is better to write "not applicable + reason" than to leave an item out silently: to a review panel, omitted and judged not applicable are different things. But this is advice for drafting, not a compliance test for existing documents.)

- **Position and nature of the claim**: is this a design, or a description of something built? Pin the nature of the change down in one word (new / parallel / replace / migrate / retire), and list the **banned words** whose misuse would cause rework of the whole document. Rework from a wrong claim costs in proportion to length; it is the most expensive kind in this family.
- **Non-goals**: say clearly what will not be done. Skeletons in the industry put them next to the goals as a required section, not as an additional note.
- **Alternatives and why they lost**: every candidate with "why we did not choose it". If a candidate was only there for show (a control / a negotiating anchor), say so.
- **Write decision sections in three parts**: conclusion (what this layer will be) → constraints (which are hard, and what goes wrong beyond them) → action (who · which stage). Descriptive sections (non-goals, terms and definitions, prior art, the cost of this proposal) do not take these three parts, because they produce no action.
- **Open decisions with their gate**: list undecided items separately and say what each one blocks (for example "do not start implementation until this is closed"). An open item is not left for the next round of polishing to fill in; the first draft marks it as open.
- **The cost of this proposal itself**: what choosing this path costs and what gets worse. This differs from "alternatives and why they lost": that section says why the other paths were not chosen, this one says **what is bad about the path that was**. When a review panel asks a question and gets no answer, this section is usually the one that is missing.
- **Prior art**: how others solved the same kind of problem, how it turned out, and how their constraints differ from ours. The most typical trigger for rework when it is missing is the review question "did you look at what the industry does?"
- **Quality goals and acceptance scenarios**: the quality attributes this work must reach, in order of priority (not a list of all of them), each with an acceptance scenario that can be decided. The definitions and tradeoffs of the attributes are in the quality-attributes reference of `product-rd-workflow`; here they only have to appear in the first draft.
- **Table of terms and definitions**: define every word this document uses in a restricted sense. The **list of banned words above is a special case** of it: the words whose misuse would cause rework of the whole document.
- **Exit and degradation**: how to back out if it was wrong.

**Research / study family**: the skeleton and the work belong to `multi-perspective-research` (estimand, coverage matrix and closing conditions, walk through the channels, contradiction map, list of unresolved items, self-assessment, rhythm of a multi-round program) and are not repeated here. Constraint between families: when a research conclusion enters a proposal, it is downgraded to a "basis" with the state of its evidence attached; never promote it to a conclusion of the proposal.

**Current state / survey family**: belongs to `requirement-baseline`. Constraint between families: the current state and the target are two documents. The first sentence of the target document says "this does not describe current production capability" and points to the document on the current state.

**Review / findings family**: **raw findings before deduplication go into the working papers** (deduplicating, merging and grading are all processing, and the record from before must survive), which follow §3. This family is the most likely to trigger **the check before writing** in §3, because raw findings often contain identity clues and credentials. The conclusions show **items waiting for a ruling** and **rulings already made** (ruling, basis, person responsible, next step), not raw findings that have not been verified.

**Plan / remediation family**: first the **goal and scope** (what this round is to achieve, and what is explicitly out), **dependencies and prerequisites** (who blocks whom, external dependencies), and **risks and responses**. Then the table of items, each with an owner, a stage and a completion criterion; **an item without a completion criterion does not enter the plan**. A table of items without the first three is a task list, not a plan.

## §3 Conclusion first, evidence in its own volume

**Organize the text with the conclusion first**: one main argument at the top (the sentence that stays if the reader remembers only one) → below it several groups of supporting arguments, as mutually exclusive as possible within a group and together answering the level above → the evidence at the bottom. **The content decides** how many groups there are. Two or three are common; one means that nothing has really been grouped, and too many mean that some can still be merged. But **never merge or split just to reach a number**: if there really are four risk areas that cannot be merged, write four groups, and if there is only one reason and it carries the weight, write one. Grouping must not squeeze out any concern that has been identified (see §5). A "one-pager" is the **result** of this structure, not a rule of its own. The number of pages is not the test. The test is **whether one sentence can state the claim and every level really supports the one above**.

**Evidence and process go into a volume of their own (the working papers), run by the table below.** These tests are borrowed from the written requirements for audit working papers (see §7). This page borrows only the tests and does not claim that a deliverable is an audit:

| Test | Meaning |
|---|---|
| Check before writing | **First judge how sensitive the material is, then decide whether anything has to happen before it is written.** Public material and process records that are not sensitive are written straight in, with no extra duty. **Only for sensitive / controlled material**, before copying it, set how long it is kept and cut it to the minimum needed (pseudonymize identity clues where necessary and restrict access to them separately). **Never write everything to disk first and govern it later**: the first copy already creates the exposure. Credentials and controlled material **do not go into a place that will be widely distributed**. **This page goes no further.** Whether collecting it was compliant, whether keeping it is legal, whom to tell when a problem is found, and whether to revoke or delete are security and compliance judgments and operational actions. They belong to the organization's existing security and incident response process and to the security review gate of `feature-risk-router`. The document side does not find a violation, revoke anything, or delete or change existing material on its own. When in doubt, stop distributing further and hand over to the owner |
| What to include | **An experienced colleague who took no part in this work can reconstruct from this volume what was done, what evidence was obtained and how the conclusions were reached.** This test decides whether it is enough, not the author's feeling |
| Closing the volume | The evidence volume is **assembled and closed by a deadline** (sealed together with the final deliverable). After that nobody adds or removes anything casually, and **a later correction itself leaves a trace** (what was changed, why, by whom) and does not overwrite the original record |
| Custody | Material you are **entitled to keep** is **kept under control**, which means confidentiality, integrity and retrievability all hold at once; **the only copy of the evidence is not thrown away**. If you cannot provide these conditions, stop writing and let the risk / data owner decide how it is kept; the author does not set up storage or change permissions alone. That owner and the organization's compliance process rule on how long material is kept and on duties to delete it (by law, by contract, at the request of a person concerned); this page does not decide for them |

**The content decides who gets access, not the name of the volume** (a list by volume name always misses something). Whatever a volume contains sets how far it may be distributed. The same holds for the main text and a summary page: sensitive content does not get wider distribution because "this is the page for decision makers". Handle credentials by "check before writing" above, and never leave a usable credential in a volume "to preserve the original". **The pointer** from the text to a controlled volume **is bound by this too**: write only a pointer that neither gives away the content nor works as an access credential (a record number inside the controlled system, the custodian and how to apply). Do not write a direct link, a URL with access parameters, or a location whose path or title already reveals the content. **Verifiable does not mean distributable, and locatable does not mean accessible.**

The content and the readers decide how many volumes there are. A common division is: the main text (conclusions · constraints · actions), the working papers (evidence and process), the details (steps for implementing one layer), and the line items (individual findings or quantitative details). **Write the rule for dividing them into the first draft.** Otherwise every round reopens the question "does this paragraph belong in the main text?", which is one of the main sources of repeated polishing. Volumes describe the target shape; changing an existing set of documents still falls under the limit at the top.

## §4 The family decides the forms of presentation

**The table lists candidates, not a required set.** **The claims to be carried** decide which figures you draw: a deployment diagram only when deployments differ, a sequence diagram only when components interact in an order, and otherwise none. A missing figure is **not a defect of form**. The hard constraints say **what a figure you did draw must satisfy**, not what you must draw.

| Family | Main forms | Hard constraints |
|---|---|---|
| Proposal / architecture | Layered diagrams (context → container → component), deployment topology, sequence, data flow | **One level of abstraction per figure, never mixed**; each level serves one kind of audience |
| Research | Usual places: flow diagram of how the evidence set was formed (identified / screened out, with reasons and counts), diagram of relations, position in a distribution | `multi-perspective-research` decides whether figures are needed and which ones. This table only offers candidates; do not judge a document of this family non-compliant by it |
| Current state / survey | Gap table; quantitative details and dashboards only when a claim is about scale / trend | Every cell can be traced to the time its evidence was taken; a qualitative survey need not add quantitative pieces to look complete |
| Review | The conclusions (items waiting for a ruling + rulings already made), line items | Raw findings that have **not been verified** do not appear among the conclusions; they go into the working papers, run by §3 |
| Plan / remediation | Gantt chart by stage or milestone table, dependency diagram | Someone can take on every item: it has an owner, a stage and a completion criterion. An item without a completion criterion does not go on the chart |

Fix **where a figure lives and in which format** (native whiteboard / image / source file plus export) in the first draft as well. With several carriers, registering them and keeping them in sync belongs to the section on multi-round programs in `multi-perspective-research`. **Freeze the layout contract in the same batch** (canvas ratio, font size scale, color tokens and their contrast, text limit per cell, grouping unit). Consistency is an external requirement; which steps you freeze is the team's choice; without a contract, consistency cannot be decided.

**This table settles which figures to draw, not how to draw them.** How the shape of the claim leads to the type of figure (is there an explicit event trigger?), the hard constraints of notation for any figure you draw, the requirement that entities in a research figure trace back to evidence, the layout contract and faithful rendering on the target are in `figure-and-table-craft.md` in this directory.

## §5 Acceptance that can be decided (instead of "is it well written?")

- (The acceptance in §5 is for **the families this page owns**. The research and current-state families are judged by the completion criteria of their owners.)
- **Every concern is covered**: list the stakeholders and the concerns of each. **At least one view or section answers every concern.** This is the core consistency requirement of the architecture description standard, and the completeness test that is easiest to check mechanically.
- **Claims can be ruled on**: every load-bearing conclusion shows the state of its evidence (stated by a source / inferred / the author's judgment); `tighten-doc` defines the grades.
- **Open items are visible**: you can count the open items and what each one blocks.
- **Someone can take on every action**: it has an owner, a stage and a completion criterion. If one of the three is missing, nobody can take it on.
- **The forms of presentation comply**: check **every figure that has been drawn** against the hard constraints in §4 (does it mix levels, does it answer the question it is meant to answer?). **Never judge non-compliance by "this figure is missing".** Completeness in the research and current-state families is still judged by their owners' completion criteria. **The acceptance test for a figure**: can people understand it on its own, without the text? Give the figure alone to someone who has not read the text. Can they say what it claims? If not, it is not finished. What can be decided mechanically (contrast, text overflow, missing legends and connector labels, grouping, deviation from the contract, real table headers, the wrong carrier, references between text and figures) is stopped by `../scripts/figure-lint.py` and `../scripts/doc-lint.py`; the criteria and their grades are in `figure-and-table-craft.md`. As §8 of that page says, first prove that a checker can report a failure, and only then trust its green.

## §6 Revising and polishing are not the same thing

Global revision (claims, structure, evidence, volumes) comes before local polishing (wording, format), and the order cannot be reversed. **A polishing round done before the claims or volumes are settled is thrown away whole by the next structural change.** It is booked as a polishing round but is really a revision round. This is the most common mechanism behind "almost every document needs polishing again and again". The test: does this round change what is said or how it is said? As long as you are changing what is said, do not start polishing.

For the doc charter that locks readers / purpose / venue / length budget before the first draft, see `doc-charter-first.md` in this directory. This page expands the **Genre** field of that charter.

## §7 External sources

- **Malte Ubl**, "Design Docs at Google" — <https://www.industrialempathy.com/posts/design-docs-at-google/>— lists goals + **non-goals**, and **alternatives considered with why they were not chosen**, as required sections of a design doc
- **Michael Nygard**, "Documenting Architecture Decisions" (2011-11-15) — <https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions>— the record format for a single decision; not repeated here, see the adr-convention reference of `product-rd-workflow`
- **A public RFC template** — <https://github.com/rust-lang/rfcs/blob/master/0000-template.md>; the Prior art section was added by RFC 2333 <https://rust-lang.github.io/rfcs/2333-prior-art.html>— motivation / drawbacks / rationale and alternatives / prior art / unresolved questions; this page took the required sections "the cost of this proposal itself" and "prior art" from it
- **ISO/IEC/IEEE 42010** Architecture description (2nd ed. 2022) — conceptual model <https://www.iso-architecture.org/42010/cm/>— stakeholders / concerns / viewpoints / views; its consistency requirement is that at least one viewpoint frames every identified concern
- **arc42** architecture documentation template — <https://arc42.org/overview/> (12 sections: introduction and goals / constraints / context and scope / solution strategy / building block view / runtime view / deployment view / crosscutting concepts / architecture decisions / quality requirements / risks and technical debt / glossary) — the required items in §2 were cross-checked against it, which added "quality goals and acceptance scenarios" and "table of terms and definitions"; this page does not take over its 12 numbered sections, which are a template and not the smallest required set
- **C4 model** (Simon Brown) — <https://c4model.com/>— four levels, context / container / component / code; notation-independent; each level serves a different audience
- **PRISMA 2020 + PRISMA-S** — statement <https://pmc.ncbi.nlm.nih.gov/articles/PMC8008539/> — reproducible search strategies, exclusion counts and reasons, flow diagram of how the evidence set was formed
- **ICH E9(R1)** Addendum on estimands and sensitivity analysis (official ICH guideline, can be looked up by its number) — the five attributes of an estimand (population / treatment / endpoint / intercurrent events / population-level summary); the written source for "decide what you measure before you measure it"
- **Barbara Minto** (<https://www.barbaraminto.com/>), *The Pyramid Principle: Logic in Writing and Thinking* (1985; revised in 1996 as *The Minto Pyramid Principle*) — conclusion first: a main argument at the top + grouped support + evidence at the bottom; this page uses it to treat a "one-pager" as the result of structure, not a rule about pages
- **ISA 230** Audit Documentation (IAASB International Standards on Auditing, can be looked up by its number) — the test for what to include, "an experienced colleague who took no part in the work can reconstruct the work, evidence and conclusions from it"; closing the file by a deadline, no removal afterwards and corrections that leave a trace; custody that keeps confidentiality / integrity / retrievability. This page borrows only these three tests for the evidence volume of a deliverable. It does not claim that a deliverable is an audit working paper, and does not take over the statutory retention periods (retention follows the jurisdiction and company policy)
- The distinction between revision and editing that writing instruction agrees on (the writing centers of several universities) — global revision before local polishing

## §8 Deliberately not borrowed

| Concept | Reason |
|---|---|
| A fixed page limit (such as using "six-page memo" or "one-pager" as a rule) | The number of pages is one organization's convention for its meetings and does not hold elsewhere. This page takes its **structural** test (§3, conclusion first) and the length budget (in `doc-charter-first.md` in this directory), not the number |
| Applying the four Diátaxis modes directly to deliverable documents | They are modes for **users** of product / API documentation. The readers of proposals and research documents are decision makers, not users. Only the step "decide the mode before the skeleton" is borrowed |
| Using an ADR template as the skeleton of a proposal | An ADR records one decision; a proposal carries a group of decisions plus a path to implementation. The granularity differs |
| Moving the whole set of viewpoint rules of 42010 into the template | The standard is for systematic architecture descriptions. Only the requirement that can be decided, "every concern has a view that answers it", is taken here |
