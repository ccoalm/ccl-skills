# Review clients: validation record

Every live smoke run below (L1–L4 and their reruns) reviewed a synthetic
change. The plan, implementation, challenge and delta passes reviewed this
repository's own change, which is public; no credential or session record was
sent or stored in any of them.

## Plan review

`plan-review.json`: `extraction_review_gate.sh --mode review --base
origin/main --implementer-family claude` on the first plan (`109e0691`),
reviewer `codex` (family `codex`), status `findings`, 26 findings (13 P1, 13
P2), 444 s.

During the review the requester asked whether the plan follows the
review-runner convergence. It did not for the packet lane: convergence slice 8
deletes `opencode_review.sh` and `parse_opencode_review.py` and drives OpenCode
through its adapter with packet input. The plan was re-scoped (section "Fit
with the review-runner convergence"): the OpenCode 2 packet lane is routed to
slice 8, and the wrapper refuses OpenCode 2 with its own cascade-eligible
reason until then.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P1 bind dsh's family to the model that runs | accepted: the run patch pins the judged provider and model, and every `request/header` in the session record must name them (D3) |
| 2 | P1 dsh plugin boundary before start | accepted in part: the tool surface is proven from the record's offered-tool list and calls (D3), not from plugin ids; a user's own profile plugin acting outside tools is outside the runner's threat model (plan, Threat model) |
| 3 | P1 dsh prompt under runner control | accepted: a user message in the record must contain the prompt (D3) |
| 4 | P1 effective dsh sandbox, escalation | accepted: `--approval-policy never`; the record's last `sandbox/mode` must be `read-only` and policy `never` (D3) |
| 5 | P1 scrub OpenCode config overrides (packet) | routed to slice 8 with the packet lane; the adapter already removes them, kept under O1 |
| 6 | P1 audit OpenCode tool events | accepted for the adapter (O5); the packet half routed to slice 8 |
| 7 | P1 effective permission per selected skill | routed to slice 8 (packet lane) |
| 8 | P1 skill name binding to resolved package | routed to slice 8 (packet lane) |
| 9 | P1 agent-model binding in `debug agents` | routed to slice 8 (packet lane) |
| 10 | P1 credential bytes OpenCode imports | accepted: the adapter writes the approved entry alone to a private `auth.json` instead of linking (O4) |
| 11 | P1 no configured OpenCode model | resolved by the existing rule: with no model the family is unknown and the adapter is skipped before launch; the packet half routed to slice 8 |
| 12 | P1 preserve a dsh finding when the turn fails | rejected for a failed exit: the runner's rule for every client is that a failed run's text never blocks the next reviewer (`test_review_diff.sh` case 9c, `carried`); a record that fails verification is `turn_incomplete`, whose finding-like lines do end the run (D3) |
| 13 | P1 dsh session-log upload | accepted: `session-log-deepseek` `enabled: false` (D5); confirmed live, a probe session recorded two accepted deliveries before the patch |
| 14 | P2 dsh profile preparation and storage | accepted for storage (`storage-json` root private, D5); profile `cordis.yml` regeneration is what every dsh start does (plan, Limits) |
| 15 | P2 candidate `.env` | accepted: dsh starts in an empty private directory and reads the repository by path (D5; live probe in the plan) |
| 16 | P2 `!!js` parsing | accepted: computed values are kept as such; D4 has the ordinary-dump fixture |
| 17 | P2 dsh 8 KiB projection | accepted: reads are judged from the session record's full `tool/result` text (D2, L3) |
| 18 | P2 terminal dsh result bound to session | accepted: one session, `turn/end` completed last (D3) |
| 19 | P2 preflights and the deadline | accepted in part: probes are bounded (10 s, 30 s) and every failure is `config_unreadable`; like attempt setup they are outside `--total-timeout`, which the reference states |
| 20 | P2 invalid-input precedence in the wrapper | accepted (W1) |
| 21 | P2 enforce the version range | accepted: only major 2 runs; 3 and later are refused until verified (O2) |
| 22 | P2 structured provider errors masked by export | routed to slice 8 (packet lane) |
| 23 | P2 cascade-eligible reason code | accepted: `client_unavailable` (W1) |
| 24 | P2 `CODE_REVIEW_CLIENT_ORDER` for direct runs | accepted as a plan wording error: the runner reads only `--client-order`; the extraction lane passes the variable on |
| 25 | P2 strict packet-order validation | accepted (G1) |
| 26 | P2 diff-first authentication diagnosis | accepted as a plan wording error: the adapter records `reviewer_failed` or `turn_incomplete` with diagnostics and the next client runs (plan, Limits) |

## RED on the baseline

Test cases were written first and run against the unchanged adapter and
wrappers (`9d3b0ab9`):

| Command | Result |
| --- | --- |
| `bash skills/code-review/scripts/test_review_diff.sh` | 53 failures, all in the new rows: OpenCode 2 command and private layout (O1), version skips (O2), agent model and `providers` (O3), credential snapshot and OAuth skip (O4), forbidden tool (O5), every dsh case (D1–D5), plus `gitcount-suite-init` (26 git inits against a bound of 22, from the extra OpenCode runs that the version skips remove) |
| `bash skills/code-review/scripts/test_review_client_order.sh` | 2 failures: `diff-first-only clients are passed over`, `an order of diff-first-only clients names the packet clients`; `codex,typo,dsh` and `dsh,dsh,codex` were already rejected |
| `bash skills/code-review/scripts/test_opencode_review_retry.sh` | 1 failure: `OpenCode 2 is refused before any call, cascade-eligible`; `invalid input wins over the version refusal` passed already |

D6 (Orca offers no dsh agent) needed no code: `review_diff_orca.host()` offers
only the clients in its agent table.

## GREEN

| Command | Result |
| --- | --- |
| `bash skills/code-review/scripts/test_review_diff.sh` | `test_review_diff: ok`, 0 failures |
| `bash skills/code-review/scripts/test_review_client_order.sh` | `review_client_order_tests_ok` |
| `bash skills/code-review/scripts/test_opencode_review_retry.sh` | `opencode_review_retry_tests_ok` |
| `bash skills/code-review/scripts/test_opencode_review_concurrency.sh` | `opencode_review_concurrency_tests_ok` |
| `python3 skills/code-review/scripts/test_review_diff_acp.py` | OK |
| `python3 skills/code-review/scripts/test_review_scratch_cleanup.py` | OK |
| `python3 skills/code-review/scripts/test_reviewer_identity.py` | OK |

## Live runs

On this host, OpenCode 2.4.4 (the user-authorized upgrade from 1.19.0, with
the 1.x database and TUI files backed up outside the repository) configured
for a DeepSeek model through an OpenAI-compatible provider, and dsh
0.2.2-rc.5 with its default model `deepseek-v4.1-flash`. Each change below is
synthetic with one planted defect; the implementer family passed was
`claude`.

| # | Command | Result |
| --- | --- | --- |
| L1 | `review_diff.py --client-order opencode` on a 2-function change | `findings`, the planted P1, 15 s, a DeepSeek model through an OpenAI-compatible provider |
| L1b | same, on a 16,450-byte diff with the defect at its line 725 | `findings`, that P1, 38 s |
| L2 | `CODE_REVIEW_CLIENT_ORDER=opencode,codex review_gate.sh --mode review` | `findings` from `codex`; the OpenCode attempt `inconclusive`, `opencode_version_unsupported`, `client_unavailable`, cascade-eligible |
| L3 | `review_diff.py --client-order dsh` on the 2-function change | `findings`, the planted P1 and a P2, 27 s, model `deepseek-v4.1-flash`, provider `deepseek-official` |
| L3b | same, on the 16,450-byte diff | `findings`, the P1 at line 725, 90 s: the reads, judged from the session record, returned the whole diff |
| L4 | `CODE_REVIEW_CLIENT_ORDER=dsh extraction_review_gate.sh --mode review` | `findings` from `dsh`, host `local`, 26 s |

After these runs no `dsh-` or `opencode-` scratch directory was left under
`~/.cache/ccl-code-review/`, and no session was added to the user's
`~/.dsh/sessions`.

## Implementation review

`review.json`: `extraction_review_gate.sh --mode review --base origin/main
--implementer-family claude` on `36146309` (before the rebase onto
`c46f1c4b`), reviewer `codex`, status `findings`, 33 findings (10 P1, 17 P2,
6 P3), 588 s. Each was checked against the code, the installed CLIs or a
synthetic record before its disposition. Fixes are pinned by new cases in
`test_review_diff.sh` (sections 9e, 9f1c–9f1g and the dsh blocks) and
`test_opencode_review_retry.sh` (W1).

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P1 version probe runs in the caller's directory | fixed: the adapter's probe runs from `/`, the wrapper's in `(cd / && ...)` |
| 2 | P1 inherited OpenCode overrides, system config | fixed for the environment: every inherited `OPENCODE_*` variable is removed (the 9e run sets five, including `OPENCODE_CONFIG_PROJECT_DISABLE=false`); a system-wide `/etc/opencode` config is administrator-owned input, like managed settings for the other clients (not present on this host) |
| 3 | P1 `#variant` counted in the family | fixed: the variant is dropped before the family lookup (`acme/house-model#claude` is skipped as unknown) |
| 4 | P1 a profile tool reached before the record check | fixed in part: the composed config is checked before launch, and an enabled `tool-*` plugin outside the kept three, or any plugin naming MCP, skips dsh as `boundary_unverified`; a plugin that registers a tool under another name is still caught only by the record, documented as the boundary's limit |
| 5 | P1 pruned read credited | fixed: `tool-result-pruner` is turned off by the patch, so every result reaches the model whole |
| 6 | P1 prompt, reads and verdict in different turns | fixed: exactly one `turn/start` and one completed `turn/end` |
| 7 | P1 verdict before the last tool result | fixed: the answer is the last assistant message, which must have text and follow the last tool result |
| 8 | P1 sandbox and policy only checked at the end | fixed: both must be `read-only`/`never` when the turn starts and at every change after it |
| 9 | P1 task wrapping the prompt | fixed: a user text block must equal the prompt |
| 10 | P1 findings lost when the record fails | fixed: every parseable assistant text of every record is kept for the finding guard; a bad line is a problem, not a discard |
| 11 | P2 structured model selections | fixed: `{providerID, model, variant}` objects are read |
| 12 | P2 `config.json` | fixed: not read; OpenCode 2 reads `opencode.json` and `opencode.jsonc` |
| 13 | P2 layered provider tables | fixed: merged object by object |
| 14 | P2 probes spend the attempts' budget | fixed: the time selection takes is added back to the deadline, matching the documented rule that selection is outside `--total-timeout` |
| 15 | P2 positive OpenCode 1 identification | fixed in part: the version is taken from any output line; an unreadable version keeps the old path, whose boundary probe fails a changed CLI as cascade-eligible `capability_missing`, so no OpenCode 2 call succeeds there |
| 16 | P2 probe interruption and kill bound | fixed: the probe runs after the signal traps with `timeout -k 2s 10s`; an interrupt status is `operator_interrupt` |
| 17 | P2 input-error precedence | fixed: the probe runs after the `XDG_DATA_HOME` checks |
| 18 | P2 dsh spill files | fixed: `spill-local` root is the attempt's directory |
| 19 | P2 record read after a timeout | fixed: only a run that ended by itself is read |
| 20 | P2 U+2028 in records | fixed: lines split at newline only |
| 21 | P2 relative dsh paths | fixed: resolved from dsh's working directory |
| 22 | P2 dsh call ids | fixed: string ids only, one result per call |
| 23 | P2 page limit | fixed: a multi-line result over 32 KiB is not counted, as the prompt says |
| 24 | P2 long lines | documented: like Claude Code and OpenCode, dsh's read cuts lines at 2,000 characters, so such a diff falls to another client |
| 25 | P2 forbidden OpenCode call that fails | rejected: a call the agent's permissions deny ends as an error before it runs, and counting those would void every turn where the model only asked; a completed one shows the permissions did not hold and fails the turn |
| 26 | P2 partial OpenCode home | fixed: removed when setup fails |
| 27 | P2 Orca host version | documented: the probe and its guarantee are the local host's |
| 28 | P3 dsh reasoning effort lost | fixed: the pinned config keeps the profile's plain values (a patch replaces a plugin's whole config, confirmed with `--dump-config`) |
| 29 | P3 request with no tools | fixed: a missing tool list is empty; a non-list is a problem |
| 30 | P3 the floor | fixed with evidence: 2.2.0, the oldest 2.x release, got HTTP 401 with the same private `auth.json` that 2.4.4 accepts; 2.4.0 reviewed (20 s) and 2.2.0 was skipped live, so the floor is 2.4 |
| 31 | P3 overrides unset in the test | fixed: the 9e run sets them; the diff directory's allow is checked |
| 32 | P3 credential rotation | fixed: case `ocswap` rewrites the login to OAuth between selection and launch; the API key approved at selection is imported |
| 33 | P3 stdout vs record | fixed: the fake's stdout names a P0 the record does not; paged reads are covered |

## Live runs after the fixes

| # | Command | Result |
| --- | --- | --- |
| L3c | `review_diff.py --client-order dsh`, 2-function change | `findings`, the planted P1, 18 s |
| L3d | same, 16,450-byte diff | `findings`, the P1 at line 725, 25 s |
| L1c | `review_diff.py --client-order opencode` with OpenCode 2.4.0 first on `PATH` | `findings`, the planted P1, 20 s |
| L1d | same with OpenCode 2.2.0 | `skipped opencode (OpenCode 2.2.0; needs OpenCode 2.4 or a later 2.x)`, `no_eligible_reviewer` |

## R0 waiver

The private R0 alias audit lists the token `dsh`. The requester, the risk
owner for this repository, accepted `dsh` as a public CLI name for this
delivery when asked; the alias list itself is unchanged. Every other R0 hit
is fixed, not waived.

## Document closeout

`tighten-doc` closeout readback on `plan.md`, this record and the changed
reference pages: the plan's Design section was brought up to the behavior the
review fixes settled, and change narrative and time-relative phrases were
rewritten as present-tense fact in `client-routing.md`, `opencode_review.sh`
and the plan; this record keeps its history, which is its purpose.

## Implementation challenge, first run

`extraction_review_gate.sh --mode challenge --base origin/main` on `63a2156`
ended `inconclusive` (`total_timeout`, 2,400 s): Codex exited 1 after 295 s,
OpenCode (2.4.4, this adapter) and Kimi each reached their 900 s attempt
timeout, and Gemini started with no budget left. The run wrote no diagnostics
file, so Codex's exit has no recorded cause. It is an inconclusive lane, not
a pass; it is rerun on the final candidate.

## Implementation challenge

`challenge.json`: `extraction_review_gate.sh --mode challenge --cwd <checkout>
--base origin/main --implementer-family claude --timeout 1500
--total-timeout 3600`, with `--intent` stating the requester's goal and the
change, and `--focus` asking to break the reviewer boundary and the verdict
(a write, command, fetch or tool outside read/glob/grep; a pass without the
whole diff, from another family or from an unfinished turn; the credential
snapshot and OAuth refusal; the packet gate's refusal and order filtering;
tests that pass while their named behavior is broken), on `d6f69916` (the squashed candidate
before the rebase onto slice 7), status `findings`, 2 findings (1 P2, 1 P3),
reviewer `opencode` (OpenCode 2.4.4 through this adapter, model family
`deepseek`) after 915 s on the full 15-file candidate. Codex, first in order,
exited 1 after 182 s; the run's diagnostics file has no Codex section, so the
cause of that exit is not recorded. The Codex adapter is outside this change, and Codex
answered the plan and implementation reviews.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P2 a hung version probe: one that ignored TERM and needed the grace kill (137) was terminal `operator_interrupt`, and one that ended on the deadline's TERM (124) fell through to the legacy path and another OpenCode call | fixed: 124, and 137 at or after the 10 s deadline, are `opencode_version_probe_timeout`, `timeout`, cascade-eligible; a 137 before the deadline (an outside kill), 129, 130 and 143 stay an interrupt. RED first for the TERM-ignoring case, then passed; the delta pass below added the other two cases |
| 2 | P3 the U+2028 case wrote ` ` escapes, so a `splitlines()` regression would pass | fixed: the fake writes raw non-ASCII as dsh does. Killing mutation, run in a disposable copy of the scripts: `split("\n")` → `splitlines()` failed exactly `dshu2028-status` |

## Rebase onto slice 7

`main` gained convergence slice 7 (`36865247`), which moved
`review_diff_clients.py`'s module constants below `_load_by_path`. The
conflict was resolved by keeping that layout and adding this change's OpenCode
and dsh constants after `KIMI_LINKS`, and by keeping both notes on the config
read in `diff-first-runner.md`. On the rebased tree `test_review_diff.sh`,
`test_review_client_order.sh`, `test_opencode_review_retry.sh`,
`test_codex_packet.py` and `test_review_diff_acp.py` pass; the suite-wide
git-init bound moved from 25 to 26 for one more OpenCode attempt in slice 7's
tests (fixture inits stay at most 2).

## Host baseline

`eval.test_skill_effectiveness_trial`'s 0700 assertion fails under this
host's `umask 077` and passes under `umask 022`; this change does not touch
`eval/`. The local lanes run under `umask 022`, as CI's fresh clone does.

## Delta pass

`delta.json`: `extraction_review_gate.sh --mode review --base 800deb2c` (the
rebased commit the challenge reviewed) with the two challenge findings as open
items in `--focus`, on `0dc1f4a4`, reviewer `codex`, status `findings`, 10
findings (3 P2, 7 P3). Both challenge items were not reopened.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P2 an outside SIGKILL of the probe (137 before the deadline) became cascade-eligible | fixed: 137 counts as the timeout's kill only at or after the 10 s deadline; case `a version probe killed from outside before the deadline stays an interrupt` |
| 2 | P2 no review covers the slice 7 conflict resolutions | fixed: one full-scope review of the rebased candidate against `origin/main` (below) |
| 3 | P2 the record's synthetic-input claim contradicts the full-candidate passes | fixed: the opening paragraph separates the synthetic smoke runs from the passes over this repository's change |
| 4 | P3 one probe case cannot tell the 124 branch or the kill bound | fixed: cases for a TERM-ignoring and a TERM-ending probe, each within 20 s. Killing mutations, run in a disposable copy: removing the 124 branch failed the TERM-ending case; removing `-k 2s` is recorded below |
| 5 | P3 the fixture's record encoding depends on the locale | fixed: written as UTF-8 |
| 6 | P3 the git-init bound left room for a duplicate | fixed: 25, the shim's template-fixture init plus 24 OpenCode attempts (the decoy fixture calls git directly) |
| 7 | P3 the challenge command could not be rerun from the record | fixed: arguments and focus recorded above |
| 8 | P3 the missing Codex diagnostics were misattributed | fixed: the record says the file has no Codex section |
| 9 | P3 the probe's former behavior was conflated | fixed: the disposition names both former paths |
| 10 | P3 the review artifact name | fixed: the record names `review.json` |

## Full-scope review of the rebased candidate

`rebased-review.json`: `extraction_review_gate.sh --mode review --base
origin/main --timeout 1500 --total-timeout 3600` on `29619a79` (the squashed
candidate on slice 7), reviewer `codex`, status `findings`, 17 findings (3 P1,
12 P2, 2 P3), 586 s. It covers the slice 7 conflict resolutions (delta finding
2).

### Self-review before the fixes

This was the fifth effective external pass with blocking findings, so the
approach was reviewed before patching. Three classes recur across the passes:

- dsh's boundary. The plan review, the implementation review and this pass
  each found another channel a denylist over the user's own profile missed
  (session-log upload, result pruner, spill files, compaction, a stock plugin
  registered under a new id). The cause is the shape of the check, not any one
  entry: a list of what to turn off cannot close an open set. The adjustment
  checks the composed config against the shipped composition dsh prints
  (`--dump-default-config`): an enabled plugin the shipped set lacks, or ships
  as another package, skips dsh before the prompt is sent. On this host the
  user layer adds no plugin and only enables `credentials`, so the check
  passes here. The patch's list stays, for the shipped plugins a reviewer must
  not have, and the session record stays the runtime proof.
- OpenCode's effective configuration. Removing environment variables cannot
  rule out a source the private XDG directories do not cover (a system-wide
  config). The adjustment lists the sources with `opencode debug config`
  before the prompt is sent and refuses any outside the private home.
- Probe edge cases in the packet wrapper, which convergence slice 8 deletes:
  fixed where cheap and exact, documented otherwise.

The OpenCode 2 and dsh adapters otherwise keep their design; the convergence
direction (one adapter per CLI, packet input later) is unchanged.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P1 dsh compaction can send content to another provider | fixed: `compaction-basic` is turned off, and a record with a compaction event fails the turn (case `dshcompaction`) |
| 2 | P1 a stock plugin under a new id escapes the preflight | fixed by the shipped-composition check above (cases `website-tools` and a swapped `tool-fs-search` package); a profile changed after the check is still caught by the record, documented |
| 3 | P1 OpenCode's effective configuration, system config | fixed: config sources are listed before launch and any outside the private home fails the attempt before the prompt is sent (case `ocsource`); the two plugin switches are kept as harmless |
| 4 | P2 forbidden OpenCode tools that fail after executing | not fixed, as in the implementation review (finding 25): a call the permissions deny ends as an error before it runs, and the config-source check above removes the plugin route this scenario needs |
| 5 | P2 positive OpenCode 1 identification in the packet wrapper | fixed in part: the version on the line naming OpenCode wins over a launcher's number (case `the version OpenCode names itself with wins`); a blank or failed probe keeps the old path, whose boundary probe fails a changed CLI as cascade-eligible; slice 8 deletes the wrapper |
| 6 | P2 version parsing in the adapter | fixed: the version on the line naming OpenCode wins, and a pre-release is below its release (cases `ocvbanner`, `ocvbanner3`, `ocvbeta`) |
| 7 | P2 the packet probe outside the lane timeout | not fixed: the probe is bounded at 12 s before the lane starts, and slice 8 deletes the wrapper |
| 8 | P2 whole-second timing of the 137 case | fixed: millisecond monotonic time, and only a 137 at or after the 12 s grace kill is the timeout's own |
| 9 | P2 probes run for a candidate already refused | fixed: no reviewer is selected or probed for an empty or irregular candidate (case `emptycandprobe`) |
| 10 | P2 a later client's probe delays the first reviewer | not fixed: the probes are bounded (10 s, 30 s), run only for named clients (dsh is opt-in), and their time is added back to the deadline, as the reference states |
| 11 | P2 dsh evidence outside the completed turn | fixed: an event tagged with another turn, or any turn event before `turn/start`, fails the turn (cases `turn2tag`, `beforestart`); a real record was checked to tag every turn event 1 and open with `turn/start` |
| 12 | P2 a malformed dsh payload aborts the run | fixed: such an event fails only that turn (case `dshbadcontent`: dsh `turn_incomplete`, Codex runs) |
| 13 | P2 dsh read limits reset by the patch | fixed: the patch keeps the profile's plain `tool-fs` settings and turns off only writing |
| 14 | P2 credentials saved only by OpenCode 2's login | not fixed, documented as a limit: such an attempt fails authentication and the next client runs; importing OpenCode 2's own store needs its credential export, a separate change |
| 15 | P2 the delta and rebased review receipts | fixed: `delta.json` and `rebased-review.json` are in this directory |
| 16 | P3 the floor on the Orca host | not fixed: the reference scopes the version check to the local host |
| 17 | P3 a provider-only change in the dsh record | fixed: case `otherprovider` |

### Live runs after the adjustment

| # | Command | Result |
| --- | --- | --- |
| L1e | `review_diff.py --client-order opencode` (2.4.4), 2-function change | `findings`, the planted P1, 34 s: the config-source check accepted the private home |
| L3e | `review_diff.py --client-order dsh`, same change | `findings`, the planted defect, 22 s: the shipped-composition check accepted this profile |

## Final incremental review

`final-delta.json`: `extraction_review_gate.sh --mode review --base 29619a79`
with the full-scope review's fixed items named in `--focus`, on `a1ae09fe`,
reviewer `opencode` (2.4.4 through this adapter) after Codex, status
`findings`, 6 findings (2 P1, 2 P2, 2 P3). This was the last external pass;
the fixes below are settled by tests, source checks and live runs.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P1 `opencode debug config` may print a config object, not a source list | not a defect on the supported versions: OpenCode 2.4.4 prints a list of `{type, path}` sources (probed during planning), and live run L1e passed this check on the real binary; the repository script the finding cites parses OpenCode 1's output. An unexpected shape fails only the OpenCode attempt, and the next client runs |
| 2 | P1 the snapshot read `tool-fs` from its own patched dump | fixed: the snapshot dumps the profile without the patch (a patch entry replaces a plugin's whole config, so the patched dump had lost the profile's settings); the plugin check exempts only what the patch turns off. The fake now lays a patch over its dump as dsh does, so the read-limits case fails on a patched read. Checked on this host: no extra plugin, `tool-fs` settings carried through; live run L3f passed |
| 3 | P2 two dsh dumps delay the first reviewer | not fixed, as for the full-scope review's finding 10: both dumps are bounded and run only when dsh is named; the reference now states 30 s each |
| 4 | P2 plugin-disable switches may not take effect | no defect found: in a private home with neither switch set, `opencode plugin list --standalone` on 2.4.4 reports `No plugins found`, so there is no default plugin to load; config-file plugins are covered by the source check |
| 5 | P3 any hyphen read as a pre-release | fixed: only a hyphen after the version core is; `2.4.4+build-7` runs (case `ocvbuild`) |
| 6 | P3 the git-init bound tied to logged attempts | fixed: the suite now checks that no OpenCode project is initialized twice, from the init paths the shim records, plus at most 2 other inits |

| # | Command | Result |
| --- | --- | --- |
| L3f | `review_diff.py --client-order dsh`, 2-function change, after fix 2 | `findings`, the planted P1, 23 s |

## After the final incremental review

The final incremental review (`final-delta.json`, on `a1ae09fe`) was the last
external pass. Its fixes are settled by tests, not by another pass:

- Fix 2 (dsh snapshot reads the unpatched profile): killing mutation in a
  disposable copy of the scripts, restoring the patched dump in
  `Dsh.snapshot`: `test_review_diff.sh` fails (`dshpass-status`, `dsh-args`
  and the cases after them), because the patched dump no longer carries the
  profile's settings; on the candidate it passes.
- Fixes 5 and 6: cases `ocvbuild` and the duplicate-init check in
  `test_review_diff.sh`, green on the candidate.
- The lane-isolation guard flagged the fake OpenCode's literal
  `$XDG_CONFIG_HOME`; it now reads the variable through `printenv`, as the
  fake's other branch does (`scripts/test_lane_isolation.py`:
  `lane_isolation_ok`).

On the pushed candidate: `make test` lanes regression-fast and code-review
green, `make test-repo-gates` green, the heavy lane green (all under `umask
022`), `check_review_evidence_present.py` `5 review, 1 challenge`, the shared
Git surface gate green, and the private R0 audit with only the waived `dsh`
lines.

## CI on the first push

`code-review-regressions-1` failed one case, `a version probe that hangs
(hang) is a cascade-eligible timeout within the kill bound`; every other job
passed. The first hypothesis, slower wrapper setup on the runner against a
20 s bound, was tested by putting the elapsed time and reason in the case's
label and rejected by the second CI run: the case took 31 s while its
TERM-ending sibling took 10 s. The 31 s is the stub's 30 s sleeper: on the
runner the grace kill ended the stub but not its child, and the child held
the wrapper's `$(...)` pipe open, so the wrapper waited past the kill bound
for as long as that child lived. That is a wrapper defect, not a test flake.

- RED locally: the stub's sleeper now starts a session of its own (so no
  group kill reaches it, as on the runner); the case failed at 30 s.
- Fix: the probe writes to a private file in the run's directory, so the
  wrapper waits only for `timeout`; the case passes at 12 s.
- The diff-first adapter's probes were checked for the same shape and are
  not affected: `subprocess.run` with a timeout kills the child and waits for
  it without draining the pipes (a fake whose child keeps stdout open returned
  at the 10 s bound); case `ocvhangchild` now guards that bound.
- The case allows 28 s, below the stub's 30 s sleeper. Killing mutation, run
  in a disposable copy: without `-k 2s` the case fails at 30 s.
