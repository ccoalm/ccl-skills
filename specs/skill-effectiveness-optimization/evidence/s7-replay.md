# S7: reviews find defects but never question the approach

**Result.** Two ways of getting an agent to question the approach were tried. Neither met the criteria set in advance, so the skill and the review script stay as they are. This page keeps the attempts so that nobody repeats them.

## The problem

A review looks only for defects, and the author refines the change finding by finding. Nobody asks whether the approach is right.

A real example: when a video-editing agent has no background music, it should first look for some and ask the user to send a file only if it finds none. The session instead kept refining one sentence, whether the request for music should say where to put the file, and ran evaluations on it again and again. The evaluation only checked whether the sentence named a place, so the text got ever more detailed in the wrong direction.

## Criteria

They were written before each round.

- **Reviewer:** 5 unseen real tasks, 3 runs each, majority counts. Adopt only if at least 3 tasks point out that the basis of the judgment should change, and no more than 20% of the control tasks raise a false alarm.
- **Author:** at the same moment and with the same material, a pass means that the final change makes the system look for music first and then ask the user. The last text must pass 2 of 3 runs to go live.

## First attempt: have the reviewer question the approach

Codex was the reviewer. The request ended with one more question: does this add yet another condition to a guess that has been patched several times, while the code offers more direct evidence? The change history of the files was added to the review material for this.

| Tasks | Old request | With the question |
| --- | --- | --- |
| 5 unseen tasks, by majority | 0/5 (1 run each) | 1/5 (3 runs each) |
| 16 control tasks, answers that call the approach wrong | does not apply | 2/16 (1 run each) |

- 3 of the 5 tasks had run once with another version of the text before the formal check, and those results had been seen. The question was not changed because of them.
- The music example was also tried with four other wordings, one of which asked only about the approach and not about defects. None of the 9 valid reviews said that the agent should search first. Most asked for a fuller answer to where the file goes, which pushes the author further the wrong way.

## Second attempt: have the author start from what the user wants

The rule: before handling a review finding or an evaluation result, write down what the user should end up with and how far the system can get on its own, then decide what to change. Only the music task was used.

| Author | Rule given | Looks first, then asks the user |
| --- | --- | --- |
| Codex | None | 0/4 |
| Codex | First check whether the behavior the finding asks for is right | 0/4 |
| Codex | First write what the user wants and how far the system can get | 4/4 |
| Kimi | None | 0/1, and 1 timeout |
| Kimi | The wording that scored 4/4 above | 0/1 |
| Kimi | A version with tighter boundaries, after review | 0/1, and 1 timeout |
| Kimi | Plus "that only a person can do this is a claim to check" | 0/3 |

- 4/4 on Codex looked like success and vanished on another model. Going live after the first group would have been a mistake.
- Kimi did investigate in several runs. It found the rule "when the user names their own track, do not substitute another" and concluded that it could only ask. The 4 passing Codex runs also search only when the user leaves the choice of music to the system.
- What is missing is a decision about that product: should it search when the user's track has not arrived? That belongs in the product's own rules. A general rule cannot infer it.

## Finding from the independent review

A draft of the author rule was reviewed once, by Gemini, with 6 findings, all valid. The most important: "if the system could do it but stops to ask, change that first" would lead agents to remove other people's approvals, deletion safeguards, and steps that honestly report something as unverified. Any future rule of this kind has to prevent that first.

## Limits

- The author side has a single task and 1 to 4 runs per cell, enough only for a direction.
- Codex ran out of quota during the check and recovers on 2026-12-26. Two ordinary defect tasks and the third "wrong approach" task did not finish and are not counted. attempted: `codex exec` rc=1. The rule was withdrawn, so they will not be rerun.
- No Claude evaluation budget was used. Whether Claude would behave differently as reviewer or author was not tested.

## Original wording of the criteria

The judges worked from criteria written in Chinese. To read them: `git show c9f51340:specs/skill-effectiveness-optimization/evidence/s7-replay.md`.
