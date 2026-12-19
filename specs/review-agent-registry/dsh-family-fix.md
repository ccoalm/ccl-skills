# dsh on Orca is never a family by its name alone

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Stop a reviewer of the implementer's own family from passing a change. On the Orca host, dsh with no model requested or reported was counted as DeepSeek by its name, though a dsh profile can pin any provider's model. |
| Scope | The Orca host's run-time family check (`Worker.run` in `review_diff_orca.py`), its test in `test_review_agents.py`, and the docs that describe it: `references/review-agents.md`, `references/diff-first-runner.md`, this round's plan. Out of scope: the local dsh path (it reads the model from dsh's own config), the use of `CLIENT_FAMILY` to skip a same-family client before start, other clients. No watermark applies. |
| Depth | Generator/tooling change: runner code plus a regression test. |
| Result classification | Failure/correction. `test_review_agents.py` expected dsh on Orca to pass with `FAKE_ORCA_MODEL=""` and `family_source=client`. `test_dsh_packet.py` a11 pins dsh to `anthropic-gw/claude-opus-5`. The `reviewer_identity.py` docstring says a family is decided "never by a client name alone". |
| Matching analysis | Immediate cause: `Worker.run` treated only the `default` source as unknown, not `client`. Why it existed: `identify()` serves both selection and the run, so a guess meant for an early skip counted as a known model at run time. Why it was missed: the test asserted the guess, and no review compared it with the docstring rule. Prevention: the run trusts only a requested or reported model, and a test fails when the name alone passes a review. |
| Failure mode or success boundary | A partial fix would still let a `client` source stand in for a missing model somewhere. The `declared`, `reported` and `model` sources keep their rules. |
| Lifecycle impact | Review only: the family check of independent review. A user who wants dsh on Orca sets its `model` in the config, or relies on Orca's receipt naming one. |
| Evidence plan | The PR diff of `review_diff_orca.py`, `reviewer_identity.py` and `test_review_agents.py`; `test_dsh_packet.py` a11; plan lines 67-68; a same-family (Claude) challenge, used as a hypothesis source only. |
| Completion standard | The new test fails before the fix and passes after; `test_review_agents.py` passes; `make test` fails only where `origin/main` fails in the same container; the impact-chain gate passes; an independent review and challenge by another family, not runnable in this container (see validation). |

## Target-output map

- `code-review`: updated (runner, test, `review-agents.md`, `diff-first-runner.md`).
- `skill-extraction-workflow`: updated (one impact-chain row in the source register).
- `testing-strategy`: not-applicable (one case in an existing test layer).
- `product-rd-workflow`: not-applicable (no cross-stage gate).

Validation: the "dsh family fix" section of `evidence/validation.md`.
