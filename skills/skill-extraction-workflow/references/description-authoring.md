# Description Authoring For Auto-Triggering Skills

Use this when writing or rewriting the YAML frontmatter `description` of a skill that AI clients (Claude Code, Codex, opencode, Gemini CLI, and others) match against user requests to decide which skill to auto-invoke. A skill's `description` is its routing surface — it is executable, not documentation. Get this wrong and the skill never fires, or fires for the wrong asks.

## When this reference applies

- Routing / workflow / cross-cutting skills (e.g. `product-rd-workflow`, `feature-risk-router`, `defect-diagnosis`, `testing-strategy`, `skill-extraction-workflow`, `tighten-doc`, `multi-agent-delegation`, `product-ui-ux-design`).
- Any skill where the same user can phrase the trigger many different ways and the skill must catch most of them.

When this reference does NOT apply:

- Stack-specific implementation skills (`web-react-dev`, `go-microservice-dev`, etc.) where the trigger is usually an explicit technology mention. They benefit from some of these rules but the multi-language utterance discipline below is overkill.
- Skills that are only invoked by explicit slash command and never need to auto-trigger.

## The 4-section structure

Four jobs a description may need to do. Write them as one short line in this order, and leave out the ones this skill does not need:

```yaml
description: "<What this skill does, in plain English>. Load before <the agent's usual first step>. Triggers: <phrase users say>, <phrase>, <phrase>. <Colliding request> → <other-skill>."
```

- **Open in English.** Skill directories and `npx skills add <repo> --list` show the first words to people who do not know the skill. Keep the opening under about 65 characters, so that the strongest trigger phrases still fall within the first 100. A sentence that says when to load the skill moves them back by about 30, which did no harm in a test: with all descriptions cut to 85 characters, 523 of 570 runs were right with six such sentences and 514 without.
- **Say when to load it, right after the opening**, if agents start the work without the skill. Name the step they would otherwise take first: `Load before reading logs or code.` See [When agents start without the skill](#when-agents-start-without-the-skill).
- **List trigger phrases after `Triggers:`**, in the language users type them, separated by a comma and a space. End the list with a period. Put the phrases that no other word in the description covers first.
- **Write everything outside `Triggers:` in English**, including redirects. `check-ccl-skills.sh` rejects Chinese there.
- **Carry over what the old explanation covered.** Subjects named only in the explanatory part also route requests. Before rewriting, list them, keep a trigger for each one the new text no longer covers, and compare old and new wording on a question for each. In one rewrite, dropping a two-word subject this way sent 11 of 40 matching requests to no skill.

`eval-routing.rb` reads the phrases after `Triggers:` to find collisions between skills, so keep that label and separator.

The sections below say what each job is for. They are not headings or sentence openers to copy into the description.

### When agents start without the skill

An agent that thinks it can do the task alone starts at once and never looks at the skill; the [guide to the skill format](https://agentskills.io/skill-creation/optimizing-descriptions) says so too. This happens most when a project has one skill and none of the hooks or session text of the full install.

- **Name the agent's real first step.** For a bug that is reading the log, for new tests it is writing them, for a feature it is reading the code. "Load before writing code" came too late for a feature: the agent first read the code, and loaded the skill afterwards or not at all.
- **Give an instruction, not a hint.** "Load before …" worked better than "Use when something fails", "Load first when something fails", or a time hidden in the opening ("decide what to test before you write tests"). English trigger phrases alone did not help the smaller model.
- **Add it only where runs show a miss.** Each sentence takes about 30 characters of the shared budget. First check that the request really calls for the skill: `code-review` sends the change to another model, so staying out of a plain "review this branch" is right.
- **Test it as a user gets it:** install the one skill with `npx skills add <checkout> --skill <name> --agent claude-code -y`, and compare old and new text on the same requests, in more than one language and on at least two models. Include near misses, and count a load until the first edit, not only in the first call or two.

Measured on 2026-12-26 with Claude Opus 5.6 and Claude Sonnet 5.6, for `defect-diagnosis`, `testing-strategy` and `llm-inference-integration`, on requests that were not used to choose the wording:

- **Requests that call for the skill:** three rounds of 12 new requests, 72 runs a side in each. With the sentence, the skill loaded in 63, 71 and 72 runs; without it, in 48, 64 and 50. The first two rounds each narrowly missed the pass mark set for them in advance. For `llm-inference-integration`, the first round used an earlier wording, and two of its triggers changed after the third; the final text loaded in 47 of 48 runs.
- **Requests that do not call for it:** 24 requests in the last two rounds, 1 of 96 runs with the sentence and 0 of 72 without it, which was run less often.

Three rules follow from the tests:

- **Do not judge the sentence on the requests that you used to choose it.** Three more skills got one. The hardest of them went from 2 to 10 of 10 runs on those requests. On new ones, the three together went only from 63 to 69 of 72, so none of them kept it on that evidence. Two of them got it later, together with a better opening, and were tested on 4 more new requests each: `python-service-dev` then loaded in 24 of 24 runs, against 4 with the old text, and `multi-perspective-research` in 24 of 24, against 7.
- **Cover the plain question, not only the named task.** The opening must fit both. "Research a topic … and write a sourced brief" worked when the user asked for a brief or an article. For "What do we know about whether four-day weeks work?" the agent went straight to the search, and the skill loaded in 0 of 6 runs. The opening now says "Research a question or topic for a talk, report or article. Load before any web search."
- **Do not make room for it by dropping a trigger that was not measured in several wordings.** Without `token 成本`, a question about the cost of tokens reached `llm-inference-integration` in 13 of 20 runs, against 20 of 20 before. Only the full list of routing requests showed it. With the trigger back, it was 20 of 20 again. One wording is not enough: after `新需求怎么做` was dropped, a request with nearly those words was still right in 10 of 10 runs, but "产品刚提了个新需求…" fell from 30 of 30 to 16 of 30.

### Section 1 — Capability one-liner

- One sentence. Names what the skill OWNS and what it ROUTES OUT.
- Product-agnostic phrasing. Do not import business nouns, project paths, repo names, or tool-specific habits from source projects.
- Do NOT stuff a long list of related implementation skill names here — that dilutes keyword density for matching. Implementation routing belongs in the skill body, not the description.
- **Prompt-engineering discipline for the description text itself**: a `description` is a prompt that selects the skill, so write it simple and direct; reach for few-shot phrasings only when the trigger has genuinely confusing edge cases that one-liners cannot disambiguate. Do NOT bake explicit chain-of-thought directives ("think step by step", "reason carefully then …") into the description — for reasoning-capable models they are usually unnecessary and can degrade behavior (OpenAI reasoning guidance); for Claude, prefer general instructions over prescriptive step lists (Anthropic prompting guidance). If a non-reasoning model genuinely needs stepwise scaffolding for a specific task, put that in the task prompt or examples that the skill triggers, not in the description itself — the description's job is to trigger and route, not to dictate cognition.

Good: `End-to-end product R&D workflow: shapes requirements and routes design / architecture / dev / test / review / release / postmortem stages to the right skill.`

Bad: `Use when turning a product idea, feature request, bug, refactor, or release goal into an end-to-end product R&D workflow. Coordinates product clarification, architecture decisions, design readiness routing, implementation skills such as app-cross-platform-dev, web-react-dev, software-architecture, go-microservice-dev, and python-service-dev, testing, code review, release readiness, and postmortem learning.`
(Too long; implementation skill names are noise for trigger matching.)

### Section 2 — `Use when asked to "<quoted phrases>"`

- Quoted, comma-separated. Real utterances people say. Not abstract capability descriptions.
- Include both Chinese AND English variants if either language could realistically appear. Do not assume English-only or Chinese-only.
- Order: strongest phrases first, in either language. A host may cut a long listing, and only the start survives.
- Each phrase should pass the 80% precision threshold (see below). Phrases that don't, must either be dropped or anchored with disambiguating context.

### Section 3 — Proactively invoke when

- Covers indirect signals: user described a situation that the skill owns but did not say the skill's name or any of the quoted triggers.
- Be specific about the situation; vague proactive clauses fire constantly.
- Add a "do not invoke when ..." negative clause for the most likely over-fire case. This is in-section guidance, not a separate Skip-when (Skip-when is about already-named-other-skill, not about ambiguous proactive).

Good: `Proactively invoke when the user pastes a stack trace, error message, failed CI output, alert, or describes unexpected behavior — even when they did not ask for "debugging" explicitly. Run before any fix is proposed.`

Bad: `Proactively invoke when the user shares a draft doc / spec / plan and asks for opinion or review.`
(Too broad — competes with every review-type skill on the same phrasing.)

### Section 4 — Skip when

- Covers situations where another skill clearly owns the ask, with `→ skill-name` pointers.
- Examples use real user phrasings, not abstract criteria.
- This is a divert, not a trigger. The phrases here should NOT appear in the Use-when list — those are mutually exclusive jobs.
- Use this to resolve known collisions with sibling skills.
- **The opening must not claim what the redirect sends away.** "Write or refactor Python services" stood in one description with "Service design or refactor → software-architecture", and "refactor this Python user service" went to the wrong skill in 16 of 20 runs.
- **A trigger must not read like a request for another skill.** With the opening corrected to "Write or change Python code", the same request still went wrong in 11 of 20 runs, because the trigger `重构某个 Python 文件/类/函数` has nearly the same words. With `Python 文件/类/函数内部重构`, which says "inside a file, class or function", it went right in 20 of 20. On four new requests of the same kind it went right in 36 of 40 runs, against 14 with the old description.
- **Repeat a close call at least 20 times.** Two samples of 10 runs had both come out 10 of 10 while that trigger was still wrong.
- **Name the question, not only the tool.** With the trigger `node:test`, a question about its commands and mocks went to `testing-strategy` in 12 of 20 runs; with `node:test 命令与 mock` in none of 30.

Good: `Skip when the ask is already scoped to one stack (e.g. "fix this React render bug" → web-react-dev; "add a GORM index" → go-microservice-dev; "调下这个按钮间距" → product-ui-ux-design), or when the user is reporting a defect / failure / regression → defect-diagnosis owns reproduction and root cause first.`

## Body routing pointers: the quadruple

The description is not the only routing surface an author writes: skill/reference BODY text routes too, through cross-skill and cross-reference pointers ("route to X", "read Y before Z"). Tier-1 static analysis parses only the description, so body pointers are held to an authoring contract instead:

- **Every cross-skill or cross-reference routing pointer in body text must carry the routing quadruple**: trigger (when to go read the other surface), scope (which file or small subset), output (what decision/artifact to extract), and return point (where to resume in the owning workflow). A pointer whose parts are obvious from sentence position may state them compactly ("at step 3, read X's §Y for the Z decision, then continue step 4").
- A bare "refer to X if useful" / "参见 X" with no trigger and no extraction target is never a landing shape: such pointers rarely fire, and when they do fire they read too much (source-observed: unbounded pointers were the dominant dead-routing shape in an adopting skill pack; the pack that enforced the quadruple had two verified adopters and no dead pointers).
- The description-side Skip-when `→ skill` idiom already satisfies the quadruple (trigger = the skip condition, scope = the target skill's entry, output = ownership transfer, return = none) — no extra wording needed there.
- Detector pairing: a pointer that routes but is never read shows up as the **silent skip** failure mode in `eval-routing.md`'s failure-mode vocabulary (B-side probes / Tier-3 traces), not in Tier-1/2 — fix the pointer's trigger and scope, not the description.

## Precedence against session-injected process skills

A routing / workflow skill competes not only with sibling skills but also with process-discipline skills that some hosts INJECT at session start with very forceful language (e.g. a brainstorming skill whose description says "MUST use before creating features / adding functionality"). At initial routing time the router primarily sees skill names, descriptions, and host/session rules — the workflow body has not loaded yet, so an "Entry precedence" paragraph in the body does NOT win the routing decision. If your routing skill should own the entry point for a request class that an injected process skill also claims, the description must:

- Carry the high-frequency delivery utterances in the languages users actually type for this skill (include CN + EN only when both are real high-frequency forms), phrased the way they phrase them ("加个功能", "实现/接入某能力", "add a feature"). Each phrase must still pass the 80% precision threshold (above) — anchor a broad delivery phrase to the owned request class rather than dropping it in bare. An injected skill that literally matches "adding functionality" otherwise wins on the unanchored generic phrase.
- State scoped entry ownership for this request class, and describe the process skill as an internal step ONLY when that is actually true under the host's rules — do not teach a blanket priority claim over an injected skill the host may still require. Scope it ("for feature/requirement delivery") so it does not over-claim against pure process-only asks (e.g. retro → skill-extraction-workflow).

For teammates using the shared skill on description-based routing hosts, this is a zero-config fix: it ships in the description and avoids per-project memory or CLAUDE.md overrides. Validate it like any routing-surface change (dual-track challenge below).

## Trigger phrase quality: the 80% precision threshold

A quoted trigger phrase should belong to its skill in at least 80% of real-use contexts. If a phrase would commonly mean something else, it must be DROPPED or ANCHORED.

**Activation is closer to keyword match than semantic match** — a public sandbox measurement (2025-2026; sources/locators in the specs ledger) found prompts containing a skill's name or a distinctive description token activate near-100% while conceptual paraphrases activate near-0%; a second independent eval corroborates the keyword-dependence and adds that routing accuracy degrades as the installed-skill count nears ~20 similar skills, recovering when consolidated to ~12.

- Both findings are host/model/catalog-conditional: treat them as directional and do not rely on the numbers without reproducing against your own catalog. Two consequences for authoring: (a) the description must contain the distinctive tokens users actually type (measure real utterances, don't invent vocabulary — the discovery-vocabulary rule); (b) when routing degrades across the catalog, merging/pruning similar skills beats adding more trigger words to each.

### Drop (too generic, no rescue possible)

- `"改下样式"` — almost always means "change CSS now", which is implementation, not design ownership. Drop.
- `"怎么验证"` — covers release verification / smoke checks / deploy status / test planning — too broad. Drop.
- `"梳理一下"` — could be requirements, architecture, code, or doc — too broad. Drop.
- `"重写下"` — in code-review context, this means rewrite the code, not the doc. Drop.
- `"感觉怎么样"` — open evaluative question for any artifact. Drop.
- `"批量处理这批任务"` / `"parallelize this"` — can mean shell batching, code concurrency, data-pipeline parallelism — not necessarily agent dispatch. Drop.
- `"bug report"` — collides directly with bug-diagnosis territory; do not put in product-workflow proactive. Drop or move to Skip-when as a route pointer.

### Anchor (add disambiguating context)

When the bare phrase is too generic but a slightly longer version is clearly in-scope:

- `"重写下"` → `"重写下这个文档"` (anchored to docs)
- `"错误提示怎么写"` → `"用户看到的错误提示怎么写"` (anchored to user-facing surface, not API/CLI/log)
- `"怎么验证"` → `"测试层面怎么验证"` (anchored to test-layer planning)

The anchor must shift the surface meaning, not just add a noun.

### Keep (already specific enough)

Phrases that are tightly bound to one skill's territory:

- `"这个 bug 怎么修"`, `"为什么挂了"`, `"昨天还好好的"` — clearly defect-diagnosis.
- `"复盘"`, `"沉淀经验"`, `"总结经验教训"` — clearly skill-extraction-workflow.
- `"这个页面怎么设计"`, `"设计走查"`, `"设计验收"` — clearly product-ui-ux-design.
- `"立项"`, `"新项目怎么搞"`, `"让我们做一个 X"` — clearly product-rd-workflow.

## Length discipline: 800-char cap, 5,500 in total

All descriptions share one host listing, so `scripts/check-size-budget.sh` also blocks a change that raises their total above 5,500 characters. Aim for 110–270 characters each; `skill-listing-budget.md` has the measurements.

The repo validator enforces an 800-character maximum on `description` (parsed as YAML): `check-ccl-skills.sh` fails with `description_too_long_for_opencode` above 800 chars and warns with `description_long_for_opencode` above 600, because longer descriptions dilute the trigger signal and can be truncated in host skill listings. If either threshold changes, update this section in the same diff — this file is the pre-edit reading for description authors and must not drift from the executor again. Practical tips when you exceed:

- Move route-pointers from the Proactively-invoke clause INTO Skip-when. Skip-when's job is to list "go elsewhere" targets, so route pointers fit naturally there and save proactive-clause room.
- Drop redundant proactive triggers (e.g. "right before a doc lands in a shared workspace" was vague and removable in `tighten-doc`).
- Drop weak quoted phrases first, not strong ones. Use the 80% threshold to decide which are weak.
- DO NOT shorten the capability one-liner — that's the routing anchor. Trim the lists instead.

## Don'ts

- Don't stuff implementation skill names in the description. They belong in the body. The description must compete with sibling skills on keyword density.
- Don't list every possible synonym. Pick the realistic ones; over-listing dilutes precision.
- Don't write the Proactively-invoke clause as "...and asks for opinion or review" — that hijacks every review-type sibling.
- Don't use abstract capability words like "comprehensive", "robust", "nuanced" — they don't help routing models match against utterances.
- Don't make the description claim something the skill body contradicts. Cross-check: if description says "X is in scope", the body must not say "for X, route to Y".
- Don't put advisory-only language in Skip-when (e.g. "consider whether..."). Skip-when must name concrete routing targets.
- Don't add new sanitized labels (angle-bracket capability tokens like `<some-capability>`) without registering them in the maintainer's private alias YAML first. See R0 in the parent skill.

## Validation checklist

Before committing a description rewrite:

- [ ] YAML parses with `YAML.safe_load(frontmatter_raw, aliases: false)`. Validators must rescue `Psych::Exception` (covers `SyntaxError` AND `BadAlias`), not only `Psych::SyntaxError`.
- [ ] `desc.length <= 800` chars after YAML parse, and the total over all skills stays within 5,500.
- [ ] The description is on one line: one host adapter reads only the line that starts with `description:`.
- [ ] An English statement of what the skill does leads, then when to load it if agents start without it, then `Triggers:`, then redirects for real collisions. No Chinese outside `Triggers:`. The four-section form (capability / Use-when / Proactively-invoke / Skip-when) is a checklist of what to consider, not text to spell out.
- [ ] Every quoted Use-when phrase passes the 80% precision threshold or is anchored.
- [ ] Proactively-invoke clause has a "do not invoke when ..." negative or a "Skip when ..." reverse-trigger covering the most likely over-fire.
- [ ] Skip-when names concrete `→ skill-name` targets, not abstract criteria.
- [ ] No business nouns, project paths, repo names, or source-team identifiers leaked.
- [ ] Description doesn't contradict the skill body — grep body for the capability words in the description; any "this skill does not own X" lines in body must match Skip-when in description.
- [ ] No new angle-bracket sanitized labels (`<...>`) appear in the description that are not registered in the maintainer's private alias YAML (see R0).
- [ ] If this is a routing/workflow skill, descriptions cover at least 2–3 sibling collision cases in Skip-when (real collisions, observed or likely).
- [ ] If there is an observed or likely routing collision with a named injected process-skill class (e.g. an injected brainstorming/scope-shaping skill) over the same request class, the description carries native-language delivery utterances (80%-precise or anchored) AND a scoped entry-ownership clause (see "Precedence against session-injected process skills"). Do not add this for merely theoretical overlap.
- [ ] Sanity check: read the description as a future AI router would. Would it pick this skill for the intended utterances and reject for the unintended ones? If unclear, the description is too vague.

## Iterative challenge discipline

A description rewrite is a routing-surface change, not a wording-only edit. The wording-only exception in the dual-track-review-gate (`references/dual-track-review-gate.md`) does NOT cover description rewrites. Run an adversarial challenge against the new description that explicitly asks:

- Do any quoted phrases collide with sibling skills?
- Does the Proactively-invoke clause over-fire on common situations?
- Does the description claim anything the body contradicts?
- Are there utterances in the skill's intended territory that none of the triggers would catch?

Re-run the challenge after each fix-up. Multiple rounds are normal: in practice 2–3 iterations land a stable description.

## Iteration after deployment

Even a carefully written description will miss real-user phrasings. Plan to collect actual miss / over-trigger reports for 1–2 weeks after landing, then increment the trigger list and Skip-when based on data. Do not pre-emptively stuff in every imaginable phrase — that fails the 80% threshold and creates new collisions.

## Routing-miss fix checklist — the three axes (relocated from `SKILL.md`)

The Core Rule names the axes; this section carries the checks and the observed failure shapes. Walk all three before any `description`/trigger edit lands; a repeated miss of the same request type across two rounds means the previous fix skipped one.

### (a) Coordinator-vs-executor

- A fix that advertises the request type only on the executor's description is incomplete: *multi-stage deliveries* of that type (spec → plan → test-first → impl → verify) keep auto-routing to the executor and skip the coordinator's lifecycle gates.
- Check 1 — does the coordinator's description advertise this request type with a scale qualifier — narrow/single-file work goes to the executor, multi-stage/cross-cutting work to the coordinator?
- Check 2 — does the body claim ownership that the routing surface leaves out (a body↔description contradiction)?
- Check 3 — when the description paraphrases a body trigger or skip-condition that has **multiple clauses with different scopes** (clause 1 fires on *any edit* of a surface, clause 2 only on a *semantics change*), preserve each clause's scope separately; collapsing a multi-scope trigger to its most salient clause silently over- or under-fires. The body trigger is the primary source, so re-read every clause (the first reading is hypothesis-grade) before asserting the description over/under-covers it or rewording it.
- Resolve all three checks, or record for that owner why the coordinator stays `unchanged`.
- Failure shape: a trigger word ("重构"/refactor) was added to stack `*-dev`/`*-architecture` descriptions while the coordinator workflow's description never advertised it, even though the coordinator's BODY already claimed ownership — a body↔routing-surface contradiction that kept multi-stage refactor deliveries on the executor.

### (b) Utterance-variant

- The same delivery type arrives under many utterances — the canonical name PLUS restart / redo / from-scratch / continue variants. A *refactor delivery* arrives as "重构 X" but also "重新开发", "完全重新开始", "推倒重来", "清除代码重新开发", "redo/rewrite from scratch"; advertising only the canonical phrase leaves the variants unmatched, so the workflow silently fails to auto-trigger on them.
- Enumerate the restart/redo/continue variants of the request type and add the high-value ones within the 800-char cap; overflow goes to the body's entry-precedence text.
- Failure shape: a repeated miss of the SAME delivery type arriving via a different utterance across rounds — the axis was skipped the first time.

### (c) Listing budget (Claude Code)

- Before fixing a routing miss with a trigger-word edit, check whether the skill's description was even IN the host listing; a name-only entry voids a keyword-based fix while the skill stays reachable by explicit `/skill-name`.
- Evidence bar (do not over-apply as a catch-all): treat budget-dropped as established only on concrete evidence — this turn's listing shows that skill as name-only, `/doctor` output, or other host-listing proof. Absent that, treat it as a hypothesis and STILL do the (a)/(b) fix; a *visible* description misjudged as name-only is the reverse trap.
- Corollaries: a routing/bootstrap doc that assumes "every description is always visible" is wrong under budget pressure and must not be a low-traffic gate skill's sole discovery path; on non-Claude-Code hosts check the host's own listing behavior against its primary docs — any LLM's "it's a host bug" guess is hypothesis-grade until so checked.
- Mechanism, cold-start trap, and levers: `skill-listing-budget.md`.

## Routing-Miss Three-Axis Inline Clauses (Relocated Detail)

- **(a) Coordinator-vs-executor:** the owner-generalization map MUST ask whether a lifecycle-COORDINATOR/router owner (e.g. `product-rd-workflow`) also needs the trigger, not only the stack/EXECUTOR owner — a fix that advertises the request type only on the executor leaves *multi-stage deliveries* of that type skipping the coordinator's lifecycle gates; check that the coordinator's description carries it with a scale qualifier (narrow/single-file → executor; multi-stage/cross-cutting → coordinator), that no body↔description contradiction remains where the body claims ownership the routing surface omits, and — when the description paraphrases a body trigger with **multiple clauses of different scopes** — that each clause's scope is preserved separately (the body trigger is the primary source; a first reading of it is hypothesis-grade); resolve all, or record per-owner why the coordinator is `unchanged`. **(c) Listing budget (Claude Code):** check whether the skill's description was even IN the host listing — a name-only entry silently voids a keyword-based fix (the skill stays reachable by explicit `/skill-name`) — but conclude budget-dropped only from concrete evidence (this turn's listing shows it name-only, `/doctor` output, other host-listing proof) and STILL do the (a)/(b) fix regardless; a routing/bootstrap doc must not assume every description is always visible, and on non-Claude-Code hosts verify the host's own listing behavior from its primary docs (an LLM's "host bug" guess is hypothesis-grade).
