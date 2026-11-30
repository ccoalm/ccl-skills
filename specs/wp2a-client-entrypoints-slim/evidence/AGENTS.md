# WP-2a Evidence Agent Contract

Evidence directory for `specs/wp2a-client-entrypoints-slim`: zero-loss obligation-preservation tables (`obligation-preservation-{app,miniapp,web}.md`), the deterministic workflow-stage firing-order and reference-hygiene verifier (`verify_wp2a_firing_order.py`), validation log (`validation.md`), and controller review/challenge receipts (`reviews/*.json`).

Rules:

- **Candidate-bound verification.** `verify_wp2a_firing_order.py` reads committed Git blobs via `--rev <sha>` (or the clean repository working tree when `--rev` is omitted) and exits non-zero whenever a governed decision-stage pointer or reference self-pointer invariant regresses.
- **Immutable controller receipts.** Files under `reviews/*.json` are verbatim JSON outputs emitted by `extraction_review_gate.sh` and `review_gate.sh`; never hand-edit or synthesize reviewer verdicts.
- **Public sanitization.** Keep all artifacts in this directory free of local machine paths, private hostnames, internal aliases, tokens, or credentials (`check-public-sanitization.py` and `check-ccl-skills.sh` apply).
