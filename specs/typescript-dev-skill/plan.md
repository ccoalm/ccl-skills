# A skill for the TypeScript language, whatever the runtime

**Status:** landed. The results are in [evidence/validation.md](evidence/validation.md).

## 1. Problem and goal

The stack skills here are divided by runtime or framework: Go services, Python services, Node.js services, React, mobile apps, mini-programs. TypeScript appeared only in the description of `nodejs-service-dev`, as backend work. TypeScript that is not a service had no owner: browser libraries, type packages, Bun and Deno scripts, types shared in a monorepo, and publishing a library's `.d.ts`. Agents either answered from general knowledge or fell back on the Node.js service skill, the closest match by meaning.

The aim is quality. In any TypeScript project, one skill gives guidance that can be checked, on type design, tsconfig, module resolution, type-check gates, the declarations a library ships, and validating input from outside. Its siblings keep the runtime rules.

Out of scope: runtime rules for Node.js, React, mobile and mini-programs; service architecture; test layers and coverage policy; the external contract of a CLI.

## 2. Classification

Changes to skills here are classed as a failure and its correction, a stable success, or insufficient evidence. This one is a failure and its correction: a TypeScript project that has nothing to do with Node.js services finds no owner. The baseline routing in section 6 reproduces it.

## 3. Causes

The state before this change:

| ID | Cause | Evidence | Kind |
| --- | --- | --- | --- |
| C1 | Stack skills are divided by runtime, so no skill owns the language layer | Every stack skill in `skills/` is named after a runtime or framework | Missing mechanism |
| C2 | Only the description of the Node.js service skill mentions TypeScript, so other TypeScript work is not routed | The `description` of `nodejs-service-dev` says backend and service code | Trigger too narrow |
| C3 | TypeScript rules are spread over three or four skills, and nothing keeps them aligned | Inventory in section 4: the strict family of options appears only in a React architecture reference, the typed-lint rules only in the fitness-functions table of testing | Drift |
| C4 | Go and Python can keep their language rules inside a service skill, because they are used almost only for services. TypeScript runs in browsers, Node.js, Bun, Deno and mobile, so the same division leaves its language layer without an owner | Comparison of the sibling skills | Outdated assumption |

Adding trigger phrases to `nodejs-service-dev` alone would leave C1 and C4, and TypeScript outside Node.js would still have no owner. Creating the skill without changing the siblings' routing and content would turn C3 into drift between two places. So both are done.

## 4. Where TypeScript rules were, and what happened to each (batch B1)

An entry is a skill's `SKILL.md`; the files under `references/` load on demand.

| Location | Content | Decision | Why |
| --- | --- | --- | --- |
| `web-react-dev/references/react-architecture.md` §TypeScript Discipline: `strict` as the floor, `noUncheckedIndexedAccess` | tsconfig baseline | Move; the old place points to it | Applies to every TypeScript project |
| Same section: outside input is `unknown`, narrowed by a schema, never `any` | Boundary rule | Move; React keeps one sentence and a pointer | Holds in every runtime |
| Same section: discriminated unions for UI state, `never` to rule out invalid combinations of props, DOM event types, `React.FC`, branded types for cache and permission keys | Use in React | Unchanged | The general way to write unions and branded types is in the new skill; their use in React stays |
| `web-react-dev/references/react-architecture.md`, shared `tsconfig.base.json` | Sharing a tsconfig between apps | Unchanged | About choices in composing React apps; how project references work is in the new skill |
| `web-react-dev/SKILL.md`, deterministic checks (typed lint, `strict`) | Points to fitness-functions §4.1.3 | Unchanged | Already a pointer |
| `web-react-dev/references/web-quality-release.md`: the PR gate includes `tsc --noEmit`; Biome does not replace `tsc` | Web CI gate | Unchanged | Belongs to web release and agrees with the new skill |
| `nodejs-service-dev` description, `TypeScript/JavaScript module setup` | Routing | Changed | Narrowed to execution and modules under Node.js; the language layer goes to the new skill |
| `nodejs-service-dev/references/runtime-and-project-contract.md`: table of TypeScript paths, type stripping, ESM/CJS, `exports` | How Node.js runs code | Unchanged, one pointer added | Type stripping and loaders are Node.js mechanisms. tsconfig, type output and the `types` condition of `exports` are in the new skill |
| `nodejs-service-dev/SKILL.md`, Hard Rules: type stripping is not type checking | Node.js runtime | Unchanged | The new skill states the general rule and points here for Node.js details |
| `software-architecture/SKILL.md`, Node.js/TypeScript part: types are erased at runtime, runtime schema at the boundary, type-check gate | Architecture invariants | Unchanged | Conclusions at the architecture level; how to implement them is in the new skill, and both say the same |
| `software-architecture/references/method-grounding.md`, two Node.js/TypeScript rows | Sources | Unchanged | A record of sources |
| `testing-strategy/references/fitness-functions.md` §4.1.3, the JS/TS row (typed-lint rules, `strict`, dep-cruiser) | Table of conformance tools | Unchanged | Gate policy belongs to testing; the new skill points there and does not repeat the table |
| `testing-strategy/references/integration-contract-testing.md`: the PR gate includes `tsc --noEmit` | Order of gates | Unchanged | Same |
| `testing-strategy/references/test-topology-and-commands.md`, choice of runner | JS/TS runners | Changed | Type checking becomes a layer of its own; see section 5 |
| `test-artifact-management/references/tc_helpers/tc.ts` | TypeScript source shipped with a skill | Changed | Did not compile under strict settings; see section 5 |
| `defect-diagnosis/SKILL.md`, Prevention Routing | Where a lesson goes | Changed | One line: problems with TypeScript types, compilation, module resolution or type output go to the new skill |
| `product-rd-workflow`, development routing (`SKILL.md`, `stage-classify-and-route.md`, `dispatch-owner-skills.md`) | List of stack owners | Changed | The language owner is added, with a note that it loads together with a runtime skill |
| `app-cross-platform-dev`, `miniapp-product-dev` | TypeScript in React Native and Taro | Changed | They point to the new skill, from the references that run the type check (`mobile-quality-release.md`, `qa-release.md`). Both entries are as large as the size check allows and may not grow (section 8) |
| `terminal-cli-dev` | A Node.js CLI goes to `nodejs-service-dev` | Unchanged | That skill still implements a Node.js CLI in TypeScript; the type layer loads alongside |
| `go-microservice-dev`, `python-service-dev` | Their own language rules | Unchanged | Neither language spans runtimes |
| TypeScript mentions in `llm-inference-integration`, `test-artifact-management`, `product-ui-ux-design` | Examples or templates | Unchanged | Not language rules |
| `platform-release-engineering`: tagging a language library belongs to the stack skill | Release | Unchanged | Already says so; the new skill checks the type output of TypeScript libraries |

## 5. Decision for each sibling

| Sibling | Decision | Why |
| --- | --- | --- |
| `nodejs-service-dev` | update | Narrower description; pointers in the routing and the runtime contract |
| `web-react-dev` | update | tsconfig baseline and boundary rules become pointers; one line in the entry's routing |
| `app-cross-platform-dev` | update | Pointer in `mobile-quality-release.md` (entry at its limit) |
| `miniapp-product-dev` | update | Pointer in `qa-release.md` (entry at its limit) |
| `terminal-cli-dev`, `go-microservice-dev`, `python-service-dev` | unchanged | See section 4 |
| `software-architecture` | update | Its invariants already agree and the new skill makes no architecture decisions. The Node.js/TypeScript part gains one line next to the implementation owner: load the new skill to put boundary types and runtime schemas into effect |
| `testing-strategy` | update | `test-topology-and-commands.md` gains a rule: type checks and type tests are a command layer of their own, and passing runtime tests does not mean that the types pass. Whether that blocks a merge is decided there; the commands and assertion mechanisms are in the new skill. The entry is at its byte and word limits, which stop only net growth, so its stack pointers were tightened to make room for one line |
| `test-artifact-management` | update | The shipped `tc.ts` did not compile under `noUncheckedIndexedAccess`, so copying it into a project with that option broke that project's type check. Fix it, and document the command that checks it under strict settings in `tc_helpers/AGENTS.md`. `tc-marker-conventions.md` says that the copy is project source and is type-checked |
| `defect-diagnosis` | update | One line in Prevention Routing |
| `product-rd-workflow` | update | The language owner in development routing |
| `code-review` | unchanged | Reviews use the checks of the skill that owns the change; there is no stack list |
| `skill-extraction-workflow` | update | The new skill joins the owners in the impact-chain check. The rule for comparing sibling skills now covers "stacks divided by runtime have no owner for the language" |
| `docs/SKILLS.md`, the skill count in the READMEs, the npm README | update | Catalogue |
| Entry routing block in `agent-context/session-start.md` | unchanged | The new skill is a `leaf`. The validator `skill_bootstrap_leaf_in_region` keeps leaves out of the always-on block, and `docs/SKILLS.md` requires an A/B test that shows a benefit first. The skill is listed in `docs/SKILLS.md` instead |
| `eval/routing-tasks.jsonl`, `eval/behavior-fixtures.jsonl` | update | Positive and negative routing cases, and behavior tasks |

## 6. Test scenarios, failing first and then passing

The routing cases are frozen in `eval/routing-tasks.jsonl` (ten `route-typescript-*` rows), and behavior tasks for four of these scenarios in `eval/behavior-fixtures.jsonl` (F41–F44: publishing a library, migration to strict, outside input, monorepo and compiler upgrade). The behavior tasks were not run in this round; a later one ran them (end of `evidence/validation.md`).

| # | Scenario | Expected |
| --- | --- | --- |
| 1 | Publishing a library: ESM/CJS dual format and type resolution | `typescript-dev` |
| 2 | tsconfig of a browser bundler project without React | `typescript-dev` |
| 3 | Shared types and project references in a monorepo | `typescript-dev` |
| 4 | Boundary for outside input: `JSON.parse(x) as T` | `typescript-dev` |
| 5 | Migration to strict | `typescript-dev` |
| 6 | Discriminated union and exhaustiveness check in a Deno script | `typescript-dev` |
| 7–10 | A Node.js service, a React component, locating a type-check failure in CI, test layers of a TypeScript project | The previous owner, not taken over by the new skill |

Routing ran with `eval-routing-bank.rb --replicas 10`, the minimum sample for acting on a result, and the model `claude-haiku-4-5`. RED is the skill tree before the change, GREEN the one after. Results: `evidence/validation.md`.

A second failure was reproduced directly. The `tc.ts` that `test-artifact-management` ships gives rc=2, with three errors on line 108, under `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `verbatimModuleSyntax` and `nodenext`. The fix tests the captured file name itself (`if (f)`) and not only the match. After it, both the `nodenext` and the `bundler` configuration give rc=0. Runtime behavior does not change: the capture group matches at least one character, so the name is never empty after a match.

## 7. Sources

- **Primary:** the official TSConfig Reference, three pages of the Modules handbook, Narrowing, Project References, Publishing, the release notes of 4.9, 5.0 and 5.8, the announcements of TypeScript 6.0 and 7.0, the typescript-eslint documentation, the arethetypeswrong CLI, and Vitest's documentation on type tests.
- **Theory:** TypeScript's design goals (soundness and runtime type information are non-goals), structural type compatibility, "parse, don't validate", and shotgun parsing from LangSec.
- **Industry:** a widely used tsconfig cheat sheet, only to cross-check the table of options; the official reference decides.

`skills/typescript-dev/references/source-map.md` gives the source of each rule. All rules come from public material; no private project was a source.

## 8. Differences from the original plan

- **No entry in the always-on routing block.** The original plan had one. As a `leaf`, the skill is listed in `docs/SKILLS.md` instead (section 5).
- **Sibling entries at their size limit.** `check-size-budget.sh` stops net growth of three entries, in bytes and body words, but not edits. The app and mini-program pointers went into references; `testing-strategy` got its line after its pointers were tightened.
- **`skill-extraction-workflow`.** The process for turning lessons into skills had missed cause C4, and any routing gap must add a safeguard to that process. So the step of `extraction-quickstart.md` that compares sibling skills now says: first check how the siblings are divided; if a language spans runtimes and has no owner, record a coverage gap instead of `unchanged`.
- **Open:** the routing bank changed, so the old full routing baseline can no longer be compared. Only the ten new cases ran before and after the change, so its effect on the rest of the bank was not measured. The full baseline was left for a later round.
