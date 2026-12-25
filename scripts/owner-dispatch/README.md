# owner-dispatch — mechanical firing for the owner-invoke gate

## The problem this solves

The owner-invoke rule — *invoke (load) the owning stack/design skill at each product-R&D
phase transition, before producing substance; naming an owner is not invoking it* — lived
only as prose in `product-rd-workflow/SKILL.md` (the owner-dispatch firing gate) and as
salience in `agent-context/session-start.md`. It recurringly **did not fire**: the failing action is
agent-initiated and intent-dependent, so a stronger prompt cannot enforce it.

Industry practice is unanimous that a must-happen step is enforced with a **code gate that
blocks, run as a separate check** — never a stronger prompt:

- Anthropic, *Building Effective Agents*: add programmatic **gates on intermediate steps**;
  **poka-yoke** your tools; prefer deterministic control flow where steps cannot be bypassed.
- Claude Code **hooks**: `PreToolUse` deny/ask and `Stop`/`SubagentStop` block are enforced *at the
  interpreter level* — "fundamentally different from asking Claude to follow a rule in a
  system prompt".
- OpenAI Agents SDK **guardrails**: a tripwire raises an exception and halts the run, run as
  a **separate** check — "deterministic enforcement rather than relying on the primary
  model's compliance"; **Structured Outputs** / `tool_choice:"required"` make a required
  step unskippable.

This subsystem is that gate. It mirrors the repo's existing `guard-edit-isolation.sh`
PreToolUse pattern and is built on the hook decision model in
`skills/llm-inference-integration/references/agent-lifecycle-hooks.md`.

The plugin also supplies a separate default skill-loading checkpoint. On the first
precise source edit it returns one agent-facing denial so the agent can apply the
canonical routing rule, load missing implementation skills and retry. It does not
guess an owner from a file extension, request user approval, or verify a boundary
record. Its cap is per actor and context; blind retries and parallel siblings can
proceed. The configured engine's decisions take precedence. The opt-in contract
below describes this subsystem, not that bounded recovery checkpoint.

## Surfaces (defense in depth)

| Surface | When | Hard? | Bypassable? |
|---|---|---|---|
| `PreToolUse` (Edit/Write/MultiEdit/NotebookEdit + Bash) → `owner-dispatch-guard.sh` | at the first product-code edit (**fires in subagents too** — Claude Code runs PreToolUse inside dispatched workers, carrying `agent_id`) | Claude precise edits use `ask`, or `deny` under `strict`. Codex `apply_patch` uses advisory context by default and `deny` under `strict`; its native hook parser rejects `ask`. When no Python normalizer is available, the targets cannot be read and the patch is judged against the repository the host runs in: allowed unless it is opted in and enabled, advisory there (with the same activity marker as a Bash write), denied only under `strict`. A patch the normalizer rejects as malformed is always denied (it could not apply anyway). **Bash writes are record-only — silent allow, no prompt** (they only drop an activity marker for the Stop backstop). | Yes — the Bash heuristic never blocks (it over-matches read-only commands, so prompting on it is pure noise); many Bash write forms also slip it. This surface is a fast nudge on precise edits, not the gate. |
| `SubagentStart` → `subagent-start.sh` | when any subagent is spawned | injects a slim, **self-gating** ccl-skills routing pointer (impl/test/design/doc workers invoke their owning skill; read-only workers ignore it) for the new actor. Informational: SubagentStart **cannot block**. | n/a — additive context only; never overrides an owner-set the controller named in the dispatch prompt. |
| `Stop` / `SubagentStop` → `owner-dispatch-stop.sh` | at session/subagent end, **only if that actor actually changed gated code** (current tree diffed against a baseline snapshot taken at the first touch) with no boundary or with required owners not actually invoked | Claude/Codex native hooks: block **once per actor per session** — `SubagentStop` verifies `agent_transcript_path` when present; a legacy controller-transcript fallback never uses strict empty-set proof. Zero Skill calls are a miss only when the worker tool-event shape is verifiable. `agent_id` scopes activity/cap/waiver so siblings do not contaminate each other. | one-block cap + fail-open for unreadable/malformed/shape-drifted evidence + evidence-gate (read-only / rejected / reverted / pre-existing-dirty actors never block) means it never traps the user. |

## Safety posture (every default is the safe one)

- **Opt-in, and only via a committed config.** The gate activates only when
  `.owner-dispatch.json` is **tracked in git at the repo top-level** and `enabled:true`. An
  untracked file, a parent-directory config, or a config in a nested non-repo cannot gate an
  unrelated repo. No config / disabled / malformed ⇒ complete no-op. ccl-skills itself
  ships no config (its edits are shared-skill/process edits, exempt from owner-load).
- **Fail-open (in-session hooks).** owner-dispatch is a process nudge, not a data-loss denial;
  the in-session hooks never hard-block on their own failure. A missing `jq` ⇒ **silent**
  allow (can't determine opt-in, and crying wolf on every edit would be worse). A missing or
  malformed config ⇒ silent allow (treated as not-opted-in). An unwritable/unsafe state dir ⇒
  allow (and `strict` downgrades to `ask`). The cheap opt-in walk runs before any git/jq, so a
  non-opted repo pays almost nothing.
- **Engine default `ask`, strict `deny`.** Codex converts the default `ask` to advisory
  context because its native parser rejects that decision. The separate default source-edit
  checkpoint adds one bounded agent-facing denial. Engine `strict:true` applies **only to
  precise file paths** — a write-like **Bash** command is matched only heuristically (it over-matches
  read-only commands and can never be sure), so it is **record-only: silent allow, never a
  prompt and never a deny**, even under `strict`. The Stop hook catches what the Bash
  heuristic can only hint at. `strict` also downgrades to `ask` when the state dir can't be
  written (so it can never brick a repo).
- **The agent can resolve the owner boundary.** Invoke the owning skills, then `record --owners`.
  Claude `ask` requests host approval; explanatory text cannot suppress that prompt.
  Resolving the boundary clears **only this gate**, and grants no authority for merge, push,
  destructive cleanup or scope/product decisions. `record` takes out a **per-worktree TTL lease**, not a per-slice token: it stays
  valid until the TTL expires as long as work continues forward from the recorded commit
  (committing does NOT invalidate it; switching to a divergent line does). The gate cannot
  tell two deliveries apart inside one lease, so a second slice on the same line within the
  TTL is not re-prompted — record at the start of a slice, then edit freely, and re-record
  when you have genuinely moved on to different work. When
  waiving via `touch …waiver`, first classify the edit as genuinely narrow-exempt; otherwise invoke
  owners and record.
- **`strict:true` is a maintainer/config decision, not an agent prompt-reduction knob, and not a
  safety guarantee.** Flipping `strict` is committed, team-wide repo config — make it a separate
  reviewed config-only change, never something an agent toggles inside a product edit to stop being
  prompted. For precise edits, it turns Claude `ask` or Codex advisory context into an agent-facing
  `deny` that the agent self-clears. It does **not** make the gate
  safe on its own — it is fail-open, downgrades to `ask` (Codex advisory) when state is unwritable, never
  hard-denies heuristic Bash, and is not a merge-time control.
- **Stop / SubagentStop never traps the user.** It requires a real `session_id` (fail-open
  without one), inspects only the current `PWD` repo, blocks **at most once per actor per
  session**, is skipped by a `waiver`, and fails open if the cap can't be persisted (read-only
  FS). The same engine serves both events and scopes by `agent_id` (present only on
  SubagentStop): the main Stop cap is `s.$sidf.blocked`, a subagent's is `s.$sidf.a.$aidf.blocked`
  (independent — a subagent block never consumes the main nudge or vice versa); a **session-level
  waiver** (`s.$sidf.waiver`) suppresses both, a **per-subagent waiver** (`s.$sidf.a.$aidf.waiver`)
  suppresses only that subagent. It is **evidence-gated**: the main Stop blocks only when the
  session actually changed a gated path (the current tree — committed, staged, or unstaged —
  diffed against a baseline of HEAD + globs + content-hashed pre-session dirty paths captured at
  the first touch, classified under baseline∪current globs); **SubagentStop is actor-precise** —
  it blocks only when a gated path THIS subagent actually touched (its recorded Edit/Write paths)
  is among that changed set, so a sibling's change never blames it, and a Bash-only subagent
  (sentinel, no path list) is not attributable and is not blocked here. Read-only/dispatch-only,
  rejected/undone, reverted/stashed-to-baseline, and untouched-pre-existing-dirty actors produce
  no new gated change and never block. Syncing the checkout to its upstream is not the
  session's change: the baseline moves to HEAD when it is an ancestor of HEAD, every commit
  between them is on a remote-tracking ref, the first touch is newer than the repository's
  reflog retention (`gc.reflogExpire`, `gc.reflogExpireUnreachable`; 90 and 30 days by
  default; with `extensions.worktreeConfig` the shared config and every worktree's
  `config.worktree` count too),
  and this worktree's HEAD reflog, read back to at least the first touch, shows none of them
  created here since then. Attribution is by
  authorship in this worktree, so a commit the session made in another worktree and
  fast-forwarded here, or a forward reset onto published commits, is not counted. No baseline (write failed) ⇒ the **main Stop** falls
  back to a conservative dirty-only check, while **SubagentStop cannot attribute and therefore
  allows** (the missing per-actor evidence must not become a sibling-blaming session-wide block;
  the session Stop remains the check). Stop
  inspects the **working tree** of every checkout the session touched, each against its own
  baseline (main checkout and each linked worktree; each only while its own config is opted in
  and enabled; a removed worktree drops out), and the boundary must be valid for each checkout
  that changed. A worktree deleted and recreated at the same path within one session is taken
  for the original. So gated work parked only in the index/HEAD with the worktree
  deliberately restored to baseline (`git add` + `git restore --worktree`; commit + `git checkout
  <base> --`), a write the Bash heuristic never recorded (`node -e …`), a config mutation, or a
  cross-`PWD` repo is out of this nudge's reach, and nothing else gates them. Stop is a fast
  in-session nudge, not an enforcement boundary.
- **Symlink-safe state.** State lives under `<git-dir>/owner-dispatch`; writes refuse/replace
  symlinked paths and use `mktemp`+atomic-rename. (Residual TOCTOU there requires write access
  to your `.git` — at which point the attacker already owns the repo.)
- **Boundary records** are bound to repo root + expiry + **HEAD continuity**, under the
  per-worktree git dir (never committed). A hand-moved or expired record no longer counts.
  **Validity requires the recorded `.head` to be an ANCESTOR of the current HEAD, not equal to
  it.** Equality was wrong because the gate demands recording before the first gated edit while
  a delivery's own commit lands after it — so equality invalidated the boundary of every
  delivery that commits, and the only strategy that satisfied it was re-recording at session
  end, i.e. post-hoc attestation. Dropping the HEAD condition entirely was also wrong: equality
  was incidentally catching history discontinuities (branch switch, reset, amend, rebase), which
  genuinely are different work. So `.head` is **gate-critical**, not decoration — it is the
  anchor the continuity check is evaluated against, with replacement refs disabled so a
  `git replace --graft` cannot fake ancestry. An unusable recorded head fails closed.
- **The TTL is the only thing that ages a boundary out** on a continuous line of work — reuse is
  still scoped to a valid record for the same repo root, under that worktree's own git dir, on a
  descendant of the recorded commit. Within those bounds a *different* actor
  inherits an existing boundary: PreToolUse does not read the transcript at all, and Stop's
  invocation check clears that actor too whenever it invoked the same owner names — which is
  the normal case for a repo with a stable owner set. So "record before first edit" is not
  enforced per-actor; treat the boundary as a per-worktree, time-bounded record.
- **`record` is in-session self-attestation** — `record --owners "…"` is trusted, not verified
  against actual owner invocation; it unblocks editing until the TTL expires. The verification
  is the Stop hook's transcript check (see *Invocation evidence* below): every recorded
  skill-shaped owner needs a real `Skill` invocation.

## Bootstrap a repo (one-click)

`install-gates` vendors the gate **mechanics** into a product repo in one step — the engine
script and a default config. owner-dispatch contributes no CI job. It installs **both** repo-local gates
(`owner-dispatch` and `agents-file-coverage-gate`) since they share the same vendor-and-wire shape;
pass `--gates owner-dispatch` for this gate alone.

```bash
make install-gates TARGET=/path/to/product-repo          # both gates, warn-only
# or: bash scripts/install-gates.sh /path/to/product-repo [--gates owner-dispatch]
```

What it does for owner-dispatch:

- vendors `scripts/owner-dispatch/owner-dispatch.sh` into the target, so `record` and `status`
  run from a stable repo path; re-running **refreshes** it to the current
  plugin version (fixes drift) and **never** overwrites an existing `.owner-dispatch.json`;
- writes a default `.owner-dispatch.json` with **`enabled:false`** — the gate is a complete
  no-op until you deliberately turn it on. The default `product_globs` are a generic guess the
  installer cannot verify against your layout;

It installs **mechanics, not obligations** — it cannot write your real `product_globs` or
decide the `enabled` flip. Finish the rollout by hand:

1. Edit `product_globs` / `exclude_globs` to this repo's source layout, then **prove the globs
   match** — `owner-dispatch.sh status` only shows opt-in/boundary state, it does not exercise
   the gate. After you enable+commit the config, pipe an Edit of a real gated file into
   `pretool` and confirm it asks (a generic glob can silently gate nothing — see *Writing
   globs* below):

   ```bash
   printf '{"tool_name":"Edit","tool_input":{"file_path":"src/main.go"},"session_id":"probe"}' \
     | bash scripts/owner-dispatch/owner-dispatch.sh pretool
   ```
2. Flip `enabled:true` in a **separate config-only change**, with no gated product files in
   that diff.

## Usage

Or opt a **product** repo in by hand (what `install-gates` automates):

```bash
cp <plugin>/scripts/owner-dispatch/owner-dispatch.example.json <product-repo>/.owner-dispatch.json
# edit product_globs / exclude_globs / strict, then commit it
```

The owner, after invoking the owning skills and recording the design-time owner map in the design
artifact (see `product-rd-workflow`), records the boundary so editing is unblocked:

```bash
scripts/owner-dispatch/owner-dispatch.sh record --owners "product-rd-workflow,go-microservice-dev"
```

Inspect state: `scripts/owner-dispatch/owner-dispatch.sh status`.

### Writing `product_globs` / `exclude_globs`

Globs are matched with bash `case` (extglob). Two semantics to know:

- `*` **crosses `/`** (unlike shell pathname globbing), so `src/**` matches `src/a.go`
  **and** `src/a/b/c.go` at any depth, and `**/*.go` matches any `.go` file that has a
  slash at any depth.
- A **leading `**/`** means *zero or more directories*: `**/*.go` gates a repo-**root**
  `main.go` as well as `pkg/a/b.go`. (The engine special-cases this; bash `case` is not
  globstar-aware on its own.) This applies to **both** `product_globs` and `exclude_globs`
  uniformly — so `**/*_test.go` in excludes also excludes a root `foo_test.go`. Because a
  `**/`-prefixed **exclude** therefore covers the root-level file too, size excludes to
  intent (`**/generated.go` excludes `generated.go` at every depth **including the root**).

Markdown (`**/*.md`) is excluded by default, because doc edits are exempt. A repo whose code
reads Markdown as input (prompt or rule files such as `prompts/rules.md`) sets
`"gate_markdown": true`; Markdown matched by `product_globs` is then gated, and `exclude_globs`
(for example `**/README.md`) still apply. Boolean keys honour an explicit `false`
(`"gate_bash": false` turns the Bash heuristic off).

The Bash heuristic looks for literal text from each product glob in the command: the part
before the first `*` (`src` for `src/**`), or for a root-level glob the part after the last
`*` (`.go` for `**/*.go`). A glob made only of wildcards matches every write command. The
heuristic only drops an activity marker; Stop then diffs the tree, so over-matching costs
nothing.

Gotcha: to gate a **top-level** product file, use `**/*.go` (or a bare `*.go`) — a
dir-prefixed glob like `src/**` only covers files under that directory. A repo whose
production code lives at the root with a `["src/**"]`-style config silently gates
nothing. Verify a new config against a **real** product file: a gated edit must `ask`
(`owner-dispatch.sh status` + a dry `pretool`), not just trust the glob.

### No merge-time backstop

There is no `ci` subcommand and no CI job for this gate. `owner-dispatch.sh ci` exits 2 with a message
to delete the job that still calls it.

The reasons:

- Every gated change had to update the same committed file. In practice each appended a section
  at its end, so parallel merge requests conflicted on it.
- A CI check on that file proves only that the file changed, not that an owner was loaded.

The Stop hook's check of recorded owners against the transcript is the part that verifies
loading. Writes the hooks miss are not gated anywhere.

A config that still sets `ci_artifact` stays valid, and the key is ignored. A product repository
whose CI still runs a vendored `owner-dispatch.sh ci` must delete that job:

- If the job keeps `allow_failure: true`, it only warns. Rerunning `install-gates` regenerates an
  unedited fragment without it.
- If `allow_failure` was removed, delete the job block by hand before upgrading. Do not rerun
  `install-gates` there: regenerating the fragment writes `allow_failure: true` back onto the
  other gates' jobs too.

### Invocation evidence (name ≠ invoke)

`record --owners "a,b"` stores owner *names*; it cannot itself prove those owners were
actually **invoked** (loaded) this session — "naming an owner is not invoking it" was
recognition-dependent. The Stop hook now closes that mechanically: main `Stop` reads
`transcript_path`; `SubagentStop` reads the worker-only `agent_transcript_path` (falling back
only for older hosts that omit it). It parses real `Skill` tool invocations and blocks once
when a recorded skill-shaped owner was never loaded. A `Skill` call whose result is marked
`is_error` loaded nothing and does not count; a call still waiting for its result counts. When
skills were requested but every load failed, the empty set is evidence, not a reason to fail open.

- **Reliable firing point = the Stop hook** (it gets the host transcript path on stdin; a plain
  CLI cannot reliably locate the transcript). `owner-dispatch.sh verify-invocations
  --owners "a,b" --transcript PATH [--empty-is-missing]` exposes the same check for tests/host
  adapters (exit 3 = a skill-shaped owner was never invoked).
- **Worker-empty is evidence only under a verified shape**: a worker transcript with at
  least one recognized assistant tool event, no malformed Skill block, and zero Skill calls
  reports every required skill-shaped owner as missing. No transcript, malformed-only
  evidence, or a visible Skill block whose input shape drifted stays fail-open. A legacy
  SubagentStop fallback to the main transcript also keeps empty-set fail-open. Main-session behavior remains backward
  compatible. The same block-once-per-actor cap, waiver, AND actual-gated-change
  requirement as the boundary-missing block, so a no-change / reverted / read-only
  session is never blocked even with a valid boundary present.
- **Native preload is not transcript evidence.** A custom worker may receive skill content
  at startup without a `Skill` tool event. For a write worker governed by this audit, keep
  the preload but explicitly invoke each required owner once before substance; the one-time
  continuation message makes the worker normalize that evidence itself, never the user.
- **Only skill-shaped owner tokens are checked** (a single kebab token, no spaces), so a
  free-text reference like "then the touched owner" never false-flags; a kebab token that
  is a non-skill reference is a possible false match, which the block message calls out
  ("if it is a non-skill reference, proceed").
- The Skill invocation JSONL shape (`message.content[].type=="tool_use"`, `name=="Skill"`,
  `input.skill=="<plugin>:<name>"`, in `type=="assistant"` events only) is an observed Claude Code format; a format change
  with no parseable JSON events degrades to fail-open, never to a wrong
  verdict.

### Strict mode escape

Under `strict:true` a precise gated edit is hard-denied (Claude only). If an edit is a genuinely
narrow exempt change (single bug/test/doc/config), the deny message names a per-session escape — `touch
<state-dir>/s.<session>.waiver` — so strict can never brick a legitimate edit. Classify the edit as
narrow-exempt first; if it is real product/delivery work, invoke the owners and `record` instead of
waiving.

## Tests

`bash scripts/owner-dispatch/test.sh` runs the RED→GREEN behavioral suite (baseline: no
config ⇒ silent allow; with config ⇒ gate fires; with boundary ⇒ allow; strict ⇒ deny; Stop
cap; no `ci` subcommand; a legacy `ci_artifact` key still gates).
