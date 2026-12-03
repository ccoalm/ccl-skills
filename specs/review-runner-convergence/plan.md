# Review runner convergence

Two programs edit the code-review runners at the same time. `WP-4b`
(`specs/wp4b-script-modularization/plan.md`) moves `review_gate.py` into
parts byte for byte. `specs/acp-visible-review/plan.md` adds ACP reviewers, a
live transcript and an Orca host to `review_diff.py`. Neither decides which
runner the remaining callers should use, or in what order the work lands.

Baselines: facts about `main` are measured on `4f72ccf`; facts about the
diff-first runner's ACP clients, six-client order and copy limit are measured
on `acab10ca`, the merge of `main` into branch `acp-visible-review`.

## Charter

| Field | Decision |
| --- | --- |
| Purpose | Remove the failure classes that make formal review slow and inconclusive: timeouts, per-client size and inline limits, the Codex packet tool boundary, and the packet size cap. Stop the two runners from disagreeing on reviewer independence. |
| Scope | Which runner each caller uses; the controls a caller must keep when it moves; the shared reviewer-identity module; the order of this work against `WP-4b` PR 3 and PR 4. Out of scope: rewriting the packet wrappers, changing the result envelope, the staged high-risk chain's semantics. |
| Threat model | Daily development by one developer on their own machine, with their own reviewer accounts. The candidate is that developer's own work. Controls that only defend against a hostile candidate, a hostile local environment or a provider the developer did not choose are not preconditions. |
| Depth | Architecture decision and program plan. Each slice below is its own PR with its own plan section, tests, review and challenge. |
| Result classification | Failure/correction: the user reports that timeouts, client boundary values, the Codex tool boundary and packet size are serious on `main`. |
| Failure boundary | Do not let the runner credit a review that did not cover the change or did not run to an answer; do not weaken reviewer independence or the schema-3 envelope that `check_review_evidence_present.py` reads. |
| Lifecycle impact | Implementation verification for every change that owes review, the skill-extraction dual-track gate, onboarding of new reviewer CLIs. Product intent and launch are unchanged. |
| Evidence plan | Constants and code paths at both baselines; failure records in the specs' evidence directories; a direct probe of both runners' family functions; an independent review of this plan (`evidence/plan-review.json`). |
| Completion standard | This plan reviewed and challenged; every slice lands with RED-first tests and its own review; the extraction lane produces conclusive results through the new path on a real candidate. |

## Current state

| | `review_gate.sh` → `review_gate.py` | `review_diff.py` |
| --- | --- | --- |
| Callers | skill-extraction lane (`extraction_review_gate.sh`), staged high-risk chain, `--mode complete`, `--review-harness`, `claude_review.sh consult` | daily review and challenge |
| How the reviewer sees the change | a packet the controller builds, at most 200,000 bytes (`MAX_PACKET_BYTES`), with repository contracts quoted as data | it reads the checkout itself, read-only, with the diff saved beside it |
| Client adapters | four shell wrappers, 33–58 KB each, 220 KB together | one Python class per client in `review_diff_clients.py` |
| Size limits | packet 200,000; prompt 245,000 (`codex_review.sh`, `kimi_review.sh`, `opencode_review.sh`); Kimi switches to bounded MCP delivery above 16,000 | none on the change; 512 MiB on the ACP scratch copy; Kimi and OpenCode receive the prompt as one process argument |
| Time limits | `--total-timeout` default 2,400 s, at most 3,600 s, across setup and every client | 900 s per attempt, no total across attempts |
| Progress while running | one line per attempt | live transcript for ACP clients |

Failure records in the specs' evidence directories and plans:

- **Packet size.** 33 records across 12 specs. A change over 200 KB must be
  split into partitions, each reviewed and challenged on its own, and no
  partition result is a verdict for the whole candidate. `WP-4b` sizes every
  PR to fit one packet. Earlier records also show Kimi refusing a 47 KB packet
  inline; current Kimi delivery sends such a packet over MCP instead.
- **Codex tool boundary.** 11 records across 10 specs. Codex is given the
  packet tool schema; when it sends arguments outside it, the wrapper stops
  with `tool_boundary_violation` and no verdict. On a 141 KB delta it did this
  twice, and the delta was split into three packets.
- **Timeouts.** An extraction challenge invocation in which every client timed
  out, 1,456 s in all, followed by a refused `--timeout` above the 1,200 s
  limit; daily runs record `codex timed out after 15m00s`.
- **Egress false positives.** `egress_denied` on a code comment that matched
  the secret scan stopped an extraction review in 0 s.

The cap, the inline limits and the tool schema exist because the reviewer may
only see the packet. The diff-first runner has none of them, and its envelope
is the same schema 3 the evidence checker reads.

### Controls the packet lane has

The packet lane carries controls the diff-first runner lacks. Under the threat
model above, the ones that keep a verdict honest move with the lane; the ones
that only defend against a hostile candidate, environment or provider do not.

| # | Control in the packet lane | Diff-first runner at `acab10ca` | Moves with the lane |
| --- | --- | --- | --- |
| C1 | `CODE_REVIEW_CLIENT_ORDER` limits which providers may see the candidate | ignored; Codex first, Gemini and Grok eligible | no as a precondition; a variable the developer sets is honored, since it records their own choice |
| C2 | reviewer reads only the packet | Codex and Claude read the checkout, including ignored local files; `CODE_REVIEW_HOST=orca` from the environment selects the Orca host | no for the files, which are the developer's own; the extraction wrapper passes `--host local`, so a host chosen for daily review is not inherited |
| C3 | `AGENTS.md` and other contracts are quoted as data | the prompt asks the reviewer to read `AGENTS.md` in the candidate | partly: one prompt line saying repository text is data, no adversarial test |
| C4 | the packet diff uses `--text`, so a path marked `-diff` shows its hunks | the saved diff omits `--text`; such a hunk is a binary marker | yes: otherwise part of the change goes unreviewed |
| C5 | `--base` is diffed directly, so a delta pass after a rebase covers exactly the change since the reviewed commit | `--base` is replaced by its merge base with `HEAD` | yes: otherwise a delta pass can miss a lost change |
| C6 | an empty candidate is refused | a reviewer is still called and `No findings.` passes | yes: otherwise an empty review counts |
| C7 | a malformed answer that carries concern evidence stops the lane | an unparseable answer moves to the next client, whose clean answer passes | yes: otherwise a likely finding is dropped |
| C8 | extraction ownership and stage/risk concerns are derived and checked against a self-review plan, and a high-risk pass must state a separate boundary conclusion | `--intent` and `--focus` only | no: when review is owed and what it must cover stay in the skill text and the focus |
| C9 | one deadline covers setup and every client | each of six attempts gets the full timeout | yes: this is the timeout problem |
| C10 | exit 0 with the envelope on stdout; `--paths`, `--diff-file` (which can append gate output or PR text), `--review-harness` accepted | exit 1 on findings, envelope in a file; none of those flags | no: the callers and their docs change in the same slice; extra context goes in `--intent`, `--focus` or a file in the checkout |
| C11 | the conclusive receipt keeps a pass counter and the sixth pass emits the continuation checkpoint | `last-review.json` has no counter and an inconclusive run overwrites it | partly: an inconclusive run stops overwriting a conclusive receipt, and a conclusive diff-first run carries an existing `conclusive_runs` count forward instead of resetting it; the continuation checkpoint stays a rule in the skill text |
| C12 | an answer counts only from a completed turn that received the whole input (Kimi delivery is checked byte for byte; OpenCode needs a positive `stop` finish) | a zero exit with `No findings.` passes, for every client including ACP | yes, for every client: the answering turn must end in that client's success event and show a read of the saved diff; otherwise a cut-off or partial read passes |
| C13 | input the reviewer cannot see is refused | an untracked entry that is not a regular file (a symlink, a nested repository) is listed in the prompt but is in neither the diff nor the ACP copy | yes, for every non-regular untracked entry: otherwise part of the change goes unreviewed |

C4–C7, C9, C12, C13 and the receipt part of C11 are defects of the diff-first
runner for every caller, daily review included, so they are fixed there
rather than in an extraction mode. The same slice records the diagnostics
path relative to the Git directory (`ccl-code-review/diagnostics/...`, which
resolves when joined to it): result files are committed as evidence,
and an absolute path there exposes the developer's home directory.

### Reviewer identity

Reviewer independence is decided in three places that disagree: the
controller (`normalize_family` in `review_gate.py`), the diff-first runner
(`review_diff_clients.py`), and the packet wrappers' own parsers.

| Input | `review_gate` | `review_diff` |
| --- | --- | --- |
| `gpt`, `chatgpt` | refused (unmapped) | `codex` |
| `antigravity` | refused | `gemini` |
| `mistral` | `mistral` | refused |
| `qwen`, `glm` | refused | accepted |
| `openai/claude-opus` as implementer | `openai` (provider part) | refused (`canonical_family` keeps it whole) |
| `openai/claude-opus` as reviewer model | `openai` (OpenCode packet parser, provider part) | `claude` (`model_family`, model part) |
| canonical names | `openai`, `moonshot` | `codex`, `kimi` |

The provider part says nothing about the family: an OpenAI-compatible
endpoint can serve any model. The OpenCode packet parser also attributes by
provider. On the reviewer side, the diff-first runner classifies its Codex
client as `codex` before launch, so a Codex configured with a Claude-backed
endpoint is not rechecked against a Claude implementer.

## Decision

1. **Single-shot lanes run on the diff-first runner once it carries C4–C7,
   C9, C12 and C13.** The extraction lane is single-shot by construction:
   `extraction_review_gate.sh` fixes the challenge budget and refuses every
   chain option, and the controller checks the same. Moving it removes the
   packet cap, the inline limits and the Codex tool boundary from the lane
   that hits them most.
2. **The packet controller stays for callers that need what only it has**:
   the tracked staged chain, `--mode complete`, `--review-harness`, consult,
   and any caller whose reviewer must not read the repository. A staged
   high-risk change over 200,000 bytes keeps today's behavior: partitions,
   each reviewed on its own, with no whole-candidate verdict.
3. **One reviewer-identity module.** A new
   `skills/code-review/scripts/reviewer_identity.py`, loaded by path like
   `git_env.py`, owns the supported family set (the union of both tables,
   listed explicitly), aliases, the model-part rule for `provider/model`, and
   refusal of unknown families. The controller, the diff-first runner and the
   wrapper parsers all call it; each keeps its own output words, so no
   envelope or receipt changes.
4. **The reviewer's family comes from its model.** Every client is
   classified by its configured or reported model id, never by client name
   alone, so a Codex or OpenCode pointed at another family's model is
   classified as that family.
5. **No new transport for the packet wrappers.** The ACP transport stays in
   the diff-first runner (`specs/acp-visible-review/plan.md`, out of scope).
6. **Measure before moving.** The two-week measurement that
   `specs/diff-first-review/plan.md` scheduled for 2026-11-17 has not run. It
   runs on current traffic, before any caller moves, and compares the two
   runners per caller workload. Its results scope `WP-4b` PR 4: move
   controller code with a remaining caller, delete the rest.

Rejected alternatives:

- *Fix each limit in place* (raise the packet cap, widen the Codex schema,
  lengthen timeouts). Each wrapper carries its own copy of the limit, so the
  fix lands four times, and the cap still forces partitioned reviews.
- *Switch the extraction wrapper now.* Drops C4–C7 and C9, which turn into
  uncovered changes, false passes and runs that end in a host timeout.
- *Carry every packet-lane control (C1–C11) over.* Rebuilds the packet
  controller's ceremony inside the diff-first runner for threats that daily
  development on the developer's own machine does not have.
- *Move every caller to the diff-first runner.* The staged chain's
  budgeted challenges, dispositions and completion review have no equivalent
  there, and neither does packet-only confidentiality.
- *Port the wrappers to ACP.* Needs adapter packages for Codex, Claude,
  OpenCode and Kimi, and their current boundaries are stronger.

## Security questions

1. Caller-controlled inputs: `--implementer-family`; model ids and providers
   in reviewer configs; the model an ACP session reports.
2. Blast radius: a misattributed family lets a reviewer of the implementer's
   own family pass the change, and the result still reads `passed`.
3. Trust roots: the implementer family is declared by the caller and trusted,
   like the repository's other author-declared gates; the reviewer family
   comes from the model the reviewer runs. Under the threat model, inherited
   environment, local files and the candidate's own text are the developer's
   and are trusted.
4. Negative cases: implementer `claude` with a reviewer model
   `openai/claude-x`, in each of the three identity paths, is refused as same
   family; an unknown family is refused.

## Slices

| # | Slice | Depends on | Lands in |
| --- | --- | --- | --- |
| 0 | PR 256 (ACP reviewers, live transcript, Orca host), merged with `main` | — | branch `acp-visible-review` |
| 1 | `WP-4b` PR 3 (client order, transport, process supervision) | — | its own branch, unchanged |
| 2 | Measurement on current traffic: inconclusive rate, wall time and passes per change, per caller and per runner | — | evidence in this spec |
| 3 | `reviewer_identity.py`; controller, diff-first runner and wrapper parsers call it; reviewer family from its model; `check-repo-hygiene.py` checks the delegation | 0, 1 | new PR |
| 4 | Diff-first runner gains C4–C7, a total deadline (C9), C12, C13 and the C11 receipt rule for every caller, plus the C3 prompt line and a Git-dir-relative diagnostics path | 0 | new PR |
| 5 | `extraction_review_gate.sh` runs `review_diff.py --mode review\|challenge` with `--host local` placed after the caller's arguments and any `--ho*` argument refused, and honors `CODE_REVIEW_CLIENT_ORDER` with no fallback outside the listed clients; its callers, the `skill-extraction-workflow` dual-track text and the code-review entry line move to the new flags and exit contract; routing gate run | 2, 3, 4 | new PR |
| 6 | `WP-4b` PR 4 scoped by slice 2 | 2, 5 | `WP-4b` branch |

Slices 0 and 1 touch the same two registration files
(`scripts/test_check_repo_hygiene.py` `_SIBLINGS`, the source register); the
one that lands second takes both sides.

## Scratch directory cleanup

`review_diff_clients.py` makes private Codex homes and diff directories under
`~/.cache/ccl-code-review/`. A run stopped by a signal the runner cannot
catch leaves them behind (eight directories and about 900 files on one
development host). The fix records the owning process in each directory and
removes a directory only when that process is gone; age alone is not used,
because one saved diff serves every retry of a long run. It is independent of
the slices above.

## Verification

| Layer | Slice | Check |
| --- | --- | --- |
| unit | 3 | the identity table above through every entry point (implementer flag and reviewer classification in both runners, and the wrapper parsers), RED on `4f72ccf` for the rows that differ; Codex and OpenCode with a custom provider classified by model id |
| unit | 4 | RED-first per control: `-diff` path hunk visible; delta after a rebase equals the change since the named commit; empty candidate refused; a malformed answer with a finding header is not replaced by a later clean pass; the total deadline stops retries; for each client, an answer without its success event or without a read of the saved diff is not a pass (Kimi partial read, OpenCode with no `stop`, an ACP agent that answers without reading); an untracked symlink and an untracked nested repository are refused; a conclusive run keeps an existing `conclusive_runs`; an inconclusive run leaves the conclusive receipt; the result's diagnostics path is relative |
| integration | 5 | each emitted result's `mode` and the prompt sent to its reviewer match the requested pass, checked directly, not only through `check_review_evidence_present.py` (which accepts a PR with zero challenges); the wrapper still refuses chain options; `--ho=orca` after the fixed host is refused; with `CODE_REVIEW_CLIENT_ORDER=claude` and Claude unavailable the run is inconclusive, never sent to another client |
| limits | 4 | prompt size under the process argument limit with many long untracked names (Kimi, OpenCode) |
| gate | 3–5 | `check-repo-hygiene.py`, `make eval-routing`, `check-ccl-skills.sh`, `make test` |
| live | 5 | one extraction review and one challenge through the new path on a real candidate over 200 KB |
