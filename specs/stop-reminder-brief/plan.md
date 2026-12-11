# Short Stop reminders that reference their rules

## Classification

`gate implementation` (shared gate, per `product-rd-workflow` §shared-gate artifact classification): it changes the text the Stop hook in `hooks/host-input.py` returns for the continuation reminder and the decision recheck, and the files every host installs. Which stops are rechecked does not change.

## Charter

| Field | Answer |
| --- | --- |
| Purpose | Each continuation reminder and decision recheck put about 9,000 characters of rules into its Stop reason. Hosts show that reason to the user verbatim, so every recheck buried the agent's reply under a block of English the user did not need to read. Prevent that class: the shown reason stays a few lines, and the agent still receives every rule it received before, by reading the named sections of one installed file. |
| Scope | In: the two reminder reasons and the three shared rule blocks in `hooks/host-input.py`; a new `agent-context/stop-recheck.md`; the installers that copy `agent-context/` files one by one (the Codex marketplace export, the OpenCode runtime in `scripts/install-opencode.sh` and the npm adapter) and their package checks; `hooks/test_proposed_next.py`; `hooks/AGENTS.md`, the continuation gate and the source register. Out: which stops are rechecked and when (unchanged); the shorter reminders (label repair, re-stop check, reserved-quote correction, session close, post-merge cleanup, dispatch step), each under 1,700 characters; the handoff-style pointer. No `covered-through` watermark: single-round change. |
| Depth | Generator/tooling change: the reminder text a deterministic hook emits, plus packaging. |
| Result classification | Failure/correction. Observation: the user reported that the reminder block seriously hurts reading agent output; measured on `origin/main` `522c8fc7`, the continuation reminder is 9,050 characters and the decision recheck 9,126, and in two days of the user's real sessions the two fired 12 times. |
| Matching analysis | Causes (widened): (1) the rules were inlined into the reason, the only Stop channel that reaches the model; (2) the hosts show that channel to the user — the Claude Code hooks reference says a blocking Stop `reason` is shown, and that a Stop `additionalContext` is shown too (`Stop hook says: …`), so no field reaches the model unseen; (3) three shared blocks (what is a blocker, scope limits, status-only requests) were appended to both reminders, and each grew with every observed restatement. Counterfactual: moving the text to `additionalContext` changes nothing the user sees; trimming only the repeated sentences keeps the reason near 8,000 characters. Control: the reason keeps the reminder's own instruction and names an installed rules file with sections; every rule sentence lives there once. |
| Failure mode or success boundary | Weak landing: a short reason the agent obeys without reading the rules, so the restatements the blocks exist to stop come back; or a file a host does not install, so the pointer names nothing. Boundary: the pointer is an imperative ("Before you stop again, read …"), names absolute paths computed per call from the hook's location, and every installer and package check lists the file. |
| Lifecycle impact | Implementation and iteration feedback (every recheck the user reads); team onboarding (rules readable in one file). Product intent, design, testing strategy, launch: not affected. |
| Evidence plan | (1) The produced artifacts of the report: the user's session where the reminder fired, and the measured reason lengths on `origin/main`. (2) The Claude Code hooks reference (Stop decision control, Add context for Claude) for which Stop fields reach the model and which are shown. (3) Every installer and check that lists `agent-context/` files (`git grep agent-context` over scripts and packages). (4) Real-host runs on Claude Code, Codex and Antigravity: does the agent read the named sections and still act on them. |
| Completion standard | The two reasons, paths aside, under 700 characters; every pre-existing rule sentence present exactly once in the rules file and reachable from the reminder that carried it (the whole hook suite reads each reminder through its named sections and passes); installers and package checks carry the file (Codex export, OpenCode runtime, npm pack checks green); real-host runs show the agents read the file and act on it; review, challenge and delta per the dual-track gate. |

## Changes

- `agent-context/stop-recheck.md`: the rules, in five sections. §Continuation and §Decision hold the body of each reminder; §Blockers, §Scope limits and §Status-only requests hold the three shared blocks. The rationale comments that sat beside the Python constants move with them as HTML comments.
- `hooks/host-input.py`: `NOT_BLOCKERS`, `SCOPE_LIMIT`, `STATUS_ONLY` and the `DECISION_RECHECK` body are gone. `rules_note(*sections)` names the installed rules path, computed per call like `style_note`. The continuation reminder keeps its first three sentences; the decision recheck keeps its first sentence, then the rules pointer, then the handoff-style pointer (the rules decide whether the hand-back stands, the style only how to write it); both end on "This reminder supplies no new goal or authorization."
- `hooks/host-input.py`, Codex re-stop check: the reminders now ask the agent to read files, so tool records that only read the named files (the rules file, the installed policy, the user's style file) no longer count as work. A closed grammar decides it: `cat`, `head`, `tail`, `sed -n <range>p`, `grep` or `rg` with listed options, every other word one of those files by absolute path, and no more calls than completed commands; everything else stays work. It is a nudge, not a security boundary: a wrong answer costs one capped reminder or the old behavior, so it does not model commands built to pass it.
- Installers and checks: `scripts/build-codex-marketplace.py` (`RUNTIME_FILES`), `scripts/install-opencode.sh`, `packages/ccl-skills-npm/src/opencode-adapter.ts`, the npm pack checks (`check-pack-suite.mjs`, `verify-packed.mjs`, `host-smoke.sh`) and their tests; the OpenCode override check and the Antigravity required-file list fail closed without the file; `scripts/select-affected-tests.py` runs the hook suite when the rules file changes. Claude Code and Antigravity copy all tracked `agent-context/` files already.
- `hooks/test_proposed_next.py`: `delivered(reason)` returns the reason plus every section it names, read from the path it names; the 205 existing phrase assertions on a reason read it through that function, so each rule is checked where the agent now receives it. New: the short-text and section test, the one-carrier test.
- `hooks/AGENTS.md`, `pre-final-continuation-gate.md`, the source register (one row for this round, one superseding the row whose anchor moved; its old locator is waived in `register-firing-path-resolution.rb`).

## Obligation table

Row set: every sentence of the removed blocks changed governing chain (a Python reason string → a section of the rules file). The carrier counts are checked by `test_rules_file_states_each_shared_rule_once` for the shared sentences and by the 205 delivered-reason assertions for presence.

| before obligation | old anchor | after anchor | status | proof |
| --- | --- | --- | --- | --- |
| What a blocker is, the proof forms, the explicit-authorization rule, the restatements that fail | `NOT_BLOCKERS` in `hooks/host-input.py` | `agent-context/stop-recheck.md` §Blockers, named by both reminders | `rehosted` | Text unchanged except list layout. New host gains: one readable copy, outside the shown reason. Old host loses: delivery without a read — the agent now has to open the file; the pointer is imperative and the host runs check it reads it. Carrier count 1 ("A blocker names something only the user can supply"). |
| A clarifying question is not a status-only request | last sentence of `NOT_BLOCKERS` | §Status-only requests | `rehosted` | Same reminders read both sections; it now sits with the status-only rule it qualifies. Count 1. |
| Scope limits, own findings extend the covered artifact, other-kind next actions, sole-owner defaults | `SCOPE_LIMIT` | §Scope limits, named by both | `rehosted` | Text unchanged. Count 1 ("A scope limit comes only from the user's own words"). |
| Status-only requests, conditioned steps, nothing running is not nothing to do | `STATUS_ONLY` | §Status-only requests, named by both | `rehosted` | Text unchanged. Count 1. |
| Respect explicit stop, planning-only and status-only requests | continuation reason and decision recheck body (two copies; the recheck added "and add no work beyond the request") | §Status-only requests, named by both | `merged` | One carrier, with the recheck's longer form; the continuation reader now also reads "add no work beyond the request", which restates the scope rule it already read. Count 1. |
| Continuation body: unrun checks, relabel does not discharge, ending again on the same line, report the concrete blocker | continuation reason | §Continuation | `rehosted` | Text unchanged; "in one of the proof forms below" now reads "in §Blockers". |
| Decision body: real blockers, no human review, small tests, cost limits, plans are not stopping points, design choices are the agent's, finish independent work before `blocked:` | `DECISION_RECHECK` | §Decision | `rehosted` | Text unchanged; "the proof forms above" now reads "in §Blockers". |
| Recheck the active goal; execute an authorized, runnable action now | continuation reason | same reason | unchanged | Still shown. |
| The handoff-style pointer in the decision recheck; the continuation's hand-back pointer | `style_note` calls, the recheck's right after its first sentence | the recheck's now right after its rules pointer; the continuation's unchanged | `moved` (recheck order only) | Same text. An ordering choice, not a measured fix: Claude Code read both files in one call under either order (3 of 3 runs style-first, 2 of 2 rules-first; `evidence/validation.md`). `test_reminders_show_a_short_text_and_name_their_rules_sections` pins the order. |
| This reminder supplies no new goal or authorization | both reasons | both reasons | unchanged | Still shown in each. |
| Firing-path anchor of the explicit-authorization row | `hooks/host-input.py#their own instruction makes its intent and target` | `agent-context/stop-recheck.md` §Blockers | `rehosted` | Superseding register row; old locator waived with its row digest. |

External pins walked before drafting: (a) register firing paths into `hooks/host-input.py` — one moved (above); (b) validator pin lists — `git grep -lF` of the moved sentences over the tracked tree outside `specs/` finds them only in `agent-context/stop-recheck.md` and `hooks/test_proposed_next.py`, plus the status-only definition the continuation gate has always stated as the rule's owner (unchanged); (c) couplings — the continuation gate and `hooks/AGENTS.md` describe the reminders and are updated; `FIRST_REMINDERS` and the re-stop check key on the unchanged reason heads.

## Design-time checks

- Security and authority: the rules file grants nothing; both reasons still say so. The path is the hook's own install directory, never user input.
- Lifecycle: the path is computed per call (the in-process test runner swaps `__file__`), and a missing file only leaves a pointer that names nothing; every installer that copies `agent-context/` files one by one lists it, and the Codex export fails closed when it is missing.
- Resource bounds: the reason drops from about 9,000 to under 900 characters including paths.
- Over-broad absolute: none added; enumeration: every `agent-context/` file list in scripts and packages was walked.

## Risk and test layers

| Layer | Status | Command / evidence |
| --- | --- | --- |
| Unit | run | `python3 -m unittest test_proposed_next` in `hooks/` |
| Packaging | run | `scripts/test_build_codex_marketplace.py`, `scripts/test_install_status.py`, `scripts/test_install_opencode_skill_migration.sh`, npm `host-adapters`, `host-smoke` and pack checks |
| E2E/host smoke | run | Claude Code, Codex and Antigravity with the candidate plugin, plus a Codex control on `origin/main` (`evidence/validation.md`) |
| Repo gates | run | `check-ccl-skills.sh`, spec references, review evidence, shared-surface gate |
