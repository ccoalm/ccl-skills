# WP-2b Evidence Agent Contract

Evidence directory for `specs/wp2b-doc-release-entrypoints-slim`: obligation-preservation tables (`obligation-preservation-{tighten,release}.md`), the load-trigger, reference-hygiene, and CLI-recipe verifier (`verify_wp2b_firing_order.py`), the validation log (`validation.md`), and review and challenge receipts (`reviews/*.json`).

Rules:

- **Archive-bound verification.** `verify_wp2b_firing_order.py --repo <dir> --self-test` reads `<dir>` and exits non-zero when a co-located load trigger, a referenced Markdown target, the no-self-pointer rule, or the `deploy-cli-concrete-recipe.md` `compile.sh` / `build.sh` shell contract regresses. A run counts as durable evidence only against a `git archive` export of the candidate commit into an empty directory passed as `--repo`; a run on a live checkout is diagnostic only because untracked or ignored files could satisfy a target check.
- **Receipts stay as issued.** Files under `reviews/*.json` are verbatim outputs of `extraction_review_gate.sh` and `review_gate.sh`; never hand-edit or synthesize reviewer verdicts.
- **Public sanitization.** Keep all artifacts in this directory free of local machine paths, private hostnames, internal aliases, tokens, or credentials (`check-public-sanitization.py` and `check-ccl-skills.sh` apply).
