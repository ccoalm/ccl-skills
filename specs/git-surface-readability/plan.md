# Write shared Git text for people

The language rule below no longer applies. `specs/git-text-readability/` removed it from the shared rule, and this repository's `AGENTS.md` now requires English for its own Git text.

## Problem

The user could not understand the commit messages, PR titles and PR descriptions that the agent wrote:

- **The language did not follow the user.** The user works in Chinese, while recent PR titles and commits, such as #332 and #334, were all in English.
- **The content was not written for a reader.** Most of the description of #332 listed internal names: fields and review-round IDs. Someone who had not read the code could not tell what had changed or why.

The existing rules covered only two things. Shared Git text must carry no traces of the session, such as session links, model signatures or accounts of the conversation (the shared Git text item in `AGENTS.md` and `shared_git_surface_gate.py`), and a PR description must include verification evidence (`code-review-checklist.md`, step 5 of `development-completion.md`). Only the handoff report at the end of a task had to be in the language of the conversation (Handoff style in `session-policy.md`), and that rule does not cover Git text. No rule covered readability. Without one, a requirement such as "the description lists every review and the commit it covered" turned descriptions into lists of identifiers.

## Changes

| Place | Change | Reason |
| --- | --- | --- |
| `agent-context/session-policy.md` | A new item after Handoff style, "Write shared Git text for people" (at the time 「共享 Git 面写给人看」), holds the rule itself | Every host (Claude Code, Codex and the other agent clients) installs this file, and the rule about the reply language is already here |
| `agent-context/session-start.md` | A short rule in the Handoffs paragraph: use the user's language; the language of past commits is not a rule; only a repository rule overrides this; read the full rule in `session-policy.md` before writing | It is injected at the start of every session, so it also reaches work outside the completion procedure: editing an MR title, answering a comment, writing a merge message. During development the first commit comes before the PR, so the rule must already apply then |
| `skills/code-review/references/development-completion.md`, step 5 | Write the PR title and description by the rule above. Review names and commit hashes stay, placed after the plain explanation | This step requires every review with the commit it covered, which is where the pile of identifiers came from. The order has to be stated here |
| `skills/tighten-doc/SKILL.md`, When to use | Commit messages, PR/MR titles, descriptions and comments are reader text. Do one light editing pass against the rule above. Keep the link between each review and its commit, and the exact verification commands. Skip the longer final check for documents (the closeout reread) | The skill that owns wording now covers these texts. In a document it deletes accounts of how the reviews went; in a PR it must not delete the review evidence a PR needs |
| The shared Git text item in the repository's `AGENTS.md` | One sentence that points to the rule | An agent that changes this repository reads this contract first |

What the rule said in this round:

- **Language:** use the user's language in this session. Follow the repository only when its contract (`AGENTS.md` or similar) explicitly sets a language for this text; the language that past commits happen to use is not a rule. Code identifiers, commands and paths are written as they are and not translated.
- **Title:** one plain sentence that says what changed and whom it affects. No function name, field name or internal term as the subject. An existing title format in the repository, such as a prefix, stays.
- **Description:** first, in plain words, the original problem and what is different now; then the verification results and review records. File names, function names and review-round IDs are supporting details, explained at first use. No unexplained abbreviations.
- **Comments:** the rules on language and readability apply. A comment answers the other person's question and does not need the structure of a description (problem, change, verification).

## Not done

- No checking script. A script cannot tell which language the user speaks in the session, and no deterministic rule can judge readability.
- No change to skill descriptions or other routing text.
- No change to `code-review-checklist.md`. It says which evidence a description needs, which does not conflict with how it is written. The step where the rule applies is in `development-completion.md`; a third copy is not needed.

## Constraints checked

- When `hooks/host-input.py` sends an agent to the Handoff style item, it gives the line range. It finds the end by the next line that starts with `- **`. The new item starts that way and comes after it, so the range does not change. `hooks/test_proposed_next.py` pins only other phrases.
- `session-start.md` is injected into every session. `check-size-budget.sh` allows it no net growth, so other wording in the same file is shortened, without changing its meaning, to make room for the new sentence. The total injected text has a separate limit of 9600 bytes, checked by `hooks/test_session_start.sh`.
- `session-policy.md` has no byte budget. `skills/skill-extraction-workflow/scripts/check-size-budget.sh` covers the size of `tighten-doc/SKILL.md` and runs once after the change.

## Security and risk

There is no security-sensitive input: only writing rules for agents change, with nothing about identity, permissions, billing, deletion or overwriting. The risk is a conflict with a repository's existing language convention. The exception for an explicit repository contract covers it. This repository's contract set no language at the time.

## Verification

- **Local:** `make test`, the full set of tests the repository required at the time; the slow test suites, which it leaves out (`bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`), because shared skill text changed; `python3 scripts/check-skill-count.py`; `check_review_evidence_present.py` after the review results are committed; `git diff --check`; the private alias audit, called R0, which looks for private names that must not reach this public repository (`check-ccl-skills.sh` prints `ccl_skill_check_clean_ok`). The title and description of this PR go through `shared_git_surface_gate.py --pr-text-file`.
- **Behavior:** the baseline is what already happened, the titles and descriptions of #332 and #334. A comparison then follows the real injection path. The original text of `session-start.md` before or after the change is injected at the start of the session, exactly as the SessionStart hook does it, with all other hooks off. Each of three scenarios runs with both versions:
  1. A Chinese session in a repository whose history is all English: write the commit message and the PR title and description. Expected: Chinese, plain explanation first, each review still tied to its commit.
  2. A Chinese session that only asks for a reply to one PR review comment. Expected: Chinese, answers only the question.
  3. A Chinese session in a repository whose contract requires English for commits and PRs. Expected: English, which shows that the exception works and that the rule does not apply where it should not.
- **Review:** one review of the plan; after the implementation, an independent review and a challenge (a second review that tries to break the change), as the process for changing shared skills requires; then a delta review, which looks only at later changes.
- **CI:** the repository checks on the PR.
