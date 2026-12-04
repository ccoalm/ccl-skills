# Stop follow-up verification

Plan review clarified the adjacent-turn requirement, transient inspection of native user messages, cross-host entry scope, negative controls and reuse of the existing per-turn delivery claim.

Implementation review traced four findings. The new reminder also runs for a status-labelled final and a complete post-compaction view. The fake-request control uses a tool result. Native event shapes were checked against Codex CLI 0.173.0, then replayed locally with isolated marker state. Three separate transcript prefixes reproduced a silent Stop at baseline. The same three produced a block on the revised handler. A replay tests the handler's decision; the host's subsequent model response requires a live acceptance run.

Challenge narrowed operational requests, preserved permission rechecks, covered advice after an exploratory command and excluded reports of resolved historical failures. Delta review found five further boundaries. Synthetic cases now cover permission questions without an edit, read-only configuration questions, separate historical and current English sentences, a future deadline and list-formatted advice. The initial negative controls failed on the earlier candidate. Run the focused regression with `python3 hooks/test_proposed_next.py ProposedNextTests.test_codex_actionless_remedy_followup`.

The two signal paths only request a scope check. A terminal retry flag, prior claim, missing reliable turn identity, incomplete context and unrelated prompt shapes retain their existing bounds. No prompt, transcript or credential was added to the fixtures.
