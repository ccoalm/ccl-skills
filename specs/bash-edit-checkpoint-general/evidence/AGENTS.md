# Bash Edit Checkpoint Evidence Agent Contract

Evidence directory for `specs/bash-edit-checkpoint-general`: the RED baselines (`red-baseline.txt`, `red-review-fixes.txt`, `red-delta-fixes.txt`), the applied mutation walk (`mutation-walk.md`), the corpus replay script and its readout (`replay_corpus.py`, `replay.md`), the per-run event-order script (`event_order.py`), live-smoke and paired-eval readouts, the validation log (`validation.md`), and review and challenge records (`reviews/`).

Rules:

- **Replay reads, never runs.** `replay_corpus.py REPO BATCH...` runs `REPO`'s `hooks/skill-loading.py` on payloads rebuilt from saved `stream.jsonl` files, and `event_order.py REPO RUN...` parses them with `REPO`'s parser; neither may execute a recorded command. The saved runs are private local data: commit only counts and run labels, never stream content, world files or machine paths.
- **Records stay as issued.** Review and challenge results are copied from the runner's output; never hand-edit or synthesize a reviewer verdict. Dispositions go in separate tables.
- **Public sanitization.** Keep all artifacts here free of local machine paths, private hostnames, internal aliases, tokens or credentials (`check-public-sanitization.py` and `check-ccl-skills.sh` apply).
