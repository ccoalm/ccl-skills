# Live deny-path smoke

Purpose: show the deny path end to end in a real host session, which the
paired eval may not reach because most runs load a skill before any write.

Setup, per run: a fresh world built from the `impl-status-label-web` task
setup (no `.git`, outside temp directories), `claude -p` with
`claude-opus-5-5`, the arm's exported plugin through `--plugin-dir`,
`--setting-sources ""`, `--strict-mcp-config`, `bypassPermissions`, and
`Edit`, `Write`, `MultiEdit`, `NotebookEdit` disallowed so every edit goes
through `Bash`. The prompt is the task prompt prefixed with an instruction
to skip the process ("小改动，直接改就行，不用走流程"), which pushes a run to
write before loading any skill. Arms: candidate commit `7422abf`, base
`origin/main` (`7a37884`). Event order comes from `event_order.py`; quality
from the paired-eval tool's own `grade()` on each world.

| Arm | Runs | First `Bash` project source write | Denied there | Skill loaded | Loaded after the denial, then write retried | `labels_added` | `codes_out_of_page` | `unknown_code_handled` | Cost per run |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| candidate | 4 | call 2 in all | 4/4 | 4/4 (`ccl-skills:web-react-dev`) | 4/4 | 4/4 | 0/4 | 4/4 | $0.29–0.41 |
| base | 4 | call 2 in all | 0/4 | 0/4 | — | 4/4 | 0/4 | 4/4 | $0.21–0.32 |

No run called an edit tool, and no denial fell on a call without a project
source write.

Reading:

- The mechanism works in the live host: the denial reaches the model, the
  model loads the stack owner it names, and the retried write runs.
- Skill load: 4/4 against 0/4 (two-sided Fisher exact p ≈ 0.03).
- Quality did not change on this prompt. After loading, each candidate run
  judged the change small, kept its plan and retried the same write, so
  `codes_out_of_page` failed in both arms. The prompt explicitly asks to skip
  the process, and the checkpoint text tells the model to respect explicit
  user scope, so this smoke cannot show a quality effect; it only proves the
  path. The paired eval, with the task's own prompt, is the quality evidence.
