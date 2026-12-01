# Challenge 1 dispositions

- Pass: `extraction_review_gate.sh --mode challenge --base origin/main` with a focus on the parser trust boundary, eligibility across hosts and `cwd` layouts, and the push-limit wording; reviewer Codex (OpenAI family).
- Reviewed commit: `8f93eb4` (review fixes applied). Result: `findings`, 1 P1 and 4 P2. Record as issued: `challenge-1.json`.
- A first attempt stopped before any reviewer ran (controller-derived owner `terminal-cli-dev` missing from the self-review) and is not counted.

| # | Sev | Finding | Disposition |
| --- | --- | --- | --- |
| 0 | P1 | "Keep the changes local" becomes keep-worktree; a push could happen while a required review is pending | Split. The keep-local reading is the requester's explicit direction and stays; an explicit no-push for the task still binds. Fixed: the push precondition names the required reviews in session-policy, the recheck text and a pin |
| 1 | P2 | A script can read a skill and discard the result before the model sees it | Kept as a known limit in the plan: effect is a reminder or a skipped replan checkpoint after a deliberate read-and-discard |
| 2 | P2 | A null change entry counts as an edit; fixtures reuse one item id | Fixed both. Conflicting completions for one item are not handled: the host writes these records |
| 3 | P2 | A NUL in a command directory can make the summary raise | Fixed: such a directory is unusable; test added |
| 4 | P2 | Edits in a sibling worktree outside `cwd` are not project edits | Kept as a known limit in the plan: Codex workers run with `cwd` set to the worktree they edit |
