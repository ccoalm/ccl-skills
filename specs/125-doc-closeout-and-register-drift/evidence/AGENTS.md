# 125 evidence: what this round measured and what it does not show

Read this before you cite anything here. The directory holds one executable, `attribution-probe.sh`. It is **an evidence tool, not a repository gate**: neither `make test` nor any CI job runs it, and a green run proves nothing about the repository.

## The files

| File | What it is | When you cite it |
| --- | --- | --- |
| `mutation-walk.txt` | The **verbatim** record of two mutation walks. The first makes seven literal replacements against five file locators (E is hit from three directions) and checks whether the gate turns red; the sixth locator is a command and is not part of it. The second is the attribution matrix of the two cases added to the suite | Every search and replace is written out in full, so it can be repeated literally. The `source-register.md:NNN` line numbers and locator counts are **readings from the time of capture** and move as the register grows |
| `attribution-probe.sh` | Rebuilds the matrix of the second walk | See the next section |
| `owner-map.md` | An updated / unchanged / routed / not-applicable verdict for each of ten owners | The testing entry replaced an earlier verdict of "no output"; use the current version |
| `finding-dispositions.md` | What was done about each review finding of this round | |
| `landing-base.txt` | The sha of the landing base that the candidate was compared with | After a rebase it must be updated to the new base. Otherwise the local difference and the one CI sees are not the same |

## Hard rules for the probe

Read these before you change it.

- **Never write to the caller's checkout.** The probe runs in a throwaway detached worktree of the commit under test and reads the caller's tree once, to find the repository root. The first version wrote files with fixed names next to the live checkout, deleted them on exit without a condition, and restored the guard from a backup taken at the start. That destroys concurrent edits and makes two overlapping runs collide. A review rated it P1 and it was rewritten. **Do not go back to that form.**
- **It asserts; it does not only print.** Each cell declares the rc it must produce, and any mismatch makes the probe exit nonzero. This was proved by inverting the expectation of one cell: the run reported `<-- MISMATCH` and `attribution_probe_failed`, with rc=1. Repeat that proof after you change how a cell is judged.
- **It does not probe uncommitted changes.** The default commit-ish is HEAD, because the matrix describes the **committed candidate**.

## Why there is one copy per case

The shipped suite stops at the first failure. Any mutation of the guard first turns the earliest affected existing case red, and later cases never run, so **the full suite cannot show which case catches which mutation**. The probe therefore builds one copy of the suite per added case and applies one mutation at a time.

Four attempts at attribution were withdrawn. They stay in the walk with their reasons, because the method matters more than the result:

- Changing the guard's diagnostic string hit the existing reworded-anchor case and attributed nothing.
- With two cases in one copy, the second did not run when the first turned red.
- With temporary copies, nobody could check how they had been built.
- The first probe wrote into the caller's checkout (the P1 above).

## What these numbers are not

1. **Not a test of behavior.** This repository has no executable oracle for the rules on closing out prose. The anchor gate pins **that a rule is present and how it is worded**, not what a model does. The walk proves that the gate turns red when **the exact anchored text** is deleted or reworded. It does **not** prove that the gate turns red when the rule is rewritten. The gap was measured: the lead-in of the lookup steps was changed so that they apply only when the user explicitly asks. That makes the whole procedure optional, yet all six locators still resolved and the gate returned rc=0. **A change to when a rule applies is a change of meaning. This gate cannot see it; review and a human read have to.**
2. **A substring anchor pins text, not meaning.** With all six locators passing, the words around an anchor can still be emptied out. The boundary case in the suite shows this by running it (the mutant 1 cell). Review and a human read are responsible for the meaning being complete.
3. **Separate rows are a choice about ownership, not a limit of the parser.** The guard splits several comma-separated locators in one firing path and resolves each (see the locator split in `register-firing-path-resolution.rb` and multi_bad / multi_ok in the suite). The closeout rule of this round has four rows with an anchor each, because a measurement showed that with only the rule sentence pinned, the three lookup steps could be deleted and the gate still passed. Do not merge them back into one row.

## Rules

- **Frozen after landing.** Do not edit, re-grade or regenerate these files to make a later conclusion look better. To overturn a reading, add a new measurement and explain it.
- **If the measured surface changes, run it again; do not cite the old reading.** Line numbers, locator counts and guard output in the walk drift as the register grows and branches are rebased. The command is in the file header, and one line repeats the walk.
- **No credentials, no host paths, no third-party content.**
