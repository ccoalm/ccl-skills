# Review 1 dispositions

- Pass: independent review, `extraction_review_gate.sh --mode review --base origin/main --stage build --risk-tag shared-gate`, reviewer Codex (implementer Claude). Result as issued: `review-1.json`.
- Reviewed candidate: commit `c12e6b7` (`packet_sha256` `7a16cde0…e3c1`).
- Result: 10 findings, all P2; no P0/P1.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | A binding in an uncalled function body reaches a module-level call | Fixed: a binding indented deeper than the call does not reach it. Parser cases: function body and `if` body (RED on the old parser, `red-review-fixes.txt`), plus a same-depth loop body control |
| 1 | `writeFileSync(p + '.bak')` and `print(p.write_text)` read as writes | Fixed: a bare name must be the whole argument, and a write method must be called. Both cases RED before, empty after |
| 2 | `D=.; cd "$D"; touch hooks/x.py` lost the shared-surface checkpoint | Fixed: `cd $D` follows a variable an earlier assignment-only command set to a literal word; `$(...)` values and prefix assignments stay unknown. Shared-surface case added to the existing shared write list (RED before) |
| 3 | Codex `workdir` and Antigravity command directory can make an outside write count | Declined for this round with reason: both are one replan per context at most; separating session and command directories needs a bridge protocol change (the other `Bash` guards rely on the command directory as `cwd`), and Codex's hook input has no `workdir`. Recorded as residual in `plan.md` and routed with the OpenCode V2 gap |
| 4 | `tempfile.gettempdir()` probes by writing files | Fixed: temp roots come from `TMPDIR`/`TEMP`/`TMP` and `/tmp`, `/var/tmp`, without probing |
| 5 | Replay counted Skill requests and skipped the hook decision | Fixed: `replay_corpus.py` now runs `skill-loading.py` at every `Bash` call on the transcript as it stood, with per-run attempt state, so loads count only through the hook's completed-skill evidence. Result: 3 denials, all in the 3 no-load runs, none elsewhere; the `origin/main` hooks deny none on the same corpus (`replay.md`) |
| 6 | No live deny-path or paired-eval result | Live smoke done (`live-smoke.md`): candidate 4/4 runs denied at the first `Bash` source write, loaded a ccl-skills skill and retried; base 0/4 loaded. Paired eval readout in `paired-eval.md` |
| 7 | Readout quoted stream-derived code and paths | Fixed: `replay.md` and `plan.md` carry only counts, run labels and synthetic shapes |
| 8 | No candidate-bound full lane result | Recorded in `validation.md` against the final candidate |
| 9 | No challenge result | Challenge run on the fixed candidate; result and dispositions in `reviews/` |
