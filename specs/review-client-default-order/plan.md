# Review clients: default order claude, codex, gemini, grok, kimi, opencode

The requester wants the code-review clients tried in this default order:
claude, codex, gemini, grok, kimi, opencode. dsh stays opt-in and outside the
default order.

Baseline: `580245a8` (`main`, after convergence slice 8b).

## Current state

- The diff-first runner reads its default from
  `review_diff_clients.CLIENT_ORDER = ("codex", "claude", "opencode", "kimi", "gemini", "grok")`.
  `review_diff.py --client-order` defaults to that tuple, and
  `references/diff-first-runner.md` repeats it.
- The packet controller keeps its own default.
  `review_gate_clients.client_order()` returns `SUPPORTED_CLIENTS`
  (`claude, codex, kimi, opencode`) when `CODE_REVIEW_CLIENT_ORDER` is unset,
  and `references/client-routing.md` repeats it. This order already equals the
  new order once it is narrowed to the four clients the packet controller runs.
  The packet controller cannot run gemini or grok yet (convergence slice 8e).
- So the two runners keep two copies of one default, and nothing checks that
  they agree.
- The packet order suites (`test_review_client_order.sh`, `test_review_gate.sh`)
  do not unset `CODE_REVIEW_CLIENT_ORDER`. On a machine that exports it, cases
  that rely on the default order test the exported order instead. On unchanged
  `main` both pass with the variable unset and with the requester's value,
  which narrows to the packet default. With `opencode,kimi` they fail 4 and 131
  cases. Per-suite results: `evidence/validation.md`.

## Change

1. Change `review_diff_clients.CLIENT_ORDER` to
   `("claude", "codex", "gemini", "grok", "kimi", "opencode")`.
2. Make that tuple the only copy of the default. When the variable is unset,
   `review_gate_clients.client_order()` returns
   `[c for c in load_review_clients().CLIENT_ORDER if c in SUPPORTED_CLIENTS]`.
   `main()` already loads the adapters module before it calls `client_order()`
   (`review_gate.py`, `load_review_clients()` just ahead of `order = client_order()`).
   This adds no new module, load or abstraction. A missing adapters file still
   fails at that existing load. `SUPPORTED_CLIENTS` keeps its job as the
   membership set and the error-message list.
3. Docs: update `diff-first-runner.md`. In `client-routing.md` and `SKILL.md`,
   keep the packet order `claude,codex,kimi,opencode` and say in
   `client-routing.md` that it is the shared default narrowed to the clients the
   packet controller runs. A repository grep found no other hard-coded copy of
   either default: `AGENTS.md`, the extraction wrapper and its references only
   name `CODE_REVIEW_CLIENT_ORDER` and "the runner's default order".
4. Test isolation: the packet order suites unset `CODE_REVIEW_CLIENT_ORDER` at
   the top, as they already do for `ANTHROPIC_MODEL`. Cases that need an order
   still set it per call.
5. Fix the runner cases that relied on the old default in `test_review_diff.sh`.
   Where a case tests something other than the order (7, 8i, 9e, 9e2,
   9f1b, 9f2), pin `--client-order` on it and keep what it asserts.
   Where the order is part of what it checks (9d, the `deepseek` case of 9f,
   9f1, `kimifirstparty` in 9f3), update the expected order.

Out of scope: `source-register.md` history rows; the Orca host's same-family
check (see the consequences below; `review_diff_orca.py` holds no order of its
own); the extraction wrapper (it forwards the variable or leaves the runner's
default).

Merging with slice 8c: that slice also edits `review_diff_clients.py` and
`review_gate_clients.py`. This change touches one line in the first and the
unset branch of `client_order()` in the second. Whichever lands second rebases.

## Consequences of the new order

Gemini and Grok were already in the diff-first default, after Kimi and
OpenCode. The requester's order moves them ahead of Kimi and OpenCode, with
these effects:

- When Claude and Codex are skipped or fail, the diff now goes to Gemini or Grok
  before Kimi or OpenCode. Both are ACP clients that review a scratch copy of
  the checkout. A developer who wants a narrower provider list sets
  `CODE_REVIEW_CLIENT_ORDER` (extraction lane) or `--client-order`, as before.
- Each attempt gets up to `--timeout` (default 900 s) within `--total-timeout`
  (default 2400 s). If Codex and Gemini both hang for their full timeout, Grok
  has about 600 s left, and Kimi or OpenCode may never start. Any order has this
  trade-off for the clients at its end. The requester chose this one.
- Gemini's family is judged from the model its session reports, so a
  Gemini-authored change reaches the Gemini client before Kimi and OpenCode. On
  the local host, the runner refuses a same-family session when it starts. The
  Orca host, unless `--model` names the model, hands the worker its task
  (`worker-start --spec-file -`) and reads the model from the receipt only
  afterwards. Under the old order this happened only after OpenCode failed.
  Moving that check earlier is an Orca-host change and is out of scope here.
- The `known:` list in `review_diff.py`'s unknown-client error prints the new
  order.

The packet controller's order does not change.

## Tests (RED first)

| Layer | Decision | Command / case |
| --- | --- | --- |
| unit | add | `test_review_client_compat.py` `ClientOrderDefaultTest`: with the variable unset, `CLIENT_ORDER` equals the new tuple and holds no `dsh`; `client_order()` equals it narrowed to `SUPPORTED_CLIENTS`; patching `CLIENT_ORDER` changes the packet default; the variable still overrides it. RED on `main`: the tuple differs, and the packet default ignores a patched `CLIENT_ORDER`. |
| integration | add/run | `test_review_diff.sh` new case 9d0: a `glm` implementer (no client of that family) with every installed fake failing tries `claude,codex,kimi,opencode` and reports gemini and grok not installed; RED on `main` (`codex,claude,opencode,kimi`). Case 9d's expectation becomes `codex,kimi,opencode`. Cases that test something other than the order keep their assertions and pin `--client-order` where the new default would change which client answers. |
| integration | add/run | `test_review_client_order.sh` and `test_review_gate.sh` unset the variable at the top. Proof: on `main`, under `CODE_REVIEW_CLIENT_ORDER=opencode,kimi` they fail 4 and 131 cases; after the change both pass. |
| e2e/host | run | `test_extraction_review_gate.sh`, `test_review_diff_acp.py`; `make test` lanes. |
| manual | run | `review_diff.py --help` shows the new default. No rendered surface. |

Gemini and Grok run over ACP and have no fake in the shell runner suite.
`test_review_diff_acp.py` runs the default order with its ACP fakes: Gemini
then Grok are tried, and Claude, Codex, Kimi and OpenCode are skipped in their
default places.

## Gates

- Implementation owner: `python-service-dev` (loaded). `terminal-cli-dev`
  (loaded): the only user-visible change is the `--client-order` default and the
  text that prints it (help and the unknown-client error). This takes the
  low-risk copy/default record: plain text, with no cells, colour, TTY or
  prompt. Unchanged: how explicit orders are parsed and validated, and the exit
  codes.
- `client_entry`: target `review_diff.py --help`; run/capture
  `python3 skills/code-review/scripts/review_diff.py --help`.
- `multi-agent-delegation`: not plausible (one small slice).
- Visible UI: no.
- `feature-risk-router` (loaded): tag `shared-gate`. The code-review runners
  decide which reviewer gives the verdict later work relies on. Artifact class:
  `runtime/code`. The pass/fail, family-exclusion, egress-scan and completion
  rules do not change. Required: the tests above, plus the independent review
  and challenge before the branch is pushed. Security four questions: no
  security-sensitive input. The order comes from the developer's own
  environment or flag, as before.
- Test-case-first: yes (table above).
- Review: the plan review (Codex) is in `evidence/plan-review.json`, with its
  dispositions in `evidence/validation.md`. The implementation gets a review,
  a challenge on the fixed candidate and one delta pass through
  `extraction_review_gate.sh`, recorded in `evidence/`.
