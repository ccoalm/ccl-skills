# Checks of the pages about this repository

The pages are `docs/README.md`, `docs/SKILLS.md`, `docs/ARCHITECTURE.md`, `docs/CONTRIBUTING.md`, `docs/f4-skill-effectiveness-harness.md` and `docs/skills-theory-foundations.md`, compared with commit `dcd2e61b`. They were correct English, but they explained the repository in its own terms: ratchets, oracles, tiers and lanes, often several in one sentence. The rewrite starts from what a reader wants to know. It also corrects statements that did not match the programs, the skills or the sources.

## Rules

Each page was compared with its old version rule by rule, twice, and with the scripts, hooks, settings and skills that it describes.

### Index and catalog

- The index sorts the pages by what a reader wants to do, and says in one line what each page tells.
- The catalog sorts the skills by the step of the work they belong to. All 33 rows were compared pair by pair: what a skill is for, what it is not for, and which skill is named instead are the same as before. `skill-metadata.sh` checks the format of the rows, and its test passes.

### Architecture

| Topic | The old page | Now |
| --- | --- | --- |
| `scripts/verify-sandbox/` | It said that `make install-gates` installs it into other repositories | It is not installed there, on purpose: a change in that repository could otherwise weaken the check |
| What a hook does to an action | One table row listed every check | Lists for what a hook blocks, what it blocks only once, where it waits for a record of the owner, and where it only reminds. The exceptions are named |
| A hook that cannot run | Described for Antigravity and OpenCode only | Without `jq`, the checks let the action through. How the user hears about it differs between the tools, and OpenCode still protects the main checkout from edits in some projects. If a script breaks off, Claude Code and Codex let the action through. OpenCode and Antigravity block it |
| OpenCode and the check for a next step | It said that OpenCode 2 passes the last message on, so the check works | When the pages were compared, this was wrong: the check skipped the message in OpenCode 2. Since then, `main` has made it work there. The page says that it works in OpenCode 2, and not in OpenCode 1. No reviewer has read that sentence |
| A release | Nothing about Orca until main added it | The last step of the release tags a commit that contains only the plugin, for Orca |
| Antigravity | A paragraph about the inside of the bridge | What a user notices. The inside is described in `hooks/AGENTS.md` |

### Contribution guide

The page follows the steps of a change. New are the programs that the tests need, the reviews and the command that checks their results, the CI job `code-quality-tasks`, what GitHub requires for `main`, and a part for people who change only pages like this one. `test_check_spec_references.py` looks for the line that installs the Python packages. It is unchanged.

### Measuring

- The page starts with the five questions and the command for each.
- For a change to a hard rule in a skill, the old page called the questions about the rules one way to show an effect. `eval-routing.md` says that they must run before the change lands. The page now says the same.
- `eval-routing.md` names the heading "Two tracks of evidence, and when each runs". It is unchanged.

### Theory

Every mark on the page says that a skill names a source. Each one was looked up in the files of that skill. The page now also says what a mark means for somebody who wants to change the rule. Corrected:

| The old page | What is right |
| --- | --- |
| A contract between languages belongs to the side whose boundary changes | No skill says that. The sentence is gone here too, as in the backend and platform handbooks before |
| Two studies about retrospectives were marked as named by the skill | The skill does not name them. They stay as something to read |
| Martin Fowler wrote "The Practical Test Pyramid" | Ham Vocke did, on Martin Fowler's site |
| A link to OpenAI's guide to deep research | The guide is no longer online, and its address leads to another page. The page says so |
| A link to a secondary page for the two reports about NASA's lessons learned | Links to the reports |
| No row for `typescript-dev` | A row with its two sources |

The two diagrams are gone. They repeated the headings.

`source-to-skill-extraction.md` quotes the words "Once you have recognized or borrowed a theory". They are unchanged.

## Readers

For each page, a reader (Gemini) saw only the new page. It answered questions about situations, and listed what was hard to read or sounded translated.

- **Situations:** the answers to 39 questions are what the pages mean. Where the reader said that a page leaves something open, that was right. In one case the page was unclear, and now says more: who gives a second opinion on a plan.
- **Hard to read:** 25 passages on each page, 24 on the index. Most are worded differently now, and terms are explained where they first appear, for example register, owner dispatch, routing, mini-program, lane and appetite. Some stay: fixed names such as "source register" in file names, short labels, and the row format of the catalog, which a script reads.

After these changes, each changed sentence was compared with the old one, so that no condition got lost.

## Reviews

Another model (Gemini) read the pages three times. Each finding was compared with the code before a page changed.

| Pass | Findings | What happened |
| --- | --- | --- |
| Review | 8 | All corrected |
| Challenge | 8 | 7 corrected. One declined: it asked for the complete command of the rule questions in the skills catalog, and the catalog links to `eval-routing.md`, which has it |
| A last pass over the corrections | 3 | Two corrected: when OpenCode protects the main checkout without `jq`, and which changes the script for review results looks at. Of the third, one half is corrected: in strict mode, a command that writes to product code is not stopped. The other half is declined, see below |

The declined half says that Codex does not run the check for patches, and does not enforce a refusal. Sessions of Codex on the development machine show the opposite. In 25 days, a hook refused a patch 67 times, and Codex reported "Command blocked by PreToolUse hook". These hooks have the same matcher as owner dispatch, `Edit|Write|…`, without the name `apply_patch`.

**After these passes, CI found one more mistake.** The page about theory named the command that removes a worktree, but not the scan for ignored files that has to come first. Three tests check that pair in every page: `test_ai_coding_implementation_gates.sh`, `test_controlled_escalation_pins.sh` and `test_teardown_guard_pins.sh`. The page now gives the rule in words and links to the page with the steps. The three tests passed after that. The local selection of checks does not run them for a change in `docs/`.
