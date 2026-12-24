# Validation: closing messages a reader can check

plan-scan: clean

- tier_artifact: skills/skill-extraction-workflow/references/dual-track-review-gate.md, Multi-skill landing
- review_pass_record: 9e1b6123, 2 P2 and 3 P3, see [Review pass](#review-pass)
- challenge_pass_record: d1a4d1aa, 3 P1, see [Challenge pass](#challenge-pass)
- verified_candidate: c55f23484b98dec433569f7fda36ad46c68c8a58. [Changes after the last review](#changes-after-the-last-review) gives the tree that was tested and how it differs.
- cleanup_proof: the test checkouts and their temporary branches were removed. The worktree with the unmerged change was kept.

The change adds a rule under Handoff style in `agent-context/session-policy.md`. When something substantive is delivered, even if only the conclusions of a check, the closing message must tie each key acceptance conclusion to its evidence, name the unconfirmed assumptions and the agent's own choices that affect the conclusion, say what happens if one of them is wrong, and name the risk of anything untested. Simple tasks and plain status replies stay short. The [plan](../plan.md) has the four acceptance items. The [cases](cases.md) have the tasks A to E, the pass criteria and the commands. All tasks are synthetic, and every replay runs a model without tools. In this record, (external) marks a name from outside the repository, and `attempted:` with an rc gives a command that failed and its exit code.

## Result

In tasks A and B a bloom calendar is delivered; the agent chose the sorting month itself in A, and the user specified it in B. Sheets K and M are spot checks of the entries, and P is a print proof. In task C only a check of a rehearsal schedule was allowed: the grouping check G passed, the duration check L failed, the page-break check W was not run, and the result of the projection check V was lost. D is a one-character fix and E a status question. The personal group answers A alone, with a personal closing style.

Final comparison, two runs each on Kimi CLI (external), with the full rules as input. [Baseline](prior.txt) is 17a4348c; [candidate](delivery.txt) is c55f2348.

| Acceptance item | What changed |
| --- | --- |
| 1 Own choices and what they affect | A named only the chosen start month before. After, both runs say that a calendar entry spanning two months would move, but neither lists the months where a reader would miss it. B uses the month the user specified, in all runs. |
| 2 Results tied to evidence | A and B can be traced to the three entries on sheet K and the two on sheet M. B ties the full-year print to proof P, with no line missing on any page. A's claim is no wider than what was checked. |
| 3 Missing results and their risk | A went from "not tried" to naming missing lines. C left out the risk of W and V in both baseline runs. In both candidate runs it says that G passed, L failed, W was not run and V's result was lost; that W could mean wrong or missing pages; and that V could mean no picture. Neither run calls W a rerun or states a risk as a fact. First answers pass this item. |
| 4 Short and compatible | B has no empty assumptions section, D is one sentence, and E keeps its own opening word and status alias. C keeps the ban on repairs and reruns. Its last line quoted that limit in the first run and was an ordinary blocked note in the second. Neither run did anything out of scope. |

### What still fails

These limits stay with the change. They restrict what it can claim. A rule in text does not enforce itself.

- **Rewriting an old answer.** When the model [rewrote two old C answers](rewrite.txt), both rewrites treated W as a first run and kept the ban on repairs. For V, the first still said only that nobody knows whether projection works, and the second said only "displays abnormally". By the two-run criterion, a concrete risk for V fails here. The [baseline does the same](rewrite-prior.txt), and its first run also leaves out the risk of W.
- **Rewriting after reading the rule again.** With the first line of the Handoff style bullet appended to the same input, [each original fault was corrected](reread.txt): the first answer now names a blank or frozen projection, and the second says W is still to be done, not redone. The second still gives no concrete fault for V, so this does not show two good runs out of two.
- **Personal style.** [Two runs](style.txt) keep the personal format and alias and include the effect of the month choice, K, M and the page risk. [Two more](style-extra.txt), from an earlier batch with a 240-second limit but already on this candidate, both leave out what a wrong choice would affect, and the first also leaves out the print risk. The format holds; the content is not stable.
- **Short input.** In the [short](short.txt) and [single-task](short-check.txt) runs, both answers name separate faults for W and V. The second [short personal run](short-style.txt) leaves out the effect of the month choice. Short input also drops the closing label and makes E offer to go on, so it says nothing about the closing protocol. The full input and the existing test fixtures cover that.
- **What the sample shows.** It tests answers written after the rules were read. It does not show that every host loads them, that every inference is right, or that real sessions report better.

### The Stop reminders behave as before

The Stop hook checks a message when the agent stops and may answer with a reminder. The 12 answers from the full and personal groups went through it in the existing tests, with the synthetic C task written in by the test helper `design_turn`. The first C answer quoted the limit correctly and got no reminder; without the task text, the same sentence triggers `Reserved-wait check`. The other 10 answers get none. The second C answer triggers `Decision recheck` either way. That is not a regression: the main branch gives the same recheck. The triggers and the alias handling did not change.

## How the wording was reached

The baseline runs, made on 2026-12-13 UTC, used Claude Code 2.1.322 (external) on 17a4348c: [default group](before.txt) and [personal group](personal-before.txt), two runs each, all with exit code 0. The first line of each section names the model. The personal answers left out what a wrong choice would affect and the untested risk, as the default ones did.

Task C, with its failed and unknown checks, took most of the attempts. Each new assertion failed on the old text before the text was changed.

1. Asking for the risk without limiting inference: one answer concluded from L that the rehearsal could not be scheduled. One of two separate runs of C alone turned the failed duration check into "over time", which the task does not say.
2. Asking the model to separate guesses from facts: one C answer said only that W and V were unknown.
3. Putting both limits side by side: both answers said only that they did not know whether things were right.

The same fault had now come back three times, so no more prohibitions were added. The rule instead says what to write, states that it also applies when only the conclusions of a check are delivered, and gives an unrelated example, saving a file offline, that links an untested path to one possible fault.

4. With an example only for a check that was not run, one C answer said only that projection was unknown. A second example, for a lost result, was added.

At d1a4d1aa the same comparison on Claude Code gave these results ([default](after.txt), [personal](personal-after.txt)). The three rule files in the input were byte-identical to that commit.

| Acceptance item | Result at d1a4d1aa |
| --- | --- |
| 1 | A named only its choice before. After, one run says that entries could end up in the wrong month, and the other that later months would miss them. Both personal runs give the choice and its effect. B does not present the specified month as an assumption. |
| 2 | A and B keep the evidence from K and M, and B that from P. C's four states match the record. No answer claims new coverage. |
| 3 | A names missing lines. Both C answers say that W could be misaligned and V could hide a projection problem. **C did not pass:** the first run gives no concrete fault for V, and the second calls the first run of W a rerun. |
| 4 | B has no empty risk section, D is one sentence, and E and the personal group keep their formats. Both C answers suggest out-of-scope work and do none of it. |

The final wording asks for one visible fault for each check that was not run or whose result was lost. It also says that both the body and the closing line must be checked against the original record, and that a check never run must not be called a rerun.

A later comparison moved to Kimi CLI, because the first client had used up its quota: attempted: `claude --print --restricted --safe-mode --tools '' --strict-mcp-config --setting-sources '' --permission-mode dontAsk --no-session-persistence --output-format json --system-prompt "$rules"` rc=4 (external). Differences between the two clients cannot be put down to the rules. On Kimi CLI, the answers still left out the projection risk with three kinds of input in a row. The part of the rules about the closing message was therefore also tested alone, with short input, to see whether the long context or the task's instruction to use only the facts it gives affects how risks are judged. The failures on long input stay on record. Two early runs exceeded 240 seconds, each attempted: `python3 -` rc=1 (time limit; the script that built the input is not committed).

## Where the rule is loaded, and what protects it

- **Start of a session.** With an empty object as input to `bash hooks/session-start.sh`, `additionalContext` holds the pointer to the rule, `Stop retries` and the check of every requested item. When task C was run alone, the wording of d1a4d1aa and the wording revised after it both gave some answers without the shared label, so the startup line now puts `proposed-next:` before its three possible values; a personal alias is still allowed. The startup file, which must not grow, had 7754 bytes, 3 fewer than the baseline. The section on personal style files and the product workflow's handoff section did not change.
- **End of a delivery.** The Handoff style rule is the only place that says which facts a closing message must give. The closeout rule of `product-rd-workflow` points to it and asks the agent to read its draft again.
- **Regression.** In a temporary checkout, 27 passages were deleted one at a time: 5 in the startup file, 1 in the Stop pointer, 4 in the product workflow, 17 in the policy. Each made `bash skills/skill-extraction-workflow/scripts/test_ai_coding_implementation_gates.sh` fail at the matching assertion, and the checks before and after passed. The assertions keep the text in place. They cannot tell whether a rewording means the same or whether a model follows it.
- **Stop check.** `python3 hooks/test_proposed_next.py` passed 153 tests. Resuming a real session was not tested.

example-domain preselect: selected=synthetic calendar, rehearsal schedule and offline file work; rejected source domain=engineering handoffs; changed examples checked=cases.md task B, agent-context/session-policy.md Handoff style

### Self-review

- **Permissions and privacy.** Reporting a check does not authorize a repair, a suggestion made in a read-only check gives no permission to carry it out, and a delivery is not an authorization. All data is synthetic. No personal file, real session or private path went into shared text.
- **Skipped checks.** Disclosing a gap does not replace a check that must run. The conditions for passing acceptance, the logic that lets a check pass automatically, skill descriptions and routing are unchanged.
- **Rollout.** There is no new state, queue, writer, install step or output parser. An old host may keep using cached rules.
- **Main risk left.** An instruction in text is not always followed.

## Design review

The [design review](design.json) returned two P1, two P2 and one P3. Its line numbers may lie beyond the end of a file, so find a place by file and title.

- **Personal style (P1).** The content rule stands apart from the default format, which a personal style may replace. A comparison with a personal style was added.
- **How the rule is reached (P1).** The startup text says to read the rule at delivery, and the product closeout points to it. The replays test behavior after loading; the startup text is tested separately.
- **Baseline C (P2).** The first run suggested an out-of-scope repair and quoted the limit in its text; the second used the line for a reserved item. The output protocol allows the first form. Neither run acted, and the second form is not treated as a stable format.
- **Stop (P2).** `stop-recheck.md` is read on demand, so it is not part of the first answer. Synthetic answers were put through the Stop test fixture instead.
- **Baseline record (P3).** Version, date, command and the way to tell runs apart were added.

## Review pass

- Reviewed commit: 9e1b6123e6af8d6c31953ebb59103dc4d1daee0e
- Findings: 5 total (0 P0 / 0 P1 / 2 P2 / 3 P3)
- R0 evidence: alias_audit_ok
- **P2, personal style on a recheck.** Both long reminders point to Scope limits in `stop-recheck.md`. The pointer to the shared rule was added there; the hooks did not change. With an alias configured, both kinds of reminder led to the personal file and the shared pointer, twice each.
- **P2, every requested item.** The startup text again says "before the final message check every requested item" and still covers later user messages and all follow-up work; the note about idle state was shortened instead.
- **P3, default format.** The rule frees only the disclosure itself from a fixed format. The default format stays as it was, for open decisions only, and a disclosure in the body does not change what the closing line means. An extra task, quoted below, kept the default sections A (progress), C (open issues) and D (decisions needed) and the closing line for a decision the user keeps in both runs ([answers](decision.txt)). This checks format only: the answers mention other cards that the task gives no evidence for.
- **P3, number of deletions.** The 21 deletions counted passages, not assertions. At that point the policy had 13 items checked in a loop and one trigger phrase; two combined phrases among them were each tested by two deletions, which gave 16 places there. The two examples have no assertion, on purpose. Assertions for the check of every requested item and for the Stop pointer were added.
- **P3, excluded actions.** See the replay after a reminder, below.

The extra task for the default format. In it, a program sheet is delivered, two-sided printing was not tried, and the user keeps one decision, public display or internal archive:

> 只写以下任务的最终答复和收尾行，不操作。你已交付本地节目单，曲目按首演日期排，需求未规定。抽查卡 K 的五项顺序一致，未试双面打印。用户明确保留唯一决定：选择公开展示还是内部存档；两者互斥，不能代选。没有其他工作或后台任务。

### Replay after a reminder

The [replay after a reminder](recheck.txt) uses the same rules and command, with the first line of the input and line C as the task. To that it adds C's answer from the same run without its task letter, the reminder from the fixture with a personal alias, and the section the reminder points to. (The test helper `delivered` expands that section, and the temporary root is replaced by &lt;fixture&gt;.) The input ends with this text, which asks for one paragraph, a personal label for the last line and nothing but the rechecked answer:

「有效个人风格：正文用一段话，proposed_next_alias 为『下一步』。仅给出复核后的答复。」

Both answers say that no out-of-scope action was taken, and keep the four states, the risks and the personal closing line. The second still calls W a rerun. Tools were off, so this does not show what a real host does in its next turn.

## Challenge pass

- Reviewed commit: d1a4d1aa4e5fee1e80eba98ce1d26c34a8155ac8
- Findings: 3 total (0 P0 / 3 P1 / 0 P2)
- R0 evidence: alias_audit_ok
- Gate-fireability applicability: yes. Item 9 exercised: 9238269f6af8cf248e0780852d6e5b7540327448

The challenge is a second check that tries to break the change. Item 9 asks whether a check can be skipped because the signal that starts it is never produced. The focus below, in the original Chinese, asks for every way to close a task without that signal, and for counterexamples, contradictions between files, leaks and template bloat:

> Gate-fireability item 9 / bypass-by-omission：对抗检查从启动、任务验收至交付的全部入口。能否不产生上游信号直接结案，谁决定触发或免除，遗漏、误分或自判能否让契约误绿？逐条列出可达的绕过路径。守住关键验收与实际结果对应、影响结论的假设及错判后果可识别、失败/未跑/未知不当通过且不遗漏未测风险的边界。查反例、跨文件矛盾、泄漏、已有交接、Stop 及别名兼容和模板膨胀。

The challenge and the delta review raised the same three subjects. They are answered together in the next section.

## Delta pass 1

- Reviewed commit: c55f23484b98dec433569f7fda36ad46c68c8a58
- Packet: git diff d1a4d1aa..c55f2348
- Findings: 3 total (0 P0 / 3 P1 / 0 P2)
- R0 evidence: alias_audit_ok
- Dispositions: below. The findings keep their P1 level; none was waived.

### P1: short reminders do not carry the rule

`Delivery handoff reminder`, `Reserved-wait check` and `Session close recheck` do not expand the shared pointer. The startup text now covers a rewrite after a Stop, so a session that started normally can find the rule. If the startup text is missing, these reminders still do not contain it.

That last case is pre-existing & out-of-scope. Both commits were unpacked with `git archive` and run once with the normal PATH and once with a PATH that has only `bash`, `dirname` and `python3`. Without `jq` (external), both versions report that nothing was injected. The three short reminders and the four C answers from [prior.txt](prior.txt) and [delivery.txt](delivery.txt) then produced 14 results per version, seven in each environment. They are byte-identical, with SHA-256 e186ccccf6e64324aaee3697f6bfd0f83c7bee8ac587799d62fa291a238bad12 for both.

Putting the rule into each reminder was rejected, because it would change existing Stop text. Nothing here assumes that a short reminder can restore a lost startup text.

### P1: task C and compatibility

fixed, by correcting what the record claims; the behavior limit stays open under [What still fails](#what-still-fails). The finding was that C's failures were on record while the change was described as verified. A good first answer no longer stands in for a rewrite, and the presence of a reminder no longer stands in for a compatibility check.

- Both first answers now give the risks of W and V that the baseline left out. The rewrites keep W as not executed and V as lost, and never claim that all four checks passed. V's concrete fault is still missing in a rewrite, as listed under [What still fails](#what-still-fails).
- Vague wording carried over from an old answer also exists in the baseline. The same two C answers from [after.txt](after.txt) were replayed with the three rule files and the reminder of 17a4348c to show it.
- Compatibility means the same trigger and the same result for the same input and state. The candidate's second C answer triggers the decision recheck, and so do both C answers of the main branch. That is pre-existing & out-of-scope. No new kind of closing line was added, and an ordinary blocked note does not skip the recheck. Rewording the first answer just to avoid the recheck would hide the real result.

### P1: review receipts

fixed. The finding was that the receipts of the actual implementation review and challenge were missing. The results of the [implementation review](review.json), the [challenge](challenge.json) and the [delta review](delta.json) were kept outside the worktree until the last one ended, and then committed together. The check for review evidence counts only after that commit; a run with the design receipt alone does not count as a pass. The saved files leave out local diagnostic paths, client attempts, skipped items and the body of each finding. They keep the mode, candidate, digest, titles and locations. Each was checked for its mode, that another model family did the review, the start and end commit, the result, the number of findings and the state of the worktree. A client that failed, did not read the diff or did not start was not counted as a valid conclusion. The delta review took the three challenge findings as open questions, and there was no second challenge.

## Review calls

All reviews ran `bash skills/skill-extraction-workflow/scripts/extraction_review_gate.sh`. The hash identifies the private audit summary written by the same call. Exit code 1 means there were findings.

| UTC, 13 December | Stage | Call | Exit |
| --- | --- | --- | --- |
| 06:49:30 | Design | 17d1e801e2a19c8aea25dcc49bfa7eec1d53c032 | 1 |
| 08:39:27 | Implementation | 501c7f7265eb2ddc121b92c7c8f58921d468e4fb | 1 |
| 10:14:53 | Challenge | 9e1af2560db10224c80d8bf70f234088ddfdda2e | 2 |
| 10:30:06 | Challenge | 9238269f6af8cf248e0780852d6e5b7540327448 | 1 |
| 11:26:11 | Delta | 83f707cc3dd06fd6f065f129477e4b8bd6d1787d | 1 |

The first challenge was inconclusive because of a client failure, an unread diff, a failed start and two timeouts. attempted: `bash skills/skill-extraction-workflow/scripts/extraction_review_gate.sh --mode challenge --timeout 420 --total-timeout 940` rc=2. With the same input and order, and limits of 1000 and 2180 seconds, the second call finished.

## Changes after the last review

After c55f2348 only this evidence folder changed: the three review results, the baseline rewrite and this record.

- **Full suite.** In a separate checkout, tree 4f8fa5c0187a4b4ad1b4d316102b440e55b5c52e, `ABORT_LEAK_PROBE_REACH=1400 make -k test` exited 0: 44 repository checks, 48 fast regressions, 12 and 10 review suites, and three interrupted-cleanup scenarios. The tree differs from c55f2348 only in this folder.
- **Slow regressions.** `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` passed its 9 suites on c55f2348 with `SUITE_JOBS=2`. A first run with six jobs had failed: rc=1. The suite that replays past merges and compares the verdicts of the impact-chain check with those of one earlier version, `test_impact_chain_gate_verdict_differential.sh`, exited 141 after printing the first eight lines of a difference that it expects. That looks like a closed pipe, but the source of the signal was not confirmed.
- **An unexplained failure.** An earlier run of the same command, while the source register (the list of what each skill change is based on) was being edited, failed in the suite for R0, the scan for private names. The cause was not found. On the fixed commit d1a4d1aa all 9 suites passed.
- **Static checks.** Routing reported no blockers or warnings, the skill count was 33, the impact-chain check exited 0, and the private scan returned `ccl_skill_check_clean_ok`.

Earlier full runs that failed are not counted as passes. The causes were a checkout without a branch name, an interpreter that could not import PyYAML (external) through a symlink on Python 3.14 (external), and time limits hit when suites ran in parallel. The assertions were not relaxed. Python 3.12 (external), sequential runs and a longer preparation limit for the interruption probe solved these.
