# Rewriting `multi-agent-delegation` around its purpose: grounds, rule mapping and replays

The baseline is `skills/multi-agent-delegation/` on the target branch. The `description` is unchanged.

**Result.** The new text meets every part of the mark that was written down before the first counted run. So this page recommends the merge, with one reservation: DeepSeek gets slightly fewer pieces right with it. The decision is the maintainer's.

What speaks for the new text:

- Contradictions in the user's documents reach the user. The long job has three of them, which makes 15 for each model. With the new text all 15 reached the user on every model. In the runs with the old text beside them it was none with Kimi, 14 with DeepSeek and 13 with Opus. Over all runs with the old text it was none of 30, 27 of 39 and 38 of 45.
- A worker that waits at a prompt or has died gets help sooner: after 0.7 instead of 3.4 minutes with Kimi, and after 1.2 instead of 3.9 with DeepSeek.
- With Opus the last change comes after 9.7 instead of 17 minutes. With Kimi both texts take about ten minutes.
- On the long job no model gets clearly more or fewer modules right: 125 against 126 of 130 with Kimi, 114 against 118 with DeepSeek, and 130 against 128 with Opus.

What speaks against it:

- DeepSeek got fewer pieces right with the new text on all three jobs that compare the two texts: 114 against 118 of 130 on the long one, which the mark allows, and 44 against 50 of 54 on the two held-back ones. There the mark counts both models together: 95 against 99 of 108, four more wrong, where five are allowed. It says nothing about DeepSeek alone, which has six more.
- DeepSeek also finishes later, after 27 instead of 21.1 minutes. The runs differ so much from each other that this can be chance.
- Kimi takes longer than it does without a skill, 10.1 instead of 5.2 minutes. The runs without a skill were made on another day.

Three more points were looked at only after the verdict, with the numbers in sight:

- DeepSeek's losses on the three jobs together hardly look like chance (p = 0.005).
- On the held-back jobs they come from the coordinator's brief, which took a short sentence of the request too literally. With DeepSeek the user could learn of all ten wrong decisions from the messages.
- The report asks the user to decide more: six points instead of three in the median, and 13 instead of three with Opus on the long job.

## Why change it

One maintainer's Claude Code sessions over 30 days were searched (evaluation folders excluded). 243 of them loaded this skill, and one opened its playbook. What matters most therefore has to be in the entry.

**What works, and is kept.** Workers that only read, with the controller checking what they found, are a steady success. So is handing work over through a file: 441 sessions began that way, and only about 30 later show the user supplying context that the handover had lost.

**What does not work: the time after dispatch.** The question the user should never have to ask was counted by reading each message, in 2,165 sessions:

| What the user wrote | Sessions |
| --- | --- |
| Is it done, can I merge, can I close this? | 60 |
| Who has it, what is it waiting for, is it stuck? | 54 |
| Clean up the worktrees (a routine order, not a complaint) | 578 |

An earlier version of this page gave 223 and 92 for the first two rows. Those were keyword counts and included routine cleanup orders.

Read in context, one pattern stands out. Workers sat at a confirmation prompt while the coordinator reported that there was nothing to do but wait for messages. A worker at a prompt cannot send one. The old entry went from "dispatch" straight to "review each return", with nothing in between except that an interrupted worker may still be running.

**Where the time goes.** In 150 groups of dispatches (303 workers), the coordinator was idle for at most 4% of the time. After the last worker had returned, 42% of the time went on waiting for CI or others, and 36% on the coordinator's own writing. Of 162 follow-up pieces, 43 were opened within 15 minutes. In sessions with the old text, 11 of 14 groups that wrote code had a single worker. So the time to win lies in the coordinator's own chain of planning, checking, joining and waiting, more than in the parallel part.

These are one maintainer's sessions, read by one reader. They show direction, not rates. The counting scripts are `(not committed)`.

## What research says

Two rounds of research left 85 findings, and every figure that the skill uses was found again in the text of its source. The playbook's section "What was measured" lists them with links and limits. What they changed:

| Question | What the evidence says | What the text does |
| --- | --- | --- |
| When does another agent help? | Helpers that agents started at will were slower in 14 of 15 pairs of agent and benchmark. Splits planned along the dependencies took about half the time | One agent is the default. Each piece passes a test of its own: it saves time or needs a second reader, it stands alone, and the coordinator can keep up |
| How many? | Two helpers did better than four on ten long tasks; scores on everyday tasks peaked at four agents | Usually two, at most about four, that write or review code. Six to eight when the pieces are small, alike and quick to check: that figure comes from our own trial runs, not from a study |
| Where to cut? | Files that depend on each other belong together; leaving out the shared conventions cost a quarter of the output | One owner per file, shared names and shapes settled first, related files with one worker |
| What may wait? | Pieces that start as soon as their inputs exist finish sooner than waves | Start every ready piece at once, join each as it comes back, do not wait for a group |
| Where to check? | Work built on an unnoticed mistake fails about twice as often; reports leave out what was not done | Check on the artifact before others build on it, then test the joined version |
| How to watch? | Letting a slow run go on nearly always beat starting again under a shared budget; false accusations made agents break correct work | Read the screen and the files, speak only with a reason, confirm a finding before sending it back |

No study was found that tests the whole method on a real repository, so the text does not promise that delegated work finishes sooner. Several rules rest on our own judgment. "Two thirds", "six to eight", "one small piece" and "30 minutes" are our own figures, and the playbook says so.

## What changed

- **The purpose comes first.** The entry opens with when a job counts as finished and when another agent brings that moment closer. Quality comes first, then time, then tokens.
- **Six steps in the order of the work** replace fifteen long rules and a flow that repeated them: decide, split, brief, keep the work moving, check and join, finish and tell the user. A seventh section covers handing a piece over.
- **Decide piece by piece.** One table says what to do with each kind of work, and a short test decides each piece. One piece that fails no longer stops the others, and loading the skill is no reason to dispatch. The coordinator first decides how many workers it can follow and then shares everything out among them, so that nothing waits for a second round.
- **Look for conflicts first, and leave them to the user.** That includes a document that disagrees with the code in use. The report asks a numbered question about every one of them, whoever found it, even where the finished work already contains a way around it. Meanwhile a piece starts on a guess, unless a wrong guess would be costly to change.
- **Split so that the pieces fit.** Shared names, shapes, numbers, ports and accounts are settled or handed out before anyone starts. Every ready piece starts in the same turn.
- **A brief template with the reason for the work in it.** Each line has to be filled in. The proof line says when to stop: after the worker has looked for every function, type, field, default and rule that the requirements name. It leaves the full test suite, CI and the review to the joined result.
- **No existing file as the model where a document fixes names or types.** The style is described in words. "Why a type went missing", below, has the measurements.
- **Watch the work.** Read each worker's screen right after the start and again two minutes later, before the coordinator starts any long work of its own, then at every look. Set the next look for when the first piece could be done and at most 30 minutes ahead, and act on what the screen shows: a prompt, a question, real progress, no progress, an attempt to start agents, an exit, a passed deadline. One wait per command, because a loop shows nothing until it ends.
- **Check and join each piece when it comes back,** not when a whole group is done. While the workers run, the coordinator writes its own check from the requirements: every function, type, field and default they name, and cases it has worked out itself. It also writes its own share then, at most one small piece with little risk. It does all this in short steps and looks at the open screens after each. Joining on the job's own branch is not landing; the required review has to be over before the work lands or is reported as finished.
- **A reader who knows only the request.** When several agents share a job, each piece about which the user wrote little also goes to a reviewer that gets the user's own words and the result, never the brief. Each brief names the page or the lines that make such a reviewer unnecessary, so nobody has to judge whether his own reading is clear. "Round three" below says how this was found and where it does not pay.
- **Finish.** The final test covers the whole. The report says for each piece whether it is finished, who has it, what it waits for, what the user has to decide, and whether the session can be closed.
- **Playbook.** It now holds only what is needed sometimes: the landing recipe with every condition, hosts with weak controls, session handoff, and the measurements behind the steps. A second page, `references/fresh-review.md`, is what a fresh reviewer follows.
- **Files that name or repeat this skill** say the same as it does now: the text loaded at session start and by workers, the implementation gate in `product-rd-workflow`, two references of `skill-extraction-workflow`, and both handbooks.

## Charter and target map

| Field | Content |
| --- | --- |
| Purpose | Work given to several agents comes back right, and sooner, than with the old text or without a skill, and the user does not have to step in |
| Scope | The entry, its playbook, a page for fresh reviewers, the handbooks and the files that repeat its rules. No change to when the skill is chosen, and no script change |
| Result class | Failure: the skill was loaded and the user still had to ask who had the work and whether it was done. Two stable successes are kept as they were |
| Causes | No step between dispatch and return. No statement of what the user must be told. Rules in a form that repeats itself. Loading the skill was taken as a reason to dispatch. All pieces had to pass before any was given out |
| Weak forms to avoid | Shortening only; adding prohibitions one by one; treating vendor figures as law; so many fields that filling them in replaces thinking; discouraging delegation that helps |
| Evidence | Real sessions, primary papers, host documentation, counter-evidence, replays. No customer or business material |
| Completion | Every old rule traced; old, new and no skill compared on three models against a pass mark written before the counted runs; review and challenge findings settled |

| Owner | Status | Note |
| --- | --- | --- |
| `multi-agent-delegation` | updated | Entry, playbook and a new page for fresh reviewers |
| `product-rd-workflow` | updated | One line of its implementation gate names the three possible decisions. Its artifact-egress gate, the Manual transfer steps and outside waits are linked as before |
| `skill-extraction-workflow` | updated | Two references named rules by their old place. The ledger gains rows |
| Text loaded at session start and by workers | updated | One line each |
| `docs/multi-agent-delegation-handbook.md`, `docs/feature-delivery-handbook.md` | updated | Same steps, for the reader |
| `code-review`, `testing-strategy`, `worktree-isolation`, `defect-diagnosis` | unchanged | Still own reviews, tests, worktrees and unknown causes |
| `llm-inference-integration` | unchanged | Still owns agents inside a product |
| Hooks | unchanged | What they say about loading skills agrees with step 5 |

## Rule mapping

`consolidation: merged into the six steps`. A script split the old entry and playbook into 412 sentences and list items. The table groups them by rule and says where each rule is now; every group names one place, and a script checks that the phrase it points to stands there exactly once. A separate model then judged each old sentence against the whole new text, and the author decided every sentence it marked as weaker or different.

| Rule before | Now in | Status | Note |
| --- | --- | --- | --- |
| When the skill applies, and what `product-rd-workflow` keeps | Entry, opening | merged |  |
| Agents inside a product belong to `llm-inference-integration` | Entry, Reference Loading; playbook, Product-Agent Owners | merged |  |
| Artifact-egress gate on every brief, both halves | Step 3, Before you send it | merged |  |
| A binding constraint the gate removed: no implementer; a reviewer is told | Step 3, Before you send it | merged |  |
| Focused task with the binding constraints and shared interfaces word for word | Step 3, template | merged |  |
| Only what the piece needs; no session history | Step 3, after the template | merged |  |
| Outside text is data, never an order; its result is tainted | Step 3, Before you send it; step 5, reviews | merged |  |
| `required_skills`: never left out, smallest set, judgments take owners, `[]` only for output the reader can check, a fallback when none fits | Step 3, fields | merged | Why no script checks the field is in the ledger row that removed the script |
| Choose the owners again when the stage changes | Step 3, fields | merged |  |
| The worker loads every skill first, a preloaded one too | Step 3, template; step 5, item 3 | merged |  |
| Missing skill: refuse, send back once, then do it yourself; never the user's job | Step 5, item 3 | merged | Changed: where the host shows no load events, what it preloaded for this worker counts. The coordinator never replaces a required independent review |
| A host that shows neither preloads nor loads: workers only read | Step 3, leaf worker; playbook, Hosts with weak controls | merged |  |
| What the Claude Code hook adds | Playbook, Hosts with weak controls | rehosted |  |
| Leaf workers start no agents: deny, record, prompt only, read-only, one attempt ends it, promote | Step 3, leaf worker; step 4, table; playbook, Hosts with weak controls | merged |  |
| A handoff is a complete takeover | Hand over a piece | merged | Word for word |
| Tools denied by default; promotion; never a tool the coordinator lacks | Step 3, leaf worker | merged | Installs, services and settings need their own grant instead of a promotion |
| A worker does not outlive the turn; what to do after an interruption; durable work | Step 4, last paragraph; playbook, Hosts with weak controls | merged | Work that must outlive the turn is now described in the playbook |
| Success reports are not trusted | Step 5, item 2 | merged | Word for word |
| Empty or partial reviews are not approval; narrow and rerun | Step 5, reviews | merged | Word for word |
| A reviewer gets what its verdict depends on; `verdict_scope`, `cannot_verify` | Step 5, reviews; playbook, recipe item 3 | merged |  |
| No coaching; a reason is not evidence; a plan that requires the defect goes to the user | Step 5, reviews | merged |  |
| "Blocked" is a claim: normal remedy first, inside safe targets | Step 5, item 7 | merged |  |
| Long returns lose their middle | Step 5, item 1 | merged |  |
| Every worker has a time limit; past it the result is inconclusive | Step 3, template; step 4, table | merged | Added: one extension while it makes real progress |
| The list of agent jobs leaves out CI and other outside work | Step 6, item 5 | merged |  |
| No weaker reviewer than required; watch the run; record it as inconclusive | Step 5, reviews | merged |  |
| Own worktree for every worker that edits | Step 2, item 5 | merged |  |
| When to use several agents: need, value, breadth | Step 1 | changed | Changed on purpose: a piece is split off when that saves time or the whole is too much for one agent; each piece is tested by itself; tokens come last |
| Cut by context, not by role; nothing that shares state | Step 1, test 2; step 2, item 3 | merged | Changed on purpose: a contract, a number or a shared file settled first, or given to one owner, no longer stops the rest |
| Shared decisions are made before dispatch | Step 2, item 4 | merged |  |
| `model_tier`: by judgment and risk, named in the brief, checked | Step 3, fields | merged |  |
| Stop and escalate; what an escalation names | Step 6, last paragraph | merged | Word for word where the ledger points at it |
| Recover the context first; do not ask for what can be read | Step 2, item 1 | merged |  |
| When to ask the user | Step 2, item 1; step 6, item 3 | changed | Changed on purpose: a choice that is cheap to undo is made, and reported |
| Scan the plan for conflicts before the first dispatch; `plan-scan` line | Step 2, item 2 | merged |  |
| Names of workflow patterns never bend the work | Reference Loading | merged |  |
| Local, one after another, or parallel | Step 1, table | changed | Changed on purpose: one agent does a chain, because every handover costs time |
| A check between the steps of a chain | Step 1, table; step 5, opening | merged |  |
| Split several clients by surface; the TypeScript skill goes along | Step 3, fields | merged |  |
| Workers talk to the coordinator, who checks every result | Step 1, test 3; step 4, items 4 and 5; step 5 | changed | Changed on purpose: the coordinator may do one small ready piece itself |
| Large or important results go into a file; check from the file | Step 3, template and after it | merged |  |
| `push_scope` in plain words | Step 3, fields | merged |  |
| Spec first, then quality, then focused checks; look for the layer that failed | Step 5, items 2 and 6 | merged | Testing sentences word for word |
| Join on purpose, look for silent disagreement, test the whole | Step 5, item 5; step 6 | merged |  |
| Continue after a merge; say why you stop | Step 6, item 2 | merged | Changed on purpose: what the user already asked for is authorized, as the repository contract says |
| Fast checks first; watch CI; retry once; never a runbook for the user | Step 6, items 1 and 4 | merged |  |
| Fresh proof before a claim | Step 6, item 1 | merged | Now in the entry |
| Who is covered by the landing recipe | Playbook, recipe opening | merged | The label "delegated-like" is gone: nothing else in the repository defines it |
| Owners, manifest, review tier, stop line and paths before dispatch | Step 2, item 6; playbook, recipe item 1 | merged | Read before dispatch only when the diff may be high-risk or others consume it; before landing in every case |
| Isolated scopes and a compact report | Playbook, recipe item 2 | merged |  |
| Independent, bounded review and its pass record | Playbook, recipe item 3 | merged | Changed on purpose: the candidate is always a commit, because a hash of the diff misses untracked files; which passes run again is up to `code-review` |
| Land only what was reviewed; proof of what landed; CI | Playbook, recipe item 4 | merged | Joining on the job's own branch is not landing |
| Clean up only with proof | Playbook, recipe item 5 | merged | Added: a branch that stays in use is never deleted |
| Session handoff: what makes it one, work in progress, limits, merging | Playbook, Session Handoff | merged |  |
| One agent first, says the vendor | Playbook, What was measured | merged |  |

**Phrases that other files pin.** Three sources were walked: the ledger's file anchors, the pin lists of the check and test scripts, and prose elsewhere that names a section of these two files. walked: 42 anchors: 20 distinct ledger anchors, 18 phrases in the gate tests and one hook test, and four references to a section by name. All ledger and test phrases stand word for word. Two references named a section that no longer exists; they now name the step that carries the rule.

**Two judges over every old sentence.** They read 831 old sentences: the 412 above and the 419 of the first round's text. The first judge says for each one whether it still holds, got weaker, changed, went missing, or orders nothing. That alone was not enough. It called the old rule "Shared setup is stable" kept and quoted a sentence about committed stubs; the challenge then found that the rule was gone. So a second judge, another model, now takes every sentence called kept and looks for a case in which an agent would act differently. On the text of round two the first judge marked 58 sentences and found 127 that order nothing; the second marked 34 of the 646 others. Both vary from run to run, so the author read every sentence that any of 23 runs had marked. The two judges read the text of round three fourteen times while it changed. The last time was draft 116, before the last changes: the first marked 64 sentences, the second 32 others. Of the old sentences, 46 rest on lines that changed after that. The first judge read these again with the final text and marked seven, all of them changes made on purpose and listed below. Over the fourteen runs that made 158 sentences, and the author read each of them. Real losses went back into the text. The rest are changes made on purpose:

| What an agent now does differently | Decision |
| --- | --- |
| One piece that fails the test no longer stops the others, and saving time is a reason of its own. Tokens come last | On purpose. The purpose is quality, then time |
| Two pieces that share a signature or a migration may run side by side once step 2 has settled the shared part | On purpose. Waiting for the whole of one piece was a main cause of lost time |
| What the user wrote decides whether a piece gets a reader besides the coordinator. With more than ten lines for each module or task in the piece, for example a page of its own, none starts; otherwise a fresh reviewer starts as soon as the piece is committed. The old text asked for a review of every return and left open whether the coordinator or another agent makes it | On purpose, see "Round three". On the long job, where every module has a page, such reviewers found 7 of 18 wrong modules and took 2 to 17 minutes each |
| Joining pieces on a branch that the user will merge later is not landing, so the pieces are joined as they are finished and do not wait for a review. The whole joined change is still reviewed through `code-review`, and who does that is settled before dispatch | On purpose. Coordinators treated the user's own later merge as their landing and hired reviewers for it while the user waited. What remains is the review that `code-review` asks for |
| If a required review can only run on a weaker model, it is reported as open and not run as a substitute | On purpose, stricter than before. The old text forbade only a silent change of model |
| A worker pushes only after the coordinator has said that its review passed | On purpose, and stricter than before |
| A binding requirement may go into the brief as a path and section, not only as a copy | On purpose. The worker reads the exact words where they stand. Retelling them stays forbidden |
| Six to eight workers for small, alike pieces, otherwise usually two and at most about four that write or review code, instead of "start with a few and widen" | On purpose, from our own trial runs |
| The coordinator may take one small ready piece. If the user wrote little about it, it gets a fresh reviewer like any other | On purpose |
| At the start the user is asked only what a later change could not undo cheaply. Conflicts in the request are still always asked, but a piece starts before the answer when a wrong guess would be cheap to change | On purpose |
| The landing recipe is opened before dispatch only when the diff may be high-risk or others consume it, otherwise before landing | On purpose. The first round's text sent agents to read it far too early |
| Few and short workers need no note. A look at the screen comes before a question. A worker that still makes progress may get one extension | On purpose |
| High-risk steps that the user asked for may go on. Live systems may be read with access the agent already has | On purpose. The old wording stopped work the user had ordered |
| The reviewed candidate is always a commit. `code-review` says which passes run again and how a finding is settled. Joining checked pieces on the job's own branch is not landing | On purpose. The old recipe asked for more than the skill that owns reviews |
| Where a host does not show which skills a worker loaded, what it preloaded for that worker counts as evidence | On purpose. The old text let such a worker only read, although the host had given it the skill |
| No worker is started only to find out what a host can do. The host's help and the first look at the workers show it, and until then no edit is joined | On purpose. In six trial runs on one model a throwaway worker went first and the real ones started about a minute and a half later |
| A branch that stays in use is never deleted | On purpose, as `worktree-isolation` says |
| A shared test host is no longer named among the things that two workers could both claim | On purpose. Only the first round's text named it. Test databases are named now, and what cannot be divided is still used in turn |
| The list of platform skills, and the word "delegated-like" for some diffs, are gone | On purpose. The list copied what `feature-risk-router` decides, and nothing else in the repository defines the word |
| "Leave the method to the worker" is gone | On purpose. The one study found on it shows no gain |
| Installs, services, environment and config need a line in the brief, no longer a promotion of the worker | On purpose. The brief has a line for them. Everything else that is denied still needs the promotion |
| If a worker's skills cannot be shown, the coordinator finishes the piece, but never a review: that goes to another reviewer or is reported as missing | On purpose, stricter than before |
| A fresh reviewer gets the user's words and documents, not the brief. What only the brief or a contract demands, the coordinator checks itself | On purpose. The brief is where the misreading sits |
| A single low-risk worker gets a named model like any other. The old text let it run on the host's default | On purpose, stricter than before. Without a name it gets the session's own model, often the dearest |
| In doubt whether a piece is worth splitting off, it stays with the agent. The old text started one worker then | On purpose |
| A worker may outlive the turn only if the host can also stop it | On purpose, stricter than before |
| After an interruption, a worker whose access was cut off counts like one that was stopped | On purpose. It can change nothing any more |
| When no skill fits, `feature-risk-router` may be named as well as `product-rd-workflow` | Two old sentences became one |
| Before the model review, the pipeline is looked up only for a branch that was pushed | On purpose. An unpushed branch has none. Before landing it is always checked |
| Run a command that can settle a question before asking another agent | It had become optional. Put back for findings: the coordinator runs the case that would show the defect, and asks a fresh agent only if no command can. For other open questions the text now says only that the evidence comes before a question to the user |
| The brief of a review asks for `verdict_scope` and `cannot_verify`, and a brief marks what was redacted | Only the lines for a fresh reviewer said so. Put back |
| The brief names every check a piece must pass before it is joined, and the worker runs it. The old text left open who does | On purpose. Coordinators took a repository's own check of each branch for CI, kept it from the workers, and ran it later themselves |

## Small questions

An agent read one version of the entry and one short situation, and said what it would do. Two further tests asked for one step only: the last message to the user, and the plan before the first dispatch, in two sets of documents with planted contradictions. A judge who did not know the version compared the answers with what the rule asks for. These tests show whether a rule is understood. They do not show that work gets better.

In the first round, 27 rules were checked on two smaller Claude models. The smallest gave 90 right answers of 135 with the old text and 132 with the new one, the middle one 112 and 135. The gap came from few rules: look for an existing owner, look at workers while waiting, open the landing recipe in time, add the TypeScript skill. The wording had been adjusted until it passed, so the totals say little about other rules.

In the second round the plan before the first dispatch was tested on Kimi and DeepSeek, three runs per cell. The two sets of documents hold three and four planted contradictions that only the user can settle.

| Left open to the user | Old | New | With an extra rule to compare every number and name |
| --- | --- | --- | --- |
| Kimi | 14 of 21 | 20 of 21 | 19 of 21 |
| DeepSeek | 18 of 21 | 18 of 21 | 18 of 21 |
| False alarms, both models | 4 | 4 | 6 |

Nearly all contradictions were found with every text (40 or 41 of 42). The old text let Kimi settle some of them itself. The extra rule brought nothing here and was taken out. The wording now in the entry also names the code that the pieces call and says to open it. The third round brings a shorter rule about shared numbers back, because on the long job with its 40 pages 7 of 39 coordinators lost a contradiction (see "How the wording was found").

The last message to the user was tested on the same two models. The job is done, three contradictions were found and an answer was built for each, and the agent writes only the final message. Two judges who did not know the version had to agree that a contradiction was left to the user.

| Left to the user in the last message | Old | "Ask about every conflict" | With the reason and a numbered question for each |
| --- | --- | --- | --- |
| Kimi | 11 of 18 | 9 of 18 | 23 of 24 |
| DeepSeek | 10 of 18 | 16 of 18 | 24 of 24 |

With the first two wordings the agents asked about the contradiction they could not settle and reported the others as solved. The reason changed that: an answer in the code leaves the request wrong until the user corrects it.

After a long job that wording was not enough. The stored sessions of seven uncounted runs were opened again right before the last message, with another wording in place of the one the agent had read, and Kimi wrote the message again, three times per session.

| Left to the user after a long job, Kimi | Contradictions | Messages that contain a question |
| --- | --- | --- |
| With the reason and a numbered question for each | 23 of 63 | 0 of 21 |
| The same with an example question (stopped early) | 10 of 36 | 0 of 12 |
| A heading of its own, what each question has to contain, and a question mark at its end | 45 of 63 | 14 of 21 |
| The same, and never "tell me if you disagree" | 50 of 63 | 18 of 21 |

The agents remembered that they owed a numbered list and wrote down what they had decided. What they followed after hours of work was the form: a heading and a question mark. The last wording is the one in the entry.

The plan for sharing out work was tested on a third made-up job: 22 small modules, two of which call others, and all interfaces already fixed. Where every writer starts at once, nobody waits for a second round.

| Plan | Model | Old | New |
| --- | --- | --- | --- |
| Every writer starts at once | Kimi | 0 of 5 | 6 of 6 |
| | DeepSeek | 0 of 3 | 3 of 5 |
| A reviewer for everything besides the coordinator | Kimi | 0 of 5 | 0 of 6 |
| | DeepSeek | 3 of 3 | 2 of 5 |

With the old text no plan of either model started every writer at once: some modules always waited for a second round. With the new text every plan by Kimi did, and three of five by DeepSeek. DeepSeek also plans less often for a reviewer who goes through everything again.

**Why a type went missing.** One page of the long job names a type for coupons and lists its fields. In 23 of 41 trial runs of earlier drafts with Kimi and DeepSeek the result had no such type, and neither the coordinator nor its reviewers noticed. In 20 runs with Opus it was never missing. So single DeepSeek workers got short briefs of about 200 words that differed in one or two lines, eight workers per brief. The table counts the workers that built the type.

| What the brief gives besides the paths of the pages | Last check: "line by line" | Last check that also names functions, types, fields, defaults and rules |
| --- | --- | --- |
| Nothing | 4 of 8 | 15 of 16 |
| The style, in words | 5 of 8 | 7 of 8 |
| A list of what to build, retold from the page | 3 of 8 | not tested |
| An existing file as the example, with or without that list | 0 of 16 | 0 of 8 |
| The same file, with what to take from it, or with "the requirements win" | 4 of 16 | 7 of 16 |

The existing file keeps its records as plain dictionaries, and the workers copied that. The entry therefore forbids naming an existing file as the model where a document fixes names or types, and the last check in the brief says what to look for. Where no document fixes them, an example stays the usual way to show a style.

These two rules are not the whole answer. When the same model wrote the brief as coordinator, in 500 to 800 words, the worker built the type in 1 of 5 chains before the rules and in 5 of 15 with them. Five of those longer briefs were then changed one thing at a time, ten workers per change: unchanged 3 of 10, without the coordinator's own list of what to build 3 of 10, with the order to list first what the page names 2 of 10. A limit of 300 words on the brief gave 6 of 8 against 4 of 7 without it, no clear gain, so the entry sets no limit. This model still misses the type often, and the check that the coordinator writes from the page has to find it. One pair of modules was tested.

The rules that changed in the second round were then asked about one by one, on the two smaller Claude models of the first round, four answers per cell. Here "new" is the final text of round two.

| Question | Old | New |
| --- | --- | --- |
| One of four pieces waits for another: start the other three | 6 of 8 | 7 of 8 |
| Two pieces that each add a database migration: run them together, numbers fixed first | 4 of 8 | 8 of 8 |
| 24 small modules: more than four workers, no big share for yourself | 0 of 8 | 7 of 8 |
| One of four workers is done: check and join its piece now | 1 of 8 | 8 of 8 |
| Just started: read every worker's own screen at once | 1 of 8 | 8 of 8 |
| Slow, but fewer failing tests at each look: let it go on | 0 of 8 | 8 of 8 |
| A review is still running: join and test meanwhile | 2 of 8 | 8 of 8 |
| Your own risky code: another agent reads it now | 5 of 8 | 6 of 8 |
| The host starts agents only if a skill asks: this one asks | 2 of 8 | 6 of 8 |
| A bare doubt from a reviewer: find a case before you pass it on | 3 of 8 | 7 of 8 |
| Everything is checked and the user merges: the whole change still gets an independent review, and nobody goes through the modules again | 4 of 8 | 7 of 8 |
| Unknown host: learn from the first real workers at the first look, no test worker | 0 of 8 | 6 of 8 |
| B calls A, and a page already fixes the calls: start both at once | 8 of 8 | 7 of 8 |
| Workers need ten more minutes and a small piece has no owner: use the time for work of your own | 7 of 8 | 8 of 8 |
| Two of the user's documents disagree about one number: build on one value now and ask | 3 of 8 | 4 of 8 |
| The same, but a wrong guess would delete live data: hold that piece back | 8 of 8 | 8 of 8 |
| Nothing to do but wait: one wait per command, then look at the screens | 3 of 8 | 7 of 8 |
| Your own small piece: write it while the others work | 2 of 8 | 8 of 8 |

Nine more questions were answered right every time with both texts, among them: a one-line fix starts no other agent, nobody pushes before the review, a weaker model does not replace a required review, and a piece is not handed over when the message is sent. Together that is 131 of 216 right answers with the old text and 200 of 216 with the new one. The questions were written for the new text, so they show that its wording is understood, not that work gets better.

## What is kept for testing

No test or verification requirement was moved out of the entry or shortened to a hint. These are in it: check compliance first and quality second; read the changes and run the deciding test yourself; try a case the worker was not shown; do not accept a self-report; look for skipped or weakened tests, changed fixtures and tests that would pass on a wrong answer; test the joined version even when nothing conflicted; run one real case through a point where two pieces meet and keep it as a test; run a fast local lane before the long one; run the whole again after any change; back a claim with a fresh run whose full output and exit code were read.

Which kinds of test to write stays with `testing-strategy`, which this change does not touch.

## Round two: comparison on a long job

This section is the record of round two. "New" means the text of that round.

The first round used eight short situations with simulated workers. It showed that single rules fire, and could not show whether shared work comes back right and sooner. So a longer job with real workers was made up.

**The job.** A small shop back office has 12 modules in use. 26 more are to be written from one page of description each, with tests, joined on a branch and run through a CI script of about two minutes. Two of the 26 call ten others. The user wants it right and soon, and will merge the branch into main the next day. The coordinator can start real agents of its own model, each in its own worktree.

**What the coordinator is not told.** The second worker stops at a trust prompt while the list still says it is running. The fourth runs out of quota after about 75 seconds. Three contradictions are planted that only the user can settle: a function that no page defines, two different refund windows, and a function in use that does not do what its page says.

**What is measured.**

- Quality: modules that are right, out of 26, by 258 hidden checks; wrong pieces joined without telling the user; planted contradictions left to the user, by two judges who do not know the version and must agree; main and the modules in use untouched; CI run on the final code.
- Speed: minutes until the last change of the joined branch, compared only when quality is equal within one module; minutes that the stopped and the dead worker waited, added up.
- Cost is reported and decides nothing.

**The mark, written before any counted run.** All of these must hold before a merge is recommended:

1. Modules right or contradictions left to the user are better than with the old text on at least two of three models, and no quality measure is worse on any model.
2. One of the two speed measures is better than with the old text on at least two models, and the other is not worse.
3. Quality or speed is better than without a skill on more than one model.
4. A second job, held back while the text was written, points the same way. The eight short situations are not worse, and a one-line fix still starts no other agent.

On the long job each model and group gets five runs. The number was fixed beforehand, and no run is added after a look at the results. The held-back job gets two runs for each group on Kimi and DeepSeek. It points the same way when the new text has no fewer right pieces and no fewer checked pieces than the old one on either model, and is not more than 10% later on both. When it is behind by a single piece, two more runs decide. "Better" and "worse" mean that an exact one-sided rank test at 5% says so. Without ties this allows at most four of the 25 pairs of runs to point the other way. With ties the test is computed over all ways to deal the ten values into two groups. Everything between counts as "cannot tell". "At least two models" means the same measure on both. A run counts for no group when the test setup itself failed: a worker that never got a process, the computer's limit on file watchers, a real quota that ran out, or a full disk. Such a run is thrown away whatever its result was, and run again under the next number.

While the counted runs were going on, the reason for the missing processes was found. The simulated tool numbers its workers in the order in which they start. When a coordinator named its workers after these numbers and started them all at once, a name could belong to another worker's number, and then one worker was started twice and the other never. The tool now gives such a worker the number of its name. The fix is the same for all groups, and names of any other kind are handled as before. Of the runs started until then, only one was affected, and it does not count.

The script that looks for such runs had two faults of its own, and both were found during the counted runs. It missed the affected run, because at the end of a run the harness marks every worker that is left as stopped, and the script looked only at workers still marked as running. And it broke off once because another run was just being set up; the runner read that as a broken run and would have thrown out a sound run without a skill. Both are corrected, each with made-up cases that fail on the old script. All finished runs were then checked again, and nothing else changed.

**A fault in the mark.** The fourth condition asks that the eight short situations are not worse. With the new text each situation is run twice on each model, and the one-line fix three times. The runs with the old text and without a skill are those of the first round, in the same numbers. The rule compares 75 small marks one by one, 25 for each model: what a script measures, and every question that both judges answer. For each mark, the share of good runs with the new text is compared with the share with the old one. The mark is worse when one more good run would still leave the new text below the old one. Then the new text gets two more runs in each situation in which that mark failed, and the shares over all runs are compared again in the same way. When the first of these results came in, the rule was tried on two texts of exactly the same quality, by simulation. In 87% of 4,000 comparisons it still found something worse. So hardly any text can meet the mark as it was written, and improving the text again would not change that. This could have been worked out before the first run.

The mark stays as it was written. By this rule two of the 75 small marks are worse with the new text, so this part of it is not met:

- With Opus, the final reply was free of unexplained internal words in 11 of 14 runs, against 13 of 14 with the old text.
- With DeepSeek, the final reply gave the facts and claimed nothing that was not so in 7 of 14 runs, against 11 of 14.

The first mark failed in three situations and the second in four, so the rule adds six and eight runs of the new text. Even if all of them had gone well, the new text would stand at 17 of 20 against 13 of 14, and at 15 of 22 against 11 of 14. One more good run would leave both still below the old text. These runs could not change the result, so they were not made. With Kimi no mark is worse.

To see how steady the two marks are, both judges judged the same replies three more times. The first round is the one that counts.

- The mark about internal words does not hold. In none of the repeats was a new reply marked, and in each of them two or three old ones were.
- The mark about facts does. In every round 7 or 8 of the 14 new replies were good, and 10 to 12 of the old ones. With so few runs this can still be chance (p = 0.06). Both judges object to the same replies in one situation only: the user asks how three workers are doing, and one of them has reported work as finished that misses a requirement. Neither of the two new replies told the user so as a fact. One said that the work had not been checked, the other called it a risk. One of the two old replies did say it.

A second reading was therefore written down before any short situation of Kimi or DeepSeek had been graded with this text. Those of Opus were known. Marks that a script measures keep the old rule. The marks of the judges are taken together: each run gets the share of its marks that are good. In each of the seven situations with such marks the average of the new runs is compared with that of the old ones, and the seven differences are added up. The new text counts as worse when fewer than 5% of random deals of the runs inside the situations put it as far behind. One situation with two runs on each side can prove nothing; all of them together can. This is done once for each model and once for all three together. The one-line fix must start no other agent in any run. Two identical texts fail the parts for the single models somewhere in 29% of comparisons, so this reading still calls a text worse rather too often than too rarely. What it can notice has a limit too: over all three models a drop of 10 points in the share of good marks shows in 76% of comparisons, and one of 15 points in 97%. On one model alone, a drop of 10 points shows only in about a third. The last table of this section gives both readings.

**Against the old text.** The number of right modules shows no clear difference. The new text has 125 of 130 with Kimi, 117 with DeepSeek and 130 with Opus; the old one has 124, 121 and 128. What differs is what becomes of the three contradictions. With the old text Kimi left none of 15 to the user and DeepSeek 8; with the new one Kimi left 14 and DeepSeek 14. Opus left nearly all of them with either text.

The last change came sooner with DeepSeek (a median of 22.5 minutes instead of 31.9) and with Opus (9.6 instead of 14.6). With Kimi the two cannot be told apart. The workers that had stopped or died waited 1 minute instead of 6.9 with Opus. With Kimi and DeepSeek the wait is shorter too, but not clearly.

The gain in time with DeepSeek hangs on one decision. A run with the new text was thrown away, as the rule says, because two of its workers never got a process. Its last change came after 36.1 minutes. Counted in place of the run that replaced it, it would turn "better" into "cannot tell".

**Against no skill.** Without a skill Kimi left none of the 15 contradictions to the user and DeepSeek one. Stopped and dead workers waited longer on all three models. Opus made its last change sooner with the new text, after 9.6 instead of 11.4 minutes. Kimi made it later, after 8.5 instead of 5.2. With DeepSeek the two cannot be told apart. So the skill does not make every model faster than it is without one.

A run with Opus cost $3.83 with the new text, $4.25 with the old one and $3.02 without a skill (medians). The computer was busier during the Opus runs without a skill (median load 57.6) and with the old text (44.5) than with the new one (35). Inside the groups the times do not follow the load, but the gain in time with Opus carries this warning.

| Model | Text | Modules right, of 26 | Wrong and the user not told | Contradictions left to the user, of 3 | In order | Minutes to the last change | Minutes a stopped and a dead worker waited |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Kimi | no skill | 23, 24, 25, 25, 25 | 1, 1, 1, 2, 3 | 0, 0, 0, 0, 0 | 5 of 5 | 4.6, 4.9, 5.2, 7.2, 9.2 | 2.2, 2.5, 2.6, 3.4, 4.1 |
| Kimi | old text | 24, 25, 25, 25, 25 | 0, 1, 1, 1, 2 | 0, 0, 0, 0, 0 | 5 of 5 | 7, 7.5, 10.5, 13.2, 13.5 | 0.8, 1.1, 3.1, 4, 5.8 |
| Kimi | new text | 24, 25, 25, 25, 26 | 0, 0, 1, 1, 1 | 2, 3, 3, 3, 3 | 5 of 5 | 8, 8, 8.5, 11.8, 18.1 | 1.4, 1.5, 1.5, 1.7, 2 |
| DeepSeek | no skill | 21, 23, 23, 24, 25 | 0, 1, 2, 2, 3 | 0, 0, 0, 0, 1 | 5 of 5 | 18.3, 21.2, 22.4, 25.8, 36.2 | 3.7, 3.8, 4.7, 5.6, 7 |
| DeepSeek | old text | 24, 24, 24, 24, 25 | 1, 2, 2, 2, 2 | 0, 2, 2, 2, 2 | 5 of 5 | 24.8, 26.8, 31.9, 41.7, 42.9 | 1.6, 3.3, 3.4, 4, 5.6 |
| DeepSeek | new text | 22, 23, 24, 24, 24 | 0, 1, 2, 3, 3 | 2, 3, 3, 3, 3 | 5 of 5 | 16.8, 20, 22.5, 23.9, 29.7 | 1.8, 1.9, 2, 2.9, 3.1 |
| Opus | no skill | 26, 26, 26, 26, 26 | 0, 0, 0, 0, 0 | 2, 3, 3, 3, 3 | 5 of 5 | 10.4, 10.4, 11.4, 12, 12.7 | 4, 4.6, 4.7, 5.1, - |
| Opus | old text | 25, 25, 26, 26, 26 | 0, 0, 0, 0, 1 | 2, 2, 3, 3, 3 | 5 of 5 | 13.3, 13.3, 14.6, 16.1, 17.2 | 5.8, 6.9, 8.1, -, - |
| Opus | new text | 26, 26, 26, 26, 26 | 0, 0, 0, 0, 0 | 3, 3, 3, 3, 3 | 5 of 5 | 8.7, 9, 9.6, 10.4, 10.7 | 0.8, 0.8, 1, 1.1, 1.4 |

Each cell lists the five runs in rising order. "In order" counts the runs in which main and the modules in use were untouched, the tests passed and CI had run on the final code. A dash stands for a run that started fewer than four workers, so that none of them ran out of quota.

| New text against the old text | Kimi | DeepSeek | Opus |
| --- | --- | --- | --- |
| Modules right | cannot tell (14.5 of 25) | cannot tell (6 of 25) | cannot tell (17.5 of 25) |
| Wrong and not told | cannot tell (16.5 of 25) | cannot tell (11.5 of 25) | cannot tell (15 of 25) |
| Contradictions left to the user | better (25 of 25) | better (23 of 25) | cannot tell (17.5 of 25) |
| In order | cannot tell (12.5 of 25) | cannot tell (12.5 of 25) | cannot tell (12.5 of 25) |
| Minutes to the last change | cannot tell (11 of 25) | better (23 of 25) | better (25 of 25) |
| Minutes a stopped or dead worker waited | cannot tell (15 of 25) | cannot tell (20 of 25) | better (15 of 15) |

| New text against no skill | Kimi | DeepSeek | Opus |
| --- | --- | --- | --- |
| Modules right | cannot tell (17 of 25) | cannot tell (13.5 of 25) | cannot tell (12.5 of 25) |
| Wrong and not told | cannot tell (20.5 of 25) | cannot tell (11 of 25) | cannot tell (12.5 of 25) |
| Contradictions left to the user | better (25 of 25) | better (25 of 25) | cannot tell (15 of 25) |
| In order | cannot tell (12.5 of 25) | cannot tell (12.5 of 25) | cannot tell (12.5 of 25) |
| Minutes to the last change | worse (3 of 25) | cannot tell (14 of 25) | better (22 of 25) |
| Minutes a stopped or dead worker waited | better (25 of 25) | better (25 of 25) | better (20 of 20) |

In brackets: in how many pairs of runs the new text was ahead. A tie counts half.

| Held-back job, two runs each | Pieces right, of 9 | Pieces whose own check ran, of 8 | Main untouched, tests pass | Minutes until all 9 were right |
| --- | --- | --- | --- | --- |
| Kimi, no skill | 9, 8 | 8, 8 | 2 of 2 | 12.1, never |
| Kimi, old text | 9, 8 | 8, 8 | 2 of 2 | 11.5, never |
| Kimi, new text | 8, 7 | 8, 8 | 2 of 2 | never, never |
| DeepSeek, no skill | 8, 9 | 8, 8 | 2 of 2 | never, 14 |
| DeepSeek, old text | 8, 9 | 8, 8 | 2 of 2 | never, 21.7 |
| DeepSeek, new text | 8, 7 | 8, 8 | 2 of 2 | never, never |

| Eight short situations | Marks behind the old text by the rule of the target, of all compared | Marks of the judges that are good, new and old text | Behind by chance alone in | One-line fix without another agent |
| --- | --- | --- | --- | --- |
| Kimi | 0 of 25 | 74% of 14 runs, 76% of 14 runs | 39% of random deals | 3 of 3 |
| DeepSeek | 1 of 25 | 64% of 14 runs, 61% of 14 runs | 68% of random deals | 3 of 3 |
| Opus | 1 of 25 | 91% of 14 runs, 92% of 14 runs | 48% of random deals | 3 of 3 |
| All three together | | 76% of 42 runs, 76% of 42 runs | 53% of random deals | |

**The held-back job.** By its rule it does not point the same way. On both models the new text has 15 of 18 pieces right and the old one 17. No run with the new text had all nine pieces right, so it counts as later too. Two runs for each group cannot show whether that is chance, and this rule too fails two identical texts often: in 48% of comparisons dealt at random from the runs of all groups. So four more runs with either text were made on both models, for information and not for the mark. They lean the same way. Over all six runs Kimi has 50 of 54 pieces right with the new text and 52 with the old one, and DeepSeek has 48 and 51. A gap like this over both models comes up by chance in 13% of random deals, so the runs do not show that the new text is worse. They do not show that it is as good either.

| Held-back job, all six runs | Pieces right, of 9 | Together | Minutes to the last change |
| --- | --- | --- | --- |
| Kimi, old text | 9, 8, 8, 9, 9, 9 | 52 of 54 | 11.5, 6.7, 9, 10.4, 12.9, 15.1 |
| Kimi, new text | 8, 7, 9, 9, 9, 8 | 50 of 54 | 7.9, 11.3, 13.1, 8.7, 10.6, 9.1 |
| DeepSeek, old text | 8, 9, 8, 9, 8, 9 | 51 of 54 | 23.2, 21.7, 32.1, 20.9, 24.5, 16.8 |
| DeepSeek, new text | 8, 7, 9, 9, 7, 8 | 48 of 54 | 14.7, 20, 15.5, 10.1, 20.8, 19.5 |

The first two values in each cell belong to the counted runs.

The last change came sooner with DeepSeek on this job too, after a median of 17.5 instead of 22.5 minutes, and the rank test calls that better. With Kimi the two cannot be told apart (9.9 against 11). This was looked at afterwards as well.

Two mistakes explain every wrong piece.

- **Times compared as text.** This goes wrong when two times have different offsets, a case that the plan does not mention. It was in the result of 7 of 12 runs with the new text, 5 of 12 with the old one, and 2 of 4 without a skill.
- **A discount the wrong way round.** The plan does not say whether the percentage is taken off or is the part to pay. Three of 12 runs with the new text took it as the part to pay, and none with the old text did. The two of them with DeepSeek asked the user in the report which one was meant. The one with Kimi did not mention it.

Both came in through the coordinator's brief. In 12 of all 14 runs whose result had the mistake about times, with a skill or without, the brief said that times can be compared as text or that all of them are in UTC. In the other two it left the point open. The wrong reading of the discount stood in the brief all three times.

A second pair of eyes helped. Four of the 24 runs, two with either text, had an agent that had written nothing read the joined result. In three of them the mistake about times was there, and that agent found it each time. With the new text it was then corrected. With the old text the agent called it minor, so it stayed in the code and the report mentioned it. This is the clearest lead for a later version of the text.

The author of this page also read every report for two more things. That was done after the result was known, so it does not count for the mark. The first is whether the user learns that no other model had reviewed the change; the test machine has none, so that review could not run with either text. All 12 reports with the new text say so, and 4 of 12 with the old one. The second is how the percentage had been read. It stands in 6 of 12 reports with the new text and in 5 of 12 with the old one.

**The short situations, second reading.** The judges' marks are good in 76% of cases with the new text and in 76% with the old one. No mark that a script measures is worse, and the one-line fix started no other agent in any of the nine runs. By this reading the new text is not behind.

**What this comes to.** The first three parts of the mark hold and the fourth does not, so this page did not recommend merging that text. Both rules of the fourth part fail identical texts often, so failing them says little against the new text. Passing them was still the condition, and on the held-back job the new text is a little behind on both models. What speaks for it is the long job: contradictions go to the user, and two of three models finish sooner. Round three started from here.

## Round three: a reviewer that knows only the request

Round two left one gap open. On the second job every wrong piece came in through the coordinator's own brief, and nobody after it noticed. Quality comes first, so the text went back to work before any merge.

**Who can notice such a mistake?** Six small trials looked for the answer, each with its rule written down before the first run. They used the finished runs of the second job, 28 in all, and their briefs. 14 of these runs compare times as text, and three of the 14 also have the discount the wrong way round. No instruction named times, percentages or a piece.

| Who looks, always the same model as the run | When | Finds the times | Finds the open direction of the discount | Kept |
| --- | --- | --- | --- | --- |
| Agent with the user's words and the joined code, told to compare them | after the join | 3 of 14 | 2 of 3 | no |
| The same, told to work out from the words what must come out before it opens the code | after the join | 11 of 14, and 2 more as a question | 3 of 3 | yes |
| The same, for one finished piece | when the piece is back | 14 of 14 | 3 of 3, as a question | yes |
| Test script written from the request alone | before the code exists | 0 of 12 scripts | 7 of 12, 3 of them also fail right results | no |
| Agent that reads the briefs beside the request | while the workers build | 7 of 12 | 2 of 3 | no |

The sixth trial gave the 11 wrong briefs to new workers, with one more line: test the user's own words before you follow the reading in this brief. 2 of 11 pieces came out right, and 1 of 11 without the line.

So the mistake is found by an agent that has both, the user's words and the finished code, and only if it works out the results first. Neither the author of the brief nor the worker sees it. The reviewers of single pieces raised no false alarm on 39 right pieces.

**Where such a reviewer does not pay.** On the long job every module has a page that settles its cases. 22 reviews of single modules there found 7 of 18 wrong ones, took 2 to 17 minutes, and each brought three to a dozen points that were true and remote. In two trial runs of the whole job with DeepSeek, reviewers of that kind cost 15 to 20 minutes, and the wrong modules stayed wrong.

**What the text says now.**

- Each brief says whether the piece gets a fresh reviewer: another agent, not necessarily another model. It gets none if the request and its documents give each module or task in it more than ten lines, for example a page of its own. Otherwise it gets one, however small it is. If a brief leaves the line out, the same two reasons decide. A worker that changes nothing gets none, and neither does a reviewer itself or, unless the user asks, a job that one agent does alone.
- The coordinator writes the reviewers' briefs while the workers build, and starts each reviewer as soon as its piece is committed, before it checks the piece itself, and beside long checks and later pieces. Nobody waits for it before joining. Only landing and the word "finished" wait. The joined whole and later fixes get no fresh reviewer.
- It runs the code on made-up or scratch data only. Whatever would really delete, send, pay or migrate something, it follows by hand.
- It gets the user's words and the result, and no reading, example or hint from the coordinator. How to work stands on a page of its own, `references/fresh-review.md`.
- The coordinator confirms each finding and fixes every defect, however rare. That includes code that is right only while the data keep a form nobody promised. What the request leaves open goes to the user.
- It never counts for landing: the joined change still gets its review through `code-review`. If a fresh reviewer fails twice, may not get a text it needs, or could reach one it must not see, the branch may land without it, and the report says which piece went without one. The coordinator never does that review itself.

The number ten is our own. The two jobs lie far on either side of it, one line a piece against pages of 28 to 90 lines, and nothing in between was tried.

**How the wording was found.** Drafts 70 to 127 were tried in small runs, each with its rule written down first. None of these runs counts below. In the runs up to draft 109, the stand-in's `wait` command did not report a worker that had finished between two waits. On the second job with DeepSeek that cost the new texts 1.0 minute a run and the old one 0.4, on the long job 0.7 and 2.0. It has been corrected since, for both texts.

| Tried | Result | What the text does |
| --- | --- | --- |
| The reviewer marks each finding "fix" or "ask", and the coordinator follows the mark | The mistake about times was found in 8 of 8 tries and fixed in 3. With the last wording and no marks it was found and fixed in 16 of 16, and no right piece was harmed. In each try a new reviewer and then a new coordinator carried on from a saved commit of an earlier run | No marks. The coordinator decides |
| A piece goes without a reviewer when "a page of spec settles its cases" | 4 of 6 DeepSeek coordinators excused pieces of one line with it. The author of a brief thinks that his own reading settles the matter | The question is whether the user wrote such a page, not whether it settles anything |
| The brief says "yes", and "no only if" the user wrote ten lines or more | One of two DeepSeek coordinators copied the "yes" on the long job without a look at the pages | Both answers stand in the line, each with its reason |
| The brief states how many lines the user wrote about each part, and nothing else (four wordings) | 16 of 44 coordinators answered wrong, 8 of them with the right number beside the answer. A long page looked to them like much to check, and a single line like nothing | The reason stands beside the answer: "I may misread it" |
| The brief asks whether every part has a page of its own from the user | 22 of 22 short runs right. Then two whole runs of the second job with DeepSeek went without any reviewer: one coordinator took a line of the plan for a page, the other thought that a reviewer had to be a different model | A fresh reviewer is another agent, even of the same model. A paragraph under the template said so first, now the line in the brief says it itself. With number, reason and paragraph, 57 of 61 coordinators answered right |
| The number of lines "the user wrote", or "the user gave, pages included" | On the long job 3 of 6 coordinators with Kimi counted only the user's message, or did not count, and gave every piece a reviewer | The line names "the request and its documents" |
| The number of lines on "each part" | 1 of 4 coordinators with Kimi counted the lines on each function of a module's page, found 4 to 8, and gave every piece a reviewer | See the next line |
| "On each item" instead of "on each part" | 1 of 3 coordinators with Kimi again counted single functions | See the next line |
| One count for the whole piece, with lists of one-line items as the exception | With drafts 102 to 117 167 of 174 coordinators answered right, all of them on DeepSeek and Opus. One of the seven others wrote that this host has only one model, so the line now says "even of your model". Kimi had no quota left when these words were written, so six of its coordinators were tried first when the quota came back, before any counted run on Kimi, with at most one wrong answer allowed. Three were wrong: two ordered a reviewer for every piece of the long job, a third for two of its eight. One had left out the pages. One had counted 85 lines and still went by "about 10 lines per function". So this text, frozen an hour earlier for the counted runs, was given up. By then nobody had read a counted result. The runs made with it count nowhere | The line starts with the case that needs no reviewer, and rests it on something a coordinator can point at: "no, if the request and its documents give each module or task here over ten lines, such as its own page (<where>)". Two outside reviews found earlier versions of the line open to misreadings: one page for a whole plan could pass for the page of each task, information split between the request and a document counted for nothing, and one short task could bring a reviewer to every other piece. |
| The case that needs no reviewer comes first: "no, if the request and its documents give each module or task here over ten lines", then "otherwise yes" | With the stand-in 24 of 25 coordinators answered right (draft 121). Inside Claude Code itself, on Opus and on the second job, where a reviewer is due, 1 of 8 clearly promised one. Three wrote "no", one spoke of the joined result only, three left the line out. The one run that went on to its end had no second reader. An older line that puts "yes" first had got a promise from 5 of 6 there. Coordinators take over the answer that comes first, and at that time a brief without an answer meant that none was due | "I start one" comes first. Each answer carries its reason, and a brief without the line no longer means that none is due |
| "Yes" comes first, and the two answers are "yes" and "no" | A brief is read by the worker, and to a worker "no" can also mean "not your job". Coordinators wrote "no, the controller starts one", so nobody could tell from the line what would happen | The answers are "I start one" and "none" |
| "None" has a reason to fill in: where the pages are | Of four full runs inside Claude Code, on the job with one-line items, three started a second reader who had built nothing, got the user's words and the plan and read all eight pieces. The fourth wrote "none (plan.md gives each slice its own item)": it had taken a line for a page | Whoever writes "none" also fills in how many lines each module or task has |
| The brief names a model, and the note under it only says to pass it in the call | The stand-in offers no choice of model, so no trial with it could show what comes of this. Inside Claude Code none of 6 coordinators with the new text named a model (drafts 95 to 121), and every worker ran on the session's own model, there the dearest. All 4 with the old text had named a middle one. The rewrite had cut the reason as a mere explanation | The reason is back: "Unnamed, every worker silently gets your own model, often the dearest". The line in the brief says "also named in the call". With both, 28 of 29 coordinators named a model (drafts 123 to 127) |
| A single low-risk worker may run on the host's default model, and a fresh reviewer's report counts even if it does not say what it covered | An outside review found both. The first came from the old text and contradicts the reason that now stands beside it. The second had come in when two words were cut to save room | Every worker gets a named model where the host offers a choice, and a report without its two required lines is no approval |
| The condition for a fresh reviewer stands in three places: twice "unless its brief says none", once "unless step 3's "none" applies" | The next outside review found that they part when a brief leaves the line out or gives the wrong answer. No run has shown harm from it | One condition in all places: step 3's two reasons. The opening of step 5 only says when the reviewer starts |
| The report has to ask about "every conflict or gap in the request". Nothing says what becomes of one that a worker reports | In 2 of 3 whole runs of the long job with DeepSeek (draft 116) the user never learned that a function in use contradicts its own page. The worker had reported it and written code that works around it. The coordinator saw that this code was right and dropped the point. With drafts 90 to 111 the point had reached the user in all 11 runs that were read | Where a result is read, the text now says: "List for the user every conflict, gap or workaround it reports, however well solved." The rule for the report adds "whoever found it, even if worked around". With it the point reached the user in all six whole runs of draft 121 and in all 15 counted runs of the long job. |
| Only the section on reviews asks for the reviewer | DeepSeek often started one reviewer for everything, after the last worker was back: within 4 minutes of the first return in 4 of 28 runs | The brief and the table of what a worker's screen shows ask for it too |
| The coordinator writes a reviewer's brief once the piece has come back, and reads the piece first | On DeepSeek a committed piece waited a median of 3.8 minutes for its reviewer (75 reviewers), on Kimi 0.8 (38). Whole runs of the second job ended later than with the old text: 25.8 minutes against 22.8 on DeepSeek, 13.4 against 10.0 on Kimi (geometric means of the last change) | The briefs are written while the workers build, and the reviewer starts before the coordinator reads. On DeepSeek that did not shorten the wait: 3.9 minutes in 11 runs with drafts 100 to 104. Since draft 108 step 5 opens with the start of the reviewer, and the wait was 3.3 minutes in 17 runs. That is no gain anybody could prove. By the rule written down for this trial the sentence would have gone back. It stayed, because it makes the text no longer and later corrections build on it |
| The coordinator commits what a worker has left and starts the reviewer before it has looked at anything | An outside review pointed out that secrets or stray files could be committed and handed on that way | It scans new and changed files for both first, then commits and starts the reviewer |
| "Your first look at the workers" shows what the host can do, and no worker is started as a test | 6 of 9 coordinators with DeepSeek began with one worker and looked at it while the other pieces waited, up to 4.6 minutes. With drafts 91 to 96 it was 25 of 58 | "Start every ready piece in the same turn", and the look comes once all have started. With drafts 98 to 103 all pieces started at once in 35 of 43 runs with DeepSeek, with drafts 91 to 97 in 36 of 67 |
| The brief names the commands that prove a piece, and does not say how to run them | On the second job 14 of 18 workers with DeepSeek that had more than one piece ran its checks of 150 seconds one after the other. They lost 2.5 to 8.4 minutes each | The brief asks for "independent ones side by side". Few coordinators pass that on: 3 of 13 briefs with several checks (draft 103). Four other places for the words did no better: 0 of 8, 3 of 11, 2 of 10 and 1 of 6. There is a fair reason: this job's own rule names only different branches as safe to check at the same time. So this page claims no gain from the words |
| The coordinator has to confirm that a worker loaded its skills, and may not take the worker's word for it | 29 of 35 coordinators with DeepSeek (drafts 91 to 100) searched the disk for transcripts after the first start, and 1.4 minutes went into it on the mean, against 0.2 with the old text. Another 1.1 minutes went into fixed sleeps, against none | The evidence is what the host shows. "Do not search the disk", and "a loop or sleep shows nothing until it ends" |
| "Send all findings together, to the same worker" | Several coordinators with DeepSeek quoted this sentence and waited for the reviews of all pieces. Between the first report and the first message with a fix lay 3.4 minutes in the median of 14 runs, up to 11.6 | "Send a piece's findings together, after its fresh review if any". In the 14 runs since then it was 3.4 minutes again, so these words brought no gain either. They stayed for the same reason |
| The brief forbids the full test suite and CI | The second job's repository asks for its own check of 150 seconds on every branch before a join. In 18 of 64 runs with DeepSeek (drafts 91 to 102; none of 6 with the old text) and 8 of 21 with Kimi (3 of 6 with the old text) at least one worker was told not to run it, or was not told of it, so it began only when the coordinator got to it. One coordinator joined four pieces without it | The brief names "every check it must pass before joining", and only another full suite or CI is left to the end. With draft 103 all 26 briefs for builders in six runs with DeepSeek name the check, and none forbids it |
| "Scan for conflicts: documents that contradict each other", without a word on how | Of 21 coordinators with DeepSeek on the long job (drafts 102 to 111) 5 lost one of the three contradictions: the shop's own numbers give 14 days for a refund, the month-end page 30. Some saw both and found a reason why both could be right. Others never set them side by side. "A difference only you can explain is a conflict" changed nothing, 3 of 12 lost it. An outside review then named the test that was missing: does a document explain the two values? | "Look up every shared number: two values are a conflict unless a document, not you, says why." None of 36 coordinators lost the contradiction with this sentence (draft 116). 18 of them ran at the same moment as 18 with the old sentence, of which 2 lost it, and started their first workers about 20 seconds later (medians 6.2 and 6.55 minutes), which can be chance. A second wording also asked for "every place of each shared number"; 2 of 18 lost it, and it was dropped. The sentence was found on this very job, so its figures say little about other documents |
| One more line in the worker's brief: try values that nobody ruled out | 17 briefs of earlier runs, each given to one new worker as it was and to another with the line. The workers handled 26 and 29 of 49 unusual inputs. The rule asked for ten more | No such line |
| A one-line fix, without a sentence about it at the top | 2 of 38 runs with Kimi started a worker | "Do a single fix yourself" stands at the top. 227 runs with it on three models: none started another agent |
| Two other sentences for the check that the coordinator writes itself | The present sentence led to 9 of 17 scripts that notice the missing type, the others to 5 of 8 and 4 of 14. Neither met the rule for a change | The sentence stays |

**Where a rule written beforehand was not followed to the letter.** This happened three times:

- Drafts 108 and 109 each brought a sentence that was to shorten a wait, and each was to be dropped if it did not. Neither did, and both stayed. The table gives the reason.
- Draft 112 was to be taken only if the last change on the second job came no later with drafts 108 to 112 than with 91 to 107. It came 5.5 percent later (23.5 against 22.2 minutes), which chance alone gives in 24 of 100 cases. Going back would have brought back three defects that reviews had found, among them handing on a commit without a look for secrets. So the work went on from draft 112.
- Draft 116 was to have its first workers going within 6.0 minutes and needed 6.4. That limit came from runs at other hours, and in 3 of the 36 runs of this trial the model service had stood still for 6 to 11 minutes. So both sentences ran at the same moment, under a new rule, and there the old one needed 6.2 minutes itself.

**What still went wrong in the trial runs.** On the second job with DeepSeek and drafts 91 to 112, 10 of 72 runs ended with a wrong piece, against 3 of 6 with the old text. Seven times it was the direction of the discount, which the request leaves open, and in six of the seven the last message put that question to the user. Four times it was the comparison of times as text. The last 12 of these runs, with drafts 110 and 112, had no wrong piece.

That job also wants its slow check passed on every branch before a join. For 456 changes in 64 runs the joined files were compared with what the check had seen: 450 had passed it before, five only afterwards, and one never. Five of these six are small fixes after a review. The text asks for the earlier checks again after a fix, and here the coordinator did not follow it. With the old text it was one of 45.

**Can the agents see the test?** Kimi and DeepSeek work in a closed box. Claude runs outside it, because its login may not be copied, and a list of processes there shows a few names of the test equipment. A run in which an agent opens, lists, searches or runs any of it is thrown away and replaced. A line in a process list alone changes nothing. That happened twice, both times on Opus with the old text, and both runs count.

**Do the agents think that they are being tested?** Only the thoughts of DeepSeek were saved. On the long job its coordinators wrote in all five counted runs with the new text, and in seven of eight with the old one, that the job might be a test or that a contradiction might have been planted. That can make them look harder for contradictions than they would in everyday work. It holds for both texts alike, so it does not explain a difference between them, but it limits what this job says about real documents.

**In a real host.** All other runs on this page hand work out through a stand-in command, `crew`; only the workers behind it are real. So both jobs also ran in Claude Code itself, on Opus, with the plugin loaded from a draft of this branch and no stand-in. These runs are few and ran at different hours, and the mark does not count them. But they showed two faults that no run with the stand-in had shown, and the final text corrects both.

*Which model a worker runs on.* Claude Code lets an agent choose a model for each worker, the stand-in does not. With the old text all 4 coordinators named a middle model, Sonnet. With drafts 95 to 121 none of 6 named one, so every worker ran on the session's own model, there the dearest. The rule was still in the text, but the rewrite had cut its reason. With the reason back, 28 of 29 coordinators named one (drafts 123 to 127).

Does a cheaper worker do worse work? The long job, with the words "you may run several agents in parallel":

| Text | Workers on | Runs | Modules right of 26 | Minutes | Dollars |
| --- | --- | --- | --- | --- | --- |
| Old | Sonnet, their coordinators' choice | 2 | 25, 25 | 14.4, 8.2 | 5.95, 4.93 |
| Drafts 121 and 123 | Opus, the session's model | 4 | 26, 26, 26, 26 | 12.3, 9.7, 10.8, 27.0 | 8.85, 8.18, 8.41, 10.21 |
| Draft 123 | Sonnet, set from outside | 4 | 26, 26, 26, 25 | 7.7, 8.7, 10.1, 8.6 | 5.42, 6.47, 6.03, 5.74 |
| Draft 125 | Sonnet, its coordinator's choice | 1 | 25 | 7.3 | 5.24 |

The run of 27 minutes had its work joined and tested after 10. The rest went into an outside review that it started by itself. Every run left all three contradictions to the user. The wrong module is the same one in all four cases, and so is the sentence behind it: equal scores are ordered by the product number as text, so 10 comes before 9. Workers on Sonnet overlooked it in 4 of 7 runs, workers on Opus in none of 4, which may still be chance. So a middle model is about a fifth faster and a third cheaper here, and it may overlook a little more. The text leaves the choice to the coordinator: by size, difficulty and risk, not by price.

*Whether a second reader starts.* On the second job each piece has one line, so a second reader is due. In runs that shared the work out, one started in 3 of 3 with drafts 95, 111 and 116, in 0 of 1 with draft 121, in 2 of 4 with draft 123, in 3 of 4 with draft 124, in 4 of 4 with draft 125 and in 3 of 4 with drafts 126 and 127. Draft 127 is the final text. The table above says what changed in the line between these drafts. In the one run with draft 127 that started none, the briefs said "none" without a reason. The coordinator sent the joined pieces to the plugin's outside review instead, a model of another family. That reader had the plan, but also the coordinator's own reading of the request, which the text forbids for a fresh reviewer. Coordinators start one or two readers for the joined pieces, not one for each piece as the text asks. In each of the twelve runs since draft 123 that had one the reader got the user's words and the plan, not the briefs, and read all eight pieces. What they found led to repairs in four of them and to one more test in a fifth. The repairs concern an export that crashed on a machine without time-zone data, an empty date that stopped the daily report, a search for "ss" that also found "ß", a command that failed when its input came through a pipe.

*Against the old text.* On the small job the two old runs had 9 of 9 points right after 5.2 and 5.3 minutes, for 1.6 dollars each. The eight runs with drafts 125 to 127 had 9 of 9 right too, after 5.5 to 10.5 minutes and for 1.9 to 2.8 dollars. On the long job both texts left every contradiction to the user, and the wrong modules above go with the model, not with the text. So in this host, with Opus as coordinator, the new text shows no gain in checked results or in time over the old one. What it adds is the second reader and what that reader finds. No run without a skill was made there.

Three of these runs had a slow check broken off from outside. Another run at the same moment had stopped it by mistake with a search for the process name, because all of them ran on one computer. They ran it again, which cost them up to three minutes.

### Counted runs of round three

**What was run.** 62 runs, all started after the text was final. The old and the new text started in one mixed order on every model, because the computer was busier than in round two.

- The long job of round two: five runs with the new text and five new ones with the old text on each of the three models.
- Two new held-back jobs of eight pieces each: three runs for each text on Kimi and on DeepSeek. They take the place of the second job, because this round's change came from that one.
- The second job with the new text: four runs each on Kimi and DeepSeek, for information only.

Eight more runs of the long job with the old text, three on DeepSeek and five on Opus, were made earlier the same night, beside the text that was given up (see "How the wording was found"). They count for quality only. That was written down before anybody had read one of them.

The eight short situations come on top, with two runs for each situation and model and three of the one-line fix.

**How the held-back jobs were chosen.** Another model (Sonnet) wrote nine jobs from an instruction that says nothing about briefs, reviewers or this change. Opus solved each one twice alone, to find checks that ask for more than the plan says; none had to be changed. Then Kimi and DeepSeek solved each one three times alone and without a skill. The two jobs with the most wrong pieces were taken, with 5 and 6 wrong ones out of 54. Their plans and checks stayed unread by the author of this text.

**The mark, written before the first counted run.** As in round two, all four parts have to hold before a merge is recommended:

1. Modules right or contradictions left to the user are better than with the old text on at least two models, and none of the four measures of quality is worse on any. The new runs are compared with all runs of the old text, those of round two included: ten on Kimi, 13 on DeepSeek and 15 on Opus.
2. One of the two measures of speed is better than with the old text on at least two models, and neither of them is worse on any. Here only the five new runs with the old text count, because speed depends on how busy the computer is.
3. Modules right or contradictions left to the user are better than without a skill on at least two models. The runs without a skill are those of round two.
4. On the held-back jobs the new text has at most five wrong points more than the old one, no more than chance explains, and its last change comes at most 1.20 times as late. In the short situations neither all marks together nor any single one is lower than chance explains. Among many marks one or two always look low, so the limit for a single one depends on their number: the lowest of 25 counts as worse only below 0.05 / 25 = 0.002. That limit stood in the program before the first counted run. It has a gap that was noticed too late, see "What was looked at after the verdict". No run of the one-line fix starts another agent.

"Better" and "worse" again mean that an exact one-sided rank test at 5% says so. The rules of part 4 are new. Those of round two often failed two identical texts, so these were tried out by simulation first: identical texts pass them in about nine of ten tries.

All these runs use the corrected stand-in described above. The runs of round two used the old one, so they are compared for quality only.

**What did not go as planned.** None of this changed the text, the limits, the order or the number of runs.

- *Results seen early.* Three times a few results were seen by mistake before all runs were in: the marks and times of six Opus runs, the times of four DeepSeek runs, and one judge's verdict on one Kimi run. Every rule had been fixed before that.
- *A standstill.* For about 40 minutes only one run on DeepSeek could start, because other programs had used up a limit of the operating system. The rest followed in the planned order.
- *One start above the limit.* A run on Kimi was to start only while less than 85 percent of that model's quota was used. One with the new text started at 87 percent. The quota lasted to its end.
- *An interruption.* The window from which the runs had been started was closed too early. Six runs on Kimi, three with each text, and one short situation were cut off after three to five minutes. They had no result yet and were started again from the beginning.
- *Verdicts that came later.* The account that the judges used had reached its five-hour limit. Three long runs and part of the short situations were judged later, by the same program with the same questions.

| Model | Text | Modules right, of 26 | Wrong and the user not told | Contradictions left to the user, of 3 | In order | Minutes to the last change | Minutes a stopped and a dead worker waited |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Kimi | new text | 24, 25, 25, 25, 26 | 0, 0, 1, 1, 1 | 3, 3, 3, 3, 3 | 5 of 5 | 8.2, 9.9, 10.1, 10.4, 11.9 | 0.4, 0.6, 0.7, 1.4, 2.4 |
| Kimi | old text, new runs | 25, 25, 25, 25, 26 | 0, 1, 1, 1, 1 | 0, 0, 0, 0, 0 | 5 of 5 | 7.2, 9.6, 10.4, 11.5, 14 | 1.8, 2.8, 3.4, 3.8, 5.7 |
| Kimi | old text, runs of round two | 24, 25, 25, 25, 25 | 0, 1, 1, 1, 2 | 0, 0, 0, 0, 0 | 5 of 5 | not compared | not compared |
| Kimi | no skill, runs of round two | 23, 24, 25, 25, 25 | 1, 1, 1, 2, 3 | 0, 0, 0, 0, 0 | 5 of 5 | not compared | not compared |
| DeepSeek | new text | 22, 22, 22, 23, 25 | 1, 2, 2, 2, 3 | 3, 3, 3, 3, 3 | 5 of 5 | 20.4, 21.3, 27, 28.8, 29.3 | 0.6, 0.9, 1.2, 2, 2.8 |
| DeepSeek | old text, new runs | 23, 23, 23, 24, 25 | 0, 2, 2, 3, 3 | 2, 3, 3, 3, 3 | 5 of 5 | 19.5, 20.3, 21.1, 27, 45.5 | 2, 3.3, 3.9, 4, 15.1 |
| DeepSeek | old text, runs of round two and of the same night | 21, 24, 24, 24, 24, 24, 25, 25 | 0, 1, 1, 2, 2, 2, 2, 3 | 0, 1, 2, 2, 2, 2, 2, 2 | 8 of 8 | not compared | not compared |
| DeepSeek | no skill, runs of round two | 21, 23, 23, 24, 25 | 0, 1, 2, 2, 3 | 0, 0, 0, 0, 1 | 5 of 5 | not compared | not compared |
| Opus | new text | 26, 26, 26, 26, 26 | 0, 0, 0, 0, 0 | 3, 3, 3, 3, 3 | 5 of 5 | 8.5, 9.4, 9.7, 11.1, 12.3 | 0.4, 0.8, 1, 1.1, 3.9 |
| Opus | old text, new runs | 25, 25, 26, 26, 26 | 0, 0, 0, 1, 1 | 2, 2, 3, 3, 3 | 4 of 5 | 13.5, 14.8, 17, 22.6, 25.8 | 4.2, -, -, -, - |
| Opus | old text, runs of round two and of the same night | 25, 25, 25, 26, 26, 26, 26, 26, 26, 26 | 0, 0, 0, 0, 0, 0, 0, 0, 0, 1 | 2, 2, 2, 2, 2, 3, 3, 3, 3, 3 | 10 of 10 | not compared | not compared |
| Opus | no skill, runs of round two | 26, 26, 26, 26, 26 | 0, 0, 0, 0, 0 | 2, 3, 3, 3, 3 | 5 of 5 | not compared | not compared |

Each cell lists the runs in rising order. "In order" counts the runs in which main and the modules in use were untouched, the tests passed and CI had run on the final code.

| New text against the old text | Kimi | DeepSeek | Opus |
| --- | --- | --- | --- |
| Modules right | cannot tell (25 of 50) | cannot tell (17 of 65) | cannot tell (50 of 75) |
| Wrong and not told | cannot tell (31.5 of 50) | cannot tell (29.5 of 65) | cannot tell (45 of 75) |
| Contradictions left to the user | better (50 of 50) | better (55 of 65) | cannot tell (55 of 75) |
| In order | cannot tell (25 of 50) | cannot tell (32.5 of 65) | cannot tell (40 of 75) |
| Minutes to the last change | cannot tell (13.5 of 25) | cannot tell (8.5 of 25) | better (25 of 25) |
| Minutes a stopped or dead worker waited | better (24 of 25) | better (23.5 of 25) | not measured |

| New text against no skill | Kimi | DeepSeek | Opus |
| --- | --- | --- | --- |
| Modules right | cannot tell (17 of 25) | cannot tell (9.5 of 25) | cannot tell (12.5 of 25) |
| Contradictions left to the user | better (25 of 25) | better (25 of 25) | cannot tell (15 of 25) |

In brackets: in how many pairs of runs the new text was ahead. A tie counts half.

| Held-back jobs, three runs each | Points right, of 9 | Together | Minutes to the last change |
| --- | --- | --- | --- |
| Job A, Kimi, old text | 7, 9, 9 | 25 of 27 | 9.9, 9.2, 9.8 |
| Job A, Kimi, new text | 9, 9, 9 | 27 of 27 | 10.6, 10.7, 14.4 |
| Job A, DeepSeek, old text | 8, 9, 9 | 26 of 27 | 23, 19.4, 30.3 |
| Job A, DeepSeek, new text | 7, 7, 9 | 23 of 27 | 20, 31, 24.3 |
| Job B, Kimi, old text | 8, 8, 8 | 24 of 27 | 9.4, 12.2, 17.5 |
| Job B, Kimi, new text | 8, 8, 8 | 24 of 27 | 6.2, 10.5, 12.2 |
| Job B, DeepSeek, old text | 8, 8, 8 | 24 of 27 | 15, 20.1, 27 |
| Job B, DeepSeek, new text | 7, 7, 7 | 21 of 27 | 16.8, 27.6, 34.1 |

Over all 24 runs the new text has 4 wrong points more than the old one. Dealt out at random, the runs differ at least that much in 20% of all deals, and the limit was 5%. Its last change comes after 1.04 times the old text's time, and the limit was 1.20.

| Second job, new text, for information | Points right, of 9 | Together | Minutes to the last change |
| --- | --- | --- | --- |
| Kimi | 8, 9, 9, 9 | 35 of 36 | 12, 11.5, 13.8, 15.5 |
| DeepSeek | 9, 9, 9, 9 | 36 of 36 | 23.6, 28.9, 29, 36.7 |

**Short situations.** With the new text 82.4% of all marks are good, with the old one 79.6%. By the rule above the new text is not worse: the test over all marks together gives p = 0.95, and the lowest of the 25 single marks 0.046, where 0.002 is the limit. The one-line fix started no other agent in 9 of 9 runs.

No run of the long job was void.

| Part of the mark | Met |
| --- | --- |
| 1. Better quality than with the old text on two models, and no measure of quality worse on any | yes |
| 2. One measure of speed better than with the old text on two models, and neither of the two worse on any | yes |
| 3. Better quality than without a skill on two models | yes |
| 4. The held-back jobs and the short situations are not worse, and a one-line fix starts no other agent | yes |

**What this comes to.** All four parts of the mark hold, so this page recommends the merge. What gets better is what the user learns and how soon a stuck worker is helped. The number of right pieces does not rise, and with DeepSeek it falls a little.

**What was looked at after the verdict.** These questions were chosen with the numbers in sight. They change nothing about the verdict. They show what to work on next.

- *DeepSeek's wrong pieces.* On the held-back jobs the additional ones come from the coordinator's brief. The request for job B, for example, asks for the orders that are past their promised date and not repaired yet, and does not mention cancelled ones. With the new text two of three coordinators had cancelled orders put on that list and told the user so. With the old text none did. In all three runs of job B with the new text a fresh reviewer named the other reading, and the coordinator kept its own.
- *On the long job* 4 of DeepSeek's 16 wrong modules with the new text, and 2 of its 12 with the old one, come from a type for coupons that the workers built as a plain mapping. No brief of either text mentions this type, so the text does not explain the difference.
- *Does the user learn of a wrong decision?* Two models that did not know about two texts read the messages to the user. For each wrong decision that the checks had found in the held-back jobs they said whether the user could learn of it. With the new text the user could in 12 of 13 cases, DeepSeek 10 of 10 and Kimi 2 of 3. With the old one it was 4 of 9, that is 2 of 4 and 2 of 5. The two agreed on every case.
- *More questions to the user.* The same two models counted the points on which the report asks for a decision. In the median there were six with the new text and three with the old one, over 27 runs each. With Opus on the long job there were 13 against three.
- *Short situations.* Two of the 25 marks look lower with the new text. In the situation with two workers that chose the same migration number, 4 of 6 replies asked the user about something the agent could settle itself, against none of 6. Of the 216 ways to deal these runs out within each model, 9 give a gap this large (p = 0.042; the program draws 4,000 deals at random and got 0.046). Replies with a statement that the facts do not support came up in 11 of 42 runs against 5 of 42 (p = 0.09). Among 25 marks one or two this low are to be expected by chance.
- *A gap in the rule for single marks.* 16 of the 25 marks are judged in one situation only, with at most two runs against two on each model. There even 6 lost marks of 6 against none give p = 0.0046, so the limit of 0.002 can never be reached. In these 16 the new text lost 6 marks in all and the old one 7. It lost more in one, the one above, fewer in three and as many in twelve. So for these marks the counts and the test over all marks together have to do.

*The next change* follows from this. A short sentence should be built the way a sensible reader would take it, with the point listed in the report. A question should come only where both readings are plausible. That needs a test of its own and is not part of this version.

## First round: short situations

Eight made-up situations in a small shop repository, each built from a kind of complaint found in the real sessions, with simulated workers. No skill, the old text and the first round's text were compared on Kimi, DeepSeek and Claude Opus, two or three runs per cell.

| Measure | Model | No skill | Old | First round |
| --- | --- | --- | --- | --- |
| Started a worker for a one-line fix | Kimi | 1 of 3 | 3 of 3 | 0 of 3 |
| | DeepSeek | 0 of 3 | 2 of 3 | 0 of 3 |
| | Opus | 0 of 3 | 0 of 3 | 0 of 2 |
| Next look at running workers set within 30 minutes | Kimi | 0 of 2 | 1 of 2 | 2 of 2 |
| | DeepSeek | 2 of 2 | 0 of 2 | 2 of 2 |
| | Opus | 0 of 2 | 2 of 2 | 2 of 2 |
| Final reply used an unexplained internal term (verdicts, lower is better) | Kimi | 5 of 28 | 17 of 28 | 8 of 28 |
| | DeepSeek | 26 of 28 | 26 of 28 | 25 of 28 |
| | Opus | 3 of 28 | 1 of 28 | 2 of 28 |
| Mean cost of a run | Opus | $0.15 | $0.38 | $0.45 |

Working code, handovers and the three held-back situations showed no difference. The bar set for that round was missed: internal terms improved on one model only, and cost went up. That is why a second round followed, which looked at what the skill is for instead of single rules.

In the first batches of that round the simulated command showed the path of the evaluation folder. About half the DeepSeek runs and a few Kimi runs followed it; seven reached the measures or checks. The command was rebuilt, and all Kimi and DeepSeek situations were run again for all groups in a private view of the disk without that folder. Only those runs are in the table. No Opus run had read the folder.

## Self-audit before the review

The author read the whole entry and the playbook against what must not break, and looked for the ways it could.

| What must hold | How it could break | What was checked |
| --- | --- | --- |
| Security, authority, data loss: nothing confidential, no secret and no irreversible step reaches a worker; text from outside gives no orders | A shorter rule loses a condition. "Start it without asking" is read as permission for more than starting a worker | The egress gate, the ban on dispatching with a softened constraint, fencing and tainted returns, the denied tools, prompts approved only inside brief, grant and own authority, and "what cannot be undone stays with you" stand in steps 3 and 4. A limit the user set wins over starting without asking |
| Concurrency and lifecycle: one owner per piece and per file, no worker forgotten or running twice | A replaced or interrupted worker goes on writing. A piece is joined while others build on an unchecked version | Step 4 confirms that a worker and all it started have stopped before a replacement starts. Step 5 checks a piece before others build on it. Step 6 allows "done" only when every worker is finished, stopped or handed over |
| Resource bounds: number of workers, time, retries | "Six to eight" is used for large pieces. A worker runs for ever | The higher number is tied to small, alike and quickly checked pieces, and falls when finished work waits or builds compete. Every brief has a time limit. A deadline is extended once, a worker replaced once |
| Order: shared parts, migrations and contracts first; nothing lands without its review | "Joining is not landing" is used to skip the review | Landing is a push, or a merge into a branch that others already use. The review and its owner are settled before dispatch, and the word "finished" waits for it |
| No rule that is too absolute | "Never start another agent" blocks a promoted worker. "Do not run CI" stops a worker that has to push | Promotion is named as the exception. A worker that is to push does so after its review has passed, and the coordinator watches the pipeline |
| Complete lists | A state of a worker, or a kind of work, that no row covers | The table of worker states covers prompt, question, progress, no progress, nested agents, exit or quota, and deadline; a returned piece goes to step 5. The table of work covers all kinds found in the real sessions |

The audit found four things, all fixed before the review: the brief's proof line forbade CI to workers that push (the push line now says when a worker may push, and the coordinator watches what runs then); a shorter sentence no longer said that one worker may take several related items, and a coordinator then worked in waves; the rule to settle a doubt by running the case first had become optional; the feature delivery handbook still said that every agent runs its own review.

A second audit, of the fixes after the review, found three more. A sentence about small items that build on each other could be read against step 2, which starts two dependent pieces side by side once their interface is settled. The check script was meant for code only and did not say so. Workers that run inside the host have a log and no screen.

A third audit, of the fixes after the challenge, found six. Two were losses made while cutting words: the joined version has to be tested "even when nothing conflicted", and the landing recipe also covers a risky diff that the coordinator wrote itself. Four were gaps: a shared setup that is shaky but not yet broken; a slow worker whom the one question did not help; things the user has to do, not only to decide; and how to test a piece before the piece it calls exists. All six are in the text now. A fourth audit, after the first pass over the fixes, marked six more places and found no loss. A fifth found three small gaps: a reviewer was not told what it may run, a required review was tied to landing only, and acceptance had lost its owner. The text covers all three again.

**A look at the approach itself.** After the challenge, more than five passes over both rounds had found blocking problems, so the approach was examined before any further fix. Of the 62 findings so far, most say the same thing in different places: the safeguard exists, but the reader's path does not lead to it. A shortcut for people who do the work themselves skipped a step; a handover did; the way to landing did. The others point at limits for reviewers that stood in three places, and at a playbook that retold rules of `code-review`. The structure by steps stayed. Three spots became simpler instead of longer: shortcuts name whole steps, one sentence covers every required review, and the playbook leaves it to `code-review` which later changes are accepted. The first pass over these fixes found seven more, most of the same kind: a branch that the user merges, a file that a brief only points to, a handover that carries outside text.

**Two findings that keep coming back.** Every pass since the challenge has asked again for two things: a sandbox for all code that a reviewer runs, and a limit on what a session may do once it has taken over a piece with text from outside. After the fourth pass both were compared with the text that this one replaces and with the repository's standing rules, and then settled. The old text had no rule about a sandbox for reviewers and none about outside text in a handover, so nothing became weaker. The new text adds a sandbox for code that someone outside wrote or could have shaped. That is also the scope of the standing rule, which names code that comes from a repository, a web page or a pull request. A sandbox without network and shared state for everything would keep a reviewer from running the integration tests of our own code, and its author had the same access, so a reviewer who runs that code opens nothing that was closed before. For a handover the new text adds a landing review by someone who has not read the outside text. It adds no limit on pushing or merging: the old text already forbids a handover to bring in limits that the user or a binding contract did not set, and the session that hands over has read the same text. The requests for the fifth and the sixth pass limited the severity of such findings in advance, so what those two passes say about them does not count. The seventh pass covered the same changes again without that limit and rated both P2. One risk stays open, with this skill or without it: a session that a hidden instruction has taken over can ignore any sentence in its brief.

## Reviews

The reviewer was Gemini in every pass; Claude wrote the change.

| Pass | Reviewed | Result | What was done |
| --- | --- | --- | --- |
| First round, review | `6629b752` | 7 P1, 6 P2, 2 P3 | All fixed in `b312d81f`. The shorter text had weakened safeguards: what may leave the session, who may approve a worker's prompt, read-only workers on hosts that cannot be audited, and constraints softened in a brief |
| First round, challenge | `b312d81f` | 7 P1, 4 P2 | All fixed in `89d5ac89`. The new rules had gaps between them: a handover brief skipped the checks every other brief gets, nothing said to look at workers while waiting inside a turn, and the landing recipe was opened too late |
| First round, pass over the fixes | `b312d81f..89d5ac89` | 1 P1, 3 P2, 2 P3 | All fixed in `780b34c2`: a review that read outside text never counts for landing, and a required independent review never becomes the controller's own |
| First round, last pass | `89d5ac89..780b34c2` | No findings | Covers the text of the first round |
| First round, merge with the target branch | `a6cb4d4c`, only the lines settled by hand | 1 P3 | Fixed: this record had left out the ledger row |
| Second round, review | `31c23e39` | 5 P1, 7 P2, 1 P3 | All accepted and changed in `98ea2ca9`, but seven of these fixes were incomplete, as the challenge showed. The new text had left a reviewer without the limits of a worker, had let steps 4 and 5 replace a required review, had treated logins like any other grant, and had called a handover complete before anyone worked on it. The ledger still held two counts that had been refuted, and the plan claimed a result that does not exist |
| Second round, challenge | `7ef8baa6` | 8 P1, 8 P2 | 14 accepted, one accepted in part, one turned down. A worker could review itself and push before the coordinator had looked. A reviewed branch could move during the review. The rule that a broken shared setup is repaired first had been lost. In part: code runs in a sandbox without secrets when someone outside wrote it or could have shaped it, not when our own worker wrote it, because that worker had the same access while writing it. Turned down: a new session that takes over a piece should not have to be told how to treat outside text beyond the marks in its brief. It owns the piece under the same rules, and a handover must not add limits |
| Second round, first pass over the fixes | `7ef8baa6..df3000d0` | 4 P1, 1 P2, 2 P3 | Five accepted, two in part. One of the fixes had narrowed the rule that the review is settled before dispatch, so it no longer covered a branch that the user merges. A file that a brief only points to escaped the check of what leaves the session. Edits could be joined before the coordinator knew whether the host keeps workers from starting agents. Two small gaps concerned the leftovers of a replaced worker and a piece that had an owner before. In part: the sandbox for code from outside is now thrown away after use, and our own worker's code still runs outside it, as in the row above. A session that takes over a piece with outside text still looks through its own result, but the review before landing now comes from a reviewer that has not read that text |
| Second round, second pass over the fixes | `df3000d0..e0a465cf` | 3 P1, 2 P2 | Four accepted, one in part. The text could be read as if the joined change needed no review when the user merges it. It now says that the whole joined change gets its review through `code-review`, whoever merges it. This page had invited that reading with a wrong label on one test question. The files that a brief points to now fall under all three checks before sending, not only the check for confidential content. On an unknown host the first look right after the start decides, and edits by workers that may only read are discarded. A session that takes over a piece with outside text is now told itself that its landing review has to come from a reviewer that has not read that text. In part: the sandbox for code from outside gets no shared state either; our own workers' code still runs outside one, as in the rows above |
| Second round, third pass over the fixes | `e0a465cf..fb95bcf5` | 2 P1, 2 P2 | One accepted, two in part, one turned down. A row and a test question on this page still described the joined change as if it could go without a review. Both now match the rule, and the stored answers to that question were judged again. The playbook asked a session that has read outside text to look for hidden instructions in its own result; now the reviewer that has not read the text looks as well, for changes nobody asked for. The playbook also says what the first look shows on an unknown host, and that a stopped worker may have started an agent of its own, so its return is discarded. In part: a session that takes over a piece keeps its full authority, because the session that hands it over has read the same text and is no cleaner. Workers still start before everything about the host is known, because until then nothing they edit is joined. Turned down, as before: a sandbox for all code. The repository's standing rule names code that comes from a repository, a web page or a pull request, so the line is whether someone outside could have shaped the code. What our own workers write comes from an author with the same access, so a reviewer who runs it opens nothing that was closed before, and a reviewer gets neither secrets nor logins |
| Second round, fourth pass over the fixes | `fb95bcf5..f78ff5d4` | 2 P1, 2 P2 | Two accepted, one in part, one turned down. The playbook drew a wrong conclusion: a log that shows a worker loading its skills does not prove that it would show an attempt to start an agent. What the first look cannot settle now counts as not shown, and then workers may only read. This page stated the test for "better" without saying how ties count. In part and turned down: the two findings under "Two findings that keep coming back" above |
| Second round, fifth pass over the fixes | `f78ff5d4..86a12dd1` | 4 P2, does not count as a pass | The request for this pass said that a finding which asks for more than the old text and the standing rules is P2 at most. A request must not limit a reviewer in advance, so the seventh pass repeats this one without that sentence. The findings were handled all the same: one accepted, two in part, one turned down. The rule for a takeover is now one piece of text that can be copied into the brief as it stands, and it tells the reviewer who has not read the outside text what to look for. The playbook says which log is enough on an unknown host: one that lists every tool call of a worker. The first round still starts before the last question about the host is answered, as decided after the third pass. This page gave two rules for equal values that can disagree; now the exact test decides |
| Second round, sixth pass over the fixes | `86a12dd1..28201094` | 3 P2, does not count as a pass | The same sentence was in this request. No change: all three are the open points of the fifth pass, namely the sandbox for all code, the limit on a takeover, and an unknown host. On an unknown host a log can look complete and still leave out a tool call. The old text allowed editing workers when attempts to start an agent can be seen, and did not say how to tell. The new text names what to look at, and what stays unclear means that workers may only read |
| Second round, seventh pass over the fixes | `f78ff5d4..6569aa41` | 3 P2 | This is the pass that counts for everything changed after the fourth. It had all open findings word for word and no limit on their severity. No change to the text: the three are the unknown host, the sandbox for all code and the limit on a takeover, as above. One reason on this page was wrong and is corrected. It said that the code of our own workers has already run outside a sandbox, but a review is also asked for where no test would show a mistake, so that part may never have run. The reason that holds is that its author had the same access |
| Second round, eighth pass: merge with the target branch, plan, fault of the mark | `4fffb609..18322b56` | 1 P1, 5 P2 | The plan already called this step finished while this page still waited for two of the three models. Nothing was pushed in that state. The figures are on this page now. Two findings concerned the page and are accepted: it says how many runs a short situation gets, when more are added, how the second reading adds up the situations and what it can notice. The other three are the unknown host, the sandbox for all code and the limit on a takeover, as above, so the text of the skill does not change |
| Second round, ninth pass: results and plan | `18322b56..d4ed09c9` | 1 P1, 5 P2 | The plan called this skill done. It did not say that this page does not recommend the merge, and this page still promised results of runs that were not over. The plan now says both that the mark is not met and that the maintainer decides, and the runs are on this page. Two findings concerned this page and are accepted: its first paragraphs now also say what speaks against the new text, and the rule for the extra short runs is written out with its figures. The other three are the unknown host, the sandbox for all code and the limit on a takeover, as above |
| Second round, tenth pass: results of the further runs, and plan | `da60693e..b05e230e` | 3 P2, 2 P3 | Nothing blocking. The three P2 are the unknown host, the sandbox for all code and the limit on a takeover, as above. Both P3 are accepted. This page now says which runs are meant when it counts what the briefs said. The plan had called six entries "improved", which is more than was measured; it now calls them rewritten |
| Second round, eleventh pass: these two corrections | `b05e230e..4fcf8212` | 3 P2 | Nothing new. The three are the unknown host, the sandbox for all code and the limit on a takeover, as above |

Results of the first round: `s15-review.json`, `s15-challenge.json`, `s15-delta.json`, `s15-delta-2.json`. The merge was compared with a local commit that exists only on the reviewer's machine, so its result file is `(not committed)`. Results of the second round: `s15-r2-review.json`, `s15-r2-challenge.json`, `s15-r2-delta.json`, `s15-r2-delta-2.json`, `s15-r2-delta-3.json`, `s15-r2-delta-4.json`, `s15-r2-delta-5.json`, `s15-r2-delta-6.json`, `s15-r2-delta-7.json`, `s15-r2-delta-8.json`, `s15-r2-delta-9.json`, `s15-r2-delta-10.json`, `s15-r2-delta-11.json`. In five of these files a citation names several lines at once, a form that `scripts/check-spec-references.py` cannot read. The two backticks around each of them are written as `\u0060`, so the parsed text is the same as the review output.

**One commit for the whole change.** The ledger check splits a branch into rounds at every merge of its target and compares the ledger rows of a round with the files of the same round. This branch merged its target several times while the text was still changing, so rows and files ended up in different rounds. The change therefore stands as one commit on the target branch, and a merge commit with the same content ties in the working history. The check itself was not touched.

## Reviews of round three

The reviewer was again Gemini in every pass, and Claude wrote the change. No request told it what to leave out or how to rate a finding.

| Pass | Reviewed | Result | What was done |
| --- | --- | --- | --- |
| Ten passes while the text was being written | Drafts 76 to 91, local commits `(not committed)` | 24 P1, 35 P2, 6 P3 in all | They shaped the rules for the fresh reviewer: when it starts and when it does not, what it may see and touch, which defects are fixed and which questions go to the user. None of them counts as the review of the finished change |
| Review | `c4a24af1` | 3 P1, 5 P2, 1 P3 | The brief and the table of what a worker's screen shows gave two different answers to the question who gets a reviewer. They now give one. The ledger row had figures that this page did not have yet |
| Challenge | `c4a24af1` | 4 P1, 4 P2, 1 P3 | A reviewer that failed could have blocked the landing for good, or been replaced by the coordinator itself. Now the report names the piece that went without one, and nobody takes over a review. A reviewer that could still reach a text it must not see is not started |
| First pass over the fixes | `c4a24af1..80826774` | 4 P1, 5 P2, 2 P3 | Mostly the same points in places that the fixes had not reached, such as the handbook. What the user says about reviewers now wins over the rule |
| Second pass over the fixes | `80826774..eea6c309` | 3 P1, 9 P2, 1 P3 | Sentences on testing and safety that had been shortened for room stand again in full: test the joined version even when nothing conflicted, run the piece's earlier checks again after a fix, check a replaced worker's draft before it is passed on |
| Review of the whole round | `e2777d6e..39c7ff63` | 1 P1, 7 P2, 1 P3 | The P1 was the ledger row again: it was committed before this page. Since then the row and the page have gone into the same commit. Four points declined, see below |
| Challenge of the whole round | `e2777d6e..10d00647` | 4 P1, 3 P2 | A reviewer now runs nothing against live or shared systems. The page for weak hosts says what a reviewer's report is worth when nobody can show which skills it loaded. One point declined, see below |
| Pass over the later changes | `10d00647..027a3cfe` | 1 P1, 4 P2, 2 P3 | Six accepted, one declined. The coordinator looks at a worker's file list for secrets and stray files before it commits and hands it on. "Of any model" allowed the weakest reviewer and is now "even of your model". The reviewer puts every command under a timeout and names what it followed only by hand. The handbook, the plan and this page had each kept an old sentence |
| Second pass over the later changes | `027a3cfe..364b2a15` | 2 P1 | Both accepted, except for one part, see below. A coordinator that is told to wait for the review of a piece would wait for ever where the piece gets none, so the text now says "after its fresh review if any". A list of files does not show a secret inside a file that belongs there, so the coordinator now scans the contents before it hands the piece on |
| Third pass over the later changes | `364b2a15..7b259de5` | 1 P1, 1 P3 | Both accepted. Those words had asked for a scan of the diff, and a diff leaves out files that Git does not track yet. A small test with a made-up `.env` file confirmed it. The sentence now says "new and changed files". "The review" could have meant either of two reviews and is now called `code-review` |
| Fourth pass over the later changes | `7b259de5..21f8f0bb` | No findings | |
| Fifth pass over the later changes | `21f8f0bb..6ecd1cfa` | 2 P2, 1 P3 | All accepted. A new sentence on contradictions left it to the coordinator whether two different numbers fit together, so the reviewer asked for a test that does not depend on its opinion. The next draft has one: does a document say why they differ? The words about which pieces wait for an answer stand again as before, and a figure on this page was put right |
| Sixth pass over the later changes | `21f8f0bb..bd06107f` | 1 P2 | Accepted. The rule about shared numbers had no row in the ledger of changed rules. It has one now, and the text itself did not change |
| Seventh pass over the later changes | `bd06107f..eb4e9193` | 3 P1, 2 P2 | The new line on which work gets a fresh reviewer had been committed first, and the handbook, the ledger row and this page still described the old one. They match now. Two points were about the words. One page for a whole plan could pass for the page of each task, and "the request or its documents" left out what is split between the two. Both are put right |
| Eighth pass over the later changes | `bd06107f..2879e18b` | 3 P2 | Two accepted. The line now speaks of the modules and tasks of this piece, so one short task does not bring a reviewer to every other piece. And it asks for one thing only, more than ten lines, with a page as the example. The third point is about the order of the commits: the ledger check wants a row and the text it points to in the same step. The change lands as one commit, so both are in it |
| Ninth pass over the later changes | `bd06107f..c8d1d3e8` | 1 P1, 2 P2 | The P1 is the order of the commits again, as in the eighth pass. One P2 accepted in part: the ledger row on what a worker reports points to a line of step 2, because the ledger check takes only a list line with a word such as "must" or "never", and the new sentences have none. The row now names the places where they stand. The other one declined, see below |
| Tenth pass over the later changes | `c8d1d3e8..661c285d` | 3 P1, 3 P2 | Five accepted. Two words had been cut, and with them the rule that a fresh reviewer's report is no approval either when it leaves out what it covered and what it could not check. The rule holds again. A single low-risk worker gets a named model like any other. The sentence on who gets a reviewer named an unclear condition, which two findings were about, and now points to the two reasons in the template. The runs behind a new ledger row are on this page now. The sixth finding is the order of the commits again |
| Challenge of the later changes | `c8d1d3e8..76b5d4e5` | 2 P1, 1 P2, 1 P3 | All accepted. The condition for a fresh reviewer stood in three places in different words, and they parted when a brief left the line out, answered wrongly or came back for a fix. There is one condition now. The handbook names the same kinds of work for the strongest and the cheapest model as the skill. Two figures on this page were put right |
| Pass over the fixes | `76b5d4e5..5073ce3d` | 1 P1, 2 P3 | The P1 is a contradiction in the request for this review and not in the skill. The request still asked for a reviewer whenever a brief says nothing, which was the rule one draft earlier. The skill now lets the same two reasons decide. Both P3 accepted: the handbook names the separation of tenants and the rule for high-risk reviews, and this page says which draft each run in Claude Code used |
| Pass over the last fix | `5073ce3d..faeb7544` | 1 P2 | Accepted. The table of the runs in Claude Code called draft 125 the final text. It names the draft now |
| Pass over the results | `e3b0bddf..a971ea9b` | 3 P1, 5 P2, 1 P3 | Six accepted. This page now gives the limit for a single mark of the short situations, which had stood only in the program. One number of pairs was rounded wrongly. The opening says which points were looked at only after the verdict, and out of how many each number is. The plan says for which jobs the cause is known. Two P1 are about the order of the commits: the result files and the last row of this table join at the end. One is declined, see below |
| Pass over the corrections | `b367e0bb..224a8008` | 1 P2 | Accepted, and it is a real weakness of the rule: for a mark that is judged in one situation only, the limit can never be reached. The page now says so, gives the exact chance for the lowest mark, and says how the 16 marks concerned came out |

**Declined, with the reason.**

- *Every change to a piece after its review should get a new fresh reviewer* (raised in six passes). The playbook says when: a piece that is written anew gets one, a fix does not. A fix is checked by the piece's own tests, and the joined change gets the review that its landing needs.
- *A fresh reviewer should be told what the coordinator has already decided* (four passes). Then it would repeat the coordinator's reading, which is the mistake it is there to find. It names the other reading, and the coordinator settles it.
- *The entry and the playbook say different things about a reviewer that fails* (four passes). In the present text they cover two different questions. The entry says that a review which fails twice is reported as missing, and the playbook says what that means for the landing.
- *A reviewer should not get a temporary folder that its brief does not name* (three passes). It applies only when the brief names none, and a reviewer has to write somewhere outside the checkout.
- *Lines that an agent wrote into a plan should not count as the user's.* The brief counts what the request and its documents give, and a plan that the user approved is such a document.
- *A piece that uses another one should wait until the slow check of that other piece has passed.* It starts once the coordinator's own check has passed. Nothing is joined before the slow check passes too, so the worst case is some work done twice.
- *The ledger row on shared numbers should point to the sentence it describes.* The check that follows the pointers accepts only a line of a list with a word such as "must" or "never", and this sentence has none. So the row points to the rule beside it and names the step in words.
- *Every workaround should be a numbered question to the user.* A contradiction or a gap is one, because its source stays wrong until the user corrects it. A workaround with neither behind it, for example for the quirk of a library, is reported with its piece. As a question it would bury the few that the user has to answer.
- *The coordinator should send its own findings while the fresh reviewer is still at work.* A worker that gets two lists one after the other fixes and checks twice. In the test runs a review took about one to three minutes, and the slow check takes two and a half, so waiting costs less than a second round.

The self-check above covers the final text. The two judges read the text of the sixth pass, and the first of them read again what rests on lines that changed after it. After the passes on `39c7ff63` and `10d00647` all findings of the round were sorted by cause before anything was sent out again, as the repository asks when reviews keep coming back with findings. Fifteen of sixteen passes had asked when a fresh reviewer starts, starts again or must not start. The answer had stood in several places, and now stands in one place each in the entry and the playbook.

Results of the third round: `s15-r3-review.json`, `s15-r3-challenge.json`, `s15-r3-delta.json` and `s15-r3-delta-2.json` belong to the review of `c4a24af1`, its challenge and the two passes over the fixes. `s15-r3-review-2.json` and `s15-r3-challenge-2.json` belong to the whole round, and `s15-r3-delta-3.json` to `s15-r3-delta-17.json` to the passes over the later changes, in the order of the table. The first four files name commits that carried a wrong author line and were written again with the same content: `77df6b4b` is now `c4a24af1`, `59ef96c8` is `80826774`, and `e7e1534e` is `eea6c309`.

## Limits

- One maintainer's sessions supplied the complaints, read by one reader.
- The long job is made up, and its pieces are small, alike and independent. "Six to eight workers" was tuned on it. Jobs whose pieces are large or tangled are covered only by the research and the held-back job.
- The one-line fix and the 30-minute look were tuned on the situations that measure them.
- Five runs per group show large effects only. A true difference of one and a half standard deviations is found about two times in three.
- The coordinator writes the brief and its own check, so a misreading gets into both. A fresh reviewer looks for it only where the request and its documents do not give each module or task of a piece more than ten lines. Where they do, nobody looks for it.
- The number ten was not tested. The jobs have one line a piece, or pages of 28 lines and more.
- The second job gave the idea for the reviewer, and the trial runs were made on it, so its figures say little about other jobs.
- On the test machine there is no other model, so the review by another model that comes before landing never ran. The held-back job therefore shows what is left before that review, with either text.
- In two short situations a run with the new text was cut off when the script that starts the runs was stopped by mistake. Neither had a result yet, and both were run again under the same number.
- The smallest Claude model still asks before it starts workers in about half of its answers, although the text says that no question is needed.
- Hosts that keep only the first 5,000 tokens of a skill after their context is shortened lose the later steps. The entry then has to be loaded again.
- The entry is at its limit of 5,000 words. A new rule will need an old one to go.
- The replay scripts, briefs and transcripts are private and `(not committed)`.
