# Obligation-Preservation Table (`go-microservice-dev` & `python-service-dev`)

Derived mechanically via `python3 skills/skill-extraction-workflow/scripts/governing-chain-diff.py` against `origin/main` (`888c43ea9c6cf37cf3bcd4c761a6a7f298e18bd9`) across the full comparison domain (`skills/go-microservice-dev/{SKILL.md,references/*.md}` and `skills/python-service-dev/{SKILL.md,references/*.md}`).

- **Row counts, comparison digests & Check 1–4 invariants**: `go-microservice-dev/SKILL.md` `113/113` rows (`governing-chain-diff.py` stdout `sha256=785f9ec21f25498d2865a9c664e1cb24a115b5ab71258afb3f833ab09033ad75`, `carrier_count == 1`, `0` changed-reference obligation diffs); `python-service-dev/SKILL.md` `90/90` rows (`governing-chain-diff.py` stdout `sha256=f53a8c959b99c07e956f68f0daa7f977895b7b16fe6755faca7b6fe6e6f54dac`: `83` `rehosted` + `6` duplicate ORM/driver sentences `subsumed` onto pre-existing `PY_SAM` + `1` `Reference Loading` trigger `expanded` in-place at `PY_SKILL:98`, `carrier_count == 1`, `0` changed-reference obligation diffs).
- **Two-sided `rehosted` & path normalization semantics**: `old_loses=<ORIGIN>:{DW,IR,RL}` means `SKILL.md` (`Development Workflow`=`DW`, `Implementation Rules`=`IR`, `Reference Loading`=`RL`) drops the inline domain detail while keeping the owning load trigger in `SKILL.md`; `new_gains=<DEST>:<line>>§<heading>` means the named reference section gains the verbatim sentence (`c=1,v`, all qualifiers preserved verbatim; `relpath_adj:../->../../` denotes mechanical relative-path normalization from `SKILL.md` depth `../platform-service-connectivity/` to `references/*.md` depth `../../platform-service-connectivity/`).
- **Preservation-list & file-axis walk**: Source `(a)` `source-register.md` `firing-path:` (`walked: 3 anchors`, `3/3` preserved byte-for-byte in `## Skill Routing`, `register_firing_path_resolution_ok`); Source `(b)` check/test pin lists (`walked: 5 anchors` in `test_routing_pointer_integrity.sh` & `test_uiux_delivery_contract.sh`, all green); Source `(c)` cross-package couplings (`walked: none` quoting relocated lines; `27/27` Go & `20/20` Python `references/*.md` links resolve, `0` dangling, `0` orphan).

Aliases: `GO_SKILL`=`skills/go-microservice-dev/SKILL.md`, `GO_DTP`=`skills/go-microservice-dev/references/developer-tooling-patterns.md`, `GO_PCP`=`skills/go-microservice-dev/references/protobuf-contract-patterns.md`, `GO_DB`=`skills/go-microservice-dev/references/db-schema-and-dal-patterns.md`, `GO_REDIS`=`skills/go-microservice-dev/references/redis-cache-lock-patterns.md`, `GO_MQ`=`skills/go-microservice-dev/references/mq-consumer-patterns.md`, `GO_REL`=`skills/go-microservice-dev/references/release-ops-patterns.md`, `GO_QTP`=`skills/go-microservice-dev/references/quality-and-testing-patterns.md`, `GO_RELIAB`=`skills/go-microservice-dev/references/reliability-patterns.md`, `GO_SMTP`=`skills/go-microservice-dev/references/state-machine-task-patterns.md`, `PY_SKILL`=`skills/python-service-dev/SKILL.md`, `PY_PST`=`skills/python-service-dev/references/project-structure-and-tooling.md`, `PY_AI`=`skills/python-service-dev/references/ai-service-wiring-patterns.md`, `PY_SVP`=`skills/python-service-dev/references/schema-and-validation-patterns.md`, `PY_SAM`=`skills/python-service-dev/references/sqlalchemy-and-migrations-patterns.md`, `PY_REDIS`=`skills/python-service-dev/references/redis-cache-lock-patterns.md`, `PY_BJP`=`skills/python-service-dev/references/background-job-patterns.md`, `PY_TQP`=`skills/python-service-dev/references/testing-and-quality-patterns.md`, `PY_SMTP`=`skills/python-service-dev/references/state-machine-task-patterns.md`.

## `go-microservice-dev` (`113` derived rows)

| Before (`governing-chain-diff.py`) | Old | After | Status | Proof (Checks 1–4) |
| --- | --- | --- | --- | --- |
| For internal service-to-service calls, use… | `GO_SKILL#001` | `GO_DTP:74` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:74>§Service Classification, Wr |
| Do not treat HTTP as a local shortcut: | `GO_SKILL#002` | `GO_DTP:74` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:74>§Service Classification, Wr |
| use the repository/platform HTTP client wr… | `GO_SKILL#003` | `GO_DTP:74` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:74>§Service Classification, Wr |
| Also classify SDK/tooling, generated-contr… | `GO_SKILL#004` | `GO_DTP:75` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:75>§Service Classification, Wr |
| do not treat every `go.mod`, `cmd/*`, or u… | `GO_SKILL#005` | `GO_DTP:75` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:75>§Service Classification, Wr |
| When mining a local/internal reference tre… | `GO_SKILL#006` | `GO_DTP:76` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:76>§Service Classification, Wr |
| Prefer read-only tree inspection over swit… | `GO_SKILL#007` | `GO_DTP:76` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:76>§Service Classification, Wr |
| For new or contract-visible services, conf… | `GO_SKILL#008` | `GO_PCP:76` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:76>§Shared Contract Carrier, E |
| Prefer consuming generated contract packag… | `GO_SKILL#009` | `GO_PCP:76` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:76>§Shared Contract Carrier, E |
| When shared IDL and IDLGen repositories ex… | `GO_SKILL#010` | `GO_PCP:76` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:76>§Shared Contract Carrier, E |
| do not create service-local private IDL co… | `GO_SKILL#011` | `GO_PCP:76` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:76>§Shared Contract Carrier, E |
| For protobuf-backed HTTP, confirm whether … | `GO_SKILL#012` | `GO_PCP:77` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:77>§Shared Contract Carrier, E |
| For a new protobuf-backed HTTP surface, re… | `GO_SKILL#013` | `GO_PCP:77` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:77>§Shared Contract Carrier, E |
| For modifications, confirm only the touche… | `GO_SKILL#014` | `GO_PCP:77` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:77>§Shared Contract Carrier, E |
| an additive non-wire claim must cite the o… | `GO_SKILL#015` | `GO_PCP:77` | `rehosted` | c=1,v(relpath_adj:../->../../); old_loses=GO_SKILL:DW; new_gains=GO_PCP:77>§Shared Contract Carrier, E |
| Without that cited evidence, the touched i… | `GO_SKILL#016` | `GO_PCP:77` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:77>§Shared Contract Carrier, E |
| Implement JSON-wire business API responses… | `GO_SKILL#017` | `GO_PCP:78` | `rehosted` | c=1,v(relpath_adj:../->../../); old_loses=GO_SKILL:DW; new_gains=GO_PCP:78>§Shared Contract Carrier, E |
| when the canonical envelope applies, map d… | `GO_SKILL#018` | `GO_PCP:78` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:78>§Shared Contract Carrier, E |
| Select the transport contract first — the … | `GO_SKILL#019` | `GO_PCP:79` | `rehosted` | c=1,v(relpath_adj:../->../../); old_loses=GO_SKILL:DW; new_gains=GO_PCP:79>§Shared Contract Carrier, E |
| on a platform that has standardized the in… | `GO_SKILL#020` | `GO_PCP:79` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:79>§Shared Contract Carrier, E |
| on a metadata-carrier service (the default… | `GO_SKILL#021` | `GO_PCP:79` | `rehosted` | c=1,v(relpath_adj:../->../../); old_loses=GO_SKILL:DW; new_gains=GO_PCP:79>§Shared Contract Carrier, E |
| Boundary-exposure classification (canonica… | `GO_SKILL#022` | `GO_PCP:79` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:79>§Shared Contract Carrier, E |
| when any canonical boundary trigger fires,… | `GO_SKILL#023` | `GO_PCP:79` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:79>§Shared Contract Carrier, E |
| Go service diffs cite the recipe evidence … | `GO_SKILL#024` | `GO_PCP:79` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:79>§Shared Contract Carrier, E |
| service-authored proto snippets, service-l… | `GO_SKILL#025` | `GO_PCP:79` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:79>§Shared Contract Carrier, E |
| Handler, adapter, or DTO diffs that manual… | `GO_SKILL#026` | `GO_PCP:80` | `rehosted` | c=1,v(relpath_adj:../->../../); old_loses=GO_SKILL:DW; new_gains=GO_PCP:80>§Shared Contract Carrier, E |
| missing evidence is an open implementation… | `GO_SKILL#027` | `GO_PCP:80` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:80>§Shared Contract Carrier, E |
| Use generated request/response/common-fiel… | `GO_SKILL#028` | `GO_PCP:81` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:81>§Shared Contract Carrier, E |
| If domain or persistence models differ fro… | `GO_SKILL#029` | `GO_PCP:81` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:81>§Shared Contract Carrier, E |
| do not let generated API DTOs leak into do… | `GO_SKILL#030` | `GO_PCP:81` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_PCP:81>§Shared Contract Carrier, E |
| Define DB schema/model changes before DAL … | `GO_SKILL#031` | `GO_DB:113` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DB:113>§DAL Abstraction, Index Saf |
| New Go MySQL services use GORM behind DAL/… | `GO_SKILL#032` | `GO_DB:113` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DB:113>§DAL Abstraction, Index Saf |
| Define Redis keys, TTLs, and idempotency/l… | `GO_SKILL#033` | `GO_REDIS:127` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_REDIS:127>§Cache Key Centralization a |
| Define MQ topics/events, retry behavior, a… | `GO_SKILL#034` | `GO_MQ:59` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_MQ:59>§MQ Wrapper Centralization  |
| Define runtime config, health/readiness be… | `GO_SKILL#035` | `GO_REL:116` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_REL:116>§Release Preconditions, Dep |
| Update DI provider sets and regenerate gen… | `GO_SKILL#036` | `GO_DTP:77` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:77>§Service Classification, Wr |
| Keep production and test dependency graphs… | `GO_SKILL#037` | `GO_DTP:78` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:78>§Service Classification, Wr |
| Reuse the repository's runtime wrappers fo… | `GO_SKILL#038` | `GO_DTP:79` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:79>§Service Classification, Wr |
| If a mature internal reference has stronge… | `GO_SKILL#039` | `GO_DTP:80` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:80>§Service Classification, Wr |
| When no wrapper exists, add the smallest l… | `GO_SKILL#040` | `GO_DTP:80` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:80>§Service Classification, Wr |
| Do not paste reference business code or pr… | `GO_SKILL#041` | `GO_DTP:80` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:80>§Service Classification, Wr |
| preserve only the generic contract, such a… | `GO_SKILL#042` | `GO_DTP:80` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:80>§Service Classification, Wr |
| Safety-critical fragments — recover wrappe… | `GO_SKILL#043` | `GO_DTP:80` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:80>§Service Classification, Wr |
| a per-adapter copy that drifts fails as a … | `GO_SKILL#044` | `GO_DTP:80` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:80>§Service Classification, Wr |
| If the implementation task directly mines … | `GO_SKILL#045` | `GO_DTP:81` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:81>§Service Classification, Wr |
| keep only mechanisms and generic contracts; | `GO_SKILL#046` | `GO_DTP:81` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:81>§Service Classification, Wr |
| remove source-identifying domains, paths, … | `GO_SKILL#047` | `GO_DTP:81` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_DTP:81>§Service Classification, Wr |
| link tests via `tc.Mark(t, "TC-XX-NNN")` (… | `GO_SKILL#048` | `GO_QTP:95` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:95>§TC Traceability and Import |
| **`tc.Mark` MUST be the first non-comment … | `GO_SKILL#049` | `GO_QTP:96` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:96>§TC Traceability and Import |
| See `test-artifact-management/references/t… | `GO_SKILL#050` | `GO_QTP:97` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:97>§TC Traceability and Import |
| Before adding tests, `grep -rn 'tc\.Mark.*… | `GO_SKILL#051` | `GO_QTP:98` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:98>§TC Traceability and Import |
| When a TC is marked 废弃, grep both source a… | `GO_SKILL#052` | `GO_QTP:99` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:99>§TC Traceability and Import |
| follow deprecation cascade and orphan rule… | `GO_SKILL#053` | `GO_QTP:99` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:99>§TC Traceability and Import |
| Tests without `tc.Mark` calls: | `GO_SKILL#054` | `GO_QTP:100` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:100>§TC Traceability and Import |
| prompt user only when the underlying code … | `GO_SKILL#055` | `GO_QTP:100` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:100>§TC Traceability and Import |
| 业务代码是否仍在用** — Go 用 `go list` 拿真实导入图，不依赖手 g… | `GO_SKILL#056` | `GO_QTP:101` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:101>§TC Traceability and Import |
| 看测试文件导入的产品包： | `GO_SKILL#057` | `GO_QTP:102` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:102>§TC Traceability and Import |
| `go list -f '{{join .TestImports "\n"}}{{"… | `GO_SKILL#058` | `GO_QTP:102` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:102>§TC Traceability and Import |
| 对每个产品包，查谁还在 import： | `GO_SKILL#059` | `GO_QTP:103` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:103>§TC Traceability and Import |
| `go list -f '{{.ImportPath}}: | `GO_SKILL#060` | `GO_QTP:103` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:103>§TC Traceability and Import |
| {{join .Imports " "}}' ./... | `GO_SKILL#061` | `GO_QTP:103` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:103>§TC Traceability and Import |
| 只剩本测试 import → 同 commit 删 pkg + 测试； | `GO_SKILL#062` | `GO_QTP:104` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:104>§TC Traceability and Import |
| 其他产品代码仍 import → 测试目标在用，不删 | `GO_SKILL#063` | `GO_QTP:104` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:104>§TC Traceability and Import |
| `go:build` tag 受限的 import 默认看不到，用对应 tag 跑 … | `GO_SKILL#064` | `GO_QTP:105` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:105>§TC Traceability and Import |
| 反射 / interface 实现注册（`init()` 注册到全局 map）gre… | `GO_SKILL#065` | `GO_QTP:105` | `rehosted` | c=1,v; old_loses=GO_SKILL:DW; new_gains=GO_QTP:105>§TC Traceability and Import |
| Separate short serving-path request timeou… | `GO_SKILL#066` | `GO_RELIAB:87` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_RELIAB:87>§Timeout Separation and Hig |
| Do not reuse a sub-second request timeout … | `GO_SKILL#067` | `GO_RELIAB:87` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_RELIAB:87>§Timeout Separation and Hig |
| MQ producers and consumers should preserve… | `GO_SKILL#068` | `GO_MQ:60` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_MQ:60>§MQ Wrapper Centralization  |
| MQ producer/consumer wrappers should centr… | `GO_SKILL#069` | `GO_MQ:61` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_MQ:61>§MQ Wrapper Centralization  |
| Business handlers should implement domain … | `GO_SKILL#070` | `GO_MQ:61` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_MQ:61>§MQ Wrapper Centralization  |
| When referencing an existing codebase or p… | `GO_SKILL#071` | `GO_DB:114` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DB:114>§DAL Abstraction, Index Saf |
| For example, if the reference stack expose… | `GO_SKILL#072` | `GO_DB:114` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DB:114>§DAL Abstraction, Index Saf |
| Keep database read/write routing and trans… | `GO_SKILL#073` | `GO_DB:115` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DB:115>§DAL Abstraction, Index Saf |
| Business repositories should call the unif… | `GO_SKILL#074` | `GO_DB:115` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DB:115>§DAL Abstraction, Index Saf |
| For DB-heavy services, prefer shared trans… | `GO_SKILL#075` | `GO_DB:116` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DB:116>§DAL Abstraction, Index Saf |
| If the repo cannot mechanically check miss… | `GO_SKILL#076` | `GO_DB:116` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DB:116>§DAL Abstraction, Index Saf |
| These checks should become framework or DA… | `GO_SKILL#077` | `GO_DB:116` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DB:116>§DAL Abstraction, Index Saf |
| For DB changes, keep DDL, generated model/… | `GO_SKILL#078` | `GO_DB:117` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DB:117>§DAL Abstraction, Index Saf |
| Before adding a DB index migration, inspec… | `GO_SKILL#079` | `GO_DB:118` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DB:118>§DAL Abstraction, Index Saf |
| If the repo has migration metadata or test… | `GO_SKILL#080` | `GO_DB:118` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DB:118>§DAL Abstraction, Index Saf |
| Do not rely on Redis-only, TTL-only, memor… | `GO_SKILL#081` | `GO_REDIS:128` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REDIS:128>§Cache Key Centralization a |
| Use persistent idempotency or a state mach… | `GO_SKILL#082` | `GO_REDIS:128` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REDIS:128>§Cache Key Centralization a |
| Commit primary mutations with audit/outbox… | `GO_SKILL#083` | `GO_DB:119` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DB:119>§DAL Abstraction, Index Saf |
| If not possible, create a replayable repai… | `GO_SKILL#084` | `GO_DB:119` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DB:119>§DAL Abstraction, Index Saf |
| For high-risk user-visible operations, per… | `GO_SKILL#085` | `GO_RELIAB:88` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_RELIAB:88>§Timeout Separation and Hig |
| Centralize Redis keys, TTLs, lock leases, … | `GO_SKILL#086` | `GO_REDIS:129` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REDIS:129>§Cache Key Centralization a |
| For scheduled jobs, implement distributed … | `GO_SKILL#087` | `GO_SMTP:51` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_SMTP:51>§Scheduled Job Guards and S |
| For streaming or long-running generated-co… | `GO_SKILL#088` | `GO_SMTP:52` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_SMTP:52>§Scheduled Job Guards and S |
| waiting/running, partial output when usefu… | `GO_SKILL#089` | `GO_SMTP:52` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_SMTP:52>§Scheduled Job Guards and S |
| Close stream readers and reject conflictin… | `GO_SKILL#090` | `GO_SMTP:52` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_SMTP:52>§Scheduled Job Guards and S |
| For high-risk config, add typed fields, pr… | `GO_SKILL#091` | `GO_REL:117` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:117>§Release Preconditions, Dep |
| For external stateful dependency bootstrap… | `GO_SKILL#092` | `GO_REL:118` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:118>§Release Preconditions, Dep |
| validate existing resources, repair missin… | `GO_SKILL#093` | `GO_REL:118` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:118>§Release Preconditions, Dep |
| Do not stop at an `exists` check when a pr… | `GO_SKILL#094` | `GO_REL:118` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:118>§Release Preconditions, Dep |
| Comments state invariants and why, not sta… | `GO_SKILL#095` | `GO_DTP:82` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DTP:82>§Service Classification, Wr |
| A comment claiming a guarantee the code do… | `GO_SKILL#096` | `GO_DTP:82` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DTP:82>§Service Classification, Wr |
| a per-attempt timeout that is never actual… | `GO_SKILL#097` | `GO_DTP:82` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DTP:82>§Service Classification, Wr |
| in review, treat every guarantee a comment… | `GO_SKILL#098` | `GO_DTP:82` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DTP:82>§Service Classification, Wr |
| Code that will live in production must not… | `GO_SKILL#099` | `GO_DTP:83` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DTP:83>§Service Classification, Wr |
| Transitional scaffolding must state its re… | `GO_SKILL#100` | `GO_DTP:83` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_DTP:83>§Service Classification, Wr |
| When bumping a shared dependency's version… | `GO_SKILL#101` | `GO_REL:119` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:119>§Release Preconditions, Dep |
| Bump and `go mod tidy` each module to a co… | `GO_SKILL#102` | `GO_REL:119` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:119>§Release Preconditions, Dep |
| A module left on the old pin makes its mod… | `GO_SKILL#103` | `GO_REL:119` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:119>§Release Preconditions, Dep |
| Separately, a local `replace => ../sibling… | `GO_SKILL#104` | `GO_REL:119` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:119>§Release Preconditions, Dep |
| Before tagging a module in a multi-module … | `GO_SKILL#105` | `GO_REL:119` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:119>§Release Preconditions, Dep |
| build from OUTSIDE the repo so the repo's … | `GO_SKILL#106` | `GO_REL:119` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:119>§Release Preconditions, Dep |
| a bare `go build ./...` there builds only … | `GO_SKILL#107` | `GO_REL:119` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:119>§Release Preconditions, Dep |
| from a verification checkout (local `repla… | `GO_SKILL#108` | `GO_REL:119` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:119>§Release Preconditions, Dep |
| A checkout that keeps `replace` with the s… | `GO_SKILL#109` | `GO_REL:119` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:119>§Release Preconditions, Dep |
| one that keeps `replace` with the path abs… | `GO_SKILL#110` | `GO_REL:119` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:119>§Release Preconditions, Dep |
| the in-repo full suite can never catch thi… | `GO_SKILL#111` | `GO_REL:119` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:119>§Release Preconditions, Dep |
| When siblings release together and a depen… | `GO_SKILL#112` | `GO_REL:119` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:119>§Release Preconditions, Dep |
| tag and push the dependency first, then ve… | `GO_SKILL#113` | `GO_REL:119` | `rehosted` | c=1,v; old_loses=GO_SKILL:IR; new_gains=GO_REL:119>§Release Preconditions, Dep |

## `python-service-dev` (`90` derived rows)

| Before (`governing-chain-diff.py`) | Old | After | Status | Proof (Checks 1–4) |
| --- | --- | --- | --- | --- |
| For internal service-to-service calls, use… | `PY_SKILL#001` | `PY_PST:28` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:28>§Service Shape, Wrapper Min |
| Do not treat HTTP as a local shortcut: | `PY_SKILL#002` | `PY_PST:28` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:28>§Service Shape, Wrapper Min |
| use the repository/platform HTTP client wr… | `PY_SKILL#003` | `PY_PST:28` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:28>§Service Shape, Wrapper Min |
| For new backend products, implement a sepa… | `PY_SKILL#004` | `PY_PST:29` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:29>§Service Shape, Wrapper Min |
| Otherwise keep the slice inside the existi… | `PY_SKILL#005` | `PY_PST:29` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:29>§Service Shape, Wrapper Min |
| When mining a local/internal reference tre… | `PY_SKILL#006` | `PY_PST:30` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:30>§Service Shape, Wrapper Min |
| Prefer read-only tree inspection over swit… | `PY_SKILL#007` | `PY_PST:30` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:30>§Service Shape, Wrapper Min |
| When protobuf is in scope for gRPC or HTTP… | `PY_SKILL#008` | `PY_SVP:27` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:27>§Protobuf/HTTP Carrier Chec |
| any unconfirmed item is a blocker. | `PY_SKILL#009` | `PY_SVP:27` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:27>§Protobuf/HTTP Carrier Chec |
| Prefer consuming generated contract packag… | `PY_SKILL#010` | `PY_SVP:27` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:27>§Protobuf/HTTP Carrier Chec |
| When shared IDL and IDLGen repositories ex… | `PY_SKILL#011` | `PY_SVP:27` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:27>§Protobuf/HTTP Carrier Chec |
| do not create service-local private IDL co… | `PY_SKILL#012` | `PY_SVP:27` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:27>§Protobuf/HTTP Carrier Chec |
| Implement JSON-wire business API responses… | `PY_SKILL#013` | `PY_SVP:28` | `rehosted` | c=1,v(relpath_adj:../->../../); old_loses=PY_SKILL:DW; new_gains=PY_SVP:28>§Protobuf/HTTP Carrier Chec |
| when the canonical envelope applies, map d… | `PY_SKILL#014` | `PY_SVP:28` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:28>§Protobuf/HTTP Carrier Chec |
| Select the transport contract first — the … | `PY_SKILL#015` | `PY_SVP:29` | `rehosted` | c=1,v(relpath_adj:../->../../); old_loses=PY_SKILL:DW; new_gains=PY_SVP:29>§Protobuf/HTTP Carrier Chec |
| on a platform that has standardized the in… | `PY_SKILL#016` | `PY_SVP:29` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:29>§Protobuf/HTTP Carrier Chec |
| on a metadata-carrier service (the default… | `PY_SKILL#017` | `PY_SVP:29` | `rehosted` | c=1,v(relpath_adj:../->../../); old_loses=PY_SKILL:DW; new_gains=PY_SVP:29>§Protobuf/HTTP Carrier Chec |
| Boundary-exposure classification (canonica… | `PY_SKILL#018` | `PY_SVP:29` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:29>§Protobuf/HTTP Carrier Chec |
| when any canonical boundary trigger fires,… | `PY_SKILL#019` | `PY_SVP:29` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:29>§Protobuf/HTTP Carrier Chec |
| Python service diffs cite the recipe evide… | `PY_SKILL#020` | `PY_SVP:29` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:29>§Protobuf/HTTP Carrier Chec |
| service-authored proto snippets, service-l… | `PY_SKILL#021` | `PY_SVP:29` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:29>§Protobuf/HTTP Carrier Chec |
| Route/view/handler, adapter, or DTO diffs … | `PY_SKILL#022` | `PY_SVP:30` | `rehosted` | c=1,v(relpath_adj:../->../../); old_loses=PY_SKILL:DW; new_gains=PY_SVP:30>§Protobuf/HTTP Carrier Chec |
| missing evidence is an open implementation… | `PY_SKILL#023` | `PY_SVP:30` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:30>§Protobuf/HTTP Carrier Chec |
| Convert generated protobuf types at the tr… | `PY_SKILL#024` | `PY_SVP:31` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:31>§Protobuf/HTTP Carrier Chec |
| Without that record, domain code must not … | `PY_SKILL#025` | `PY_SVP:31` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:31>§Protobuf/HTTP Carrier Chec |
| Use generated or schema-owned request/resp… | `PY_SKILL#026` | `PY_SVP:32` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:32>§Protobuf/HTTP Carrier Chec |
| If domain or persistence models differ fro… | `PY_SKILL#027` | `PY_SVP:32` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_SVP:32>§Protobuf/HTTP Carrier Chec |
| New Python relational services use SQLAlch… | `PY_SKILL#028` | `PY_SAM:10` | `subsumed` | c=1,v; dedup -PY_SKILL:DW onto PY_SAM:10>§Implementation |
| use framework ORM and migrations when the … | `PY_SKILL#029` | `PY_SAM:10` | `subsumed` | c=1,v; dedup -PY_SKILL:DW onto PY_SAM:10>§Implementation |
| For new MySQL async services, prefer `asyn… | `PY_SKILL#030` | `PY_SAM:10` | `subsumed` | c=1,v; dedup -PY_SKILL:DW onto PY_SAM:10>§Implementation |
| `aiomysql` is allowed when deliberately ch… | `PY_SKILL#031` | `PY_SAM:10` | `subsumed` | c=1,v; dedup -PY_SKILL:DW onto PY_SAM:10>§Implementation |
| Do not replace an existing working `aiomys… | `PY_SKILL#032` | `PY_SAM:10` | `subsumed` | c=1,v; dedup -PY_SKILL:DW onto PY_SAM:10>§Implementation |
| Do not mix MySQL async drivers inside one … | `PY_SKILL#033` | `PY_SAM:10` | `subsumed` | c=1,v; dedup -PY_SKILL:DW onto PY_SAM:10>§Implementation |
| Define Redis keys, TTLs, and idempotency/l… | `PY_SKILL#034` | `PY_REDIS:82` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_REDIS:82>§Cache Key Centralization a |
| Define queue payloads, retry behavior, and… | `PY_SKILL#035` | `PY_BJP:38` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_BJP:38>§Queue Payload Precondition |
| Define runtime config, health/readiness, e… | `PY_SKILL#036` | `PY_TQP:74` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_TQP:74>§Release Preconditions and  |
| Avoid import-time client creation and hidd… | `PY_SKILL#037` | `PY_PST:31` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:31>§Service Shape, Wrapper Min |
| When a library reads config only from proc… | `PY_SKILL#038` | `PY_PST:31` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:31>§Service Shape, Wrapper Min |
| If a mature internal reference has stronge… | `PY_SKILL#039` | `PY_PST:32` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:32>§Service Shape, Wrapper Min |
| When no wrapper exists, add the smallest l… | `PY_SKILL#040` | `PY_PST:32` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:32>§Service Shape, Wrapper Min |
| Do not paste reference business code or pr… | `PY_SKILL#041` | `PY_PST:32` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:32>§Service Shape, Wrapper Min |
| preserve only the generic contract, such a… | `PY_SKILL#042` | `PY_PST:32` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:32>§Service Shape, Wrapper Min |
| Safety-critical fragments — exception-fire… | `PY_SKILL#043` | `PY_PST:32` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:32>§Service Shape, Wrapper Min |
| a per-call-site copy that drifts fails as … | `PY_SKILL#044` | `PY_PST:32` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:32>§Service Shape, Wrapper Min |
| If the implementation task directly mines … | `PY_SKILL#045` | `PY_PST:33` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:33>§Service Shape, Wrapper Min |
| keep only mechanisms and generic contracts; | `PY_SKILL#046` | `PY_PST:33` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:33>§Service Shape, Wrapper Min |
| remove source-identifying domains, paths, … | `PY_SKILL#047` | `PY_PST:33` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_PST:33>§Service Shape, Wrapper Min |
| For service registration, model serving, o… | `PY_SKILL#048` | `PY_AI:28` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_AI:28>§Service Registration Readi |
| For Python-hosted inference or long-runnin… | `PY_SKILL#049` | `PY_AI:29` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_AI:29>§Service Registration Readi |
| Treat generated serving configs, model pac… | `PY_SKILL#050` | `PY_AI:29` | `rehosted` | c=1,v; old_loses=PY_SKILL:DW; new_gains=PY_AI:29>§Service Registration Readi |
| When ingesting a dynamic set of headers by… | `PY_SKILL#051` | `PY_SVP:33` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_SVP:33>§Protobuf/HTTP Carrier Chec |
| do not trust the shape of externally-suppl… | `PY_SKILL#052` | `PY_SVP:33` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_SVP:33>§Protobuf/HTTP Carrier Chec |
| For finite domain values such as market, r… | `PY_SKILL#053` | `PY_SVP:34` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_SVP:34>§Protobuf/HTTP Carrier Chec |
| Transport enums, query/header strings, DB … | `PY_SKILL#054` | `PY_SVP:34` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_SVP:34>§Protobuf/HTTP Carrier Chec |
| business logic and tests reuse the domain … | `PY_SKILL#055` | `PY_SVP:34` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_SVP:34>§Protobuf/HTTP Carrier Chec |
| When a reference stack exposes unit-of-wor… | `PY_SKILL#056` | `PY_SAM:103` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_SAM:103>§Unit-of-Work Helpers, Quer |
| Service logic should enter one transaction… | `PY_SKILL#057` | `PY_SAM:103` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_SAM:103>§Unit-of-Work Helpers, Quer |
| For DB-heavy services, prefer shared unit-… | `PY_SKILL#058` | `PY_SAM:104` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_SAM:104>§Unit-of-Work Helpers, Quer |
| If the repo cannot mechanically check miss… | `PY_SKILL#059` | `PY_SAM:104` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_SAM:104>§Unit-of-Work Helpers, Quer |
| These checks should become framework or re… | `PY_SKILL#060` | `PY_SAM:104` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_SAM:104>§Unit-of-Work Helpers, Quer |
| Keep migrations, model changes, repository… | `PY_SKILL#061` | `PY_SAM:105` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_SAM:105>§Unit-of-Work Helpers, Quer |
| For Python microservice work, keep API/Ope… | `PY_SKILL#062` | `PY_SVP:35` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_SVP:35>§Protobuf/HTTP Carrier Chec |
| Queue producer/consumer wrappers should ce… | `PY_SKILL#063` | `PY_BJP:39` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_BJP:39>§Queue Payload Precondition |
| Business handlers should implement domain … | `PY_SKILL#064` | `PY_BJP:39` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_BJP:39>§Queue Payload Precondition |
| Do not rely on Redis-only, TTL-only, memor… | `PY_SKILL#065` | `PY_REDIS:83` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_REDIS:83>§Cache Key Centralization a |
| Use persistent idempotency or a state mach… | `PY_SKILL#066` | `PY_REDIS:83` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_REDIS:83>§Cache Key Centralization a |
| Commit primary mutations with audit/outbox… | `PY_SKILL#067` | `PY_SAM:106` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_SAM:106>§Unit-of-Work Helpers, Quer |
| If not possible, create a replayable repai… | `PY_SKILL#068` | `PY_SAM:106` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_SAM:106>§Unit-of-Work Helpers, Quer |
| For high-risk user-visible operations, per… | `PY_SKILL#069` | `PY_SMTP:54` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_SMTP:54>§High-Risk Operation Identi |
| Centralize Redis keys, TTLs, lock leases, … | `PY_SKILL#070` | `PY_REDIS:84` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_REDIS:84>§Cache Key Centralization a |
| Do not hard-code registry endpoints, provi… | `PY_SKILL#071` | `PY_PST:34` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_PST:34>§Service Shape, Wrapper Min |
| Missing production config for high-risk ca… | `PY_SKILL#072` | `PY_PST:34` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_PST:34>§Service Shape, Wrapper Min |
| For high-risk config, add typed settings, … | `PY_SKILL#073` | `PY_PST:35` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_PST:35>§Service Shape, Wrapper Min |
| High-risk external flows that depend on re… | `PY_SKILL#074` | `PY_TQP:75` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_TQP:75>§Release Preconditions and  |
| If that gate is unavailable, record the bl… | `PY_SKILL#075` | `PY_TQP:75` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_TQP:75>§Release Preconditions and  |
| Python AI/service-host tests that require … | `PY_SKILL#076` | `PY_TQP:76` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_TQP:76>§Release Preconditions and  |
| Keep the default fast gate on deterministi… | `PY_SKILL#077` | `PY_TQP:76` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_TQP:76>§Release Preconditions and  |
| Comments state invariants and why, not sta… | `PY_SKILL#078` | `PY_PST:36` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_PST:36>§Service Shape, Wrapper Min |
| A comment claiming a guarantee the code do… | `PY_SKILL#079` | `PY_PST:36` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_PST:36>§Service Shape, Wrapper Min |
| a per-attempt timeout that is never actual… | `PY_SKILL#080` | `PY_PST:36` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_PST:36>§Service Shape, Wrapper Min |
| in review, treat every guarantee a comment… | `PY_SKILL#081` | `PY_PST:36` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_PST:36>§Service Shape, Wrapper Min |
| Code that will live in production must not… | `PY_SKILL#082` | `PY_PST:37` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_PST:37>§Service Shape, Wrapper Min |
| Transitional scaffolding must state its re… | `PY_SKILL#083` | `PY_PST:37` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_PST:37>§Service Shape, Wrapper Min |
| When bumping a shared dependency's version… | `PY_SKILL#084` | `PY_PST:38` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_PST:38>§Service Shape, Wrapper Min |
| Keep the version consistent everywhere it … | `PY_SKILL#085` | `PY_PST:38` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_PST:38>§Service Shape, Wrapper Min |
| `pyproject.toml`, lockfile, and package `_… | `PY_SKILL#086` | `PY_PST:38` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_PST:38>§Service Shape, Wrapper Min |
| A consumer left on the old pin fails only … | `PY_SKILL#087` | `PY_PST:38` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_PST:38>§Service Shape, Wrapper Min |
| For Python package releases, this skill ow… | `PY_SKILL#088` | `PY_PST:39` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_PST:39>§Service Shape, Wrapper Min |
| route registry upload, duplicate-publish r… | `PY_SKILL#089` | `PY_PST:39` | `rehosted` | c=1,v; old_loses=PY_SKILL:IR; new_gains=PY_PST:39>§Service Shape, Wrapper Min |
| For Pydantic/OpenAPI/schema validation and… | `PY_SKILL#090` | `PY_SKILL:98` | `expanded` | c=1,superset; old_loses=PY_SKILL:RL; new_gains=PY_SKILL:98>§Reference Loading (+protobuf/gRPC handlers/adapters & manual DTO population) |

## Unchanged Surviving Carriers and Consumer Anchor Excerpts

- **Surviving Reference Carrier (`PY_SAM:10` = `skills/python-service-dev/references/sqlalchemy-and-migrations-patterns.md:10`)** for subsumed rows `PY_SKILL#028`–`PY_SKILL#033`:
  > - New Python relational services use SQLAlchemy 2.x plus Alembic by default unless the service records a deliberate alternative data-access choice; use framework ORM and migrations when the chosen framework, such as Django, owns that boundary. For new MySQL async services, prefer `asyncmy`; `aiomysql` is allowed when deliberately chosen or already established. Do not replace an existing working `aiomysql` driver solely to comply with the default. Do not mix MySQL async drivers inside one service boundary.
- **Preserved Consumer Routing & UI/UX Contract Anchors** (`register_firing_path_resolution_ok` + `test_uiux_delivery_contract.sh` + `test_routing_pointer_integrity.sh`):
  - `skills/go-microservice-dev/SKILL.md`: preserves verbatim `../product-ui-ux-design/references/delivery-contract.md`, `producer_record`, `software-architecture`, and `terminal-cli-dev` routing paragraphs.
  - `skills/python-service-dev/SKILL.md`: preserves verbatim `../product-ui-ux-design/references/delivery-contract.md`, `producer_record`, `software-architecture`, and `terminal-cli-dev` routing paragraphs.
  - Relocated cross-skill relative paths in `skills/go-microservice-dev/references/protobuf-contract-patterns.md` (`../../platform-service-connectivity/...`) and `skills/python-service-dev/references/schema-and-validation-patterns.md` (`../../platform-service-connectivity/...`) all resolve to existing files.
