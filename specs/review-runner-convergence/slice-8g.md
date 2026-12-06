# Slice 8g: no candidate text in the daily prompt

On the slice 8f baseline (`802af4d9`), the daily runner copied untracked
file names into its prompt. Grok 1.0.104 interpreted candidate-controlled
text as a file reference and attached local data to a review request.
An isolated endpoint observed this with synthetic data. The review diff
already carries the names and contents needed for the review.

## Baseline observations

P1 confirmed the attachment in the review turn. P2 distinguished a tool
result from the initial prompt. P3–P7 checked project instructions and
tool reads across copied and trusted workspaces. See the
[validation record](evidence/slice-8g/validation.md) for the results and their limits.

## Cause

`build_prompt` puts `candidate.untracked`, the file names `git ls-files
--others` returns, into the prompt text. A file name is the candidate's own
content: anyone who can add a file to the working tree chooses it. Every other
value in the prompt comes from the runner or its caller: the scratch copy and
saved-diff paths (under the caller's cache directory), the base commit id,
`--intent` and `--focus`. Grok treats `@<path>` in the prompt as an
instruction to read and attach that file (slice 8f, rows 15–18) under any
sandbox, deny rule or permission mode.

## Fix

1. The prompt gives the number of new untracked files and says the saved
   diff names and shows them. No file name from the candidate reaches the
   prompt, for any client.
2. Before a Grok attempt starts, and before any copy is built, the runner
   checks `--intent`, `--focus` and the saved diff's path. A local Grok
   prompt holds nothing else that a caller or candidate can shape: the
   runner's text, the base commit, the two numbers, and the copy's paths,
   which sit in the same cache directory as the saved diff under a name of
   digits, hex and `mkdtemp` letters. On the Orca host Grok runs in the
   checkout, and the worker checks the spec it sends, which names the
   checkout's real path and the answer file. If any of these holds an `@`,
   the attempt is passed over as `prompt_names_file` and the next client
   runs, as for a same-family model found at run time. A local review of a
   checkout under an `@` directory still runs Grok, since its prompt names
   only the copy. Callers do carry candidate text into `--intent` and
   `--focus`: a finding quoted into the focus, a path named in the intent.

Step 2 refuses any `@`, not a guessed mention form, so it needs no knowledge
of grok's syntax. It does assume grok reads files only through `@` in the
prompt text; slice 8f saw `file://` URLs and Markdown links attach nothing.

Rejected:

- **Escape or quote the names.** Grok's mention syntax is not documented;
  slice 8f rejected a filter on it for packets for the same reason. One
  missed form sends a file, the key included.
- **Keep the names and refuse Grok when one holds `@`.** It would pass every
  other client the candidate's names still, and pass over Grok for ordinary
  trees, such as a new `@scope/` package directory.
- **Narrow grok's environment.** grok needs its own key in its environment,
  and restricting the environment would still leave other local files accessible.
- **Fix it in the Grok client only.** The prompt is shared, and the other
  clients were never probed for a mention reader; a prompt without
  candidate text is safe for all of them without probing each.

What a reviewer loses: the list of new file names before it opens the diff.
The diff already starts each new file with `diff --git a/<name> b/<name>`
and `new file mode`, and the prompt still says how many untracked files there
are.

## Boundary record

| Field | Value |
| --- | --- |
| Active baseline | `plan.md` (slices table), `slice-8f.md` (rows 15–18, "Follow-up outside this slice"); this file |
| Scope | `build_prompt` and `attempt_once` in `skills/code-review/scripts/review_diff.py`, `MENTION_READERS` in `review_diff_clients.py`, `Worker.run` in `review_diff_orca.py`; tests in `test_review_diff_acp.py`; the untracked-file checks in `test_review_diff.sh`; `skills/code-review/references/diff-first-runner.md` (the untracked-files sentence, the Grok read boundary, the new attempt status); this file, `evidence/slice-8g/`, the `plan.md` row |
| Out of scope | Grok's launch command and environment; the packet path (Grok's packet turn stays refused, slice 8f); `claude_consult.py`, which names untracked files in a Claude-only consult prompt and was not probed for a mention reader; the `Grok` class comment slice 8f left for the next change to that class. Model-initiated reads (P4): grok's `read_file` reads outside the copy without asking, so a model persuaded by candidate text can read a text file anywhere the user can and send it in a later request, as any reviewer with a read tool can. That is a separate boundary, recorded below as a follow-up |
| Implementation owner | `python-service-dev` (loaded); tests `testing-strategy` (loaded) |
| Delegation | `local`: two functions and their tests |
| Visible UI | none; a reviewer's prompt changes by one line; a Grok attempt with an `@` in its prompt now reports `prompt_names_file` on stderr and in the result's attempts |
| Risk tags (`feature-risk-router`, loaded) | `security-review` (change arm): a candidate-controlled value reached a sink that reads local files and sends them to a provider; this is the vulnerability fix, read-only first pass only. `shared-gate`: the daily runner decides review evidence other work relies on |
| Test-case first | A1 and A5 below are RED on the baseline before `review_diff.py` changes |
| Artifact class | `code` with its spec |

## Security questions

1. Caller-controlled inputs: the candidate's file names and contents (the
   candidate is under review, so not trusted); `--intent`, `--focus`,
   `--cwd`, `XDG_CACHE_HOME` and the environment, which the developer or
   their agent supplies and may fill with text quoted from the candidate.
2. Blast radius before the fix: any file the grok process can read, its own
   environment included (the API key, and every variable the user exported),
   sent to the model provider by one daily Grok review of a candidate with
   such a name.
3. Trust root: the runner itself. After the fix the runner puts no
   candidate text into any prompt; the candidate reaches the model through
   files the model reads with a tool, which grok does not scan for mentions
   (P2), and through whatever the caller quotes into `--intent` or `--focus`.
   Grok receives no prompt holding an `@`, so neither route makes grok
   attach a file.
4. Negative cases: A1 checks that candidate names stay out of the prompt
   and each new file reaches the saved diff. A5 checks that punctuation in
   caller-supplied text can skip Grok before launch.

## Acceptance and test register

| # | Point | Test or evidence | Baseline |
| --- | --- | --- | --- |
| A1 | the daily prompt names no untracked file, for Grok and for Gemini (the shared ACP path), and gives their count; the diff the fake agent reads in its copy holds each new file's header and contents | `test_review_diff_acp.py`, `test_prompt_names_no_untracked_file` | RED on `802af4d9` |
| A2 | the reviewer still gets the new files: the saved diff the fake Codex reads holds each one's `diff --git` header and contents, for an ordinary, a sibling (subdirectory `--cwd`) and a non-ASCII name; the prompt names none of them | `test_review_diff.sh` sections 10, 10b, 10e, their prompt checks moved to the saved diff | the name checks pass today; the absence checks are RED |
| A3 | P1 repeated on the fixed runner, the fake model reading the runner's saved diff (whose headers hold both `@` paths): a turn request carries the count line and the `function_call_output` with those headers, and no request holds `<file_contents>`, the key, the canary or the outside word | fake-endpoint run, `evidence/slice-8g/validation.md` | P1 fails on the baseline |
| A4 | the repository gates hold | `make test`, the CI `repository-gates` run steps, `check_review_evidence_present.py` after fetching `origin/main` | pass |
| A5 | an `@` in `--focus`, in `--intent` or in the cache directory makes a local Grok attempt `prompt_names_file`, also when the copy could not be built: Grok gets no prompt and the next client reviews. An Orca Grok worker is refused the same way, and also when its checkout or the checkout's real path lies under an `@` directory. A local checkout under an `@` directory is still reviewed. With no `@`, Grok reviews on both hosts | `test_review_diff_acp.py`: `test_grok_is_passed_over_when_its_prompt_holds_an_at_sign`, `test_grok_worker_is_passed_over_when_its_prompt_holds_an_at_sign`, `test_grok_worker_spec_is_checked_after_the_runner_completes_it` | RED on `802af4d9` |

Test layers:

| Layer | Decision | Command | Reason |
| --- | --- | --- | --- |
| unit / runner with a fake agent | run | `python3 skills/code-review/scripts/test_review_diff_acp.py`, `bash skills/code-review/scripts/test_review_diff.sh` | A1, A2, A5 |
| integration/contract | run | `make test`, `repository-gates` steps, `check_review_evidence_present.py` | repository and evidence gates |
| E2E/host smoke | run | A3 with the real grok against the fake endpoint | the real mention reader, offline |
| live | skip | — | a live turn would send the probe's environment to a provider; A3 sees every request byte offline |

## Follow-up outside this slice

The Orca host starts Grok its own way in the user's checkout. In a trusted
checkout that launch may load the candidate's rule files; P6 showed the
daily ACP command attaches nothing they name, but the Orca launch was not
probed.

P4: in the daily path grok's `read_file` read a file outside its copy with no
permission request, so the reference's claim that refusing permission stops
"a read outside the copy" does not hold for Grok; this slice corrects that
sentence. Closing the boundary (a deny rule that governs tool reads, or a
private sandbox) needs its own probes; slice 8f row 17 left open whether
grok's deny rules govern tool calls.

## Changes from the plan review

`evidence/slice-8g/plan-review.json` (Codex, 7 findings) on `f799236e`;
dispositions in the validation file. The sections above include:

- fix step 2, Grok passed over when its prompt holds `@`, since callers do
  quote candidate text into `--intent` and `--focus` (A5);
- P3: a candidate's rule files are not loaded from the copy;
- P4 and the follow-up: grok reads outside its copy without asking;
- A2 moves the shell suite's untracked-name checks from the prompt to the
  saved diff the fake reads;
- A3 requires a real turn that read the saved diff.

## Changes from the review

`evidence/slice-8g/review.json` (Codex, 7 findings) on `a9421acf`;
dispositions in the validation file. The sections above include:

- the Orca worker checks its final spec (fix step 2);
- the check runs before the copy is built, so a copy that fails or is slow
  cannot hide or delay it;
- the attempt's message says how to let Grok review;
- P5, and the trust-root answer no longer claims candidate text reaches the
  model only through tool reads.

## Changes from the challenge

`evidence/slice-8g/challenge.json` (Codex, 4 findings) on `2e265e1a`;
dispositions in the validation file:

- the check before the copy no longer reads the checkout's path, so a local
  checkout under an `@` directory is reviewed by Grok (its prompt names only
  the copy);
- P6 and P7: trusted folders load a candidate's rule files only in a trusted
  checkout, and grok attaches nothing they name;
- the shell suite's header checks accept git's other diff prefixes; A1
  checks each new file's contents under its own header.

## Changes from the delta review

`evidence/slice-8g/delta.json` (Codex, 6 findings, 1 P2) on `873b65e9`, the
last external review; each was settled by a test or the source, recorded in
the validation file:

- the pre-copy check reads the saved diff's path too, so an `@` cache
  directory is refused before the copy; the post-copy check is gone, since
  nothing it could see is outside the pre-copy check;
- the Orca launch's handling of trusted rule files is a follow-up, and the
  spec's conclusion is limited to the daily ACP command.

## Verification

Local: the layers above. CI: the same lanes on the PR. No deploy.

Reviews: plan review on this file, then after the fix a review, a challenge
on the fixed candidate and one delta review, each by `review_diff.py` (the
implementer is Claude, so Codex reviews); dispositions in the validation file.
