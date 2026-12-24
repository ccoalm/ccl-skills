# PRD composition contract

`requirement-doc-writer` applies every section of this page when it assembles the text after `PRD Ready`. The hard rules and the section contract are in `SKILL.md` and are not repeated here.

## Flow detail and prototype contract

- **Core flow.** For a product with a UI or anything users can see, the core flow must state the role, trigger, prior state, each user action, the system response, the state change, the page feedback and the success result. It must also cover the failure, conflict, freeze, recovery and back branches that apply. Four or five high-level steps do not qualify.
- **What the reader-facing text must contain.** The information architecture confirmed by the design owner, the relationships between pages/surfaces, the key page states, and the chain from key action to system response, state change and page feedback, with an explanation of how these structures affect product behavior and flow. For every core page or surface, state:
  - the user's goal
  - the main areas and the information hierarchy
  - primary and secondary actions
  - how users enter, leave and return
  - which module/flow it maps to
  - the empty, loading, partial, error, disabled, success, recovery, permission and risk states that apply
- **Who owns the design.** `product-ui-ux-design` is responsible for IA, interaction, page states, prototype design and their acceptance. It produces or reviews a low-fidelity prototype, wireframe, flowchart or an equivalent structured page description.
  - The complete prototype may be embedded in the text or referenced by name, location, version and owner. An external link may carry only the full canvas, visual/interaction detail and provenance; it never replaces the reader-facing text required above.
  - The writer may only transfer or assemble content that the design owner confirmed, keeping the product decisions intact, and must not act as the design owner. A missing Figma file does not block. A one-line list of pages is not a prototype.
- **Undecided prototype.** While the prototype is undecided and could change the core path, product behavior, permissions or acceptance, never mark the work as ready for UI development. The design owner may add low-risk visual details later. Implementation on web, app or miniapp belongs to the stack owner, and test evidence belongs to `testing-strategy`. Never copy their implementation methods into the writer's text.
- **No UI.** An API, SDK, background job or similar may mark the prototype N/A, but must record why there is no surface users can see. If there is an operations console, never mark the whole N/A: the console's flows and states still have to be written.

## Splitting acceptance scenarios

If any of role/permission, prior state, result the user sees, failure result, recovery path or security expectation differs, split into separate scenarios or explicit branches. Combine only when all of these are the same. `testing-strategy` and `test-artifact-management` still judge test semantics, layer, whether the evidence is sufficient, and structured test cases; the writer does not do it for them.

## Coverage check against the closure table

When the PRD draft is finished, check every in-scope, `closed` requirement of the current `version` / `scope`, facet by facet as the reader sees it. Map each applicable facet separately to a PRD section anchor or acceptance scenario. Distinguish at least product behavior/final decision, rule/threshold, failure, cancel, rollback/recovery, compatibility, role/permission/security, dependency, and positive/negative/boundary acceptance. One requirement may have several rows. If any applicable facet has no place in the text, the PRD fails.

Turn the result into a derived index on the machine side that stores at least `requirement_id / source_field_or_subitem (or reader-facing facet) / PRD section anchor or acceptance scenario / closure_table_revision / coverage status`. An N/A must cite a valid not-applicable basis that already exists in the closure table; the index must not create an N/A of its own. The index only proves that the text covers the requirements. It is not a new source of facts, copies no field values or decision metadata, and does not go into the reader-facing text. Test semantics, layer and sufficiency of evidence are still judged by `testing-strategy` / `test-artifact-management`.

## Cold-reader retelling gate

When the text is finished and has been through `tighten-doc`, an independent retelling must be run on the final post-tighten candidate. The reviewer must have taken no part in drafting, must use a fresh context and may see only the PRD text: no closure table, Machine Spec, test evidence or background conversation. The author's self-review does not count.

The reviewer always retells:

- the product, users, problem, promised result and non-goals
- the modules or equivalent capabilities and how they relate
- the complete main chain and the key errors
- key rules, thresholds and when they apply
- roles, permissions and the security boundary
- key negative and boundary acceptance
- the scope and release boundary
- for a product with a UI or anything users can see, also what "Flow detail and prototype contract" above requires: the core roles, triggers, the chain from action to system response, state change and page feedback with the branches that apply, the information architecture, the relationships between core pages/surfaces, and the key page states

Save the retelling and the omissions. Any substantive omission or error fails the gate. After a change to the substance or structure of the text, the gate must be run again. After a failure, never publish or pass closeout.

When an agent, an LLM, RAG or automatic judgment is involved, the PRD also lists the minimal reference to the Agent/Machine Spec. Without a separate specification, never mark the work as ready for agent development.

## Splitting into layers must not lose content

The reader-facing text must not copy the machine register, the machine-side requirement inventory item by item, per-field closure metadata, data structure/field contracts, implementation contracts, evaluation plans, the full trace matrix, or technical evidence tables per requirement. These stay in the machine register, the Agent/Machine Spec or the test evidence. The reader-facing PRD must still describe the product modules and capabilities completely for its readers, and keeps only minimal references to the machine-side artifacts: name, link or location, version, owner. **Splitting into layers must never lose a closed product decision, key business rule, threshold, permission/security boundary, dependency or acceptance.**

A reference supports only provenance or technical detail. It never replaces product behavior, rules, thresholds, errors, permissions/security, scope or acceptance in the text. A reader who opens no reference must still understand all of these.
