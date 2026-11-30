# WP-2a Evidence Agent Contract

Evidence directory for `specs/wp2a-client-entrypoints-slim`: zero-loss obligation-preservation tables (`obligation-preservation-{app,miniapp,web}.md`), the deterministic workflow-stage firing-order and reference-hygiene verifier (`verify_wp2a_firing_order.py`), validation log (`validation.md`), and controller review/challenge receipts (`reviews/*.json`).

Rules:

- **Candidate-bound verification.** `verify_wp2a_firing_order.py` emits candidate-grade results (`wp2a_firing_order_ok`) only from an immutable Git tree snapshot whose regular verifier blob matches the running script: a committed revision via `--rev <sha>`, the effective Git index commit tree via `--staged` (`git write-tree`, honoring `GIT_INDEX_FILE` and omitting `intent-to-add` entries), or a clean repository working tree verified against `HEAD` (evaluating `HEAD^{tree}` after clean bundle comparison) when `--rev` and `--staged` are omitted. Passing `--allow-dirty-worktree` is diagnostic-only (`mode=diagnostic`, emitting `wp2a_firing_order_diagnostic_ok`) and never counts as candidate evidence.
- **Immutable controller receipts.** Files under `reviews/*.json` are verbatim JSON outputs emitted by `extraction_review_gate.sh` and `review_gate.sh`; never hand-edit or synthesize reviewer verdicts.
- **Public sanitization.** Keep all artifacts in this directory free of local machine paths, private hostnames, internal aliases, tokens, or credentials (`check-public-sanitization.py` and `check-ccl-skills.sh` apply).
