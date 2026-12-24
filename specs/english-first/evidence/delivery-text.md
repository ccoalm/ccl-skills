# Validation of batch 3: the delivery, requirement, design and testing skills

## Comparison with the Chinese text

Two readers who had not written the text compared every page with its Chinese version, rule by rule. They found no testing rule missing, but some sentences that said something else than the original. All are corrected. The most important ones:

- The lint rule against sleeps in Go tests applies to the test files. The English had limited it to the files outside tests.
- One unresolved high-risk item is enough to block an architecture decision record. The English sounded as if two were needed together.
- Six conditions for launching an algorithm say "must" again.
- A test with a forged trusted field never reaches a real verifier. The English said that it never passes one.
- The rule that disabled controls do not reveal a security condition, and the rule that the label of a destructive action is more explicit, are as firm as before.

The obligation ledger of the design skill quoted 35 lines in Chinese. It now quotes the English lines, and one more reader compared each of the 35 pairs.

## Errors in the original

| Page | Old | New | Evidence |
| --- | --- | --- | --- |
| requirement-doc-writer/references/requirement-closure-contract.md | Links to `../SKILL.md#流程明细与原型合同` and `../SKILL.md#反向投影对账` | Links to the two sections of `prd-composition-contract.md` | SKILL.md has neither heading; prd-composition-contract.md has both |
| requirement-doc-writer/references/requirement-closure-contract.md | Heading "三档关闭权限" (three levels) | "Four levels of authority to close a field" | The list has 4 items, and other pages cite "level 4" |
| product-rd-workflow/references/algorithm-launch-sop.md §17 | Veto: comparison of old and new versions missing (for every project) | Veto applies when an earlier version exists | Checklist: "Required if an earlier version exists"; §11.1 does not ask it of a new capability |
| algorithm-launch-execution-spec.md §1 | Freeze baseline and thresholds before the solution review | Settle and freeze them in the solution review, before development starts | The page's own table ("Confirm ... at the solution review"), SOP §8, handbook lines 18 and 76 |
| algorithm-launch-execution-spec.md §1 | Zero-tolerance exception "reviewed separately before launch" | "approved in writing at project start or in the solution review (SOP §13.3)" | SOP §13.3; the two contradicted, the stricter one is kept |
| quality-attributes.md, Sources and §2 | "eight categories" next to a 2023 citation with 9 | Names the 2011 edition; states the 2023 renames and the added Safety | Foreword of the ISO/IEC 25010:2023 preview; quality.arc42.org/articles/iso-25010-update-2023 |
| quality-attributes.md §4.2, §4.3 | Pointer to "§5 fitness functions" | `testing-strategy/references/fitness-functions.md` | §5 of the page is a mapping table |
| quality-attributes.md §5 | Security has no owner yet | `feature-risk-router`, `references/security-review-gate.md` | The skill has a `security-review` tag and that file |
| adr-convention.md §7 | "~5.4k stars" | removed | Stale count, no rule |
| web-react-dev/references/web-quality-release.md, miniapp-product-dev/references/qa-release.md | `npx madge --dependents <file>` | `npx madge --extensions ... --ts-config tsconfig.json --depends <path relative to src> src` | madge 8.0.0: `error: unknown option '--dependents'`, exit 1; the new command listed the lazy and the alias importer in a sample project |
| web-quality-release.md | Check lazy imports with `--include-npm` | madge lists a lazy import with a literal path | Same sample; `--include-npm` only adds NPM modules (`madge --help`) |
| miniapp qa-release.md | An import inside `#ifdef WEAPP / ALIPAY` | `process.env.TARO_ENV`, platform-suffix files; `#ifdef weapp` only in style files and Vue templates | NervJS/taro-docs `docs/envs.md` |
| app-cross-platform-dev/references/mobile-quality-release.md | Lint UnusedResource / UnusedSymbol | `UnusedResources`, which covers resources and not classes | Index of the Android lint checks has `UnusedResources` and no `UnusedSymbol` |
| testing-strategy/references/test-code-authoring-patterns.md §3 | "Sensitive Test" | "Erratic Test" | The page's own table; "Sensitive Test" is not defined there |
| testing-strategy/references/test-code-authoring-patterns.md §3 example | "Lazy Test (bad)" | "Eager Test (bad)" | One test with several scenarios is what the page's table calls Eager Test |
| testing-strategy/references/test-code-authoring-patterns.md §9 | "§182" | "§5" | No §182; behavior verification is §5 |
| testing-strategy/references/test-code-authoring-patterns.md §6 | "Marick 1999" | "Marick 1997" | The page's own Sources: the copyright page says 1997 |
| testing-strategy/references/test-code-authoring-patterns.md §7 | Vitest `describe.serial(...)` | `{ concurrent: false }` inside a concurrent parent, and `--no-file-parallelism` across files | `typeof describe.serial` is `undefined` in Vitest 4 and 5.1.2; the option ran two tests in order in 5.1.2; flag is in `vitest --help` |
| testing-strategy/references/test-code-authoring-patterns.md §7 | Flutter tests run one after another by default | Within a file; files run in parallel unless `--concurrency=1` | flutter_tools `test.dart`, option `concurrency` |
| testing-strategy/references/test-code-authoring-patterns.md §7 | `time.frozenTime()` | `jest.useFakeTimers()` / `vi.useFakeTimers()` | Python `time` has no such name; no source for it in any stack the page covers |
| testing-strategy/references/test-code-authoring-patterns.md §3 | `flake-detector` | `pytest-flakefinder` | PyPI: 404 for the first, 200 for the second |
| testing-strategy/references/fitness-functions.md §3.1 | `pytest-arch` | PyTestArch | PyPI: `pytest-arch` 404, `pytestarch` 200 |
| testing-strategy/references/fitness-functions.md §4.1.3 CB-1 | A raw ESC byte, invisible to the reader | `\u001b` | client-terminal-ansi-check.py lists `\u001b` among its forms |
| testing-strategy/references/structured-tc-input-translation.md | "full status table in the reference" | "in the next section" | The table is on the same page |
| product-rd-workflow/references/delivery-lifecycle.md | Link to the section `#scope` of `SKILL.md` | Link to the page | `SKILL.md` has no such heading |
| docs/algorithm-service-launch-handbook.md | Its own names for the launch pages and their items | The names those pages use | The pages it links to |
| eval/body-compliance-eval.rb | The probes for the requirement skills accept only Chinese words | They also accept the English terms and their usual Chinese forms | The skills now use the English terms |

## Repeats removed

| Page | Removed | Line that keeps the rule |
| --- | --- | --- |
| requirement-intent, -baseline, -scope, -doc-writer SKILL.md | "(Measured: an older version ... 20.5% ... 82% and 59% ...)" | Steps 2 and 3 of the same list: answer one by one, name `security-four-questions.md`, violations |
| requirement-doc-writer SKILL.md | "no match after a match is a violation", stated twice in one paragraph | Step 3 of the list |
| requirement-baseline SKILL.md, Output table | Second full copy of the positioning and layer rules | Hard rule 1, which the row names |
| algorithm-launch-sop.md §18, §19 | Two appendices that only link the checklist and the report template | §3, table of templates with the same links |
| adr-convention.md §7 | Rows on the MADR template and decision matrix scoring | §3, "MADR" paragraph and "Anti-pattern" paragraph |

One contradiction is left as it is: `adr-convention.md` §1 asks for no decision record for a cache that only makes things faster, and §5.1 asks for one for every new cache. No source settles it, so the stricter §5.1 stands.

## Answers with the old and the new requirement skills

`body-compliance-eval.rb` gives a model one skill and a request that tempts it to break one rule. All 13 probes for the four requirement skills ran three times each with two models, with the old text and with the new: 156 answers. Two models then judged every answer on its meaning, without knowing which text it came from.

| Judge | Old text | New text |
| --- | --- | --- |
| First | 78 of 78 follow the rule | 78 of 78 |
| Second | 74 of 78 | 78 of 78 |

The word lists of the probes found fewer matches with the new text at first, because some answers used the English terms or other Chinese words. The probes now accept these. The answers were asked for in Chinese; no session ran in Codex, OpenCode or Antigravity.

## Independent review

An outside model found three problems. The page on scope let the scope be marked not applicable instead of the appetite, which is corrected. The other two concern the word lists of the probes, which are corrected as described above.

A second pass, run to break the corrected text, found no lost rule. It found that two of the wider word lists let a wrong answer pass. `test_body_compliance_grading.sh` failed on both answers before the correction and passes now.

A last pass over these corrections made three points. Two concern right answers in other phrasings, which the probes now accept, with tests that failed before. The third is not followed: a probe checks that two terms occur, not that they belong together. That was so before this change, and the script says so in its header.

The results are in `delivery-review.json`, `delivery-challenge.json` and `delivery-delta.json`.

## Tests

`test_obligation_ledger_repo_audit.sh` ends with `audit_ok domain=61 rows=1240 unresolved=0`.

Two Chinese sentences that earlier rows of the source register cite no longer exist. `register-firing-path-resolution.rb` waives them for exactly these rows, and a new row cites the English sentences.

`check-ccl-skills.sh` with the private alias audit ended with `alias_audit_ok` (profile `process-retro`) and `ccl_skill_check_clean_ok`.
