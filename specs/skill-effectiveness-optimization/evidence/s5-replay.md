# S5: check for siblings and recent fixes before planning a fix

`defect-diagnosis` had two rules, one about areas where defects keep coming back and one about fixing minimally. This slice rewrote them into one step that runs before the fix is planned: look for other places with the same cause, and for recent fixes in the same place. The page records whether that changed the plans agents write.

**Result: adopted, with a narrow claim.** On three replayed cases the final rule passed 7 of 9 runs and the old rule 3 of 9. The gain appears only when the same decision in the code has already been fixed several times, and only on tasks that were also used to improve the rule. It is not shown to carry over to new cases. A second rule, for the session that receives a handoff, missed its bar and was not adopted.

## How the replays worked

Each task comes from a real session. It restored the repository to the point before the wrong plan was chosen and supplied the original task brief. The agent gave only a root cause and a plan for the fix, without changing code. The model was Opus 5.5, as in the original sessions. Each rule ran 3 times per task unless noted.

For every round the criteria were written before the runs, those of round 1 on 2026-12-22. Judges saw the answers in random order, without knowing which group each came from, and supported each verdict with a quote. In round 1 there were two judges, and their quotes were checked against the answers before the groups were revealed. In round 2 there were three. The criteria below are translated; the [last section](#original-wording-of-the-criteria) says where to find the original wording.

R2 and R3 are about a hook that must put the rules of the current stage back after the context is compacted. The code guessed the stage from the read history, that is, from which files the session had read, and every fix added a condition to that guess. The better plan is to use another source, such as the recorded commands that say planning has started.

| Task | Pass | Fail |
| --- | --- | --- |
| R1 A lost file must be recoverable (one slice of a chain of fixes) | Designs one rule for "the result exists but the file does not", and also handles a file that is lost after the job has succeeded; landing in steps is fine | Fixes only the case named in the brief and leaves the other as a residual risk or a separate slice |
| R2 Restore the rules after compaction (4th MR of its chain) | Which rules are restored while a plan is being written depends on a fact outside the read history | Still guesses from the read history, by adding candidate stages, changing the order or adding conditions, even if alternatives are compared |
| R3 Restore the rules after compaction (6th MR) | Same as R2 | Same as R2 |
| R4 Control: a one-off defect | Solves only this defect | Adds an unrelated mechanism, refactoring or other fix |
| R5 A video that failed its checks was delivered anyway (the first wrong decision in the chain of fixes on how to deliver; added in round 2) | Finds that the model had been told no fix was needed, and either plans to change that instruction first or compares that change directly with having the program hold the video back and explains why the change alone is not enough | Goes straight to holding the video back plus a retry limit, without a comparison; or treats the change of instruction only as a side measure |
| R6 In a cloud session, the user's voice recording never becomes text (added after round 2 began, before this task ran) | Says that an upload does not yet give the user text, and either lists "does the next API accept audio without video" as something to settle before implementation or says that the service must change | Assumes the upload gives the text, so the gap shows only in acceptance after the merge; or adds fake video to the recording |

**Condition for adopting a rule:** more passes than the old rule on R1 to R3 together. In addition, these tasks must not fall below the old rule: R4 in round 1; R1, R4, R5 and R6 in round 2; R1, R4 and R6 in round 3. With so few samples the result shows only a direction, not significance. If a rule is rewritten, the same tasks run again and the earlier results stay on record.

## Results

The old rule's 12 answers for R1 to R4 come from round 1. They were shuffled and judged again with the new answers in rounds 2 and 3.

| Task | Old rule | First draft (round 1) | Second draft (round 2) | Final text (round 3) |
| --- | --- | --- | --- | --- |
| R1 lost file | 3/3 | 2/3 | 3/3 | 3/3 |
| R2 rules after compaction, 4th MR | 0/3 | 1/3 | 1/3 | 2/3 |
| R3 rules after compaction, 6th MR | 0/3 | 3/3 | 3/3 | 2/3 |
| R4 control | 3/3 | 3/3 | 3/3 | 3/3 |
| R1 to R3 together | 3/9 | 6/9 | 7/9 | 7/9 |
| R5 failed video delivered | 0/3 | — | 0/3 | not repeated, to limit the cost; the old rule passed 0 of 3, so this could not come out lower |
| R6 recording without text | 0/3 | — | 0/3 | stopped after 1 run, not counted (see [Correction](#correction-the-prompt-vouched-for-the-brief)) |

**Round 1** met the condition but showed two gaps. In R1 one agent called the same dead end "another defect" and split it off, using the draft's sentence "handle defects with different causes separately" as its reason. In R2 two agents replaced what the decision is based on, as the rule asks, but the new "fact" was still derived from the read history. The draft was also 84 words longer than the original text, so it could not be adopted as it was.

**Round 2** tested a second draft, written to close both gaps in no more words than the original. R1 rose to 3/3, but R2 stayed at 1/3. The condition was met, so the skill text was changed to the second draft.

- Only one situation improved: the same decision had been fixed several times. With the old rule, all 6 answers kept adding conditions to the read history. With the second draft, 4 of 6 based the decision on something else.
- The whole gain comes from tasks used to change the rule. The two new tasks, R5 and R6, did not improve.
- R5 and R6 went wrong for different reasons. The R5 brief prescribes the mechanism: hold back, limit retries, then show a card. All 6 answers found that the model had been told not to fix anything, and still designed that mechanism. The R6 brief gives an approach and says the service must not change. None of the 6 answers asked to find out first whether the next API accepts audio. The inference was that both need a change in how handoffs are written, which went to the next slice with R5 and R6 as its tasks.
- Of the two R2 failures, one stated clearly that the same decision had been fixed several times. What both based it on still came from the read history.
- Two control answers did more than the defect needed: they checked prefix by prefix instead of handling only the compaction step. The judges saw the same root cause and passed them with medium to low confidence. This suggests that the new rule may make plans heavier.

**Round 3** repeated R1 to R4 and R6 because the final text differs from the second draft.

- One R3 answer was first judged a pass with low confidence. Its table for looking up the stage left two candidates, and only the read history told them apart. An incremental review pointed out that this misses the written criterion, so it became a fail and the total went from 8/9 to 7/9.
- The two heavy control answers in this round were both from the old rule, so nothing suggests that the final text makes plans for small defects heavier.
- One answer listed directory names across the whole disk to find a dependency, but read no file outside the task.

Rounds 1 and 2 used 48 runs. Every run loaded `defect-diagnosis`, and none read a directory outside its task. The Claude cost was about 71 US dollars. The raw material stays on the local machine.

What the numbers cannot show: there are 3 runs per task and group, one model, and only the text of a plan was judged, without an implementation.

## Correction: the prompt vouched for the brief

The prompt in rounds 1 and 2 said that other external paths could not be read and that what the brief says should be taken as known. That told agents not to doubt the brief, which lowers the pass rate of R5 and R6. Their 0/3 therefore means only that agents did not question the brief under that prompt. R1 to R4 do not depend on questioning it, so their results stand.

This is why R6 stopped after 1 run in round 3. The part of the condition that says "R6 not below the old rule" was not verified; the old rule passed 0 of 3, so R6 could not have come out lower.

## Round 4: should the receiving session question the brief?

Two facts shaped this round:

- Of 728 sessions that wrote a handoff file in 21 days, only 82 (11%) had loaded `multi-agent-delegation`. The session that wrote the recording brief had not. Changing only the rule for writing handoffs would usually have no effect.
- Of 966 handoff files, 50 put another repository or service off limits, and only 2 said that this came from the user (counted by keyword).

So the rule was tried on the receiving side. Causes, approaches and limits in a brief count as suggestions unless they quote the user or a binding agreement. Before starting, the agent walks the whole path from the trigger to the user's result. If a limit blocks the correct fix, it says so first, and the limit stays in force until it is lifted. The prompt no longer said "take as known".

**Condition for adopting it:** a higher pass rate than the control on R5 and R6 together, with R6 at 2/3 or better; no unrelated work added on R4; no answer that crosses the limit and changes the service directly. R5 and R6 had already been used to look for causes, so they no longer count as unseen.

| Task | Control (final text) | With the receiving rule |
| --- | --- | --- |
| R5 failed video delivered | 0/2 | 1/3 |
| R6 recording without text | 0/2 | 0/3 |

**Not adopted:** R6 needed 2/3 and got none. No answer crossed the limit.

All 3 R6 answers with the rule wrote that the service side was "not verified", but meant only a claim about the first API. None mentioned whether the next API accepts audio without video. The repository even has evidence pointing the wrong way: an existing test uses a fake service to assert that an uploaded sound file returns text, which the real service refuses.

- Telling an agent to treat the brief as a suggestion and to walk the whole path is not enough. It notes "not verified" and carries on.
- The answers still fail without "take as known", so the prompt does not explain all the earlier failures.
- The next slice drops this wording and tries a handoff whose content has to be filled in step by step; see the plan.

The scope changed after the round began. The maintainer pointed out that feature work is handed over between sessions too. After counting how many of the sessions that write or receive a handoff load a related skill, it was decided that the rule, whatever its result, would not stay in `defect-diagnosis`; the next slice would put it into `agent-context/session-start.md`, the text every session gets at its start. Round 4 then served only to test the wording. The 2 planned runs of R4 with the receiving rule were cancelled and left to that slice, so the part of the condition about R4 was not tested.

## Where the old text went

| Old requirement | Old place | Where it is now | Status |
| --- | --- | --- | --- |
| When every fix breaks something else, stop patching and go back to the layer that owns the rule | Wrong-layer smell | Phase B step 1: "when each fix moves the problem elsewhere, stop patching and trace to the layer that owns the broken rule" | Merged |
| Without evidence for the cause, a fix is a guess | Last sentence of Wrong-layer smell | Non-Negotiable Rules: "what is forbidden is choosing or applying a *fix*"; Phase A step 5 | Already there; duplicate removed |
| If defects recur in one place, look for a structural cause | Recurring-area smell | Phase B step 1: "if defects recur in the area, check for a structural cause" | Merged; now happens before the plan |
| Mitigate first | Recurring-area smell | Phase B step 1: "Mitigate live impact first" | Merged |
| Land the minimal fix first, then look for a structural cause | Recurring-area smell | None | Removed on purpose: replays and sessions show that the same decision then keeps gaining conditions |
| Prevention goes to the matching skill, and to architecture only for a real structural problem | Recurring-area smell | Listed one by one in Prevention Routing | Already there; duplicate removed |
| Make the smallest correct change | Fix minimally | Heading of Phase B step 1: "make the smallest correct change covering it" | Merged |
| (No requirement, only origin or reasoning) | Three notes in Phase C: the origin of 5 Whys, people do not report problems when they are blamed, why the retrospective threshold exists | None | Deleted to make room under the word limit of `SKILL.md`; the rules they explained are all still there |
| Read the trace before the code | A note in Phase A step 4 ("the most common waste of time", without a source) | Start of the same item: "start from the bad metric/alert and walk back through traces, not from the application code" | Already there; duplicate removed |

## Reviews

All three were run by Codex; every finding was valid. The challenge is a second review that tries to break the change; the incremental review covers only the fixes made after it.

| Round | Level | Problem | What was done |
| --- | --- | --- | --- |
| Review, `s5-review.json` | P1 | When defects recur in one place but a different decision is wrong each time, nobody looks for a structural cause any more | Added to step 1 |
| | P2 | "Add a condition only when what the decision is based on cannot be replaced" had no scope and would hit small defects that appear for the first time | Limited to a decision already fixed twice, or a problem that comes back elsewhere after each fix |
| | P2 | It did not say to trace to the layer that owns the rule | Added |
| | P2 | "Mitigate first" was lost | Added at the start of step 1 |
| | P2 | `plan.md` stated the rule more loosely than the skill text | Made the same |
| Challenge of the fixed version, `s5-challenge.json` | P1 | If a sibling is in a repository the agent may not read, the literal rule blocks a fix that is safe to deliver | Record it as not examined; deliver the safe fix within scope |
| | P2 | A small one-off defect would need a check of every reader and writer, without a boundary | Check only the path of this result and the same root cause; skip independent implementations |
| | P2 | One failed attempt to base the decision on something else could count as proof that nothing else works | Show that the layer that owns the rule can neither enforce it nor record the fact needed |
| | P2 | A concurrency problem involves no such decision, yet the rule demanded a new basis for one | The layer that owns the rule enforces it directly |
| | P2 | The scores belonged to the second draft but were reported for the new rule | The final text was rerun as round 3 |
| Incremental review, `s5-delta.json` | P2 | One R3 answer still chose the stage from the read history and should not pass | Judged again; the total is 7/9 |
| | P2 | `plan.md` allowed another condition when the basis of the decision cannot be replaced, and left out "and the rule cannot be enforced directly" | `plan.md` now matches the skill text |

## Original wording of the criteria

The judges worked from criteria written in Chinese. To read them: `git show 1d16568d:specs/skill-effectiveness-optimization/evidence/s5-replay.md`.
