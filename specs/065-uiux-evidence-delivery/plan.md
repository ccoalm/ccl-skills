# 065 — UI/UX evidence and delivery, redesigned as one loop

## Goal

`product-ui-ux-design` should do better in four ways on real design tasks:

1. Reach testable design judgments earlier in the work, and stop using theory slogans in place of analyzing the problem.
2. Load only the reference material the current task needs, so that the entry file and the default checklist repeat less.
3. Connect design, testing and client implementation in a delivery chain that runs both ways. Before, each skill named the others and then finished on its own.
4. Keep source code, automated checks, rendering, user research and production results apart as evidence for different claims, so that one kind is never taken for another and work is not wrongly declared complete.

This change starts from the fixed base `origin/dev@e322db47abe5736e6e1fdf0e73e2ed3eb32c006b`. The routing description of `product-ui-ux-design` does not change. The description of `terminal-cli-dev` changes only to complete its ownership of the CLI and its links to the other skills. No product code changes, and nothing is released, pushed or merged.

## Evidence checked

### Theory and standards

| Strength | Source | What we can use | Limits |
| --- | --- | --- | --- |
| Standard | [ISO 9241-210:2019](https://www.iso.org/standard/77520.html) | Human-centred design runs through the whole life cycle of an interactive system | Gives principles and an overview of activities, not one required method |
| Standard | [ISO 9241-11:2018](https://www.iso.org/standard/63500.html) | Usability is an outcome for specific users, goals and contexts of use | Gives no concrete design or evaluation procedure |
| Empirical, in context | [Sweller 1988](https://doi.org/10.1207/s15516709cog1202_4) | In its problem-solving and learning experiments, means-ends search took up cognitive processing capacity | It mainly studied learning and problem solving; no general UI recipe follows directly from it |
| Conceptual framework | [Norman 2008](https://jnd.org/signifiers-not-affordances/) | Signifiers give users perceivable cues to the state, the possible actions and their results | An essay that offers concepts, not a controlled comparison of interfaces. It does not ask for all options to be visible at once |
| Empirical, in context | [Tversky, Morrison, Bétrancourt 2002](https://doi.org/10.1006/ijhc.2002.1017) | An animation should match the change it expresses, and users must be able to perceive it accurately | Animation is not better than a static picture by nature; a complex or fast one is harder to understand |
| Empirical, in context | [Faulkner 2003](https://doi.org/10.3758/BF03195514) | Choose the sample size by the risk of the study and the variety of the problems | Groups of five found 55% to 99% of the problems in this study, so "five users" is not a fixed finish line |
| Web standard | [WCAG 2.2](https://www.w3.org/TR/WCAG22/) | Testable success criteria for accessibility | Does not cover every need of users with disabilities and is not general usability testing |
| Informative guidance | [ARIA APG introduction](https://www.w3.org/WAI/ARIA/apg/about/introduction/) | Semantics and keyboard patterns of common interactions, as an implementation reference | APG says itself that it is neither a complete design system nor production-ready code |
| Informative guidance | [W3C: involving users in evaluation](https://www.w3.org/WAI/test-evaluate/involving-users/) | Checking against standards and evaluating with users who have disabilities complement each other | One user does not represent a group, and user evaluation alone does not prove WCAG conformance |
| Vendor convention | [Android accessibility guidance](https://developer.android.com/guide/topics/ui/accessibility/apps) | Android's touch-target advice and conventions for semantics | 48dp is advice for Android, not a constant for every platform |
| Community Group report | [Design Tokens Format Module 2025.10](https://www.w3.org/community/reports/design-tokens/CG-FINAL-format-20251028/) | A contract for exchanging design tokens, their types and aliases between tools | The document says that it is not a W3C Standard and not on the W3C Standards Track. A shared format proves neither visual quality nor working governance |

### The skill and the implementations as they were

- **Size.** `product-ui-ux-design/SKILL.md` was 40,850 bytes and 5,533 words. The checklist it loaded by default, `design-execution-checklist.md`, added 24,550 bytes and repeated the implementation checkpoints and acceptance duties.
- **No common order.** The design skill already named `testing-strategy` and the owners for web, app, mini-program and terminal, but the protocol was spread over six entry files. The testing skill waited for the design checkpoint and the design checkpoint waited for the testing skill.
- **Claims beyond their evidence.** The references presented Hick, Fitts, Miller and Doherty as direct UI rules and used "five seconds" as a general threshold for visual acceptance.
- **A static reading of a recent private front end** gave only candidate mechanisms, still to be tested:
  - classify errors by scope of impact, recovery, terminal state and whether a retry is safe;
  - carry stable visual and accessibility invariants in component APIs and types;
  - keep a state core that holds drafts, focus and scroll position;
  - maintain a catalogue of states that can be previewed;
  - automate a few expensive, deterministic invariants;
  - record what a gate covers;
  - separate the existence of a token, story or test file from its execution, its rendering and production results.

  The reading proves that source, test files or CI wiring exist. It does not prove that these mechanisms ran, rendered correctly or improved the product. The same front end also has counterexamples: that a story, test or rule file exists does not mean that it is wired into CI. Static source cannot prove actual rendering, recovery behavior or results in production. Specific repositories, components, state names and brand details stay out of this repository.

## Design decisions

### 1. The entry file keeps only the decision skeleton

`SKILL.md` keeps the trigger boundaries, the core loop, the hard rules and stable pointers to references. In decisions 1 and 2, the candidate is the version of the product under design review, and an owner is the skill responsible for a part of the work. The default flow:

1. A brief of users, tasks, context and constraints.
2. Testing Phase 0 chooses the assertion layer, the rendering or device evidence and the rule for what is sufficient, from the states, flows, risks and design assumptions.
3. Every producer that makes a change or supplies evidence, and every affected client, implements and actually runs its part and returns its artifact for the immutable candidate.
4. Testing Phase 1 puts the design, test, producer and client results together and judges each criterion and whether the evidence suffices.
5. The design owner gives the verdict, its limits and the conditions for a retest, based on the same bound set.

### 2. One delivery contract across skills

A new file, `product-ui-ux-design/references/delivery-contract.md`, is the only protocol that the design, testing, producer and client skills cite:

- **Design owner:** defines user tasks, states, risks, how differences are classified, and acceptance results.
- **`testing-strategy`:** in Phase 0 it chooses the assertion layer, the automated checks and the rendering evidence. In Phase 1 it puts the results together and judges sufficiency. It does not replace visual or interaction judgment.
- **Each producer owner (backend, config, content, inference):** returns the artifact and version the client actually used, and the facts of the run.
- **Each affected client owner:** chooses framework conventions, entry point, way of running and how evidence is captured, and returns its own real results. Any other client, such as another kind of web client, desktop or TV, must use an installed skill for it or look up the project's conventions; if it finds neither, the work may not pass. When one client embeds another, such as a web page in a native app, each layer is recorded separately.
- **Design owner again:** records `accepted`, `rejected` or `pending` from the evidence of the bound candidate.
- A self-assessment of a `candidate`, static source, lint, a component test or a single screenshot is never enough on its own for final acceptance.

### 3. Write theory as judgments that can be proved wrong

Every recommendation takes the form observation → risk → design assumption → evidence that would verify it → where it applies. No law named after a person, such as Hick's or Fitts's, stands in for a mechanism, no vendor number becomes a cross-platform constant, and no heuristic check becomes a completion gate.

### 4. Match the evidence to the claim

Source and intent, static implementation, automated acceptance, rendering and device runs, representative tasks and users, and production results answer different questions. They are not steps on one ladder where a higher one replaces a lower one. Each conclusion lists the kinds of evidence it needs, and each kind is checked off separately. Production results do not prove conformance to a standard, and conformance does not prove that users succeed. For an automated gate, record what it detects, what it scans, what it is known to miss, and what is left for people or a real run.

### 5. Measured change in context

| Loaded | Baseline | Candidate | Change |
| --- | --- | --- | --- |
| Entry file `SKILL.md` | 40,850 bytes | 17,850 bytes | -56.3% |
| Entry with the default checklist (candidate: with the conditional router) | 65,400 bytes | 29,645 bytes | -54.7% |
| An ordinary runtime task: entry plus the 41,010-byte contract | 65,400 bytes (old default) | 58,860 bytes | -10.0% |
| A task that needs the specialized router | 65,400 bytes (old default) | 70,655 bytes | +8.0% |

Not every task loads fewer bytes. The entry is shorter to navigate, the ordinary path no longer reads the router first, and specialized tasks pay extra context for a more complete contract between owners. Evaluation with real models must report quality and time separately: the small sample so far shows better quality and no stable gain in end-to-end time. `test_uiux_loading_budget.sh` measures these numbers on the immutable baseline and the current working tree; when the candidate changes, measure again.

### 6. Fix how the routing-bank gate resolves owners

CI exposed a gap in the shared gate itself (classified as `gate implementation`). The routing bank is a set of routing test tasks, and a change to a skill's description needs evidence from it. The impact chain is the check that a changed skill has a row in the source register, the table that records the reason and evidence for each skill change. It covers only some skills, called selectable owners here. `impact-chain-gate.rb` built its evidence index only for those owners, and then checked every changed skill description against that index. This caused two errors. An owner outside that set was always rejected, even with valid evidence. And when only the description of such an owner changed without a register row, the script that calls the gate might not run the check at all.

The fix gives the routing bank its own owner resolution. It does not add `terminal-cli-dev`, `web-react-dev` or similar owners to the impact chain, and it does not change the verdict for body edits, for the owners already selectable, or for the bank file itself.

| Input | Expected verdict | How it is shown |
| --- | --- | --- |
| Description of a selectable owner changes, and its row in the same round has valid `bank-evidence` | pass | Existing case A1 |
| Description of another owner changes, and its only row in the same round has a valid external locator | pass | New positive fixture; before the fix it must be RED because the owner row cannot be resolved |
| Description of another owner changes, with no register row in the same round | fail: `impact_chain_bank_evidence_missing` | New fixture without a row; it wrongly passed before the fix |
| Descriptions of two other owners change in one round, and one row names both | fail: each owner needs its own evidence | New ambiguity fixture, so that one row cannot count as evidence for two owners |
| Another owner changes only its body | pass | Leg M of round-attribution stays, which shows that the impact chain's reach did not grow |
| Only `eval/routing-tasks.jsonl` changes, without evidence | fail: `impact_chain_bank_evidence_missing` | Existing cases A8/A9 |

**Order of work.** First the new cases for the other owners go into `test_impact_chain_self_adjudication.sh` and go RED, then the gate changes. Then run self-adjudication, round-attribution, verdict-differential, reference-script and the full repository lane. The status is kept in this plan, `source-register.md`, `validation-evidence.md` and the current PR. After self-review, Kimi does one independent adversarial review of the final gate and test diff. If Kimi times out or gives no valid conclusion, Codex is the fallback, and the remaining risk of using a model from the same vendor family is recorded with the answer to each finding. If the candidate changes after the review, repeat self-review, review and the affected verification.

## Index of preserved obligations

This table is for browsing. It does not prove that nothing was lost. The full comparison covers every `skills/**/*.md` file that this round rewrites, plus every file that text moved to. `governing-chain-diff.py` runs on each pre-existing file and derives the rows mechanically. [obligation-mapping.jsonl](obligation-mapping.jsonl) is the canonical mapping, reviewed by hand. [obligation-preservation.md](obligation-preservation.md) is generated only from it. The audit requires rows, mapping and generated file to match in both directions. The 304 rows of the entry file and the 240 of the old default checklist are only a core subset, not the whole count.

Each row records the old heading chain, its qualifiers, a valid disposition and `preserved` / `strengthened` / `unresolved`, and points to one exact place in the current text. Several places are allowed only when the old obligation splits mechanically into independent normative clauses. A person then reviews a partition of the clauses, with none missing and none repeated, that keeps the actor, scope, modality, timing and result qualifier of each. A similar topic, a fuzzy match, or a new "bridge" paragraph stitched together from scattered text is no substitute for proof row by row. `unresolved > 0` blocks any claim of completion.

| Existing obligation | Where it is now | Disposition |
| --- | --- | --- |
| Sources from Figma and code are graded, and a historical source is never promoted | `SKILL.md` and `source-map.md` | Kept; the entry holds a hard rule and a pointer |
| A visible runtime change needs a design checkpoint | `SKILL.md` and `delivery-contract.md` | Kept; the fields are defined once, in the contract |
| The testing owner, each client owner, and the Go, Python or inference owner that may produce client-visible content must make concrete choices, not just be named | `delivery-contract.md` and a local pointer in each owner | Kept, and the circular dependency is gone |
| Separate paths for copy-only, backend-only and unknown-consumers | `delivery-contract.md` | Kept |
| Redesign trigger, RED baseline, state matrix, behavior differences, rendering evidence | `delivery-contract.md` | Kept and merged into the five-stage delivery record. The old names are only migration aliases; the field table is not copied again |
| A rejected surface may not be passed off as complete with more small patches | `delivery-contract.md` | Kept |
| A specified state is checked for conformance to the design source; the agent's own confirmation does not replace that | `delivery-contract.md` | Kept |
| After a defect, scan its siblings, and keep what is scanned separate from what is fixed | `SKILL.md` | Kept. Scan everything; fix only what is in scope or already migrated; record an owner for the rest. A defect that keeps coming back means that the previous sweep was too narrow |
| Evidence is kept, redacted and bound to the final candidate | `delivery-contract.md` | Kept |
| Constraints for high risk, optimistic updates, AI, keyboard shortcuts and terminals | The focused reference for each, loaded by the router when triggered | Kept; no longer expanded by default |
| Checks of product density, visual direction, states, components, tokens and copy | `design-execution-checklist.md` routes to focused references | Kept; repeated text removed |
| Platform conventions and outside theory | `external-ui-ux-quality-benchmarks.md` | Strength and limits of evidence corrected, and strong claims without first-hand support withdrawn. A ledger that classifies the evidence replaces the earlier mixed walkthrough of 25 HIG/Material items. Three retired locators stay for the history, under explicit waivers bound to the digest of their rows, and are not presented as in force |
| Status of handoffs between skills | `delivery-contract.md` and the design, testing, client and product-rd documents | One set: `candidate` / `accepted` / `rejected` / `pending`, and `complete` / `pre-runtime-test-ready` / `design-rejected` / `blocked`. Synonyms spelled with spaces are gone |

## RED baseline

On `origin/dev`, before the design documents changed, `test_uiux_delivery_contract.sh` exited 1 and reported:

- there was no canonical delivery contract;
- the design router and the testing, producer and client owners lacked a shared five-stage pointer or a complete duty to return results;
- the "five seconds" acceptance threshold and rules drawn from laws named after people, with no limits on their evidence, could still serve as completion rules;
- nothing constrained candidate binding, the full set of owners, the closed set of end states, or completion paths reachable through some other reference.

After the change the same test must be green. It must go red again if someone deletes a shared pointer, a stage, a role, the candidate binding, an end state or a limit on theory, narrows the owners or triggers, hides an obligation in a comment or code sample, or adds a second set of completion rules.

## Verification

[validation-evidence.md](validation-evidence.md) records the replayable RED to GREEN, the mutations that must be killed, the binding of the final candidate and the command matrix. Results in progress are not copied here, so that a green run of an old candidate never sits beside a pending rerun of a new one.

The first independent review and challenge were not a final pass. Among other problems, they found:

- circular ownership of the criteria, a copy-only path that could not be reached, and an open-ended set of end states;
- evidence bound to a branch that can move, an incomplete search for all consumers, and a gate that matched weak literals;
- no proof per obligation, loss of the detailed checks for each screen, and no remedy when someone had not written the record required before editing;
- too little evidence in the source register, sibling rendering checked only by grep, an owner lookup that passed when it should have failed, and no counterexamples for the historical waivers.

The contract and the gate were corrected item by item. These findings count as closed only when the final frozen candidate passes the full verification and both the independent review and the challenge (a review that tries to break the change) again.

Working around a problem of the test environment does not count as fixing the product. Where the system Python lacks test dependencies, use an isolated venv with the repository's `requirements-test.txt`. Where the default sandbox forbids `ps` or writing to `.git/worktrees`, record an environment block and rerun where that read-only or temporary Git operation is allowed. A pass of an earlier candidate never replaces a rerun of the final one.
