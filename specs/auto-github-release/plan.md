# Create the GitHub Release from the npm publish workflow

## Classification

`runtime/code` in this repository's own release automation (per `product-rd-workflow` §shared-gate artifact classification). Owner: `defect-diagnosis`. Nothing a later change needs to merge or be called complete depends on it, so it is not a shared gate. Risk tags (`feature-risk-router`): `release-ops`, `external-integration` (GitHub Releases API), and `security-review` change-triggered (a job token gains `contents: write`). `shared-gate`, `permission-access` and `data-migration` do not apply. Security gate status: `security-first-pass-only` (see Security).

## Charter

| Field | Answer |
| --- | --- |
| Purpose | Prevent a published npm release from having no GitHub Release: the release becomes a workflow step that runs after every successful publish, not a manual step someone has to remember. |
| Scope | In: `.github/workflows/npm-publish.yml`, a new root script `scripts/create-github-release.sh` and its test, the `repo_gates` registration in `Makefile`, `docs/npm-release.md`. Out: any skill text (no skill names a manual release step), the npm Trusted Publisher contract, branch or environment protection, the package version. No `covered-through` watermark: single-round change. |
| Depth | Generator/tooling change: the release workflow and a deterministic helper script. No skill rule is extracted. |
| Result classification | Failure/correction. Observation: after the 0.20.0 tag, the package was on npm but the repository had no GitHub Release until one was created by hand. |
| Matching analysis | Cause: the workflow stops at `npm publish` with `contents: read`, so creating the release is a manual step and no check, doc or gate covers it (see Defect). Contributing: the release notes file already exists under `specs/` for each release, but nothing ties it to the tag. Control: the workflow creates the release from that file, fails before npm publish when the file is missing, and skips when the release already exists. |
| Failure mode or success boundary | Weak fixes: a release job holding `id-token` or a persisted write token; a notes lookup that picks the first of several files or a file for another version; a failure on rerun when the release already exists; a missing notes file found only after npm is published. |
| Lifecycle impact | Launch (every release), iteration (release history on GitHub). Product intent, design/UX, testing strategy, onboarding: not affected. |
| Evidence plan | Produced artifacts first: the `npm-publish.yml` source at `f852d893` (no release step); the existing release notes files under `specs/` (one per version); the GitHub release list (0.19.0 to 0.20.0 present, titles `@ccoalm/ccl-skills <version>`); `gh release view`/`create --help` on the local gh 2.103.1 (the `release not found` message, `--verify-tag`). `git grep` over skills and docs for any manual release step (none). |
| Completion standard | Focused test RED then GREEN; `make test` and the `repository-gates` run steps green locally; an external review plus a challenge on the fixed candidate, with conclusive results; deploy-time: the next tag run shows `github-release` green and the release exists. |

## Defect

- Symptom: tag `ccl-skills-v0.20.0` was pushed and npm published 0.20.0, but the repository had no GitHub Release for it until one was created by hand.
- Cause, verified from the workflow source at `f852d893`: `.github/workflows/npm-publish.yml` has one job that ends at `npm publish` and runs with `contents: read`. No step creates a release, and `docs/npm-release.md` does not mention releases, so the release depended on a manual `gh release create` that nothing reminded anyone to run.
- Why no control caught it: no workflow step, check or checklist item covers the GitHub Release.

## Change

- `scripts/create-github-release.sh <notes|publish> <tag>`, run from a checkout of the commit the tag was published from:
  - Both modes accept only `ccl-skills-v<MAJOR.MINOR.PATCH>`. They list the HEAD commit's tree (not the working tree, so a sparse or edited checkout changes nothing) under `specs/` for `<round>/release-notes-<version>.md` and need exactly one match. Several matches fail and are listed, empty files included. The match must be a regular file in the tree (not a symlink), non-empty, valid UTF-8 and at most 125,000 characters (GitHub's release body limit). The release body is the committed blob. The script runs with `LC_ALL=C`, so a path that is not valid UTF-8 still counts as a match, and with `GIT_NO_REPLACE_OBJECTS=1`, so local replacement refs cannot change the notes.
  - `notes` prints the path and calls nothing else.
  - `publish` needs `GH_REPO`. It checks that the remote tag resolves to HEAD (`gh api repos/<repo>/commits/refs/tags/<tag>`, which a same-named branch cannot shadow and which dereferences annotated tags), so the release and its notes match the commit npm published even if the tag was moved. It then looks up the published release by REST (`gh api repos/<repo>/releases/tags/<tag>`). If the release exists, it skips with exit 0. On `(HTTP 404)` it fails if a draft exists for the tag (all pages of the release list), picks `--latest` only when no higher version is Latest (`--latest=false` otherwise, so a late retry of an older release does not take Latest), then runs `gh release create <tag> --verify-tag <latest flag> --title "@ccoalm/ccl-skills <version>" --notes-file <path>`. Any other lookup error fails, so an auth or network fault never reaches create. If create fails, a second lookup that finds the release (created concurrently) counts as success. After create, the tag is checked against HEAD again, because `--verify-tag` checks only that the tag exists.
- `npm-publish.yml`:
  - `publish` job: a new step after the tag/version check runs `notes` from the repository root (`working-directory: .`). A tag without its release notes fails before npm publish, so a release can no longer end up half done (npm published, no notes to build a release from). This job's permissions are unchanged.
  - New `github-release` job: `needs: publish` and no `if`, so it runs only when publish succeeded. It has job-level `permissions: contents: write` only (no `id-token`), no `npm` environment, and a checkout of the triggering commit with `persist-credentials: false`, and a job-level concurrency group shared by all tags (`queue: max`) so two release jobs never read Latest at the same time and a waiting job is never cancelled. It runs `publish` with `GH_TOKEN`, `GH_REPO` and the tag passed through `env`; the tag is never interpolated into the shell.
- `docs/npm-release.md`: the release contract states that the release notes file is required and that the workflow creates the GitHub Release. Post-release verification checks the release. Recovery: re-run the failed `github-release` job, which skips an existing release. If the script at the tagged commit cannot succeed, run the current script from a checkout of the commit the publish run built (`gh run view <id> --json headSha`); the script stops if the tag moved.
- `Makefile` (`repo_gates` suite list) and `scripts/select-affected-tests.py` (the script, its test and `npm-publish.yml` select the new test): register the test.

Not changed: the `publish` job's permissions and steps other than the preflight; the npm Trusted Publisher contract (workflow file name and environment are unchanged). The release skills do not mention a manual release step (`git grep -n "gh release"` finds nothing), so no skill text changes. No package version change: nothing that ships in the npm tarball changes.

## Plan review disposition

The plan review (Codex, on the plan before the script existed) came back `inconclusive: candidate_changed` because the working tree moved during the run. Its findings were still checked one by one against source:

| Finding | Decision | Evidence |
| --- | --- | --- |
| Preflight would run from `packages/ccl-skills-npm` | fixed: `working-directory: .`, pinned by a workflow test | the publish job's `defaults.run.working-directory` |
| An empty duplicate could slip past a non-empty-only count | already counted every match; T4b added | the script counts glob matches before any content check |
| Notes could be a symlink or uncommitted | fixed: the notes are read from the HEAD tree as a regular blob (T12 to T14) | `git ls-tree`, `git cat-file` |
| An oversized body fails only after npm publish | fixed: 125,000-byte limit checked in the preflight (T11) | GitHub's release body limit |
| `gh release view` reports `release not found` when the published lookup fails and the draft lookup finds nothing | confirmed in gh v2.103.1 `FetchRelease` ("Both lookups failed; prefer reporting the release as not found"); fixed: REST lookup of the published release, and only `(HTTP 404)` leads to create (T5) | gh `pkg/cmd/release/shared/fetch.go` at v2.103.1 (external) |
| A moved tag would pair the notes with another commit | fixed: the tag must resolve to HEAD (T15) | `--verify-tag` checks existence only |
| An existing draft would be skipped as done | resolved by the REST lookup: it does not return drafts, so the job creates the published release | |
| No recovery when the tagged script itself is broken | fixed: the docs give the manual path from a checkout of the tag | |
| Release created between lookup and create | not changed: the workflow concurrency group serializes runs for a tag, so only a manual create in the same second can race; that create fails loudly and a re-run then skips | |
| The workflow test checks shape only | fixed: tests pin no `if` or `continue-on-error`, the exact `env` bindings and the preflight working directory | |

## Test-case register

Layer: unit, `scripts/test_create_github_release.py`, with a fake `gh` on `PATH` that records its argv. Command: `python3 scripts/test_create_github_release.py`. Expected before the change: fail (script and job absent); two cases (invalid input rejected, publish job permissions unchanged) hold before the change too.

| ID | Scenario | Assertion |
| --- | --- | --- |
| T1 | release absent | calls in order: tag commit lookup, release lookup, one `gh release create` with tag, `--verify-tag`, title `@ccoalm/ccl-skills <v>`, `--notes-file` the notes path |
| T2 | release exists | exit 0, skip message, no create call |
| T3 | no notes file | non-zero, message names the version, gh never called |
| T4 | two notes files | non-zero, both paths named, gh never called |
| T5 | other lookup error (auth) | non-zero, error surfaced, no create call |
| T6 | create fails | non-zero |
| T7 | malformed tag / prerelease tag / wrong arg count | non-zero, gh never called |
| T8 | `notes` mode | prints the path, gh never called |
| T9 | notes for another version only | non-zero (no cross-version match) |
| T10 | empty notes file | non-zero |
| T4b | populated and empty file for one version | non-zero, `several release notes` |
| T11 | notes over 125,000 characters; 125,000 three-byte characters pass | non-zero / zero |
| T12 | notes path is a symlink | non-zero, gh never called |
| T13 | notes not committed | non-zero (`no release notes`), gh never called |
| T14 | working copy edited and marked assume-unchanged; file missing from a sparse checkout; a second match missing from the checkout | body is the committed bytes; still found; still ambiguous |
| T15 | tag resolves to another commit, or does not resolve | non-zero, no release lookup and no create |
| T16 | `publish` without `GH_REPO` | non-zero, gh never called |
| T17 | create fails, then the release exists | zero, `created concurrently`, tag rechecked |
| T18 | tag moves while the release is created | non-zero after create |
| T19 | notes not valid UTF-8 | non-zero, gh never called |
| T20 | a draft exists for the tag | non-zero, no create; the draft lookup paginates |
| T21 | Latest is a higher, lower, or non-ccl version | `--latest=false` for a higher one, `--latest` otherwise |
| T22 | a second match under a directory whose name is not valid UTF-8, in a UTF-8 locale | non-zero, `several release notes` |
| T23 | a replacement ref for the notes blob | body is the real committed bytes |
| W1 | workflow shape | `github-release` needs `publish`; its permissions are exactly `{contents: write}`; `publish` keeps `contents: read` + `id-token: write` and no job-level write; no `if` or `continue-on-error`; the notes preflight runs from the root before the publish step; checkout disables persisted credentials; token, repository and tag reach the script only through `env`; both script steps run exactly the expected command (nothing like `|| true` appended); the release job's concurrency group is shared across tags |

Not applicable: integration against the live GitHub API, because creating a release is an outward-facing write. Deferred to deploy-time: the next `ccl-skills-v*` tag run must show the `github-release` job green and the release present (`gh release view ccl-skills-v<next>`). This evidence can only come from a real release.

## Security (first pass)

- Inputs: `github.ref_name` comes from a `ccl-skills-v*` tag push, which is restricted to release maintainers. The script only accepts the strict tag regex, and the value is passed through `env`.
- Forgery blast radius: someone who can push such a tag could already publish to npm, which is gated by the `npm` environment reviewers. The new job can only create a release for a tag that already exists (`--verify-tag`) and still points at the published commit, and it runs only after `publish` succeeds.
- Token scope: `contents: write` is granted to the new job only. The job does not persist that token in the checkout, and it holds no OIDC token.

## Verification

Local: the focused test RED then GREEN; `make test` (the repo gates, fast regressions and code-review lanes); `python3 scripts/check-skill-count.py .`; `check_review_evidence_present.py` against a fresh `origin/main`; `shared_git_surface_gate.py` for commits and the PR text. Review: an external `code-review`, then a challenge on the fixed candidate, with conclusive results in `evidence/`.

## Review disposition (round 1)

The first implementation review (Codex, on `c7cc6bf`) also ended `inconclusive: candidate_changed`: the plan and docs were edited while it ran. Its findings were checked against source:

| Finding | Decision |
| --- | --- |
| The tag can move between the check and the create | fixed: the tag is checked again after create (T18) |
| Manual recovery from a checkout of the tag would follow a moved tag | fixed: the docs check out the publish run's `headSha` |
| An existing draft is not found by the published-only lookup | first left as is; changed in round 2: a draft for the tag stops the job |
| A sparse checkout or an assume-unchanged edit changes which notes are found or what they say | fixed: notes are listed and read from the HEAD tree (T14) |
| A same-named branch could shadow the tag in the commit lookup | fixed: `commits/refs/tags/<tag>` (verified live on `ccl-skills-v0.20.0`) |
| A concurrent create makes the loser fail | fixed: a failed create followed by a successful lookup is success (T17) |
| Notes in another encoding are published as replacement characters | fixed: UTF-8 checked in the preflight (T19) |
| The limit is counted in bytes, GitHub counts characters | first kept as bytes; changed in round 2 to count characters |
| A step-level `if` or `continue-on-error` would pass the tests | fixed: the workflow tests reject both on the job, the preflight and the release step |
| The plan described `gh release view` | fixed above |

## Review disposition (round 2)

The implementation review (Codex, conclusive, 8 findings) ran on `ebbe04f`:

| Finding | Decision |
| --- | --- |
| P2: the tag can move between the last check and the create, leaving a release for the wrong commit live | kept as a loud failure, not prevented: tag pushes are limited to release maintainers, the window is the length of one API call, and the post-create check fails the job saying the release must be checked by hand (T18). Making creation atomic (draft, verify, publish) would need draft handling that the review also flags as fragile. |
| P2: a path that is not valid UTF-8 escapes the match in a UTF-8 locale | fixed: `LC_ALL=C` (T22) |
| P2: an existing draft gets an unknown outcome | fixed: a draft for the tag stops the job with a message (T20) |
| P2: a late retry of an older release takes Latest | fixed: `--latest=false` when a higher version is Latest (T21) |
| P3: local replacement refs can change the notes | fixed: `GIT_NO_REPLACE_OBJECTS=1` (T23) |
| P3: the limit is counted in bytes | fixed: characters, counted through UTF-32 (T11) |
| P3: the fake `gh` used GNU-only `head -n -1` | fixed: a marker file records the create |
| P3: `continue-on-error` on the npm publish step passes the tests | fixed: every step from the preflight on is checked for `if` and `continue-on-error` |

Mutation walk on this candidate: dropping `LC_ALL=C` or `GIT_NO_REPLACE_OBJECTS`, ignoring drafts, always passing `--latest`, counting bytes, swallowing a create failure, and adding `continue-on-error` to the npm publish step each turn the suite red.

## Challenge disposition

The challenge (Codex, conclusive, 5 findings) ran on `29293da`:

| Finding | Decision |
| --- | --- |
| P2: npm stores the version but the CLI loses the response, so `publish` fails and the release job never runs | docs: after any failed publish, check `npm view`; if the version is live, create the release with the recovery command. Making the release job run after a failed publish would need npm state inside the release job, which it deliberately does not have. |
| P2: the tag can move between the last check and the create (raised again) | declined, with a stronger reason than round 2: a GitHub Release is bound to its tag by name and its source archives are served from the tag at download time, so no ordering inside the job prevents a later tag move from changing what the release points at. The control is tag protection: the setup section now requires restricting tag update and deletion as well as creation; the job's post-create check makes a move during the job fail loudly. |
| P2: release jobs of two tags can both read the old Latest and the older one ends Latest | fixed: job-level `concurrency: github-release` across tags, with `queue: max` (added after the delta review) |
| P3: the draft lookup reads only the first page | fixed: `gh api --paginate` (checked live, read-only) |
| P3: `|| true` appended to a release command passes the tests | fixed: both script steps must run exactly the expected command |

## Delta review disposition

The delta review (Codex, conclusive, 4 findings) ran on the fixes since the challenge (`29293da` to `9f2d687`). It was the last external pass; each finding was then settled with source or test evidence:

| Finding | Decision | Evidence |
| --- | --- | --- |
| P2: with three release jobs waiting, GitHub cancels the middle pending one | fixed: `queue: max`, pinned by the workflow test | GitHub docs `data/reusables/actions/actions-group-concurrency.md` (external): `queue: max` keeps up to 100 pending jobs and may be combined with `cancel-in-progress: false`; it sits behind the `actions-nga` flag, whose `data/features/actions-nga.yml` lists `fpt` (github.com) and `ghec` |
| P2: manual recovery could release a version npm got from another commit | docs: confirm the npm provenance names the publish run's commit first | `npm view @ccoalm/ccl-skills@0.20.0 gitHead` is empty; the provenance attestation is the registry's record of the commit |
| P3: the fake ignored the draft jq expression | fixed: the fake runs the script's real expression with jq over JSON pages; a draft on page two behind unrelated releases stops the job, and a published release of the same tag does not | mutants (broken projection, dropped `--paginate`, dropped `.draft` filter) each turn the suite red |
| P3: the plan claimed setup already prevents tag moves | fixed: setup now requires restricting tag update and deletion, and the plan says so | `docs/npm-release.md` One-time setup |

