# Review agents: user config, availability and worker errors

The code-review skill should only submit a review and read its result. The
runner (`review_diff.py`) owns everything in between: which agent reviews,
which agents are unavailable right now, and moving on when one fails. A
developer should be able to set the order, the models and agents of their own
without keeping a private copy of the skill.

Baseline: `a5692310` (`main`).

## Current state

- `--implementer-family` is required, and `reviewer_identity.py` excludes a
  reviewer of that family. This stays the only family rule.
- `run_attempts()` moves on to the next reviewer when one fails.
- The order is a per-call flag. The model is a per-call flag, Orca only. There
  is no user configuration, so a developer who wants other defaults repeats
  the flags or forks the skill.
- Nothing is remembered between runs: an agent out of quota is started, and
  fails, in every run.
- `review_diff_orca.AGENTS` is a fixed table of five agents. dsh has a local
  adapter but is `not_offered_by_host` under Orca.
- A worker whose turn ends in an error does not settle. Observed on a dsh
  worker with no balance: `worker-show` kept answering `state: ready`, while
  the coordinator's mailbox held an `escalation` with the dispatch id and
  `error: Insufficient Balance`. `Worker.run()` polls only `worker-show`, so
  it waits for its whole deadline (900 s by default) before moving on.

## Scope

In: claude, codex, grok, gemini (Antigravity) and dsh on the Orca host, and
agents the user defines. Out: a Cursor adapter; any change to the Kimi and
OpenCode adapters; the packet controller (`review_gate.sh`), its order and its
evidence rules. The extraction lane keeps `--host local`; without
`CODE_REVIEW_CLIENT_ORDER` it follows the configured order.

## Design

### 1. User config

`$XDG_CONFIG_HOME/ccl-skills/code-review.json` (default `~/.config`), the
directory the handoff style file already uses. Optional; without it every
default stays as it is.

```json
{
  "host": "orca",
  "order": ["claude", "codex", "grok", "gemini"],
  "agents": {
    "claude": {"model": "example-model", "effort": "medium"},
    "dsh": {"ask_first": true},
    "my-agent": {"orca_agent": "example", "model": "example-model", "family": "qwen"}
  }
}
```

- Precedence: command-line flag, then environment (`CODE_REVIEW_HOST`), then
  this file, then the built-in default.
- A key under `agents` that is not a built-in client defines an agent and must
  carry `orca_agent`. Such an agent runs only on the Orca host; on the local
  host it is skipped as `not_offered_by_host`, because the runner cannot
  enforce a read-only boundary on a CLI it has no adapter for.
- `model` and `effort` apply on the Orca host, as `--model` does today.
- `family` is for the user's own agents only and counts when neither Orca nor
  the requested model names one, so a declaration cannot hide a same-family
  reviewer that identifies itself. The result records
  `family_source: reported | model | declared`. dsh has no family of its own:
  its profile can pin any provider, so its model decides, and with no model
  requested or reported the attempt is void (corrections in
  [dsh-family-fix.md](dsh-family-fix.md) and
  [review-findings-fix.md](review-findings-fix.md); `client` was recorded as a
  source, and dsh counted as DeepSeek before start, until then).
  The local host keeps reading the model from dsh's own config.
- An agent of the user's own may not name the Orca agent of a built-in client.
  Such an alias walked around that client's consent, family, `@` and hook
  trust rules; refusing it replaces a check in each of them.
- A repeated key is refused: JSON would drop all but the last, and with it an
  `ask_first`.
- An unreadable file, an unknown key or a wrong type ends the run with exit 2
  and names the key. A setting is never silently dropped.
- The file holds no credential and no command line to execute.

### 2. Consent

An agent with `ask_first: true` is skipped as `needs_consent` unless the call
passes `--allow NAME`, also when the order names it. Consent is for the Orca
agent, so one marked name covers every other name of it. The skill text says
the flag may be passed only after the user agreed to that agent for this
review. The runner cannot tell who decided; it makes the default refusal
mechanical.

### 3. Availability

A small SQLite file, `$XDG_STATE_HOME/ccl-skills/review-availability.sqlite3`
(default `~/.local/state`, mode 0600), one row per (host, agent, model):
reason, failed_at, wait. The agent is the Orca agent started and the model includes
the effort, so a changed setting is tried at once.

- Reasons: quota or balance, model not offered, login, rate limit. Each skips
  the agent for 5 minutes, then 10, 15, 30 and 60 for each further failure in
  a row; 60 is the most. A short outage or a wrong guess from a provider's
  wording so costs minutes, and a lasting one at most one failed start an hour.
- A failure within the wait (a review run beside it, `--ignore-cooldown`) is
  the same outage: the wait restarts and does not grow. The time is read and
  the new wait chosen while the store is held for writing, so parallel
  failures are in order. A row ahead of the clock starts over.
- An answer starts over, also one after the wait is over. So does a day
  without a failure.
- Selection skips such an agent as `cooling_down`, and the skip line says why
  and until when. An answer deletes the row unless the failure is newer than
  that review's start. There is no background probe: the next review after the
  wait is the probe.
- Only the fields of Orca's answer that name the error are read (`lastError`,
  the error message, the blocking prompt, an escalation's `error`), never a
  warning, a path or a local client's stderr, which can quote the candidate. A
  timeout, a crash or an unparseable answer can be caused by the candidate, so
  it never blocks the next run.
- The model in the key is the one requested, or none, because that is all
  selection knows before a start.
- Accepted: a failure whose cleanup ends after another review succeeded is
  still recorded, for at most one wait.
- An unclassified error is not recorded. The stored reason is one of the four
  words, never the provider's text.
- `--ignore-cooldown` runs the order as written, for use after a top-up or a
  new login.
- The store is a hint. If it cannot be read or written, the run warns and
  continues as it does today.

### 4. Worker errors on the Orca host

While polling, `Worker.run()` also reads the coordinator's mailbox of the Run
with `inbox`, which does not mark mail as read, and looks for an `escalation`
whose payload names its own dispatch. When one carries `error`, the attempt
ends at once, the worker is stopped as for any other failure, and the error
text is classified for section 3. Stopping a worker Orca already counts as
failed closes nothing (`alreadySettled`), so such a worker is released as
well; otherwise its tab stays open.

One mailbox read is bounded to 5 s or a quarter of the time left, whichever is
less, so a slow read cannot cost a finished answer. It reads the newest 200
messages; more than that in the six seconds between two reads would hide the
error, and the wait would run to its deadline, as before this change. No error
text reaches the shareable result.

### 5. Skill text

`SKILL.md`, `references/review-agents.md` and
`references/diff-first-runner.md`: the caller passes its own model family, the
intent and the base, then reads the result. The text about choosing, skipping
and replacing a reviewer moves to the runner reference.

## Alternatives not taken

- An MCP server. Each session starts its own, so the cache needs a shared file
  anyway, every host needs its own registration, and it sees no worker error
  the runner does not see.
- A background availability probe: it spends quota to learn what the next
  review learns for free.
- A custom command for the local host: it would run with no read-only boundary
  and no proof that it read the diff.

## Security

Caller-controlled inputs: flags, the config file, Orca's answers. A config
that declares a false family can only mislabel an agent that names no model;
the result shows `declared`. A forged escalation would need write access to the
Run's mailbox and can only end an attempt, never pass one. Negative cases:
a declared family contradicted by the receipt; an escalation for another
dispatch; `ask_first` named in the order without `--allow`.

## Tests (RED first)

| Layer | Decision | Case |
| --- | --- | --- |
| unit | add | config: absent, precedence, unknown key, wrong type, custom agent without `orca_agent` |
| unit | add | availability: record, skip, growing wait, expiry, clear on an answer, unwritable store, concurrent writers |
| integration (fake orca) | add | escalation for this dispatch ends the attempt and the next reviewer runs; for another dispatch it is ignored |
| integration (fake orca) | add | dsh and a custom agent start with the configured values; declared against reported family; `needs_consent` with and without `--allow` |
| regression | run | `make test` |
| live | run | one Orca review through Codex and one real unavailable agent |

## Rollout

Without a config file nothing changes except section 4 and the cooldown. The
developer's private copy of the skill is retired only after a release carries
this change and the installed version has run one live review.
