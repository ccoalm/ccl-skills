# Terminal Side Channels: Chrome, Status, Progress, Title, Sleep Lease, Backgrounding

These are the full contracts for the terminal side channels named in step 6 of the Core Workflow in `SKILL.md`. Load this file whenever a change touches secondary guidance, status lines or footers, progress indicators or notifications, terminal or tab titles and other metadata around the output, host sleep prevention, delay or polling commands, or shortcuts that send the session to the background. Every bullet is an obligation.

In this file, *chrome* means everything that the program shows around its primary output, and a *generation* is a counter that goes up whenever the thing it belongs to is replaced, so that late results for the old one can be rejected.

Routing that applies to all sections:

- model-visible semantics → `llm-inference-integration`
- signal schemas → `platform-observability`
- rollout and default policy → `platform-release-engineering`
- incidents with stale or misleading state → `defect-diagnosis`
- a side channel that affects user attention, privacy, approval or completion state, or automation expectations → product and security review

## Tips, Nudges, And Secondary Guidance Chrome

Tips, nudges, release notes, update notices and other secondary guidance are chrome with a limited budget for interruptions, not primary output.

- Suppress or downgrade them if the context is noninteractive, automated or restricted for privacy, if the output is structured, if the terminal is narrow, or if the user has disabled them.
- Bind their display to eligibility, cache freshness, cooldown and history, and the current terminal and session generation.
- They must not steal focus, submit input, clear scrollback, pollute what the user copies, or change machine-readable output channels.
- Limit diagnostics to categories, counts, freshness state and sanitized reason codes. Leave out raw local context, filenames, command text, account state and the text of notices.

## Custom Status Lines, Footers, And Status Commands

Treat custom status lines, footers, and status commands next to the prompt as external command boundaries, not as static labels.

- Execute such a command only after the relevant gates pass: trust, source precedence, managed policy, and the user's setting to disable it.
- Send it a bounded, allowlisted snapshot of the runtime, not the full session state.
- Debounce refreshes, and cancel those in flight. Reject output that arrives after a change of session, workspace, permission mode, model, input mode, terminal generation, settings, trust or policy.
- Bound the execution time and the size of the output. Normalize multiline output before you render it, and reserve a stable footer height in fullscreen or constrained layouts.
- Ensure that status output cannot steal focus, submit input, clear scrollback, pollute what the user copies, or appear on machine-readable output channels.
- Diagnostics may expose the length of the command, the source class, counts of timeouts and cancellations, and sanitized failure categories. They must not expose raw commands, command output, local paths, session IDs, account state, cost or context contents, or free-form errors.

## Progress Indicators And Notifications

Treat progress indicators and notifications in a terminal as a side channel. They are not primary stdout, structured protocol output, content of the transcript, or proof that work was completed.

- Emit terminal status only after the capability is detected and the user and settings policy gates pass.
- Send raw control sequences through the terminal writer, not through ordinary printable output. Wrap them for multiplexed terminals when required. Keep a fallback signal deliberately raw only when wrapping would break that fallback.
- Progress needs bounded state values, and percentages, where there are any, must be clamped. It must be cleared explicitly on success, error, cancellation and unmount, and when the terminal does not support it. No stale indicator may remain after the owning operation, session or input generation changes.
- Notifications are for the user's attention, not for the model's context. They must not steal focus or submit input, and must degrade quietly where they are not supported.
- Diagnostics may expose counts, and bounded categories for terminal capability, state and fallback. They must not expose the text of notifications, raw progress messages, command text, local paths, account or session identifiers, the bytes of control sequences, credentials, or free-form terminal errors.
- The routing above also covers how progress is exposed to the model, incidents with *noisy* status, and notifications or terminal status that affect user attention, privacy or automation expectations.

## Terminal Title And Declarative Chrome Metadata

Treat the terminal title, the tab title, the sidebar status, status labels next to the prompt and similar declarative metadata as side channels. They are not stdout, protocol frames, content of the transcript, copied user content, evidence that the model can see, or proof that a task is finished.

- Emit them only through the terminal writer or the platform's title path, and only after the capability, terminal, multiplexer, settings, trust, managed-policy, privacy, entrypoint and owner-generation gates pass.
- In a multiplexer, they need the correct passthrough wrapping and escaping, or must be disabled or use a safe fallback. Where they are unsupported or disabled, do nothing, clear only the state that belongs to the owner, or fall back safely; never write printable output instead.
- Labels in a title or status must be bounded, allowlisted by source class, and stripped of style, control, hyperlink and hidden-text payloads before they are emitted. They must not be able to imitate prompts, approvals, errors or completion.
- A status line that is backed by a command remains an external command boundary, under the section on custom status lines above. After the output of the command is authorized and normalized, this section only adds the obligations for its display: freshness, rejecting stale output, a stable layout, and no pollution.
- Define explicitly how stale state that the session owns is cleared, without clearing unrelated state of the user or the terminal. This applies when the value becomes null, the feature is disabled, the owner changes, the component unmounts, the program exits normally or recovers from a crash, and when the terminal does not support the feature.
- Diagnostics may expose counts, and bounded categories for capability, source class, timeout or cancellation, and clearing or fallback. They must not expose the raw text of titles or status, command text, command output, prompt text, local paths, workspace or branch names, account or session identifiers, control bytes, credentials, or free-form terminal errors.
- In addition to the routing above, the visual meaning of this metadata goes to `product-ui-ux-design`. Require a security review if the metadata can expose sensitive context or cause confusion about approval or completion state.

## Host Sleep Prevention As A Resource Lease

If you keep the host awake during long-running terminal work, treat this as a lease on a local resource, not as a convenience that is always on.

- Acquire the lease only while foreground work is actually active. Do not hold it while you wait for user approval, a local dialog or idle input, or for background work that has its own contract for resuming.
- Bind the acquisition to the session and process identity, the active-work generation, the platform capability, the product setting or policy generation, and the cleanup generation.
- Use reference counting, or an equivalent form of ownership, so that overlapping work does not release the lease early. The release must be idempotent on normal completion, error, user interrupt, unmount, cancellation by the parent, shutdown, and stale active-work state.
- Helper processes, timers and native assertions must have a bounded lifetime, or clean themselves up if they are orphaned because the process died abruptly. They must not keep the CLI process alive by themselves. They may restart or refresh only while the lease is still owned and everything it is bound to still matches.
- If the platform is unsupported, a helper is missing, or spawning, killing or cleaning up fails, degrade without blocking the task or polluting the transcript.
- Diagnostics may expose counts, and bounded categories for platform, capability and state. They must not expose raw helper commands, process IDs, local paths, account or session identifiers, exact durations of private activity, or free-form native errors.
- In addition to the routing above, active-work semantics go to `llm-inference-integration` if they affect when a model turn or task counts as finished, and incidents with a stale lease or a drained battery go to `defect-diagnosis`. Require product and security review if preventing sleep changes what users expect about power, privacy or device control.

## Delay Commands, Polling, And Auto-Backgrounding

Treat shell commands that only delay, and patterns that delay and then check, as something that blocks the foreground turn, not as useful progress.

- If a background or monitor mechanism is available, detect a leading delay command before execution. Allow short, bounded delays for pacing. Reject a longer leading delay, and offer a repair path that preserves the intended follow-up check or stream watch.
- Do not automatically background pure delay commands, or commands whose semantics depend on staying in the foreground. If the user explicitly asks to run such a command in the background, it may still run there under the ordinary contract for background tasks.
- For other long-running commands, automatic backgrounding must be gated by the command class, the entrypoint or mode, user and managed settings, the registration state of the task, and the generation of the current tool invocation.
- If a foreground task is already registered, detach that same task in place instead of starting it again. Preserve its task ID, output location, cleanup owner, progress stream and completion notification. Wake any progress loop that is waiting, so that the tool result promptly records that the task went to the background.
- The lifecycle of a background task must:
  - flush the output before it reports the task as finished;
  - keep the final output (tracked by cursor or digest) until every required consumer (UI, model, SDK or control stream, transcript, support artifact) has acknowledged it, or has explicitly skipped it and recorded a typed reason for the degraded result;
  - mark the outcome as unknown instead of deleting the only proof behind a claim of completion or failure.
- Suppress duplicate completion or stop notifications with an atomic marker. If you suppress noisy shell output, the SDK or control stream must still be told that the task terminated. When the owning agent or session exits, clean up the child processes and queued notifications that belong to it.
- A watchdog for stalled output may notify only after it has detected a stable idle state in two phases, bound to the task ID, the output generation, the read cursor, and the progress or event generation. Check the same values again immediately before you emit the notification. Cancel on any appended output or progress, and on any change of status, session or owner. Bind the one-shot marker to that generation, and never let a late warning about a waiting prompt fire after the work has resumed or completed.
- A stalled-prompt notification that carries no status must not look like completion or failure, and must not leak the raw prompt, output or paths.
- If backgrounding is disabled, unavailable, stale, or denied for the command class, keep the command in the foreground and show bounded guidance. Do not invent a detached task.
- Diagnostics and telemetry may expose sanitized command classes, backgrounding-reason and status categories, counts, and bounded durations. They must not expose raw command text, arguments, output contents, the last lines of prompts, local paths, task IDs, credentials, or free-form shell errors.

## Session-Background Shortcuts

Treat shortcuts that send the session to the background as terminal control boundaries with an explicit priority, not as ordinary input.

- If a foreground shell or tool task is active, the shortcut must first apply to that task, through the contract for backgrounding tasks, before it can background the session's main query.
- The session itself may go to the background only if a model turn is in progress, no foreground task with a higher priority owns the shortcut, and the current entrypoint, terminal, user setting and policy enable the feature.
- Tie confirmations and double presses to the input generation, focus state, terminal mode and shortcut configuration, so that they do not swallow ordinary text editing, navigation in scrollback, or reserved terminal prefixes.
- Hints must be chrome. They must not steal focus, submit input, clear scrollback, pollute what the user copies, pollute stdout or protocol output, or leak raw prompt text or session data. In an unsupported, disabled or stale context, do nothing or show bounded guidance; do not change who owns the task.
- How a shortcut is displayed in a multiplexer or after remapping is presentation only. It must not widen the set of accepted input.
- How the model sees the handoff between foreground and background session, and the transfer of queued notifications, goes to `llm-inference-integration`. Rollout defaults, signal schemas, incidents with a stale or lost background session, and privacy and security review go to the usual platform and review owners.
