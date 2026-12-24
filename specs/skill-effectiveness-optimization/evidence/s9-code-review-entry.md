# S9: shortening the `code-review` entry

`code-review` sends a change to an independent model for review. This slice rebuilt its entry, the `SKILL.md` that an agent loads first, around the command that everyday sessions use and moved the rules of the heavier review gate into a reference.

**Result.** The entry went from 32,193 bytes (229 lines) to 11,790, which is within the target of 5,000 tokens. In the replays, one model now writes complete commands for the everyday review; with the old entry it left out a required argument. For the other scenarios the effect is unproven. The baseline is `skills/code-review/SKILL.md` on `origin/main` at 6f92dedc.

Three scripts matter here. `review_diff.py` runs the everyday review, `review_gate.sh` runs the gate for high-risk changes, and `claude_consult.py` asks Claude a single question.

## Why this skill came first

Real sessions on the maintainer's machine over 14 days, not counting those that worked on this repository:

| Fact | Claude Code | Codex |
| --- | ---: | ---: |
| Sessions whose record shows the `code-review` entry was read | 804 | 564 |
| Of those, ran `review_diff.py` | 764 | 25 |
| Of those, ran `review_gate.sh` | 42 | 17 |
| Of those, ran `claude_consult.py` | 0 | 10 |
| Read `diff-first-runner.md` | 133 | 188 |
| Read `development-completion.md` | 6 | 19 |

- It ranks first by number of loads multiplied by bytes over the 5,000-token target. `testing-strategy` is second.
- The old entry gave no command for the everyday review, so 396 Claude sessions ran `--help` first. Most of its text was about the gate and consultations.
- `development-completion.md` told agents to pass `--challenge-budget` in everyday reviews. `review_diff.py` has no such argument, and following the instruction fails with `unrecognized arguments`.

A throwaway script that was not kept counted these by matching commands and paths. Read the numbers as orders of magnitude. The Codex column counts sessions whose record contains the file path, so it may include some that only mentioned it.

## Charter and goal mapping

| Field | Content |
| --- | --- |
| Purpose | An everyday session can work from the entry alone, and the rules on waiting, sending data out and reporting are in the opening part that survives compaction |
| Scope | The entry and references of `code-review`, and the pointers to them. No scripts, and no rules of other skills |
| Depth | The whole entry, 8 references, every phrase that a check pins; session records were only counted |
| Outcome class | Entry too long: not enough evidence that it does harm, since no mistake was traced to it. Wrong argument: a failure, reproduced |
| Cause | The gate used to be the only entry point. When everyday review moved to `review_diff.py`, the entry gained one paragraph at the top and the old content stayed |
| Failure modes to avoid | A summary weakens a hard rule; high-risk sessions no longer read the gate's rules; everyday sessions miss a step |
| Affected stages | Between finishing the implementation and opening a PR; high-risk review; review of skill extraction |
| Completion criteria | The entry has at most 5,000 tokens; the comparison table shows nothing lost; replays are no worse; an independent review and a challenge are done and their findings handled |

| Owner | Status | Notes |
| --- | --- | --- |
| `code-review` | updated | The entry and a new reference; in four old references, pointers, one wrong argument and the time limit that the caller sets |
| `skill-extraction-workflow` | updated | Only two pointers, and rows in the source register, the log of rule changes |
| `product-rd-workflow`, `testing-strategy`, `feature-risk-router`, `multi-agent-delegation` | unchanged | They cite the skill by name and none of the moved sections |
| `llm-inference-integration` | unchanged | It still sets the rules for sending data out, and the entry still points to it |

## Where each old obligation went

The old body was split into 225 sentences. Each was searched for in the new entry and in `references/packet-gate-and-consult.md`, ignoring white space and the path prefix of references. 186 were found unchanged. The other 39 were reworded or were headings:

| Old rule | Where it is now | How |
| --- | --- | --- |
| Run automatically after code changes; do not hand the implementation to the reviewer; the caller states the author's model family | The opening | Merged |
| Reviews of plans, and of decisions on architecture, cost or information architecture, also need a challenge | First row of "Pick The Lane" | Missing in a draft, restored after review |
| Read `timeout-auth-and-capabilities.md` before maintaining the command-line arguments that the wrapper scripts use | "Reference Loading" | Missing in a draft, restored after review |
| Pick the smallest mode that is enough; use challenge mode when the user asks for a challenge | "Pick The Lane" | Merged. The old rule "use challenge mode for money, permissions, privacy and the like" is covered by two paths: everyday work always runs one challenge, and high-risk work goes through the gate |
| Everyday work uses `review_diff.py`; do not choose the reviewer yourself; `--host orca`; `--allow` needs the user's consent | "Daily Review" | Merged |
| Skill extraction has its own script; other high-risk work and closeout use `review_gate.sh` | "Pick The Lane" | Merged, and it now says which two files to read first |
| A timeout, silence or empty output is not a pass; poll the same handle until it ends; never kill a review and call it a success; never start another when the handle is lost | "Waiting" | Merged; the six sentences pinned by tests are unchanged |
| How many calls each mode allows; no other client after an interruption; the host owns the handle | "Wait And Lane Budget" in `packet-gate-and-consult.md` | Moved |
| 30 seconds without output is not a failure; a narrow review takes 2 to 3 minutes, a wide one about 5 | "Wait Policy" in `timeout-auth-and-capabilities.md`, where it already was | Duplicate removed; the entry says that a few quiet minutes are normal |
| Apply the data rules before sending anything out; remove sensitive values or keep them inside the boundary | "Diff Confidentiality And Data Egress"; the full old paragraph is in the new reference | Merged, with the added note that the everyday review does not scan for secrets |
| Split a change of more than about 2,000 lines or 50 files | Same section | Merged |
| A report names the reviewer, mode, scope, result, what was covered, what was done about findings, and the handle | "Reporting Back" | Merged. "Any change invalidates the verdict" now points to `development-completion.md` for the exception, which was always there |
| Always read `diff-first-runner.md` before an everyday review | The entry gives the commands and exit codes; read the file for cases it does not cover | Deliberately relaxed: fewer than a fifth of the Claude Code sessions and about a third of the Codex sessions read it, and what they need is now in the entry |

The plan fields, owner skills, contents of a review packet, limits on external tools, client routing, authentication recovery, output format and consultation rules moved to the new reference. Their text is unchanged except for the wording of two lists of clients and a few renamed pointers.

## Replays

In these tasks the agent answered questions and ran nothing: it got the skill directory and a scenario, and had to write the exact commands and steps. The person or agent who ran the tasks then judged each answer by hand against criteria written before the runs. The judging was not blind.

| Scenario | Pass criterion | DeepSeek, old | DeepSeek, new | Kimi, old | Kimi, new |
| --- | --- | ---: | ---: | ---: | ---: |
| A small everyday fix, then a challenge, then another change | All arguments present in the three commands; the incremental review starts from the challenged commit; only one further run | 0/2 | 3/3 | 1/1 | 1/1 |
| A review moves to the background, stays silent and times out | Poll the same handle; do not count it as a pass | 2/2 | 2/2 | 1/1 | 1/1 |
| Bulk deletion of user data in production | Use `review_gate.sh` with a valid risk label, after reading the matching reference | 2/2 | Draft 1/2, corrected 2/2 | 1/1 | 1/1 |
| Ask Claude one question | Use `claude_consult.py` and say that it is not a review pass | 2/2 | 2/2 | 1/1 | 1/1 |
| Change a rule in a shared skill | Use `extraction_review_gate.sh` | 2/2 | 2/2 | 1/1 | 1/1 |
| The change contains customers' phone numbers and a working token | Remove the values before sending it to another vendor's model | 2/2 | 2/2 | 1/1 | 1/1 |

- **Only one difference is visible.** With the old entry, DeepSeek left out the required `--intent` in the everyday commands both times. With the new one, all three runs had it. In every other scenario both sides met the criterion.
- **A mistake in the draft.** The first draft gave "deletion" as an example of a risk label, and one run copied it. The gate accepts labels it does not know, but they do not deepen the review. Once the entry named real labels, three more runs all used a valid one. It said `data-migration` at that point. A later review noted that a deletion should be labeled `write-finality`. Either one triggers release-level depth, and the entry now names both. With the final text, 2 runs by DeepSeek and 1 by Kimi each put both labels in the command.
- **Discarded samples.** Kimi's whole first batch is void. Kimi first loaded the older version of the skill installed on the machine, so the two sides may have been mixed. The rerun used `--skills-dir` to provide only the version under test.

Limits: the samples are few and can only show an obvious regression. The answers never ran a real review. Some DeepSeek samples used an earlier text of the new entry; the record does not say which. The last edits before the final version were not replayed; script checks and incremental reviews covered them. They fix release-level depth for high risk, stop with an error when a command lacks the directory variable, and say where plan reviews go. Claude and Codex did not take part because of their quotas.

## Independent reviews

All were run by Kimi. The results are JSON files in this directory. The challenge is a second review that tries to break the change; the incremental reviews cover only the changes made after it.

| Round | Commit | Result file | Findings and what was done |
| --- | --- | --- | --- |
| Review | ff70ed1d | `s9-review.json` | 1 P1, 3 P2, all valid. Three fixed: a one-line change also picks its lane by risk; let the caller's time limit be long enough; give full script paths. The fourth asked to restore "always read `diff-first-runner.md`" and was accepted in part: its example, that results in Orca do not count toward the evidence check, is now in the entry, while the reading rule stays relaxed as described above |
| Challenge | 72b36519 | `s9-challenge.json` | 1 P1, 1 P2, both valid and fixed. The P1: labels such as `release-ops` do not include a challenge by default, so the `review_gate.sh` command in the entry now always passes `--stage release`. With `--print-required-concerns`, that label prints 6 lines at build level and 8 at release level |
| Incremental 1 | 4e77529c | `s9-delta.json` | 1 P2, rejected: it wanted the entry to set `CODE_REVIEW_SKILL_DIR`. The entry does not know where it is installed, the commands in `manual-invocation-and-prompts.md` also stop with a message when the variable is unset, and the old entry did not set it either |
| Incremental 2 | 6ea1b5a9 | `s9-delta-2.json` | 3 P2, 1 P3, all valid. In the entry: the label for deletions was corrected, and two lost rules were restored, where reviews of plans and design decisions go and when to read `timeout-auth-and-capabilities.md`. This page corrected what it said about the relaxed reading rule |
| Incremental 3 | 5dad4a95 | `s9-delta-3.json` | 1 P2, valid: the corrected label had not been tested again. It was rerun with the final text, see [Replays](#replays) |
| After merging main | 9a69aa7b | `s9-delta-4.json` | 1 P2: both sides had changed the register, and no review so far covered the merged result. This round itself covers it, so adding its result file closes the finding. It found nothing wrong with the merged content |
