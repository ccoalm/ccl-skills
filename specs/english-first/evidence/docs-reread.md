# Validation of batch 3, slice 2: the guides under docs/

## Comparison with the Chinese text

The bug-fixing guide was compared with its Chinese version by someone who had not written it: no rule, condition or number is missing. One entry was corrected. The Chinese said that every `git bisect run` exit code other than 0 and 125 means "bad"; codes above 127 stop the bisect.

Two readers who had not written the text compared the other 24 pages with the Chinese version from before batch 2, all in full. They found 21 sentences whose meaning had shifted and no reversed rule. Before that, the reread itself had found six requirements that the first English version had turned into suggestions. All are fixed.

## Errors in the original that are now corrected

| Page | The page said | What is true | How it was checked |
| --- | --- | --- | --- |
| `docs/auto-test-manual.md` | Install the npm package `@larksuiteoapi/lark-cli` | The package is `@larksuite/cli` | `npm view` answers 404 for the first and lists a `lark-cli` command for the second |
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

## Repeats

A rule that stood twice on a page now stands once, where the reader needs it. The only testing line removed is an exact repeat of another line on the same page (end-to-end tests also carry the case ID and go into the same report).
