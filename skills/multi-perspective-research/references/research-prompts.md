# Prompt templates for multi-perspective research

Four templates, one per step. `[TOPIC]` is the research topic and `[ROLE]` is the user's role or position. Fill the templates in, and have them answered, in the user's language.

An agent can work through them itself, which is recommended because it can combine them with real retrieval. They can also be given to any LLM as standalone prompts. **A standalone prompt leaves no tool call record to check, so every finding must be labelled `ungrounded` and the output is always delivered as an exploratory draft.** Follow the evidence rules in `SKILL.md` while you work: what a simulated perspective says is a hypothesis, and load-bearing conclusions must really be verified.

## 1. Perspectives

```text
I want to research [TOPIC]. Analyze it from five different expert perspectives:

1. Practitioner: works with [TOPIC] every day. What do academics miss? Which practical constraints are always overlooked?
2. Researcher: has studied this field for years. What does the peer-reviewed evidence actually show? Where does it contradict popular belief?
3. Skeptic: thinks the mainstream view is wrong. What is the strongest counterargument? What evidence do supporters deliberately avoid?
4. Follower of interests: tracks money and incentives. Who profits from the current narrative? Which incentives shape the direction of research or public opinion?
5. Historian: has seen similar patterns before. What historical precedents exist? What does the way they turned out tell us?

For each perspective, give three things:
- Its core position (2 sentences)
- The strongest evidence for that position
- One thing that only this perspective would tell me and the others would not
```

You may replace perspectives to suit the topic (a regulator, an end user, a competitor, a security researcher and so on). The test is that the replacement must give an answer that is **different** from the others.

## 2. Contradiction map

```text
Based on the five perspectives above, draw a contradiction map:

1. Which perspectives make claims that conflict directly? List each conflict with the specific claims on both sides.
2. Which perspective has the strongest evidence? Which has the weakest? Why?
3. Which one question, once answered, would resolve the largest contradiction?
4. What do all perspectives agree on? (If even opponents confirm it, it is probably true.)
5. What does no perspective mention? (The blind spot of the whole field, often the most valuable finding.)
```

## 3. Synthesis brief

```text
Combine the five perspectives and the contradiction map into one research brief:

1. One-paragraph summary: brief a decision maker who has only 60 seconds, but needs nuance rather than headlines, on [TOPIC]. (Light mode: do not frame it as a briefing for a decision maker. Make it an exploratory overview and open with "Not analyzed: contradiction map and self-review skipped".)
2. Key findings (at most 5; ranked by reliability only when all four steps have run, unranked in light mode): mark each with the perspectives that support it and those that question it.
3. Hidden connection: one non-obvious link that appears only when all perspectives are read together.
4. (Only when all four steps have run) Actionable recommendation: based on all the evidence, what specific thing should [ROLE] do differently?
5. Frontier question: which one question, once answered, would change our overall understanding of [TOPIC]?
```

When light mode (steps 1 and 3 only) uses this template, **delete item 4**. Turn item 2 into an unranked list of findings **without the "supports/questions" marks**, because both the ranking and the marks of conflict between perspectives depend on the contradiction map of step 2. Open the output with "Not analyzed (contradiction map and self-review skipped); exploratory draft". Actionable recommendations, load-bearing conclusions, reliability rankings and marks of conflict between perspectives may appear only in a complete deliverable that has run steps 2 and 4 and includes a list of items still to be verified.

## 4. Self-review (peer review)

```text
Review the brief above by the standards of a strict referee:

1. Give each key finding a confidence level (high/medium/low) and explain how strong the evidence behind it is.
2. What is the weakest link in the whole brief?
3. Is any perspective over-represented, so that it skews the conclusion?
4. Is a sixth perspective missing that should have been included? Whose?
5. Which conclusions currently rest only on reasoning, with no source that can be checked? List each one as the list for human verification.
```

## Usage notes

- For a quick overview, run only steps 1 and 3. Deliver the output only as an exploratory overview with `grounded`/`ungrounded` labels; it must not contain actionable recommendations, load-bearing conclusions or a reliability ranking. To support an important decision, run all four steps, and close the list of items to verify from step 4 with real retrieval or first-hand sources before anyone acts.
- When the agent can search, do real retrieval for each perspective in step 1 before answering, which moves conclusions from `ungrounded` to `grounded`.
- For the origin of the method and a full implementation, see `github.com/stanford-oval/storm` (MIT), as a reference for the method. If you really want to run that third-party system, which makes its own searches and LLM calls, go through the team's usual third-party code review and sandbox authorization. Do not run it directly by default.
