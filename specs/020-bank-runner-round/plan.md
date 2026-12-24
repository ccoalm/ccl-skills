# 020: Routing bank and runner, four postponed proposals landed together

The *routing bank* (`eval/routing-tasks.jsonl`) is a frozen list of user requests, each with the skill that should handle it. The *runner* (`eval-routing-bank.rb`) shows the skill descriptions to a grading model and checks which skill it picks. Earlier rounds that changed descriptions were not allowed to change the bank in the same round, so they left four proposals for this one. By the same rule, this round changes **no description at all**. The measurement rules in `skills/skill-extraction-workflow/references/eval-routing.md` were followed, not changed.

**Classification:** the runner change is a `gate implementation`, the bank change a change to frozen measurement data. Risk tag `shared-gate`; a security review does not apply, because the security posture is unchanged. Scoring is unchanged. The maintainer accepted all four proposals. Status: done.

The results, with a record for each run, are in `eval/evidence/routing-bank-runner-round-2026-08-14/`. The section on this round in `docs/skill-taxonomy-optimization-plan.md` tells the story in more detail.

## Why

- **A result did not say which descriptions it had measured.** Only the operator, or a file next to the result, said so, and a run over the wrong wording could pass as evidence. Two earlier reviews had pointed this out.
- **Three routing boundaries that had been measured had no reliable regression check,** so a later description change could break them without anyone noticing. Two were not in the frozen bank. The third, `p3-log-plus-test`, was in it but fails so often by chance that nobody could tell a regression from noise.

## The four changes

1. **The runner identifies what it measured.** With `--json`, each report contains a `routing_surface` block with these hashes:
   - `descriptions_sha256`: one hash over the first description line of every `skills/*/SKILL.md` and the bank file together;
   - `per_skill_description_line_sha256`: one per skill, 32 at the time;
   - `catalog_sha256`: the catalog text the grader really saw, after any truncation to the description budget;
   - `bank_sha256`, and `bootstrap_layer_sha256` when run with `--with-bootstrap`, which also shows the grader the routing rules that every session gets at startup.

   The wrapper that runs a measurement, `run-bound-round.sh` in the evidence folder, computes `descriptions_sha256` and `catalog_sha256` again on its own. If either differs, it marks the run as invalid and exits with an error.
2. **An on-call case is added to the bank.** `variant-neg-release-watch-sop` must route to `platform-release-engineering`. The case also lists `platform-observability` as the wrong answer to guard against; the grader picks only one skill. It had passed 3/3, measured after the `platform-observability` description had been given an exception for release on-call and rollback; the case depends on that exception.
3. **`p3-log-plus-test` stays, with a note.** This case combines two intents and flips in about 20 to 40% of runs. It now has a `stability` field, a note that tells whoever reads the results not to take a flip for a regression. The runner ignores the field. **Rewording the case was rejected**: the wording is what it probes, and changing it until it passes would only tune the test to the result. The theory that one word in the sentence causes the flips had already been disproved, because a sister case with the same word passed 15/15.
4. **The OpenCode cases are added to the bank.** `probe-combined-impl-intent` asks for a new OpenCode command in the shared skills repository, which belongs to `skill-extraction-workflow`. It had passed 5/5. Four negative cases use similar words but belong to other skills: `var-neg-opencode-review`, `var-neg-tui-commands`, `var-neg-worktree-first` and `var-neg-product-shortcut-feature`. They had passed 3/3 each.

All six new cases are copied word for word from the earlier measurements, because a new wording would never have been measured. Their `frozen_at_sha` is `d63ac44bd37b9375309515c8ff62bc91d3f78072`, the commit this branch started from.

## Results

| Check | Result |
| --- | --- |
| The new test on the old runner | Fails, as it should |
| The new runner with a stub grader | Every hash matches an independent calculation, and every skill in the catalog is covered. Truncating the catalog changes `catalog_sha256` but not `descriptions_sha256` |
| Scoring | The same results as the old runner on the same stub input |
| The six new cases; at least three runs required, with every case passing | Three runs: 18/18 passed, each run confirmed as measuring the right text |
| The whole bank of 136 cases; one complete run required, with no failure of the grader itself and each new failure compared with the known failures of the previous run (124/130) | 133/136 passed, with no grader failure. The three failures are explained in that folder's `MANIFEST.json`. One run is only a smoke test and says nothing about a regression |
| Descriptions changed | None: `git diff d63ac44..HEAD -- 'skills/*/SKILL.md'` was empty at the end of the round. If the runner warns that the bank and a description changed together, that comes from older differences between `dev` and `main`, not from this round |

## Reviews

All by `codex`. Each chain covers one fixed candidate with a review and then a challenge, a second review that tries to break the change. Every finding was accepted and fixed, and no P0 or P1 was left open.

| Chain | Candidate | Findings and fixes |
| --- | --- | --- |
| `bank-runner-round-r1` | `2abc0523…` | Review and challenge found the same P1: only the first line of a description was hashed, so editing a later line of a multi-line description went unnoticed by both the runner and the wrapper. The wrapper now recalculates the hash of the catalog text too. All measurements were run again |
| `bank-runner-round-r2` | `20f9786c…` | Review clean. Challenge, 2 × P1: the wrapper did not check that every bank case had a result (it now requires exactly the same ids and matching totals), and earlier result files had been removed (restored) |
| `bank-runner-round-h1a`, decisions and code | `ccfb1286…` | Review P1: the runner read the bank twice, so it could change in between; it now reads it once. Challenge, 2 × P1: a rerun could destroy an existing result before checking the new one (it now checks first), and nobody could verify that the six cases were copied word for word (`test-promoted-case-provenance.sh` now does) |
| `bank-runner-round-h1b`, measurement data | `15115013…` | Review and challenge found the same P1: the current records lacked the `results_match_bank` check. The runs were repeated with the final wrapper, again with 18/18 and 133/136 |

The last two chains were extra reviews that the maintainer approved after the review budget was used up. The material sent to the reviewer was split in two because it was 276 KB and the limit for one review is 200 KB.

**Accepted limit:** the fixes from those last two chains were not sent out for another review. The merge decision was made with this disclosed.
