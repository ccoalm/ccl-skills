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
| Scope | Which runner each caller uses; the controls a caller must keep when it moves; the shared reviewer-identity module; the order of this work against `WP-4b` PR 3 and PR 4. The packet wrappers are replaced client by client (slices 7 and 8), not rewritten in place. Out of scope: changing the result envelope and the staged high-risk chain's semantics. |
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
| Client adapters | four shell wrappers, 33–58 KB each, 197 KB together | one Python class per client in `review_diff_clients.py` |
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
| C4 | the packet diff uses `--text`, so a path marked `-diff` shows its hunks | the saved diff omits `--text`; such a hunk is a binary marker | no: hiding a hunk with `-diff` is a hostile-candidate move, and `--text` puts raw bytes of genuinely binary files into the patch |
| C5 | `--base` is diffed directly, so a delta pass after a rebase covers exactly the change since the reviewed commit | `--base` is replaced by its merge base with `HEAD` | yes: otherwise a delta pass can miss a lost change |
| C6 | an empty candidate is refused | a reviewer is still called and `No findings.` passes | yes: otherwise an empty review counts |
| C7 | a malformed answer that carries concern evidence stops the lane | an unparseable answer moves to the next client, whose clean answer passes | yes: otherwise a likely finding is dropped |
| C8 | extraction ownership and stage/risk concerns are derived and checked against a self-review plan, and a high-risk pass must state a separate boundary conclusion | `--intent` and `--focus` only | no: when review is owed and what it must cover stay in the skill text and the focus |
| C9 | one deadline covers setup and every client | each of six attempts gets the full timeout | yes: this is the timeout problem |
| C10 | exit 0 with the envelope on stdout; `--paths`, `--diff-file` (which can append gate output or PR text), `--review-harness` accepted | exit 1 on findings, envelope in a file; none of those flags | no: the callers and their docs change in the same slice; extra context goes in `--intent`, `--focus` or a file in the checkout |
| C11 | the conclusive receipt keeps a pass counter and the sixth pass emits the continuation checkpoint | `last-review.json` has no counter and an inconclusive run overwrites it | partly: an inconclusive run stops overwriting a conclusive receipt, and a conclusive diff-first run carries an existing `conclusive_runs` count forward instead of resetting it; the continuation checkpoint stays a rule in the skill text |
| C12 | an answer counts only from a completed turn that received the whole input (Kimi delivery is checked byte for byte; OpenCode needs a positive `stop` finish) | a zero exit with `No findings.` passes, for every client including ACP | yes, for every client: the answering turn must end in that client's success event and show a read of the saved diff; otherwise a cut-off or partial read passes |
| C13 | input the reviewer cannot see is refused, and new files are part of the packet | a new untracked file is listed in the prompt but its contents are not in the saved diff; a non-regular untracked entry (a symlink, a nested repository) is in neither the diff nor the ACP copy | yes: new untracked files are saved into the reviewed diff and non-regular entries are refused; otherwise part of the change goes unreviewed |

C5–C7, C9, C12, C13 and the receipt part of C11 are defects of the diff-first
runner for every caller, daily review included, so they are fixed there
rather than in an extraction mode. The same slice records the diagnostics
path relative to the Git directory (`ccl-code-review/diagnostics/...`, which
resolves when joined to it): result files are committed as evidence,
and an absolute path there exposes the developer's home directory.

### Reviewer identity

Reviewer independence is decided in four places that disagree: the
controller (`normalize_family` in `review_gate.py`), the diff-first runner
(`review_diff_clients.py`), the Orca host (`FIXED_FAMILY` in
`review_diff_orca.py`), and the packet wrappers' own parsers.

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

### Duplicated mechanisms

The same four CLIs (Codex, Claude, OpenCode, Kimi) are driven twice:

| Mechanism | Packet lane | Diff-first runner |
| --- | --- | --- |
| launch, private home, credential links, read-only posture | `codex_review.sh`, `claude_review.sh`, `kimi_review.sh`, `opencode_review.sh`: 4,366 lines, 197,342 bytes | one class per CLI in `review_diff_clients.py`, 33 KB |
| reading the answer | `parse_cli_review.py` (40 KB), `parse_opencode_review.py` (19 KB), `parse_probe_result.py` (54 KB), `kimi_packet_mcp.py` | each class, plus `review_diff_acp.py` for ACP |
| inconclusive exit, cleanup, signal handling | one copy in each wrapper | `judge`, `shielded` |
| family, receipt, deadline | the controller and each wrapper | the runner |

Inside the diff-first runner, three concerns are fused that vary on their own:

- **Transport** (how one turn runs and the answer is read): a one-shot process
  for Codex, Claude, OpenCode and Kimi; an ACP session for Gemini and Grok.
- **Host** (where it runs): a local process, or an Orca worker. The Orca
  `Worker` imitates a client, and `orca.select` repeats reviewer selection
  with its own family table.
- **Input** (what the reviewer can read): the checkout, or a scratch copy.
  The copy is tied to the ACP class (`copy = True`), not chosen per run.

Two live views exist side by side: the ACP transcript with its tmux follower,
and the Orca worker tab.

## Layering

One implementation per concern, used by both runners:

| Layer | Owns | Module |
| --- | --- | --- |
| Client | which CLI, its private home and config subset, its model and family | one adapter per CLI in `review_diff_clients.py` |
| Transport | running one turn to a deadline and returning a `Run` | the process path in `review_diff_clients.py`; `review_diff_acp.py` |
| Host | where the turn runs: locally through the transports above, or as an Orca worker that starts the CLI itself and owns that session, so the runner sees only its status and answer file | `review_diff.py` (local); `review_diff_orca.py` |
| Input | checkout, scratch copy, or packet; chosen per run, except that a local ACP client runs in a scratch copy for daily review and in an empty workspace with packet input (slice 8e) | the runner that calls the client |
| Policy | family and independence, verdict rules, result and receipt | `reviewer_identity.py`; the judging and recording code, shared |
| Orchestration | single-shot review or challenge; the staged chain, complete mode, consult | `review_diff.py`; `review_gate.py` |

A seam is cut only when it has two users: transport (process and ACP) and
host (local and Orca) already do; the input choice gets its seam when the
packet input lands. Selection is one function that takes the host as a
parameter, so Orca keeps no family table of its own. The live transcript is
the one live view; tmux and an Orca tab are ways to follow it.

The packet lane moves onto these layers one client at a time: the controller
asks a client adapter for a turn with packet input, and the client's shell
wrapper and the parser pieces only it uses are deleted in the same PR. Codex
goes first, since its packet tool boundary is the recorded failure. Each
cutover keeps what the packet lane promises its callers:

- packet input means the reviewer reads only the packet: an adapter that
  still has a shell or file reads outside the packet does not take over the
  packet lane until it can be restricted as the wrapper restricts it;
- the staged controller's verdict checks (per-concern conclusions, a
  malformed concern stopping fallback) stay in the controller and are not
  replaced by the single-shot judging rules;
- shared pieces stay until their last user moves: `parse_cli_review.py` and
  `kimi_packet_mcp.py` serve Kimi after Codex moves;
- a failure the wrapper treats as terminal, such as a packet tool violation,
  stays terminal: no later client's answer replaces it;
- owner-aware staged reviews keep their `native_skill_binding` attestation
  (`established` or `unavailable`);
- `claude_review.sh consult` gets a replacement entry point with its
  prompt-only and repository modes, its exit codes and `gate_eligible: false`,
  and the shipped recipes that call it move to that entry point before the
  Claude wrapper is deleted.

These are cutover conditions, checked in each client's own PR; this plan
does not specify how each adapter meets them.

The Orca host shares selection, identity and the total deadline with the
local one, but C12 and a model-bound family need evidence about the answering
turn (what it read, which model wrote the answer) that the worker interface
may not expose. Until it does, an Orca answer stays opt-in for daily review
and is not used by the extraction lane or the staged chain: the result
records the host, and the evidence checker and the PR reminder do not count
an Orca result as a formal pass. Orca-side expiry of a worker whose start
was never acknowledged is a capability the Orca host needs before that
changes. Its stop and
release calls count against the total deadline, and a start that times out
after creating a worker must still leave that worker found and stopped.

## Decision

1. **Single-shot lanes run on the diff-first runner once it carries C5–C7,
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
   `git_env.py`, owns the supported family set (the union of the tables,
   listed explicitly), aliases, the model-part rule for `provider/model`, and
   refusal of unknown families. The controller, the diff-first runner, the
   Orca host and the wrapper parsers all call it, and each checks the model
   it launches with, from the same read of the config that launches it; each keeps its own output words, so no
   envelope or receipt changes.
4. **The reviewer's family comes from its model.** Every client is
   classified by its configured or reported model id, never by client name
   alone, so a Codex or OpenCode pointed at another family's model is
   classified as that family.
5. **One client layer for both runners.** The shell wrappers are replaced,
   client by client, by the diff-first adapters with packet input (Layering).
   Their per-client limits, cleanup and parsing go with them.
6. **Measure before moving.** The two-week measurement that
   `specs/diff-first-review/plan.md` scheduled for 2026-11-17 ran on the month
   to 2026-12-03 (`evidence/measurement.md`). The diff-first runner carries
   83% of the runs analyzed. Of runs whose outcome was recovered, it ends
   inconclusive on 3%, mostly because the candidate changed during the
   review, and the tracked chain on 23%, mostly from the controller's input
   and chain checks and the packet tool boundary. Outcomes were recovered
   for 75% of diff-first runs and 35–65% of packet review runs, so the
   rates are bounded, not exact. `WP-4b` PR 4 waits for the shared result and receipt
   code, so it does not move controller code that the layering replaces.

Rejected alternatives:

- *Fix each limit in place* (raise the packet cap, widen the Codex schema,
  lengthen timeouts). Each wrapper carries its own copy of the limit, so the
  fix lands four times, and the cap still forces partitioned reviews.
- *Switch the extraction wrapper now.* Drops C5–C7 and C9, which turn into
  uncovered changes, false passes and runs that end in a host timeout.
- *Carry every packet-lane control (C1–C11) over.* Rebuilds the packet
  controller's ceremony inside the diff-first runner for threats that daily
  development on the developer's own machine does not have.
- *Move every caller to the diff-first runner.* The staged chain's
  budgeted challenges, dispositions and completion review have no equivalent
  there, and neither does packet-only confidentiality.
- *Keep both client stacks.* Every limit, timeout and family rule lands
  twice, and the two already disagree.
- *Port the wrappers to ACP.* Needs adapter packages for Codex, Claude,
  OpenCode and Kimi; the process transport already works in the diff-first
  adapters.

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
   `openai/claude-x`, in each of the four identity paths, is refused as same
   family; an unknown family is refused.

## Slices

| # | Slice | Depends on | Lands in |
| --- | --- | --- | --- |
| 0 | PR 256 (ACP reviewers, live transcript, Orca host), merged with `main` | — | branch `acp-visible-review` |
| 1 | `WP-4b` PR 3 (client order, transport, process supervision) | — | its own branch, unchanged |
| 2 | Measurement on current traffic: inconclusive rate, wall time and passes per change, per caller and per runner | — | evidence in this spec |
| 3 | `reviewer_identity.py`; controller, diff-first runner, Orca host and wrapper parsers call it; one reviewer selection with the host as a parameter; reviewer family from its model; `check-repo-hygiene.py` checks the delegation | 0, 1 | new PR |
| 4 | Diff-first runner gains C6, C7, a total deadline (C9), the C11 receipt rule under the controller's receipt lock, and a Git-dir-relative diagnostics path, for every caller | 0 | new PR |
| 4b | Diff-first runner gains C5 (exact delta base), C12 (completed turn that read the diff, per client and per host), C13 and the C3 prompt line | 4 | new PR |
| 5 | `extraction_review_gate.sh` runs `review_diff.py --mode review\|challenge` with `--host local` placed after the caller's arguments and any `--ho*` argument refused, and honors `CODE_REVIEW_CLIENT_ORDER` with no fallback outside the listed clients; its callers, the `skill-extraction-workflow` dual-track text and the code-review entry line move to the new flags and exit contract; routing gate run | 2, 3, 4, 4b, 6 | new PR |
| 6 | Shared judging, result and receipt code used by both runners, with the receipt written under one lock so a packet pass and a diff-first pass finishing together cannot lose `conclusive_runs` | 3, 4 | new PR |
| 7 | Packet input for the client adapters; the controller drives Codex through its adapter, and `codex_review.sh` with its parser pieces is deleted | 2, 6 | new PR |
| 8 | The same for Claude, Kimi and OpenCode, one PR each | 7 | new PRs |
| 8d | The opt-in dsh client with packet input, still outside the default order ([slice-8d.md](slice-8d.md)) | 8 | new PR |
| 8e | Gemini and Grok with packet input, through one ACP packet input both share; Grok's packet turn refused until a signed-in Grok is probed ([slice-8e.md](slice-8e.md)) | 8d | new PR |
| 8f | Grok probed for packet input. Tools can be removed and the record shows the model request, but grok attaches any file a prompt names with `@<path>` without a tool call, and the user's rule files reach the request, so its packet refusal stays. The live Grok packet review stays deferred until slice 8f's release conditions R1–R5 hold, not until a user signs in to grok ([slice-8f.md](slice-8f.md)) | 8e | new PR |
| 8g | Count untracked files in the daily prompt and keep their names and contents in the saved diff ([slice-8g.md](slice-8g.md)) | 8f | new PR |
| 9 | `WP-4b` PR 4 on what remains of the controller: the plan, chain and completion validation and the result and receipt code move into two parts, and the controller's unused `--review-lane extraction` is removed; `WP-4b` PR 4b moves the profile freeze and owner selection to `review_gate_profile.py`; PR 4c moves the wording-only proof to `review_gate_wording.py` while keeping `main()` in the controller ([WP-4b plan](../wp4b-script-modularization/plan.md#pr-4c--wording-only-proof)) | 2, 8, 8d, 8e | branch `ccoalm/review-runner-slice9` |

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
| unit | 4 | RED-first per control: empty candidate refused; an answer with a finding header (strict or not) is not replaced by a later clean pass; the total deadline stops retries and is reported as the cause; an inconclusive run from a transient failure keeps the conclusive receipt, its `conclusive_runs` and `first_recorded_at`, and a possibly hidden finding replaces it; the result's diagnostics path is relative |
| unit | 4b | RED-first per control: delta after a rebase equals the change since the named commit; for each client, an answer without its success event or without a read of the saved diff is not a pass; new untracked files appear in the saved diff; an untracked symlink and nested repository are refused |
| integration | 5 | each emitted result's `mode` and the prompt sent to its reviewer match the requested pass, checked directly, not only through `check_review_evidence_present.py` (which accepts a PR with zero challenges); the wrapper still refuses chain options; `--ho=orca` after the fixed host is refused; with `CODE_REVIEW_CLIENT_ORDER=claude` and Claude unavailable the run is inconclusive, never sent to another client |
| unit | 3, 6 | the Orca host: an Orca answer is refused by the extraction lane; stop and release finish inside the total deadline when teardown is slow; a start that times out after creating a worker leaves no worker running |
| limits | 4 | prompt size under the process argument limit with many long untracked names (Kimi, OpenCode) |
| gate | 3–5 | `check-repo-hygiene.py`, `make eval-routing`, `check-ccl-skills.sh`, `make test` |
| live | 5 | one extraction review and one challenge through the new path on a real candidate over 200 KB |
