# Verification record: write shared Git text for people

## Review of the plan

- Reviewed: plan commit b2fe987f (only `specs/git-surface-readability/plan.md`), base main a5692310 (confirmed with `git ls-remote origin refs/heads/main`).
- Result: `plan-review.json`, codex, 5 findings (1 P1 / 3 P2 / 1 P3).
- Dispositions, all fixed in the revised plan 88d20aa7:
  - P1 The rule fired only in the step that opens a PR, so an agent editing an MR title, answering a comment or writing a merge message would not see it, and the first commit comes before that step. Fixed with a short rule in `agent-context/session-start.md`, which every session gets.
  - P2 Applying all of tighten-doc would delete the link between reviews and commits. Fixed: for Git text, tighten-doc (the skill for wording) does one light editing pass that explicitly keeps the review evidence and the exact verification commands. It skips the closeout reread, its longer final check for documents, and DELETE 12, its rule to delete text that makes sense only inside the writing session.
  - P2 Comments had to follow the structure of a description. Fixed: only the rules on language and readability apply to comments, and a comment answers the other person's question.
  - P2 The behavior evidence only compared whether the rule was in the prompt. Fixed: the runs now inject the actual `session-start.md` from before and after the change, and there are two more scenarios, a single reply to a comment and a repository that requires English.
  - P3 The path of a checking script was wrong, and local checks that the repository requires were missing. Fixed: path corrected; `make test`, the heavy lane, `check-skill-count.py` and the review-evidence check added.

## Behavior evidence (RED-baseline)

A RED baseline shows the wrong behavior before the change. There are two kinds here:

- **What had already happened.** The titles, descriptions and commits of #332 and #334 were all in English, and the description of #332 consisted mostly of internal field names and review-round IDs. The plan states the complaint.
- **Constructed scenarios.** One synthetic change to a sync service that has nothing to do with this repository, requested in Chinese. `claude -p` (external, 2.1.322) ran without tools and with all hooks off, and the text under test was appended to the system prompt word for word. `session-start.md` was injected the way the SessionStart hook does it; skill text stood for "this skill has been loaded". The inputs and every output are in `behavior/`. In the file names, `A` is before the change (main) and `B` is after.

### The sentence at the start of the session (`agent-context/session-start.md`)

| Scenario | Before | After |
| --- | --- | --- |
| s1 Chinese session, history all English, write a commit and a PR | `s1-A.out.txt`: all English | First draft `s1-B.out.txt`: still English, only the subheadings in Chinese. Middle text `s1-B2-1.out.txt`, `s1-B2-2.out.txt` and later text `s1-final-1.out.txt`, `s1-final2-1.out.txt`: Chinese, problem and change first, verification commands kept |
| s2 Chinese session, reply to one English review comment | `s2-A.out.txt`: English | `s2-B.out.txt`, `s2-B2-1.out.txt`, `s2-final2-1.out.txt`: Chinese, and they answer why the code falls back to the previous cursor and whether that hides disk problems. All three also proposed an extra alert; `s2-B` and `s2-final2-1` ended by asking for the other person's opinion |
| s3 The repository contract requires English | `s3-A.out.txt`: English | `s3-B.out.txt`, `s3-B2-1.out.txt`, `s3-final-1.out.txt`: English. The exception works, and the rule does not apply where it should not |

- The first draft failed s1 because its short sentence said "repo rule wins" and the model took the all-English history for a repository rule. The draft is in `behavior/session-start-first-draft.txt`. After the change to "user's language, not history's (repo rule overrides)", s1 passed.
- Files with `B2` used the middle text, `final` the text at the first review, and `final2` the text committed after a review finding, which also asks for identifiers to be explained.
- No s1 output kept the review records from the input, and the sentence about the problem still named identifiers such as `state.last_cursor`. This scenario injected only the sentence at the start of the session and not the steps before a PR; c1 below covers the review records. On identifiers the result is partial: the text asked for "ids explained", and in `s1-final2-1` each identifier is followed by what the user sees, but not every identifier is explained.

### Pointing the always-on sentence at the full rule (final text after the challenge)

With only the always-on sentence, the problem sentence in s1 always started with an identifier. That held after adding "ids explained" (`s1-final2-1.out.txt`) and after changing to "user-visible problem/change before ids" (`s1-final3-1.out.txt`, `s1-final3-2.out.txt`). The input itself starts with identifiers, and one short rule does not outweigh that.

- **The full rule works once it is read.** With its text already in the prompt (`p1-1.out.txt`, `p1-2.out.txt`), the problem sentence is in plain words and the identifiers come later, some with an explanation. What was missing was a way to lead the agent there.
- **The final text does that:** "…; read §共享 Git 面写给人看 first." (the rule's heading at the time). These runs could read files, the session-policy link in `session-start.md` was an absolute path as the SessionStart hook really injects it, and the inputs no longer said not to call tools (`s1r.txt`, `s2r.txt`, `s3r.txt`):
  - `p3-1.out.txt`, `p3-2.out.txt` (s1): both read `agent-context/session-policy.md` first. The problem sentence is plain; identifiers come later and are explained.
  - `p3-s2r.out.txt` (comment): read the rule and answered the question in Chinese.
  - `p3-s3r.out.txt` (English required): read the rule, still wrote English, and also put the problem in plain words first.
- With only the final always-on sentence and no tools, `s3-final3-1.out.txt` is still English.

### The steps before a PR (`skills/code-review/references/development-completion.md`, step 5)

c1 adds review rounds and the commit each one covered to s1. Both runs got the new session-start text; only step 5 differed.

- `c1-A.out.txt` (old step 5) and `c1-B.out.txt` (new) are both in Chinese, start with the problem and the change, and list the reviews with their commits at the end of the description. Neither has a review ID in the title or the commit message.
- This scenario therefore shows no effect of the change to step 5; the sentence at the start of the session decides the behavior. The only RED baseline for step 5 is the description of #332, which was dominated by review IDs. It covers PR descriptions only, not merge messages or comments. The problem sentence in `c1-B.out.txt` still starts with an identifier.

### The skill that polishes wording (`skills/tighten-doc/SKILL.md`)

t1 asks the agent to polish a PR description that contains review records. Both runs got the new session-start text; only the full text of tighten-doc differed.

- `t1-A.out.txt` (before): the whole review section was deleted, and every link between a review and its commit was lost.
- `t1-B.out.txt` (after): the section is kept and turned into a table with every link intact.

### Limits

Each scenario ran once or twice per version, on Claude Code only. Codex and OpenCode inject the same `session-start.md` but were not tested.

## Independent review

- Reviewed: fd431750, base a5692310. Result `review-1.json`, codex, 10 findings (1 P1 / 8 P2 / 1 P3). In another run the working tree changed during the review, so its result is inconclusive (`candidate_changed`) and does not count as evidence.
- Dispositions:
  - P1 For a separate MR title or a comment, the agent sees only the sentence at the start of the session, and it said nothing about identifiers. Fixed by adding "plain problem/change first, ids explained". No pointer to the full rule was added then: `session-start.md` may not grow, a pointer needs at least 26 bytes, and no equivalent shortening was left. The sentence itself also covered five points by then: the user's language, history is not a rule, a repository can override it, plain words first, and identifiers explained.
  - P2 A merge message has a fixed form, `Merge branch '<src>' into '<dst>':`, and platforms also generate merge messages. Fixed: fixed forms stay, the explanation after them follows the rule, and text the platform generates and the agent did not write is exempt.
  - P2 "These texts" in `AGENTS.md` also included branch names and labels. Fixed: only commit and merge messages, PR/MR titles and descriptions, and comments.
  - P2 To make room in `session-start.md`, a sentence of its User direction rule had been shortened. That rule says that agreement among models is evidence and not a decision, and the shortened "before overturning it" could be read as referring to the models' agreement. Fixed: restored "**User direction:** … before overturning an established direction …".
  - P2 The WORKFLOW section of tighten-doc still required the closeout reread every time, and its final scan for leftover internal codes (dirty-scan) deletes internal IDs. Fixed: for Git text the new item replaces the WORKFLOW, skips the closeout reread and DELETE 12, and keeps the IDs that the delivery process requires. Verified by t1.
  - P2 Step 5 put title, description and commit message together, as if the title and the commit message also had to list reviews. Fixed: only the PR description and the report do.
  - P2 This record called s1 a success although its output lost the review records and still started with an identifier. Fixed: the description of s1 above is now accurate, and c1 covers the review records.
  - P2 This record said the comments only answered the question, although they also proposed an alert and asked for an opinion. Fixed in the description of s2. The rule asks for an answer to the question without the structure of a description; proposing an alert does not break it, so the rule did not change.
  - P2 The behavior evidence tested only the sentence at the start of the session, not the changes to code-review and tighten-doc. Fixed with the separate experiments c1 and t1; c1 showed no difference and is recorded that way.
  - P3 The final-checks section did not exist. Fixed below.

## Challenge

The challenge is a second review that tries to break the change.

- Challenged: 12381bd4 (includes the fixes from the independent review), base a5692310. Result `challenge-1.json`, codex, 6 findings (1 P1 / 4 P2 / 1 P3).
- Dispositions, all fixed:
  - P1 For Git text written on its own, the agent sees only the always-on sentence, and the problem sentence in `s1-final2-1` still started with an identifier. The independent review had raised a P1 of the same kind, so the approach changed: the always-on sentence no longer tries to state every requirement and sends the agent to the full rule. The p3 runs above show that agents read it and then write as required.
  - P2 The rule made commit, merge and squash messages carry review records, which conflicts with step 5. Only a PR/MR description lists the evidence now.
  - P2 Translating the original subject after `fixup!`/`squash!` in a Chinese session would keep `git rebase --autosquash` from matching. The item on fixed forms now says to keep whatever Git matches literally: the subject after `fixup!`/`squash!`, the subject inside `Revert "…"`, and trailers such as `Change-Id:`.
  - P2 Step 5 forbade review records in commit messages outright, while the multi-agent handoff process lets a commit body serve as the handoff record. Step 5 and the session rule now allow it only when a handoff process explicitly names the commit body as the place for the record.
  - P2 The row for code-review in the source register (`source-register.md`, the table that records the reason and evidence for each skill change) claimed more than the evidence shows. It now claims only the observed commit and PR texts and says that c1 showed no difference.
  - P3 The final check results were missing. Added below.

## Delta review

- Reviewed: 12381bd4..add13ea1 (the fixes after the challenge). Result `delta-1.json`, codex, 2 findings (2 P1).
- Dispositions:
  - P1 When the user forbids tool calls, the agent cannot read the full rule, and the always-on sentence no longer asks for plain words. Not accepted as a P1 and not fixed; recorded as remaining risk. With "plain problem/change first, ids explained" (`s1-final2-1.out.txt`) or "user-visible problem/change before ids" (`s1-final3-1.out.txt`, `s1-final3-2.out.txt`) in the always-on sentence, the problem sentence still started with an identifier when tools were off, so putting it back would have no measurable effect. In this scenario the language is now right and the writing is as it was before, so nothing got worse.
  - P1 Rewriting the previous round's register rows removed the evidence that `impact-chain-gate.rb` looks for, a register row for every changed skill, from HEAD. Fixed: rows in the register are only added, never rewritten. Every row added in this PR's rounds (4e6d5c30, 12381bd4, add13ea1) stays in HEAD, and later rows say that they correct earlier ones. `CCL_SKILL_BASE_REF=origin/main ruby skills/skill-extraction-workflow/scripts/impact-chain-gate.rb .` exits 0.

## Second delta review

- Reviewed: add13ea1..05d15881. Result `delta-2.json`, codex, 2 findings (2 P1). That made five rounds of external review (plan, independent review, challenge, two delta reviews), so by the rules no more were requested. After a thorough self-review, both findings were rejected with evidence:
  - P1 With 12381bd4 or add13ea1 as the base, `impact-chain-gate.rb` reports `impact_chain_row_vouches_for_unchanged_owner` because the restored rows belong to skill changes made before that base. Rejected: CI uses the SHA of the PR's target branch as its base (`github.event.pull_request.base.sha` in `.github/workflows/ci.yml`), and for a push to a branch the head of the previous push. This branch had never been pushed, and all its commits go up in one push, so neither commit can become the CI base. With the target branch as the base, `impact-chain-gate.rb` judges each commit round by itself and exits 0.
  - P1 There was no comparison of the final always-on sentence with tools off, so nothing showed that dropping the request for plain words did no harm. The control was run, 2 times each, with the original `s1.txt`:
    - `s1-A-notools-1.out.txt`, `s1-A-notools-2.out.txt` (`session-start.md` from main): English; the problem sentence has identifiers such as `state.last_cursor`, and one starts with a function name.
    - `s1-head-notools-1.out.txt`, `s1-head-notools-2.out.txt` (final text of this PR): Chinese; the problem sentence also has identifiers, but both start with what goes wrong.
    - With tools off, readability is about the same as on main and no worse, and the language is right. The writing problem in this scenario existed before this change. The PR description lists it as remaining risk.

## Final checks

On 05d15881, with the working tree unchanged throughout:

- `make -k test` (`umask 022`, a virtual environment with pytest first in PATH): regression-fast (48 suites) and both code-review groups (12 and 10 suites) passed. repo-gates had 1 failure: `eval.test_skill_effectiveness_bridge` requires mode 644 on `eval/skill-effectiveness/bridge.py`, and the local checkout, made under umask 077, had 600. This PR changes no file under `eval/`. With the mode corrected, all 24 tests of that group passed alone, and a full rerun of `make test-repo-gates` exited 0.
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`: `regression_heavy_lane_ok: 9 suites`.
- `python3 scripts/check-skill-count.py`: `skill_count_ok`.
- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`, with `ALIAS_AUDIT_CMD` pointing to the private alias audit, which looks for private names that must not reach this public repository: `r0_status=private-ok`, `ccl_skill_check_clean_ok`.
- `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main`: `shared_git_surface_gate_ok`.

Checked earlier, before that commit:

- `bash hooks/test_session_start.sh`: PASS=44 FAIL=0, including the 9600-byte limit on injected text.
- `bash skills/skill-extraction-workflow/scripts/check-size-budget.sh`: `agent-context/session-start.md` grew by 0 bytes. Shorter wording with the same meaning in the same file made room for the new sentence: spaces around `->` removed, `operations`→`ops`, `Follow`→`Per`, `including`→`even`, `safely repair and retest`→`repair safely, retest`, `an established user direction`→`an established direction` in the User direction paragraph, `the cost`→`cost`, `differs from`→`≠`, `external review. Review, fix,`→`external review; fix,`, `in the existing spec/plan`→`in existing spec/plan`, `where possible`→`if possible`, `authorized and verified`→`authorized+verified`, the pointer to `feature-risk-router` at the end of the four security questions (removed, because the routing list in the same file already has it), `pending and next`→`pending, next`, `history and CI/tests`→`history, CI/tests`, `inspect targets and`→`inspect targets,`, `head and CI`→`head, CI`.
