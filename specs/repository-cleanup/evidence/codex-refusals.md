# Statements about refusals in Codex

The description of the Codex plugin and a comment in `hooks/guard-merge-authorization.sh` said that Codex runs the hooks but does not enforce a refusal. Both are corrected. The change has no effect on what the hooks do.

## What was checked

Local sessions of December with Codex 0.179.0 show refused shell commands and refused edits. The tool result reads "Command blocked by PreToolUse hook:", followed by the reason that the hook gave. For edits, the first source-edit checkpoint reported "this edit attempt did not execute".

No session was looked at for a refused edit in the strict mode of the owner-dispatch check, or for a refused end of a turn. `scripts/owner-dispatch/README.md` ("Claude only") and `hooks/owner-dispatch-stop.sh` ("advisory on Codex") make statements about these cases; they are unchanged.

## Reviews

- Gemini review: one P2 finding and three P3 findings. The P2 finding asked whether Codex shows the reason of a refusal; the sessions above show that it does. The other three asked for more hosts in the comment, and for corrections in the two files named above.
- Gemini challenge, after those corrections: one P1, one P2 and one P3 finding. The corrections claimed more about strict mode, the end of a turn, OpenCode and Antigravity than had been checked.
- Gemini review of a narrower wording: one P1, three P2 and one P3 finding, again about these claims and about this record.

After that, the changes to the two files and the sentence about OpenCode and Antigravity were taken back, so that only the two checked statements remain. That step was not reviewed again.
