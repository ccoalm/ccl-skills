# 023: Learn from how a product repository built by agents governs its own development

Status:

- Batches I to III are merged into the local `dev` branch (`dev@12f783f`).
- Batch IV (candidate C3, a word budget for `SKILL.md` bodies) is implemented and verified locally. It started from local `dev@5254e93e5a9ef98c0ba4de02ab32b52dca5afbab`, and its authorization covered a commit and a merge into the local `dev` only.
- Batch V (candidates D1 and E5) was not designed or built here. Each needs its own spec.

That was the state when the round closed. Batches I to IV later reached `main` in PR #6 (785b0cd2). D1 landed through `specs/030-d1-model-visible-accounting` and E5 through `specs/031-e5-controlled-privilege-escalation`. The `dev@…` hashes were local and cannot be looked up.

No push, merge request, release or deployment was authorized in this round.

## Background

Almost every rule in these skills came from reviewing our own mistakes. The only outside work we had compared ourselves with was skill packages (superpowers and gstack). We had never looked at a product repository that agents help to build and that publishes its whole development discipline.

So several problems that others had already named were missing from our skills, or covered by a stray sentence: documents that only make sense to someone who was in the writing session, an agent's own report used as evidence, source paths tested as if they were the shipped product, and a review comment counted as adopted because someone replied "fixed".

Three things caused the gap:

1. The source register, the table that lists every change to a shared skill and where it came from, had no source class for the governance layer of such a repository.
2. The first pass read only summaries (the README and the website) and did not list the files in the repository.
3. Nothing triggered the comparison until someone asked what could be borrowed.

The controls are the new source class in the register and a benchmark rule in `skill-extraction-workflow`.

The source is one evolving project, and this repository does not name it. Its practices are recorded as one approach seen in the industry, never as "the standard way". No name from the source may appear in the text that agents follow, such as skills, references and scripts.

## What landed

Labels (A1, B1, ...) name the candidates taken from the source. Other specs cite them.

| Batch | Candidate | Owner and place | Rule added |
| --- | --- | --- | --- |
| I | B1 | `testing-strategy` | To check work done by an agent or automation, look at the outside world: observe the lasting effect, reread the file, confirm that untouched files are byte-identical. Searching the agent's own output for keywords is not evidence. |
| I | B2 | `testing-strategy` | The published artifact is the real entry point. Smoke-test at least one built artifact, installed entry or real loader. Running from source through a dev runner or hot loader hides startup races and swallowed load failures. |
| I | B4 | `testing-strategy` | When a coverage gate shows an uncovered line, first ask whether to delete it, then whether to test it. Line coverage is necessary but not sufficient. |
| I | B5 | `testing-strategy` | Mock only at expensive or non-deterministic boundaries (model, network, clock) and at unsafe or privileged ones. Use the real implementation inside them. A hand-written stand-in proves only that the bridge moves bytes. |
| I | B7 | `testing-strategy` | Choose evidence by the surface that changed: focused test for behavior, snapshot for output that a model or user sees, doc gate for documents, build plus built smoke for the release path, real e2e for an external provider. Do not run everything locally by default; CI covers the full matrix only if it has a blocking job for it. Report only commands you ran. A check that passed may be reused only if the tested commit or tree, its dependencies and its environment inputs are unchanged and recorded. After an amend, rebase, regeneration or config change, rerun the affected checks. |
| I | B8 | `testing-strategy`, `ci-fixtures-and-flake-control.md` | A test owns its e2e resources and releases them after failure and timeout too. Shared fixtures live in a plain module and are not imported from another spec. |
| I | B6 | `llm-inference-integration`, eval and replay | When inference is cheap or the model is our own, a smoke test with the real model is a tier of its own. A run without a key proves only the plumbing, and a test that skipped itself for lack of a key did not run. Skipping protects runs without a key; it is not a reason to save cost. A third-party model we cannot control still counts as weak evidence under `testing-strategy`. |
| I | D2 | `llm-inference-integration`, agent instructions and workflow | Write the text a model sees from the model's side: leave out terms that only concern the implementation, and keep the discriminators a public contract needs. Wording is behavior: a snapshot guards the text against accidental change, under the rule on which tests to keep, and a replay or eval shows what a wording change does. |
| II | C1, C2 | `tighten-doc`, `session-vantage-leakage.md` and the entry | A new class to delete: text that depends on the writing session (dead design references, views of a PR stack, change stories and version stamps, review choreography, defenses against reviewers, derivation logs, leftover hedges, fragments of the language the author was working in). The test is whether a reader at HEAD with no session access can resolve every reference. Also delete notes on the state of the implementation and inflated emphasis, and keep each fact in one place with links from elsewhere. Restate the surviving fact first, then delete. Keep issue references, reasons for suppressions, present-tense counterfactuals, measured values and stable version identifiers. |
| II | A1, A2 | `product-rd-workflow`, `adr-convention.md` | "Alternatives considered" is mandatory, but records only what really happened. `none-considered` and an explicit "not recorded" are valid, with the honest reason. The criteria for when a record is needed did not change. Archived records are frozen, not deleted. Keep a rejected record in the active directory while it still prevents a tempting mistake; otherwise it may be moved to the archive. Do not judge it by length, age or quota. |
| II | E2 | `product-rd-workflow`, `code-review-checklist.md` | Two review dimensions for agent and LLM changes: what the model really receives (prompt, schema, results, diagnostics), and whether enforcement reaches the executor so that a direct or alternative caller cannot bypass it. |
| II | E3 | `product-rd-workflow`, `implementation-completeness-and-minimality.md` | Before deleting something, sort its consumers into production, non-production and ambiguous. "Used only by tests or documents" is a strong reason to delete, except for a public interface, whose consumers are outside the repository; that goes through a deprecation window. A small correct idea becomes a TODO with a stable tag, not a record. |
| II | A4 | `defect-diagnosis`, postmortem section | For a defect with no user or business impact, write a formal postmortem only when it is subtle, systemic and costly to rediscover. An incident with such impact always gets one. Start with a summary readable in 30 seconds and link to the guardrail (test, rule or record) that came out of it. |
| II | E4 | `worktree-isolation`, shared-branch rewrite | Record the remote commit id you observed and push with `--force-with-lease=<branch>:<oid>`. After the rewrite, fetch again and recheck review threads, approvals and checks, because the old hashes and comment anchors no longer count as current evidence. If a tool cannot verify between rewriting and publishing, verify right after and hold the merge. |
| III | E1 | `skill-extraction-workflow`, new `review-feedback-mining.md` | Mine only feedback that a person wrote and that was adopted. Adoption means comparing the patch at the time of the comment with the patch that landed; a merge, a resolved thread, a "fixed" reply or an edit to the same file proves nothing. If the baseline cannot be rebuilt, the answer is `unclear`. An independent reviewer classifies, drafts and reviews the same diff. One occurrence can be enough. Rules already covered do not become candidates again, and finding no candidate is normal. A person decides, and model output is not committed word for word. |
| III | C5 | `skill-extraction-workflow`, `rule-consolidation.md` | A temporary rule states what will retire it ("delete this section when X happens"). |
| III | D5 | `skill-extraction-workflow`, `harness-patterns-and-eval.md` | A record, not a rule: a plugin-style agent harness with no privileged core, a capability triangle (interface, implementation and consumer), events as extension points, and profile and bundle layers. It deliberately says nothing about logs or persistence, which belong to Batch V. |
| III | Source class | `skill-extraction-workflow`, benchmark rule and register | Benchmarks include the governance layer of product repositories built by agents, not only skill packages. |

The rules were merged into existing ones wherever one existed. New reference files were created only for session-vantage leakage, review-feedback mining and the caveat on cross-model review. No `description` or other frontmatter changed.

### Candidates that did not land

| Candidate | Outcome |
| --- | --- |
| C4 (stop when the scope is missing; do not infer repository scope) | Covered by the existing scope rule in `tighten-doc` |
| D3 (an omitted schema field, prompt filtering, a facade or listener order is not a permission boundary; test refusals at the executor) | Covered by existing rules |
| D4, D6 (sandbox vocabulary that states its scope, enforcement reported as a fact; clean environment, private temp directory and safe removal of link-shaped paths for child processes) | Covered by existing rules |
| A3, a gate that pairs documents in three languages, a companion plugin for invariants, and the source's path encoding and archive manifest for notes | Out of scope |
| D1, E5 | Moved to Batch V |

D3, D4 and D6 touch security. They left the scope because existing rules cover them fully and this round neither added nor changed a security rule. If one of them still needs new or changed security text, a security review by `feature-risk-router` must be on record first, together with the decision of the security owner.

Unchanged owners: `code-review` (`tighten-doc` and the `product-rd-workflow` checklist hold C1 and E2), `agents-file-coverage-gate` (the source's tier table for `AGENTS.md` was not copied), `multi-agent-delegation` (it already says not to trust an agent's own report), the Go and Python skills (D6 is covered there), agent-quality (E1 stays in `skill-extraction-workflow`) and `release-coordination` (E4 belongs to `worktree-isolation`). The external skill `superpowers:receiving-code-review` already owns "verify each claim, no performative agreement", so E2 does not repeat it.

## Batch V: D1 and E5, not in this round (landed later in specs 030 and 031)

Both need a separate spec, with a named security owner who takes part in the design and records an approval. Without the approval the work is not complete. The security owner is the maintainer of this repository. The agent that does the work may not take that role or fill it in.

| Candidate | Design question | Why it was held |
| --- | --- | --- |
| D1: account for what the model saw and what the event log holds (`llm-inference-integration/references/agent-session-persistence.md`) | The design must cover credentials and sensitive payloads that are never persisted, a classification of what can and cannot be reconstructed, digests of low-entropy values that can be enumerated, immutable versions for reference targets, and retention and access policy for logs | Three reviews in a row found a P1 of the same class (r4, r5, r6 below). The rule for repeated findings of one class says to stop patching and redesign. |
| E5: controlled privilege escalation for blocked verification (`skill-extraction-workflow/references/source-to-skill-extraction.md#blocked-verification`) | First separate a sandbox denial from a real failure. Escalate only for reviewed, trusted commands, grant only the blocked capability, and require host policy and user approval. Escalation is never the default, and never a way to get past a real failure. | The source rule assumes "the repository's own trusted commands". Applied to any repository, it would let a command that the repository controls use a sandbox denial as a reason to get host credentials or network access. |

## Batch IV: C3, a word budget for skill entry pages

C3 stops `SKILL.md` bodies from growing without turning every existing long page red on its first day. It extends the existing size gate, `check-size-budget.sh`, and adds no manifest, dependency or second runner. `skill-extraction-workflow` owns the implementation and `testing-strategy` the test layer. The risk tag is `shared-gate`.

How words are counted (`body_words`):

- Only the body after the YAML frontmatter counts. The canonical validator already limits the frontmatter.
- A run of Unicode letters or digits is one word. Each Han character is one word. Each invalid UTF-8 byte is one replacement unit. Punctuation does not count.
- Other scripts written without spaces still count as runs, so the measure fits only space-separated text and Han text.

### C3 verdict decision table

The uniform limit is 5000. A page that was already over the limit may stay level or shrink, and once it is under the limit it loses its old allowance. The allowance comes from the Git merge base that the size gate already resolves, so a candidate cannot raise its own limit by editing a manifest.

| Input class | Base state | Head state | Verdict | Required trace |
| --- | --- | --- | --- | --- |
| New page, or page within the limit | none / `body_words <= uniform_limit` | `body_words <= uniform_limit` | pass | one fixture that must be blocked, one that must pass |
| New page, or page within the limit | none / `body_words <= uniform_limit` | `body_words > uniform_limit` | fail | RED fixture; the message gives path / actual / allowed |
| Page already over the limit | `body_words > uniform_limit` | `body_words <= base body_words` | pass | an unchanged and a shortened page, which must both pass |
| Page already over the limit | `body_words > uniform_limit` | `body_words > base body_words` | fail | growth RED fixture; allowed = base body words |
| Comparison needed but the base cannot be resolved | unavailable / malformed | any | unevaluated / blocking | fail-closed propagation fixture |

### C3 acceptance and test register

All six passed.

| ID | Scenario | Baseline that went RED | Command |
| --- | --- | --- | --- |
| C3-A | The count is stable, ignores frontmatter, and cannot be bypassed with Han text that has no spaces | The old script had no word delta; a frontmatter mutation turned a valid sample red | `bash skills/skill-extraction-workflow/scripts/test_check_ccl_size_budget.sh` |
| C3-B | A new page over the limit is blocked with path / actual / allowed | The old script let 5001 words through; English and Han samples are now both blocked | same |
| C3-C | A page over the limit passes when level, shorter or renamed without growth, is blocked when it grows, and falls back under the uniform limit once it shrinks below it | With the growth check disabled, 5001→5002 was wrongly allowed | same |
| C3-D | An unresolvable base never prints a false green `ok` | A changed page over the limit reports partial, rc=1, no ok | same |
| C3-E | `check-ccl-skills.sh` passes the C3 result on | The wrapper still propagates a nonzero exit from `check-size-budget.sh`, with no second wiring | `test_check_ccl_regressions.sh` and `CCL_SKILL_BASE_REF=dev check-ccl-skills.sh .` |
| C3-F | The current pages pass when the gate first lands, and an ordinary change needs no regenerated manifest | 32 entry pages, 11 over the limit at both base and head, delta `+0` | canonical run on the exact candidate |

Evidence on the exact candidate:

- With the new fixtures, the old implementation returned rc=1 and first failed on the missing `changed_entrypoint_word_delta`. The new one returns rc=0.
- Two mutations turned the suite red and restoring them turned it green: disabling `strip_frontmatter`, and disabling the growth check for pages over the limit.
- `test_check_ccl_regressions.sh` printed `test_check_ccl_regressions_fast_ok`.
- `CCL_SKILL_BASE_REF=dev bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` returned rc=0 in about 11 seconds, with `entrypoint_word_budget_over_limit_count_base=11`, head=11 and `entrypoint_word_budget_blocking_ok`.
- Contract coverage, public sanitization, Markdown links and `git diff --check` all returned rc=0.
- The review results are not written into the reviewed candidate. The authority is the `candidate_sha256` of the frozen packet and the rows under `.work/review-evidence/023-c3-*`, outside the repository.

Limits: the gate protects trusted contributors from growth they did not notice. It does not claim to stop someone who changes the validator and its tests together; review covers a change of policy.

## What the probes measured

Each probe gave the skill text of the base and of the head to a model and scored the answers against fixed keywords. The final evidence uses provider `codex`, model `gpt-5.6-luna`, 4 rounds per arm. The runner aborts on a nonzero exit or empty output, and stores the regular expressions with their flags, so the raw answers can be scored again.

| Probe | Base → head | Bound to |
| --- | --- | --- |
| Batch I, verify the world (F23) | **0/4→0/4**, no effect observed | base `31d3b3f`, head `17b3231` |
| Batch I, with-key smoke | **4/4→4/4**, no difference | same |
| Batch I, wording is behavior (F22) | **0/4→4/4** | same |
| Batch II, session-vantage leakage | **3/4→4/4** | head `f4e03ed` |
| Batch II, enforcement at the executor | **4/4→4/4**, no difference | head `f4e03ed` |
| Batch II, postmortem criteria (F25) | **0/4→4/4** | head `f4e03ed` |
| Batch IIb, alternatives | **0/4→4/4** | head `17b3231` |
| Batch IIb, consumer classes | **0/4→1/4**, weak | head `f4e03ed`; the prompt inputs are byte-identical at `17b3231` |
| Batch IIc, lease (F26) | **0/4→3/4** | head `f4e03ed` |
| Batch III, review mining | **4/4→4/4**, no difference | head `17b3231` |

- Probes with no difference or a weak one stay in the record as measured.
- A rerun of the consumer probe produced no first line in 21 minutes and was stopped with exit 130. It is not evidence.
- The keywords for F22 and F25 were too loose to support a difference, and the table still shows the scores they gave. The evidence for a difference is a stricter re-grade of the answers stored in the runs that first supported the rows (base `759dc603`, head `fb41e11b`), bound by sha256: 0/4→4/4 for both. The two later runs in the table were not graded again. The original runner and JSON are unchanged.
- The register keeps the scores of the run that first supported each row (base=`759dc603`, head=`fb41e11b`).
- The fixtures F22 to F27 in `eval/behavior-fixtures.jsonl` are advisory and scored by people.

## Verification of Batches I to III

- Batch I at 8713cf4: `ccl_skill_check_clean_ok`, `r0_status=private-ok`, `entrypoint_size_blocking_ok`, and no source name in executable text.
- The final candidate `56c15a6` was merged once with `--no-ff` onto parent `31d3b3f` in a new temporary worktree, and the merge tree was byte-identical to the feature tree. On it, `CCL_SKILL_BASE_REF=31d3b3f bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` exited 0 with 56 firing-path locators resolved (the register's pointers to the places where its rules take effect), and `CCL_SKILL_BASE_REF=31d3b3f make test` exited 0.
- An earlier full run, and one rerun of the script that owns the test, failed on one assertion that this round had not touched: a wall-clock limit of `<=8s` for a hanging Codex process. The result fields were the expected timeout, cascade and exit137. Both passed after an unrelated 600-second Kimi process had ended, so the failure was put down to load on the machine.
- Entry pages did not grow: relative to the base, `testing-strategy` is 146 bytes shorter and `skill-extraction-workflow` 118 bytes shorter.
- Without an explicit base, the gate would also have included a `code-review` change already merged into the local `dev`, so that result was not used to judge this candidate.
- A final change to this plan's scope text (worktree branch `worktree-023-scope-closeout`) was to be checked by the document gates and one independent review. The plan still showed that check as `pending`, and the record does not say how it ended.

## Authorization

This plan grants no permission to change anything: no local edit, no check that writes to disk or changes repository state, no commit, push, merge request, merge into `dev` or move of `main`. Each of these, and the start of each batch, needs its own recorded instruction from the user. The person or agent acting checks for it first and notes where it is recorded. The only exempt operations are read-only ones that have been checked to have no local, network, credential, child-process or remote effect. A flag such as `--dry-run` does not make a command read-only; until its real effect is checked, treat it as one that changes state.

## Review findings that shaped the result

A round consists of an independent review and an adversarial challenge, both run by Codex unless noted. Each batch has its own chain, with a budget of the first review and at most 4 challenges. The last round must be a fresh, full challenge of the final candidate, every P0 and P1 must be settled before the commit, and the check for private names runs for every batch. If the candidate changes, both the review and the challenge run again in full. Before the merge, Kimi had to review and challenge the complete final diff, and any finding or invalid result blocked the merge.

Accepted findings were fixed. The hashes identify the reviewed packet and its commit.

### Reviews of the plan

| Chain | Candidate and commit | Finding | Outcome |
| --- | --- | --- | --- |
| **`023-plan-r1`** | `9b53a0d4…` = eb7ea2f | Review P1: retrying with escalated privileges is a security trap (E5). Review P1 and challenge P1: the plan authorized its own push and merge request | Accepted. E5 rewritten as described in Batch V; each remote action needs its own instruction |
| **`023-plan-r2`** | `7db20d88…` = 4d76d64 | Review and challenge P1: the plan still vouched for its own permission to commit | Accepted. The plan grants no Git permission |
| **`023-plan-r3`** | `db1bebcb…` = fd6c3e0 | Challenge P1: "local edits and verification by default" is also a permission the plan gives itself | Accepted. The plan grants no permission to change anything |
| **`023-plan-r4`** | `1b3e9d35…` = ebd45ab | Challenge P1: D1 would force credentials in user messages and tool results into the log | Accepted. Reconstructable does not mean stored as is; credentials stay out of what the model sees and out of the log |
| **`023-plan-r5`** | `bdf391df…` = 3b79506 | Review and challenge P1: the references from the r4 fix point to targets that can change, so "reconstructable" is a false promise | Accepted, and D1 narrowed to a complete classification of what the model saw. The next finding on D1 would move it out |
| **`023-plan-r6`** | `5a821553…` = 79f8942 | Review and challenge P1: digests of low-entropy sensitive values can be enumerated, and the security owner had no name | Accepted. D1 deferred to Batch V as decided in r5 |
| **`023-plan-r7`** | `7f5d4913…` = 0c78860 | Challenge P1: "everything-logged" in D5 brings the D1 topic back in | Accepted. D5 says nothing about logs |
| **`023-plan-r8`** | `8b52190c…` = 0da11d9 | Challenge P1: the `--dry-run` exemption judged a command by its spelling | Accepted. Only verified effects count |
| **`023-plan-r9`** | `b0d54c41…` = 7bc7d00 | P1: D3, D4, D6 and E5 touch permission and sandbox boundaries and cannot be marked "security not applicable". P1: B7 allowed old green checks to be reused without a condition | Both accepted |
| **`023-plan-r10`** | `7aac7f68…` = a421dae | Challenge P1: the agent doing the work could name itself security owner | Accepted. The owner is the maintainer, who records a decision for each item; without it the item is held |
| **`023-plan-r11`** | not run | The user asked for a report after r10 and then for work to start | The r10 state served as an `interim` baseline |

### Reviews of Batch I

| Chain | Candidate and commit | Finding and outcome |
| --- | --- | --- |
| `023-I` | 8771349… = 60bd221 | P1: a with-key test that skips itself looks green but did not run; a third-party model gives only confidence. Accepted (B6) |
| `023-I-r2` | 05e20ddb… = c3a40f4 | P1: D2 as an absolute rule would delete schema discriminators the model needs. P1: pinning text word for word conflicts with the rule on which tests to keep. Both accepted. P2, no skill eval: routed, that is, left to another owner; the record does not say which |
| `023-I-r3` | 3c74ba48… = 98318b3 | P1: "rerun the command" is dangerous for a command with side effects; observe the lasting effect instead. P1: "only a real model proves it" conflicts with the weak class. Both accepted |
| `023-I-r4` | 8131c3d4… = 05bc3da | P1: "recent" is too vague. Accepted: bind to the candidate tree and to the generation of provider, model, config and environment |
| `023-I-r5` | 1c7959fa… = c71bae0 | P1: CI covers the full matrix only if it has a blocking job. Accepted. P2: the rules had no eval |
| `023-I-r6` | e6ab0153… = dd7e9be | P1: a compressed line on drift in vendored code had lost the network, delete, exec and human-authorized conditions. Accepted: restored inline, with an equal cut elsewhere |
| `023-I-r7` | c0d47757… = 82ad944 | P1: a live smoke test could choose a tool with side effects; use an isolated tenant, least privilege and an allowlist of reversible tools. P1: public contract discriminators may appear only through the schema or a bounded repair diagnostic. Both accepted |
| `023-I-r8` | 0e0eee3c… = 2a8dc46 | P1: teardown does not run in a killed process, so add a TTL and a cleanup job outside the process. P2: the ban on mode and agent names covers internal names only. Both accepted |
| `023-I-r9` | 8d5e1683… = 52a7888 | P1: a log written by the thing under test is only its own report; use an outside record from the authoritative system or an independent observation of the state. Accepted. P1, no skill eval: refuted, because `eval/AGENTS.md` makes evals advisory. Fixtures F22 and F23 were added |
| `023-I-r10` | d8632a3e… = e552e7f | P1: B5 left out unsafe and privileged boundaries. Accepted. P1, run a behavior eval: refuted on the same ground, and the differential probes were run instead |
| `023-I-r11b` | 3553a6b series | P1: a third-party provider has no generation to record. Accepted: record its identity and limits, and treat the evidence as weak. P2: D2 shows no difference, so its register row is a `semantic-control` (no failure was observed without the change) |
| `023-I-r12e` | 19aff362… = a97d371 | P1: "credentialed job" excluded local and self-hosted models. Accepted: the rule asks for a designated job with a live model, and for credentials only when the provider needs them. P2: the `RED-baseline` row (evidence that a check failed without the change) was not honest (0/3 on both arms for the full rubric). Accepted: the grader was fixed and rerun (base 1/4, head 1/4; by marker 1/7→6/7), and the row is marked partial |
| `023-I-r13` | 6c29320… = 8713cf4 | P1s: the evidence script ignored Git's exit code and read a moving `dev`. Rewritten with immutable commits, input sha256 and stop on failure (`evidence/red-baseline-023-I-final.json`). "Evidence is incomplete" stays as a known gap, because an advisory eval cannot be a gate |

### Reviews of Batches II and III

| Chain | Finding and outcome |
| --- | --- |
| `023-II-r1` | P1: the version-stamp rule would delete stable API and schema versions. Accepted |
| `023-II-r2` | P1: mandatory alternatives, no invention, and no legal value for a new decision would push people to invent; `none-considered` added. P1: three criteria would have excused an incident with user impact from a postmortem. Both accepted. P1: no eval |
| `023-II-r3` | P2: F23 used a type that the corpus does not have. P2: the explanation of how force-with-lease fails was wrong; the real case is a tracking ref that moved after review. P1: banning `this cut` would delete anchored wording in a change history. All accepted |
| `023-II-r4` | P1: the consumers of a public export are outside the repository, so "used only by tests or documents" could delete a public contract. Accepted, with the fixture type fix |
| `023-II-r5` | P2: a phrase about where the practice came from broke this round's own rule on session-vantage leakage. Removed. P1: the owner rule for F23 was not in the packet, so each fixture now names its owner |
| `023-II-r6` | P1s: the topology check used an old tracking ref, a warning about typos conflicted with steps required in every case, and the fixtures had not been run. Accepted. The order is now fetch, record the commit id, check that same reference, rebase, push with a lease. Challenge P1: the F26 rubric repeated the wrong mechanism. The record gives no outcome for it here, but the rubric in `eval/behavior-fixtures.jsonl` now describes the right one |
| `023-II-r7/r8` | P1: asking `none-considered` to explain why no comparison was needed forces invention when it was simply not done. Accepted: write the true reason, including time pressure, not having thought of it, or a lapse in process |
| `023-II-r9` | No usable verdict. The number is kept to match the files outside the repository |
| `023-II-r10/r11` | P1: the F27 rubric rewarded deleting a public API. Rewritten. P1: F26 had no differential probe. One was run: base 0/4, head 4/4 |
| `023-final2` | P1: `fetch origin <branch>` may write only FETCH_HEAD, and `origin/<branch>` is then stale. Accepted: record `remote_oid=$(git rev-parse FETCH_HEAD)` and use that value throughout. P2: a register row and the owner's rule gave different postmortem thresholds. Accepted |
| `023-evidence` | P2: the probe runner ignored exit codes and stderr, so a failed call counted as a miss and could fake an improvement. Accepted: the runner now aborts, a wrong model name proved that the guard fires, and every probe was rerun |

Five rounds in a row asked to turn the new judgment fixtures into a blocking gate. `eval/AGENTS.md` says nothing in that directory may become a merge gate. The decision was to narrow rather than patch: the fixture file states its advisory status in `F0-contract`, and each fixture names its owner and any probe result. Making it a gate would first require changing that contract, which was out of scope.

### Final review by Kimi

The review wrapper refused twice: a large packet with `packet_too_large_for_inline`, then a packet of under 16KB with `kimi_tool_capability_unverified`. Neither run gave a verdict, and neither counts. The second came from `EMFILE` in the Node watcher on that machine. The user authorized running Kimi by hand for that session, and the wrapper was to be fixed in a separate one. Kimi was run by hand on the complete diff, in a temporary directory without Git.

| Candidate | Result |
| --- | --- |
| `dd52ab3` (548044 bytes, sha256=`30111d12d8dbe18d34c4bb2898eebd44891f05a8d12d5ac401d520f8786cdd66`) | 1×P2: the testing entry told readers to leave the matrix to CI without saying that CI needs a blocking job. Accepted; `8de5167` restored the condition |
| `8e5a28c` | 1×P2: a stored raw answer contained a local temporary path. Accepted; the path became `<probe-tmpdir>` with a `redactions` field, and no score changed |
| `e989415` | The size gate found that the first fix had made the testing entry 133 bytes longer. Repeated wording was cut, leaving it 4 bytes under the base. Batch I was rerun: 0/4→1/4, 4/4→4/4, 1/4→4/4 |
| `57282f8` | 10×P2, 8 accepted: three pointers to references made mandatory again, a precondition restored, the rule on which literal-text tests to keep and which to convert put the right way round, regex flags stored by every runner, and four corrections to the record. A stray character in a stored answer was left alone because the answer is verbatim. The finding on broad keywords was first refused, then reopened and fixed. The affected probes were rebound to `17b3231` |
| Final diff (3409 lines, sha256=`ca4997f842828d25bdc8dd07f1be2ba510c099458560df73bd050438591cadd0`) | Review: `NO_BLOCKING_FINDINGS`. The challenge recomputed all 12 JSON files and returned 4×P2, all accepted: F26 bound to the latest 0/4→3/4, the evidence contract corrected on what the runners read, the strict re-grade of F22 and F25 added, and a limit recorded. Where a reference did not exist yet at the base, the prompt said so and gave its file name. The name can hint at the answer, so a "no difference" result from those runs does not prove that a rule has no effect |
| Fix diff (353 lines, sha256=`b4f904a6f85ab0904a9baca176551527243c1a468e126fd9932b74e735fdbdc1`) | `NO_BLOCKING_FINDINGS` |

### What we learned about reviewing

- A reviewer that sees only the diff reads a shortened line with a pointer as a lost condition. Keep the conditions that matter inline.
- Prove that a grader can report a failure before you use it.
- In zsh, `--paths $VAR` is not split into words and gives an empty packet (`empty_diff`). Write the paths out or use `${=VAR}`.
- `review_gate.sh --timeout` above 600 and a packet above 200KB both return `invalid_input`; the timeout is not clamped.
- When a reviewer says evidence is missing, first find out whether the candidate lacks it or the packet did. In the second case, add the paths or run a separate evidence review, and do not change the candidate to please the reviewer.
