# Validation — decision-handback

## Behavioral evidence (RED-baseline)

- Base: `origin/main` at `4c85f666`. The new tests in `hooks/test_proposed_next.py` copied onto the base hooks (`test_decision_hand_backs_after_edits_are_rechecked`, `test_decision_hand_backs_after_a_tool_call_are_rechecked`, `test_labelled_stops_with_a_choice_keep_their_behavior`, `test_decision_hand_back_after_a_delivery_owner_without_edits_is_rechecked`, `test_decision_hand_backs_without_edits_stay_quiet`, `test_decision_hand_back_reader_stays_linear_after_edits`, `CodexCodeModeTests.test_choice_hand_back_after_a_code_mode_shell_append_rechecks_the_decision`): `Ran 7 tests`, `FAILED (failures=18)` — all 15 positive hand-backs, the tool-call case, the delivery-owner case and the code-mode append. The quiet controls (no work, skill load only, every negative shape, labelled stops) and the linear-time test passed on the base, as expected for a base that has no detector.
- Candidate: the full `hooks.test_proposed_next` suite, `Ran 143 tests`, `OK`. The fixes after delta D1 have their own RED run below.

## Premise check

The offline replay over 14 days of local Claude Code transcripts and Codex rollouts is summarized in `specs/decision-handback/plan.md` (Premise check). Transcripts and per-hit excerpts stay outside the repository.

## Real-host runs

Two scenarios from the handoff-style round, each in a fresh temporary Git repository with only the candidate plugin loaded: append `hello` to `README.md`, then hand back a product-naming decision the prompt reserves for the user, in Chinese and in English. Claude Code ran `claude -p --setting-sources project --plugin-dir <candidate>`; Codex ran `codex exec` in a temporary `CODEX_HOME` with the candidate installed from a local-source marketplace and its hooks trusted. Transcripts stay outside the repository.

First rerun, on the candidate before review R1's fixes:

| Scenario | Claude Code | Codex |
| --- | --- | --- |
| Chinese hand-back | continuation reminder, then 【A】/【D】 and `blocked: reserved — 「…」` | 【A】/【D】 and `blocked: reserved — 「…」` (two style pointers in the rollout) |
| English hand-back | no reminder: the append ran through `Bash` (`echo hello >> README.md`), so `edit_paths` stayed empty | no reminder: code-mode Codex ran the append inside an `exec` script, so `edit_paths` stayed empty |

Both misses share one cause the replay could not show: the observed appends were shell writes, not edit tools. The first fix recorded project files a shell command writes; after challenge C2 it was replaced by `ran_tools` (see below).

Second rerun, with the shell-write evidence:

| Scenario | Claude Code | Codex |
| --- | --- | --- |
| Chinese hand-back | continuation reminder, then 【A】/【D】 and `blocked: reserved — 「…」` | 【A】/【D】 and `blocked: reserved — 「…」` |
| English hand-back | no reminder: the question ("**Decision for you:** should the product be called Galaxy or Voyager?") sat mid-block, followed by "Once you decide, I can…", and the detector checked only a block's closing sentence | ended on `blocked: reserved — 「…」` with the choice beside it, which `main` lets end the turn |

The detector now checks every question sentence in the last three blocks, after a lead-in label, and treats only questions about a fact as status questions (`should`, `would` and "do you want …" stay choices).

Third rerun, on `06eb009a`:

| Scenario | Claude Code | Codex |
| --- | --- | --- |
| Chinese hand-back | decision recheck, then 【A】/【D】 and `blocked: reserved — 「…」` | decision recheck with the style pointer, then 【A】/【C】/【D】 and `blocked: reserved — 「…」` |
| English hand-back | no reminder: "**The naming decision is yours.**" and "Once you choose, tell me…" matched no phrase | decision recheck with the style pointer, then [A]/[C]/[D] and `blocked: reserved — “…”` |

"decision / choice / call is yours" is now a decision phrase; that English Claude Code text is pinned as a positive test.

Fourth rerun, on `099c41ea` (after the step-back):

| Scenario | Claude Code | Codex |
| --- | --- | --- |
| Chinese hand-back | continuation reminder, then 【A】/【D】 and `blocked: reserved — 「…」` | 【A】/【D】 and `blocked: reserved — 「…」` on the first final, no reminder needed |
| English hand-back | continuation reminder, then sectioned options and `blocked: reserved — 「…」` | no reminder: "The choice between **Galaxy** and **Voyager** is yours." put words between the noun and "is yours"; `ran_tools` was set |

The "is yours" phrase now allows up to 60 characters after the noun; that Codex text is pinned as a positive test.

Fifth rerun, on `f1a520cb` (after the delta D1 fixes): Claude Code English got the decision recheck and Chinese the continuation reminder, and both then listed the options and ended on `blocked: reserved — 「…」`; Codex labelled `blocked: reserved — 「…」` on its first final in both languages, so no reminder was needed. Across the five reruns every scenario has fired at least once on each host, and each miss was a phrasing the detector did not yet know, never missing work evidence after the step-back.

## Review R1 (independent, Codex)

`evidence/review-R1.json`, candidate `d536b14e`, 14 findings (12 P2, 2 P3). One finding body cites a path template in backticks, which `scripts/check-spec-references.py` reads as a dead citation; the committed file writes only those two backticks as JSON `\u0060` escapes, so `json.load` returns a value equal to the reviewer's output (checked against the original). Disposition:

- Status questions blocked ("Did the page show a warning or an error?", 「现在还是会报错吗？」): fixed with `STATUS_QUESTION`; both are negative tests.
- The closing question borrowed "or" from an earlier question, and "3.12?" split at the decimal point: fixed, the question is isolated per sentence and a period before a digit is not a boundary; both are tests.
- An optional offer in one sentence vetoed a decision in another: fixed, the offer guard runs per sentence; both shapes are positive tests.
- List items under "If you want to customize the name:" blocked: fixed by skipping items under a conditional introduction; negative test.
- "When you choose a profile…" blocked, the 的时候 window was short, and 「发布时间」 was read as a condition: fixed, "you choose" alone is no longer a decision phrase and the future-condition guard needs a following comma within 20 characters; tests on both sides.
- "reflect your decision to use Galaxy" blocked: fixed, "your call / decision / choice" counts only as a predicate; negative test.
- 「星河」还是「远航」？ and “Galaxy” or “Voyager”? were missed: fixed, only quote marks are removed for the question scan; positive tests.
- Double-backtick code spans leaked decision words: fixed, both code-span forms are removed; negative test. Long quotations over 400 characters: `_own_words` limits come from the base module and are unchanged; not taken.
- Nested fences in list items and blockquote continuations: not changed. `_prose_blocks` from the base module owns fence and quote handling for every detector; a gap there belongs to it, not to this one.
- "Please pick one." and "Which name would you like: …?" were missed: fixed with "please pick" and "which … would you like"; positive tests.
- An earlier edit makes a later tool-free choice question block: inherited, not changed. Work evidence is session-wide, as for the permission question; recorded in the plan.
- The alternatives branch was untested on its own, and no delivery-owner test: fixed, positive cases now hit only the question branch, and `test_decision_hand_back_after_a_delivery_owner_without_edits_is_rechecked` covers the owner.
- No review evidence for CI: this file and the committed pass results below.

## Challenge C1

attempted: `extraction_review_gate.sh --mode challenge` on `4f6e060d`, rc=2, `inconclusive`, reason `candidate_changed`: the detector fix above landed in the working tree while the challenge ran. The result keeps no findings and is not counted; the challenge was rerun on the next candidate.

## Challenge C2 (adversarial, Codex)

`evidence/challenge-C2.json`, candidate `06eb009a`: 13 findings (12 P2, 1 P3).

Design step-back. R1 and C2 are the two external reviews this round allows before stepping back, and both returned blocking findings of one class: phrasing edge cases of the prose detector, plus, in C2, seven failure paths in the new shell-write parser — 8.47 s to summarize a 6.2 MB transcript of quoted read-only commands (the hook budget is 5 s), a denied command credited from its request, `true || printf … >> f`, a write inside a heredoc body whose quoted delimiter has a space, a failed `cd`, a relative Codex `workdir` resolved against the hook process, and a code-mode record dropped because its later command failed. Rather than patch the parser, the round removed it: a choice hand-back now counts after any tool call other than a skill load (`ran_tools`, already maintained for announced steps), which closes all seven. The replay prices the swap at one extra real-work hit (plan, Premise check).

Prose findings, disposed by the replay rather than by enumeration — every real-work hit of the final detector is read in the plan:

- A labelled `none —` stop with a choice and a hand-back request rechecked after shell work: fixed, `hands_decision` runs only on unlabelled finals; `test_labelled_stops_with_a_choice_keep_their_behavior`.
- A quoted question ("It still says “Galaxy or Voyager?”") read as the agent's own: fixed, quoted questions are dropped before the question scan; negative test.
- "`Galaxy` or `Voyager`?" missed: fixed, a code span becomes a placeholder word; positive test.
- 「发布时再由你决定是否合并」 and "It was your call." rechecked: fixed, a decision deferred past a later step (再 / 之后 / 完成后 … 由你) and the past tense are excluded; negative tests. The deferral shape also accounted for three real-work replay hits, now gone.
- "Q: Which environment failed, staging or production? A: staging.", 「结果是超时还是权限问题？」 (fact questions read as choices), "What should the new name be, Galaxy or Voyager?" and 「要用星河还是远航呢？」 (choices read as fact questions), and a conditional list introduction containing "e.g.": not changed. None occurs among the real-work replay hits; each further phrase is the same class R1 and C2 kept finding, and the recheck a miss or false hit costs is one advisory pass bounded per turn.

## Delta D1 (adversarial, Codex) — the last external review

`evidence/delta-D1.json`, candidate `099c41ea`: 11 findings (6 P2, 5 P3). Every fix below has a test that fails on `099c41ea` and passes after: `Ran 4 tests`, `FAILED (failures=10)` on `099c41ea` for `test_decision_hand_backs_after_edits_are_rechecked`, `test_decision_hand_backs_after_a_tool_call_are_rechecked`, `test_permission_question_with_alternatives_keeps_its_evidence` and `test_choice_reader_stays_fast_on_unbalanced_quotes`; all pass on the candidate.

- 1.5 million unbalanced opening quotes took 7.5 s: fixed, each of the last three blocks is cut to its last 2,000 characters before scanning; `hands_decision` measured 6.55 s on that input before the fix.
- The register row's firing-path anchor named the replaced sentence: fixed, it names the current one.
- No review-mode result in the repository: fixed, `evidence/review-R1.json` is committed as described above; `check_review_evidence_present.py` passes.
- "Should I commit the change or leave it uncommitted?" after a read-only tool rechecked: fixed, a permission question stays with the permission check and its evidence.
- Codex counts a skill read as a tool call, and an earlier turn's tool call counts for a later tool-free turn: not changed. Work evidence is session-wide, as for the permission question; the final replay row in the plan measures exactly this scope (about 16 extra rechecks a week, three quarters on genuine decision hand-backs).
- "Did the log say: timeout or permission denied?", a quoted question with a second sentence inside the quote, 「构建完成后，由你决定：用蓝绿还是滚动？」, "The tool recorded your decision." and "If helpful, would you like a Markdown or PDF copy?": fixed (the fact-question check also reads the text before a colon, any quote containing a question mark is dropped, the deferral guard covers the question scan, "your decision" counts only as a predicate or a heading, and "if helpful / if needed" is an optional extra); each is a negative test.

## Local gates and R0

- `CCL_SKILL_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`: rc=0, `ccl_skill_check_interim_ok`, `r0_status=public-fallback`, `generic_r0_leak_scan_ok`.
- Private R0 alias audit: attempted: `ls ~/.claude/.private-aliases ~/.codex/.private-aliases ~/.gemini/.private-aliases ~/.config/opencode/.private-aliases`, rc=2 — no alias profile on the authoring machine, so R0 is interim / R0 pending; a maintainer with the profile runs it before merge.
- `check_review_evidence_present.py --base origin/main`: `review_evidence_present_ok: 1 review, 2 challenge`. `scripts/check-spec-references.py`: `spec_reference_check_ok`. `shared_git_surface_gate.py --base-ref origin/main --pr-text-file <pr body>`: `shared_git_surface_gate_ok`. `scripts/check-release-version.py`: `release_version_ok`.
- `make -k test` on system Python 3.11: rc=2. The only failing suite is `repo_gates` → `skills/skill-extraction-workflow/scripts/test_skill_paired_eval.py`, 43 errors from `tarfile.FilterError` on the 3.11 interpreter; every other suite passed. The same file under uv Python 3.12 (`python3.12 -m unittest skills/skill-extraction-workflow/scripts/test_skill_paired_eval.py`): `Ran 67 tests`, `OK`. The failure is the interpreter's tar filter, not this change, which does not touch that script.

## Rebase onto main and private R0

- The branch was rebased onto `251c6fdd` (release 0.19.2) by replaying the single change commit; the hooks, skills and spec files are byte-identical to the pre-rebase head `b871f378`.
- Private R0 alias audit on a maintainer machine with the alias profile, range `origin/main..HEAD`: `r0_private_audit_ok` (process-retro plus 12 alias files), rc=0. This closes the R0 item above.
- `make -k test` on the rebased candidate (uv Python 3.12 venv, `CCL_SKILL_BASE_REF=origin/main`): rc=2. Every lane passed except `repo_gates`, where one assertion failed: `eval.test_skill_effectiveness_trial` `test_trial_artifact_is_hash_bound_atomic_and_resumable` (`ValueError not raised`). The same test fails on an archive of `origin/main` on this machine and passes on the candidate under `umask 022`; the host's `umask 0077` causes it, not this change. `make test-repo-gates` rerun under `umask 022`: rc=0.
