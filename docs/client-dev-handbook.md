# Client development

> **When to come here**: you are writing an interface for the web, an app, a mini-program, a terminal, a desktop or a TV, refactoring a component or page, working out where design ends and coding begins, or deciding how to prove that something renders correctly.

## Which skill to use

| Skill | What it covers |
|---|---|
| [`web-react-dev`](../skills/web-react-dev/SKILL.md) | React on the web: components, routes, state, APIs and data, forms, browser behavior, usability, build and deploy, acceptance in the browser |
| [`app-cross-platform-dev`](../skills/app-cross-platform-dev/SKILL.md) | Flutter, React Native, native Android and iOS: navigation, state, offline use and cache, platform capabilities, build and release, acceptance on a device |
| [`miniapp-product-dev`](../skills/miniapp-product-dev/SKILL.md) | WeChat, Alipay, Douyin and Baidu mini-programs (Taro by default): page routes, login, payment, sharing, subscriptions, platform capabilities, review, release, acceptance in the developer tools or on a real device |
| [`terminal-cli-dev`](../skills/terminal-cli-dev/SKILL.md) | Command line, TUI, PTY, ANSI: layout, input, color, wrapping, selection, scrollback, usability, acceptance in a real terminal |

For a client written in TypeScript, also load [`typescript-dev`](../skills/typescript-dev/SKILL.md), which covers types, tsconfig and type checking.

**Other clients** have no skill here but still need an owner, meaning a skill or a set of project rules that says how to build and check them. Examples are Vue, Svelte, static or third-party web pages, Electron, desktop apps and TV apps.

1. Use the matching skill that the project has installed.
2. If none clearly fits, follow [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md): look in the README, CONTRIBUTING, the nearest AGENTS.md or CLAUDE.md, and the documents about the client, its styling and its design.
3. If you find nothing or cannot read the material, record `owner-lookup-unavailable` and do not claim completion. Never write `not-applicable` instead.

When one client runs inside another, such as a web page in an app, the content and the shell each get their own owner, record and binding member.

## Design or code

- **The design is not settled**: you still have to decide how the page looks or behaves or which states it has, or something looks off. Start with [`product-ui-ux-design`](../skills/product-ui-ux-design/SKILL.md); see the [UI/UX design handbook](uiux-design-handbook.md).
- **The design is settled and you need to code it**: Tailwind, a Flutter animation, calling an API from a mini-program, ANSI output in a terminal. Go to the matching client skill.

### Before and after you code visible UI

This applies even to work so narrow that it went straight to a client skill and never passed through `product-rd-workflow`.

1. **Before the first line of visible UI code**, read testing Phase 0 and the full design brief that applies, or the light record if the change is low-risk and only affects wording.
   Also before that line, each affected client, and each content or shell layer, first writes `client_entry` as [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md) describes. It names the rules that apply, by quote or ID, and what you decided because of them. It also names the target runtime, the commands you plan to use to run the client and capture the result, and the behavior that must stay the same.
2. After the real run it returns the complete canonical client member, which is its part of the shared delivery record:
   - the affected files and components, and the behavior that was preserved;
   - the immutable candidate binding, which identifies the exact content that ran (a commit or a content hash, not a branch, a tag or a version number), and the target it ran on;
   - the artifacts, and what you observed for each criterion;
   - the limits of coverage: which paths and states the run checked and which it did not, and any gaps;
   - the producer member and version it actually used: the backend, config, prompt or model behind what it shows.
3. In testing Phase 1, `testing-strategy` puts all the records together and judges whether the evidence is enough. Then the design owner gives the verdict.

When one client runs inside another, as with a WebView, a mini-program `web-view` or Electron, the record of one layer is not enough to close the work.

## Proof that it renders correctly

A visible UI change needs **evidence of what was rendered on its target** before you claim `complete` or a design is `accepted`. The evidence must be bound to the candidate, which means that it carries the immutable binding described above:

| Client | Evidence |
|---|---|
| Web | Browser screenshot, trace or check results, bound to the candidate, the route and the size of the viewport or container |
| App | Evidence from a run, bound to the candidate, the build target and the device or simulator |
| Mini-program | Evidence from the developer tools, a preview build or a real device, bound to the candidate and the target host |
| Terminal | Depends on what the program does (below) |
| Any other client | The owner records the bound candidate, the target runtime, the key states, and evidence of rendering and interaction that someone else can reproduce on that platform. If you have not found the owner, the work is blocked: do the search described above, and if it finds nothing, the work stays blocked |

For a terminal, what you need depends on what the program does:

- **It only prints text to stdout**: a PTY transcript or a snapshot of the cell buffer is enough.
- **It is interactive or controls the terminal** (raw mode, alt screen, cursor, focus, mouse, paste, selection, scrollback, resize, color): a text snapshot cannot prove that it works. You need **PTY lifecycle assertions, cleanup assertions and a smoke test in a real terminal**.

An automated test proves only what it actually checks. A build, a rendered DOM or a component snapshot does not replace a look at the visuals, hierarchy and density.

**If you hand over a branch, commit or draft MR before the runtime is available**, record what you tried, how it failed, what risk remains, the immutable candidate binding, the missing layer, its owner, the command to run and the next step. The state can then only be `pre-runtime-test-ready` or `blocked`. Do not write MR-ready, merge-ready or complete.

## Rules to follow

- **If a change renders nothing**, record `visible surface: no` and the reason. Typical cases are request plumbing, headers, telemetry, storage adapters and service clients. This holds only if nothing changes in what users see or in how they make decisions: layout, copy, states, interaction, navigation, component semantics, accessibility/focus/keyboard, and feedback or errors shown to users. If any of these changes, follow the delivery contract for visible UI.
- **If a change depends on the runtime**, a smoke test on the host must pass before the work is complete. This covers platform APIs, lifecycle, streaming, permissions, navigation semantics, storage or session recovery, and rendered state.
- **A local refactor** of one component, page, widget or terminal command goes to the matching client skill. Work in several stages goes to `product-rd-workflow`.
- **For a terminal embedded in a browser, app or mini-program**, two skills share the work. The host's skill covers embedding, permissions, lifecycle, packaging and release. `terminal-cli-dev` covers terminal rendering, input, PTY, ANSI, scrollback, selection and cleanup.

## Further reading

- The SKILL.md of the four skills above and the [UI/UX design handbook](uiux-design-handbook.md)
- [Writing tests and test cases](testing-handbook.md) · [delivering features and refactors](feature-delivery-handbook.md)
