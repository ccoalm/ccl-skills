# Backend service development (Go / Python)

> Topic page: which skill to use for a backend service, and how architecture and implementation divide the work. Each language has a pair: architecture + implementation.
>
> **When to come here**: you are designing or writing a Go / Python backend service, splitting service boundaries, settling contracts or data ownership, or refactoring one file or class.

## The skills, in pairs

| Skill | Owns |
|---|---|
| [`software-architecture`](../skills/software-architecture/SKILL.md) | Service / worker / batch job / package boundaries for Go, Python and Node.js/TypeScript, IDL/RPC/API contracts, data ownership, reliability, security, runtime. Defaults for Go: Kitex/Hertz/protobuf/MySQL/Redis/MQ/service discovery/dynamic config/codegen. Defaults for Python: FastAPI/Flask/Django/SQLAlchemy/Alembic/Celery/asyncio/Pydantic/OpenAPI |
| [`go-microservice-dev`](../skills/go-microservice-dev/SKILL.md) | Go implementation: protobuf, Kitex/Hertz, Wire/DI, GORM DAL, Redis, MQ, codegen, focused tests |
| [`python-service-dev`](../skills/python-service-dev/SKILL.md) | Python implementation: interfaces, models, Celery tasks, pytest, ruff, mypy, dependency management |

## Where backend work goes

```mermaid
flowchart TD
  W["Something to do on the backend"] --> T{"What is it?"}
  T -->|"multi-stage / cross-module refactor"| PRD["product-rd-workflow (goes through the lifecycle gates)"]
  T -->|"bug / error"| DD["defect-diagnosis first: reproduce + root cause → *-dev fixes it"]
  T -->|"between services: connectivity / observability / release"| PLAT["Platform infrastructure handbook"]
  T -->|"design / implementation inside a service"| K{"Will you write code?"}
  K -->|"no: design boundaries / contracts / data ownership / break up a god class"| ARCH["software-architecture"]
  K -->|"yes: write / change / add an index / write tests / refactor locally"| DEV["*-dev (Go / Python)"]
  ARCH -->|"implement once the architecture is settled"| DEV
```

- Default order: when the architecture is unclear, `software-architecture` first, then `*-dev`. For a new Python service, think in microservice boundaries by default; a monolith, script or package is the exception.
- Contracts across languages: route to the architecture skill on the side whose boundary changes.

## Backend values that change what a client shows or decides

When the backend changes a string users see, an API/event/schema field, an enum, a state or progress value, a permission or capability, a default, or the shape of a result, first establish the complete consumer universe from manifests, contracts, build/release targets or a repository inventory. Zero hits in the current service repository alone proves nothing.

- Any consumer renders the value, or changes a state, action, feedback or decision path because of it: first create the full design record, or the light record for a low-risk copy-only change, as [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md) describes; get Phase 0 from `testing-strategy`; then implement. The Go/Python owner returns its own `producer_record` and immutable binding. Each affected client owner returns a client member and states the producer member/version it really ran. Phase 1 combines the set and judges sufficiency; the design owner gives the verdict last.
- The universe or any member is incomplete or cannot be accessed: record `unknown-consumers` and the owner/action for the gap; only `pending + blocked` is possible. Do not write complete before the clients have run.
- Only when the full set proves that no client renders or reacts to the value may the work stay backend-only. The product meaning still goes to the product owner, and `testing-strategy` gets the API/log/output verification and the proof of the consumer universe. An inventory is not a verification of behavior.

## Key discipline

- **Make architecture decisions explicit**: implementation keeps them and does not quietly change boundaries.
- **A code change must be tested**: see [writing tests and test cases](testing-handbook.md).

## Further reading

- The SKILL.md of each skill (above)
- [Platform infrastructure](platform-infra-handbook.md) · [building a requirement, adding a feature, refactoring](feature-delivery-handbook.md)
