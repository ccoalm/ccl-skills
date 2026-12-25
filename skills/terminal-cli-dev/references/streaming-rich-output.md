# Streaming Rich/Markdown Output Into Scrollback

This is the full contract for streaming rich content (markdown) into append-only scrollback. Step 6 of the Core Workflow in `SKILL.md` refers to it. Load this file whenever a change streams model output, fetched text, or any other rich content that arrives incrementally into a terminal.

The general invariant: **never commit content whose shape can still change to a surface you cannot rewrite; keep it mutable until it is stable.** Split the stream into a *stable* region that is committed and a *tail* that is mutable, because a later token can change the shape of earlier output, and you cannot un-print scrollback. (In a web page or a chat app, the whole subtree re-renders cheaply. Terminals need this discipline because their scrollback is append-only.)

## Commit At Structural Boundaries, Not On Every Token — With One-Line Lookbehind

Buffer what arrives, and re-render or commit only *complete lines*: wait for the newline, and keep the incomplete last line in the tail.

A complete line is still not safe to commit until the *next* line proves that the two do not form a construct that changes its meaning. A `Title` line followed by `---` becomes a setext heading, and a line followed by the delimiter row of a pipe table becomes the header of that table. So hold back at least one settled line: commit line N only when line N+1 shows that N is not the anchor of a setext heading, a table or a continuation.

Re-render the still-mutable part from the accumulated source instead of appending raw deltas, so that inline markdown that is completed in the middle of a line renders correctly.

## Hold Back Deferred-Resolution Constructs Until They Resolve

Hold back every construct whose later content changes the shape of earlier output, until it is resolved. This is a *class*, not a fixed list. Markdown has several such constructs, and if you commit early, you print something that later tokens prove wrong:

- The column widths of a table change when a new row arrives.
- A setext heading rewrites its title line.
- A reference-style link (`[docs]` … later `[docs]: https://…`) should have been a hyperlink.
- The tight or loose spacing of a list flips when a blank line or a sub-paragraph comes later.

A table that is half built, or a paragraph that is committed too early, is output that you cannot un-print.

You cannot list them all, so prefer one of two strategies over special-casing each construct:

- (a) Render in a **streaming-invariant** form that does not depend on content that has not arrived yet. For example, resolve only inline and closed constructs, and do not try to resolve reference links or setext headings during the stream.
- (b) If you do want the rich form, **detect the construct as it opens and keep it in the mutable tail until it is resolved or the stream ends**, within the limits of the next section.

Scan for these patterns only outside open code fences.

## Bound The Held Tail And The Re-Render Cost

Never hold back or re-parse without a limit. Otherwise a table that takes minutes, or a code fence that is never closed, is held from its first line forever: nothing is committed, the buffer grows without bound, and the user sees a frozen tail.

- Cap the held region by lines, bytes or elapsed time. When it exceeds the cap, stop holding and commit the oversized block in a simpler form that is safe to stream: plain or preformatted text. A table that does not reflow is better than an endless tail and a memory leak.
- The same cap protects against a **CPU** DoS through re-rendering. The mutable tail is re-rendered from the accumulated source on every delta. Adversarial markdown (deeply nested brackets or emphasis, pathological reference or table syntax) can therefore cause O(n²) or worse parsing or regex work on each tick, and freeze the terminal. Use a parser with linear or bounded time, cap the size and time of a render per tick, and fall back to plain text above the cap. Never rerun an unbounded parse over an ever-growing tail on every token.

## Finalize Flushes The Remainder

When the stream ends, render and commit whatever is left in the tail. This includes a last line without a newline, and any held-back block that is still open, which you render as well as you can.

## Sanitize Terminal Control Sequences Out Of Streamed Content — A Security Boundary

Streamed primary content (model output, fetched text, user text) is untrusted and can contain raw escape or control bytes. `ESC[2J` clears the screen, sequences that move the cursor overwrite earlier output, OSC 52 writes to the user's clipboard, OSC 8 injects hyperlinks, and a forged sequence can imitate a prompt or an approval line.

- If you render those bytes as if they came from the renderer, the author of the content controls the terminal. Before you render streamed content, strip or visibly escape all control sequences, and emit only styling that belongs to the renderer and is on an allowlist (the SGR style codes and colors *you* chose, the hyperlinks *you* built).
- This is not the same as stripping ANSI codes to measure the width. The goal here is to deny the content any terminal capability, not just to count cells.
- Stripping control bytes is necessary but not sufficient. The general rule is that **untrusted streamed content must not be able to deceive through the terminal**, and raw escapes are only one way to do that. Others are:
  - **Imitating the interface in plain text**: printing `Approve command? [y/N]` or `Password:`, which reads like a real prompt.
  - **A display that differs from the bytes**: bidirectional override controls, zero-width or invisible format characters, and confusable homoglyphs make the *displayed* line differ from the *copied* one. This is the "Trojan-source" class: a command that looks safe on the screen hides or reorders a malicious suffix that appears when it is pasted.
- The defenses are:
  - Render untrusted streamed output inside a clearly delimited content region. For prompts, approvals and status chrome, use styling and layout that only the renderer can produce, so that the user can always tell agent or remote output from the terminal's own UI.
  - Visibly escape bidirectional override controls, and zero-width or invisible format characters. Where commands or code are shown, these are unambiguously deceptive.
  - *Flag or annotate* suspicious homoglyphs instead of silently normalizing them. They are legitimate Unicode: normalizing all of them corrupts real content, and still cannot guarantee that what is displayed matches what is copied in every font and locale.
- Treat every new way for content to influence the terminal as the same boundary, not as a new special case.

## Pace The Commit Drain Adaptively, Source-Agnostically

Drive the commits from a FIFO queue of settled lines stamped with their arrival time. Under a light load, drain about one line per display tick, for a smooth pace. When the queue depth or the age of the oldest line crosses a threshold, switch to catch-up mode and drain the backlog, so that the visible lag shrinks. Base the decision only on queue pressure, not on who produces the content or on a hardcoded throughput target.

## Don't Bake Width Into Committed Rich Output

You cannot undo width-dependent formatting that is already in scrollback. A line that was hard-wrapped or padded for 120 columns stays misaligned after the terminal shrinks to 80, and copying it gives broken text. (Soft-wrapped output is different: many terminal emulators reflow it when they are resized. Only the hard wraps and the padding that the renderer adds are stuck, not all committed text.)

So prefer output that can be soft-wrapped, and let the terminal reflow it. Or treat the render width as part of the committed artifact, and accept that a later resize does not realign that block. The mutable tail *does* re-render on a resize; only the committed region is stuck. That is one more reason to keep blocks that depend on the width, such as tables, in the tail until the stream ends.
