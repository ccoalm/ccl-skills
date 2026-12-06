# evidence Agent Contract

Review results and the real-Codex smoke for `specs/codex-hook-trust-sync/plan.md`.

## Contents

- `round1-review.json`, `round2-challenge.json`, and any later `*-review.json`: controller results committed byte for byte. Each one names the packet it reviewed (`packet_sha256`, `candidate_sha256`). A result covers that packet only, not later commits; the plan's review sections say which commit each one reviewed.
- `real-codex-smoke.sh`: the host smoke behind the plan's Final validation. It runs real `codex app-server` against disposable homes made from copies of the installed plugin. It reads `~/.codex` and writes only under the new work directory it is given.

## Rules

- **Freeze after landing.** Do not edit, trim or regenerate a committed result. A newer review gets its own file.
- **The smoke is an evidence tool, not a repository gate.** It needs a real Codex install with a trusted default home, and its outcome depends on the installed Codex version. Never wire it into `make test` or CI.
- **Keep the smoke's assertions as strict as the plan's claims.** If the trust-sync behavior changes, update the assertions and the plan's Final validation in the same change, then rerun the smoke on the new candidate.
- **No credentials, no host-identifying paths, no file contents from a real home.** Copy trust hashes from a real home only into the disposable homes, never into this directory.
