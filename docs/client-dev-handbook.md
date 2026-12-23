# Client development (built-in owners and routing for other clients)

> Topic page: how to use the four built-in client owners, how to find the owner of any other rendered client, how clients divide the work with UI/UX design, and how to provide rendering evidence.
>
> **When to come here**: you are writing a Web / App / mini-program / terminal / desktop / TV interface, deciding what rendering evidence you need, dividing work with UI/UX, or refactoring a component or page.

## Four built-in skills, and other clients

| Skill | Scope |
|---|---|
| [`web-react-dev`](../skills/web-react-dev/SKILL.md) | React Web: components, routes, state, API/data, forms, browser behavior, usability, build/deploy, browser acceptance |
| [`app-cross-platform-dev`](../skills/app-cross-platform-dev/SKILL.md) | Flutter / React Native / native Android / iOS: navigation, state, offline/cache, platform capabilities, build/release, device acceptance |
| [`miniapp-product-dev`](../skills/miniapp-product-dev/SKILL.md) | WeChat / Alipay / Douyin / Baidu mini-programs (Taro by default): page routes, login, payment, sharing, subscriptions, platform capabilities, review, release, acceptance in developer tools or on a real device |
| [`terminal-cli-dev`](../skills/terminal-cli-dev/SKILL.md) | Command line / TUI / PTY / ANSI: layout, input, color, wrapping, selection, scrollback, usability, acceptance in a real terminal |

For a client written in TypeScript, [`typescript-dev`](../skills/typescript-dev/SKILL.md) also owns types, tsconfig and type checking; load it together with the skill in the table.

Vue, Svelte, static or vendor Web, Electron, desktop, TV shells and other clients still have an owner even though the table has no skill for them. Use the owner the project has installed. If there is no clear mapping, follow [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md): look in README/CONTRIBUTING, the nearest AGENTS/CLAUDE and the client/style/design documents. If you find nothing or cannot access the material, record `owner-lookup-unavailable`, which blocks any claim of completion; do not write `not-applicable`. In a composite host, the content layer and the shell layer each get their own owner, record and binding member.

## Dividing the work with UI/UX design

- **The design is not settled** (how to design the page, interaction, states, visuals, something looks off) → [`product-ui-ux-design`](../skills/product-ui-ux-design/SKILL.md) first; see the [UI/UX design handbook](uiux-design-handbook.md).
- **The design is settled and the question is about code** (how to write Tailwind, Flutter animation, a mini-program calling an API, ANSI rendering in a terminal) → the matching client skill.

> **Before the first line of visible UI code, take in the full brief that applies, or the light record for a low-risk copy-only change, and testing Phase 0.** Each affected client, and each content or host layer, first writes `client_entry` as [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md) describes: the quote or ID of the local rules and the implementation decisions, the target runtime, the commands planned for the real run and capture, and the behavior that must stay. After the real run it returns the complete canonical client member: affected files/components, preserved behavior, the immutable candidate binding, the run target, artifacts, observations per criterion, the limits of coverage, gaps, and the backend/config/prompt/model producer member/version it really used. Testing Phase 1 combines the set and judges sufficiency; then the design owner gives the verdict. Composite hosts such as WebView, mini-program `web-view` and Electron cannot be closed with the record of one client. This also applies to work so narrow that it went straight to a client skill and never entered product-rd-workflow.

## Rendering evidence (a hard line)

A visible UI change needs **rendering evidence** from its target before you claim `complete` or a design is `accepted`. If a branch, commit or draft MR is handed over while the runtime is not available, record the real attempts, the failure you saw, the residual risk, the immutable candidate binding, the missing layer, the owner, the command and the next step. The state can then only be `pre-runtime-test-ready` or `blocked`; do not write MR-ready, merge-ready or complete:

| Client | Evidence |
|---|---|
| Web | Browser screenshot / trace / check results bound to the candidate, the route and the size |
| App | Evidence from a run bound to the candidate, the build target and the device or simulator |
| Mini-program | Evidence from developer tools / a preview build / a real device, bound to the candidate and the target host |
| Terminal | Two grades by risk (below) |
| Other Web, desktop, TV or other clients | The real owner records the bound candidate, the target runtime, the key states, and rendering/interaction evidence that can be checked again on that platform; without an owner mapping, block first and complete the fail-closed lookup |

Terminal evidence has two grades by risk:

- **Output only** (just prints text to stdout): a PTY transcript or a cell-buffer snapshot is enough.
- **Interactive / control state** (raw mode, alt screen, cursor, focus, mouse, paste, selection, scrollback, resize, color): a string snapshot cannot prove it; you need **PTY lifecycle assertions + cleanup assertions + a smoke test in a real terminal**.

An automated test proves only the oracle it really runs. A build, the presence of DOM or a component snapshot cannot replace a judgment of visuals, hierarchy or density. A visible change needs rendering evidence from the target surface, and the design owner gives the verdict on the bound candidate.

## Key discipline

- **A change that renders nothing** (request plumbing, headers, telemetry, storage adapters, service clients, and no change to the rendered experience or the user's decision flow: layout, copy, states, interaction, navigation, component semantics, accessibility/focus/keyboard, and user feedback or errors all stay the same) → record `visible surface: no` + the reason explicitly. If any one of these changes, follow the visible UI delivery contract.
- **A change that depends on the runtime** (platform APIs, lifecycle, streaming, permissions, navigation semantics, storage/session recovery, rendered state) → the host smoke is blocking.
- **A local refactor** (this component / page / widget / terminal command) goes to the matching client skill; a delivery in several stages goes to `product-rd-workflow`.
- An embedded terminal (in a browser, native app or mini-program): the host stack skill owns embedding / permissions / lifecycle / packaging / release, and `terminal-cli-dev` owns terminal rendering / input / PTY / ANSI / scrollback / selection / cleanup.

## Further reading

- The SKILL.md of the four skills (above) + the [UI/UX design handbook](uiux-design-handbook.md)
- [Writing tests and test cases](testing-handbook.md) · [building a requirement, adding a feature, refactoring](feature-delivery-handbook.md)
