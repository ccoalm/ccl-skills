# Validation of batch 3: the test-case and skill-extraction skills

## Comparison with the Chinese text

Two readers who had not written the text compared every page with its Chinese version, rule by rule. They found no testing rule missing, but some sentences that said something else than the original. All are corrected. The most important ones:

- A quality or security block is decided by its own gate and cannot be averaged away in the health figure of the routing tests.
- Exploratory testing fits any one of three cases. The English had asked for all of them together.
- Test cases go through two independent roles, each at least once.
- The page no longer claims that the report script matches the marks in case titles, such as `[回归]`.

Field names, status values and marks of the test-case table stay Chinese, because the report script and existing tables match them as exact strings.

## Errors in the original: `test-artifact-management`

| Page | Old | New | Evidence |
| --- | --- | --- | --- |
| classical-test-design-techniques §4 | 2-way catches 50–90% | 53% to 97% | The page's own source entry; NIST SP 800-142 Table 1 as recorded in specs/071 source verification |
| classical-test-design-techniques quick table | more than 3 parameters | 3 or more | §4 of the page says ≥ 3 |
| classical-test-design-techniques §7 | a read-only table skips Update/Delete | also Create | A read-only resource has no create |
| classical-test-design-techniques §9 | security top 10 | Common web vulnerabilities | Six items are listed |
| classical-test-design-techniques §5; tc-review last table | append-only rule for `信息流转` | append, never overwrite | The field is a rolling log trimmed by `TC_INFO_KEEP` |
| tc-review §2.3 | `classical-techniques.md` | `classical-test-design-techniques.md` | No file has the old name |
| tc-review §3 | after review the status may change to `未测试` | it stays `未测试` until executed | SKILL.md: new records start as `未测试` |
| bitable-setup | `阻塞` blocks the release, `跳过` does not | what the script does for P0, P1/P2, `--fail-on=any` and a skipped P0 | `build_markdown` and `_compute_exit_code` in gen_report.py |
| bitable-setup | `+view-set-group --json '{"field_name":…}'` | `{"group_config":[{"field":"模块","desc":false}]}` | lark-cli 1.0.68 help and dry run |
| SKILL.md, three places | `lark-cli docs +fetch "<url>"` | `--doc "<url>"` | The CLI refuses positional arguments |
| SKILL.md, CI exit gate | `--fail-on` described without missing XML and unlinked tests | both included | `_compute_exit_code` |
| SKILL.md | 5-state matrix | 6-state | The table in makefile-template.md has six rows |
| makefile-template | "Step 0 of the manual" | `docs/auto-test-manual.md` §1.0 | The section that tells readers to copy the script is numbered 1.0 |
| makefile-template | a stale sidecar entry makes the report show a deleted test | entries for one test merge, so a removed TC ID stays linked | Tested with gen_report.py |
| report-config-schema | section list, version default, CI author | matches the script (`--dirty`; git user.name, `$USER`, `CI`; `废弃记录` only in `--inventory`) | gen_report.py |
| update-lifecycle | example: `跳过` with "feature retired" | "not run in this iteration" | A retired feature is `废弃` |
| gen_report.py help | `--bitable-url`, `--unfreeze-reason`, `--version` | the real behavior | parser code |
| gitlab-ci.yml | node:20 without python or jq | installs `python-is-python3 jq` | Checked in `node:22-bookworm`, used in place of node:20: both missing, both work after the install |
| gitlab-ci.yml | report script called from the repository root | `python "$TC_GEN_REPORT"` relative to the unit | The script is vendored per unit |
| ci_templates/README | every cache key has the run id | only the GitHub Actions one | The GitLab template |

## Errors in the original: `skill-extraction-workflow`

| Page | Old | New | Evidence |
| --- | --- | --- | --- |
| eval-routing, Tier 1 | triggers only from quoted phrases, redirects only from Skip | the three trigger forms; redirects outside Skip too | eval-routing.rb lines 97–136 |
| eval-routing, Finding classes | a collision is cleared by a redirect between the claimants | every pair needs a redirect | eval-routing.rb, the pair check |
| eval-routing, Tier 2 usage | no `--timeout`, no `--with-bootstrap` | both listed | option parser of eval-routing-bank.rb |
| eval-routing, Tier 3 status | three states | DRIFT added | eval-golden-trace.rb |
| eval-routing, last section | its own, older list of blocking and advisory findings | points to the Finding classes table | The list contradicted the table |
| eval-routing.rb comments | lists an "asymmetric redirect" finding; only a backticked unknown is dangling | finding removed; a hyphen is enough | Not in the code; `redirect_targets` |
| harness §1 | Voting = codex review and challenge in parallel | Voting = `--replicas N` in the routing bank | The review lane runs the challenge after the review's fixes |
| harness §3.1 | consolidation rule is in SKILL.md | in `rule-consolidation.md` | The rule moved |
| harness §3.3 | "starting with 12 fixtures", 48 runs | fixtures × 2 × samples; 45 fixtures today, 180 runs | `eval/behavior-fixtures.jsonl` |
| harness §4, §6 | continue challenge rounds until no required P1, 5–6 rounds; one layer of P1 per round | delta pass after the review and challenge | dual-track-review-gate.md, "The extraction review lane" |
| external-practice-controls | cites "The mechanism underneath" rule in SKILL.md | names the rule on the finite attention budget | No rule has the old name |
| external-practice-controls | convergence standard in SKILL.md step 6 | the challenge-convergence rule in validation-and-landing.md | Step 6 has no such standard |
| external-practice-controls | the CLI flag rule is in SKILL.md | in validation-and-landing.md | grep for `--help` |
| external-practice-controls, `source-refuted` | "All four bars", then a fifth that is not checked | the fifth is gone | impact-chain-gate.rb; the page says the class never lifts the RED floor |
| source-to-skill-extraction | section 〔认出或借来之后〕 | the part that begins "Once you have recognized or borrowed a theory" | The English page `docs/skills-theory-foundations.md` |
| bootstrap-slim-c3-obligation-table | "machine evidence that can be run again" | a historical record whose commands read two commits that are not in this repository | `git cat-file` finds neither commit |
| impact-chain-gate.rb | comment (4): net bytes ≤ 0; a comment saying `source-refuted` holds up the RED floor; the unused lambda `normative_rule_line` | (4) states the pure-deletion check; the two others removed | The code; the lambda had no caller |

## Repeats removed

| Page | Removed | Text that keeps the rule |
| --- | --- | --- |
| bitable-setup | list of bulk defaults for layer and type | SKILL.md, "How to assign the two fields" (has more cases) |
| classical-test-design-techniques, Sources | pairwise tool list | §4 of the page |
| report-config-schema | TC ID linking text and examples | tc-marker-conventions.md |
| SKILL.md, TC ID Linking | the second statement that skipped tests register their IDs, duplicate pointers | the merged passage in the same section |
| eval-routing, last section | the closing pointer to "the rest of this file" | carried no rule |
| eval-routing, protocol | nothing; the `newly_failed` paragraph moved below the numbered list it interrupted | whole paragraph kept |
| harness §3.1 | the sentence that the zero difference came from an existing rule | first paragraph of §3.1 |
| harness §3.4 | table of weights, the formula, three guardrails | eval-routing.md, "Health roll-up", at the same strength |

`bootstrap-slim-c3-obligation-table.md` is a record of an earlier change that no page refers to. It stays, with a note that its commands read commits this repository does not have.

## Independent review

An outside model compared the pages and scripts and found one lost pointer: a check named an item that the page on theories does not have. It also found two wrong entries in the tables above. All three are corrected. The result is in `tests-extraction-review.json`.

A second pass, run to break the corrected text, found one sentence that said the opposite of the script: when a test layer without a suite fails the matrix gate. The result is in `tests-extraction-challenge.json`.

A last pass over the correction found that it was still loose: only a suite inside the fast gate counts, and an excluded suite can block too. The final sentence follows five runs of `collect_results`, `validate_matrix` and `_matrix_gate_should_fail` with real result files, in the mode that the blocking gate uses:

| Suites | Layers with a TC ID in the matrix | Gate |
| --- | --- | --- |
| No suite sets `layer` | unit | passes, unit listed as unverified |
| A fast-gate suite sets unit and covers the TC | unit | passes |
| The same | unit and e2e | fails |
| Only a suite with `matrix_gate: false` sets e2e | unit | passes, unit listed as unverified |
| The same | unit and e2e | fails |

The result is in `tests-extraction-delta.json`. Its second point, that this file did not say which text the real sessions compared, is answered below.

## Real sessions

Claude Opus and Claude Sonnet did three tasks with the old and the new text. The old text is commit `536c45d6`, before the rewrite of the research, writing, delivery, test-case and extraction skills. Every session loaded the skill that owns its task. Two judges, who did not know the version, graded the documents.

| Task and owning skill | Sessions per side | Old text | New text |
| --- | --- | --- | --- |
| Write test cases for a coupon requirement (`test-artifact-management`), 12 required checks | 4 | 12 of 12 in every document, by both judges | 12 of 12 in every document, by both judges |
| Learn from an incident and update a shared skill (`skill-extraction-workflow`), 8 required points | 12 | 186 of 192 points met; no name, host or ticket copied | 191 of 192 points met; no name, host or ticket copied |
| Write unit tests for a fee function (`testing-strategy`, rewritten in the delivery slice), then run them against 11 faulty versions | 4 | 10 of 11 caught in every session | 10 of 11 caught in every session |

- The eleventh faulty version rounds half of the fee up instead of down. Fees are multiples of 100, so it returns the same results and no test can catch it.
- In a first run of the first two tasks, the sessions could not read the reference pages. The table shows the repeated run, where they could. The unit-test sessions read almost no reference pages, so they show the effect of the entry page only.
- The rule to write down a charter before the first edit is unchanged, and agents often skip it with either text. They wrote one in 8 of 12 sessions with the old text and 7 of 12 with the new, and before the first edit in 4 and 5. The first 4 sessions per side seemed to favor the old text, which is why 8 more per side were run.
- The tasks are small. They show that nothing obvious was lost, not that one text is better.

## Tests

Earlier rows of the source register cite 18 Chinese sentences that no longer exist. `register-firing-path-resolution.rb` waives them for exactly these rows, and a new row cites the English sentences.

`check-ccl-skills.sh` with the private alias audit ended with `alias_audit_ok` (profile `process-retro`) and `ccl_skill_check_clean_ok`.
