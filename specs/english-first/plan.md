# English-first repository

## Goal

Someone who reads English and has never seen this repository can tell from its first screen, a skill directory or a package page what CCL Skills does for them, and can try it cheaply. Chinese requests keep reaching the same skills.

## Rule

Repository content is in English. The exceptions are trigger phrases, words and patterns that recognize Chinese input (with their test inputs), and the examples a rule about Chinese writing needs. Agents still reply in the user's language. Commit messages and PR/MR titles, descriptions and comments are in English too. `AGENTS.md` holds both rules.

## Batches

Batches 1 and 2 were one pull request each. Batches 3 and 4 are split, one pull request per part.

| Batch | Content | Status |
| --- | --- | --- |
| 1 | README, 33 skill descriptions, 4 plugin manifest descriptions, npm page opening, the language rule | Done |
| 2 | Text users see directly: hook messages, installer and `make` output, `opencode.json` commands, `docs/` | Done |
| 3 | `AGENTS.md` at the root, `agent-context/`, `docs/defect-diagnosis-handbook.md`, skill instructions and references, in the slices below | Done |
| 4 | `specs/`, `eval/` and two closed records in `docs/`: remove what nothing uses, rewrite what people read, leave raw evidence as it is. [Which files, and how](../repository-cleanup/rewritten-records.md) | Done, except for one plan that waits for another pull request |

After batch 4, scan the packed npm package and the marketplace copies for Chinese as well as the source tree.

Batch 3 must keep every rule's meaning, testing requirements above all. Text that tests or scripts match changes together with them. The rewrite of the `tighten-doc` instructions has merged, so that skill can be translated too. Its entry file is exactly at the 5,000-word limit, so measure it again after translation.

## Batch 1 design

- **Descriptions.** Format: `<English purpose>. Triggers: <phrases in either language>. <redirect in English>.` The purpose comes first because directories show the first words. It stays short so the strongest triggers still fall within the first 100 characters, which is what remains when a host cuts a long list. The total stays under the existing 5,500-character limit.
- **Collision check.** `eval-routing.rb` learned the `Triggers:` label. Without that it finds no triggers in the new format and passes without checking anything.
- **Language check.** The skill metadata check rejects Chinese outside the trigger list. It covers descriptions only. A repository-wide check would fail on everything that batches 2 to 4 still have to translate, so it waits for them.
- **README.** The first screen says what the user gets and shows real answers. Installation detail, session behavior and long checklists moved to three pages under `docs/`, with their text unchanged apart from headings, links and two corrections: what the OpenCode `--project` option does, and the plugin ID to expect after an npm install.
- **Install mechanism.** Unchanged. The README says what the full install adds, what it costs and how to remove it.

## Batch 2 design

- **Rewrite for meaning.** Each message says what happened, then what to do, then the details. Every condition and exception that changes what the agent does next stays.
- **Behavior stays the same.** Only text changes: no guard, reminder or installer decides differently. The patterns that recognize Chinese requests and hand-backs are unchanged, so Chinese users keep the same behavior.
- **Tests change with the text.** A test that looked for a Chinese sentence now looks for the English one. Two hook suites compare each hook with its version before a past change. They now map the old sentence to the new one and still compare everything else exactly.
- **OpenCode commands.** Each command prompt ends with "Reply in the user's language", because an English prompt could otherwise pull the answer into English.
- **Exceptions in `docs/`.** Chinese stays where a script writes or matches it: field names and status values of the test-case table, the `[回归]` mark, the source grades of figure rules, trigger phrases, and links to headings that batch 3 translates.
- **Left for later.** `docs/defect-diagnosis-handbook.md` waits for the open rewrite of that skill and goes with batch 3. `docs/skill-taxonomy-optimization-plan.md` and `docs/reviewer-lane-bootstrap-hijack.md` are closed records and go with batch 4.

## Batch 3 design

About 145,000 Chinese characters of instructions are left to rewrite, too much for one reviewable change. Each slice holds the files that quote each other, so no slice leaves a broken pointer behind.

| Slice | Content |
| --- | --- |
| Rules | Root `AGENTS.md`, `agent-context/`, `worktree-isolation`, the security four questions, and the checks that quote them |
| Docs | `docs/defect-diagnosis-handbook.md`, and a reread of the pages from batch 2 for sentences that still sound translated |
| Delivery | `product-rd-workflow`, `testing-strategy`, the `requirement-*` skills, and the few Chinese lines left in stack and platform skills |
| Writing | `tighten-doc` |
| Research | `multi-perspective-research` |
| Test documents and extraction | `test-artifact-management`, `skill-extraction-workflow` |

- **Written in English, not translated.** [writing-standard.md](writing-standard.md) says how to rewrite a page, gives the source of each writing rule and fixes one English term for each recurring Chinese one.
- **No rule is lost.** After the rewrite, someone who did not write it compares each page with the Chinese one, rule by rule: every obligation, condition, exception, number and command. Testing requirements come first. A rule that moved or merged must name the line that now holds it.
- **Rules keep their meaning.** Rewriting makes no rule stricter or looser. Tests that look for a sentence look for the same obligation in English.
- **Errors and repeats in the original are corrected.** A correction needs proof: the code, a command or the page that owns the rule. A repeat goes only when the remaining copy says as much. Testing rules may be corrected, never softened or shortened. Each evidence file lists what changed.
- **The text loaded in every session does not grow.** `agent-context/session-start.md` stays at or below its size on `main`.
- **Left for batch 4.** The rows of `skills/skill-extraction-workflow/references/source-register.md` written before this work are a record of past changes, like `specs/`. New rows are in English.

## Acceptance

Batch 1:

| Case | Level | Expected result |
| --- | --- | --- |
| List the skills with `npx skills add <repo> --list` | Real command | Every description opens in English |
| 177 Chinese and English routing questions, old and new wording | Model evaluation | No question does worse. A question that drops is repeated at least 20 times per side |
| Descriptions cut to 100 characters | Model evaluation | No worse than the old wording |
| 34 English questions, one per skill and one that needs none | Model evaluation | Each reaches its skill |
| 15 questions on subjects the old wording named outside its triggers | Model evaluation | Same result as the old wording |
| A description with Chinese in the purpose, in a redirect, or without a trigger list | Checker test | Rejected; Chinese inside the list is accepted |
| First, middle and last phrase after `Triggers:` | Checker test | Each takes part in the collision check |
| Add and remove one skill; install and remove everything | Real commands in a temporary home folder | The commands in the README work, and the README names what stays on disk |

Batch 2:

| Case | Level | Expected result |
| --- | --- | --- |
| Chinese left in the files of this batch | Scan | Only the exceptions above |
| Code lines that contain Chinese, before and after | Comparison | Unchanged in the hooks |
| Every hook suite | Existing tests | Pass with the English text |
| Headings, links, tables, code blocks and inline code of each translated page | Comparison | Same as the Chinese page, apart from corrected links between pages |
| An edit in the main checkout of a protected repository | Real Claude Code session | The refusal appears in English and says what to do |
| Install, status, update and `make help` | Real commands in a temporary home folder | Output in English, same exit codes |

Batch 3, for each slice:

| Case | Level | Expected result |
| --- | --- | --- |
| Chinese left in the files of the slice | Scan | Only the exceptions in the rule above |
| Each page against its Chinese version | Independent comparison, rule by rule | No obligation, condition, exception, number or command is lost, added or changed |
| Checks and tests that quote the text | Existing tests | Pass with the English text, and still fail when the obligation is removed |
| A session that starts with the English rules (first slice) | Real Claude Code session | It creates a worktree before an edit, refuses to skip a required check, and answers a Chinese request in Chinese |

## Quality checks

- **User experience.** The affected paths are reading, trying, installing and removing. Each command in the README was run. Codex, OpenCode and Antigravity installs were checked through their plugin lists and files, without starting a session in them.
- **Performance.** The descriptions load in every session. Their total stays within the existing limit.
- **Domain model and observability.** Not affected: no stored state, request path or background work changes.
- **Security and privacy.** No permission changes. The README now says that reviews send the change to another model's provider.

## Known problems found in batch 1

Both are fixed in the source and reach users with the first release after 0.27.0. [install-fixes.md](evidence/install-fixes.md) has the causes and the checks.

- `ccl-skills uninstall --yes`, run from the home directory, left the Claude Code marketplace registered and reported `partial`. The README and the installation page keep the workaround for 0.27.0 and earlier. The npm page ships with the fixed version, so it no longer has it.
- `ccl-skills install` failed when npm had unpacked the package under a umask other than `022`. The installation page has the workaround for 0.27.0 and earlier.
