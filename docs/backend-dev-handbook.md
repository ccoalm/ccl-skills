# Backend service development (Go / Python / Node.js)

> **When to come here**: you are designing or writing a backend service in Go, Python or Node.js, deciding where one service ends and another begins, settling contracts or data ownership, or refactoring one file or class.
>
> One architecture skill covers all three languages. Each language has its own skill for writing the code.

## The skills

| Skill | What it covers |
|---|---|
| [`software-architecture`](../skills/software-architecture/SKILL.md) | Architecture for Go, Python and Node.js/TypeScript: where services, workers, batch jobs and packages begin and end; IDL/RPC/API contracts; data ownership; reliability; security; runtime. Defaults for Go: Kitex/Hertz/protobuf/MySQL/Redis/MQ/service discovery/dynamic config/codegen. Defaults for Python: FastAPI/Flask/Django/SQLAlchemy/Alembic/Celery/asyncio/Pydantic/OpenAPI. A playbook for Node.js/TypeScript: modules, state and dependencies in services, command-line tools and desktop host processes |
| [`go-microservice-dev`](../skills/go-microservice-dev/SKILL.md) | Go code: protobuf, Kitex/Hertz, Wire/DI, GORM DAL, Redis, MQ, codegen, focused tests |
| [`python-service-dev`](../skills/python-service-dev/SKILL.md) | Python code: APIs, models, Celery tasks, pytest, ruff, mypy, dependency management |
| [`nodejs-service-dev`](../skills/nodejs-service-dev/SKILL.md) | Node.js code: Fastify/Express/NestJS APIs, workers, streams, cancellation and graceful shutdown, the event loop, `node:test` |

## Which one to use

```mermaid
flowchart TD
  W["Backend work"] --> T{"What is it?"}
  T -->|"a refactor in several stages or across modules"| PRD["product-rd-workflow, with its lifecycle gates"]
  T -->|"a bug or error"| DD["defect-diagnosis first: reproduce it and find the root cause. Then *-dev fixes it"]
  T -->|"between services: connectivity, observability, release"| PLAT["Platform infrastructure handbook"]
  T -->|"inside one service"| K{"Will you write code?"}
  K -->|"no: boundaries, contracts, data ownership, how to split a god class"| ARCH["software-architecture"]
  K -->|"yes: write or change code, add an index, write tests, refactor locally"| DEV["*-dev (Go, Python or Node.js)"]
  ARCH -->|"once the architecture is settled"| DEV
```

- If the architecture is unclear, use `software-architecture` first, then `*-dev`. Design a new Python service with microservice boundaries by default; a monolith, script or package is the exception.
- For a contract that crosses languages, between services or between a service and a client, use `software-architecture`.

## When a backend change reaches the client

Some backend changes affect what a client shows or does. Examples are text that users see, a field in an API, event or schema, an enum, a state or progress value, a permission or capability, a default, or the shape of a result. Before you make such a change, list everything that consumes the value. Take the list from manifests, contracts, build and release targets or a repository inventory. Finding no other use in the service's own repository proves nothing.

**If any consumer displays the value, or changes a state, action, feedback or decision because of it**, follow these steps in order:

1. Create the full design record, or the light one if the change is low-risk and only affects wording, as [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md) describes.
2. Get testing Phase 0 from `testing-strategy`: which layer checks what, and with which cases.
3. Implement and run it. The backend is the producer here, because it supplies what the client shows. The backend owner (Go, Python or Node.js) returns its own `producer_record` and immutable binding: the record says what it ran, and the binding identifies the exact content, for example by a full commit or a content hash. A branch, a tag or a version number is not a binding. Each affected client owner returns its own part of the record, the client member. It names the producer member and version that the client actually ran. Do not mark the work complete before the clients have run.
4. Close it. Phase 1 combines the set and judges sufficiency; the design owner gives the verdict last. Phase 1 is the second pass of `testing-strategy`, the set is all the records from these steps, and sufficiency means whether the evidence is enough.

**If you cannot make the list complete, or cannot check one of the consumers on it**, for example because you have no access to its repository, record `unknown-consumers` and the owner/action for the gap; only `pending + blocked` is possible.

**You can treat the change as backend-only** if, and only if, the full list proves that no client displays the value or reacts to it. The product owner still decides what the value means for the product. You still need to give `testing-strategy` the results of checking the API, logs and output, and the proof that the list is complete. A list of consumers shows who uses the value, not that it works.

## Two rules to follow

- **Write architecture decisions down** and follow them while you implement. Do not quietly move a boundary.
- **Test every code change.** See [writing tests and test cases](testing-handbook.md).

## Further reading

- The SKILL.md of each skill above
- [Platform infrastructure](platform-infra-handbook.md) · [delivering features and refactors](feature-delivery-handbook.md)
