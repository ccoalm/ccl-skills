# Schema And Validation Patterns

Use this for Pydantic, OpenAPI, Django serializers/forms, generated clients, and validation tests.

## Rules

- Public API request and response models should be explicit.
- Keep persistence models separate from public schemas when fields, nullability, or exposure differ.
- Validate syntax at the boundary and business rules in service/domain code.
- Treat finite domain values (values from a fixed set) as domain concepts, not scattered schema literals. Public schemas may expose `Enum`, `Literal`, or generated enum values, but handlers should convert them into the domain-owned symbol through one parser/canonicalization helper before service logic runs.
- If a finite value crosses Python services, packages, storage, or generated clients, keep the canonical type/constants in the smallest shared domain or platform package that the repo already allows. Do not create parallel enum sets with different casing, defaults, or unknown-value behavior.
- If no eligible shared package exists for such a value, or creating one needs architecture approval:
  - obtain architecture approval before merge. Without it, the PR must not be approved; treat absent approval as a blocking finding;
  - keep the local constants for this slice;
  - add a same-line `finite-value-debt: <task-ref> <owner> <deadline> <reason>` comment at every temporary duplicate/raw use outside boundary conversion. A debt marker does not constitute architecture approval, and a marker without task reference, owner, and deadline is non-compliant;
  - record a consolidation task.
- When storage or existing domain models are string-based but OpenAPI/protobuf already has an enum, keep explicit enum/string conversion helpers. Mark direct use of a generated enum or a raw string outside boundary conversion with `finite-value-debt: <task-ref> <owner> <deadline> <reason>`.
- Do not depend on generated transport enums deep in domain code unless a traceable architecture decision makes the whole layer intentionally transport-coupled.
  - Record that decision as an ADR path or as an inline comment at the usage site, formatted `architecture-approval: transport-coupled finite value <scope> <decision-ref> <reason>`. `<decision-ref>` is a full URL or a numeric record id such as `ADR-123`.
  - Before approval, reviewers must confirm that the referenced record exists and approves the specific value/scope.
  - A CI check, grep panel, or required review checklist item MUST exist and pass before any PR introducing `architecture-approval:` comments is merged; absence of that check is itself a blocking finding. The first PR that introduces these comments must include the enforcement check in the same PR or reference a prior merged check; "will add later" is not approval.
- Architecture owns cross-boundary semantic consistency for finite values: approve the shared package or contract location, approve any transport-coupled exception through a traceable decision, and make sure every `finite-value-debt` marker has an exit owner, deadline, and consolidation task.
- Do not return raw provider payloads directly from product APIs.
- For shipped or externally consumed schemas, preserve backward-compatible request/response behavior by default: add optional fields or versioned behavior first. Do not remove fields, make optional fields required, rename keys, change enum meanings, or reject previously valid requests unless a human has explicitly approved a breaking-change risk assessment.
- Add tests for validation errors, default values, optional fields, enum handling, finite-value boundary conversion, unknown-value behavior, and compatibility-sensitive fields.
- **Choose the model library by boundary, not by author preference**. Using all three libraries below in one service is acceptable when each is at its right boundary.
  - **Pydantic** for API requests/responses, config (Pydantic Settings), and any other surface that parses untrusted input and for which validation, JSON-schema export and error messages are essential.
  - **`dataclass(slots=True, frozen=True)`** for internal shallow-immutable value objects that need no validation: less memory, no Pydantic overhead, no schema export. `frozen=True` only prevents attribute reassignment; mutable fields like lists/dicts can still be changed in place.
  - **`msgspec`** when profiled hot-path evidence (high-rate serialization, low-allocation parsing) or an existing service/platform standard justifies it. Pydantic v2 (powered by `pydantic-core` in Rust) has narrowed the gap, so use msgspec when measurements show the need, not by default.
  - Using one library for everything is the code smell. Pydantic for internal pure data is overhead, a dataclass for API input loses validation, and msgspec everywhere makes the codebase non-standard for new contributors.

## Generated Clients

- Treat generated clients as output from OpenAPI/protobuf tools.
- Update the source contract first, regenerate, then test the behavior of the generated client where the repo requires it.
- For compatible changes, test old-client/new-server and new-client/old-server behavior when the repo has generated clients or consumer fixtures. For approved breaking changes, test that the removed compatibility path fails in the intended way and that the documented migration/cutover path works.

## Protobuf/HTTP Carrier Checks, Finite Domain Enums, and Header Guards

- When protobuf is in scope for gRPC or HTTP contracts, record where the source, config or test for each of these items lives before you implement handlers or service logic: the globally unique service name, IDL source, generation command, generated artifact version, framework binding, and JSON/binary wire-format policy. Any unconfirmed item is a blocker.
- Prefer consuming generated contract packages from the contract/generation boundary. When shared IDL and IDLGen repositories exist, the Python implementation must use the generated Python artifacts from that shared boundary and stay compatible with Go and client-side consumers. Do not create service-local private IDL copies that drift from the shared contract.
- Return business API responses that go over the wire as JSON through the envelope recorded in the contract, per `../../platform-service-connectivity/references/http-response-envelope-contract.md`. When the canonical envelope applies, map domain errors to the canonical `code`/`message` model at the framework boundary, and do not return ad hoc top-level business fields from routes/views.
- Select the transport contract first. The scenario decides the carrier, per the Carrier decision in `../../platform-service-connectivity/references/rpc-framework-recipe.md`:
  - on a platform that has standardized the in-message `base` carrier (or for a contract that declares/publishes `base`), apply the recipe's ordered base-field gate as the single source of truth;
  - on a metadata-carrier service (the default for ordinary gRPC), apply the R7 owner-recorded header-set gate (`../../platform-service-connectivity/SKILL.md` R7) instead.
- The same recipe is canonical for boundary-exposure classification (trigger set, rerun conditions, dispositions) and for the implementation population check. When any canonical boundary trigger fires, run boundary-exposure classification before release per that recipe. Missing or contradictory classification evidence is an open release gap; authorization based on an unauthenticated identity that the caller supplied is an immediate blocking implementation finding.
- Python service diffs cite the recipe evidence for the kind of edit they make. Service-authored proto snippets, service-local copied descriptors, uncited provenance claims, stale/wrong-version descriptors, or broad tag claims cannot self-certify the shared contract.
- Apply the implementation population check in `../../platform-service-connectivity/references/rpc-framework-recipe.md` to any route/view/handler, adapter, or DTO diff that does either of the following. The check is carrier-neutral: it runs even when the base-field gate is not applicable. Missing evidence is an open implementation gap.
  - It manually constructs generated request/response DTOs outside the path where middleware fills them.
  - It writes, mutates or overwrites `base`, `LogId`, caller, `From`, `To`, `Tags`, or equivalent identity fields on generated DTOs.
- Convert generated protobuf types at the transport/application boundary unless an architecture or repo-contract record that you can quote deliberately treats generated DTOs as the public application contract. Without that record, domain code must not depend on generated transport types.
- Use generated or schema-owned request/response/common-field types where they exist. If domain or persistence models differ from transport DTOs, map them explicitly at the route/application boundary.
- When ingesting a dynamic set of headers by prefix, whitelist each derived key against a strict token/charset regex and reject empty or malformed keys; do not trust externally supplied header names to be well formed.
- For finite domain values such as market, region, status, scene, source, provider, priority, permission, or channel, define a domain-owned `Enum`, `Literal` alias or constant set plus one parser or canonicalization helper before you use the value across service, repository, schema, or tests. Convert transport enums, query/header strings, DB strings, and generated-client values at the boundary; business logic and tests reuse the domain symbols.
- For Python microservice work, when any of these change together, keep them in the same implementation slice: API/OpenAPI or gRPC contract changes, generated clients, service-client adapters, auth headers/tokens, timeout/retry policy, and deployment config.
