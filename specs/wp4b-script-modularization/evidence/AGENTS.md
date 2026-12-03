# WP-4b (Batch 3): Evidence Agent Contract

This directory holds the evidence for `specs/wp4b-script-modularization`: the validation log (`validation.md`), plus the receipts from review, challenge and delta passes once they are issued (`reviews/*.json`).

Rules:

- **Records come from runs.** Every result row names the command that produced it and its exit status. `check-ccl-skills.sh` checks the added lines in this directory through `check_evidence_claims.py`.
- **Mutations never edit the live worktree.** Killing-mutation walks run only in temporary disposable copies outside the worktree.
- **Receipts stay as issued.** A file under `reviews/*.json` is the verbatim output of `extraction_review_gate.sh` or `review_gate.sh`. Never hand-edit or synthesize a reviewer verdict.
- **Public sanitization.** No local machine paths, private hostnames, internal aliases, tokens or credentials (`check-public-sanitization.py` and `check-ccl-skills.sh` apply).

Validation:

- `python3 -m pytest -q scripts/test_check_repo_hygiene.py`
- `python3 scripts/check-repo-hygiene.py .`
