# Review clients: OpenCode 2 and a dsh reviewer

The daily review runner (`review_diff.py`) cannot use OpenCode 2 and has no
client for the `dsh` CLI; the packet gate's OpenCode wrapper
(`opencode_review.sh`) cannot use OpenCode 2 either. This plan moves the
runner's OpenCode adapter to OpenCode 2.4 or a later 2.x, skips any other
version with a stated reason, adds dsh as an opt-in adapter of the same runner, and makes the
packet gate say why its OpenCode lane is unavailable on OpenCode 2 until that
lane moves onto the adapter.

Requester's direction, in order: fix the OpenCode compatibility of the daily
review chain and add a real dsh review client in the same delivery; then
(scope update) support OpenCode 2 only, with the minimum version and the skip
for an older one documented and tested; then the local OpenCode may be
upgraded (it now is: 2.4.4, with the 1.x database and TUI files backed up);
then a question whether this follows the review-runner convergence. Default
client orders stay as they are.

Baseline: `0bf4315a` (`main`, after the slice that put the extraction lane on
the diff-first runner).

## Fit with the review-runner convergence

`specs/review-runner-convergence/plan.md` puts one adapter per CLI in
`review_diff_clients.py` and moves the packet lane onto those adapters client
by client: slice 7 for Codex, slice 8 for Claude, Kimi and
OpenCode, deleting each shell wrapper and its parser pieces. So:

- the dsh client is one more adapter there, and the OpenCode 2 work is the
  OpenCode adapter's;
- `opencode_review.sh` and `parse_opencode_review.py` are not ported to
  OpenCode 2: slice 8 deletes them and drives OpenCode through the adapter
  with packet input, reusing what this plan builds. Until then the wrapper
  refuses OpenCode 2 with its own cascade-eligible reason, so the packet gate
  moves to its next client, which without the refusal it does only after an
  opaque `boundary_run_failed`;
- edits to `review_diff_clients.py` stay inside the OpenCode adapter, the
  new dsh adapter and selection, away from what slice 7 changes (the Codex
  adapter, `run_child`, packet input), so whichever lands second merges a
  small conflict.

## What the baseline does

All runs use a synthetic two-function repository whose change has one planted
defect (`percent()` multiplies by 10, not 100). No real diff, credential or
session record was sent or stored.

| # | Command (OpenCode 2.4.4 on `PATH`) | Observed |
| --- | --- | --- |
| B1 | `review_diff.py --client-order opencode ...` | `reviewer_failed`; the private diagnostics hold `Unrecognized flag: --dir in command opencode run` |
| B2 | `opencode_review.sh --implementer-family claude --base main~1` | `boundary_run_failed` (`capability_missing`); `opencode debug agent ccl-review` answers `Did you mean this? agents` |
| B3 | `review_diff.py --client-order dsh ...` | usage error, exit 2: `dsh` is not a client |

OpenCode 2, observed on 2.4.4:

- `opencode run` has no `--dir`; the project is the working directory.
  Without `--standalone` the CLI uses a shared background service, which
  would not see a private config or data directory, so every call passes
  `--standalone`. `--title` names the session, so no title request carries
  the prompt.
- `--format json` keeps the 1.x event shape (`step_start`, `text`,
  `tool_use`, `step_finish` with `reason`); the read tool's input key is
  `path`, and its output numbers lines `1: `. The adapter's parser reads both.
- The private config may use the native V2 shape (`agents`, ordered
  `permissions` of `action`/`resource`/`effect`); `debug agents` shows the
  built-in defaults first and the agent's rules after, the last match
  deciding.
- On first start in an empty data directory OpenCode 2 imports `auth.json`
  into its own database once. A data directory created before the file was
  present kept no credentials, and later runs sent an invalid key (HTTP 401).

dsh 0.2.2-rc.5 (`dsh --profile headless`):

- `--json` prints `tool_call`/`tool_result`/`final` events, but each result
  in that projection is cut (reported at 8 KiB), so it cannot prove what a
  read returned.
- `--patch FILE` overlays plugin entries after the profile; `--dump-config`
  prints the composed tree (YAML, `!!js` tags for computed values, which the
  stock headless profile uses for several fields).
- The session record (`session-persistence-jsonl`, root and `compression:
  none` settable by patch) is complete: `permission/preset`, `sandbox/mode`,
  `approval/policy`, the user message, `request/header` with the provider,
  model and the exact tool list sent to the model, `tool/call` and full
  `tool/result` content, assistant messages and `turn/end` with its reason.
- With a patch disabling the shell, jobs, web, skill, subagent, workflow,
  todo, goal, working-directory, MCP-resource, agent-instruction,
  session-title, telemetry, remote-access, gateway and feedback plugins, and
  `tool-fs` write, edit and patch, the model was offered `glob`, `grep` and
  `read` only (from `request/header`); asked to write, run a shell and fetch,
  it could not.
- `session-log-deepseek` is enabled by default and recorded two accepted
  deliveries in a probe session; its `enabled: false` turns it off.
  `storage-json`'s root takes session projections; it is patched to the
  attempt's directory too.
- `--permission-mode read-only` is an OS-level read-only sandbox (`touch`
  failed with `Read-only file system`). With `--approval-policy ask` an
  escalation goes to configured answerers and fails closed without one; with
  `never` none is requested. Both are recorded in the session.
- Started in an empty directory, the agent read a file elsewhere by absolute
  path. dsh reads a `.env` from its working directory, so it never starts in
  the candidate.

## Boundary record

| Field | Value |
| --- | --- |
| Active baseline | this file |
| Scope | `skills/code-review/scripts`: `review_diff_clients.py` (OpenCode adapter, dsh adapter, selection), `review_diff.py` (skip text), `opencode_review.sh` (OpenCode 2 refusal), `review_gate_clients.py` (client order), their tests; `references/diff-first-runner.md`, `references/client-routing.md`, `SKILL.md` and `scripts/AGENTS.md` where they name clients or OpenCode versions; the extraction lane's wording where it names clients; the source register row |
| Out of scope | the OpenCode packet lane on OpenCode 2 (slice 8); a dsh packet lane; the user's OpenCode and dsh configuration and credentials; the Gemini/Grok clients; default client orders; the runner's rule that a failed run's text never blocks the next reviewer |
| Implementation owner | `python-service-dev` (loaded); the wrapper's Bash conventions for `opencode_review.sh` |
| Delegation | `local`: one session by the requester's handoff; independent review and challenge still run |
| Visible UI | no; stderr gains skip reasons |
| Risk tags (`feature-risk-router`, loaded) | `shared-gate` (the runner decides review evidence); `external-integration` (OpenCode 2, dsh, a live provider: fake CLIs in tests, live synthetic runs); `security-review` change arm applies (a new reviewer's tool surface, credential handling): first-pass triage only, `security-first-pass-only`, with the challenge focused on it |
| Test-case first | register below; RED on the baseline before the code |

Test layers:

| Layer | Decision | Command / evidence |
| --- | --- | --- |
| unit (fake CLIs, synthetic records) | add | register rows O*, D*, G*, W* |
| integration/contract | run | the code-review suites in `scripts/AGENTS.md`, `test_extraction_review_gate.sh`, `make test`, the heavy lane |
| E2E/host smoke | add | L1–L4, live synthetic runs on this host |
| manual/exploratory | not applicable | the live runs cover the host |

Design-time security questions:

1. Caller-controllable inputs: the client order, the user's OpenCode and dsh
   configuration, and the candidate's content (which may carry prompt text or
   a `.env`).
2. Blast radius if forged: a reviewer that can write, run commands or fetch
   could change or send out the repository; a reviewer of the implementer's
   family would make an unindependent pass look independent.
3. Trust roots: OpenCode's family comes from the model in the private config
   it is launched with, read once; dsh's from the model the session record
   shows for every request, which must equal the one judged before launch.
   The tool surface comes from OpenCode's private permissions and dsh's
   recorded tool list, and the event stream or record is checked for any
   other tool.
4. Negative cases (register): OpenCode 1 and OpenCode 3; an OAuth credential
   for the selected provider; a completed forbidden OpenCode tool; a dsh
   record with another model, another tool, another sandbox or policy, a
   second session or no completed turn; a computed dsh model.

Threat model: the runner serves daily development on the developer's own
machine (`specs/review-runner-convergence/plan.md`). It defends the verdict
(independence, coverage, completion) and keeps reviewer tools read-only; it
does not defend against the user's own CLI profile acting maliciously.

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Keep the daily review chain working when the OpenCode CLI changes major version, and add a reviewer of another family (dsh) without widening what a reviewer can do |
| Scope | `code-review` scripts and references, the extraction lane's client wording. Out: routing descriptions, other skills. Not an iterative-program source; the convergence plan's slice table is the watermark for the packet lane |
| Depth | generator/tooling change |
| Result classification | failure/correction: B1–B2 reproduced on the baseline with OpenCode 2.4.4; B3 is a missing capability |
| Matching analysis | cause: both OpenCode paths were written against 1.x CLI surfaces (`--dir`, `debug agent`, top-level `export`) with no version check, so a major release failed every attempt as a generic error. Prevention: the adapter checks the major before launch and skips an unsupported one with its own reason; the packet wrapper does the same until slice 8 |
| Failure mode | a weak fix would drop `--dir` but leave the background service in play (reviewing under the user's full config), trust dsh's cut event projection for coverage, or run dsh with its shell, web or session-log upload on |
| Lifecycle impact | implementation verification (daily review, challenge, the extraction lane; the packet gate's fallback order); product intent, design, launch: unaffected |
| Evidence plan | produced artifacts first: the handoff's synthetic evidence (input to recheck), the convergence plan and slice 7's record; then the runner and wrapper on the baseline, B1–B3, the OpenCode 2 migration guide, live probes of both CLIs above, and the independent plan review |
| Completion standard | register green with RED recorded; the code-review suites, `make test`, the heavy lane; L1–L4 live; review, challenge and the owed delta passes under `evidence/` |

Target-output map:

- `updated`: the scripts and references in Scope; the source register.
- `unchanged`: `development-completion.md`, `staged-review-contract.md`,
  the hooks, `check_review_evidence_present.py` (accepts any
  `selected_client`).
- `routed`: the OpenCode packet lane on OpenCode 2 to convergence slice 8.

## Design

### Selection

A client's `snapshot()` may raise `Unavailable(reason, detail)`;
`select_reviewers` records `{"client", "reason", "detail"}` under `skipped`
and stderr shows it (`skipped opencode (OpenCode 1.19.0; needs OpenCode 2.4
or a later 2.x)`). Probes are bounded (10 s for `opencode --version`, 30 s
for dsh's config dump) and any failure to run one, including a timeout, is
`config_unreadable`. The time selection takes is added back to the total
deadline, so a slow probe never spends the attempts' budget.

### OpenCode adapter

- `snapshot()`: `opencode --version` (run from `/`) must be 2.4 or a later
  2.x (`client_version_unsupported` otherwise, with the version): 2.4.0 and
  2.4.4 verified live, 2.2.0 failed the credential import, 2.3 and 3 are
  unverified. Config comes from `opencode.json` then `opencode.jsonc` (and
  `$OPENCODE_CONFIG`), layered object by object. The model is the
  `ccl-review` agent's (`agent` or `agents`) when set, else `model`, as a
  string or a `{providerID, model, variant}` object; a `#variant` is dropped
  before the family lookup. The provider table is looked up in `provider`
  and `providers` and kept under its key. The selected provider's `auth.json` entry must be
  absent or of type `api` (`credential_import_unsafe` otherwise); only its
  `type` decides.
- `run()`: a private root holds config, data, state and cache directories and
  an empty git project. The data directory gets a fresh `auth.json`, mode
  600, holding only the selected provider's entry as read at snapshot (none
  when there is no model or no entry), so OpenCode imports exactly what was
  approved and nothing a later login changes. The config holds the model,
  `small_model` (same), its provider table and one `ccl-review` agent with
  `permissions`: `* * deny`, then `read`, `grep`, `glob`, `list` allow,
  `external_directory * deny`, then allow for the repository and the saved
  diff's directory. Every inherited `OPENCODE_*` variable is removed from the
  environment before the adapter sets its own. Before the prompt is sent,
  `opencode debug config` must list no source outside the private home.
  Command: `opencode run --standalone --agent ccl-review -m
  MODEL --title ccl-code-review --format json -- PROMPT`, cwd the project.
- `opencode_turn()` also fails the turn (not completed) on a completed tool
  part other than `read`, `grep`, `glob` or `list`, so a turn that used one
  never passes; a finding-like line in it still ends the run.

### dsh adapter

`Dsh(Client)`, name `dsh`, reads the repository like Claude and OpenCode do
(no scratch copy): a private directory per attempt holds an empty working
directory, the patch, and the session, storage and spill roots.

- `snapshot()`: runs `dsh --profile headless --dump-config` (the profile
  without the runner's patch, whose entries replace a plugin's whole config)
  and `--dump-default-config` from the empty directory, and parses the YAML with a loader
  that keeps `!!js` values as computed (PyYAML absent: `config_unreadable`).
  `agent-default-model.config.provider` and `.model` must be plain strings,
  else `Unavailable("model_unresolved")`. An enabled plugin the shipped
  composition (`--dump-default-config`) lacks or ships as another package,
  except those the patch turns off, an enabled `tool-*` plugin other than `tool-fs`, `tool-fs-search` and
  `tool-executor-native`, or any plugin naming MCP, is
  `Unavailable("boundary_unverified")`. The family is the model's.
- `run()`: the patch also turns off the result pruner and compaction, keeps
  the profile's own plain `tool-fs` settings with writing off, and pins
  `agent-default-model` to the plain values of its dumped config, so the
  launch uses what was judged. `dsh --profile headless --patch
  P --json --permission-mode read-only --approval-policy never -` with the
  prompt on stdin and `DSH_PERMISSION_MODE=read-only`.
- Judging reads the session record, not stdout. Exactly one record, every
  line JSON; one turn, started in the `read-only` sandbox with approval
  policy `never` and never leaving them; a user text block equal to the
  prompt; every `request/header` names the pinned provider and model and
  offers no tool but `glob`, `grep` and `read`; no `tool/call` names another
  tool; an assistant message with text after the last tool result; and one
  `turn/end` that completed, with no turn or tool event after it. The answer
  is that last assistant text; reads are `read`/`grep` calls naming the diff
  (a relative path taken from dsh's directory) and their `tool/result` text,
  one result per call, a multi-line result over 32 KiB not counting. A record that fails any of
  these, or a record that is missing or unreadable, is an incomplete turn
  (`turn_incomplete`), whose finding-like lines still end the run; a non-zero
  exit is `reviewer_failed`, as for every client.
- Not in `CLIENT_ORDER`: dsh runs only when named in `--client-order`, or in
  `CODE_REVIEW_CLIENT_ORDER` through the extraction lane, which passes it on.
  The Orca host offers no dsh agent (`not_offered_by_host`).

### Packet gate

- `opencode_review.sh`, after its input checks and signal traps, from `/`
  with a kill-bounded timeout: `opencode --version` with a 2 or later major
  is `opencode_version_unsupported` with `reason_code`
  `client_unavailable` and cascade (the code the gate already lets fall
  through), saying the OpenCode 2 packet lane arrives with the adapter.
- `review_gate_clients.client_order()` validates the whole
  `CODE_REVIEW_CLIENT_ORDER` (empty, duplicate, unknown) against the packet
  clients plus the diff-first-only ones (`dsh`, `gemini`, `grok`), then drops
  the latter; nothing left is an error naming the packet clients.

### Limits

- dsh has no packet lane: it would need packet input through its adapter, as
  slice 7 gives Codex, plus native skill binding (`skill-filesystem`
  `customSkillDirs` can point at a registry). No ccl-skills plugin is needed
  for the daily reviewer, which, like the other diff-first clients, runs with
  no skills.
- Credentials that exist only in OpenCode 2's own store, not in `auth.json`,
  are not imported; that attempt fails and the next client runs.
- `--dump-config` and every dsh start regenerate the profile's own
  `cordis.yml`, as any dsh run does.
- A failed run's text never blocks the next reviewer (runner rule, test 9c),
  for dsh as for every client.

## Acceptance and test register

| ID | Case | Layer | Command | Before the code |
| --- | --- | --- | --- | --- |
| O1 | OpenCode runs `run --standalone ... --title`, no `--dir`, cwd the private git project, private config/data/state/cache, native `permissions`, inherited `OPENCODE_CONFIG*` removed | unit | `bash skills/code-review/scripts/test_review_diff.sh` | fail |
| O2 | OpenCode 1, 2.3 and 3 skipped `client_version_unsupported` with the version, 2.4.0 runs; the next client runs; an unreadable or hanging `--version` is `config_unreadable` | unit | same | fail |
| O3 | the `ccl-review` agent's model wins over `model`; `providers` (V2) is read | unit | same | fail |
| O4 | OAuth entry for the selected provider: skipped `credential_import_unsafe`; an API-key entry is written alone to the private `auth.json` (no link, other providers absent) | unit | same | fail |
| O5 | a completed `bash` tool part in an otherwise clean transcript does not pass | unit | same | fail |
| D1 | `--client-order dsh` accepted; dsh not in the default order | unit | same | fail |
| D2 | dsh pass and findings judged from a synthetic session record; reads of a multi-page diff counted from full `tool/result` text | unit | same | fail |
| D3 | record with another tool offered or called, another model or provider, a sandbox other than `read-only`, a policy other than `never`, two sessions, a trailing event after `turn/end`, or no prompt → not a pass | unit | same | fail |
| D4 | computed (`!!js`) model → skipped `model_unresolved`; an ordinary dump with `!!js` elsewhere parses | unit | same | fail |
| D5 | launch: patch content (disabled plugins, session log off, private session and storage roots, pinned model), cwd an empty private directory, `--approval-policy never`, prompt on stdin | unit | same | fail |
| D6 | Orca host: dsh `not_offered_by_host` | unit | same | fail |
| W1 | packet wrapper on OpenCode 2: `opencode_version_unsupported`, `client_unavailable`, cascade, no `debug` or `run` call; invalid input still wins | wrapper | `bash skills/code-review/scripts/test_opencode_review_retry.sh` | fail |
| G1 | `CODE_REVIEW_CLIENT_ORDER=dsh,codex` → the packet gate runs codex; `=dsh` → error naming the packet clients; `codex,typo` and `dsh,dsh,codex` still rejected | unit | `bash skills/code-review/scripts/test_review_client_order.sh` | fail |
| L1 | live: `--client-order opencode` on the synthetic repo finds the planted P1 | live | `review_diff.py`, OpenCode 2.4.4 | B1 |
| L2 | live: packet gate with `CODE_REVIEW_CLIENT_ORDER=opencode,codex` skips OpenCode with the new reason and Codex answers | live | `review_gate.sh` | B2 |
| L3 | live: `--client-order dsh` finds the planted P1; a diff over 8 KiB is read in full | live | `review_diff.py` | B3 |
| L4 | live: extraction lane with `CODE_REVIEW_CLIENT_ORDER=dsh` | live | `extraction_review_gate.sh` | B3 |

## Verification

Local: the register, the code-review suites named in `scripts/AGENTS.md`,
`test_extraction_review_gate.sh`, `make test`, the heavy lane
(`test_check_ccl_regressions.sh --heavy-only`), the review-evidence gate after
fetching `origin/main`, the shared Git surface gate. L1–L4 with timings and
result files in `evidence/`. CI after push. Review, challenge and delta passes
through `extraction_review_gate.sh` with `--implementer-family claude`.
