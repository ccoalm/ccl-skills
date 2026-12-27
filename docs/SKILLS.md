# All skills

This page lists every skill of this repository. The order follows the work: from the requirements to a running service. Each entry says what the skill is for, and which one to use instead if it does not fit.

The word after each name says how the agent finds the skill:

- `entry`: the routing rules name it. The agent gets these rules at the start of every session, from [`session-start.md`](../agent-context/session-start.md).
- `leaf`: the agent finds it by its `description`, which the tool shows in its list of skills, or another skill passes work to it. You can also name it yourself, as many people do with `release-coordination`. The routing rules can still mention such a skill. For example, they say that every change starts with `worktree-isolation`. That is a step before the work, not a kind of task for which they choose the skill.

**Why do the routing rules not name every skill?** The agent reads them in every session, so each line takes up space there every time. We measured whether seven of the other skills would be found more often if the rules named them: in 22 real requests, this did not help once. If you want to add a skill to the rules, measure it first, with [`eval-routing-bank.rb --with-bootstrap`](../skills/skill-extraction-workflow/references/eval-routing.md).

`check-ccl-skills.sh` compares this list with the folder `skills/` and with the routing rules, so no skill is missing here. This is the only list of all skills in the repository, and it should stay the only one. The trigger phrases and the steps are in the `SKILL.md` of each skill.

## Requirements

- `product-rd-workflow` `entry` — Use for: everything that needs more than one step to deliver: a new feature or requirement, a refactoring in several stages, starting again from scratch, a technical solution, a choice between solutions or technologies, an estimate of feasibility or effort, an assessment of a project, or a correction of what a spec or PRD says. It passes the work to the skills for design, architecture, code, tests and release, and checks at each step whether the next one may start.
  - Not for: one bug, or a small fix in one language → `defect-diagnosis`; only the risk and the checks it needs → `feature-risk-router`; only one document about requirements → one of the four skills below.
- `requirement-intent` `entry` — Use for: finding out what a requirement is really for: the purpose, the users, how you recognize success, how the users get there, what is not a goal, the acceptance criteria, the questions to ask, and the decisions that are still open.
  - Not for: how things work today → `requirement-baseline`; what belongs to this change and what stays as it is → `requirement-scope`; writing the PRD → `requirement-doc-writer`; an interview that challenges your plan, one question at a time → `grill-me`; a spec or PRD that says something wrong, or the plan for building it → `product-rd-workflow`.
- `requirement-baseline` `entry` — Use for: describing how things work today: what exists, what the exceptions are, where each fact comes from and how old it is, and what is missing or contradicts itself. Statements about the code name the commit that they were checked in.
  - Not for: what the requirement is for → `requirement-intent`; what to change now → `requirement-scope`; whether something is turned on in production → `platform-observability`; how good the code or a project is → `product-rd-workflow`, together with the skill for the language; the cause of a bug → `defect-diagnosis`.
- `requirement-scope` `entry` — Use for: where a change begins and ends, once its direction is clear: what is in and what is out, what it touches and depends on, the first version and the ones after it, how much time it is worth and what to cut, and the acceptance criteria of each version.
  - Not for: a direction that is still open → `requirement-intent`; how things work today → `requirement-baseline`; the risk and the checks it needs → `feature-risk-router`; the plan for building and releasing it → `product-rd-workflow`; what to test → `testing-strategy`.
- `requirement-doc-writer` `entry` — Use for: writing the PRD or another requirements document for people, once every open question about the requirements is settled.
  - Not for: a requirement that is not clear yet → `requirement-intent`; missing facts → `requirement-baseline`; an open scope, or a decision that is still open → `requirement-scope`; only better wording → `tighten-doc`.

## Design

- `product-ui-ux-design` `entry` — Use for: how a page looks and how it works: layout, visual hierarchy, empty states and error messages, accessibility, consistency with the design system, and the review and acceptance of a design.
  - Not for: building an interface that is already decided → the skill for your client: `web-react-dev`, `app-cross-platform-dev`, `miniapp-product-dev` or `terminal-cli-dev`; a change that users cannot see → `product-rd-workflow`, which notes the reason in the plan.

## Architecture

- `software-architecture` `entry` — Use for: the architecture of a backend, a command-line tool or the host process of a desktop application in Go, Python, Node.js or several languages: where modules, services and packages begin and end, their APIs and contracts, who owns which data, what runs asynchronously, reliability and security, several tenants in one system, events, queues and data platforms, the choice of a platform, and the layers inside a service.
  - Not for: writing the code, or refactoring one place → `go-microservice-dev`, `python-service-dev` or `nodejs-service-dev`; a change of the architecture in several stages, repositories or modules → `product-rd-workflow`; a technical solution → also `product-rd-workflow`, which loads this skill before it writes anything.

## Code

- `go-microservice-dev` `leaf` — Use for: services and command-line tools in Go: interface definitions, dependency injection, data access, caches, queues, configuration, generated code, and unit tests.
  - Not for: where a service begins and ends → `software-architecture`; a failure that has to be reproduced and located first → `defect-diagnosis`.
- `python-service-dev` `leaf` — Use for: APIs, workers and command-line tools in Python: models, tasks, migrations, queues, configuration, clients, and unit tests.
  - Not for: the layers and boundaries → `software-architecture`; a failure that has to be reproduced and located first → `defect-diagnosis`.
- `nodejs-service-dev` `leaf` — Use for: services, workers, command-line tools and the main process of desktop applications in Node.js: HTTP and RPC handlers, configuration at run time, modules and how TypeScript is run, starting, canceling and shutting down, and what is special about tests in Node.js.
  - Not for: the architecture and the boundaries of a service → `software-architecture`; a delivery in several stages → `product-rd-workflow`; a failure that has to be reproduced and located first → `defect-diagnosis`; which kinds of tests you need → `testing-strategy`; types and `tsconfig` → `typescript-dev`, together with this skill.
- `typescript-dev` `leaf` — Use for: the language and the compiler, wherever the code runs: types, `tsconfig`, turning on `strict`, module resolution, types for ESM and CJS, declaration files, project references, type checks in CI, tests for types, new compiler versions, and safe types for data that comes from outside. Load it together with the skill for the runtime.
  - Not for: services in Node.js → `nodejs-service-dev`; React components → `web-react-dev`; mobile apps → `app-cross-platform-dev`; mini-programs → `miniapp-product-dev`; the reason why a type check fails → `defect-diagnosis`; which tests and checks you need → `testing-strategy`; the boundaries of packages → `software-architecture`.
- `web-react-dev` `leaf` — Use for: React on the web: components, routing, state, loading data, forms, the behavior of browsers, building and deploying, and checking the page in a real browser.
  - Not for: an interface whose look is still open → `product-ui-ux-design`; mini-programs → `miniapp-product-dev`; mobile apps → `app-cross-platform-dev`.
- `app-cross-platform-dev` `leaf` — Use for: mobile apps in Flutter, React Native, or native Android and iOS: screens, navigation, state, working offline, device features such as the camera, building and publishing, and tests on a real device.
  - Not for: mini-programs → `miniapp-product-dev`; React on the web → `web-react-dev`; design decisions → `product-ui-ux-design`.
- `miniapp-product-dev` `leaf` — Use for: mini-programs, that is, small apps that run inside WeChat, Alipay or Douyin: pages, state, login, sharing, what the platform offers, submitting the app for the platform's review, and tests on a real device.
  - Not for: React on the web → `web-react-dev`; mobile apps → `app-cross-platform-dev`.
- `terminal-cli-dev` `leaf` — Use for: how a command-line tool or a TUI looks and feels: layout, input, colors, scrolling, selection. It also decides about commands, subcommands, options and help text, even for a plain command without an interface of its own.
  - Not for: the code inside a command-line tool → `go-microservice-dev`, `python-service-dev` or `nodejs-service-dev`.
- `llm-inference-integration` `leaf` — Use for: language models in a product: prompts, RAG, agents and tool calls, the choice of a model, streaming, evaluation, replay and shadow traffic, the cost of tokens, batch jobs, and what an agent may do while it runs.
  - Not for: giving parts of your work to coding agents → `multi-agent-delegation`; what to measure in an inference service → `platform-observability`.

## Tests

- `testing-strategy` `entry` — Use for: how to test something: a test plan, which kinds of tests you need, writing tests, mocks, regression tests, checks in CI, and evidence that something works.
  - Not for: a document with test cases, or a report of the test results → `test-artifact-management`; a test that is already decided and only has to be written in one language → the skill for that language.
- `test-artifact-management` `entry` — Use for: documents with test cases: writing them, deriving them from requirements or code, and keeping them up to date until they are retired. It also makes a report of the test results as one HTML file.
  - Not for: tests that run, and their coverage → `testing-strategy`; the delivery of a whole feature → `product-rd-workflow`.
- `defect-diagnosis` `entry` — Use for: bugs, errors, failing tests and problems in production: reproduce them, find the cause, and prove that the fix works.
  - Not for: a fix that changes a check that other work relies on, or contracts, states, versions or releases across several repositories → `product-rd-workflow`, which classifies it first; a kind of test that is missing → `testing-strategy`.

## Reviews

- `code-review` `leaf` — Use for: a review by another model: a second opinion on a change that is written, code or a plan, or an attempt to break it. It uses a tool that is installed, such as Claude, Codex, Gemini, Kimi or OpenCode, and whose model is not from the same family as the one that wrote the change.
  - Not for: questions to you about an idea or a plan, one at a time → `grill-me`; which checks a change needs → `feature-risk-router`.
- `grill-me` `entry` — Use for: hard questions about a solution, a design, an API, a data model or an idea before you build it, one at a time.
  - Not for: a review of something that is written → `code-review`; writing the plan, or the whole delivery → `product-rd-workflow`; questions that make a requirement clear → `requirement-intent`.
- `feature-risk-router` `entry` — Use for: how risky a change is, whether it needs a gradual rollout, and which checks it needs. It also decides whether it needs a review by two people, a review of the architecture or the security, or a threat model.
  - Not for: doing the review → `code-review`; which kinds of tests you need → `testing-strategy`; what kind of work this is and which stages it has → `product-rd-workflow`.
- `multi-perspective-research` `entry` — Use for: research on a topic, a product, a company or a market, also before you write about it. It collects several points of view, shows where they contradict each other, sums them up in a short brief, and checks this brief against its sources.
  - Not for: a single fact, which you can simply look up; a choice between named candidates, or whether something is feasible → `product-rd-workflow`; questions about a solution that you already have → `grill-me`.

## Releases

- `release-coordination` `leaf` — Use for: carrying out a release: what is in it, the merge to main, the tag, the build for production, the evidence from the pipelines, watching it afterwards, and resetting the development and test branches.
  - Not for: how builds, environments, gradual rollouts or rollbacks work in general → `platform-release-engineering`; writing a launch document → `release-doc-writer`.
- `release-doc-writer` `leaf` — Use for: documents for a test handoff or a launch: writing them, completing them, and checking what they say against Git, the configuration, the deployment and the test results.
  - Not for: carrying out the release, allowing a merge or changing production → `release-coordination`; only better wording → `tighten-doc`.
- `platform-release-engineering` `leaf` — Use for: how to release a change safely, and how to take it back: gradual rollouts, environments, approvals, rollbacks, secrets, configuration, and the systems that control all this.
  - Not for: what is in one release and who allows its merge → `release-coordination`; what to measure during a rollout → `platform-observability`.

## Operations

- `platform-observability` `leaf` — Use for: logs, metrics and traces of services, and how they fit together, whether a feature flag or a setting is turned on in production, dashboards, alerts, who is on call and what they do, and targets for reliability (SLOs) with their error budgets.
  - Not for: service mesh, routing and mTLS → `platform-service-connectivity`; watching a release, its checks and its rollback → `platform-release-engineering`; the layers inside a service → `software-architecture`.
- `platform-service-connectivity` `leaf` — Use for: how a request gets from one service to another, also across environments: service discovery, service mesh, mTLS, retries, timeouts, circuit breakers, and test lanes, which send marked requests to a version under test.
  - Not for: what to watch once the request has arrived → `platform-observability`; how a release is rolled out → `platform-release-engineering`.

## At every stage

- `skill-extraction-workflow` `entry` — Use for: learning from finished work: a retrospective, a lesson that should become part of a skill, a skill that did not work, an audit of a repository with skills, a comparison with other skill packs, an old installed skill that the tool uses in place of the new one, and the OpenCode settings and commands of this repository.
  - Not for: a normal correction of a bug, a test or a review → the skill that you are working with; a document that should read better → `tighten-doc`.
- `worktree-isolation` `leaf` — Use for: a branch and a worktree of your own before any change to code, never on main. After the merge, it cleans up the worktree and the branches. It also has the rules for who may merge.
  - Not for: starting again from scratch, or throwing the old code away → `product-rd-workflow` first, and then this skill for the new worktree.
- `multi-agent-delegation` `leaf` — Use for: giving parts of your work to several coding agents: splitting it into parts that do not depend on each other, saying what each agent may read and change, and checking what comes back.
  - Not for: agents that are part of a product, with their tools, sessions and protection → `llm-inference-integration`; one small change on your own machine, which you simply make.
- `agents-file-coverage-gate` `leaf` — Use for: finding folders with source code that have no `AGENTS.md`, the file with the rules for agents in that folder, creating drafts for them, and checking this in CI.
  - Not for: when to change such a file, and what belongs in which one → `product-rd-workflow`; the tools of an agent in a product, their input and output → `llm-inference-integration`.
- `tighten-doc` `entry` — Use for: the last step for every document: better wording, shorter, a clearer order, without the typical tone of AI, and without losing a decision or a comment. It also writes documents that belong to no other skill, such as a note for your colleagues.
  - Not for: a document whose content is still open → first the skill for that content: `product-rd-workflow` for a spec, a PRD, a standard or a technical solution, `software-architecture` for an architecture document, `release-doc-writer` for a release document, `test-artifact-management` for test cases, `skill-extraction-workflow` for a retrospective. Then come back here for the last step.
