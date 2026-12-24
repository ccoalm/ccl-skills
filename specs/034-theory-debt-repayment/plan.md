# 034: Close the three gaps in the theory behind the skills

`docs/skills-theory-foundations.md` maps the rules in these skills to the theory they rest on, and it named three gaps itself. This plan closed them in three batches.

| Batch | State | What the person merging had to decide |
| --- | --- | --- |
| 1, sources for the architecture skills | Closed. PR #22 merged into dev as af3f5e7 | Merging approved the deferral of finding P1-a of the third challenge |
| 2, platform rules for UI and UX | **interim**. Mechanical gates green, all 5 review rounds used | Accept two corrections to the record made after the last round, or extend the review |
| 3, a second reading of known theory | **interim**. Mechanical gates green, 5 review rounds used without converging | Accept the change of scope and the fixes made after the last round, or freeze the scope again and extend the review |

The table shows the state before batches 2 and 3 were merged; `interim` means that a decision was still open. For both, merging means accepting the changes in the last column. Refusing means running the review again until it converges. PR #24 later merged batch 2 (e645ea97) and PR #27 merged batch 3 (5146b3b3), so both were accepted as they stood and are closed.

The follow-up from this plan, hardening the impact-chain gate, was done in `specs/038-impact-chain-attribution` (PR #30). The section "Gaps found in the impact-chain gate" lists what it started from.

## The three gaps

1. **The architecture skills cited nothing.** The repository requires external authority for product-neutral architecture skills. `go-microservice-architecture` and `python-service-architecture` did not even name the theory behind their core guidance on boundaries and contracts. This broke a standing rule, so it was fixed at once.
2. **UI and UX rested on one source.** `product-ui-ux-design` covered community practice but not platform rules such as HIG and Material. This was an improvement, turned into a bounded task that could end with nothing.
3. **Nobody read recognized theory a second time.** The document asks for a second look at what a recognized theory covers that we do not, and at where it stops working. It was only a recommendation, with nothing to trigger it. Also a bounded improvement.

## Batch 1: sources for the architecture skills

*The source register cites the batches by their original labels: 批次一 (batch 1), 批次二 (batch 2), 批次三 (batch 3).*

The scope was locked to first-hand sources for the guidance on boundaries and contracts, with a statement of what was borrowed and what was not. The rules themselves were not rewritten. The matching rows in the theory document and the source register changed with it.

**Sources.** Every citation was opened and its title and content checked, because the theory document had once carried a wrong PubMed ID. Two pages by Fowler were read. Conway's 1968 paper was read on the author's own page. The attribution to Evans was confirmed in a footnote on Fowler's page.

**What the citations cover.** They support only the criteria used as input for drawing boundaries. The operating rules for contracts and data ownership stay marked as the skills' own choices. Bounded context is an input to a boundary and does not mean one context per service. Conway supports only team ownership and communication structure as an input; the criteria on deployment and release cadence, scaling and rollback belong to the skills.

**Two side decisions (2026-08-22):**

- **No mechanical gate for external sources.** A URL shows only that something is there, not that it supports the rule, so the gate could only give false passes. Every new architecture rule would pay for it, although only claims of best practice need a source. And there had been one gap, with no sign of it happening again.
- **The duty to add a source after recognizing a theory sits in the theory document's own rules**, because that connection is made while editing that page. `skill-extraction-workflow` already requires external authority for new extractions and stays unchanged.

**Evidence.**

- `check-ccl-skills.sh` printed `ccl_skill_check_clean_ok` with r0_status=private-ok, and `make eval-routing` reported no blocker.
- `RED-baseline`, the proof that a check fails without the change. The impact-chain gate (`impact-chain-gate.rb`) checks that every changed skill, called the owner, has a row in the source register, and that the text the row points to, called the anchor, is still in the skill. Rewording the anchored line of the Go or the Python skill turned the gate red and named only that owner; restoring it turned the gate green. Deleting the line did not work on the Python side. It was the only line added there, so the file went back to its base state, the owner no longer counted as changed, and its row was not checked. The proof therefore rewords instead of deleting.

**Reviews, all by Codex.** A challenge is a second review that tries to break the change.

| Round | Findings | Outcome |
| --- | --- | --- |
| r1, review | 1 P1, 2 P2 | All fixed: bounded context reduced to an input, transaction ownership no longer credited to the source, Conway's own paper added, Evans verified, plan status aligned |
| r1, challenge (v2) | 2 P2 | Fixed: the theory document claimed the whole gap was closed although only the boundary half was; the plan reported the review as complete before the record existed |
| r2, challenge (v3) | 1 P1 | Fixed: a placeholder and the claim of completion would have landed together |
| r3, challenge (v4) | 2 P1, 1 P2 | P1-a, a gap in the gate: deferred and registered (see below). P1-b: the only edit allowed after the review is to copy the last verdict word for word into this record. Any other change voids the convergence, and the review must run again. P2: the reach of Conway narrowed as described above |
| r4, challenge (v5, packet SHA-256 26493f72a5c86a804c9dcbab5a82118385901b4f27d040b9dab4aa7c04790033) | 2 P1 | One repeated r3 P1-b, and copying this verdict into the record settled it. The other repeated P1-a and asked for the gate to be fixed first. The budget (first review plus 4 rounds) was used up, so the decision went to the person merging, who merged |

## Batch 2: platform rules for UI and UX as walkthrough criteria

The deliverable was criteria that a reviewer can pass or fail, not a list of links. Only rules that bear on the existing core guidance were borrowed: complete states, accessibility and platform conventions. No chapter was copied whole. Each rule rests on the official documents of one platform, so it is worded as a rule of that platform and never as a standard across platforms. A rule that could not become a criterion was dropped, and the drop was recorded.

**What landed.** `product-ui-ux-design/references/external-ui-ux-quality-benchmarks.md` got a Platform Convention Walkthrough with 25 pass/fail criteria: 9 on complete states, 12 on accessibility and 4 on platform conventions. Each named its one source, (HIG) or (Material). Step 10 of `ui-ux-audit.md` led to it. The walkthrough was removed on 2026-08-30 (050daf64), when that file became a ledger of sources and what each may be used for. Platform rules are still covered: step 10 now sends the reader to the current guidance of the target platform and warns against using one combined checklist for all platforms.

**Dropped, five classes:** the taxonomy of media accessibility; platform integration and the chapters on watchOS and visionOS; the state-layer token mechanism; the full list of ARIA landmarks; and visual style.

**Sources.** Four Apple HIG pages (feedback, accessibility, loading, designing-for-ios) and two Material 3 pages (States, Accessibility Designing) were read in full through the sites' JSON endpoints, because the pages do not load over plain HTTP. The minimum hit region of 44×44pt was confirmed at Apple itself ("a button needs a hit region of at least 44x44 pt — in visionOS, 60x60 pt").

**Owners.**

- `product-ui-ux-design`: updated.
- `app-cross-platform-dev`: unchanged. The criteria are for design acceptance, and existing routes already lead there for the implementation (Dynamic Type, reduced motion, predictive back).
- `miniapp-product-dev`: unchanged. HIG and Material do not govern mini-program hosts, and WeChat's own rules were out of scope.
- `testing-strategy`: unchanged. The walkthrough does not change how a test layer is chosen.
- `web-react-dev`: unchanged. WCAG 2.2 in the same file remains the bar for the web.

**How the design guidance changed:**

- Aesthetics: no new evidence, by choice.
- Interaction logic: confirmed. Two narrower points are new, a list of components that must not be disabled, and removing a FAB that is unavailable.
- Behavioral logic: new. HIG on when to warn about data loss, HIG on staying quiet about success but always explaining failure, and Material's rule on returning focus.
- Psychology: confirmed, nothing new.

**Evidence.** The control was green. Rewording the anchor "Disabled semantics are real, not painted" made `impact-chain-gate.rb` exit 1, with `impact_chain_firing_path_missing` naming only `product-ui-ux-design`; restoring it returned to green. This was repeated for each candidate from v2 to v5. `check-ccl-skills.sh` printed `ccl_skill_check_clean_ok`, `eval_routing_ok` showed no blocker, and entry pages did not grow.

Two hashes in the record cover different things. The controller's candidate_sha256 is the hash of the whole packet file (the diff plus added context), `af37e737…`. The probe transcript records the hash of the bare `git diff af3f5e7..HEAD` bytes, `13f9d883…`. Both were checked against the same candidate when the batch landed.

**Reviews by Codex, 5 rounds in two chains.** Correcting an old count in the frozen acceptance criteria (22 to 25) changed the review scope, so chain 034-b2-c3 was closed after 3/5 rounds and 034-b2-c4 took over.

| Round | Findings | Outcome |
| --- | --- | --- |
| c3 r1, review | 3 P1, 1 P2 | Fixed. The loading criterion covers only content and assets, because a general one would allow duplicate submits. Reduced motion stops animation by default and keeps the one existing narrow exception. The `RED-baseline` was rerun with a hashed transcript. Criteria that mixed HIG and Material were split (22→25) |
| c3 r2, challenge (v2) | 3 P1, 1 P2 | Fixed. States follow the component class instead of six states for everything. A threshold that the source only recommends may be missed with a recorded exception and fails only when missed silently. System colors are judged by what Increase Contrast renders. Text scaling routes to the app owner |
| c3 r3, challenge (v3) | 4 P1 | Three fixed: the wording on disabled components follows Material exactly, the contrast exemption for standalone elements covers only container against background, and the old counts were corrected. The fourth is the gate gap P1-a, whose deferral was already approved. This batch did not widen the gap, and the person merging could still refuse and require the gate to be fixed first |
| c4 r1, review (v4) | 3 P1 | Fixed. Focus follows Material ("keyboard or voice"), the alternative-gesture rule covers only core functionality, and this record says that c3 was superseded |
| c4 last round, challenge (v5, packet sha256 af37e737f3e74b26b9494c4b7f63cabfe5708235b22664006ad143860808251a) | 1 P1, 1 P2 | Fixed after the review, which makes v6: the explanation of the two hashes above, and a note that the retained 60×60pt value is information only, because the walkthrough does not cover visionOS. Neither changes the meaning of a criterion or a claim in the source register |

## Batch 3: a second reading of known theory

**The mechanism.** The Deep RCA section of `source-to-skill-extraction.md` has a **Second-harvest check (bounded)**. When a root-cause analysis involves a theory that the theory document already recognizes, the reader goes once to that document's section on what to do after recognizing or borrowing a theory. Two questions are answered: what does the theory cover that we do not, and where does it stop working? The result is a candidate rule, an explicit "no new lesson", or, for a principle that is truly not covered but should not be adopted, `discarded` or `not-applicable` with evidence. That last outcome records the principle, the reason for rejecting it and the decision on owner or scope. The check depends on someone recognizing the theory, and the text says so; it is not a mechanical gate.

**The trial: three theories.** If all three had come back empty, the mechanism would have been reduced or withdrawn. All three gave results.

| Theory | Result |
| --- | --- |
| Double-loop learning, organizational defenses | Landed. An explanation that blames the host, a tool, a reviewer or the user must meet the same standard of testable evidence as any other. If an analysis is challenged and only repeats itself more firmly, it is protecting itself. That counts as a `repeated-correction` signal on the analysis itself, never as confirmation |
| Safety-II | Three rules landed. (1) A runbook or SOP describes work as imagined. Pair it with at least one trace of work as done, or mark the rule WAI-only. (2) In a bounded retrospective, choose what to study by frequency too, not only by severity; severe incidents are still investigated. (3) In an interaction too tangled for a stable counterfactual, do not force a verdict of necessary or sufficient; mark it probabilistic, state the control as a condition that must hold, and do so only after recording which counterfactuals were tried and why they failed. Studying everyday success was already covered, and the tradeoff between efficiency and thoroughness (ETTO) gave no new lesson |
| Checklist Manifesto, "killer items" | Landed in `rule-consolidation.md` as limits for a walkthrough checklist: include an item only if it is critical and nothing else covers it, 5–9 items per section, one confirmation per item, test before rolling out, and do not drop an item because it keeps failing. The existing DO-CONFIRM card (7 items) already complied |

**Sources.** Read in full or in the relevant part: Argyris, "Teaching Smart People How to Learn" (HBR 1991, from an academic mirror checked against reprint 91301); Hollnagel and others, *From Safety-I to Safety-II: A White Paper* (EUROCONTROL 2013); and the WHO *Implementation Manual: WHO Surgical Safety Checklist 2009* (ISBN 9789241598590). Gawande's book could not be fetched. All criteria are therefore tied to the WHO text, and nothing is claimed about the book.

**Owners.** `skill-extraction-workflow` and the theory document were updated. Three skills are unchanged. `defect-diagnosis` already requires that a cause can be tested, and the sign of an analysis protecting itself belongs only to reviews that extract lessons. In `testing-strategy`, limits on the design of a checklist do not change how a test layer is chosen. In `product-rd-workflow`, no gate between stages changed. There was no UI or UX judgment in this batch.

**What the behavior probes showed.** Each arm received the guidance as its prompt and a root-cause scenario from a neutral domain. The first clause ran with codex-cli 0.148.0 and 4 rounds per arm, the others with 2 rounds per arm. Each half of a clause was scored separately.

| Clause | Base → head |
| --- | --- |
| Blaming something external: standard of evidence | 4/4 → 4/4, no difference |
| Blaming something external: defending without testing | **0/4 → 4/4** |
| Work as imagined and as done | 0/2 → 2/2 |
| Second-harvest check | 1/2 → 2/2. One base answer came close on its own, without the two bounded questions or a defined outcome |
| Checklist: choice of items, size, rollout | 0/2 → 2/2. The part on not deleting items was already covered at base |
| Weight by frequency | No difference in the outcome (2/2 in both arms), only in the reasons given |
| Tangled interactions | No difference in the verdict; only the head arm put the control in the form of a condition |

**Gate evidence.** Rewording the anchor "The mirror trap is the untested" made the gate exit 1 and name only `skill-extraction-workflow`; restoring it returned to green. `check-ccl-skills.sh` printed `ccl_skill_check_clean_ok` with r0_status=private-ok, `eval_routing_ok` held, and entry pages did not grow. Three rules have their own anchors, each proved red and green separately. The rest are paragraphs or table cells, where the gate did not accept an anchor. The register says so; review protects them.

**Reviews by Codex, chain 034-b3:**

| Round | Findings | Outcome |
| --- | --- | --- |
| r1, review | 1 P1, 1 P2 | Accepted: behavior evidence added per clause; the record had unfilled placeholders |
| r2, challenge | 3 P1, 1 P2 | Accepted: "no new lesson" needs an exact mapping to an existing rule, a checklist item that refers to a rule may point to the action but not replace it, the trigger is not "mechanical", and filling in a verdict after the review changes the candidate's hash |
| r3, challenge (v3) | 4 P1 | Accepted. Two "no new lesson" verdicts (frequency, tangled interactions) did not hold, so both rules landed. The remaining clauses got probes. One checklist item may confirm a compound duty if it names where that duty lives, as in WHO's own list |
| r4, challenge (v4) | 4 P1 | Three accepted: wording kept to what the source claims, the exception for compound items narrowed to one confirmation of one connected set, and separate anchors where possible. The fourth went to the person merging: the frozen acceptance expected "no new lesson" for three sub-questions of Safety-II, and too few reviews were left to freeze the scope again and repeat the whole chain |
| r5, last round (v5) | 3 P1, 1 P2 | **Not converged within the budget.** Fixed afterwards as v6: the three anchor probes rerun after the last edit; discarded or not applicable added as a third outcome; the requirement to record failed counterfactuals first; and the frequency rule split into the three claims the source really makes |

From r2 on, the verdict of a round goes into this file before the next round starts. The verdict of the last round is not copied in, because the candidate may not change from that round on. It is kept outside the repository as a read-only file, keyed by the sha256 of the bare diff that the round reviewed (`git diff 5fcc211..HEAD`). The review counts as converged if the last round leaves no P0 or P1 without a disposition. r5 did not converge, so v5 was changed after all: its verdict is stored under the hash of v5, while v6, which landed, was not reviewed again.

**Integration into dev (2026-08-22).** Merging dev into the branch conflicted at the end of the register. Keeping both sides lost no row (190+2+5=197), but the merge commit turned the gate red: dev's changes to `skill-extraction-workflow/SKILL.md` now counted as part of this round, while their register rows belonged to another. The red state was not merged. The single commit was rebased onto dev at b9de138 instead. After that, the four files other than the register were byte-identical to the reviewed candidate 2572b58, all gates were green, and the three anchor probes were red and green again.

## Gaps found in the impact-chain gate

These were left to the next change to the gate tools. `specs/038-impact-chain-attribution/plan.md` closed the first gap and most of the second. It decided not to fix the third: rebase instead of merging.

- **An owner restored to its base (P1-a).** When a conflict resolution, a rebase or a partial cherry-pick returns an owner's file to its base state, that owner leaves the changed set. Its register row and its claim stay, the gate stays green, and the landed text can disappear unnoticed. The fix is to check the firing path of every new or changed register row, whether or not the owner is in the changed set, with a regression fixture for an owner restored to base.
- **A row that is never evaluated.** If the evidence cell of a register row does not mention the owner key (`<owner>/SKILL.md`), the gate skips the row without saying so. Two mutations stayed green until the key was added.
- **A merge that creates a new round.** As in the integration above, a merge can separate an owner's change from the register row that declares it.

## Rules for every batch

1. A fresh load of `skill-extraction-workflow` and a charter for each batch.
2. A worktree first; no edits in a `main` or `dev` checkout.
3. The leak check runs even though all sources are public.
4. An independent review and an adversarial challenge. A change beyond wording needs a behavioral-evidence row, and a change to a `description` or other frontmatter needs `make eval-routing`.
5. A change to an upstream owner needs an impact-chain row and `check-ccl-skills.sh`.
6. A citation follows the theory document's rules: check the title and not only the HTTP status, make sure the skill itself holds a URL or another reference that can be looked up before marking the row as grounded, and state what was borrowed and what was not.

## Acceptance

- Batch 1: both skills contain the citations, the theory document's warning and note are gone, the impact-chain rows exist, and the review has converged.
- Batch 2: every criterion can pass or fail, everything dropped is recorded, and every owner has an updated or unchanged verdict.
- Batch 3: the mechanism names where to read, every theory in the trial ends either with a candidate rule that landed or with "no new lesson", and an empty result would have been recorded together with the decision to reduce the mechanism.
- Overall: each of the three gaps is closed or has a recorded final state.
