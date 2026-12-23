# Validation of batch 1

## Checks that failed first

| Case | Before the change | After |
| --- | --- | --- |
| `test_eval_routing_prose_target.sh`, case 11: phrases after `Triggers:` take part in the collision check | rc 1 | rc 0 |
| `test_check_ccl_skill_catalog.sh`, case c14: Chinese outside the trigger list is rejected | rc 1, `FAIL[c14]: gate passed but should have blocked` | rc 0 |

`check-ccl-skills.sh` also stopped a draft that had dropped two required English triggers from `skill-extraction-workflow`, `would other teammates hit this` and `teamwide recurrence`. Both are back.

`test_routing_pointer_integrity.sh` stopped another draft: it pins routes that once went wrong. Two subjects had been lost and are back, TypeScript for architecture requests and components for mini-programs. The other pins follow the new wording. For terminal tools, the description now gives the general rule, and the pins for Python, Go and Node.js check the skill body, which states each one. Deleting any of the 12 changed phrases turns the test red.

## Install and removal

Run in temporary home folders with `DISABLE_TELEMETRY=1`, Claude Code 2.1.354 and package 0.27.0.

| Command | Result |
| --- | --- |
| `npx skills add ccoalm/ccl-skills --skill grill-me --agent claude-code -y` | Wrote `.claude/skills/grill-me` and `skills-lock.json`. No hooks |
| `npx skills remove grill-me --agent claude-code -y` | Removed the skill. Empty folders and an empty lock file stay |
| `npm install --global @ccoalm/ccl-skills`, `ccl-skills install` | Installed for Claude Code, Codex, OpenCode and Antigravity. Codex reports that its hooks wait for approval |
| `claude plugin marketplace remove ccl-skills-npm`, `ccl-skills uninstall --yes`, `npm uninstall --global @ccoalm/ccl-skills` | All four tools report uninstalled. The Claude Code plugin cache and the OpenCode files stay |
| `ccl-skills uninstall --yes` without the first command | rc 5, `partial: Claude registration remains after uninstall` |
| `claude plugin marketplace add ccoalm/ccl-skills`, then install, disable, enable and uninstall of `ccl-skills@ccl-skills` | Each succeeded. The plugin cache stays |

`ccl-skills install` stops with a mode mismatch under umask `0077`; the runs above used `022`. No session was started in Codex, OpenCode or Antigravity.

## Moved text

A script compared every sentence of the old README with the new README and the three new pages. Apart from the rewritten opening, the pointer to the skill catalog, the short "Use a skill" section and one adjusted cross-reference, all sentences were present. The review then corrected two of them: what the OpenCode `--project` option does, and the plugin ID after an npm install.

## Independent review

Codex reviewed the change, and every finding was checked against the source. `review.json`, `challenge.json`, `delta-review.json`, `rule-review.json`, `rule-challenge.json` and `final-review.json` hold the full results. The branch was later rebased onto a newer `main`, so the commit IDs in those files are from before the rebase.

| Pass | Finding | Result |
| --- | --- | --- |
| Review | A Chinese full stop let a Chinese redirect pass as a trigger | Fixed; the new test case failed first |
| Review | The README did not say that edit and merge blocking needs `jq` | Fixed |
| Review | The README said a full test run is stopped once | Fixed |
| Review | A link in the architecture page pointed at a removed README section | Fixed |
| Challenge | Quoted text after "use when" hid the whole trigger list from the collision check | Fixed; the new test case failed first |
| Challenge | An ASCII arrow in the list passed the language check | Fixed; the new test case failed first |
| Challenge | `scripts/install-opencode.sh --project` installs into the checkout, not into the reader's project. The old README had the same error | Fixed |
| Challenge | The plugin ID differs between npm and Git installs | Fixed |
| Second review, of the fixes | The arrow rule rejected a C++ arrow operator as a trigger phrase | Fixed; the new test case failed first |
| Second review, of the fixes | No test covered a Chinese full stop without an arrow | Test added; it fails when the full-stop rule is removed |
| Review and challenge of the Git text rule and the arrow fix | Guessing from the characters around the arrow missed compact redirects and rejected an operator followed by a space | Replaced: `→` is always a redirect, and an ASCII arrow is one only before a skill name. The new test cases failed first |
| Last review, of the arrow rule | A skill name after an underscore was read as a redirect | Fixed; the new test case failed first |
| Last review, of the arrow rule | No test had an arrow to an unknown target | Both cases added; altering the rule in either direction makes the test fail |

No pass had a finding about the Git text rule in `AGENTS.md`.

Gemini, through the `agy` command line (external), then read the last fix and the merged `tighten-doc` description. This was an extra opinion, not a gate result. It had three findings and none led to a change: two need separators or trigger phrases that the description format does not allow, and one describes a test fixture that would stop with an error, not pass by mistake.
