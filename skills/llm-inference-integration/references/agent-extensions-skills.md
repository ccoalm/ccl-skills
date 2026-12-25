# Agent Dynamic Extensions And Skills

## Dynamic extensions and locally loaded skills

Treat dynamic extensions, locally loaded skills, connector-discovered skills, and extension-provided commands/hooks/tool servers as a control plane for model-visible capabilities. Classify every contribution by:

- its source type, principal/workspace scope, trust level, policy owner, and install path;
- its manifest/schema version, whether it is enabled or disabled, and whether it lasts only for the session or is persisted;
- whether it can inject instructions, run code, alter settings, or expose tools.

Disabled, unavailable, policy-blocked, dependency-demoted, plugin-only-restricted, or cache-missing sources must not contribute model-visible descriptions, tools, hooks, settings, or prompt content.

## Extension install, update, and reload

Extension install, update, and reload paths need explicit cache and trust semantics.

- **Cache.** Never let a cache-only startup path fetch or install fresh remote code. Never let a full refresh satisfy a later cache-only caller with stale policy or settings state unless the refreshed result also cleared the dependent prompt, tool, settings, and skill caches.
- **Running agents.** Preserve a session snapshot for agents that are already running when a background update writes a new version to disk. Require an explicit reload, restart, or generation change before the model sees the new capability set.
- **Paths.** Path materialization must validate catalog/source-relative paths, reject traversal, sanitize cache path components, and remove or ignore source-control metadata. It must treat symlink, dangling symlink, hardlink, archive extraction, and preloaded-cache containment as security boundaries.
- **Publishing an update.** Materialize updates in a staging location, and validate containment and manifests before publication. Publish by atomic generation swap, and reject incomplete markers. Keep the prior valid generation until the new one is proven loadable. Fail closed rather than boot from a damaged capability graph.
- **Overrides.** An extension directory supplied by the user or the session may override ordinary installed sources only within that session. Managed or policy-locked sources win even when local paths collide.

## Extension manifests and skill bodies as untrusted

Treat extension manifests, skill frontmatter, and skill bodies as untrusted routing and instruction metadata unless their source has been reviewed under the active trust policy. Before they enter routing or execution, validate the JSON/YAML shape, names, duplicate capability identifiers, path filters, allowed-tool declarations, model or effort selectors, shell settings, hooks, settings overlays, bundled tool-server definitions, and prompt-like instruction content.

Remote, connector-supplied, workspace-local, session-supplied, or otherwise unreviewed skills must not execute inline shell, hook commands, shell-capable command blocks, or bundled code unless they have an explicit reviewed execution policy. Local bundled code still needs declared capabilities, short-lived credentials, sandboxing, and execution-time authorization.

Skill and extension descriptions are routing inputs, not authority. They may affect model selection, but must not grant permissions, widen tool scope, bypass human approval, or override system/developer/current-user policy.
