# Plan review

- Pass: independent review of the plan before any hook or test edit.
- Runner: `skills/code-review/scripts/review_diff.py --mode review --base origin/main`, reviewer Codex (OpenAI family; implementer is Claude).
- Reviewed commit: `1a3f081` (plan only). Duration 4m02s.
- Result: 16 findings (13 P2, 3 P3), no P0/P1.

Two earlier attempts through `review_gate.sh` stopped before any reviewer ran
(`invalid_input`: the extraction lane needs owned paths; a `shared-gate`
review needs a tracked chain). They are not counted as passes.

## Dispositions

| # | Sev | Finding | Disposition |
| --- | --- | --- | --- |
| 0 | P2 | Resolving an identifier to every assignment fires on a later scratch rebinding | Fixed in plan: nearest preceding assignment; a non-literal nearest assignment yields nothing |
| 1 | P2 | `D=.; cd "$D"; touch hooks/x.py` stops reaching the shared-surface checkpoint | Accepted trade-off, recorded in plan: measured variable `cd`s are `mktemp` scratch dirs |
| 2 | P2 | `false && cd /tmp; ...` and `cd -- /tmp` | `cd --` fixed in plan; a skipped conditional `cd` recorded as a known miss |
| 3 | P2 | `command -v rm src/x.ts`; `cp -n` onto an existing file | `command -v/-V` fixed in plan. `cp -n`: not taken; it writes when the destination is absent and the existing-file case needs a filesystem probe for a rare shape |
| 4 | P2 | Bound forms omit `mode=` and `.open('w')` | Fixed in plan: bound forms mirror the literal forms |
| 5 | P2 | `printf x > "$p"`, `git apply` | Known miss, measured: 147 corpus commands write through a shell variable, almost all scratch `$T/...`; resolving them would add scratch noise and catch none of the observed misses |
| 6 | P2 | Symlinked move source | Known miss, recorded |
| 7 | P2 | Bare skill name may be a project-local skill | Declined with reason: OpenCode loads CCL skills under bare names; the worst case is a missed reminder, the pre-change behavior |
| 8 | P2 | Incomplete transcript summary reads as nothing loaded | Fixed in plan: the general lane fires only on a complete summary |
| 9 | P2 | Antigravity passes the command `Cwd`; a scratch `Cwd` becomes the project | Fixed in plan: without `.git`, temp-directory targets never count |
| 10 | P2 | Codex/OpenCode command `workdir` | OpenCode: `tool_input.workdir` honored. Codex: hook input carries no `workdir`; recorded as residual in the host table |
| 11 | P2 | OpenCode's shell tool is `shell`, not `bash` | Confirmed from opencode.ai docs for V2 (tool `shell`, V1 `bash`, new plugin API). Pre-existing gap for every `Bash` guard of the plugin; recorded in the host table and routed as a separate follow-up |
| 12 | P2 | Forced-Bash eval may never exercise the deny branch; per-arm totals hide order | Fixed in plan: per-run event order, plus a live deny-path smoke |
| 13 | P3 | Bound expansion can multiply path work | Fixed by #0: one path per call, existing bound holds |
| 14 | P3 | Tests must assert parser targets and that skips keep the attempt | Fixed in plan |
| 15 | P3 | Wrapper changes tools without changing the plan hash | Fixed in plan: wrapper hash, per-run `init` tools, drop runs with edit-tool calls |
