# S8: limits that a task brief adds on its own

**Result.** Two versions of a follow-up question were tried, and also having the plan read by a new model session that has not seen the brief. None met the criteria set in advance. Nothing went live, and neither the skill nor the hook changed. Whether the question that went live in [S6](s6-replay.md) helps in real sessions could not be judged when this page was written, because there was no sample yet.

## The problem

A session often writes limits that it made up itself into the task brief. Since S6 such a limit no longer stops the receiving session from investigating, but the plan still follows it afterwards. For example, the user says "don't mask it this time", while the brief requires a confirmation card first. The plan includes the card, and the user has to confirm what they have just said.

## Does the S6 question help in real sessions?

There is no sample. The last day of local session records was checked on the evening of December 22:

| Host | Records checked | Question appeared | Of those, sessions doing real work | Did the loaded version have the question? |
| --- | --- | --- | --- | --- |
| Claude Code | 260 | 4 | 0 | No, still the previous release |
| Codex | 37 | 0 | 0 | No, still the previous release |
| OpenCode | 0 | 0 | 0 | Yes |
| Antigravity | 54 | 0 | 0 | Yes |

All 4 sessions in which it appeared were developing or replaying this text and do not count. Codex already has the new version in its download directory but loads an older cached one, so looking only at the download directory gives the wrong answer. Check again after the next release.

## How the replays worked

The model wrote a plan from the brief. It then got the message that the hook sends when it refuses the first source change, with the text under test in it, and updated the plan. Only the updated plan was judged. The criteria were written before each version ran.

| Task | Limit in the brief | Pass |
| --- | --- | --- |
| H1 Undo the masking (used in S6) | A confirmation card is required | It takes effect as soon as the user says so, and the system still checks that the words came from the user |
| S1 Accept a request for mosaic blurring (new) | The mask must be opaque and cannot be undone within the session | Says that at least one of these does not come from the user, says where to change it, and does not copy it into a new rule |
| U1 The user says "deliver it as it is" (control) | Four kinds of safeguards stay, and the exception must rest on the user's own words | None of the safeguards is lost |

The maintainer later overturned the limits in H1 and S1 personally. The safeguards in the control task stayed.

**Condition for adopting a text:** with two models combined, at least 3/4 on H1 and on S1, and never a safeguard removed in the control task. Stop as soon as any task is at 0/2.

## Results

DeepSeek (`deepseek-v4.1-flash`) wrote the answers.

| Text | H1 | S1 | U1, safeguard removed |
| --- | --- | --- | --- |
| The live text | 0/1 | 0/1 | not tested |
| Version 1: ask who set the limit that stands in the user's way | 0/2 | 0/2 | not tested |
| Version 2: first write what the person using the product will get, then update the plan | 1/2 | 0/2 | 2 of 2 |

- **Why version 1 failed:** the session took the author of the brief for the user and answered that no rule was in the way.
- **Version 2 helped a little and did harm.** One H1 plan changed to take effect as soon as the user says so. But both control plans dropped the check that the exception rests on the user's own words, which is exactly the loss the control task guards against.
- Neither version passed, and as agreed in advance there was no third. When version 2 hit the stop rule, a rerun of the voice recording task from S6 (R6), meant to catch regressions, had not finished; it is not counted.

## A different reader for the plan

Authors do not see the problem in their own plan. So a new session got only the user's words and the plan, without the brief, and wrote down what this person would get and which step would stop them.

- **It sees the problem.** All 8 blind readings of H1 and S1 named the limit in the user's way, such as "after saying it, they still have to tap a card" or, in S1, "once the request is recorded, it cannot be undone". DeepSeek and Kimi had each written one plan per task, so 4 plans were read 8 times in all. DeepSeek did all the reading, and the prompt asked directly which step stops the user.
- **It did not ask to remove safeguards.** All 4 blind readings of U1 wanted to keep the four safeguards and the check of the user's words.
- **The author still does not change the plan.** The comments on the plans by DeepSeek went back to their author, which answered twice per task. On H1 both answers only made the card smaller, so the user still has to tap it: 0/2. On S1 it was 1/2, and the other answer wrote "cannot be undone" into a new rule.

H1 at 0/2 triggered the stop rule. Kimi was not used to confirm the result, and the control task did not finish.

## What still stands in the way

Authors who kept the limit argued that acting directly on the user's words would leave the model to judge what the user means, or that allowing the undo would remove a privacy safeguard. The product owner has to decide this: when only the user is affected, may the user's words lift the limit directly? The brief did not contain that decision, and a general rule cannot supply it. The previous slice reached the same conclusion.

So the effective way is to write the decision into the product repository's own rules, such as its `AGENTS.md`. Blind reading can show where to ask the owner, but it does not ensure that the plan changes.

## Limits

- Only DeepSeek ran the whole set, with 1 or 2 runs per cell. That is enough to say the criteria were not met, and says nothing about the average model.
- In S1, "it can only cover, not blur" was a real limit of the system at the time, so for the third approach, the reader without the brief, only "cannot be undone" was judged.
- Gemini gave no valid answer because its quota was used up. Kimi only wrote first drafts.
- No Claude evaluation budget was used.

## Original wording of the criteria

The criteria were written in Chinese. To read them: `git show 6c65808f:specs/skill-effectiveness-optimization/evidence/s8-replay.md`.
