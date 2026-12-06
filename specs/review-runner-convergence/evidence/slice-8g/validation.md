# Slice 8g validation

Slice 8g of `../../plan.md`, planned in `../../slice-8g.md`: the daily prompt
names no untracked file.

## Charter

Recorded before the first script edit (`skill-extraction-workflow`,
"Extraction Charter"); this slice is a defect fix in a shared skill's script,
not a rule extraction.

| Field | Answer |
| --- | --- |
| Purpose | prevent a daily Grok review from sending a local file (its environment, the API key included) to the provider because a candidate file name holds `@<path>` |
| Scope | `code-review`: `review_diff.py` (`build_prompt`, `attempt_once`), `review_diff_clients.py` (`MENTION_READERS`), `review_diff_orca.py` (`Worker.run`), two test suites, `references/diff-first-runner.md`; out of scope as in `../../slice-8g.md` (Boundary record). No iterative-program watermark applies |
| Depth | generator/tooling change: a deterministic runner fix with tests; no skill rule text changes |
| Result classification | failure/correction: P1 shows the attachment on the baseline |
| Matching analysis | cause and fix in `../../slice-8g.md` (Cause, Fix); prevention is the runner change plus A1, A2 and A5, which fail on the baseline |
| Failure mode or success boundary | a fix that filters a guessed mention syntax would miss a form and still send a file; a fix only in the Grok client would leave other clients' prompts carrying candidate text |
| Lifecycle impact | implementation and testing of the daily review runner; review evidence every later change relies on; no product intent, design or launch stage |
| Evidence plan | produced artifacts first: this slice's probe runs (requests logged by the fake endpoint) and the test runs. Slice 8f's follow-up note is a deferred registration, so a hypothesis: reproduced on `802af4d9` (P1) with a control leg without the `@` names in the prompt (P2, P3) |
| Completion standard | A1–A5 in `../../slice-8g.md`; review, challenge and delta review by `review_diff.py`; `make test` and the CI `repository-gates` steps |

## Baseline observations

The original run used Grok 1.0.104 (external), an isolated network with a
loopback endpoint, a temporary home and synthetic credentials. The endpoint
recorded the request bodies from a real review turn. The probe scripts were
local test fixtures (not committed).

| Case | Observation |
| --- | --- |
| P1 | The baseline turn carried the synthetic secret and outside-file marker as attachments. |
| P2 | A tool read returned the fixture text without expanding file references in its contents. |
| P3 | None of eight marked project instruction files appeared in the review from the scratch copy. |
| P4 | A separate tool read rejected a binary fixture. P2 demonstrated that a text read could extend beyond the copy. |
| P5 | The untrusted checkout supplied no project instruction marker. |
| P6 | In the trusted checkout the daily ACP launch loaded four of five tested instruction files. No automatic attachment appeared. |
| P7 | Trusting the home folder produced no project instruction marker in the daily scratch-copy run. |

## Plan review

`plan-review.json`: `review_diff.py --mode review` on `f799236e` against
`802af4d9`, Codex, 7 findings (2 P1, 4 P2, 1 P3), 117 s.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | callers carry candidate text into `--intent` and `--focus`, so Grok can still get a mention | adopted: fix step 2, Grok passed over when its prompt holds any `@` (A5, local and Orca host) |
| 1 | a model persuaded by candidate text can make grok read a file outside the copy | probed (P4, P2): `read_file` reads outside the copy without asking. The binary read was refused. Out of scope as a model-initiated read, which any reviewer with a read tool shares; recorded as the slice's follow-up and the reference's read-boundary sentence corrected |
| 2 | a candidate's rule files may reach grok at startup | refuted by probe P3: none of eight rule-file names in the copy reached any request |
| 3 | `test_review_diff.sh` requires untracked names in the prompt | adopted: sections 10, 10b and 10e now check the saved diff the fake reads and that the prompt names none (A2) |
| 4 | A2 must check the diff the reviewer reads | adopted: the fake Codex's copy of the saved diff must hold each new file's header and contents |
| 5 | A3 must require a real turn | adopted: A3 requires a turn with the count line that read the saved diff, and checks bodies only (the fake redacts the authorization header) |
| 6 | P2's fixture location; read the real saved diff | adopted: P2's fixture was `tooltext.txt` in the run directory, outside the repository; A3 reads the runner's saved diff |

## Tests first

On `f799236e` plus the new tests, before `review_diff.py` changed:

- `python3 skills/code-review/scripts/test_review_diff_acp.py AcpRunnerTests.test_prompt_names_no_untracked_file AcpRunnerTests.test_grok_is_passed_over_when_its_prompt_holds_an_at_sign`:
  `FAILED (failures=2)`: a candidate file name appeared in Grok's prompt; attempts `[('grok', 'passed')]` instead of `prompt_names_file` then Gemini.
- `bash skills/code-review/scripts/test_review_diff.sh`: rc=1, `untracked-prompt`, `untracked-count`, `hidden-named`, `unicode-named` (and `unicode-diff`, a fault in the new check itself: git quotes a non-ASCII path as `"a/src/\303\251.py"`; the check now matches that form and the file's contents).

After the change: the two tests and
`OrcaHostTests.test_grok_worker_is_passed_over_when_its_prompt_holds_an_at_sign`
pass; `test_review_diff_acp.py` 95 tests OK; `test_review_diff.sh` `test_review_diff: ok`.
Mutation: with the refusal's condition replaced by `False`, both A5 tests
(local and Orca) fail; the file was restored from a copy and its SHA-256
checked.

## Fixed-runner runs

A3 completed a review of the saved diff through the isolated endpoint.
The turn included the diff and count, with no automatic attachment or
synthetic secret in the request bodies. A5 ended before launch with
`prompt_names_file` and sent no request.

## Review

`review.json`: `review_diff.py --mode review` on `a9421acf` against
`802af4d9`, Codex, 7 findings (2 P2, 5 P3), 288 s.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | the Orca worker adds the repository's real path and the answer file after the check | adopted: `Worker.run` checks its final spec; `test_grok_worker_spec_is_checked_after_the_runner_completes_it` gives the repository a real path under an `@` directory and shows no worker start |
| 1 | the check comes after the copy, so a failing or slow copy hides or delays it | adopted: the prompt is checked before the copy and again after; A5 includes a candidate holding `.ccl-code-review-change.diff`, which fails the copy, and still reports `prompt_names_file` |
| 2 | the message does not say how to let Grok run | adopted: the attempt line now says to drop the `@` from `--intent`, `--focus` or the path; A5 asserts it |
| 3 | the shell checks depend on `diff.noprefix` and `core.quotePath` | adopted: the header checks accept either prefix form and either path form, and each also checks the file's contents |
| 4 | the ACP reviewer's own diff is not checked | adopted: the fake agent logs what it read; A1 asserts each new file's header and both contents lines in it |
| 5 | the refusal is tested from `--focus` alone, and the Orca leg never shows Grok running | adopted: A5 covers `--intent` too, and the Orca test runs a Grok worker without `@` to `passed` |
| 6 | the spec claimed candidate text reaches Grok only through tool reads; P3 covered only the copy | adopted: the trust-root answer now names the caller's quotes as a route (with no `@`, they cannot make grok attach a file); P5 adds a git checkout; the spec states P5's limits (a home that trusts the project, Orca's own Grok command) |

After these changes: `test_review_diff_acp.py` 96 tests OK, `test_review_diff.sh`
`test_review_diff: ok`, and the fixed-runner runs below repeated on the
changed runner with the same results: A3 rc=0 `passed` with the saved diff
read and no `<file_contents>`, key, canary or outside word in any of its
four `POST /v1/responses` (the fourth, 3,940 B, the dashboard line); A5
rc=2, `prompt_names_file`, no request, and the attempt line `grok was passed
over (drop the @ from --intent, --focus or the path to let it review)`.

## Challenge

`challenge.json`: `review_diff.py --mode challenge` on `2e265e1a` against
`802af4d9`, Codex, 4 findings (2 P2, 2 P3), 323 s.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | the pre-copy check sees the real checkout path, which the local prompt never names | adopted: the pre-copy check reads `--intent` and `--focus` only; the prompt check after the copy stays. A5 now shows a local checkout under `repo@2` reviewed by Grok (`passed`), an Orca one refused, and a copy under an `@` cache directory refused |
| 1 | a trusted worktree loads the candidate's `AGENTS.md`; mention expansion there unknown | probed: P6 (trusted checkout) loads four rule files and attaches nothing they name; P7 (trusted home) loads none into the copy. No code change; the spec states the remaining gap (Orca's own Grok command, not probed) |
| 2 | Git's mnemonic prefix setting gives other prefixes | adopted: the header checks accept any one-segment prefix |
| 3 | one file's contents could vanish unnoticed | adopted: each new file gets distinct contents, checked under its own header in what the fake agent read |

Mutation walk after these changes, each on a copy of the file restored and
checked by SHA-256 after: the pre-copy check replaced by `False` fails A5
(the candidate holding `.ccl-code-review-change.diff` is
`reviewer_launch_failed`); the post-copy check replaced fails A5 (the `@`
cache directory case `passed`); the Orca spec check replaced fails
`test_grok_worker_spec_is_checked_after_the_runner_completes_it`.

After the challenge changes: `test_review_diff_acp.py` `Ran 96 tests`, OK;
`test_review_diff.sh` `test_review_diff: ok`.

## Delta review

`delta.json`: `review_diff.py --mode review` on `873b65e9` against
`2e265e1a`, Codex, 6 findings (1 P2, 5 P3), 158 s. This was the last
external review; each finding was settled by a test or the source.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | an `@` cache directory now gets a copy built before the refusal | adopted: the pre-copy check reads the saved diff's path too; A5 runs `XDG_CACHE_HOME` under `c@che` with a candidate holding `.ccl-code-review-change.diff` and gets `prompt_names_file`. The post-copy check was removed: `scratch_dir` puts the copy (`acp-copy-<pid>.<12 hex>.<mkdtemp suffix>`) in the same cache directory as the saved diff, so it could never see an `@` the pre-copy check missed, and its mutation could not fail any test |
| 1 | splitting on the bare `diff --git ` breaks on a directory of that name | adopted: A1 splits on `^diff --git ` at line starts |
| 2 | a stale `result.json` could stand in for a run that wrote none | adopted: `Fixture.run` deletes the result file before each run |
| 3 | the early check on `--intent` is not shown with a failing copy | adopted: the copy-collision case runs with `--focus`, with `--intent`, and with the `@` cache directory |
| 4 | a one-segment prefix pattern accepts `src/src/new_module.py` | adopted: the prefix is one character and a slash, including `a/`, `b/` and Git's mnemonic prefixes `i/`, `w/`, `c/`, `o/`, `1/`, `2/` are |
| 5 | P6 used five names and the daily command; the Orca launch is unprobed | adopted: P6 says so, the conclusion is limited to the daily ACP command, and the Orca launch is a follow-up |

Mutation walk on the final code, each on a copy restored and checked by
SHA-256 after: the pre-copy check replaced by `False`, its `--intent` term
dropped, or its saved-diff-path term dropped each fail
`test_grok_is_passed_over_when_its_prompt_holds_an_at_sign`; the Orca spec
check replaced by `False` fails both Orca tests.

After the delta changes: `test_review_diff_acp.py` `Ran 96 tests`, OK;
`test_review_diff.sh` rc=0 with no `FAIL` line. The fixed-runner runs
repeated: A3 rc=0 `passed`, the saved diff read, three `POST
/v1/responses` (3,654 / 51,426 / 52,760 B) with no `<file_contents>`, key,
canary or outside word; A5 rc=2, `prompt_names_file`, no request.

## Publication scope

The review records above identify the development candidates on which the
original passes ran. The public branch carries the final runner changes
together. Its regression fixtures use synthetic package and contact names
to check the same prompt, diff and fallback assertions.

The publication review reported two P3 findings. Both were addressed:

- The ordinary and sibling file checks now compare the saved header with
  Git's header for the known fixture path using the same display settings.
- A Grok-only review skipped for its prompt previously ended with advice
  to install a client. The focused regression failed on that summary.
  The runner now explains how to edit the input or select another client,
  preserving the recorded reason and attempt status.

The incremental review found that an inherited Git configuration override
could change the expected header while the runner ignored that override.
The test now computes the expected header with the standard Git config
locations and exercises this difference with a synthetic override.
