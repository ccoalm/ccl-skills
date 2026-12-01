# Bash Edit Checkpoint Evidence Agent Contract

Evidence directory for `specs/bash-edit-checkpoint-general`: the RED baseline (`red-baseline.txt`), the applied mutation walk (`mutation-walk.md`), the corpus replay script and its readout (`replay_corpus.py`, `replay.md`), paired-eval and live-smoke readouts, and review and challenge records (`reviews/`).

Rules:

- **Replay reads, never runs.** `replay_corpus.py REPO BATCH...` loads `REPO`'s `hooks/host-input.py` and `hooks/skill-loading.py` and parses saved `stream.jsonl` files; it must never execute a recorded command. The saved runs are private local data: commit only counts and run labels, never stream content, world files or machine paths.
- **Records stay as issued.** Review and challenge results are copied from the runner's output; never hand-edit or synthesize a reviewer verdict. Dispositions go in separate tables.
- **Public sanitization.** Keep all artifacts here free of local machine paths, private hostnames, internal aliases, tokens or credentials (`check-public-sanitization.py` and `check-ccl-skills.sh` apply).
