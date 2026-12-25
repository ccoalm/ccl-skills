# Agent Model-Visible Instruction Composition

## Model-visible instruction-layer composition

Treat the composition of model-visible instruction layers as a control plane, not as string concatenation. Before rendering, build an explicit precedence lattice:

- **The floor** is the set of non-overridable constraints: system, developer/product, managed policy, safety, permission, privacy, data residency, tool finality, and truthful reporting.
- **Current user intent** may refine the task only inside that floor.
- **Lower-precedence inputs,** unless an explicit policy grants a narrower authority, are workspace/project/user/plugin/config files, agent prompts, mode instructions, output style text, tool and hook context, memory, retrieved content, and append/addendum layers.

Current-user instructions and every lower-precedence layer must fail closed or be labeled as data when they conflict with higher-precedence constraints. Neither current-user instructions nor lower-trust output styles, agents, plugins, project/user files, hooks, retrieved content, memory, or append prompts can override or suppress instructions on managed policy, safety, permission, privacy, tool finality, data residency, or truthful reporting.

Before an instruction source reaches the model, classify it by source type, principal/session/workspace scope, trust level, policy owner, install or file identity, content digest or snapshot generation, mode/output-style/agent identity, and static versus dynamic cache scope.

File-backed, markdown-configured, output-style, agent, mode, or config-file instruction sources need fresh read authorization, source-scope validation, canonical containment, source-scope labels, symlink/hardlink and time-of-check/time-of-use rejection, stale-snapshot rejection, and lower-precedence untrusted labeling unless an explicit policy makes them authoritative.

An output style, mode, or agent definition that removes or replaces base coding/task instructions requires an allowlisted product policy. It must still preserve safety, authorization, privacy, tool-use, finality, and truthful-reporting constraints.

Partition or invalidate prompt-prefix and section caches by source digests, trust tier, principal, workspace/root, privacy state, policy generation, capability/tool generation, model/prompt generation, mode, output style, agent identity, and dynamic-section generation. Late-changing sources must be explicitly uncached or cache-breaking, with a reason.

Diagnostics may expose bounded categories, counts, precedence classes, and non-reversible digests. They must not expose raw prompt text, local paths, internal mode/style/agent identities (public tool-contract discriminators are governed by the next section), free-form file errors, branch names, credentials, or sensitive config values.

## Write model-facing text from the model's perspective; wording is behavior

Author every model-visible surface — system-prompt sections, tool names and schema descriptions, tool results, and diagnostics returned to the model — in the vocabulary of the model's task and of the tool contract it must invoke.

- **Keep out implementation-only concepts:** names of internal plugins, transports, renderers, or host mechanics that the model can neither act on nor needs to construct a valid call. They belong to the consumer/renderer that owns them, and exposing them degrades tool selection.
- **Keep every discriminator** the model must understand to select the tool or build valid arguments, even when it is a UI mode, a plugin, or a wire/schema field name the tool legitimately takes as input. The test is "actionable through this tool's contract or part of the user's task", not "sounds like implementation".
- **Reconcile this with the diagnostics rule above.** A discriminator that is part of the **public, authorized tool contract** may appear in the schema and in a bounded repair diagnostic ("unknown value for `<field>`; allowed: …"). Internal mode/style/agent/plugin identities, local paths, and sensitive values stay out of diagnostics regardless. When a name is both actionable and identity-revealing, expose it only through the tool contract's declared enum/schema, never through free-form diagnostic text.

Treat the wording of model-visible text as behavior, not copy. A change to a prompt section, a tool description, a result rendering, or a model-visible diagnostic is a behavior change and needs evidence proportional to what it can move:

- A snapshot/golden of the text is a review aid that catches unreviewed drift. Pin it verbatim only for wording that passes `testing-strategy`'s documented-contract / past-defect keep test; otherwise it is a change-detector.
- The behavioral claim ("selection/arguments/outcome unchanged or improved") is carried by a replay or eval that exercises the affected mode with behavioral assertions (see `model-prompt-evaluation.md`). A snapshot updated alongside a wording change proves nothing about behavior.

"Reworded the description" without either is an unreviewed behavior change.

Corollary for reviewers: before checking anything else, inspect the exact prompts, tool schemas, results, and diagnostics the model receives across the affected modes, and flag implementation-only concepts, not legitimate contract discriminators.

## Slash commands and skill invocation

Treat slash commands, local commands, prompt-backed skills, workflow commands, keybinding-triggered commands, and command-like remote or bridge invocations as a control plane for capabilities and actions, not as a list of text aliases.

Bind every command registry snapshot and invocation to:

- principal/session/workspace, and entrypoint mode;
- command source identity, source trust tier, and registry/cache generation;
- command name plus alias/user-facing-name resolution, and availability and enablement generation;
- user-invocable flag, model-invocable flag, hidden/help visibility, and bridge-safe and remote-safe allowlists;
- immediate/queued execution mode, sensitive-argument policy, permission policy, and allowed-tool scope;
- lazy-load module generation, tool-schema/capability generation, hook-set generation, and command completion generation.

A command visible to users is not automatically visible to the model, bridge, remote client, keybinding, or sub-agent. Each surface needs an explicit allow path, and disabled/hidden/user-only/model-disabled commands must fail closed after every registry refresh.

Immediate commands that bypass queueing must be opt-in and have bounded side effects. Before execution, they must revalidate the finalized input snapshot, pasted-content expansion, prompt stash/restore state, loading state, command generation, and current policy.

Prompt-backed skills that inject model-visible content, hidden meta messages, scoped tools, hooks, forked agents, or model/effort overrides must label their source and generation, preserve lower-precedence untrusted content, and reauthorize before granting scoped tool rules or registering hooks.

Command completion callbacks that append transcript entries, hidden model-visible messages, or next input, or that submit a query automatically, must bind to the original command invocation identity, args digest, session/incarnation, command generation, and current privacy/policy state. Stale, duplicate, late, or post-abort completions must be ignored or surfaced as uncertainty.

Redact sensitive command args, command bodies, plugin/source names, local paths, raw prompts, hidden meta-message bodies outside their intended model-visible channel, and free-form command errors from user-visible transcript renderings, telemetry, logs, search indexes, and diagnostics, unless explicit product policy requires a visible record.
