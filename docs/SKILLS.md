# Skills catalog

This is the **only authoritative catalog** of the skills in this repository, and it covers everything in `skills/`. The README and `agent-context/` both point here and keep no list of their own.

Skills are grouped in **delivery order**, because someone looking for a skill knows which step of the delivery they are at, not which abstract category the skill belongs to. Each entry has two lines: **when to use it**, and **when not to, and what to use instead**.

You can **check each mark against the repository**:

- `entry`: the always-loaded layer, `agent-context/session-start.md`, says when to route a request to it. Every session on every host loads that layer, so its byte budget allows no net growth.
- `leaf`: the entry routing table does not mention when to use it. Agents reach it through its `description` in the host's skill list, or when an owner skill hands work to it. **You can still call it directly**, as people often do with `release-coordination`. The always-loaded layer can still set rules for it: `worktree-isolation` and `multi-agent-delegation` are both under hard rules there. Those rules say **what must be done before work starts**, not where to send a request.

Why not put more skills into the always-loaded layer? We measured it. With `eval-routing-bank.rb --with-bootstrap`, we ran an A/B on 22 real cases for 7 skills outside that layer. With the full skill list the score stayed at 19/22; with each description cut to 250 characters it went from 20/21 to 21/22. **Adding the always-loaded layer did not fix a single additional case.** So before you claim that a skill must be in that layer, measure the gain with that flag. Only then spend the bytes.

For trigger phrases and execution details, read each skill's `description` and `SKILL.md`; they are not copied here.

## Requirements

- `product-rd-workflow` `entry` — Use for: adding a feature, a new requirement, a multi-stage refactor, starting over from scratch, a technical solution, comparing solutions, feasibility and effort estimates, technology selection, project analysis, and correcting wrong substance in a spec, PRD or requirement document. It is the end-to-end delivery router: it hands work to design, architecture, implementation, testing and release, and it holds the lifecycle gates.
  - Not for: a single bug or a narrow fix in one stack → `defect-diagnosis`; only a risk level and a gate list → `feature-risk-router`; only one requirement document → the other four narrow owners in this group.
- `requirement-intent` `entry` — Use for: a deliverable that answers "what does this requirement really want": intent, target users, success criteria, user paths, non-goals **at the intent level**, acceptance points per feature, a pool of probing questions, and a backlog of decisions to close.
  - Not for: an inventory of the current state → `requirement-baseline`; the boundary of a change, including the **change-level** "what we leave alone this round" → `requirement-scope`; a written PRD → `requirement-doc-writer`; a pressure interview with one question at a time → `grill-me`; correcting an existing spec or PRD whose substance is wrong (not clarifying it), or moving into multi-stage delivery and an implementation plan → `product-rd-workflow`.
- `requirement-baseline` `entry` — Use for: a deliverable that is **the inventory of the current state itself**: how things work now, which capabilities and exceptions exist, where each fact comes from and how fresh it is, gaps and conflicts. It includes evidence of what the code does now, pinned to a commit.
  - Not for: "what does it really want" → `requirement-intent`; what to change this round → `requirement-scope`; whether something is already enabled in production → `platform-observability`; judging the quality of code or a project → `product-rd-workflow` plus the matching stack skill; finding the root cause of a bug → `defect-diagnosis`.
- `requirement-scope` `entry` — Use for: a deliverable that is **the boundary of a change**: what is in and out of scope, affected objects, dependencies, the MVP and later slices, the appetite and what to cut, and the acceptance scope of each slice. The direction must already be decided.
  - Not for: a direction that is not decided yet → `requirement-intent`; an inventory of the current state → `requirement-baseline`; the risk level and required gates → `feature-risk-router`; implementation and release plans → `product-rd-workflow`; test scope → `testing-strategy`.
- `requirement-doc-writer` `entry` — Use for: assembling closed requirements into a PRD, requirement document or requirement statement for people to read, once the lifecycle has judged them PRD Ready.
  - Not for: a requirement that is still unclear → `requirement-intent`; missing facts → `requirement-baseline`; scope or decisions still open → `requirement-scope`; polishing only → `tighten-doc`.

## Design

- `product-ui-ux-design` `entry` — Use for: how a page should look, how an interaction should work, design walkthroughs and acceptance, empty states and error messages, information hierarchy, accessibility, and design system consistency.
  - Not for: building an interface that is already settled → the matching client skill (`web-react-dev` / `app-cross-platform-dev` / `miniapp-product-dev` / `terminal-cli-dev`); a change that alters no visible interface → record `visible surface: no` and go through `product-rd-workflow`.

## Architecture

- `software-architecture` `entry` — Use for: Go, Python, Node.js/TypeScript or cross-stack backends: service and package boundaries, RPC/API and IDL contracts, data ownership, async and task boundaries, reliability and security invariants, multi-tenant isolation, event-driven, message-queue and data platform architecture, platform selection, and runtime layering.
  - Not for: writing implementation code or a local refactor → `go-microservice-dev` / `python-service-dev` / `nodejs-service-dev`; delivering a multi-stage architecture change across repositories or modules → `product-rd-workflow`; a request for a technical solution also enters through `product-rd-workflow`, which loads this skill before drafting.

## Implementation

- `go-microservice-dev` `leaf` — Use for: writing or changing Go services, IDL, DI, DAL, caches, MQ, configuration, code generation and focused tests, and Go command-line tools.
  - Not for: settling architecture boundaries first → `software-architecture`; reproducing and locating a failure first → `defect-diagnosis`.
- `python-service-dev` `leaf` — Use for: writing or changing Python APIs, models, tasks, migrations, queues, configuration, clients and focused tests, and Python command-line tools.
  - Not for: settling layers and boundaries first → `software-architecture`; reproducing and locating a failure first → `defect-diagnosis`.
- `nodejs-service-dev` `leaf` — Use for: writing or changing Node.js services, HTTP/RPC handlers, workers and jobs, runtime configuration, Node modules and how TS is executed, async lifecycles, Node command-line tools, and test mechanics specific to Node.
  - Not for: settling architecture and service boundaries first → `software-architecture`; multi-stage delivery → `product-rd-workflow`; reproducing and locating a failure first → `defect-diagnosis`; choosing test layers and a coverage strategy first → `testing-strategy`; TS types, tsconfig and type-check gates → `typescript-dev` (load it together with this skill).
- `typescript-dev` `leaf` — Use for: the TypeScript language and compiler layer on any runtime: type design, tsconfig and strict migration, module resolution and ESM/CJS types, declaration files and publishing library types, project references, type-check and typed lint gates, type tests, compiler upgrades, and the type boundary for external input. Load it together with the runtime skill.
  - Not for: the Node runtime and services → `nodejs-service-dev`; React components → `web-react-dev`; mobile → `app-cross-platform-dev`; mini-programs → `miniapp-product-dev`; finding why a type check fails → `defect-diagnosis`; test layering and gate strategy → `testing-strategy`; package boundaries and dependency direction → `software-architecture`.
- `web-react-dev` `leaf` — Use for: React on the web: component structure, routing, state ownership, data fetching, forms, browser behavior, build and deployment, and verification of the rendered result.
  - Not for: an interface whose look is not decided yet → `product-ui-ux-design`; mini-programs → `miniapp-product-dev`; apps → `app-cross-platform-dev`.
- `app-cross-platform-dev` `leaf` — Use for: screens, navigation, state, offline caching, platform capabilities, packaging and release, and real-device verification in Flutter, React Native and native Android/iOS.
  - Not for: mini-programs → `miniapp-product-dev`; React on the web → `web-react-dev`; UI/UX decisions → `product-ui-ux-design`.
- `miniapp-product-dev` `leaf` — Use for: pages, state, login, sharing, platform capabilities, review and real-device verification in mini-programs such as WeChat, Alipay and Douyin.
  - Not for: React on the web → `web-react-dev`; native or cross-platform apps → `app-cross-platform-dev`.
- `terminal-cli-dev` `leaf` — Use for: what a command line or TUI renders (layout, input, ANSI, scrollback, selection) and the contract of commands, subcommands, flags and help. **It owns that contract even when nothing is rendered.**
  - Not for: a command-line tool with no terminal UI concern in a language that has a dev owner → `go-microservice-dev` / `python-service-dev` / `nodejs-service-dev`.
- `llm-inference-integration` `leaf` — Use for: integrating LLMs, prompts, RAG, agents and tool calls, model routing, streaming, evaluation, replay, shadow traffic, token cost, batch inference, and sandboxing and tool authorization for agents at run time.
  - Not for: handing delivery work to several coding agents → `multi-agent-delegation`; defining the observability signals of an inference service → `platform-observability`.

## Testing

- `testing-strategy` `entry` — Use for: how to test, a test plan, choosing test layers, writing test code, adding tests, mocks, unit/integration/E2E tests, regression coverage, CI gates, and verification evidence.
  - Not for: a test case document or syncing a Feishu Bitable → `test-artifact-management`; a settled layer that only needs to run in a given language → the matching stack dev skill.
- `test-artifact-management` `entry` — Use for: writing test case documents, generating cases from requirements or code, setting up or syncing a test case Bitable, and the lifecycle of case status and retirement.
  - Not for: executable test code and coverage → `testing-strategy`; a larger feature delivery → `product-rd-workflow`.
- `defect-diagnosis` `entry` — Use for: bugs, errors, failing tests, production problems, reproducing, isolating, finding the root cause, and verifying a fix with regression evidence.
  - Not for: a fix that touches a shared deterministic gate or verifier, or the contract, state, version or release semantics across repositories → back to the shared-gate classification in `product-rd-workflow`; designing the missing test layer → `testing-strategy`.

## Review

- `code-review` `leaf` — Use for: having an independent CLI review or adversarially challenge an implementation, choosing among Claude, Kimi, OpenCode and Codex by availability and independence of model family; picking holes, arguing the other side, a second opinion.
  - Not for: questioning a solution that is not code yet → `grill-me`; deciding which gates to run → `feature-risk-router`.
- `grill-me` `entry` — Use for: a pressure interview, one question at a time, that challenges a solution, design, API shape, data model or feature direction before it is built.
  - Not for: reviewing code that is already written → `code-review`; full delivery or writing a plan → `product-rd-workflow`; the question pool for clarifying requirements → `requirement-intent`.
- `feature-risk-router` `entry` — Use for: setting a risk level, deciding whether a gradual rollout is needed and which gates apply, and **deciding whether a change needs the gate** for two-person review, architecture review, security review or threat modeling.
  - Not for: carrying out the review itself → `code-review`; choosing test layers → `testing-strategy`; classifying the deliverable and routing by stage → `product-rd-workflow`.
- `multi-perspective-research` `entry` — Use for: researching a topic or product, deep research, research from several perspectives, and research before writing. The steps: list the perspectives → map the contradictions → synthesize a brief → assess it yourself.
  - Not for: a single fact that one lookup settles (answer it directly); choosing among named candidates, or a verdict on "which one" or "is it feasible" → `product-rd-workflow`; questioning an existing solution → `grill-me`.

## Release

- `release-coordination` `leaf` — Use for: cutting a release, releasing to production, confirming the release scope, merging to main, tagging, production builds, pipeline evidence, the release watch, and the reset after a release.
  - Not for: designing lasting release capabilities such as builds, environments, gradual rollout or rollback → `platform-release-engineering`; writing the body of a launch document → `release-doc-writer`.
- `release-doc-writer` `leaf` — Use for: writing, filling in or checking the substance of test handoff and launch documents, drawing on Git, configuration, deployment and verification evidence.
  - Not for: coordinating a release, authorizing a merge or changing production state → `release-coordination`; polishing the wording only → `tighten-doc`.
- `platform-release-engineering` `leaf` — Use for: designing or reviewing how a change goes from build to traffic and back out safely: rollout strategy, environment lanes, approvals, rollback, secrets, configuration and the deployment control plane.
  - Not for: confirming the scope and merge authorization of one specific release → `release-coordination`; deciding which signals to watch while traffic grows → `platform-observability`.

## Operations

- `platform-observability` `leaf` — Use for: service logs, metrics, distributed tracing, correlating logs and traces, dashboards, alerts and on-call routing, including the on-call rota SOP and P0/P1 interrupts; SLI/SLO and error budgets.
  - Not for: mesh, routing and mTLS → `platform-service-connectivity`; the release watch, release gates and rollback evidence → `platform-release-engineering`; layering inside a service → `software-architecture`.
- `platform-service-connectivity` `leaf` — Use for: service-to-service calls, service discovery, service mesh, mTLS, retries, timeouts, circuit breaking and lane routing: how a request reaches another service safely across environments.
  - Not for: which signals to watch once the request arrives → `platform-observability`; release and rollout mechanisms → `platform-release-engineering`.

## Across stages

- `skill-extraction-workflow` `entry` — Use for: retrospectives, capturing lessons, summing up experience and fixing it into skills, skill defects and process improvements, deep reviews or audits of a skill repository, comparing with external skill packs to find gaps, checking whether an old snapshot in a global install hides this repository's skills, and governing the OpenCode project configuration and commands of a shared skill repository.
  - Not for: an ordinary bug, QA or review correction (handle it with the current owner); making a document read well → `tighten-doc`.
- `worktree-isolation` `leaf` — Use for: creating a branch and a worktree before changing any code (**never develop on main**), and cleaning up the worktree, the local branch and the remote branch after integration into the target branch; the merge authorization protocol belongs here too.
  - Not for: starting a delivery over, or clearing the code and rebuilding → first back to `product-rd-workflow` to reclassify, then create the worktree with this skill.
- `multi-agent-delegation` `leaf` — Use for: handing delivery work to several coding agents: cutting independent slices, isolating context and write scope, reviewing in stages, and verifying what the agents produced.
  - Not for: an agent runtime that ships in a product (tool call contracts, injection defense, session persistence) → `llm-inference-integration`; a single linear local edit (just do it).
- `agents-file-coverage-gate` `leaf` — Use for: running the AGENTS.md coverage gate in a repository. It finds the source directories that lack an AGENTS.md, can add the stubs in one step, and connects the gate to CI.
  - Not for: deciding when the contract itself should be updated or how to layer it → the spec/repo-contract sync gate in `product-rd-workflow`; defining the input and output schema of agent tool calls → `llm-inference-integration`.
- `tighten-doc` `entry` — Use for: finishing the wording once the substance is settled: polishing, shortening, light restructuring, removing AI-sounding phrasing, and keeping decisions and comments intact. It also drafts documents that have no other owner ("write something to share", "a document for my colleagues").
  - Not for: substance that is not settled → first back to its owner (spec, PRD or standard → `product-rd-workflow`; technical solution or architecture document → `software-architecture`; release document → `release-doc-writer`; test cases → `test-artifact-management`; retrospective → `skill-extraction-workflow`); this skill still does the final pass.
