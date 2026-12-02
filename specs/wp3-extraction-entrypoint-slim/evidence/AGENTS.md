# WP-3 Evidence Agent Contract

Evidence directory for `specs/wp3-extraction-entrypoint-slim`: the obligation-preservation ledger (`obligation-preservation.md`), the budget, anchor, load-trigger, and reference-hygiene verifier (`verify_wp3_firing_order.py`), the validation log (`validation.md`), and review/challenge receipts (`reviews/*.json`).

Rules:

- **Archive-bound verification.** `verify_wp3_firing_order.py --repo <dir> --self-test` reads `<dir>` and exits non-zero when `skills/skill-extraction-workflow/SKILL.md` exceeds byte or gate-word caps, any non-ledger `references/*.md` exceeds `500` physical lines, any externally pinned phrase/anchor regresses, a co-located 1-hop load trigger is missing from its governing section/step, a referenced Markdown target is missing, or a reference file points at itself. Durable closeout evidence runs against a `git archive` export of the candidate commit into an empty directory passed as `--repo`.
- **Receipts stay as issued.** Any files under `reviews/*.json` are verbatim outputs of `extraction_review_gate.sh` / `review_gate.sh`; never hand-edit or synthesize reviewer verdicts.
- **Public sanitization.** Keep all artifacts in this directory free of local machine paths, private hostnames, internal aliases, tokens, or credentials (`check-public-sanitization.py` and `check-ccl-skills.sh` apply).
