# Documentation

These pages are for people. The agents follow the skills in [`skills/`](../skills/), and if a page and a skill say different things, the skill is right. Choose the page that fits what you want to do.

## Use CCL Skills

| Page | What it tells you |
|---|---|
| [All skills](SKILLS.md) | What each skill is for, and which one to use if it does not fit |
| [Install, update and remove](installation.md) | How to install CCL Skills in each coding tool, keep it up to date, and remove it |
| [What the full install does in a session](session-behavior.md) | Why the agent suddenly loads a skill, or keeps working when it was about to stop |
| [Work through a long checklist](long-sessions.md) | How to run each part of a long plan in a new session |
| [What we measured](demo.md) | One week of real work with the skills, and what the code reviews found |

## Deliver software

| Page | What it tells you |
|---|---|
| [Delivering features and refactors](feature-delivery-handbook.md) | The way from an idea to a release, and the checks along the way |
| [Assessing a project or codebase](project-assessment-handbook.md) | How to understand a project first, and then assess it |
| [Reviewing a technical design](technical-review-handbook.md) | How to check a design before anybody builds it |
| [Writing tests and test cases](testing-handbook.md) | How to test a change, and what counts as proof |
| [Finding and fixing bugs](defect-diagnosis-handbook.md) | How to get from a failure to its cause |
| [Isolated development and working alongside others](worktree-isolation-handbook.md) | Why every change gets its own Git worktree, and how to clean up afterwards |
| [Delegating to AI agents and running work in parallel](multi-agent-delegation-handbook.md) | When to use several agents, and how to check what they did |

## Build each part of a product

| Page | What it tells you |
|---|---|
| [UI/UX design](uiux-design-handbook.md) | How to design a page or an interaction, and how to decide that a design is good enough |
| [Client development](client-dev-handbook.md) | Which skill to use for the web, mobile apps, mini-programs such as those in WeChat, and terminal tools |
| [Backend service development](backend-dev-handbook.md) | Where one service ends and the next begins, and how to build them in Go, Python or Node.js |
| [Platform infrastructure](platform-infra-handbook.md) | How services call each other, how to monitor them, and how to release and roll back |
| [Connecting an LLM or algorithm, and launching it](llm-algorithm-handbook.md) | Prompts, answers from your own documents (RAG), tools and evaluation |
| [Launching an algorithm service](algorithm-service-launch-handbook.md) | For a service whose result comes from a model or an algorithm: the steps, the documents, and what the launch review checks |
| [Using CCL Skills for an algorithm launch](algorithm-service-launch-with-skills.md) | What to ask your agent at each step of such a launch |

## Set up a repository

| Page | What it tells you |
|---|---|
| [Setting up an empty repository](empty-repo-init-handbook.md) | Which skills to call, and in what order |
| [Automated testing manual](auto-test-manual.md) | How to link your tests to test cases in Feishu (Lark), and use this from day to day |
| [How the automated testing setup works](auto-test-scheme.md) | Its parts, and why they are built this way |
| [Feishu handbook](feishu-binding-handbook.md) | Where requirements, designs, test cases and reports go in Feishu |

## Write documents

| Page | What it tells you |
|---|---|
| [Writing and polishing documents](doc-writing-handbook.md) | How to make a document clear and ready to share |
| [Figures and tables](figure-and-table-handbook.md) | Which figure or table to use, and how to find out what is wrong with one |

## Change CCL Skills

| Page | What it tells you |
|---|---|
| [Contributing](CONTRIBUTING.md) | How to make a change, from the worktree to the pull request |
| [Architecture](ARCHITECTURE.md) | How the parts of this repository work together |
| [Retrospectives, lasting lessons and improving skills](skill-extraction-handbook.md) | How experience becomes part of a skill |
| [The theory behind the skills](skills-theory-foundations.md) | Which books and studies the skills rest on |
| [How we measure whether a skill works](f4-skill-effectiveness-harness.md) | What we measure, with which command, and when |
| [Publish a release](npm-release.md) | For release maintainers: from the new version number to the published package |

## If you add or move a page

Add new pages to this list. Explanations and guides for people belong here. Rules, templates and checks that an agent uses belong in the folder of the skill that is responsible for them.

Two files in this folder are not in the list, because they are records of finished work: `skill-taxonomy-optimization-plan.md` and `reviewer-lane-bootstrap-hijack.md`. Leave them where they are. About twenty places refer to them by their path. Some of these are old records, such as the [register](../skills/skill-extraction-workflow/references/source-register.md) with the changes to the skills, and must not be edited ([why](../specs/025-spec-reference-correction/plan.md)).
