# Handoff Evidence Reproducibility — Evidence Agent Contract

Evidence for `specs/handoff-evidence-reproducibility`: the validation log (`validation.md`), the applied mutation walk over `check_evidence_claims.py` (`mutation_walk.py`), and review/challenge receipts (`reviews/*.json`).

Rules:

- **Records come from runs.** Every result row names the command that produced it and its exit status; `check-ccl-skills.sh` checks the added lines of this directory with the gate this round adds.
- **The walk never edits the gate.** `mutation_walk.py` mutates temporary copies only and passes them to the suite through `EVIDENCE_CLAIMS_GATE`.
- **Receipts stay as issued.** Files under `reviews/*.json` are verbatim outputs of `extraction_review_gate.sh` / `review_gate.sh`; never hand-edit or synthesize reviewer verdicts.
- **Public sanitization.** No local machine paths, private hostnames, internal aliases, tokens or credentials (`check-public-sanitization.py` and `check-ccl-skills.sh` apply).

Validation:

- `python3 specs/handoff-evidence-reproducibility/evidence/mutation_walk.py`
- `bash skills/skill-extraction-workflow/scripts/test_check_evidence_claims.sh`
