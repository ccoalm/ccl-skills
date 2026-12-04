# Slice 3: reviewer identity

Row 3 of the slices table in [plan.md](plan.md): one module decides which model
family a name or model id belongs to, and every path that judges reviewer
independence calls it.

Baseline: `978d36c4` (`main` after slices 0, 1 and 4).

## Boundary record

| Field | Value |
| --- | --- |
| Active baseline | `plan.md` "Reviewer identity", Decision 3 and 4, Security questions, Verification rows for slice 3; this file |
| Scope | `reviewer_identity.py` (new); its callers `review_gate.py` with its part `review_gate_clients.py`, `review_diff.py`, `review_diff_clients.py`, `review_diff_orca.py`, `parse_cli_review.py`, `parse_opencode_review.py`, the implementer tables in `codex_review.sh` and `kimi_review.sh`, those two wrappers' reviewer family, and the module check in `opencode_review.sh`; `scripts/check-repo-hygiene.py`; their tests; the docs that state the family rules |
| Out of scope | the result envelope and receipt (each caller keeps its own words: the packet lane says `openai` and `moonshot`, the diff-first runner `codex` and `kimi`); evidence of the model that wrote an answer (slice 4b, C12); slice 4b's files beyond the selection call |
| Implementation owner | `python-service-dev` (loaded), shell edits in the two wrappers follow the same owner |
| Delegation | `local`: one module and its callers change together; the callers' tests share fixtures |
| Visible UI | no; terminal lines keep their words |
| Risk | shared gate (`check-repo-hygiene.py`) and reviewer independence; threat model of `plan.md` (daily development on the developer's own machine): guard against wrong verdicts, not hostile input |
| Test-case first | yes, register below, run RED on `978d36c4` before the code |
| Artifact class | `runtime/code` (the identity callers) and `gate implementation` (`check-repo-hygiene.py`) |
| Risk tags | `shared-gate` (hygiene check; review and challenge before push), `security-review` change arm: reviewer independence is the boundary; posture is narrowed (more inputs refused or reclassified), none widened, covered by the A2/A3 negative cases. No `permission-access`, `money-quota`, `data-migration`, `release-ops` |

## Extraction charter

The code-review scripts are a shared-skill surface, so the extraction charter
applies even though this slice adds no skill rule.

| Field | Answer |
| --- | --- |
| Purpose | Prevent a review counted as independent when the reviewer runs a model of the implementer's family, because one of four family tables misread a name or a `provider/model` id |
| Scope | `code-review` scripts and the two docs that state the family rules (`references/diff-first-runner.md`, `references/client-routing.md`); `scripts/check-repo-hygiene.py`. Out: skill routing text, other skills. No iterative-program watermark applies; the program's slice table is the watermark |
| Depth | generator/tooling change |
| Result classification | failure/correction: `plan.md` records the four tables disagreeing (identity table) and a provider-part attribution in the controller and the OpenCode parser |
| Matching analysis | cause: each runner grew its own table and attribution rule; prevention: one module, a delegation check in `check-repo-hygiene.py` so a fifth table fails the repository gate |
| Failure mode | a weak fix would move the tables but leave a caller classifying by client name or provider, or let a new caller define a table again unnoticed |
| Lifecycle impact | implementation verification (every review through either runner); team onboarding of a new reviewer CLI, which now names its model's family in one place |
| Evidence plan | produced artifacts: the four tables and their callers at `978d36c4` (read for this plan); the identity table in `plan.md`; tests RED on the baseline |
| Completion standard | register below green, RED recorded; `make test`; review, challenge and one delta pass recorded under `evidence/slice-3/` |

## Design

`skills/code-review/scripts/reviewer_identity.py`, loaded by path and compiled
like `git_env.py`, with no imports beyond the standard library:

- `FAMILIES`: `claude`, `codex`, `deepseek`, `gemini`, `glm`, `grok`, `groq`,
  `kimi`, `mistral`, `qwen` (the union of the controller and diff-first sets).
- `ALIASES`: `anthropic`→`claude`; `openai`, `gpt`, `chatgpt`→`codex`;
  `moonshot`→`kimi`; `google`, `antigravity`→`gemini`; `xai`→`grok`.
- `family(value)`: lower-case and keep the part after the last `/` (a provider
  says nothing: an OpenAI-compatible endpoint serves any family). Then a family
  name, an alias, an OpenAI `o<digit>` model, or the earliest family word in
  the model id, counted only where a word starts (`octopus` names no `opus`).
  GPT-J and GPT-Neo models name no family. Anything else is `None`, which every
  caller refuses.
- `reviewer_family(client, model)`: `family(model)` when a model is configured
  or reported; otherwise the family of the client's own default model, known
  only for `claude` and `codex`.
- `claude_env_family(env)`: Claude's model is `ANTHROPIC_MODEL`, or its default
  when unset. An alias (`sonnet`, `best`, ..., with or without `[1m]`) or the
  default counts as Claude only when every `ANTHROPIC_DEFAULT_*MODEL` and
  `ANTHROPIC_SMALL_FAST_MODEL` override that is set names Claude too;
  otherwise the family is unknown.
- `kimi_config_family(data, env)`: the model Kimi Code's `default_model` alias
  selects; a `kimi`-type provider on Moonshot's own endpoint makes an unnamed
  id Kimi. With `KIMI_MODEL_NAME` set the family is unknown, because Kimi Code
  may apply it, read it as an alias, or drop it.
- `packet_word(family)`: the packet lane's words (`codex`→`openai`,
  `kimi`→`moonshot`), so no envelope changes.
- A command line for the shell wrappers, printing packet words: `family VALUE`,
  `reviewer CLIENT [MODEL]`, `kimi-config PATH`.

A reviewer whose model cannot be told before the run is refused, not credited:
only the model the answering turn reports can settle those cases (slice 4b,
C12).

Callers:

- **Controller.** `normalize_family` returns `packet_word(family(value))`, and
  the static client table is gone. `default_client_family(client)` covers the
  one wrapper that reports no model, Claude's, by `claude_env_family` on the
  environment the wrapper inherits. It drives the preflight skip (same or
  unknown family) and the fallback when a reply names no family. A reply whose
  model contradicts the family it declares is unattributed; the provider is
  never read. A Claude client on another family's model gets the egress
  secret-scan check. `load_reviewer_identity()` sits next to `load_git_env()`,
  so a missing or older module is a `local_tool_failure` result.
- **Diff-first runner.** `select_reviewers(order, implementer, host=None)` is
  the one selection; the host is a function that offers a client for a name or
  says why not. Codex reads its config once in `snapshot()` and decodes `model`
  as Codex does (`codex_model`); `run()` builds the private home from that read.
  Claude uses `claude_env_family` and launches with `--model` set to the same
  `ANTHROPIC_MODEL`. Kimi uses `kimi_config_family`; OpenCode and the ACP
  clients call `family()`.
- **Orca host.** No family table of its own. `orca.host(...)` offers a `Worker`
  whose `snapshot()` classifies the requested model. With no model requested,
  the client's default family only skips a same-family Codex or Claude before
  start; a worker is credited only by a requested or reported model, and the
  start receipt's model is classified again.
- **Wrapper parsers.** `parse_cli_review.py` classifies the reviewer from
  `--model` when given, else from `--reviewer-family`. `parse_opencode_review.py`
  classifies from the exported model id, not the provider id.
- **Shell wrappers.** `codex_review.sh` and `kimi_review.sh` drop their
  implementer `case` tables and call the module. The Codex wrapper classifies
  the model in the private home config it launches with. The Kimi wrapper
  classifies its config with `kimi-config`, then again on the runtime config it
  launches with, and stops if the two differ. `opencode_review.sh` checks the
  module exists before inference.
- **Hygiene.** `check-repo-hygiene.py` checks that the module defines its
  names; that the loaders load it by path and never import it by name; that
  every caller except `review_gate.py` calls one of its functions; that no
  caller keeps a family table at any level (a collection named after families
  that holds a family word); and that neither wrapper keeps a `case` table of
  family words, in one arm or as separate arms of one block, or names the module
  without running it.

## Acceptance and test register

RED = fails on `978d36c4`.

| # | Point | Layer | Test | Expected on baseline |
| --- | --- | --- | --- | --- |
| A1 | the identity table (`gpt`, `chatgpt`, `antigravity`, `mistral`, `qwen`, `glm`, `openai/claude-opus`, canonical names) gives one answer through every entry point | unit | `test_reviewer_identity.py` (module and CLI); the controller, both parsers and the diff-first runner in their suites | fail (module absent; rows differ) |
| A2 | implementer `claude`, reviewer model `openai/claude-x`: refused as same family in the controller reply check, the diff-first runner (OpenCode), the Orca host and the OpenCode packet parser | unit | `test_review_gate.sh`, `test_review_diff.sh`, `test_review_diff_acp.py`, `test_parse_opencode_review.sh` | fail |
| A3 | an unknown family is refused, implementer and reviewer | unit | same suites | pass-existing (keep) |
| A4 | Codex with a custom provider and a Claude model is classified `claude` (diff-first runner and Codex packet wrapper) | unit | `test_review_diff.sh`, `test_cli_review_wrappers.sh` | fail |
| A5 | OpenCode classified by model id, not provider id | unit | `test_parse_opencode_review.sh` | fail |
| A6 | Codex launches with the config read that classified it | unit | `test_review_diff.sh` (config changed between selection and launch) | fail |
| A7 | Claude with `ANTHROPIC_MODEL` naming another family is classified by it and launched with `--model` | unit | `test_review_diff.sh` | fail |
| A8 | Orca: no family table; `--model claude=<kimi model>` with implementer kimi is refused before any start; a reported model of unknown family voids the attempt | unit | `test_review_diff_acp.py` | fail (first), pass-existing (second) |
| A9 | a missing `reviewer_identity.py` is a `local_tool_failure` result in the controller and exit 2 in the runner | unit | `test_review_gate.sh`, `test_review_diff.sh` | fail |
| A10 | hygiene: each delegation rule reports its finding on a seeded violation and none on the tree | unit | `scripts/test_check_repo_hygiene.py` | fail |

## Existing expectations this slice changes

Each follows from Decision 4 (a family from the model, never the client name);
none weakens a refusal.

| Suite | Change | Why |
| --- | --- | --- |
| `test_review_client_order.sh`, `test_review_gate.sh` | Codex and Kimi are no longer skipped by name before launch; their stub refuses a same-family run as the real wrappers do, recorded as an attempt and a postflight skip; attempt indices shift by one | the controller cannot see the model a wrapper launches; the Codex wrapper classifies it and refuses before inference |
| `test_review_diff.sh` | Codex fixture model `m-test` becomes `gpt-test`; progress lines name Codex's model | a model naming no family is now refused for Codex too; the model is read at selection |
| `test_cli_review_wrappers.sh` | Codex fixture model `seeded-model` becomes `gpt-seeded-model`; Kimi fixture models `k3` and `k2-turbo` become `kimi-k3` and `kimi-k2-turbo` | same rule for Codex and Kimi |
| `test_review_diff_acp.py` | an Orca model refused before start is listed under `skipped`, not as an `ineligible` attempt | Orca now uses the shared selection |
| `test_extraction_review_gate.sh`, `test_update_review_plan_intent.sh` | the real-controller probes reach reviewer selection with `CODE_REVIEW_CLIENT_ORDER=claude` and a Claude implementer instead of Codex and OpenAI | Claude is the one client still skipped by name before launch; the Codex form launched the real wrapper and ended in `gate_timeout` |

## Verification

Local: the suites above, `make test`, `regression-heavy`
(`test_check_ccl_regressions.sh --heavy-only`), `check_review_evidence_present.py`
after fetching `origin/main`, the impact chain with
`CCL_SKILL_BASE_REF=origin/main`. CI: the same lanes on the PR. No deploy
stage.

Stop conditions: a caller that cannot keep its output words without an
envelope change; a test that can only pass by weakening a refusal.
