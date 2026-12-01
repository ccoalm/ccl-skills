# Delta pass 1 dispositions

- Pass: one batched delta review over the challenge fixes, `review_diff.py --mode review --base 0c33845`, reviewer Codex (implementer Claude). Result as issued in `delta-1.json` (only its local `diagnostics_path` replaced by a placeholder).
- Reviewed range: `0c33845..60dd087`.
- Result: 14 findings, 10 P2 and 4 P3; no P0/P1.

This is the last external pass of the round. Every finding below is settled by a test that failed before the fix and passes after it (`../red-delta-fixes.txt`, mutation rows M25–M29 in `../mutation-walk.md`), by a rerun of the evidence script, or by a stated reason.

Recurring class: parser edge forms again. The `narrow` decision recorded in `challenge-1-dispositions.md` holds: fix forms that cause a false denial, unbounded work or a recall regression against `origin/main`; record forms that only miss, on rare shell or Python features, as known misses in `plan.md`.

| # | Sev | Finding | Disposition |
| --- | --- | --- | --- |
| 0 | P2 | A deeper binding after the call, or one settled by a later straight-line binding, hides a write the base saw | Fixed: only bindings before the call count, and a straight-line binding settles an earlier deeper one. Two cases, RED before |
| 1 | P2 | Backslash line continuation before a method's call parenthesis hides a write | Fixed: whitespace or `\`-newline may precede the parenthesis. Case RED before. A comment between method and parenthesis stays a known miss |
| 2 | P2 | `shopt -s lastpipe` keeps the last pipeline member's assignment | Declined: needs an explicit `shopt` in the same command; at most one replan. Known miss |
| 3 | P2 | `((D=2))` and `case` patterns read as group delimiters | Declined: rare forms; the effect is a missed write (no false denial), and `cd` tracking had the same limit before this round. Known miss |
| 4 | P2 | Nested groups copy the whole variable map | Fixed: at most 64 shell variables are tracked (later ones stay unknown). Measured peak parser allocation for 1,000 assignments in 800 nested groups: about 20 MiB before, 1.4 MiB after. Bound case RED before |
| 5 | P2 | `cd -L` through a symlink resolves logically | Declined: every `cd` resolves physically, as before this round (plain `cd hop/..` too); rare. Known miss |
| 6 | P2 | `CDPATH` can redirect a relative `cd` | Declined: plain `cd src` ignored `CDPATH` before this round as well; rare. Known miss |
| 7 | P2 | `cd -@` fails on Linux yet its target was reported | Fixed: only `-L`, `-P`, `-e` are skipped; `cd -@ dir` leaves the directory unknown. Case RED before |
| 8 | P2 | Smoke verifier accepted a write to another file as the retry | Fixed: a retry must write a target of the denied write. Smoke readout unchanged (4/4 retried the denied file) |
| 9 | P2 | Skill result could arrive after the retry started | Fixed: the load counts at its result's stream position, and a retry must be issued after it. Smoke readout unchanged |
| 10 | P3 | Verifier ignored bare ccl skill names | Fixed: it uses the hook's own `ccl_skill_loaded` |
| 11 | P3 | Replay cohort counted Skill requests | Fixed: the cohort counts a non-error result for a name the hook counts. Replay unchanged: 3 no-load runs, each denied at its first write; 0 other denials |
| 12 | P3 | Literal `Path('...').write_text` reference not covered | Fixed: case added (passes before and after; pins the literal form) |
| 13 | P3 | M15 attributed to the wrong rule | Fixed: the row now names the `0c33845` filter it removes |
