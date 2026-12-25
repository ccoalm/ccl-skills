# Release Evidence Workflow

A release document must distinguish the depth of its evidence from its conclusions.

Evidence classes:

- `commit-log`: the commits in the release range were inspected.
- `changed-file-summary`: the paths, status and diff stats of the changed files were inspected.
- `line-level-diff`: the relevant hunks were inspected.
- `config-surface`: config definitions, defaults, usages and deploy-time injection were inspected.
- `ci-observed`: CI or test output was read.
- `runtime-observed`: live or staging runtime state was read.
- `doc-readback`: the edited section of the document was fetched after the edit.

Rules:

- “No config change” requires `config-surface` evidence, not memory.
- “Tests passed” requires a specific run that you observed.
- A release document that covers scope, verification or handoff must have a testing-scope section. That section describes planned coverage; it is not evidence of verification. List it as executed verification only after a concrete run or an observed result exists.
- “Script not needed” must become either “script absent/not touched” or “script exists and is intentionally not run this release”.
- Deferred flags, workers, queues and scripts still belong in the document when the diff contains the capability.
- Do not make a module-level diff review sound like a full line-by-line audit.
- If the evidence covers much more than the intended release, or the target or base ref has changed since the document was drafted, stop and hand scope confirmation back to `release-coordination`. Do not silently rewrite the document as if the scope were settled.
