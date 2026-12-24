# UI/UX design

> **When to come here**: you are designing a page or an interaction, reviewing a design or deciding whether to accept it, or working on empty, loading and error states. Start with [`product-ui-ux-design`](../skills/product-ui-ux-design/SKILL.md).
>
> That skill makes the design **decisions**: layout, interaction, behavior, psychology, visuals, states, usability and consistency with the design system. The details of coding and testing belong to other skills.

## When to use it

- You are not sure how a page should look or an interaction should work, or a page looks off or feels wrong to use.
- You are reviewing or accepting a design, designing an empty state, or wording an error that users will see.
- Someone describes a visible interface, a user flow or a problem with how something looks or feels. Use the skill without being asked.

**If the design is settled and only the implementation is left**, the matching client skill implements it, and the design is not reopened. If users can notice the change in the running product, on the screen, with a keyboard or screen reader, or in command-line output, you still record where the design comes from, whether the result matches it or where it differs, which test layers you chose, and the evidence from the client. See the [client development handbook](client-dev-handbook.md).

## Who does what

| Who | What they are responsible for |
|---|---|
| `product-ui-ux-design` | How people interact with the product, how information is organized, visual hierarchy, a complete set of states, usability and design acceptance. It also covers what is specific to web, mobile apps, mini-programs, desktop and terminal, and to certain kinds of work, such as analytics, permissions or creating content |
| `testing-strategy` | In Phase 0, before implementation, chooses for each criterion where to test it, with which case, and how to tell right from wrong. In Phase 1, after the real runs, judges the result for each criterion and whether the evidence is enough |
| The owner of any backend, configuration, content, prompt or model that changed, or whose output you rely on when you claim that the change works (a *producer*) | Records its own version, its environment, and what its API, events, logs or output showed |
| The four client skills | Code and evidence of what is rendered, for React on the web, apps, mini-programs, and terminal/CLI/TUI |
| The owner of any other client, such as other web stacks, Electron, desktop or TV | The same, using the skill or rules that the project has installed for it (its *owner*). If it is unclear which that is, look up the project's conventions as the delivery contract describes. If that does not settle it, the work stays blocked |
| Both layers of a client that runs inside another | The content and the shell each return their own code and evidence. You cannot merge them into one client member: each layer gets its own entry in the shared record |

A component library gives you parts and limits what you can build with them. Using one does not guarantee a good hierarchy, complete states, accessibility, a design that adapts to different screens, text sizes and input methods, or a good visual direction.

## Which page of the skill to load

[`SKILL.md`](../skills/product-ui-ux-design/SKILL.md) is short on purpose. It covers who owns what, the main design judgments, the five steps, the hard rules and links to the rest.

- **For any change that users can notice in the running product**, load [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md) directly.
- **Only when you have to combine** delivery depth, kinds of work, platforms, risks or evidence, load [`design-execution-checklist.md`](../skills/product-ui-ux-design/references/design-execution-checklist.md).
- **If you already know which reference you need**, such as one source or one theory, go straight to it.

Do not simply pick the one profile that looks closest. First choose one delivery depth: a change of wording only, a narrow visible change, a new or reshaped screen, or a systemic redesign. Then add every kind of work and every risk that applies; one never cancels another. Each of these has its own entry point: design to code, design reviews, evidence from sources or code, named versions, several projects on one stack, work across stacks or clients inside other clients, empty/error/loading states with acceptance by screenshot, and general surfaces or loops.

### What the tests of this skill prove

Focused tests check the path from the entry to the router, that the relative paths in the references really resolve, that `client_entry` is written before the client's first implementation edit and the full return follows, and that producers only point to the canonical universe/status. The last point means that the skills for backends and models refer to the contract for how to classify consumers and for the final states, and define no rules of their own for either. The tests also break the skill on purpose: they narrow a trigger, break a link, delete a field, or add a separate rule about states again. That catches the case where a file still exists but nothing leads to it.

They do not prove that every way of asking for design work triggers the skill, or that real designs got better. If you compare two versions of the skill, let each version load its pages for each task through its real triggers. If every task gets the same fixed bundle of pages, some tasks load too little and others too much, and the comparison is distorted.

## The delivery record

### Which changes need one

Every change that users can notice in the running product follows [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md) and has one delivery record, which all its owners share:

- **Changes in the client**: layout, copy, states, interaction, navigation, component semantics, theme and tokens, accessibility. This holds for the web, apps, mini-programs, plain command-line output and help, full-screen terminal programs and every other client.
- **Changes behind the client**, for example in a backend, a configuration, content, a prompt or a model, to a string, an API, event or schema, an enum, a state or progress value, a permission or capability, a default, or the shape of a result.

You may skip the contract for a change behind the client only if you do both of these:

1. Prove the full list of consumers from a manifest, a contract, build or release targets, or a repository inventory. A search that finds nothing in the current repository proves nothing.
2. Check each consumer and confirm that the change does not alter what any client shows, or which actions and decisions it offers.

If you cannot make the list complete, or cannot check one of the consumers on it, record `unknown-consumers`.

When one client runs inside another, as with a WebView, a mini-program `web-view` or Electron, set up owners, records and bindings for both the content and the shell. A browser screenshot of one layer cannot stand in for the other.

### The five steps

Every record in these steps names exactly what it covers. That reference is its *binding*, and [only some references qualify](#what-counts-as-a-binding).

```mermaid
flowchart LR
  D["1 Design brief<br/>user task, risk, structure, states and how they adapt, criteria you can observe"] --> T0["2 Testing Phase 0<br/>where to test each criterion, how to tell right from wrong, which test must fail first, gaps"]
  T0 --> C["3 Build and run<br/>producers hand over, then each client is implemented and really run, every layer included"]
  C --> T1["4 Testing Phase 1<br/>all records together: a result per criterion, and whether the evidence is enough"]
  T1 --> V["5 Design verdict<br/>per criterion, for exactly these versions"]
```

**1. The design owner writes first and does not wait for a "final checkpoint".** Before you change a design file, UI copy, a visual rule, design system guidance or the acceptance conditions for code, or approve such a change, write down an analysis that others can check. You need the full brief for a new screen, for work on several clients, for a change to behavior or accessibility, for high risk, for a branch or MR, and for a design that an implementation will follow. In it, `product-ui-ux-design` describes:

- the users and their tasks, how dense the interface should be, and what happens if something goes wrong;
- how the information is organized and what the components mean;
- every state and how each one adapts, for example to the size of the screen or window, larger text, other languages, touch or keyboard input, and the orientation of the device;
- which behavior stays, and what kind of change this is;
- the expected behavior, interaction and visual results, each with an ID and the consequence if it fails.

It leaves the choice of verifiers, test layers and oracles (how a test tells right from wrong) to Phase 0.

**2. Testing chooses the layers before implementation.** In Phase 0, `testing-strategy` names, for each criterion, the assertion layer (the kind of test that checks it), the render layer (where it has to be seen on screen), the cases, the oracles, the commands and targets, and the gaps.

**3. Each layer that produces or displays something records its own run once.** Everyone else refers to that record instead of copying it.

- A backend, config, prompt or model that changed, or whose output you rely on, records its exact version, its commands and environment, and what its API, events, logs or output showed.
- For React and other web pages, cross-platform and native apps, mini-programs, plain command-line and terminal programs, desktop and TV, the owner of that client records what was displayed.
- For a client inside another, write one entry per layer, each with its own key, and name the producer member and version it actually ran against.
- If no installed owner covers a layer, first record the runtime or framework and why no installed owner applies. Then look in the README, CONTRIBUTING, the nearest AGENTS.md or CLAUDE.md, and the documents about the client, its styling and its design. If you could not finish the search, write `owner-lookup-unavailable`, never `no-installed-owner`.

**4. Testing judges the evidence after the real runs.** Phase 1 references the complete `design/test/producer/client-record set` and `candidate-binding set`. It adds and binds only the runs and artifacts that testing owns, checks which producer version the client actually used, maps the results to the criteria, and gives `sufficient`, `insufficient` or `blocked`. If the design brief, a criterion, a source, the test harness, an oracle, a producer or a client changes later, the evidence that depends on it is no longer valid. Splitting testing into two passes keeps design and testing from waiting for each other, and nobody copies another owner's results.

**5. The design owner closes the record.** Mark each criterion `pass`, `fail`, `blocked` or `not-applicable`, then give the verdict and the next state from the table in the contract.

- Only these can be final: `accepted + complete`, `rejected + design-rejected`, `pending + pre-runtime-test-ready|blocked` and `candidate + blocked`.
- `accepted + complete` also requires that the bound Phase 1 is explicitly `sufficient` with no required evidence gap, and that records, bindings and the versions that actually ran are complete for all four kinds: design, test, producer and client. A design verdict cannot override `insufficient` or `blocked`.
- Authors may accept their own work only when the change is low-risk and every criterion can be checked without judgment. It must also be one of three kinds: a change of wording only, a narrow visible change, or a change that makes something match its current source. If it was rejected before for `design-judgment` or `mixed`, or if anything else needs judgment, the user or an independent design owner decides.

### What counts as a binding

A binding is one of these:

- a full commit or tree SHA;
- the SHA-256 of an artifact; or
- if the run used anything that is not in the commit, a `dirty-bundle-v1` binding: the full base SHA, plus a digest of the binary diff of tracked files and, in sorted order, the path/mode/type/content of every untracked file and of every ignored file that affects the result.

Anything outside the checkout that affects the run, such as a harness, config or fixture, needs its own `artifact-sha256` entry for its exact bytes. A branch name, a shortened SHA, an empty digest, a path whose content can change, or uncommitted work labeled as a commit afterwards is not a binding.

## Start from a baseline

For a new screen, a major change, a systematic redesign or a change in behavior, first save a baseline that can prove you wrong. For behavior, that is preferably an assertion that fails before the change. For a purely visual judgment, use a "before" image or file that others can open, plus the criterion you are aiming for. Do not invent a failing unit test for it.

In a redesign of several screens, even when you do them one after another, handle **each screen completely**: work out its information structure, behavior, states and evidence again. One shared brief may cover only the sources and tokens. Later screens must not simply be reskinned.

If the work goes onto a branch or into a delivery, the record must also be in a durable file that others can check.

## When only the wording changes

You may take a lighter path **only if** the text stays in the same component, place or output field, and the change does not touch conditional logic, hierarchy, states, interaction, navigation or semantics.

- **Record** the text before and after, what it means and what could go wrong, who consumes it, proof of what did not change, the design and test owners, and the owner of every producer that changed and every client affected. Add criteria for the accessible name, localization, and how much space the text takes or a preview on the target.
- **Testing** still gives a light Phase 0. Producers and clients still return their own bound records, clients name the producer member and version they actually ran against, and Phase 1 references the complete set.
- **Errors, authentication, amounts, destructive actions, permissions, legal compliance and AI disclosure** still take the full contract.

If the design was rejected before, the reason decides:

- `deterministic-conformance` means that it failed a criterion that can be checked without judgment. If that was the only reason, you can fix the wording for the failed criterion on the light path, then bind and run it again.
- `design-judgment` means that the design itself was judged not good enough, and `mixed` means both. Small patches cannot turn either into a pass.

## When something is missing

- **Required evidence from a run is missing.** The state can only be `pre-runtime-test-ready` or `blocked`. A user can accept a handoff only after seeing, in the current conversation, what risk remains for this specific change, and explicitly accepting the gap. Even then the work is not `complete`. Silence is not acceptance.
- **You notice after the first edit that there is no record.** Stop and record a process defect. Rebuild the record from evidence that is older than the change, and check the whole existing diff against Phase 0 and the client's rules. A brief written afterwards to fit the code does not repair the record.
- **You find a defect.** Look for others of the same kind wherever the same component or pattern is used, and in all its states. Text defects can be found with a search. Defects in rendering, such as overflow, clipping, wrong paint order, or a wrong size or position in one state, cannot be ruled out that way: render all of those places and states again.

## Rules to follow

- **Design every state**: empty, loading, error, success and every other end state, not only the case where everything works. For a high-risk flow, also use `state_matrix` and `behavior_contract`, two parts of the delivery contract, to add outcomes that are uncertain, recovery, and protection against repeated submission. Users must be able to tell whether the action really happened, whether they can safely try again, and which identifier to give support if something goes wrong.
- **If you are unsure but can change it later, decide anyway.** For a size, a threshold, an order or an interaction rule, choose a provisional value or range that can be tested. Write down what evidence would overturn it and what you would do instead. Pause only if the choice cannot be undone, has serious consequences or needs an authority you do not have. A placeholder is not a design.
- **When sources disagree, settle it for each property and each state.** Put the exact revision, value and status from Figma, the production component API, tokens, stories and tests in one table. For each row, mark which source decides, what is still unknown and who will verify it. A schema without values does not settle a conflict, and neither does "the latest wins".
- **A workspace is not a marketing page.** Screens for operations, administration, moderation or AI review must not use a marketing hero, decorative gradients, a huge empty illustration, showy visuals, or a large empty area at the top that pushes the real task below an irrelevant dashboard. The default is a focused place to work. If the main task really is a showcase or marketing, classify the screen differently instead of loosening this rule. How dense it should be still depends on the task and on what the rendered result shows.
- **An error message that users see is part of the product.** Decide its wording and how the user can recover.
- **Accept a design on evidence from the real target.** An automated check can settle a visual criterion that it actually tests. It says nothing about the overall hierarchy, density or quality of interaction. Return evidence as the [client development handbook](client-dev-handbook.md) describes.
- **When a user questions the quality of the UI, look at the evidence again. Do not dismiss it as "taste".** Record what exactly they saw, how it affects the task and which criterion it concerns. If the evidence confirms a defect, fix it. If goals or directions conflict, show the difference and let the user or design owner decide. Then send any lasting lesson to `skill-extraction-workflow`.

## Further reading

- [The `product-ui-ux-design` skill](../skills/product-ui-ux-design/SKILL.md)
- [Client development](client-dev-handbook.md) · [delivering features and refactors](feature-delivery-handbook.md)
