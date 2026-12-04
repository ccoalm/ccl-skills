# Slice 3 validation

Plan: [slice-3.md](../../slice-3.md). Threat model of
[plan.md](../../plan.md): daily development on the developer's own machine;
guard against wrong verdicts, not hostile input.

The candidate and parent SHAs below name the branch's commits before it was
squashed for landing; each result JSON records the same `head`. The landed
change is PR #265, merge commit `d1a83eb9`.

## RED baseline

The register's cases were written first and run on `978d36c4` (the parent):

| Suite | Failed on the parent |
| --- | --- |
| `test_reviewer_identity.py` | every case (module absent) |
| `test_review_diff.sh` section 16 | `idmistral`, `idprovider`, `idcodexmodel`, `idcodexunknown`, `idcodexsnap`, `idclaudemodel`, `noident` (13 checks) |
| `test_review_diff_acp.py` `OrcaHostTests` | provider part, fixed client with unknown model (requested and reported), skipped-not-started records (5) |
| `test_review_gate.sh` | `gpt` implementer, implementer provider part, reply provider part, missing module (4) |
| `test_parse_opencode_review.sh` | model behind an `openai` provider, model behind a custom provider (2 checks), implementer provider part (4) |
| `test_cli_review_wrappers.sh` | Codex running a Claude model (2), `gpt` implementer, `parse_cli_review` model over declared family (4) |
| `scripts/test_check_repo_hygiene.py` | every identity case (check absent) |

Cases that already passed on the parent and stay as regression rows: an
OpenCode `provider/model` in the diff-first runner, an Orca receipt model of
the implementer's family, a `kimi` implementer in the Kimi wrapper.

## Review

Runner: `review_diff.py --mode review --implementer-family claude --base origin/main --client-order codex`
on candidate `bab52434` (base `4553555b`). Reviewer: Codex, 5m51s. Result:
`review.json`, 16 findings (8 P1, 4 P2, 4 P3).

| # | Finding | Disposition | Proof |
| --- | --- | --- | --- |
| 0 | Codex `model = """claude-opus-4"""` read as no model | adopted: the diff-first runner decodes the kept config with `tomllib` (`codex_model`) | `test_review_diff.sh` 16c2 `idcodexquoted`, failed on `bab52434` |
| 1 | a model set only in a system-wide Codex config | not adopted: neither runner reads a system layer, before or after this slice; on the developer's own machine a system default naming another family is outside the norm the plan covers. Recorded as residual risk | — |
| 2 | a reply whose model contradicts its declared family is credited | adopted: the controller classifies the reply's model and refuses a contradiction | `test_review_gate.sh` "a reply whose model contradicts its declared family is not credited", failed on `bab52434` |
| 3 | managed settings can drop `ANTHROPIC_MODEL` and run the default Claude | not adopted here: it needs evidence of the model that wrote the answer, which is slice 4b (C12) | — |
| 4 | the Kimi packet wrapper fixed to Moonshot | adopted: the rule moved into `reviewer_identity.kimi_config_family`, which the diff-first runner and `kimi_review.sh` (`kimi-config`) both use; Kimi fixtures now name real Kimi ids | `test_cli_review_wrappers.sh` "Kimi whose alias selects a Claude model", failed on `bab52434` |
| 5 | the Claude packet wrapper ignores `ANTHROPIC_MODEL` | adopted: the wrapper inherits the gate's environment, so the gate classifies it | `test_review_gate.sh` "the Claude wrapper is classified by ANTHROPIC_MODEL", failed on `bab52434` |
| 6 | an OpenCode catalog alias naming another family | not adopted: a catalog entry named after one family that serves another is the developer's own mislabel, the rule the diff-first runner already applies to OpenCode | — |
| 7 | `octopus` matches `opus` | adopted: a family word counts only where a word starts | `test_reviewer_identity.py` rows `octopus-gpt-5`, `octopus-v2`, `megaglm`, failed on `bab52434` |
| 8 | Orca credits a default family when no model is requested or reported | adopted: the default only skips a same-family client before start; credit needs a requested or reported model | `test_review_diff_acp.py` `test_default_model_without_a_receipt_model_is_not_credited`, failed on `bab52434` |
| 9 | a partial Kimi install now stops the lane before its same-family refusal | not adopted: a missing wrapper file is `local_tool_failure` by contract; reinstall | — |
| 10 | tables under other names or inside functions | adopted in part: the check walks every level; a table must still be named after families (a content-only rule flags client tables such as Orca's `AGENTS`) | mutation walk below |
| 11 | a caller that names the module but never calls it | adopted: `IDENTITY_JUDGES` must call one of its functions; wrappers must run it | mutation walk below |
| 12 | quoted `case` patterns pass | adopted (quotes stripped); a `case` dispatching two clients named like families stays a known false positive, none exists | mutation walk below |
| 13 | a collection of field names blocked | adopted: a literal must hold a family word | spare case `FAMILY_FIELDS` |
| 14 | OpenCode wrapper runs inference before the parser's import fails | adopted: the wrapper checks the module first | source: `opencode_review.sh` |
| 15 | a profile that changes Codex's family | adopted: test added; the wrapper already classified the profile-resolved model | `test_cli_review_wrappers.sh` "a Codex profile that selects a Claude model" |

Mutation walk on the new hygiene rules (each applied to the fixed checker,
then restored): dropping the call check, scanning module level only, dropping
the vocabulary filter, dropping the shell call check, and reading only unquoted
`case` arms each turned `scripts/test_check_repo_hygiene.py` red; the restored
checker is green.

## Challenge

Runner: `review_diff.py --mode challenge --implementer-family claude --base origin/main --client-order codex`
on candidate `b7484b78` (the review fixes). Reviewer: Codex, 6m35s. Result:
`challenge.json`, 12 findings (5 P1, 5 P2, 2 P3).

| # | Finding | Disposition | Proof |
| --- | --- | --- | --- |
| 0 | `KIMI_MODEL_NAME` replaces Kimi's configured model | adopted, after confirming the override in the installed Kimi Code: `kimi_config_family` reads it first, in both runners (the delta pass narrowed this to "unknown") | `test_reviewer_identity.py` `KimiConfig`, `test_review_diff.sh` 16e3 `idkimienv`, `test_cli_review_wrappers.sh` "KIMI_MODEL_NAME replaces Kimi's configured model"; the first two failed on `b7484b78` |
| 1 | the Kimi wrapper classifies the source config, then launches a copy | adopted: the wrapper classifies the generated runtime config again and stops on a change | source: `kimi_review.sh` (`kimi_config_changed_during_setup`); no harness changes the source between the two reads |
| 2 | a Claude alias or default resolved through `ANTHROPIC_DEFAULT_*_MODEL` | adopted: `claude_env_family` counts an alias as Claude only when every set override names Claude; both runners use it | `test_reviewer_identity.py` `ClaudeEnvironment`, `test_review_diff.sh` 16e2 `idclaudealias`, both failed on `b7484b78` |
| 3 | a multi-line Codex model on Python 3.10 | adopted: without `tomllib` such a model is refused as unreadable | source: `codex_model`; the suites run on 3.12 and 3.14 |
| 4 | the egress tripwire spares a Claude CLI pointed at another family | adopted: it spares only a Claude client whose model is Claude | `test_review_gate.sh` "a Claude CLI on another family's model gets the egress tripwire" |
| 5 | an unknown reply model with a declared family | not adopted: every wrapper in this tree derives the declared family from its model; a stale parser is a partial install | — |
| 6 | an Orca receipt without a model is no longer credited | not adopted: it is the review's finding 8 seen from the other side; an opt-in host must report the model it ran | — |
| 7 | Claude's `best` alias | adopted, with the other Claude aliases, inside `claude_env_family` only | `test_reviewer_identity.py` `ClaudeEnvironment` |
| 8 | Ministral and other Mistral model names | adopted: `ministral`, `codestral`, `devstral`, `magistral`, `pixtral` | `test_reviewer_identity.py` rows, failed on `b7484b78` |
| 9 | GPT-J / GPT-Neo counted as OpenAI | adopted: `NOT_A_FAMILY` | `test_reviewer_identity.py` rows, failed on `b7484b78` |
| 10 | a table under another name decides the verdict | not adopted: as in the review's finding 10 | — |
| 11 | a shell table written as separate one-word arms | adopted: two one-word family arms in one `case` block are a table | `scripts/test_check_repo_hygiene.py` "shell family table in separate arms", failed on `b7484b78` |

## Delta review, the last external pass

Runner: `review_diff.py --mode review --implementer-family claude --base b7484b78 --client-order codex`
on candidate `531a7e8a` (the challenge fixes). Reviewer: Codex, 5m26s. Result:
`delta.json`, 14 findings (4 P1, 7 P2, 3 P3). Settled against tests and
source, not sent for another review.

Every pass after the first found the same class: a CLI resolves its model
through its own precedence (Claude's alias variables, Kimi's environment
overlay, Codex's TOML decoding), and each fix modelled one more rule from
outside. That cannot close: the only complete evidence is the model the
answering turn reports, which is slice 4b (C12). The plan therefore stops
modelling precedence and refuses what it cannot tell before the run: a Kimi
run with `KIMI_MODEL_NAME` set is unknown, and a Claude alias or default with
any override of that shape set names Claude only when every override does.
Refusing costs a lane in those configurations; crediting the wrong family
costs a verdict.

| # | Finding | Disposition | Proof |
| --- | --- | --- | --- |
| 0, 1 | the diff-first runner passes the env model as `-m`; Kimi Code can drop an invalid overlay | adopted: `KIMI_MODEL_NAME` set means unknown in both runners | `test_reviewer_identity.py` `KimiConfig` (failed on `531a7e8a`); `test_cli_review_wrappers.sh` "Kimi with KIMI_MODEL_NAME set is of unknown family"; `test_review_diff.sh` 16e3 |
| 2 | `ANTHROPIC_DEFAULT_MODEL` redirects `default` | adopted: every `ANTHROPIC_DEFAULT_*MODEL` and `ANTHROPIC_SMALL_FAST_MODEL` variable counts (`CLAUDE_MODEL_OVERRIDE`) | `test_reviewer_identity.py` `ClaudeEnvironment`, failed on `531a7e8a` |
| 3, 8 | Python 3.10: an escaped model string; triple quotes in a comment | adopted: only the `model` line is read, and an escape or triple quote in it is refused | `test_review_diff_acp.py` `CodexModelWithoutTomllibTests` (tomllib blocked), both cases failed on `531a7e8a` |
| 4 | `best[preview]` read as an alias | adopted: only `[1m]` keeps an alias an alias | `test_reviewer_identity.py` `ClaudeEnvironment` |
| 5 | an unrelated alias override makes Claude unknown | not adopted: refusing is the safe side of not modelling which alias each variable redirects | — |
| 6 | an unknown Claude is launched and can stop the lane | adopted: skipped before launch as `missing_or_unmapped_reviewer_family` | `test_review_gate.sh` "a Claude of unknown family is skipped before launch", failed on `531a7e8a` |
| 7 | the Kimi probe could rewrite its config after the recheck | not adopted: no Kimi release is known to do so; the recheck covers the setup window the challenge named | — |
| 9 | `gpt-judge` caught by the GPT-J exclusion | adopted: the exclusion is bounded to model names | `test_reviewer_identity.py` row `mistral-large-gpt-judge`, failed on `531a7e8a` |
| 10 | an older module without a function the loaders call | adopted: both loaders require every function they call | `test_review_gate.sh` "an older reviewer_identity.py is a local_tool_failure", failed on `531a7e8a` |
| 11, 12 | case blocks with comments, nesting, no `esac`, or siblings | adopted: arms are scoped per block with a stack, comments ignored, an unclosed block counts | `scripts/test_check_repo_hygiene.py` cases "commented esac", "nested case", "never closed", and the sibling spare case, all failed on `531a7e8a` |
| 13 | CLI tests inherit the caller's overrides | adopted: the test strips them | `test_reviewer_identity.py` `cli()` |

## Lanes

Run on `df96b54d` (based on `2a2dc1a6`) under Python 3.14, the CI
interpreter, with `CCL_SKILL_BASE_REF=origin/main` and the private R0 audit.
After the last rebase, onto `d8ffb8f4`, `test_review_diff.sh` (the file both
sides changed), `check-ccl-skills.sh`, `check_review_evidence_present.py`,
`check-repo-hygiene.py` and the shared Git surface gate were rerun and pass.

| Lane | Result |
| --- | --- |
| `make -k test` | every suite passes except two `eval/` file-mode assertions (`test_skill_effectiveness_bridge`, `test_skill_effectiveness_trial`), which fail the same way on `origin/main` under this host's umask 0077; attempted: `make -k test` rc=2 |
| `test_check_ccl_regressions.sh --heavy-only` | passes |
| `check_review_evidence_present.py`, `check-skill-count.py`, the impact chain, `check-ccl-skills.sh` | pass (`ccl_skill_check_clean_ok`) |
| CI on `b25811ed` | all 8 jobs pass |

