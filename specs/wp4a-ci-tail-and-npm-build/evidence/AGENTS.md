# WP-4a (Batch 4) — Evidence Agent Contract

Evidence for `specs/wp4a-ci-tail-and-npm-build`: the validation and benchmark log (`validation.md`) and dual-track review/challenge receipts (`reviews/*.json` when issued).

Rules:

- **Records come from runs.** Every result row names the command that produced it and its exit status; `check-ccl-skills.sh` checks added lines of this directory via `check_evidence_claims.py`.
- **Mutations never edit the live worktree.** Differential killing-mutation probes mutate temporary disposable copies outside the worktree only.
- **Receipts stay as issued.** Any files under `reviews/*.json` are verbatim outputs of `extraction_review_gate.sh` / `review_gate.sh`; never hand-edit or synthesize reviewer verdicts.
- **Public sanitization.** No local machine paths, private hostnames, internal aliases, tokens, or credentials (`check-public-sanitization.py` and `check-ccl-skills.sh` apply).

Validation:

- `bash skills/code-review/scripts/test_review_gate_fixture_reuse.sh`
- `python3 hooks/test_proposed_next.py`
- `python3 hooks/test_agy_bridge.py`
- `node packages/ccl-skills-npm/scripts/test-build-modes.mjs`
