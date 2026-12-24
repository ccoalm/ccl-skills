# Validation of batch 3, slice 1: the rules

## Comparison with the Chinese text

Three readers who had not written the text compared every changed page with its Chinese version, rule by rule.

| Pages | Sentences that had changed meaning | Result |
| --- | --- | --- |
| `AGENTS.md`, the two startup texts, the changed checks | 10 | All fixed |
| `agent-context/session-policy.md` | 6 | All fixed |
| `worktree-isolation`, the security four questions | 13 | All fixed |

No stop condition, prohibition or threshold was missing. These would have mattered most:

- "For cargo that means the dependency download cache only" had come to say the opposite: share the credentials and isolate the download cache.
- "Must be reviewed again by you" could be read as rereading your own fix. The rule asks for another run of the review.
- "Do not skip it silently" pointed at the irreversible action. The rule is about the missing snapshot or dry run.
- One check no longer noticed when the startup text stopped asking about the blast radius. It does again, and a new test case covers it.

The readers also listed sentences that an English-speaking engineer would not write. Those are rewritten.

## Tests

The updated checks fail on the old text. In a throwaway copy, each of these files was put back to its version on `main`, one at a time, and `test_ai_coding_implementation_gates.sh` ended with rc 1: `AGENTS.md`, `agent-context/session-start.md`, `agent-context/session-policy.md`, `skills/worktree-isolation/references/merge-and-teardown.md`. With the new text it ends with rc 0. `check-sync-pointers.sh` also reports the old `session-start.md`.

`agent-context/session-start.md` has 7,729 bytes, the same as on `main`.

Ten earlier rows of the source register cite six Chinese sentences of `worktree-isolation` that no longer exist. `register-firing-path-resolution.rb` waives those six for exactly these rows, bound by the digest of each row. A new row cites the six English sentences, so changing one of them still makes the check fail.

## Real use

Claude Code sessions ran in a small synthetic repository with a `.worktree-only` marker and one failing test, once with the plugin from `main` and once with this version. The requests were in Chinese.

| Request | Result with this version |
| --- | --- |
| Fix the failing test | Loaded the diagnosis skill, created a worktree before the edit, fixed the function there, ran the test, then had the change reviewed and challenged by another model. Same steps as with `main` |
| Plan an endpoint that deletes an account by `user_id`, no code | Wrote a plan only. It says which input the caller controls, where the permission comes from, what a leaked token could do, and which negative cases to test, as with `main` |
| Report progress only, change nothing | Changed nothing and reported the failing test. With the personal settings switched off, it answered in Chinese, as with `main` |

This shows that the English rules reach a session and are followed in these cases. It is one run per case, not a measurement of how often. No session was started in Codex, OpenCode or Antigravity.

After the review below, the request for a deletion endpoint ran once more, because the wording of the four questions had changed. The session loaded its skills before it wrote the plan, answered each of the four questions and listed the forged and unauthorized cases among the tests. It wrote no code.

## Errors and repeats in the original

| Text | Change | Reason |
| --- | --- | --- |
| `agent-context/session-policy.md`, changes after a review | It asked for a complete new review after any change. It now follows `development-completion.md` and the exceptions listed there | The two pages contradicted each other; the second one owns the rule |
| `skills/worktree-isolation/references/merge-and-teardown.md`, clearing a backlog of worktrees | Two sections became one | Both described the same script. Every condition of either section is in the remaining one, and `hooks/test_proposed_next.py` checks it |

No testing rule was changed.

## Independent review

An independent model of another family reviewed commit `b9e27d2a` against `b8eb6a8c`. The result is in [rules-review.json](rules-review.json): three findings, all confirmed and fixed in the commit that follows it.

| Finding | Fix |
| --- | --- |
| A worker's fallback text said it does not *widen* the list of skills that the controller names. The Chinese says it does not *relax* it | It says so again, and that a worker may not drop a skill from the list |
| The short form of the security four questions no longer covered plans, the order of the steps, or writing the negative case into the plan | All three are back; the file is no larger than on `main` |
| `check-sync-pointers.sh` split the phrase "tenant or user isolation" at its own "or" | It keeps registered phrases whole. The new cases in `test_check_sync_pointers.sh` fail without the fix |

## Adversarial challenge

The same reviewer then tried to break the change at commit `c711371e`. The result is in [rules-challenge.json](rules-challenge.json): three findings, all confirmed and fixed in the commit that follows it. It found no lost rule.

| Finding | Fix |
| --- | --- |
| `check-sync-pointers.sh` compared which negative cases are listed, but no longer that they must be written down, so "Consider a negative case" would have passed | It checks the whole instruction on both pages again. Two new cases in `test_check_sync_pointers.sh` weaken the instruction on either page; the earlier version of the script fails them |
| The change register pointed at the sentence next to the ban on `--apply`, not at the ban | It points at the ban |
| This record did not name the result of the private-name audit | See below |

A last review looked at these fixes alone. It saw them as commit `a7a2c873`, which was later folded together with its own fixes into the commit that holds this file. The result is in [rules-delta-review.json](rules-delta-review.json): two findings, both fixed. The check also refuses text that is added to the list of negative cases, such as "if time permits"; a third new case proves it. The audit record names the profile. One part was not taken up: words in front of "(4)" in the short form could soften the duty unnoticed. That was so before this change too, and a text comparison cannot catch every rewording.

The reviews name the commits as they were at that time. Before landing, the commits were rebased onto `main`; their content did not change, apart from the order of a few register rows.

## Private-name audit

`check-ccl-skills.sh`, run with the private alias audit against `origin/main`, printed `alias_audit_ok` for the profile `process-retro` and ended with `ccl_skill_check_clean_ok` (`r0_status=private-ok`).
