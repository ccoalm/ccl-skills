# Identify the reviewer's family on the Orca host

Without `--model`, `review_diff.py --host orca` passed over every reviewer as `reviewer_family_unknown` with an empty model, within seconds of each start. The same change reviewed with `--host local` reached a verdict.

## Cause

The runner took the model only from the `worker-start` receipt. The current Orca start receipt names no model. Orca reads the model the agent actually runs and reports it in `worker-show --full` as `projection.provider.model` once the agent is up. It does this for Codex and Antigravity. It reports none for OpenCode, which it starts on the OpenCode config default. An earlier Orca put the model in the receipt, and the test fake still did, so the tests stayed green.

## Change

- When the receipt names no model, each poll also reads `worker-show --full` and judges the family from the reported model. A worker is credited only after its family is known and eligible. A reported model still wins over a requested one. A model named in the receipt is still read.
- With no model requested, the worker is passed over as `reviewer_family_unknown` with `model_reported: false` if Orca names none before the worker settles, or within a quarter of the working time (at most 45 s). The runner then says to name the model with `--model NAME=<model-id>`.
- When a model was requested, the reported model is read on each poll only within that same window, so the polls do not double for the whole review.
- Whatever came before, the reported model is read once more when the worker settles, before its answer is credited. When Orca does not answer that read or answers without the provider, or too little time is left for it, the attempt fails or times out instead.
- The test fake now matches the real receipt: no model in it, and the model in `worker-show --full`.

No status code, option or exit code changes. A worker parked on a sign-in prompt is now polled, so the existing wait check passes it over as `reviewer_waits_for_input`. Before the change it was voided before its first poll.

## Acceptance and verification

The `OrcaHostTests` in `skills/code-review/scripts/test_review_diff_acp.py` cover the reported model naming the family, a model reported late, a model never reported, a sign-in prompt before the model is known, the bound on full reads and a model still taken from the receipt. With the fake corrected and the runner unchanged, 26 of the 58 cases failed. All pass after the change. The local lane is `make test`.

## OpenCode: ask for the review agent's model

Orca never reports a model for OpenCode, so OpenCode was always passed over. Without `--model`, Orca starts it on the top-level model of the OpenCode config. Here that model is another family than the `ccl-review` agent's, which the local host runs.

- When no `opencode` model is requested (by `--model` or in `code-review.json`), the Orca host requests the model that `opencode_config()` resolves for the local host: the `ccl-review` agent's, else the top-level one. The family comes from that model: `family_source` is `model`, or `reported` when Orca echoes it in the start receipt, as the live Orca does. The final model read before an answer is credited is unchanged, and a model Orca reports still wins.
- The model is used only when the OpenCode Orca starts reads the same config as the runner: `orca worktree show --worktree current` says the workspace runs its agents on this machine (`hostId` and `identity.executionHostId` both `local`), `OPENCODE_CONFIG_CONTENT` is not set, and no OpenCode project config names `provider`, `providers`, `disabled_providers` or `enabled_providers`, fails to parse, is no regular file or exceeds 1 MiB (read once, without waiting for a writer). The configs read are those in the Orca workspace (`worktree.path`, where the worker opens), the runner's directory and the reviewed checkout, each up to its worktree root.
- The model must also name a known family without its `#variant`, the full id must name the same one, and so must every upstream id its provider table maps it to.
- In every other case nothing changes: OpenCode starts on Orca's default and is passed over with the `--model` hint. That covers an SSH, WSL or paired-server host, no answer from Orca, a config that cannot be read, no model, a disabled provider, and a model of unknown family or mapped to an upstream id of another or no known family. So does an opaque alias that only its upstream id names: the worker judges the family by the model id it was started with.
- Orca still starts its own OpenCode agent, not `ccl-review`, so the read-only boundary stays the prompt and the digest check.
- Not checked: whether Orca launches OpenCode with another `HOME`, `XDG_CONFIG_HOME` or `OPENCODE_CONFIG` than the runner sees. Orca does not report that.

Acceptance: `OrcaHostTests` cases for the agent's model being requested and credited (and the host asked first), the receipt echo, the top-level fallback, a project config without providers, a same-family agent model skipped before start, a named and a reported model winning, and twenty-two cases that keep the pass-over (bad, empty or unknown-family config models, a family only in the variant, upstream ids that disagree, a project config over 1 MiB, a workspace path with a NUL, a disabled provider, an upstream id of another or no known family, an alias only its upstream names, project or inline config naming providers, providers in the Orca workspace, an unreadable project config or one that is a FIFO, the workspace or its agents on another host, and no answer where they run).
