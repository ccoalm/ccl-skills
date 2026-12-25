# Review Agents

How the user sets who reviews in the [diff-first runner](diff-first-runner.md):
optional JSON at `$XDG_CONFIG_HOME/ccl-skills/code-review.json` (default
`~/.config`). A flag wins over `$CODE_REVIEW_HOST`, which wins over this file.

```json
{
  "host": "orca",
  "order": ["codex", "grok", "my-agent"],
  "agents": {
    "codex": {"model": "<model-id>", "effort": "high"},
    "dsh": {"ask_first": true},
    "my-agent": {"orca_agent": "<orca-agent-id>", "model": "<model-id>"}
  }
}
```

- A name that is not a built-in client defines an agent of your own and needs
  `orca_agent`, an Orca agent no built-in client runs. It runs on the Orca host
  only; elsewhere it is skipped as `not_offered_by_host`, since the runner has
  no read-only adapter for it.
- `model` and `effort` apply on the Orca host, like `--model`.
- `family`, for an agent of your own only, names its family when neither its
  model id nor the model Orca reports for it does. Either of those always wins. The
  attempt records `family_source`: `reported`, `model` or `declared`.
- dsh on Orca never counts as a family by its name alone, since its profile can
  pin any provider: give it a `model` here or let Orca report one. That
  model's family decides, as for any client.
- `ask_first: true` skips the agent as `needs_consent` unless the call passes
  `--allow NAME`; on an agent of your own it covers every name of the same
  `orca_agent`. Pass it only after the user agreed to that agent for this
  review; never decide it yourself.
- A file that cannot be used as written, a link to nothing included, ends the
  run with exit 2, and so does a linked config directory whose target is gone.

## Availability

When Orca reports that a worker stopped on, or could not start for, a spent
quota or balance, a missing model, a login or a rate limit, later runs skip
that agent with that model and effort as `cooling_down`: for 5 minutes after
the first such failure, then 10, 15, 30 and 60 for each further one in a row.
A failure during the wait restarts it without lengthening it. An answer, or a
day without a failure, starts over at 5 minutes. A changed setting is tried at
once, since it names another entry. Another name of the same Orca agent with
the same model and effort is skipped in the same run once one has failed,
even when the store cannot be written or `--ignore-cooldown` is passed.
Nothing is probed in the background. A word inside a file path the error
quotes (`docs/unauthorized.md`, `/srv/x/unauthorized`) never counts, while a domain or
model id inside the error (`api.openai.com`) is part of it, and a full disk
(`Disk quota exceeded`) is no provider's quota; nor does the text of a prompt
a worker waits on: only Orca's reason code for it does. A quoted path with
spaces, a file name holding a `:` or a path inside a quota phrase can still be
misread; `--ignore-cooldown` undoes that. Timeouts, crashes and other errors
are not remembered, and the local clients record nothing: their error output
can quote the candidate. After a top-up or a new login pass
`--ignore-cooldown`. The entries live in
`$XDG_STATE_HOME/ccl-skills/review-availability.sqlite3`; a store that cannot
be used, or is a link, costs a warning, not the review.
