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
