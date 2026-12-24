# 107: Let a large change land with one review per part

**Status:** landed on 2026-09-02 through PR #116 into `dev`, with version 0.12.0. It was removed on 2026-09-11 through PR #156, when [the review lane was simplified](../127-review-lane-simplify/evidence/) (commit 176f19b5). No check at merge compares the hash of a pull request's diff with the hash of the reviewed diff any more, so the reviews of several parts no longer have to be combined. The rule for splitting a large review by file group is still in `code-review/SKILL.md`. The rest of this page describes how it worked until then.

**Classification:** implementation of a shared deterministic gate, `skills/skill-extraction-workflow/scripts/review_ledger_binding.py`, which was a required check in CI. The change added a way to be **accepted**, and so changed what acceptance means. The rules require a plan in the repository for that.

[Round 084](../084-review-budget-third-round/plan.md) explains the terms. In short: the **candidate** is the diff that is about to land. For a review it is **frozen** into a file, the **packet**, which the reviewer gets. An external **review** comes first, then a **challenge**, which tries to break the change; the result of each is saved as a **receipt**. A **ledger** records the reviews of a packet and its hash, and the **closeout ledger** is the finished one. The check at merge accepted a pull request only if a committed ledger carried the hash of the candidate. A **promotion** is a pull request that brings `dev` to `main`.

## The problem

The check used one hash for two different things:

- **What lands.** It froze the whole diff from the fork point to HEAD into one packet and took the packet's hash as the identity of the candidate.
- **What a reviewer can read.** A packet may have at most 200,000 bytes (`MAX_PACKET_BYTES`), because a reviewer has to read it completely in one go.

So a diff above 200,000 bytes could not land at all. The packet could not be built, and the check reported `cannot freeze the candidate packet`. It also looked for **one** ledger that covers the whole diff. `code-review/SKILL.md` already allowed a reviewer's work to be split by file group, but the check at merge did not accept the results of such a split.

This happened to the promotion of version 0.11.0. Its diff had 623,458 bytes, 323,945 without `specs/`, and had to be split into eight pull requests, #108 to #115. A comment in `ci.yml` admitted: "Binding an aggregate candidate is unsolved".

The size of a pull request must not depend on how much a model can read. The fix is to let the check add up the parts, not to keep splitting pull requests.

### Root causes

1. **The design (main cause).** The check defined the identity of the candidate as the hash of a packet, which has a size limit. A Git diff has none. If the identity had been the base and tree, or a sum of parts, the eight pull requests would not have been needed.
2. **A rule that nothing carried out.** `code-review` had long allowed a review to be split, but the check at merge could not use the parts.
3. **Late discovery.** The check itself reached `main` only with the fifth of these eight pull requests, so 0.11.0 was the first change of this size that it met. The promotion before it, #99 with 51 files, had landed without the check.
4. **A comment that hid the difference.** `ci.yml` treated "one candidate is too large" and "a merge queue combines several pull requests" as the same unsolved problem. They are two.

The remedy is in the code: the check accepts parts, one tool writes the list of parts, and the comment names the two cases separately. A reminder to people, such as "do not split the pull request next time", counts neither as the cause nor as the remedy.

## Scope

| # | Change | Kind |
| --- | --- | --- |
| 1 | `review_ledger_binding.py` accepts a list of parts, the *landing partition manifest* | a new way to be accepted |
| 2 | `review_ledger_binding.py --print-manifest --partition …` writes that list | a tool for the author; no verdict changes |
| 3 | Cases for it in `test_review_ledger_binding.sh`, failing first | tests |
| 4 | The steps for landing in parts, in `dual-track-review-gate.md` and `extraction-quickstart.md` | documentation |
| 5 | The comment in `.github/workflows/ci.yml`: one large candidate is solved, several pull requests in a merge queue are not | comment |
| 6 | Rows in the source register (`source-register.md`), the table that records the reason and the evidence for changes to shared skills. It only grows. One row was planned, as the last commit; two landed, the second with the fixes from the reviews. Each names `test_review_ledger_binding.sh` as the test that enforces it | record |
| 7 | Version 0.11.0 → 0.12.0 in `packages/ccl-skills-npm/package.json` and `package-lock.json`, three places. A minor version, because the check gained a way to accept and new options. `check-release-version.py` passed; it would have refused anything below 0.11.0 | release |

Out of scope: combining several pull requests in a merge queue (`merge_group`), any new field in the receipts of `review_gate.py`, and the value of `MAX_PACKET_BYTES`.

## Design

### D1: Split by path, not by history

One option was to treat a promotion as the sum of the ledgers from its earlier landings on `dev`. It was rejected. After an "update branch" or a resolved conflict, the diff from `main` to `dev` is not the sum of the earlier packets, and merging or rebasing changes the hashes. ([Round 112](../112-landing-round-chain/plan.md) later found a safe way to use the history, for several rounds that land together.)

So the candidate is split by **path**. The bytes of a part depend only on the diff under its own paths, not on the other parts. The check already had an option for this: `--print-candidate --paths <paths of the part>` printed the hash of a part.

### D2: The manifest is an evidence file too, with one hash for the whole change

The manifest lies in a round's evidence folder, as `<round>/evidence/<name>.json`, and looks like this:

```json
{
  "schema_version": 1,
  "kind": "landing_partition_manifest",
  "base": "<fork point, 40 hexadecimal digits>",
  "partitions": [
    {"paths": ["skills/code-review"], "candidate_sha256": "<hash of this part's packet>"},
    {"paths": ["skills/skill-extraction-workflow", ".github"], "candidate_sha256": "<…>"}
  ],
  "candidate_sha256": "<hash of the whole: SHA-256 of the canonical JSON of schema_version, kind, base and partitions>"
}
```

The `candidate_sha256` at the top level is needed. The check leaves a new evidence file out of the candidate only if it carries such a field, so committing the manifest does not change the hash of any part. The check computes the hash of the whole again and refuses the manifest if it differs.

**No new rule for leaving files out of the candidate was added.** The gap `evidence-is-caller-controlled`, which the repository owner had accepted in [round 085](../085-p1-disposition-debt/plan.md) (R4 and R6), did not grow: a pull request still supplies its own evidence, and the check cannot prove that it is real.

### D3: The parts must cover the change exactly

For each part, the check lists the changed files under its paths. It refuses the manifest in four cases:

- A part covers no changed file.
- A changed file is in no part. The message lists such files.
- A changed file is in two parts. Two verdicts would then cover one file, and nobody could say which one counts. The message lists these files.
- A part covers changed files outside the reviewed scope, which can happen when `--paths` narrows the scope. The message lists them. The first review found this case: the check had looked only for missing files, not for extra ones.

`code-review/SKILL.md` says that every part of a change must be in some packet and none may be dropped. The comparison of the two file lists makes the check enforce that. The ban on overlaps makes sure that every file is in exactly one part.

### D4: Every part needs its own accepted ledger

The test is the same as for a whole candidate. The ledger has a `closeout_state` and `controller_receipts`, `validate_extraction_review_state.py` accepts it, and its `candidate_sha256` equals the hash of the part. A receipt still does not prove that it is real; that limit is unchanged. The check proves only that every part that lands is exactly a part that an external review was given.

### D5: Order and messages

If the whole candidate fits into one packet, the check first looks for a single ledger, exactly as before. Only if it finds none does it look for a manifest.

If the whole candidate is too large, the check no longer stops there. It keeps the error and goes on to the manifests. If nothing is accepted, it prints the error together with the reason why each manifest was refused, and points to the steps for landing in parts. `--print-candidate` still reports the error as before.

### D6: One tool writes the manifest

`--print-manifest --partition <paths…> [--partition …]` computes the fork point, the hash of each part and the hash of the whole, and prints the complete JSON. It refuses if the parts are empty, overlap or do not cover the change. Authors never compute the hash of the whole by hand: two implementations of one hash drift apart.

### D7: Which paths a manifest may name

- Relative paths only, without `..`.
- No `:` or `-` at the start. Special Git path syntax is not allowed; the check adds its own exclusions.
- None of `* ? [ ] \`. Git expands these even in ordinary paths. The review and the challenge both found this.
- No control characters.
- No path twice, not even in different parts.
- At most 64 parts.

## Acceptance matrix

The rows of [round 085](../085-p1-disposition-debt/plan.md) still hold, except that a change without a ledger for its own hash can now also pass as shown here. New:

| Input | Verdict |
| --- | --- |
| The candidate is above 200 KB, and there is no manifest | `refuse`, with the packet error and a pointer to the steps for landing in parts. Before, the check stopped with `error`, which also meant refusal |
| A manifest exists, every part's hash is the one that the check computes, the parts cover the change exactly without overlaps, and every part has an accepted ledger | `pass`. **This is the only new way to be accepted** |
| A changed file is in no part | `refuse: uncovered` |
| A file is in two parts | `refuse: overlap` |
| A part's hash is not the one computed again, because the candidate changed after the manifest was written | `refuse: partition hash` |
| A part has no accepted ledger | `refuse: no accepted ledger for partition` |
| The manifest's `base` is not the fork point that the check computes | `refuse: base` |
| The hash of the whole is not the one that the check computes | `refuse: aggregate` |
| A path uses special Git syntax or `..`, or is absolute | `refuse: partition path` |
| The candidate is at most 200 KB and has a single ledger | `pass`, as before |
| `--print-manifest` with parts that overlap or do not cover the change | no manifest is printed; the reason goes to stderr, and the exit code is not 0 |
| `--print-manifest` with complete parts | prints JSON with the hash that the check computes. The manifest is accepted once it is committed and every part has an accepted ledger |

## Evidence

**Failing first.** In the first version of the change (commit `92d7bc4`) the suite has 54 cases, 20 of them new. On the old code, 19 of the new cases fail; the original version of this page said 18. The other new case passes there too: it checks that committing the manifest does not change the hash of a part. With the change all 54 pass.

**Mutations.** On commit `92d7bc4`, five conditions were switched off, one at a time, and the suite was run. After each one the file was restored and checked with `git diff --quiet`. Each mutation turned only its own cases red:

| Condition switched off | Cases that failed, named by what they expect |
| --- | --- |
| The parts cover the whole change | 2: the tool refuses parts that leave a file out, and a manifest that leaves a file out is refused |
| The parts do not overlap | 2: the tool refuses an overlap, and an overlapping manifest is refused |
| The hash of the whole | 1: a forged hash is refused |
| The base | 1: a manifest for another base is refused |
| The hash of a part | 1: a manifest is refused after the candidate has changed |

**The real case.** `--print-manifest` was run on the change that had caused all this, `6c14975b..origin/main` with 623,458 bytes. It was split into six parts, each small enough for one packet, and the manifest was written (hash of the whole `45121cb24664…`): the references and `SKILL.md` of `skill-extraction-workflow`; its scripts; the ten other skills; `specs/` in two groups; the root with `.github`. `skill-extraction-workflow` alone has 222,995 bytes, so it had to be split. Before, this change could land only as eight pull requests.

## Tests

| Layer | Plan | Command | Why |
| --- | --- | --- | --- |
| Script suite | add and run, failing first | `bash skills/skill-extraction-workflow/scripts/test_review_ledger_binding.sh` (since removed) | One case for each way in which the new path refuses |
| Integration | run | `make test` (`test-repo-gates`, `test-regressions-fast`, `test-code-review`) | The check runs in CI, and in the small throwaway repositories of its own test suite, which `make test` includes |
| Heavy suites, which only CI runs | run | `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | `make test` does not include them |
| Privacy and structure | run | `python3 scripts/check-public-sanitization.py .`, `python3 scripts/check-spec-references.py` | A new folder in `specs/`, and shared documents change |
| Real case | run | `--print-manifest` on `6c14975b..origin/main` | This diff had caused the round |
| End to end, rendering, manual | not applicable | none | Nothing is rendered, and there is nothing to test by hand |

## Risk and boundaries

- **Risk tags:** `shared-gate` and `release-ops`, because a required CI check accepts something new.
- **Security:** the posture did not change. Evidence is still supplied by the caller, which was an accepted gap, and there is no new trust boundary and no new place where untrusted input ends up. The challenge still had to look for ways around the check.
- **Required:** this plan; tests that fail first, the five mutations and the real case; `make test` and the heavy suites; one review and one challenge bound to the final diff, with a closeout ledger; all of CI green. The pull request then waits, and the user decides on the merge.
- **Reasons to stop and ask first:** none. There was only one workable solution, and it can be undone.
- **Command line:** two new options. `--print-manifest` prints JSON, indented by two spaces, to stdout. `--partition PATH [PATH…]` can be repeated and works only together with it; one without the other ends with exit code 2. Diagnostics go to stderr. The existing output words `review_ledger_binding_ok`, `review_ledger_binding_failed`, `review_ledger_binding_error` and `review_ledger_binding_no_change` did not change. A pass says "as N partitions" and names the ledger for each part on its own line. No interaction, color or terminal is needed.
- **How the work was done:** by one agent, because it was one script and one suite, with nothing to split. The rules of `python-service-dev` and `testing-strategy` applied.

### Owners

| Skill or file | Result | What changed, or why nothing did |
| --- | --- | --- |
| `skill-extraction-workflow` | changed | the script, its suite, two references and the register rows |
| `.github/workflows/ci.yml` | changed | the comment tells the two cases apart |
| `code-review` | unchanged | it already defined, correctly, how a review is split. The steps for landing went into the document that owns the ledger, so that no rule has two owners |
| `product-rd-workflow` | unchanged | the round followed its shared-gate classification, which had no gap |
| `testing-strategy` | unchanged | the mutations followed its existing rules |
| `platform-release-engineering` | unchanged | promotions work as before, only without the split into several pull requests |

No outside source was used: this was a gap in the repository's own check, and nothing is claimed about the state of the art.

## Reviews

Every fix was held back until after the challenge.

- **[Review](evidence/ledger-round1-review.json)** by `codex` on candidate `1fcd7cd4…`: two findings, both P2, the lowest grade. Paths with wildcards were not refused, and with a narrower `--paths` the parts could cover more than the change.
- **[Challenge](evidence/ledger-round2-challenge.json)** on the same candidate, trying to get accepted through the manifest: one P2, the wildcards again, found independently.
- **Both points were fixed**, each with a case that failed first. The fixes changed the candidate, so by the rules one more challenge was due, on the version that would land.
- **[That challenge](evidence/ledger-round3-succession-challenge.json)** passed on `8c67681a…` with no findings. The [ledger](evidence/closeout.json) ended as `ready_for_human_decision`: the last review had passed, nothing was open, and the user could decide on the merge.
