# WP-2a Evidence Agent Contract

Evidence directory for `specs/wp2a-client-entrypoints-slim`: obligation-preservation tables (`obligation-preservation-{app,miniapp,web}.md`), the load-trigger and reference-hygiene check (`verify_wp2a_firing_order.py`), the validation log (`validation.md`), paired behavior eval reports (`paired-eval/`), and review and challenge receipts (`reviews/*.json`).

Rules:

- **Working-tree check.** `verify_wp2a_firing_order.py --repo . --self-test` reads the working tree and exits non-zero when a workflow-step load trigger, a referenced Markdown target, or the no-self-pointer rule regresses. A run counts as evidence only against a `git archive` export of the candidate commit into an empty directory, passed as `--repo`; a run on a checkout is diagnostic, because untracked or ignored files can satisfy a target check.
- **Receipts stay as issued.** Files under `reviews/*.json` are verbatim outputs of `extraction_review_gate.sh` and `review_gate.sh`; never hand-edit or synthesize reviewer verdicts. Receipts issued before Revision 2 of the plan describe the superseded verifier and plugin clause.
- **Public sanitization.** Keep all artifacts in this directory free of local machine paths, private hostnames, internal aliases, tokens, or credentials (`check-public-sanitization.py` and `check-ccl-skills.sh` apply).
