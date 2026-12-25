# The theory behind the skills

Every hard rule in a skill has a reason. For each of the most important ones, this page gives the idea behind it, the rule in short, and where you can read more. It helps you when you wonder why a rule exists, and when you want to change one.

[Three ideas](#three-ideas-behind-all-skills) are behind all skills. After them come [the skills one by one](#the-skills-one-by-one), in the same order as in [All skills](SKILLS.md). The last two parts are for people who change a skill: [where our rules come from](#where-our-rules-come-from), and [what to do when you change one](#when-you-change-a-rule). How the whole repository is built is in [Architecture](ARCHITECTURE.md).

## Three ideas behind all skills

| Idea | What it means here | Where it comes from |
|---|---|---|
| **The team learns, not only the person** | After a failure, the team changes something that prevents the next one. A success that can be repeated becomes the normal way of working. Otherwise both are forgotten when the people or the project change. We also look at later tasks to see whether they really go better | It resembles [double-loop learning (Argyris)](https://hbr.org/1991/05/teaching-smart-people-how-to-learn). We noticed that afterwards |
| **Evidence before you say that something is done** | "Done", "fixed" and "covered" need evidence from the work itself: how it was before, criteria that were fixed before the change, and the result as you can see it now | Our own rule |
| **Keep the damage small, and keep a way back** | Before you do something risky, limit what it can reach, and make sure that you can undo it: a worktree for each change, a plan for the rollback before more users get a release, a look at the files before you delete a folder | Our own rule |

## The skills one by one

The last column of each table shows where a rule comes from:

| Mark | What it means | If you want to change the rule |
|---|---|---|
| **Core 🔗** | The skill was built on this source, and says so | Read the source first |
| 🔗 | The skill itself names this source, with a link, or with a title or number that leads to exactly one document | Compare the rule with the source |
| No mark | The skill does not name the source. The rule comes from our practice, and the source is something to read about the same idea | Do not take the source as the reason for the rule |
| Our own rule | No theory or study stands behind it. It works for us, and we agreed on it | If you know something better, change it |

A rule also depends on the task, on what your coding tool can do and on what your team has agreed on. Look at these too before you apply it.

### Requirements

| Skill | The idea | The rule in the skill | Source |
|---|---|---|---|
| `product-rd-workflow` | Every architecture decision gives up one quality to get another. Without common words for these qualities, people can only argue about whether a design is "good" | A technical solution names the important decisions and the alternatives that were rejected | [ISO/IEC 25010:2023](https://www.iso.org/standard/78176.html) 🔗, and the quality attributes of the Software Engineering Institute, SEI (Bass and others) |
| `product-rd-workflow` | To see how well a team delivers, look at speed and stability together | The skill uses the five metrics of DORA, a research program about how teams deliver software. [Its page on delivery](../skills/product-rd-workflow/references/delivery-lifecycle.md) defines them and says how not to use them | DORA: [the metrics](https://dora.dev/guides/dora-metrics/) 🔗 and [their history](https://dora.dev/insights/dora-metrics-history/) 🔗 |
| `requirement-intent` | What people say is not always what they want. You have to dig for requirements | A vague wish is divided into what is known, what is unknown, the steps that users go through, what is not a goal, and what has to be decided | [ISO/IEC/IEEE 29148:2018](https://standards.ieee.org/ieee/29148/6937/), the part on eliciting requirements |
| `requirement-baseline` | If you plan the future without knowing the present, you change something that exists only in your head | First comes how it works today, then how it should work. Missing facts are written down as missing | "As is" and "to be" in business process modeling, a common practice without one main source |
| `requirement-scope` | The goal and the limits decide the scope. If the time or the money is fixed, ask first how much you want to invest: the "appetite" | The skill says what belongs to the change and what does not, and what comes in the first version and what comes later. It asks for an appetite only if somebody is going to build the change. If you only want to know what a change would affect, you do not need one | [Shape Up](https://basecamp.com/shapeup/1.2-chapter-03) 🔗 for the appetite; [MoSCoW (DSDM)](https://www.agilebusiness.org/dsdm-project-framework/moscow-prioritisation.html) for priorities |
| `requirement-doc-writer` | You must be able to see that a requirement is **not** met | "The feature works" is not an acceptance criterion. Each feature needs one that can fail | [Falsifiability (Popper)](https://plato.stanford.edu/entries/popper/); [Given-When-Then](https://martinfowler.com/bliki/GivenWhenThen.html) for describing behavior |

### Design

| Skill | The idea | The rule in the skill | Source |
|---|---|---|---|
| `product-ui-ux-design` | Design starts with the people who use the product, their task and their situation. Nothing is easy to use in general, only for certain people in a certain situation. A list of heuristics does not prove it, and neither does a main path that looks good | Write down what you expect in a way that somebody can observe. Then choose the tests, run them in the real client, and judge only the version that you ran. You also have to think of empty, loading, error and recovery states and of all screen sizes, but this alone is not enough. Heuristics only help you find risks | [ISO 9241-210](https://www.iso.org/standard/77520.html) 🔗, [ISO 9241-11](https://www.iso.org/standard/63500.html) 🔗, [WCAG 2.2](https://www.w3.org/TR/WCAG22/) 🔗. The skill says [what each source can prove](../skills/product-ui-ux-design/references/external-ui-ux-quality-benchmarks.md) and [how design, tests and acceptance follow each other](../skills/product-ui-ux-design/references/delivery-contract.md) |

Sources about design do not all have the same weight:

- The success criteria of WCAG, the W3C's guidelines for accessibility, are requirements. The [ARIA Authoring Practices Guide](https://www.w3.org/WAI/ARIA/apg/about/introduction/) 🔗 shows how to build something accessible. It is not a design system, and its code is not ready for production.
- The [Design Tokens Format Module 2025.10](https://www.w3.org/community/reports/design-tokens/CG-FINAL-format-20251028/) 🔗 is the final report of a community group. It is not a W3C standard, and it is not on the W3C's track towards one.
- Studies such as those by Sweller, Faulkner and Tversky hold for their participants, tasks and material. Norman's "signifier" is a way of looking at things. This is why no skill accepts or rejects a design by a rule such as "five test users are enough" or "people must understand the page within five seconds", or by a law with somebody's name.
- [Apple's 44 × 44 pt for buttons](https://developer.apple.com/design/human-interface-guidelines/buttons) 🔗 and Android's 48 × 48 dp are the advice of two vendors for their own platforms. Do not take the average, and do not make one of them a rule for every platform.

### Architecture

`software-architecture` rests on two ideas:

- **[Bounded context](https://martinfowler.com/bliki/BoundedContext.html) 🔗:** separate services where the language and the responsibility change, and not where one technical layer ends.
- **[Conway's law](https://martinfowler.com/bliki/ConwaysLaw.html) 🔗:** a system comes to look like the way its builders talk to each other.

The skill therefore wants the boundaries, the contracts and the owner of each kind of data to be settled before somebody writes code. What makes a good contract or a good owner is our own rule.

The skill takes only a part of each source, and says which:

- From these two, it takes only the criteria for a boundary, and neither the whole strategic design of domain-driven design nor the "inverse Conway maneuver", that is, changing the teams to get a certain architecture. See `go-architecture-playbook.md` and `python-architecture-playbook.md` in its `references/`.
- From [Hexagonal Architecture (Cockburn)](https://alistair.cockburn.us/hexagonal-architecture/) 🔗, it takes only the idea of where ports and adapters belong: the interfaces of the core, and the code that connects them to databases, queues and other systems.
- [End-to-End Arguments in System Design (Saltzer, Reed and Clark, 1984)](https://web.mit.edu/Saltzer/www/publications/endtoend/endtoend.pdf) 🔗 is behind the recipe for processing a message exactly once: only the programs at both ends can make sure of that. What a message broker offers for it is, in the words of the paper, an "incomplete version" that "may be useful as a performance enhancement". See `event-driven-architecture.md`.
- [NIST SP 800-88 Rev. 2](https://csrc.nist.gov/pubs/sp/800/88/r2/final) 🔗 says when destroying a key counts as deleting the data. See `multi-tenant-isolation.md`.
- [`method-grounding.md`](../skills/software-architecture/references/method-grounding.md) compares the other rules with public sources, among them Parnas, Helland, Twelve-Factor and the zero trust architecture of NIST. The rules came first, and the page says what each source supports.

### Code

| Skill | The idea | The rule in the skill | Source |
|---|---|---|---|
| `go-microservice-dev`<br>`python-service-dev` | Dependencies point inwards, access to data stays at the edge, and code for a contract is generated from one source | The code follows the architecture decisions and does not move a boundary along the way. Data access, dependency injection and generated code fit the layers that were agreed | [Clean Architecture](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html) and [Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture/) |
| `nodejs-service-dev` | A few threads serve all requests. A long callback, a queue without a limit, or work that nobody waits for slows down every other request | Keep to the contracts of the runtime and the modules. Use asynchronous I/O, backpressure and worker pools with a limit, as the work needs it. Pass on a cancellation, and check that everything is cleaned up | [Don't block the event loop (Node.js)](https://nodejs.org/en/learn/asynchronous-work/dont-block-the-event-loop) 🔗. `references/source-map.md` in the skill has the sources for other statements about the runtime. The rules for layers and lifecycles are our own |
| `typescript-dev` | Types are gone when the program runs. They say nothing about data that comes from outside | Data from outside is `unknown` until it has been parsed, once, where it enters. A cast or an `any` needs a reason | [Design goals of TypeScript](https://github.com/microsoft/TypeScript/wiki/TypeScript-Design-Goals) 🔗; [Parse, don't validate](https://lexi-lambda.github.io/blog/2019/11/05/parse-don-t-validate/) 🔗 |
| `web-react-dev` | React escapes text by itself. The risk is where you hand it HTML or a URL | Protect `dangerouslySetInnerHTML` and similar places separately | [Injection, A03 in the OWASP Top 10 of 2021](https://owasp.org/Top10/2021/A03_2021-Injection/) |
| `app-cross-platform-dev`<br>`miniapp-product-dev` | The platform decides what an app can do and what passes its review. You cannot work around that, and you should not guess it | What counts as proof depends on the client: a device, a simulator or the developer tools | [Apple Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines), [Material Design 3](https://m3.material.io/), [the rules for WeChat mini-programs](https://developers.weixin.qq.com/miniprogram/product/) |
| `terminal-cli-dev` | A terminal has a state. A saved string does not prove that an interactive screen works | Interactive screens are tested in a pseudo-terminal from start to end. A test checks that the terminal is restored afterwards, and somebody tries it once in a real one | [ECMA-48](https://ecma-international.org/publications-and-standards/standards/ecma-48/), [POSIX `termios`](https://pubs.opengroup.org/onlinepubs/9699919799/basedefs/termios.h.html), and [clig.dev](https://clig.dev/) for commands |
| `llm-inference-integration` | What comes from a search, a tool or a model is data that you cannot trust until it has been checked | Check it before it leads to an action that needs special rights. When in doubt about security, permissions or a tool call, the answer is no | Anthropic's documentation, for example on prompt caching and extended thinking 🔗; [RFC 7396](https://www.rfc-editor.org/rfc/rfc7396) 🔗 for JSON merge patches |

### Tests

| Skill | The idea | The rule in the skill | Source |
|---|---|---|---|
| `testing-strategy` | The test pyramid: for each risk, use the cheapest kind of test that would really show the problem | Every important scenario has at least one automated check, at the lowest level of the pyramid that can prove it. A mock does not prove that the parts work together | [The Practical Test Pyramid (Ham Vocke)](https://martinfowler.com/articles/practical-test-pyramid.html) 🔗 |
| `testing-strategy` | Whether it is a unit test or an end-to-end test does not tell you how far you can trust it. Does the expected result come from somewhere other than the code? Would the test notice a mistake? | Compare a migration or a rewrite with the old version. If the input can be anything, use property tests or fuzzing. If only certain values are allowed, compare with an independent list of them. Break the code on purpose, and see that the important tests fail for the right reason. There is no fixed target for the share of such changes that the tests must catch, the mutation score | In the skill: [core rules](../skills/testing-strategy/SKILL.md#core-rules), [breaking the code on purpose](../skills/testing-strategy/references/run-killing-mutation-walk.md), [lists of allowed values](../skills/testing-strategy/references/design-closed-contract-oracles.md), [checks of the architecture](../skills/testing-strategy/references/fitness-functions.md) |
| `test-artifact-management` | A test case is worth keeping. It is linked to its test code, and it has a status | Each test names the ID of its case. When a case is retired, its tests go too; they are not just skipped | Level 1 of [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) 🔗, a list of security requirements, is the starting point for security cases |
| `defect-diagnosis` | A human mistake is a symptom. Look for the place where it could have been prevented | "Somebody was careless" is not a root cause. An incident gets a postmortem without blame, and the fix closes the gap in more than one place | [Google SRE on postmortems](https://sre.google/sre-book/postmortem-culture/) 🔗; the 5 Whys from the Toyota Production System |

### Reviews

| Skill | The idea | The rule in the skill | Source |
|---|---|---|---|
| `code-review` | You find the mistakes that you can see. Somebody else finds the ones that you cannot see. Neither replaces the other | First check your own change, for every skill that it touches and for every risk, and run the tests. Then freeze it, and let a model from another family review it. Check each finding against the code. No review gives permission to merge | [What to look for in a code review (Google)](https://google.github.io/eng-practices/review/reviewer/looking-for.html), a light form of what began with Fagan's inspections. The other model family and the frozen version are our own rules |
| `grill-me` | The devil's advocate disagrees in order to help, and asks about things that everybody takes for granted | Question a plan point by point, with one question at a time, and do not write the solution | Socratic questions; "Devil's Advocacy" in the [Tradecraft Primer of the CIA](https://www.cia.gov/resources/csi/static/955180a45afe3f5013772c313b16face/Tradecraft-Primer-apr09.pdf) |
| `feature-risk-router` | Not every change needs the same checks. First find out how risky it is | Money, permissions, the separation of data, changes that cannot be undone, and AI with a large effect get a risk level before the work starts | The risk levels are our own. Threat models use the [OWASP Top 10](https://owasp.org/Top10/) and STRIDE, a list of six kinds of threats |
| `multi-perspective-research` | Good research comes from questions that are asked from **different points of view**. Wording one question better does not help much | First list the points of view, by role or position. Each one asks and collects evidence by itself, and the results come together at the end. Asking the same question in other words does not count as another point of view | **Core 🔗:** [STORM (Shao and others, NAACL 2024)](https://aclanthology.org/2024.naacl-long.347/) and [Co-STORM](https://arxiv.org/abs/2408.15232). The skill also names evidence against it 🔗: [Smit and others, ICML 2024](https://arxiv.org/abs/2311.17371) and [Stop Overvaluing Multi-Agent Debate](https://arxiv.org/abs/2502.08788) found that a debate between several personas of one model is often no better than this model alone. So the points of view must bring different sources, and not only different personas |
| `multi-perspective-research` | What you find depends on where you look. Decide on the question and the kinds of sources before you search. Otherwise, whatever you happen to have becomes the limit | Before the search, fill in a table with at least four kinds of evidence: hints from the user, official first-hand sources, independent sources, and evidence against the idea. Each kind has a condition for when it is done | We changed the skill after reading these, see [Research coverage](../skills/skill-extraction-workflow/references/external-practice-controls.md#research-coverage) 🔗: the [PRISMA 2020 checklist](https://www.prisma-statement.org/s/PRISMA_2020_checklist-ab3g.pdf) and [chapter 4 of the Cochrane Handbook](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-04) for the way to search, the [UK government's guide to institutional analysis](https://www.gov.uk/government/publications/understanding-institutional-analysis/understanding-institutional-analysis) for comparing different sources, the [Tradecraft Primer of the CIA](https://www.cia.gov/resources/csi/static/955180a45afe3f5013772c313b16face/Tradecraft-Primer-apr09.pdf) for competing explanations, and OpenAI's guide to deep research, which is no longer online, for which sources come first |

### Releases

| Skill | The idea | The rule in the skill | Source |
|---|---|---|---|
| `release-coordination` | The deployment pipeline: build once, take the same build through all environments, and let it pass a check only with evidence | A release has a fixed order: agree on the scope, merge to main, tag, build for production, collect the evidence, and close the release | [Deployment Pipeline](https://martinfowler.com/bliki/DeploymentPipeline.html), after Humble and Farley |
| `release-doc-writer` | A release leaves a written record, so that people can see later what happened | A launch document says what is released, what changed, and how it was checked | Our own rule |
| `platform-release-engineering` | Progressive delivery: more users get a change because the evidence is good, and not because time has passed | The next step is allowed only if the measured values, such as the error rate, are within their targets. The plan for a rollback exists before the first step | Progressive delivery; [RFC 8628](https://www.rfc-editor.org/rfc/rfc8628) 🔗 for sign-in codes that you read on one device and enter on another: whoever sees such a code must not be able to use it |

### Operations

| Skill | The idea | The rule in the skill | Source |
|---|---|---|---|
| `platform-observability` | Measure what the users notice. An alert must tell somebody what to do | An alert for a reliability target (SLO) is based on what the users notice, measured as an SLI. A warning about capacity or about a failure that is about to happen can use internal numbers, but it needs a reason, an action and an owner | Google SRE: [service level objectives](https://sre.google/sre-book/service-level-objectives/), and [monitoring distributed systems](https://sre.google/sre-book/monitoring-distributed-systems/) 🔗 |
| `platform-service-connectivity` | Calls between services follow the contract of the platform. Only the real path of a request shows whether two services fit together | Do not bypass what the platform sets up: encryption between services (mTLS), and lanes, which send marked requests to a version under test. If a service name is refused, first find the layer that refuses it, and then correct the name or map it to another one | [RFC 9113](https://www.rfc-editor.org/rfc/rfc9113.html#section-8.3.1) 🔗 and [RFC 3986](https://www.rfc-editor.org/rfc/rfc3986.html#section-3.2.2) 🔗 define the authority of a URI. DNS, TLS, SDKs and proxies have limits of their own. The defaults of the platform are our own rules |

### At every stage

| Skill | The idea | The rule in the skill | Source |
|---|---|---|---|
| `worktree-isolation` | `main` can be released at any time. People who work at the same time do not get in each other's way. Before something is deleted, you know how to get it back | Every change in this repository has a worktree and a branch of its own. Before you remove a worktree, look for files that Git ignores. Never force the removal, and delete the branch with `git branch -d` instead of `-D`. The [cleanup page](../skills/worktree-isolation/references/merge-and-teardown.md) has the steps | Our own rules. [Trunk-based development](https://trunkbaseddevelopment.com/) also wants small and frequent merges, but lets small teams commit to the trunk directly |
| `multi-agent-delegation` | One agent divides the work and puts the results together (orchestrator and workers). Divide where the parts do not depend on each other, and not only because there are many tasks | If parts share something or need an order, do them one after the other. A worker gets only the tools that its part needs | [Building effective agents (Anthropic)](https://www.anthropic.com/engineering/building-effective-agents), which describes this pattern and four others: prompt chaining, routing, parallelization, and evaluator-optimizer |
| `agents-file-coverage-gate` | An agent finds a contract in every folder with source code | In this repository, the root and every folder with source code need an `AGENTS.md`. The check can create drafts and run in CI | The [AGENTS.md convention](https://agents.md/) 🔗 allows such files in the root and in folders. Which folders need one, and that a missing one stops a merge, are our own rules |
| `tighten-doc` | A document serves one way of reading. If a tutorial is also a reference, it helps nobody | Decide what you are writing: a tutorial, a how-to guide, a reference or an explanation. Put the conclusion first, and write one point per line | [Diátaxis](https://diataxis.fr/) 🔗 for these four kinds; Strunk, "The Elements of Style", as far as it fits Chinese work documents |

`skill-extraction-workflow` rests on more sources than any other skill:

| The idea | The rule in the skill | Source |
|---|---|---|
| A result usually has several causes that come together. "Somebody was not careful" does not explain a failure, and "we did well this time" does not explain a success | First find out what happened, and which version really ran. Then look at the decisions that people made at the time, at conditions that already existed, and at controls and feedback. For a failure, find a place where it can be prevented. For a success, find out what made it work, check that it was not luck, and keep it | **Core 🔗:** Leveson, [Engineering a Safer World](http://sunnyday.mit.edu/safer-world.pdf): the "root cause" is only the place where somebody stopped asking, and an accident means that a control was too weak. Cook, [How Complex Systems Fail](https://how.complexsystems.fail/): a visible failure always has several causes. Also Reason, [Human error: models and management](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC1117770/), Dekker, "The Field Guide to Understanding Human Error", and [Google SRE on postmortems](https://sre.google/sre-book/postmortem-culture/) |
| One chain of "why" is a way to begin. It stops at symptoms, depends on what the person who asks knows, gives a different answer each time, and finds only one cause | If a failure is not trivial, list several factors: triggers and routing, an outdated idea of the process, missing checks, missing feedback, conditions that already existed, and why nobody noticed | The 5 Whys (Taiichi Ohno, Toyota Production System), and [The problem with "5 whys" (Card, 2017)](https://pubmed.ncbi.nlm.nih.gov/27590189/). The skill also says that there is little evidence for the story that Sakichi Toyoda invented them in the 1930s |
| Learn from normal work too: what went well, why, and how can we keep it? | A success becomes a rule only if you can say why it worked, show that it was not luck, and name the place where the rule belongs. Failures, reviews, recurring problems and comparisons with others can also lead to a new rule | Hollnagel and others, [From Safety-I to Safety-II](https://www.skybrary.aero/sites/default/files/bookshelf/2437.pdf) 🔗, an idea that the [NHS Patient Safety Strategy](https://www.england.nhs.uk/patient-safety/the-nhs-patient-safety-strategy/) follows too. The after action review of the US Army asks what to sustain and what to improve: "A Leader's Guide to After-Action Reviews" (TC 25-20, 1993) 🔗, and appendix K of [FM 7-0](https://armypubs.army.mil/epubs/DR_pubs/DR_a/ARN30907-FM_7-0-000-WEB-1.pdf) |
| Collect evidence with a method: first the question and what counts, then a search that others can repeat, and a clear end for each source | Before you start, write down the purpose, the limits, the evidence and when you are done. Say for each kind of source whether you read it, left it out or could not get it | The [PRISMA 2020 checklist](https://www.prisma-statement.org/s/PRISMA_2020_checklist-ab3g.pdf) 🔗 and [chapter 4 of the Cochrane Handbook](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-04) 🔗. The skill borrows their discipline, but does not claim to do a systematic review |
| Look at hard data first. What people remember afterwards gives a biased picture, and so does a list of what was corrected | Start with the code, the logs, the test results or the finished work | "Gather data" in [Agile Retrospectives (Derby and Larsen)](https://pragprog.com/titles/dlret/agile-retrospectives/); two studies, [Experience vs Data](https://arxiv.org/abs/2101.01528) and [Mining for Process Improvements](https://arxiv.org/abs/2007.08265) |
| A checklist needs a fixed moment at which everybody stops. Ticking boxes while you work is not enough | Before you report that something is done, stop and go through the conditions one by one | Gawande, "The Checklist Manifesto" 🔗; the [trial of the surgical safety checklist (Haynes and others, 2009)](https://pubmed.ncbi.nlm.nih.gov/19144931/) shows the effect |
| Writing a lesson down does not mean that anybody has learned it. People must come across it when they need it | Put the lesson at the decision for which people need it. If it is only in a file that nobody opens, nobody has learned it | Two reports of the US Government Accountability Office (GAO), [GAO-01-1015R](https://www.govinfo.gov/content/pkg/GAOREPORTS-GAO-01-1015R/html/GAOREPORTS-GAO-01-1015R.htm) and [GAO-02-195](https://www.govinfo.gov/content/pkg/GAOREPORTS-GAO-02-195/html/GAOREPORTS-GAO-02-195.htm) 🔗: NASA had a database for lessons learned, but its managers did not routinely identify, collect or share lessons |
| At first, the agent sees only what it needs to choose a skill. Everything else is loaded when it is needed | `SKILL.md` has the triggers (when to use the skill), the routing (when to use another one) and the hard rules, and `references/` has the details. If there are many tools, search first, and load only those that you need | [Agent Skills (Anthropic)](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview); [tool search (OpenAI)](https://developers.openai.com/api/docs/guides/tools-tool-search) |
| To make instructions better, first remove what contradicts or repeats itself, and only then compare length and loading time. A vendor's guide gives you ideas that you still have to test | Change one group of instructions, examples or tools at a time, and run the same real tasks again. Every version is loaded as it is loaded in daily work, and never as one large bundle or filled up to the same length. Compare tokens, time, cost, calls and turns only when the quality is good enough | [Effective context engineering (Anthropic)](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) 🔗; [OpenAI's guide to its latest model](https://developers.openai.com/api/docs/guides/latest-model), which also removes instructions one at a time and compares each change on the same tasks |

## What Anthropic and OpenAI offer

Both companies support skills, but that says little. **A skill packs knowledge that is loaded when it is needed.** Tools, several agents, traces, guardrails and long conversations are another matter: they are part of the program that runs the agent. The `SKILL.md`, the `references/` and the `scripts/` of this repository are skills in this sense. Its rules about responsibility, delegation, reviews, permissions and measurements also touch the program that runs the agent.

| | Anthropic | OpenAI | What we conclude |
|---|---|---|---|
| Skills | [Agent Skills](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview) are loaded in three steps: the description, then `SKILL.md`, then other files. Claude Code finds skills in folders | [Skills in the API](https://developers.openai.com/api/docs/guides/tools-skills) are uploaded and have versions. The model sees the name and the description, and decides whether to read the skill | `SKILL.md` has the triggers and the hard rules. A skill that is installed is not yet a skill that is used |
| Space in the conversation | A skill takes up little space until it is used. What it can do depends on the tools and the environment | [Tool search](https://developers.openai.com/api/docs/guides/tools-tool-search) loads tools when they are needed. [Compaction](https://developers.openai.com/api/docs/guides/compaction) shortens a long conversation and keeps what the next turns need | Save space, but never by leaving out the responsible skill, a check or a permission |
| Work with several agents | A skill does not direct several agents. The coding tool and the task decide what is delegated | The Agents SDK has [two patterns](https://openai.github.io/openai-agents-python/multi_agent/): a manager uses other agents as tools, or one agent hands over to another. It also has [traces](https://openai.github.io/openai-agents-python/tracing/) and [guardrails](https://openai.github.io/openai-agents-python/guardrails/) | Say who is responsible at which stage, and which checks apply everywhere. A fixed chain, a folder with skills or one handover is not enough |

We read these pages in December 2026. If something depends on them, read them again.

## Where our rules come from

A new rule can come about in four ways. They start from different things, and they go wrong in different ways:

| Way | Example | What often goes wrong |
|---|---|---|
| **A result of real work.** Something failed, or it went well again and again | A failure becomes a check that prevents the next one, and a success becomes the normal way | You stop at "somebody was careless", or you take luck for a method |
| **Cleaning up before anything goes wrong** | The limit for the length of `SKILL.md`, rules that were merged or retired, responsibilities that became narrower | The text gets shorter, and a rule that somebody needs is gone |
| **A comparison with others,** such as [superpowers](https://github.com/obra/superpowers) and [gstack](https://github.com/garrytan/gstack), two packs of skills | Ways to control a loop or to find a bug that we did not have | You copy the words, and leave out why the rule holds there and under which conditions |
| **A theory or a method from outside** | The four kinds of evidence in the research skill | It stays general. Everybody agrees with it, and nobody knows what to do |

A theory can come before a rule or after it. For the research skill, we read about a method and then changed the skill. For learning from results, we had a way of working, and saw later that Argyris had described something similar.

**Once you have recognized or borrowed a theory, the best part is still to come:**

- **What else does the theory say that we do not do yet?** Double-loop learning, for example, also describes how people defend themselves, and explanations that nobody can disprove. Can any of this become a rule that you can check?
- **Where does the theory fail?** Others have paid for that knowledge already.
- **Are you free to leave a rule out?** If it stands on a theory with good evidence, you need a good reason. If it is our own rule, a better idea is always welcome.

Do this again when a result of your work fits a theory on this page. If you find nothing new, that is a result too. Do not invent a rule only to have one.

## When you change a rule

- **First get the rule right.** Say which result of real work gets better. After a failure, say where it will be prevented. After a success, say what should be kept.
- **Do not search for a theory only to fill in this page.** If you know one that fits, add it. If not, write "Our own rule". That is useful to know, and a source that does not really fit is not.
- **If you compared with others,** also write down why their rule holds, and under which conditions.
- **If you started from a theory,** turn it into something that a person can check, before you put it into a skill. Name the source in the skill too, and say which part you took and which part you do not claim. Only then does it get a 🔗 here.
- **If you noticed a similarity later,** look at the questions in the part above, and turn what is useful into rules. If the skill needs a reason from outside, put the source into the skill. An agent never sees a source that is only on this page.
- **If the theory and the rule disagree,** describe here what the rule really does. Do not bend the rule. The theory may be about another situation, and it is worth writing down where the two differ.
- **If you add or change a link,** open it, and compare the title and the author. It is not enough that the page loads.
- **Before you add a 🔗,** look for the source in the files of the skill. The name of a theory alone does not count, because it does not lead to a certain document. A source in another skill counts if `SKILL.md` points to it, as the research skill does.
