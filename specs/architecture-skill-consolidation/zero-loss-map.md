# Step 2: where the content of the two old skills went

Baseline `origin/main` 2126c9d. This file shows where each part of the two old architecture skills went when step 2 of `specs/architecture-skill-consolidation/plan.md` ("the plan") merged them, and how that was checked. An entry is a skill's `SKILL.md`; the shared region of a reference is the text that was the same for both stacks. The scripts are in `specs/architecture-skill-consolidation/evidence/`, with their results in `validation.md` there.

## 1. How it was checked

| Content | Where it went | Check |
| --- | --- | --- |
| Body of both old entries (platform boundaries, rules for staying general, the five workflow steps, architecture defaults) | `skills/software-architecture/references/service-design-rules.md`, by step, in three columns: shared, Go, Python. Each step of the new entry keeps a one-line summary of the obligations | `entry_rules.py verify`: every block of the old entries (a paragraph, a table, or a top-level item with its children) either appears verbatim in the rules file or belongs to one of the 7 hand-merged groups below. 123 blocks verbatim, 13 hand-merged (the first group kept the wording of one side, so only its other side counts), 0 lost |
| Skill Routing of both old entries | Routing in the new entry; the three items about platform owners are also verbatim in the rules file | Compared by hand, item by item: section 3 |
| Reference Loading of both old entries | The Reference index table of the new entry | Script: every file in `references/` is in the table, and the table names no missing file |
| The 3 mirrored pairs | One file each | `migrate_refs.py verify`: the script rebuilds each merged file from the two old ones, and the file on disk must be byte-identical. The shared regions were identical line by line on the baseline (the script asserts it); only 4 citations of stack-specific file names changed |
| The other 43 references | Moved unchanged; the 9 pairs with the same name got a `go-` or `python-` prefix | Same script: 30 are byte-identical, 13 changed only links to renamed files or one phrase about the "sibling": section 2 |

The scripts prove only that the content is the same and that no block was dropped. Whether a hand-merged block keeps the meaning of both sides is a human judgment, listed here for the reviewers.

### The 7 hand-merged groups

The two sides differed only in the words shown, and the merged text states both.

| Step | Rule begins with | Difference → merged wording |
| --- | --- | --- |
| Staying general | Do not copy product nouns | `callback types` / `callbacks` → `callback types` |
| Contracts | API contracts must define | `request messages` / `request schemas` → `request messages/schemas` |
| Contracts | Internal service data models | `transport/application` / `route/application` → `transport (route)/application` |
| Contracts | Inventory the service's exposed surfaces | Each side named the routes, subscriptions and breaking-change tools of its stack → both listed; the sentence "Mirror any change to this rule in" the other entry removed |
| Runtime | Dependency clients | Go had `secret provider`, Python `inference calls` → both kept |
| Runtime | When comparing … mature internal reference | `MQ` / `queue` → `MQ/queue` |
| Architecture defaults | Mature reference code is useful only | `transaction helpers, MQ lifecycle helpers` / `unit-of-work or transaction helpers, queue lifecycle helpers` → all kept |

Two more rules (Internal RPC contracts, capability requirement) are identical on both sides once the path to the other entry and the "Mirror any change" sentence are removed. The script puts them straight into the shared column.

## 2. Where each reference went

`identical`: the content hash is the same before and after the rename. `links-rewritten:N`: N lines changed only a file-name citation. `reworded`: one phrase changed as well. In the two source-evidence maps, "the other stack's architecture skill" became "this skill's other stack"; in four Python references, "not under the parity gate" became "a separate file per stack".

| Old path (under `skills/`, `references/` left out) | New file | Result |
| --- | --- | --- |
| `go-microservice-architecture/event-driven-architecture.md` + `python-service-architecture/event-driven-architecture.md` | `event-driven-architecture.md` | merged |
| `go-microservice-architecture/multi-tenant-isolation.md` + `python-service-architecture/multi-tenant-isolation.md` | `multi-tenant-isolation.md` | merged |
| `go-microservice-architecture/data-platform-architecture.md` + `python-service-architecture/data-platform-architecture.md` | `data-platform-architecture.md` | merged |
| `go-microservice-architecture/api-security-boundaries.md` | `go-api-security-boundaries.md` | identical |
| `go-microservice-architecture/architecture-playbook.md` | `go-architecture-playbook.md` | links-rewritten:4 |
| `go-microservice-architecture/artifact-generation-architecture.md` | `artifact-generation-architecture.md` | identical |
| `go-microservice-architecture/audit-history-architecture.md` | `go-audit-history-architecture.md` | identical |
| `go-microservice-architecture/bulk-workflow-architecture.md` | `bulk-workflow-architecture.md` | links-rewritten:1 |
| `go-microservice-architecture/config-rule-routing-architecture.md` | `config-rule-routing-architecture.md` | identical |
| `go-microservice-architecture/cross-cutting-concerns.md` | `cross-cutting-concerns.md` | links-rewritten:1 |
| `go-microservice-architecture/data-modeling-and-migrations.md` | `go-data-modeling-and-migrations.md` | identical |
| `go-microservice-architecture/dependency-platform.md` | `dependency-platform.md` | identical |
| `go-microservice-architecture/developer-tooling-architecture.md` | `developer-tooling-architecture.md` | identical |
| `go-microservice-architecture/error-contract-architecture.md` | `error-contract-architecture.md` | identical |
| `go-microservice-architecture/http-gateway-architecture.md` | `http-gateway-architecture.md` | identical |
| `go-microservice-architecture/mq-consumer-architecture.md` | `mq-consumer-architecture.md` | identical |
| `go-microservice-architecture/notification-architecture.md` | `go-notification-architecture.md` | identical |
| `go-microservice-architecture/ops-checklist.md` | `ops-checklist.md` | identical |
| `go-microservice-architecture/performance-capacity-architecture.md` | `performance-capacity-architecture.md` | identical |
| `go-microservice-architecture/protobuf-contract-architecture.md` | `protobuf-contract-architecture.md` | links-rewritten:1 |
| `go-microservice-architecture/redis-cache-coordination.md` | `go-redis-cache-coordination.md` | identical |
| `go-microservice-architecture/release-runtime-readiness.md` | `release-runtime-readiness.md` | identical |
| `go-microservice-architecture/replay-comparison-architecture.md` | `go-replay-comparison-architecture.md` | identical |
| `go-microservice-architecture/runtime-observability.md` | `runtime-observability.md` | identical |
| `go-microservice-architecture/service-scaffold.md` | `service-scaffold.md` | identical |
| `go-microservice-architecture/source-evidence-map.md` | `go-source-evidence-map.md` | reworded:1 |
| `go-microservice-architecture/workflow-state-architecture.md` | `go-workflow-state-architecture.md` | identical |
| `python-service-architecture/ai-service-integration-boundaries.md` | `ai-service-integration-boundaries.md` | identical |
| `python-service-architecture/api-contract-and-schema.md` | `api-contract-and-schema.md` | links-rewritten:1 |
| `python-service-architecture/api-security-boundaries.md` | `python-api-security-boundaries.md` | identical |
| `python-service-architecture/architecture-playbook.md` | `python-architecture-playbook.md` | links-rewritten:4 |
| `python-service-architecture/async-execution-model.md` | `async-execution-model.md` | identical |
| `python-service-architecture/audit-history-architecture.md` | `python-audit-history-architecture.md` | links-rewritten:1+reworded:1 |
| `python-service-architecture/background-jobs-and-scheduling.md` | `background-jobs-and-scheduling.md` | identical |
| `python-service-architecture/batch-and-pipeline-architecture.md` | `batch-and-pipeline-architecture.md` | identical |
| `python-service-architecture/config-secrets-runtime.md` | `config-secrets-runtime.md` | identical |
| `python-service-architecture/data-modeling-and-migrations.md` | `python-data-modeling-and-migrations.md` | identical |
| `python-service-architecture/notification-architecture.md` | `python-notification-architecture.md` | links-rewritten:1+reworded:1 |
| `python-service-architecture/observability-and-ops.md` | `observability-and-ops.md` | identical |
| `python-service-architecture/packaging-runtime-readiness.md` | `packaging-runtime-readiness.md` | links-rewritten:1 |
| `python-service-architecture/redis-cache-coordination.md` | `python-redis-cache-coordination.md` | identical |
| `python-service-architecture/reliability-and-error-contract.md` | `reliability-and-error-contract.md` | identical |
| `python-service-architecture/replay-comparison-architecture.md` | `python-replay-comparison-architecture.md` | links-rewritten:1+reworded:1 |
| `python-service-architecture/source-evidence-map.md` | `python-source-evidence-map.md` | reworded:1 |
| `python-service-architecture/web-framework-boundaries.md` | `web-framework-boundaries.md` | identical |
| `python-service-architecture/workflow-state-architecture.md` | `python-workflow-state-architecture.md` | links-rewritten:1+reworded:1 |

In the three merged files, apart from the shared region and the two stack parts:

- The "Sibling sync" and "Conforms to the parallel-stack references pattern" paragraphs of the old headers became one "Layout" paragraph. It explains the single-file structure and the three kinds of stack-specific words that must not appear in the shared region. The "Sanitization boundary" paragraph is verbatim.
- The two "Mirrored-section grep gate" sections became one `## Shared-region grep gate` after both stack parts. The word list was the same on both sides, and the scan stops at the first stack part. Each file's own gate finds no hits in its shared region.
- The "Topic-extension backlog" of `multi-tenant-isolation.md` was the same on both sides, so one copy stays.

## 3. Skill Routing, item by item

| Old item | Go | Python | In the new entry |
| --- | --- | --- | --- |
| What this skill covers | Yes | Yes | Routing item 1, with everything either side listed |
| Implementation, code changes, scaffolding, generation and tests go to the development skill, and so does partial refactoring. Refactoring a whole service stays with architecture, multi-stage refactoring goes back to `product-rd-workflow`, and an unqualified request to refactor a service enters architecture | Yes | Yes | Routing items 1, 2 and 3 |
| Debugging | To `go-microservice-dev` | `defect-diagnosis` first | Routing item 4: `defect-diagnosis` first for both. The description of `go-microservice-dev` already required that for reproducing and locating a defect, so this aligns the two and adds no rule |
| Requests that cross stages go to `product-rd-workflow` first | Yes | Yes | Routing item 3 |
| Choosing a test layer goes to `testing-strategy` first | No | Yes | Routing item 4 |
| Inference, RAG and prompts belong to `llm-inference-integration` | No | Yes | Row 4 of the Routing table |
| Another stack uses the other architecture skill; do not load the other stack's rules unless the work is a cross-language contract | Yes | Yes | Routing item 5: load only the defaults of the service's own stack |
| The three `platform-*` owners and the service-side responsibilities this skill keeps | Yes | Yes | Compressed in the first three rows of the Routing table; the three original items of each side are in the rules file under "Platform boundary contract" |
| Use a repository-specific skill only when the work is clearly about that repository | Yes | Yes | Routing item 5 |
| References hold criteria and invariants; code patterns belong in the development skills | Yes | No | Last Routing item |
| Before changing a rule that implementations must follow, name the downstream owner; if it applies across stacks, go through `skill-extraction-workflow` and mirror it or skip it explicitly | Yes | Yes | Last Routing item. "Mirror it in the other architecture skill" became "update or explicitly skip each stack part and development skill" |
| High-risk work goes through the high-risk resilience gate of `product-rd-workflow` first | Yes | Yes | Routing item 3 |

The opening paragraphs of both old entries (assume no existing repository; set boundaries by ownership, data truth, isolation, scaling, release cadence and rollback needs) are in the opening of the new entry and in step 1 of its Method.

## 4. Left out on purpose

| Content | Why |
| --- | --- |
| The 3 sentences "Mirror any change to this rule in" the other entry, on each side, and "maintainers must change both files when they change a shared region" in Reference Loading | There is now one copy of the rules and of each shared region, so there is nothing left to mirror |
| The long lists in Reference Loading of what the three mirrored files contain | They only describe the linked files and state no obligation; each file says at the top what it covers |
| The sentences in the headers of the mirrored files that point to the parity script | The gate was removed together with the mirrored pairs |

## 5. Pinned text

The register is `source-register.md`, the log of skill changes and their evidence. A locator in it names a file and an anchor, a phrase that must occur in that file.

| Pinned by | Text | Now |
| --- | --- | --- |
| The locator in row 737 of the register | `human sign-off only before a destructive one` | Step 3 of the Method in the new entry; the locator resolves to the new path and the anchor still matches |
| `test_routing_pointer_integrity.sh` | `Python 服务重构` (frontmatter) | In the new `description`, with `Go 服务重构` added |
| Same test | 5 assertions on the diagram of dependency direction for Go | They now read `go-architecture-playbook.md`; the assertions themselves are unchanged |
| The other 11 register locators to old references | Their own anchors | They resolve to the new paths, and all anchors still match |

## 6. Rules of one stack that became part of the shared method

The plan moves the stack-neutral items of both workflows into the shared method. Only one of the old entries stated the items below, although they do not depend on a stack. In the shared method they are a new explicit requirement for the other stack. The rules file keeps both originals by stack, unchanged.

| New entry | Item | Came from |
| --- | --- | --- |
| Step 1 | Layers are transport, application, domain, infrastructure and generated contracts; shared libraries hold infrastructure concerns only | Go |
| Step 2 | Separate the public API model from the internal RPC model when their stability needs differ | Go |
| Step 3 | Reads across services go through RPC, an API or an explicit read model, never shared table writes; settle schema, indexes, unique constraints, migration path and shard key before writing data access code | Go |
| Step 4 | Internal trust rests on workload identity and not on network location; admission control is part of reliability design | Go |
| Step 4 | Register for traffic only after the readiness check passes; readiness can be observed from outside; service paths have timeout budgets separate from administration, migration, repair and batch jobs | Python |
| Step 5 | Package and runtime choices must be reproducible; settle deployment resources, process model, concurrency, smoke checks, rollback and migration order before release | Python |
| Step 5 | Generation commands are in the repository, portable and free of local absolute paths | Go |

Everything in the Node.js/TypeScript part comes from existing constraints in `nodejs-service-dev`: the runtime contract (step 1 of its workflow); event loop and cancellation, request context and outbound clients (step 2); explicit dependencies and no unjustified retries or caches (its hard rules). The sentence "types are erased at runtime, so validate with a runtime schema at the boundary" combines its rule "validate untrusted data at the owning boundary" with the official Node.js TypeScript documentation, cited in `method-grounding.md`.
