# PR #76: fixes after review, self-reviewed by the implementer

The review rules for shared skills (`dual-track-review-gate.md`) require proof that the implementer's self-review came before the independent review. This file is that proof: it was committed on its own before the independent review. The commit that lands the change came only after the independent review had passed and its findings were handled. The file was updated again before each of the review rounds 2 to 8.

The parts involved:

- `obligation-ledger.py` parses the skills' Markdown, matches every old obligation to its present text (its *carrier*), and renders and audits the ledger in this directory.
- The identifier check in `check-ccl-skills.sh` rejects long numeric IDs in skill text and exempts the numbers in DOI and W3C links. *Laundering* below means hiding a forbidden ID inside something shaped like such a link.

## Changed files

Against PR head `d910db9`, the first candidate changed exactly these 8 files. This record is not part of the candidate.

1. `skills/skill-extraction-workflow/scripts/obligation-ledger.py`
2. `skills/skill-extraction-workflow/scripts/check-ccl-skills.sh`
3. `skills/skill-extraction-workflow/scripts/impact-chain-gate.rb`
4. `skills/skill-extraction-workflow/scripts/test_entrypoint_domain_scan_terms.sh`
5. `scripts/test_check_spec_references.py`
6. `specs/065-uiux-evidence-delivery/obligation-mapping.jsonl`
7. `specs/065-uiux-evidence-delivery/obligation-preservation.md`
8. `specs/065-uiux-evidence-delivery/validation-evidence.md`

After the first review `skills/skill-extraction-workflow/scripts/test_obligation_ledger.sh` was added (file 9). After the fourth, a new `skills/skill-extraction-workflow/scripts/test_obligation_ledger_repo_audit.sh` was added (file 10), together with its registration line in `test_check_ccl_regressions.sh`.

## What the first candidate fixed

- **The audit runs on the real repository.** `obligation-ledger.py audit`, the completion command that PR #76 names, exits 0 at head. Before the fix it exited 1 with `CARRIER_COMPOSITE_NOT_UNIQUE count=0`. After the mapping fix it prints `audit_ok domain=50 rows=1240 unresolved=0`.
- **Five parser defects**, each shown with a failing input and a control input: how `table_cells` pairs backticks; `section_body_ranges` slicing the raw text and not the masked text; `compound_clauses` not masking inline code; `mask_inert_markdown` taking a continued paragraph line for indented code; and a backslash in the last cell swallowing the pipe.
- **The laundering escape through DOI and W3C exemptions is closed.** A forged suffix shaped like a DOI could carry a long numeric ID. The sample is now the RED test leg `laundered-suffix-id`.
- **Test fixtures no longer pick up untracked files** (`--others --exclude-standard` removed), so they scan only tracked files, like the checker they test.
- **The failure message of the bank-only resolver explains the rule for bare references.** How it resolves references was left unchanged on purpose: matching owners by full path would wrongly pick up `file:skills/...` locator lines.

### Edge cases and failure paths

- On the repository's real skill text the parser changes alter nothing else: a new render of the ledger changed only the repaired carrier rows and left every other byte the same.
- Limit of 9 digits: real DOI and W3C references contain 8-digit runs, while timestamps (14 digits) and snowflake IDs (18 to 19) are still flagged. A future legitimate DOI with 10 or more digits would be a false alarm, not a miss (fail closed).
- After the fix to `mask_inert_markdown`, an indented line counts as code only after a blank line or inside an indented block that is already open, which follows CommonMark's rule on interrupting a paragraph.

### Red before, green after

- `laundered-suffix-id` in `test_entrypoint_domain_scan_terms.sh`: with the old expression the sample passed the gate; now it is flagged.
- Each parser defect has a probe that produced a wrong parse before the fix and a correct one after. All 76 mutants in `test_obligation_ledger.sh` are green.
- Untracked fixture: a live probe with an untracked work-in-progress spec showed both directions. Before the fix the suite was falsely red while the real checker was green; now they agree.

### Deterministic checks

- `check-ccl-skills.sh` (`CCL_SKILL_BASE_REF=origin/dev`): `ccl_skill_check_clean_ok`.
- Fast lane: all 31 suites green.
- `test_obligation_ledger.sh` (76 mutants), `test_entrypoint_domain_scan_terms.sh`, `test_impact_chain_self_adjudication.sh` (A1 to A23) and `test_check_spec_references.py`: the existing contracts of the changed scripts still hold.

## Eight rounds of independent review

Each round was a full review plus a challenge, a second review that tries to break the change; the table calls them the two lanes. The affected suites are recorded as green after the fixes of rounds 1 to 3, and the audit of the real repository after rounds 4 and 5. Round 6 records that all suites and gates ran again but gives no result, and round 7 records no rerun. Wherever the audit of the real repository was recorded, it gave `domain=50 rows=1240 unresolved=0`. In all eight rounds the parser changes left the ledger rows of the real text unchanged. Reruns of the full gate and the fast lane are recorded for rounds 1, 2, 4 and 6.

| Round | Chain | Packet SHA-256 | Findings | Outcome |
| --- | --- | --- | --- | --- |
| 1 | `pr76-review-fix-20260830` | `28da3272…` | 5 | All confirmed and fixed |
| 2 | `pr76-review-fix-r2-20260830` | `760a3d57…` | 4 | 3 fixed, 1 disproved |
| 3 | `pr76-review-fix-r3-20260830` | `5e2429fb…` | 1 P1 from each lane, the same point | Fixed |
| 4 | `pr76-review-fix-r4-20260830` | `7af22bca…` | 3 | 2 fixed, 1 proposed fix rejected |
| 5 | `pr76-review-fix-r5-20260830` | `ddc0cf26…` | 1 P1 from each lane | Both fixed |
| 6 | `pr76-review-fix-r6-20260830` | `7b82b259…` | 1 P1 from each lane, the same family | Both fixed |
| 7 | `pr76-review-fix-r7-20260830` | `ce562e6d…` | 1 P1 from each lane | 1 fixed, 1 rejected |
| 8 | `pr76-review-fix-r8-20260830` | `a309008f…` | 1 P1 from each lane | Both risks accepted and documented, no fix made; the candidate did not change |

The candidate that round 8 reviewed matches the diff that landed. This record is where its two findings are answered.

### Laundering numbers through link exemptions

How the exemption works now, and the finding behind each part:

- **Runs of digits are merged across punctuation before counting.** If any merged run in an exempted range is longer than 9 digits, the range loses its exemption. Round 1 (P1) found that a long ID could be split by a separator; round 2 (P1) that two separators in a row still split it; round 3 (P1) that a DOI also accepts `;():+` as separators, so `123456789+123456789` got through. The separators are now all punctuation the DOI payload accepts (`[-._/;():+]+`). Letters still end a run. RED legs: `split-run-id`, `split-timestamp-id`, `double-separator-id`, `plus-split-id`, `colon-split-id`.
- **Only the payload is exempt:** the DOI suffix after the registrant's slash, and only the date in a W3C link. In round 2 the challenge showed that a purely numeric DOI was flagged; `10.1038/35057062` is now a GREEN control and `20260830--123456` is red. In round 5 (P1) the report name in `CG-FINAL-123456789-format-20251028/` hid a 9-digit ID because the whole URL was exempt. The narrower range also closed the channel through a forged registrant of 8 or more digits, which is now flagged. Real registrants have 4 to 6 digits, below the lower limit of the scan, so they are not affected. RED legs: `report-name-id`, `registrant-id`.
- During round 2, one attempted fix merged only a single digit after a separator. The test case `split-run-id` from round 1 caught it at once.

After round 5 the test had 18 kinds of input that must be rejected, plus 3 legitimate control samples.

Rejected:

- **Round 4, challenge P1: shorter splits such as `1234567+1234567`.** Treating every merged run over 9 digits as a leak would flag common real DOIs: `10.1016/S0140-6736(20)30183-5` merges to 16 digits, and SICI forms to 19. Groups under 8 digits are also below the gate's basic limit in prose (a run of `[0-9]{8,}`), so a DOI offers no more room for smuggling them than plain text does. The exemption only has to avoid hiding IDs that the basic scan would report; making the whole gate stricter is not its job.
- **Round 7, P1: registrants of 8 to 9 digits as false alarms.** None has been seen in practice (4 to 6 digits is usual), a mistake here would be a false alarm and not a miss, and all gates are green on this repository's text. Exempting them would reopen the channel closed in round 5, so `registrant-id` locks this on purpose. If a real one appears, the note on that leg says how to relax it: a policy change with evidence.
- **Round 8, P1: splitting with a letter, `123456789x123456789`.** The risk is accepted and documented as leftover channel (b) below, on record since round 3; only the proposed fix is rejected. That fix, merging across letters plus a whitelist of single links, would replace a rule about shapes with a list of instances that needs a gate change for every new reference. It would also turn the real control `s15516709cog1202_4` red (13 digits once merged). `rg -q '[0-9]{8,}[A-Za-z][0-9]{8,}' skills/*/SKILL.md skills/*/references/*.md` finds nothing.

### Telling code from prose in Markdown

- **Paragraph tracking (round 1, P1).** Indented code is recognized by whether a paragraph is open (`paragraph_open`), not only after a blank line, so code after a heading or a closed fence is masked too. ATX headings and thematic breaks do not open a paragraph.
- **Verbs before a colon (round 1, P1).** `compound_clauses` splits a list after a colon when an action verb stands before it. It now looks for the colon and the verb after code spans are masked, so that code cannot supply either.
- **Setext headings (round 4, P1).** While a paragraph is open, a line of only `=` or only `-`, indented by at most 3 spaces, is a heading underline and closes the paragraph.
- **Lists (rounds 5 and 6).** The same tracking applies inside a list item. A line indented 4 or more columns from the item's content column is masked only when no paragraph is open. A heading underline, an ATX heading or a thematic break closes the paragraph, and a lazy continuation line stays visible. A list item whose first line is empty, an ATX heading or a thematic break does not open a paragraph.
- **Block quotes (rounds 6 and 7).** The quote prefix is removed before the content is classified, and code inside the quote is judged by its indentation from there. A heading or a thematic break in a quote closes the paragraph; prose in a quote still opens one, and an indented line after it stays visible as a lazy continuation.
- **Disproved (round 2, P2: a comment followed by indented code).** A comment on its own line is blanked and treated as an empty line, so the code after it was already masked. An indented line after `text <!-- c -->` stays visible, which is correct lazy continuation. Two cases now pin this: `mask-code-after-comment-line` and `mask-comment-inline-continuation`.
- **Tests.** `test_obligation_ledger.sh` gained a parser-boundary leg in round 1 with 12 cases: the original version of the PR failed 6 of them and the fixed version passed all. For the version between the two, 3 cases were confirmed red only by reading the code. The leg grew to 26 cases by round 7.
- **Accepted (round 8, challenge P1: a line with a tab after the quote marker, `>\tMUST…`, is masked when it should not be).** This is a tab variant of a container already covered. If it ever hit a real obligation, the audit would fail loudly and not pass silently. `rg -q $'>\t'` finds nothing in the text this code masks.

**When to stop.** The masking findings of rounds 4 to 7 all concern paragraphs and indentation inside block containers. Round 7 brought top level, lists and quotes under one set of rules with regression cases. Deeper nesting, such as code in a list in a quote, will be accepted and documented if someone raises it again and the ledger rows of the real text do not change. This code serves the skill documents of this repository; it is not a general CommonMark implementation.

### Reproducing the ledger

- **Base resolved once (round 1 P2, round 2 P2).** `--base` is resolved to a commit once in main, and every comparison uses that commit, so the header and the rows cannot come from different bases. A base that has moved shows up as `STALE_LEDGER`.
- **Real audit in CI (round 4, P2).** Until then only synthetic fixtures ran in CI. `test_obligation_ledger_repo_audit.sh` reads the pinned 40-hex base SHA from the committed ledger's header and audits the real mapping and ledger again, in about 6.7s. It is in the heavy lane, which CI requires with `--full`, so it does not slow pre-commit. To allow a byte-for-byte replay, the header records only the resolved SHA, as in the original PR; the `ref @ sha` label introduced during these fixes was withdrawn. During this round other work moved origin/dev from e322db4 to 7433f69. The ledger kept the PR's base `e322db47…`, and the pinned audit stayed green, which is the property the test protects.

## Integration: routing bank not rerun

- downscoped:PR76-INTEGRATION-TRIM-NO-BANK-RERUN — The only routing change that integration made to `terminal-cli-dev` was to fold a redundant short list in its description into the full one, to fit the budget (831 to 785 characters). The four carrier sentences in the mapping stay word for word, and the audit is green. The clause `Node.js CLI → nodejs-service-dev` landed in its own round with the bank task `route-nodejs-cli-not-terminal`, and the register row of that round covers its evidence. A cut in wording alone does not change the meaning of any input to a routing decision, so the bank did not run again. If a later routing evaluation shows that the cut affects the choice, treat it as an ordinary regression.

## Known remaining risks, deliberately not fixed here and left for the author to decide

- **Content of 065, for the author of PR #76 to decide.** The ledger records the removal of the WCAG 2.2 success-criteria summary and the APCA guidance as `retired-dead` plus `strengthened`, the words its schema offers. Whether ledger row 175, which claims that its text has moved, should become an explicit retirement is also open. Neither belongs to this round of fixes.
- **`test_uiux_loading_budget.sh`** had 0 bytes left at the time under its limit of 90% of the old default load; the limit was later raised to 95%. The test still pins a literal SHA. Changing to an absolute limit or a merge-base baseline is a policy change.
- **Observations from review, not changed:** the EXEMPT waiver table in `register-firing-path-resolution.rb`, and the time the new suite adds to the fast lane. The record does not say more about either.
- **Two leftover ways to launder numbers,** both by splitting within an allowed shape. Channel (a), the registrant, was closed in round 5. (b) A letter as separator (`123456789x123456789`) does not merge runs, because bridging letters would flag the real DOI suffix `s15516709cog1202_4`. (c) Groups of fewer than 8 digits (`1234567+1234567`) stay below the gate's limit of `[0-9]{8,}`, invisible in prose and URLs alike; a stricter rule would flag common real DOIs with several small groups (Lancet and SICI forms). Closing these needs a semantic check with an online resolver, which is beyond a deterministic lexical gate and is left as a policy decision.
