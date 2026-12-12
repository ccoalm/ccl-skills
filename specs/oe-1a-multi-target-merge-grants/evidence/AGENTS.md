# Batch 1a (`OE-1.3`): Evidence Agent Contract

This directory holds validation evidence (`validation.md`) and verbatim cross-family review receipts (`reviews/*.json`) for `specs/oe-1a-multi-target-merge-grants/plan.md`.

Rules:

- **Records come from runs.** Every recorded command and exit status in `validation.md` reflects actual execution output, checked by `check_evidence_claims.py` via `check-ccl-skills.sh`.
- **Mutations never edit the live worktree.** Killing-mutation walks run only in disposable copies outside the worktree.
- **Receipts stay as issued.** Files under `reviews/*.json` are verbatim outputs of `extraction_review_gate.sh` / `review_diff.py` and are never hand-edited.
- **Public sanitization.** No local machine paths, private hostnames, internal aliases, session metadata, tokens, or credentials (`check-public-sanitization.py` and `check-ccl-skills.sh` apply).

Validation:

- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`
- `python3 scripts/check-public-sanitization.py .`
