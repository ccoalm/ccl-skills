# Fixes for the independent review of the sync and dsh fix

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Close the defects that the independent review and challenge (`evidence/sync-review.json`, `evidence/sync-challenge.json`) found in this branch's reviewer registry, cooldown store and Orca worker loop, so that a reviewer protected by `ask_first` never runs without consent, a healthy reviewer is not benched by a misread error, and a worker's answer is not lost at the end of its time. |
| Scope | `code-review` scripts `review_agents.py`, `review_diff_clients.py`, `review_diff_orca.py`, `reviewer_identity.py`, their tests, and the docs that state the changed behavior (`references/review-agents.md`, `references/diff-first-runner.md`, this round's plan and release notes). Out of scope: other clients' adapters, the local host's runner loop, Orca itself. No watermark applies. |
| Depth | Generator/tooling change: runner code plus regression tests. |
| Result classification | Failure/correction. Each finding is hypothesis-grade until reproduced against the current code by a test that fails before the fix. |
| Matching analysis | Immediate causes are per finding (see the table below). Common cause: the feature was tested on its happy paths and a few named negatives, so neighbours of each negative (a linked directory instead of a linked file, a second alias of one account, a path that quotes a keyword, a worker that settles in the last second) were never exercised. Prevention: one regression test per reproduced finding, each written to fail first. The classifier's file-path test drew same-class findings in four delta passes, each over words that only sit inside a match; from the fifth pass it tests only the words a match starts and ends in, split at `:`, instead of adding more exclusions. After the fifth pass found path shapes again, the class is closed: the matched text is masked, remaining shapes are accepted limits with their cost, and further fixes rest on tests and source proof. |
| Failure mode or success boundary | A partial fix would leave consent or cooldown decisions that depend on where text appears or on timing slack. The documented behavior that stays: an unreadable config stops the run; a classified failure cools the agent down; a worker's own error ends its attempt early. |
| Lifecycle impact | Review only: the runner that obtains independent review. |
| Evidence plan | The two evidence JSON files (hypothesis source); the current source of the four scripts; the existing tests in `test_review_agents.py` and `test_review_diff.sh`; `test_dsh_packet.py`; each later delta pass on the fixed candidate (`evidence/fix-*.json` to `evidence/fix5-*.json`). |
| Completion standard | Every reproduced finding has a test that failed before its fix and passes after; `test_review_agents.py` passes; `make test` fails only where `origin/main` fails in the same container; the impact-chain and evidence gates pass; a delta review by another model family on the fixed candidate. |

## Target-output map

- `code-review`: updated (scripts, tests, `review-agents.md`, `diff-first-runner.md`).
- `skill-extraction-workflow`: updated (impact-chain row in the source register).
- `testing-strategy`: not-applicable (cases in an existing test layer).
- `product-rd-workflow`: not-applicable (no cross-stage gate).

Dispositions and validation: the "Review findings fix" section of `evidence/validation.md`.
