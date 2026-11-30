# WP-2a Evidence Agent Contract

Evidence directory for `specs/wp2a-client-entrypoints-slim`: zero-loss obligation-preservation tables (`obligation-preservation-{app,miniapp,web}.md`), the deterministic workflow-stage firing-order and reference-hygiene verifier (`verify_wp2a_firing_order.py`), validation log (`validation.md`), and controller review/challenge receipts (`reviews/*.json`).

Rules:

- **Candidate-bound verification.** `verify_wp2a_firing_order.py` resolves `--rev <rev>` to an immutable commit/tree OID, enumerates `skills/<slug>/references/*.md` directly from that revision's Git tree (or the clean repository working tree when `--rev` is omitted), fails closed on any missing blob or section boundary, verifies co-located same-bullet stage triggers plus relative/Markdown self-link absence across `11` checks, and exposes `--self-test` for differential mutation verification.
- **Immutable controller receipts.** Files under `reviews/*.json` are verbatim JSON outputs emitted by `extraction_review_gate.sh` and `review_gate.sh`; never hand-edit or synthesize reviewer verdicts.
- **Public sanitization.** Keep all artifacts in this directory free of local machine paths, private hostnames, internal aliases, tokens, or credentials (`check-public-sanitization.py` and `check-ccl-skills.sh` apply).
