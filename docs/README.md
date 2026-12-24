# Documentation

These pages are for people. The agents follow the skills in [`skills/`](../skills/), and if a page and a skill say different things, the skill is right. Choose the page that fits what you want to do.

## Use CCL Skills

| Page | What it tells you |
|---|---|
| [All skills](SKILLS.md) | What each skill is for, and which one to use instead |
| [Install, update and remove](installation.md) | Every way to install, for each coding tool |
| [What the full install does in a session](session-behavior.md) | Why the agent suddenly loads a skill, or goes on when it wanted to stop |
| [Work through a long checklist](long-sessions.md) | How a plan with many parts gets a new session for each part |
| [What we measured](demo.md) | One week of real work with the skills, and what the reviews found |

## Deliver software

| Page | What it tells you |
|---|---|
| [Delivering features and refactors](feature-delivery-handbook.md) | The way from an idea to a release, and the checks along it |
| [Assessing a project or codebase](project-assessment-handbook.md) | How to get to know a project, and then judge it |
| [Reviewing a technical design](technical-review-handbook.md) | How to check a design before anybody builds it |
| [Writing tests and test cases](testing-handbook.md) | How to test a change, and what counts as proof |
| [Finding and fixing bugs](defect-diagnosis-handbook.md) | How to get from a failure to its cause |
| [Isolated development and working alongside others](worktree-isolation-handbook.md) | Why every change has a worktree, and how to clean up afterwards |
| [Delegating to AI agents and running work in parallel](multi-agent-delegation-handbook.md) | When several agents help, and how to check what they did |

## Build one part of a product

| Page | What it tells you |
|---|---|
| [UI/UX design](uiux-design-handbook.md) | How to design a page or an interaction, and how to accept it |
| [Client development](client-dev-handbook.md) | Which skill builds a web page, an app, a mini-program or a terminal tool |
| [Backend service development](backend-dev-handbook.md) | How to divide services, and how to build them in Go, Python or Node.js |
| [Platform infrastructure](platform-infra-handbook.md) | How services reach each other, how you watch them, how to release and roll back |
| [Connecting an LLM or algorithm, and launching it](llm-algorithm-handbook.md) | Prompts, RAG, tools and evaluation |
| [Launching an algorithm service](algorithm-service-launch-handbook.md) | The steps and documents of the launch, and what the launch review looks at |
| [Using CCL Skills for an algorithm launch](algorithm-service-launch-with-skills.md) | What to ask your agent in each of these steps |

## Set up a repository

| Page | What it tells you |
|---|---|
| [Setting up an empty repository](empty-repo-init-handbook.md) | Which skills to call, and in what order |
| [Automated testing manual](auto-test-manual.md) | How to connect your tests to test cases in Feishu, and use this every day |
| [How the automated testing setup works](auto-test-scheme.md) | Its parts, and why they are built this way |
| [Feishu handbook](feishu-binding-handbook.md) | Where requirements, designs, test cases and reports go in Feishu |

## Write documents

| Page | What it tells you |
|---|---|
| [Writing and polishing documents](doc-writing-handbook.md) | How a text becomes clear and ready to publish |
| [Figures and tables](figure-and-table-handbook.md) | Which figure fits, and how to see what is wrong with one |

## Change CCL Skills

| Page | What it tells you |
|---|---|
| [Contributing](CONTRIBUTING.md) | The steps of a change, from the worktree to the pull request |
| [Architecture](ARCHITECTURE.md) | How the parts of this repository work together |
| [Retrospectives, lasting lessons and improving skills](skill-extraction-handbook.md) | How experience becomes part of a skill |
| [The theory behind the skills](skills-theory-foundations.md) | Which books and studies the skills rest on |
| [How we measure whether a skill works](f4-skill-effectiveness-harness.md) | The measurements, and when to run them |
| [Publish a release](npm-release.md) | From the version number to the installed package |

## If you add or move a page

Add new pages to this list. Explanations and guides for people belong here. Rules, templates and checks that an agent uses belong to the skill that owns them.

Two files in this folder are not in the list, because they are records of finished work: `skill-taxonomy-optimization-plan.md` and `reviewer-lane-bootstrap-hijack.md`. Leave them where they are. About twenty places name them by their path, among them the source register and other records, and old records must not be edited ([why](../specs/025-spec-reference-correction/plan.md)).
