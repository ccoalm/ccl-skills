# Feishu handbook: where each work product goes

You can keep the work products of the development lifecycle in a Feishu Wiki and Bitables, and you do not have to set up a fixed project space first. General Wiki and Base operations use `lark-wiki` / `lark-base`. The test case Base, its content and its records belong to [`test-artifact-management`](../skills/test-artifact-management/SKILL.md), and the CI execution strategy belongs to [`testing-strategy`](../skills/testing-strategy/SKILL.md).

## Find your part by role

| Who you are | What to read |
|---|---|
| You are new to working with Feishu | [Overview](#overview) → [What Feishu holds](#what-feishu-holds-a-layout-to-use-as-needed) |
| You want to know where your work product goes | [By lifecycle stage](#by-lifecycle-stage) |
| You want to know how a skill relates to Feishu | [By skill](#by-skill) |
| You are connecting a new repository | [Connecting a new repository](#connecting-a-new-repository) |
| You are debugging a CI write-back | [Authorization and troubleshooting](#authorization-and-troubleshooting) |

---

## Overview

Development data has three sources of truth (SoT):

| SoT | Content | Form |
|---|---|---|
| **Git repository** | Code, AGENTS.md, technical designs, CI configuration | Text |
| **Feishu Wiki project space** | Requirements / cases / batches / reports / bugs / test handoffs | Bitable + Wiki Doc |
| **CI runner** | Test pass or fail, build artifacts, commit | Temporary; only what CI writes back to Feishu is kept |

**Hard rules**:

1. Feishu is the SoT for requirements, cases and test handoffs; Git is the SoT for code and agent contracts
2. **CI writes** the test reports and the status of automated cases; testers update manual cases by hand. People write every other business table by hand, as needed
3. During an MVP, some work products may stay `feishu-deferred`. Put the evidence in the matching plan; not every item has to sync

---

## What Feishu holds (a layout to use as needed)

```
<root_wiki_token>/                              ← root of the project space, existing or created when needed
└── {repo_name}/                                ← repository node (= Git repository name)
    ├── README                                  ← Wiki Doc: the 5-section front page of the repository
    ├── Requirements/
    │   └── Requirement list (Bitable)          ← requirement ID / title / status / version
    ├── Testing/
    │   ├── Test case Base (default table)      ← the test layer field separates functional / API / unit
    │   ├── Batch list (Bitable)                ← batch ID / linked requirement / status
    │   ├── Test report Doc / CI artifact ⭐    ← pass and fail / MR / trigger and residual risk
    │   └── Bug list (Bitable)                  ← bug ID / severity / status
    ├── Test handoff/
    │   └── Handoff library (Bitable)           ← handoff ID / round / branch / commit
    └── Archive/                                ← Wiki Docs of past decisions and retrospectives
```

The field contract for test cases is in [`test-artifact-management/references/bitable-setup.md`](../skills/test-artifact-management/references/bitable-setup.md). The owner of each domain defines the other tables when the work needs them; there is no longer a global six-table schema.

---

## By lifecycle stage

### Stage 1: requirements and solution

| Product | Place in Feishu | Owner skill | How it is written | When |
|---|---|---|---|---|
| Requirement list row | `Requirement list` Bitable | [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md) | By hand / a future omo req | When the requirement is established |
| PRD | `Requirements/REQ-YYYY-NNN-vX.Y` Wiki Doc | [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md) + [`tighten-doc`](../skills/tighten-doc/SKILL.md) | By hand / lark-cli | Before the requirement review |
| Technical design across modules | `Requirements/solution-XX` Wiki Doc | The technical design gate of [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md) | By hand | Before the technical review |
| Risk tags | Metadata of the requirement Doc / review record | [`feature-risk-router`](../skills/feature-risk-router/SKILL.md) | Recorded by hand | At project start |
| Algorithm launch material | `Requirements/algorithm-launch-XX` or its own Wiki | [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md) (algorithm launch SOP) | By hand | At the algorithm review |

### Stage 2: design and contracts

| Product | Place in Feishu | Owner skill | How it is written | When |
|---|---|---|---|---|
| UI/UX design review record | `Requirements/<REQ>-design-review` Wiki Doc | [`product-ui-ux-design`](../skills/product-ui-ux-design/SKILL.md) | By hand | At design acceptance |
| API contract / IDL | In the Git repository (not in Feishu) | [`software-architecture`](../skills/software-architecture/SKILL.md) | git commit | At the contract review |
| Database schema / migration | Git + the "database changes" field of the handoff library | [`go-microservice-dev`](../skills/go-microservice-dev/SKILL.md) / [`python-service-dev`](../skills/python-service-dev/SKILL.md) | git + filled in by hand at test handoff | When the schema changes |

### Stage 3: cases and testing

| Product | Place in Feishu | Owner skill | How it is written | When |
|---|---|---|---|---|
| Test cases | Default table of the test case Base (the test layer field separates functional / API / code unit tests) | [`test-artifact-management`](../skills/test-artifact-management/SKILL.md) | `lark-base` / lark-cli | Before coding |
| Test strategy / test matrix | `test/cases/test-matrix.md` + fields of the test case Base | [`testing-strategy`](../skills/testing-strategy/SKILL.md) | git + Bitable | Before coding |
| Test batch | `Batch list` Bitable | [`testing-strategy`](../skills/testing-strategy/SKILL.md) | Filled in when the batch runs | Before test handoff |
| **Test report** ⭐ | Test report Doc / CI artifact | [`test-artifact-management`](../skills/test-artifact-management/SKILL.md) | `gen_report.py` in the repository writes the report; [`testing-strategy`](../skills/testing-strategy/SKILL.md) defines what execution and evidence mean | Every MR, and every push to the default branch, that changes the unit |
| **Test case status write-back** ⭐ | Status field in the default table of the test case Base | [`test-artifact-management`](../skills/test-artifact-management/SKILL.md) | `gen_report.py` in the repository (without `--dry-run`) writes the status; [`testing-strategy`](../skills/testing-strategy/SKILL.md) defines what execution and results mean | After every CI run |

### Stage 4: defects and diagnosis

| Product | Place in Feishu | Owner skill | How it is written | When |
|---|---|---|---|---|
| Bug row | `Bug list` Bitable | [`defect-diagnosis`](../skills/defect-diagnosis/SKILL.md) | By hand / Feishu OpenAPI | After the RCA |
| RCA report | `Archive/RCA-<ts>` Wiki Doc | [`defect-diagnosis`](../skills/defect-diagnosis/SKILL.md) | By hand | After the fix |
| Regression TC | A new row in the test case Base (marked `[回归]`, regression, + P0) | [`test-artifact-management`](../skills/test-artifact-management/SKILL.md) (generated from the bug) | lark-cli | Before the bug is closed |

### Stage 5: test handoff and launch

| Product | Place in Feishu | Owner skill | How it is written | When |
|---|---|---|---|---|
| Handoff row | `Handoff library` Bitable | [`release-doc-writer`](../skills/release-doc-writer/SKILL.md) | By hand | At test handoff |
| Handoff Doc | `Test handoff/REQ-XX-vY-roundN` Wiki Doc | [`release-doc-writer`](../skills/release-doc-writer/SKILL.md) | By hand | At test handoff |
| Release gate approval record | Comments on the handoff Doc / requirement Doc | [`feature-risk-router`](../skills/feature-risk-router/SKILL.md) | By hand | Before launch |
| Gradual rollout / rollback record | Handoff Doc | [`platform-release-engineering`](../skills/platform-release-engineering/SKILL.md) | By hand | At rollout / rollback |

### Stage 6: retrospective and lasting lessons

| Product | Place in Feishu | Owner skill | How it is written | When |
|---|---|---|---|---|
| Retrospective Doc | `Archive/post-mortem-<topic>-<ts>` Wiki Doc | [`skill-extraction-workflow`](../skills/skill-extraction-workflow/SKILL.md) | By hand | After an incident |
| Lessons in skills | `skills/*/SKILL.md` + references in the Git repository | [`skill-extraction-workflow`](../skills/skill-extraction-workflow/SKILL.md) | git commit | After the retrospective |

---

## By skill

How a skill relates to Feishu puts it in one of 4 groups.

### A. Skills that write to Feishu

| Skill | What it does in Feishu | Trigger |
|---|---|---|
| `lark-wiki` / `lark-base` | Create or maintain general Wiki nodes and business Bases on request | By hand / as needed |
| [`test-artifact-management`](../skills/test-artifact-management/SKILL.md) | Sets up or reuses the test case Base and maintains its fields, records, status sync and report flow | By hand / from CI |

### B. Skills whose products have a place in Feishu (the skill works in Git, the product can go to Feishu)

| Skill | Place in Feishu | How it is written |
|---|---|---|
| [`release-doc-writer`](../skills/release-doc-writer/SKILL.md) | Test handoff / launch documents (can go to the Feishu Wiki) | By hand |
| [`testing-strategy`](../skills/testing-strategy/SKILL.md) | Test strategy, matrix and execution evidence (used by the case and report flow) | Indirect / CI |
| [`defect-diagnosis`](../skills/defect-diagnosis/SKILL.md) | Diagnosis results and RCA (can go to a business Base or the Wiki) | By hand |
| [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md) | Requirement list + technical design Doc (the PRD text belongs to requirement-doc-writer below) | By hand |
| [`requirement-intent`](../skills/requirement-intent/SKILL.md) | Doc of clarifications, open questions and pending decisions (under Requirements/) | By hand |
| [`requirement-baseline`](../skills/requirement-baseline/SKILL.md) | Doc with the inventory of the current state (under Requirements/) | By hand |
| [`requirement-scope`](../skills/requirement-scope/SKILL.md) | Change scope / non-goals / version slices, written in the requirement Doc | By hand |
| [`requirement-doc-writer`](../skills/requirement-doc-writer/SKILL.md) | PRD Doc (under Requirements/) | By hand |
| [`multi-perspective-research`](../skills/multi-perspective-research/SKILL.md) | Research brief Doc (under Requirements/ or with the technical design) | By hand |
| [`product-ui-ux-design`](../skills/product-ui-ux-design/SKILL.md) | Design review Doc (under Requirements/) | By hand |
| [`feature-risk-router`](../skills/feature-risk-router/SKILL.md) | Risk tags in the metadata of the requirement or handoff Doc | By hand |
| [`tighten-doc`](../skills/tighten-doc/SKILL.md) | Does not write to Feishu itself; a person publishes the edited text | Indirect |
| [`agents-file-coverage-gate`](../skills/agents-file-coverage-gate/SKILL.md) | Does not write to Feishu; scans AGENTS.md coverage | — |

### C. Implementation skills (the product is in Git, CI writes to Feishu indirectly)

| Skill | Product in Git | Link through CI |
|---|---|---|
| [`software-architecture`](../skills/software-architecture/SKILL.md) / [`go-microservice-dev`](../skills/go-microservice-dev/SKILL.md) | Code + IDL | Test results → test report |
| [`software-architecture`](../skills/software-architecture/SKILL.md) / [`python-service-dev`](../skills/python-service-dev/SKILL.md) | Code | Same |
| [`web-react-dev`](../skills/web-react-dev/SKILL.md) | Code | Same |
| [`app-cross-platform-dev`](../skills/app-cross-platform-dev/SKILL.md) | Code | Same |
| [`miniapp-product-dev`](../skills/miniapp-product-dev/SKILL.md) | Code | Same |
| [`terminal-cli-dev`](../skills/terminal-cli-dev/SKILL.md) | Code | Same |
| [`llm-inference-integration`](../skills/llm-inference-integration/SKILL.md) | Code + eval | Eval results can go in the algorithm launch Wiki |

### D. Platform and cross-cutting skills (nothing goes to Feishu)

| Skill | Boundary |
|---|---|
| [`platform-observability`](../skills/platform-observability/SKILL.md) | Dashboards and alerts live in the monitoring system |
| [`platform-service-connectivity`](../skills/platform-service-connectivity/SKILL.md) | Configuration lives in the mesh / config-center |
| [`multi-agent-delegation`](../skills/multi-agent-delegation/SKILL.md) | A supporting capability with no product of its own |
| [`worktree-isolation`](../skills/worktree-isolation/SKILL.md) | git operations, no product |
| [`skill-extraction-workflow`](../skills/skill-extraction-workflow/SKILL.md) | Lessons go back into the skills in Git |
| [`code-review`](../skills/code-review/SKILL.md) | Review results are in PR/MR comments |
| [`release-coordination`](../skills/release-coordination/SKILL.md) | Release coordination goes through Git / CI (tags, pipeline evidence); the document text belongs to release-doc-writer |
| [`grill-me`](../skills/grill-me/SKILL.md) | The questioning happens in the session; its conclusions go back into the matching requirement product |

---

## Connecting a new repository

Do not create a fixed six-table space for a new repository in advance. When you need test case management, follow these steps:

```
Phase 1: test-artifact-management + lark-base            ← reuse or set up the test case Base
Phase 2: test-artifact-management report / CI templates  ← connect them for the target stack
By hand: CI secrets / document app permission on the target Base
Phase 3: CI syncs status and reports automatically       ← turn on only when needed
```

`testing-strategy` and the matching dev skill decide how the tests run. `test-artifact-management/references/ci_templates/` has templates for the report flow; adjust them to the repository's real commands before use.

Use `lark-wiki` / `lark-base` to create a general Wiki tree, or business tables such as requirements, defects and test handoffs. Do so only when the work really needs them.

---

## Migrating projects with the old six tables

Removing `feishu-project-init` does not delete Feishu resources that already exist. It also does not remove the `feishu_writer.*` files already
vendored in target repositories, or their existing CI jobs. The old flow stays as it is until it is explicitly migrated. Do not
treat a skill upgrade as a script release across repositories.

Migrate within these limits:

1. Record where the current `.feishu/project.yaml`, `test/.feishu-mvp.yaml`, CI configuration and past
   test report Base are. Record only resource IDs and URLs; do not copy secrets.
2. Follow the report setup steps of `test-artifact-management` to install `gen_report.py`, the TC helper and
   `test/.report-config.json`. If there is an old three-table case Base, first let the user choose one of the
   migration paths in `bitable-setup.md`; do not merge or delete automatically.
3. In a separate change, switch the old `feishu_writer.*` job to the `report-run` flow of
   `test-artifact-management`, and complete one authorized one-shot CI write-back. Verify the target TCs, the report and
   the absence of `91403` before you retire the old job.
4. Keep past test report Bases as a read-only archive by default. Exporting, moving or deleting past records is
   a separate decision about data. The user must authorize it explicitly, and you must do it through
   `lark-base` / `lark-drive` on the exact target resources.

---

## Rolling it out to a team

When you add a self-built app as a document app, the permission belongs **to the app**, not to a person. An admin authorizes the app once, and **everyone and every CI runner shares it**. Never hand the secret to individuals.

### Who needs which authorization

| Role | Token | What is authorized in Feishu | Who sets it up |
|---|---|---|---|
| A teammate creates or checks resources locally | The teammate's user OAuth | The teammate's Feishu account, which needs access to the target Wiki/Base | The teammate, by logging in to Feishu |
| A teammate previews a report locally with `gen_report.py --dry-run`, which writes nothing | The teammate's user OAuth | Same as above | Same as above |
| The CI runner does its run | tenant token (`LARK_BOT_APP_ID` / `LARK_BOT_APP_SECRET`) | The **self-built app**, added to the target Bitable + Wiki parent page | An admin, once |

### Setup an admin does once (for everyone)

```
[ ] Feishu Open Platform: give the self-built app read/write on the target Base and the permissions the report Doc needs + publish a version
[ ] Feishu: target test case Base (and any report resource CI writes to) → add document app (self-built app → can edit)
[ ] GitLab Variables: LARK_BOT_APP_ID + LARK_BOT_APP_SECRET (Masked, visible to this project only)
[ ] Feishu project space: give team members access (if they do not have it by default)
```

In Feishu, child resources **do not inherit** a document app added to their parent. Confirm the permission separately on every Base or document that CI writes to. Never take permission on a parent folder for write permission on what is inside it.

### Setup each team member does once

```
[ ] Install lark-cli and log in with your own account (automated testing manual, §1.0)
[ ] git clone the repository; if you need the test case sync, check that `test/.report-config.json` points to the right Base
```

### What each team member does every day

```
[ ] push to the default branch / open an MR → the CI runner writes back to Feishu automatically (nothing else to do)
```

### Never give these to a teammate

- ❌ `LARK_BOT_APP_SECRET` (a secret; it lives only in GitLab Variables and never goes into git)
- ❌ Your user OAuth token / refresh token (personal credentials; whoever has them can act as you)

### Moving to a new project space (another department / another Feishu root)

1. Use `lark-wiki` / `lark-base` to create or copy the resources you really need in the new space.
2. Use `test-artifact-management` to check the fields of the target test case table, and update `test/.report-config.json`.
3. An admin authorizes the same self-built app on the target Base and registers the matching CI Variables again.

### The minimum for a working write-back

| Item | Who does it |
|---|---|
| One self-built app (`LARK_BOT_APP_ID`) | An admin creates it and publishes a version |
| The app is added to the target Base / report Doc that CI writes to | An admin sets it up |
| The secret is in GitLab Variables | An admin, once |
| `test/.report-config.json` in the repository points to the right Base | `test-artifact-management` sets it up and checks it |
| Report script + CI configuration in the repository | Whoever connects the repository, from the `test-artifact-management` templates and with the repository's own commands |

Once all 5 are in place, results go back to Feishu automatically on every MR, and every push to the default branch, that changes the unit.

---

## Authorization and troubleshooting

### Three kinds of authorization

| Situation | Token type | Where it comes from |
|---|---|---|
| Creating a Wiki/Base by hand | **user OAuth** | The login of lark-cli or the host's Lark tools |
| CI write-back (Bitable records) | **tenant token** | GitLab Variables `LARK_BOT_APP_ID` / `LARK_BOT_APP_SECRET` |
| Previewing a report on your machine (`gen_report.py --dry-run`) | user OAuth | The login of lark-cli |

To change the structure of a Wiki or Base, use a user identity that has permission on the target resource. The CI tenant token only reads and writes records in tables it is authorized for.

### Two levels of authorization in Feishu (required for every new repository)

1. **Open Platform**: tick `bitable:app` for the app → **publish a new version** (shared by repositories, once)
2. **Document level**: on every test case Base or report Doc to write to → `···` → More → add document app → the same app → **can edit**

If you miss either one, you get 91403.

### What to do when it fails

[`bitable-setup`](../skills/test-artifact-management/references/bitable-setup.md) covers how to set up the test case table and its permission boundary. Three common cases:

| Symptom | Meaning | What to do |
|---|---|---|
| 91403 Forbidden | Not authorized at document level | Add the document app |
| FieldNameNotFound (1254045) | A field was renamed or never created | List the fields and add the missing ones as `bitable-setup` describes; on a type conflict, stop and confirm |
| The test report was written but 0 cases were updated | JUnit ↔ TC ID matching failed | For pytest, check that the `conftest.py` next to the pytest config loads the plugin `tc` / where `test/.report-config.json` points |

---

## How the test case configuration flows

```
Test case Base URL / existing compatible config   (entered by hand, or looked up with lark-base)
                                     ↓ set up by test-artifact-management
test/.report-config.json             (in the repository, in git, no secrets)
  ├─ test case base_token + table_id
                                     ↓ read by the CI runner
GitLab Variables                     (Masked, not in git)
  ├─ LARK_BOT_APP_ID / LARK_BOT_APP_SECRET
                                     ↓ used by gen_report.py
Test case Base / test report Doc     (written)
```

---

## Boundaries and hard rules

- Do not put private tokens in SKILL.md or references (a shared skill must stay general)
- Resource IDs may go into project configuration
- An existing `.feishu/project.yaml` is read only for compatibility. A new repository does not have to generate one, and having one does not authorize creating other resources in bulk

---

## Related entries

- General Wiki/Base operations: `lark-wiki` / `lark-base`
- Test case Base setup and field contract: [`bitable-setup`](../skills/test-artifact-management/references/bitable-setup.md)
- CI write-back strategy: [`testing-strategy` SKILL](../skills/testing-strategy/SKILL.md)
- Writing cases: [`test-artifact-management` SKILL](../skills/test-artifact-management/SKILL.md)
- Automated testing scheme (for the team): [auto-test-scheme](auto-test-scheme.md) / [auto-test-manual](auto-test-manual.md)
- Main entry for routing work products: [`product-rd-workflow` SKILL](../skills/product-rd-workflow/SKILL.md)
