# Validation of batch 3, slice 2: the guides under docs/

## Comparison with the Chinese text

The bug-fixing guide was compared with its Chinese version by someone who had not written it: no rule, condition or number is missing. One entry was corrected. The Chinese said that every `git bisect run` exit code other than 0 and 125 means "bad"; codes above 127 stop the bisect.

Two readers who had not written the text compared the other 24 pages with the Chinese version from before batch 2, all in full. They found 21 sentences whose meaning had shifted and no reversed rule. Before that, the reread itself had found six requirements that the first English version had turned into suggestions. All are fixed.

## Errors in the original that are now corrected

| Page | The page said | What is true | How it was checked |
| --- | --- | --- | --- |
| `docs/auto-test-manual.md` | Install the npm package `@larksuiteoapi/lark-cli` | The package is `@larksuite/cli`; the three CI templates that install it are corrected too | `npm view` answers 404 for the first and lists a `lark-cli` command for the second |
| `docs/auto-test-manual.md` | A Go command that sets `TC_SIDECAR` in front of `mkdir` | The variable has to stand in front of `go test` | Ran the shell form: the variable is empty after `&&` |
| `docs/auto-test-manual.md` | `make report-run` runs the suite commands of the config | It runs `make test`, then `gen_report.py` | Template in `makefile-template.md` |
| `docs/auto-test-manual.md` | Three kinds of matrix drift | Four; a layer mismatch is the fourth | `gen_report.py` |
| `docs/feishu-binding-handbook.md` | `gen_report.py` has a sync option; the secrets are named after Feishu | No such option; the templates read `LARK_BOT_APP_ID` and `LARK_BOT_APP_SECRET` | Options of `gen_report.py`; the CI templates |
| `docs/feishu-binding-handbook.md` | A teammate uses the app secret locally, and never gets the app secret | A teammate previews with `--dry-run` under their own login | `gen_report.py` uses the user identity outside CI |
| `docs/feishu-binding-handbook.md`, `docs/auto-test-manual.md` | Only CI writes case status; testers write case status by hand | CI writes automated cases, testers write manual ones | The two pages disagreed; the manual describes the working process |
| `docs/empty-repo-init-handbook.md` | Create a worktree as soon as the repository exists | A first commit has to exist | `git worktree add` fails in a repository without commits |
| `docs/empty-repo-init-handbook.md` | Step 0.3 is recommended in the table and required in the text | Required | The phase summary says the same as the text |
| `docs/empty-repo-init-handbook.md` | A contract check that always exits 0 | `--enforce` makes it fail on a gap | Help text of the script |
| `docs/project-assessment-handbook.md` | Severity P0 to P3 | P1 to P3 | Report template of `product-rd-workflow` |
| `docs/f4-skill-effectiveness-harness.md` | T2 measurements are a choice | They are required for a routing change | `eval-routing.md` |
| `docs/figure-and-table-handbook.md` | A limit of 25 words per sentence has no reliable source | It has one (GOV.UK) and is a house style | `figure-and-table-craft.md` |
| `docs/figure-and-table-handbook.md` | A short list of blocking findings | The list now matches the two checkers | Error codes in `figure-lint.py` and `doc-lint.py` |
| `docs/platform-infra-handbook.md` | The log ID comes from the authenticated identity | Only lane and routing keys do; the edge checks or creates the log ID | R1 of `platform-observability` |
| `docs/platform-infra-handbook.md` | The upstream timeout comes from the caller's deadline | The downstream call has to fit the caller's remaining time | R4 of `platform-service-connectivity` |
| `docs/worktree-isolation-handbook.md` | Use an MR when the default branch is protected | Always | `merge-and-teardown.md` |
| `docs/worktree-isolation-handbook.md` | Clean up at once, with no check for other users of the tree | Check first, also before a bulk cleanup | `merge-and-teardown.md` |
| `docs/worktree-isolation-handbook.md` | The manual check comes first and ignores submodules | The script comes first; the manual check covers submodules | Step 0 of `worktree-isolation` |
| `docs/ARCHITECTURE.md` | OpenCode never sees the final reply; one command reproduces CI; an incomplete table of hooks | The V2 plugin passes the reply; the command is one part of CI; the table is complete | `ccl-skills.ts`, `Makefile`, `hooks/hooks.json` |
| `docs/multi-agent-delegation-handbook.md` | Every host checks that a worker loaded its skills | Only hosts that report the end of a worker, in repositories that opted in; the controller checks in every case | `multi-agent-delegation`, `hooks/hooks.json`, `ccl-skills.ts`, `agy-bridge.py` |
| `docs/doc-writing-handbook.md`, `docs/SKILLS.md` | Other owners for user stories and for a technical design | `requirement-intent` and `product-rd-workflow` | `agent-context/session-start.md` |
| `docs/backend-dev-handbook.md` | One architecture skill per language, no Node.js | One skill for all languages; Node.js has its own implementation skill | `skills/` |
| `docs/skills-theory-foundations.md` | A test at the lowest layer; a wrong paper title; a link to another edition | The lowest layer that proves it; the real title; the 2021 edition | `testing-strategy`; the titles of both pages |

## Repeats

A rule that stood twice on a page now stands once, where the reader needs it. The only testing line removed is an exact repeat of another line on the same page (end-to-end tests also carry the case ID and go into the same report).

## Independent review

An independent model of another family reviewed commit `1638ae6d` against `b8eb6a8c`. The result is in [docs-review.json](docs-review.json): seven findings (five P2, two P3), all confirmed and fixed in the commit that follows it. Three of them were corrections above that had been carried out on one page or line but not on the others: who updates the status of automated cases, where the Go helper goes, and the Node.js owner. Two were new inaccuracies: what older OpenCode events record, and which hosts remind a worker. One was a command that works only inside this repository, and one a broken table row in this file.

## Adversarial challenge

The same reviewer then tried to break the guides at commit `46140ec3`. The result is in [docs-challenge.json](docs-challenge.json): eight P2 findings, all confirmed and fixed in the commit that follows it.

- Four concern the worktree guide: where the installed scripts are, what to do in a submodule, and the arguments and limits of the two cleanup scripts. A worktree made from a submodule as the guide now says was created in a throwaway repository, and `worktree-status.sh` reported it as `SAFE`.
- The bug-fixing guide let someone park a defect once a mitigation works. `defect-diagnosis` allows it only when a mitigation does not apply or would be riskier, and asks for an owner who accepts it, an alert and a deadline. The guide now says the same.
- The three CI templates still installed the npm package that does not exist.
- The fourth kind of matrix drift and the moment when results go back to Feishu were described wrongly.

A last review of the fixes alone, at commit `aa0b7204`, is in [docs-delta-review.json](docs-delta-review.json): one P3 finding. The guide said that a case counts as a layer mismatch when it did not run in that layer; `gen_report.py` counts it unless it passed there. The guide now says so.

## Pinned sentences

`test_uiux_delivery_contract.sh` compares sentences of the guides word by word, and two of them had been reworded: the backend guide now names Node.js next to Go and Python, and the design guide names untracked and ignored files in one clause. The test pins the new sentences. With either sentence removed from its page, the test ends with rc 1.

## Private-name audit

`check-ccl-skills.sh`, run with the private alias audit against `origin/main`, ended with `ccl_skill_check_clean_ok` (`r0_status=private-ok`).
