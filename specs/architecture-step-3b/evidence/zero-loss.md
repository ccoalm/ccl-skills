# Shrinking the `product-rd-workflow` entry: check that nothing was lost

An entry is a skill's `SKILL.md`. The baseline is `skills/product-rd-workflow/SKILL.md` on `origin/main` (233 lines, 75,615 bytes). The new entry is 26,994 bytes. (Plan 11.12 tested a 26,909-byte version; one trigger of the technical design gate was restored after that.) The text that moved out is in three new references: `references/stage-classify-and-route.md`, `references/stage-plan-and-design.md` and `references/stage-quality-and-landing.md`. "The plan" is `specs/architecture-skill-consolidation/plan.md`.

**Method.** Take each non-empty line of the old entry, reduce runs of whitespace to one space, and look for the whole line as a substring in the new entry and the three references. Of 202 lines, 188 were found: 184 as a whole line and 4 inside a longer one (lines 79, 179, 201 and 221). The original record said 187 and 1; these numbers are from a recount on commit 84eb1496. The other 14 are in the second table.

This proves that the text is still there. It does not prove that the context of each rule is the same, so two more things were checked:

- **Indentation.** Items under a numbered step of the old entry (3 spaces, children 5) now sit under a heading with the same name in the reference (0 spaces, children 2). Every line lost 3 spaces, so parents and children are unchanged.
- **Order.** Lines that moved to the same reference kept their order, with one exception. In `stage-classify-and-route.md`, "External Skill Augmentation" comes after "Existing Project Assessment" and "Feature Deprecation"; in the old entry it came first. Each has its own heading and none refers to the order.

## Lines kept verbatim

| Lines of the old entry | Kept verbatim in |
| --- | --- |
| 2–6 | Entry |
| 8 | `stage-classify-and-route.md` |
| 10–12 | Entry |
| 14–24 | `stage-classify-and-route.md` |
| 26 | Entry and `stage-classify-and-route.md` |
| 28–31 | `stage-classify-and-route.md` |
| 34–57 | `stage-classify-and-route.md` |
| 59 | Entry and `stage-classify-and-route.md` |
| 61–63 | Entry |
| 64 | Entry and `stage-classify-and-route.md` |
| 65–66, 68–77, 80–89, 91–100 | `stage-classify-and-route.md` |
| 79 | Entry |
| 103–108, 110–112, 114–131, 133–135 | `stage-plan-and-design.md` |
| 137 | Entry |
| 138, 140–144, 147–161, 163–177, 180, 182–186, 201 | `stage-quality-and-landing.md` |
| 179 | Entry |
| 188–199 | Entry (the whole Pre-Final Continuation Gate, untouched) |
| 207, 217 | Entry |
| 205, 209–215, 219 | `stage-classify-and-route.md` |
| 221 | Entry and `stage-classify-and-route.md` |
| 223–233 | `stage-classify-and-route.md` |

Where a line is only in a reference, the entry has a compressed summary. Phrases that something else depends on stayed in the entry as they were: those checked by scripts, quoted by anchors in the source register or in contracts, or named by pointers in other skills.

## The 14 lines that are not verbatim

| Line | Old text | What changed |
| --- | --- | --- |
| 32 | "Architecture routing: decide when architecture work is needed before implementation." | Changed on purpose in the first version to "a backend design must load `software-architecture` before drafting"; see plan 11.2 |
| 33 | "`software-architecture` for architecture" removed from the Development routing line | Same change: this mention moved into the line above |
| 67 | "through the owning skills below", "owned by the Existing Project Assessment section" | Now names the section inside the reference; the rest is verbatim |
| 90 | "see the Feature Deprecation section below" | Now points to Feature Deprecation in the entry; the rest is verbatim |
| 102 | "3. Produce only useful artifacts." | The entry calls this step "Plan and design"; the reference keeps the old name as its heading |
| 109 | "separate from the section-4 visible UI delivery record" | Now points to `stage-quality-and-landing.md`; the rest is verbatim |
| 113 | "per the High-risk resilience gating scope above" | Now points to `stage-classify-and-route.md` §Scope; the rest is verbatim |
| 132 | "the blocking-gate labels below" | Now points to `stage-quality-and-landing.md`; the rest is verbatim |
| 139 | "the Workflow step 3 standards checklist result" | File name added; the rest is verbatim |
| 145 | "the Scope text-artifact-quality rule" | File and section name added; the rest is verbatim |
| 146 | "per the entry-gate name→invoke rule above" | Now points to the entry; the rest is verbatim |
| 162 | "the step-3 test-layer decision table" | File name added; the rest is verbatim |
| 181 | "run the Pre-Final Continuation Gate below" | Now points to the entry; the rest is verbatim |
| 203 | Heading "### External Skill Augmentation" | A second-level heading, "## External Skill Augmentation", in `stage-classify-and-route.md`; the body is verbatim |

Lines 32 and 33 change behavior on purpose, and the comparison in the plan measured the effect. Line 102 is a step name that changed in the entry, and line 203 differs only in heading level. The other 10 changed only where they point, because "above" and "below" stopped being true after the move.

## What was added to the entry

Four additions. Each says only when to load which reference; none changes a stage rule.

- An explanation at the top ("A stage's full text is in the reference at its firing point. Naming a reference is not loading it; a summary never narrows it.") and the trigger table.
- In step 3: "You must load `references/stage-plan-and-design.md` at its firing point above …".
- In step 4: "You must load `references/stage-quality-and-landing.md` at its firing point above …".
- At the start of Scope, a sentence saying that the full text is in `stage-classify-and-route.md`.

The version in plan 11.11 had two more sentences at the top (load each reference at its trigger, and load the references first if the session will change code). It missed the byte limit, and both were removed. The first-source-edit checkpoint in `hooks/skill-loading.py` now carries the second one (plan 11.10). For the first, the entry still has the trigger table and "Naming a reference is not loading it".

Plan 11.10 compared every summary in the entry with the text that had moved and restored 13 triggers, scopes or timings that had been lost. The challenge found one more, the "two or more accountable teams" qualifier of the technical design gate, also restored (end of plan 11.12). The summaries are only an index: the entry says at the top that "a summary never narrows it", so the text in the reference is the rule.
