# Input State Machines: Paste, Keybindings, Modal Editing

These are the full contracts for the three stateful input boundaries that `SKILL.md` names in step 5 of its Core Workflow. Load this file whenever a change touches pasting or clipboard input in a terminal, configurable keybindings, or modal (vi-like) text editing. Every bullet is an obligation, not advice.

## Paste And Clipboard Ingress

Treat terminal paste and clipboard input as a stateful input boundary that comes before normal text handling.

- **Bracketed paste** needs parser state that:
  - treats embedded escape sequences as literal content;
  - emits an explicit empty-paste event when the platform can paste non-text media;
  - deliberately flushes or cancels an incomplete paste.
- **Fallbacks for large pastes and dragged files** need:
  - bounded chunk buffering with a completion timeout;
  - a pending state that is set synchronously, so that the next key press cannot submit stale input before the paste lands;
  - cleanup of orphaned fragments of focus events or terminal responses, without dropping valid user text.
- **Probing the clipboard for media** must be opt-in by capability and platform, debounced across focus changes, rate-limited for hints, fenced by mounted state and input generation (so that a late result for an old input is dropped), and kept separate from normal text submission.
- **Handling a pasted file path or media path** must:
  - normalize quoting and shell escapes, and preserve non-media text;
  - reject files that cannot be verified or are not supported before any media is inserted;
  - enforce the size, dimension and type budgets after reading trusted bytes;
  - delete temporary artifacts on a best-effort basis;
  - route everything that the model will see through the runtime's input and attachment gate.
- **Diagnostics** may expose bounded categories, counts, capability states and sanitized failure classes. They must not expose clipboard text, filenames, local paths, raw media bytes, platform command strings, credentials, or free-form native errors.

## Configurable Keybindings

Treat configurable keybindings as a control boundary that maps input to actions.

- Validate the schema of the user's keymap before you merge it with the defaults. User overrides must be ordered, an explicit null or unbind entry must shadow the default, and duplicate raw keys must be detected before a permissive parser collapses them.
- Bind every resolved shortcut to all of these:
  - the context stack and the active mode;
  - the terminal's capabilities, and the shortcuts that the platform or the application reserves;
  - the generation (version counter) of the key parser, the keymap, the handler registration and the pending chord;
  - the command-dispatch generation, when the shortcut invokes a command.
- A reserved or non-rebindable shortcut must fail closed with an error, or show a visible warning. It must not look as if it were supported.
- Chords need prefix capture, a timeout, a way to escape or cancel, shadowing by unbind entries, and cleanup of stale pending state, so that the keys of a chord cannot leak into the prompt or another focused control.
- A hot reload must publish only a complete, parsed generation. If the config is deleted or invalid, it must reset to the defaults according to product policy. On unmount, exit and shutdown, it must close watchers, clear timers and remove handler registrations.
- Diagnostics may expose bounded warning categories, counts and display labels. They must not expose raw local config paths, binding bodies, command names, prompt text, credentials, or free-form parse errors.

## Modal Text Editing

Treat modal text editing as a state machine for a command language, not as a set of independent shortcuts.

- Track all of this state together:
  - the mode, the parse state, and the bounded count prefix;
  - the pending operator, the pending motion, and the scope and type of a text object;
  - the literal for find or replace, the last find, and the last change;
  - each register's contents and its linewise flag;
  - the insert-buffer snapshot, and the undo generation;
  - the identity of the active input, a snapshot of the cursor and text, and the grapheme and display-width model.
- Each of these events must either reset the pending command state or fence it to the original input generation: cancel, focus loss, mode switch, submit, history search, paste, composition input, external insertion, prompt replacement, unmount, and a resize that invalidates the cursor geometry.
- For operators that combine with motions or text objects, you must define:
  - inclusive, exclusive and linewise ranges;
  - the behavior on logical lines versus wrapped rows;
  - no-op behavior when a target is missing or a delimiter is unmatched;
  - how the cursor is clamped after a change;
  - the linewise behavior of registers, yank and paste;
  - boundaries that never split a grapheme.
- A repeat command may replay only a change that succeeded, and only against a compatible snapshot and generation.
- Diagnostics may expose bounded state categories. They must not expose prompt text, registers, raw command bodies, local paths, credentials, or free-form parser errors.
