# Publish ccl-skills across channels

`@ccoalm/ccl-skills` is the only npm package for this repository. Push one protected `ccl-skills-vX.Y.Z` tag for an authorized release. The workflow verifies the tagged source, publishes one npm tarball, creates the GitHub Release with two plugin archives, an Antigravity catalogue and a digest manifest, then advances `stable` once activated. Each service commits independently. A successful npm upload alone leaves the release incomplete.

| Entry point | What follows the latest stable version |
| --- | --- |
| npm | `@ccoalm/ccl-skills@latest` for the CLI, local marketplaces, OpenCode, Antigravity and opt-in dsh Skills |
| [GitHub Latest](https://github.com/ccoalm/ccl-skills/releases/latest) | Release notes and, from the first release using this workflow, `antigravity.zip`, `opencode.zip`, `marketplace.json` and `distribution.json` under `releases/latest/download/` |
| Claude Code and Codex Git marketplaces | After activation both plugin sources use `stable`. Pinned installs keep their chosen ref. |
| OpenCode native Git package | The same `stable` commit as the Git marketplaces. The private root manifest exports the TypeScript entry and carries no release version. |
| Antigravity Marketplace | Each tag publishes a [CCL catalogue](#antigravity-marketplace) and an archive. Google reviews and hosts partner listings separately. |
| Orca plugin directory | The [Orca plugin](#orca-plugin) under the tag `vX.Y.Z`. Orca lists the newest one by itself. |
| dsh Discover | The [custom index](../packages/ccl-skills-npm/README.md#dsh-plugin-index) ships in the npm package. It lists one exact version with the release commit timestamp. |

For a repeatable installation select an exact npm version or the release tag. Never move a published tag. No moving Git tag named `latest` is required.

## One-time setup

Before the first release, complete these external controls:

1. Confirm that the repository and packed artifact both carry the Apache License 2.0 and that `package.json` declares the SPDX identifier `Apache-2.0`. Review third-party attribution before every release and add a `NOTICE` file when attribution material requires it.
2. Ensure the `ccoalm` npm account or organization owns `@ccoalm/ccl-skills`, requires two-factor authentication for maintainers, and has at least two maintainers for recovery.
3. Configure the package's npm Trusted Publisher with these exact values:
   - provider: GitHub Actions
   - organization or user: `ccoalm`
   - repository: `ccl-skills`
   - workflow filename: `npm-publish.yml`
   - environment: `npm`
   - allowed action: `npm publish`
4. Protect the GitHub `npm` environment with required reviewers, and restrict creation, update and deletion of `ccl-skills-v*` tags to release maintainers. A GitHub Release follows its tag by name, so a moved tag changes the source a release points at.

Trusted Publisher settings live on the npm package settings page. If npm does not expose that page before the package exists, the initial namespace bootstrap is a separate, explicitly authorized release operation: publish once with a human-controlled, two-factor-authenticated or short-lived granular credential, configure Trusted Publishing immediately, then revoke the bootstrap credential. Never add that credential to the workflow.

## Release contract

- The version in `packages/ccl-skills-npm/package.json` and `package-lock.json` is the source of truth. Releases currently accept only stable `MAJOR.MINOR.PATCH` versions; prerelease identifiers fail before build and publish.
- Once the user or a user-approved release plan establishes npm release intent, preparing the patch version and synchronizing both files are part of implementation and need no separate confirmation. Before editing versions, check any explicit version or freeze, declared and published versions, and existing release tags. Honor the explicit constraint; otherwise reuse an already-prepared, untagged and unpublished version for the same release batch, or choose the next available patch version. A change that alters a shared gate's verdict for every host — when the Stop or continuation hooks let a turn end, or the always-on `agent-context/session-start.md` contract — takes the next minor version instead; patch stays the default for everything else. Changed source bytes require fresh candidate review and a rebuilt, verified tarball; reusing a version never reuses stale evidence.
- The release tag is exactly `ccl-skills-v<version>` and points to the reviewed commit on the protected default branch. Never push a `vX.Y.Z` tag yourself: the workflow creates it for Orca.
- The tagged commit carries the release notes as exactly one `<round>/release-notes-<version>.md` under `specs/`: a committed regular file, non-empty, UTF-8, at most 125,000 characters. The release body is the committed file, not the working copy. `bash scripts/create-github-release.sh notes ccl-skills-v<version>` checks HEAD locally.
- Keep all three source plugin manifests versionless. The builder writes the version to the packaged Antigravity manifest and its release catalogue. Both archives come from the verified npm snapshot and tagged packaging inputs.
- The [publish workflow](../.github/workflows/npm-publish.yml) serializes both jobs across tags. The protected `npm` environment grants the publish job OIDC access. Only `github-release` can write repository contents. It checks the manifest hash from the first job, remote tag, npm integrity, page and every attachment before advancing `stable`.
- No release job uses a long-lived npm token or dependency cache.
- An explicit request to publish this release covers its necessary commits, pushes, PR creation/update, platform merges, tag creation, and the established npm publication workflow, including its expected environment approval when the caller has that authority. Do not ask again for each prerequisite. Verify current scope, refs, CI, reviews and artifact identity before each action; a new in-scope repair refreshes verification, not permission. A preparation-only request or explicit stop remains binding. Changing npm permissions, Trusted Publisher settings or branch/environment protection, publishing unrelated changes, and destructive registry operations need their own authority.

## Before tagging

When `stable` exists, fetch its current tip and run `git diff --name-only origin/stable HEAD -- .github/workflows/` from the repository root. If any files changed, verify the release writer can advance that range under the repository rules before tagging. Before publishing to npm, the workflow checks that the tagged workflow files match the default branch tip. A match alone cannot prove write access. Once npm confirms the identical package, retries can finish the release page despite later workflow edits on the default branch. Promotion still requires a verified tag on the default branch and a fast-forward from `stable`. Each workflow file that promotion changes must still match the default branch.

Use a clean, reviewed default-branch commit with passing CI. Confirm that the intended version and remote tag are unused. A failed query leaves availability unknown. Include upgrade steps, compatibility, configuration changes and recovery in the release notes. Run these checks in order from the repository root. Stop on any failure.

```bash
version=$(node -p "require('./packages/ccl-skills-npm/package.json').version")
tag="ccl-skills-v$version"
git rev-parse HEAD
git status --short
git ls-remote origin "refs/tags/$tag"
npm view @ccoalm/ccl-skills versions --json
CCL_SKILL_BASE_REF=origin/main python3 scripts/check-release-version.py .
bash scripts/create-github-release.sh notes "$tag"
make test
make npm-publish-dry
```

The dry run builds the tarball, both ZIPs and the Antigravity catalogue without publishing. Check the [contribution guide](CONTRIBUTING.md) for affected tests. Verify the candidate SHA again before tagging. Follow both workflow jobs after pushing the tag.

## Activate Git channels once

1. For a new channel, first publish and verify a release containing the distribution workflows and the root OpenCode entry. Leave the catalogues unchanged during this release. The initial workflow reports activation pending. With separate administration approval, initialize `stable` at that verified tag matching npm and GitHub Latest. Compare its tip to the peeled tag SHA. Protect it against deletion, force pushes and other writers. Allow the release job to fast-forward it.
2. In a clean feature checkout run `make prepare-stable-marketplaces`. Review the two local catalogue changes and submit them together. Both nested plugin URLs need `ref: stable` because a host fetches the plugin separately. Publish that commit through the normal tag flow. Verify both catalogues on the resulting stable tip before subscribing new marketplace registrations to it. Future releases need no catalogue edits.
3. Refresh existing Git installations with `make update` from an updated checkout. Check the actual installed commit, including registrations still reading the main catalogue. Leave explicit pins alone. Back up conflicting files and verify ownership before migrating. Re-register previously copied launchd runners with the updated CLI. Inspect old cron entries before enabling the new checkout-based job. Keep its checkout path available and enable only one scheduler per profile.
4. Verify the shared commit contains the private root `package.json` and its `packages/opencode-plugin/git.ts` entry. On a clean OpenCode 2.5 profile run `opencode plugin add 'git+https://github.com/ccoalm/ccl-skills.git#stable'`. Restart and check the revision in `opencode plugin list` against the release SHA. Check skills, commands and hook execution. Use the same URL with `opencode plugin update`. Keep the repository root as the package directory so the host can also access `skills/` and `hooks/`. The published npm CLI still lives in `packages/ccl-skills-npm`.

## dsh Discover

After npm publication compare the versioned and `@latest` copies of
`dist/dsh-index.json` on jsDelivr against the verified npm tarball.
Only check `@latest` for the current dist-tag. Allow for CDN caching. In a
disposable profile refresh Discover, confirm the proposed version, install
and load a skill, then remove the bundle. Keep filesystem installs separate.

## Antigravity Marketplace

The release job publishes `marketplace.json` alongside `antigravity.zip`. The catalogue identifies the exact tag URL and SHA-256 of the ZIP. GitHub Latest supplies a moving link to the catalogue. The CLI can validate this file. To install directly from a trusted Git branch before Google lists the plugin, use `agy plugin install https://github.com/ccoalm/ccl-skills/tree/main` in a separate profile and restart agy. After activation use `/tree/stable` for a released commit. Reinstalling replaces the directory.

1. Before tagging, run the plugin smoke check below. It exercises a local HTTPS redirect and confirms the agy loader rejects an incorrect digest. Inspect every warning. Long skills ship in full but agy can truncate the active body at 24,000 bytes.
2. After publication, read the release job summary. Check the version, archive digest and catalogue. In a disposable directory with the release tag variable set, run

   ```bash
   curl --fail --location --output marketplace.json "https://github.com/ccoalm/ccl-skills/releases/download/$tag/marketplace.json"
   agy plugin validate --json marketplace.json
   ```

   Check the same file via `releases/latest/download/marketplace.json` only for the latest release. Confirm the plugin name, version, skill count and hooks. A missing or conflicting asset follows the recovery procedure below.
3. For [Google partner intake](https://antigravity.google/docs/build-plugins/), resolve all errors and outstanding warnings before submitting. Use the tagged source, versioned archive, catalogue, release notes and digest. Check the update process with Google for each version. The workflow sends no form and never assumes approval.
4. The release summary and daily audit read the [Google partner catalogue](https://www.gstatic.com/antigravity/plugins-partners/marketplace.json). A missing entry may still be awaiting review. For an older version, follow up on ingestion. If the lookup fails or the publisher cannot be verified, inspect the official listing. Google can repackage the ZIP, so a matching version alone does not verify the installed bytes. Once the listing is confirmed, test `agy plugin install ccl-skills@antigravity-plugins-partners` in a fresh signed-in profile and verify `agy plugin list --json` after restart. Record that result separately.

## Orca plugin

Orca installs a plugin from the newest `vX.Y.Z` tag of a repository, and accepts at most 2,000 files. This repository has more, so the release job builds a commit that holds only the [plugin](../packages/orca-plugin/README.md), the skills and the hooks, and tags that commit. It has no parent and does not appear on any branch. Its message names the release commit.

The job creates the tag last, once npm `latest`, GitHub Latest and `stable` all show the new version. `npm test` builds the same commit before anything is published, so a missing file or an exceeded limit stops the release early. It does not check the manifest against Orca's schema: after changing `packages/orca-plugin/orca-plugin.json`, run `orca plugin inspect` on a built tree.

Orca lists a repository only if it has the `orca-plugin` topic, and it records the first commit it sees for each version. Never move or reuse a `vX.Y.Z` tag. To protect these tags, add a separate rule for `v*` that blocks updates and deletion. Do not restrict creation: the workflow must still create the tag.

After a release, `https://orca.dev/plugins/ccoalm/ccl-skills` shows the listing or the reason it is missing. If the job fails with `already points to`, the tag was pushed by hand: find out what it holds, then publish a new version.

## Test a branch before release

Use `make update BRANCH=main` from a checkout to test a trusted official branch in the normal Git installation. Compare the printed SHA with the candidate and restart the host. For a single host, use `make update-opencode-no-agent BRANCH=main` or `make update-antigravity BRANCH=main`. Claude Code and Codex use the existing marketplace registration and install the selected snapshot through their native plugin commands. The temporary selection does not move the remote branches. Explicit `BRANCH=stable` still requires a matching release tag.

Test branches can execute unpublished installer and hook code. Check each host result, including any ownership conflict. Run `make update` without an override to restore the default source and restart the host. Scheduled updates can do the same. Keep npm and standalone OpenCode installs on their own update paths.

## Post-release verification

Run these read-only checks from the tagged checkout with the same version and tag variables.

```bash
git ls-remote origin "refs/tags/$tag" "refs/tags/$tag^{}" refs/heads/stable
gh release view "$tag" --json name,tagName,isDraft,url,body,assets
gh api repos/ccoalm/ccl-skills/releases/latest --jq .tag_name
npm view "@ccoalm/ccl-skills@$version" version dist.integrity repository --json
npm view @ccoalm/ccl-skills dist-tags.latest
```

Compare the page title, committed notes, source SHA and asset SHA-256 digests to the workflow. Inspect npm provenance for this repository, workflow and commit. Retrieve the registry tarball in a disposable directory and compare its integrity to `distribution.json`. Pass the verified absolute tarball path as `TGZ_PATH` to `npm --prefix packages/ccl-skills-npm run smoke:host`. It checks clean Codex and Antigravity status against that tarball. The four-host install, upgrade and removal exercises use synthetic versions.

After the dry run, exercise both archives in a disposable environment with `bash packages/ccl-skills-npm/scripts/smoke-plugin-assets.sh` (OpenCode 2.5, agy, Git, jq, OpenSSL, zip and unzip). This uses local Git fixtures. Test real installations separately in disposable profiles. Check native hook approval and execution after restart. Validate the extracted Antigravity directory with `agy plugin validate .` and review warnings before any separate store submission. For dsh verify skill discovery in the chosen profile and removal. No dsh hook support is implied.

Record one row per channel. Distinguish verified, failed, inactive, awaiting store review and untested.

| Version and source SHA | Workflow URL | Channel and installed SHA or digest | Live verification | Synthetic checks | Status and recovery |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

## Recover partial releases

- After `npm publish` succeeds, the publish job polls the registry every 30 seconds for up to 25 minutes, because a new version has taken 5–10 minutes to show up. It waits until the exact version has the verified integrity and `latest` points to it. It retries only network failures, rate limits and registry server errors. It stops at once on a differing integrity, any other HTTP error or an invalid response. It never continues to the Release page or `stable` without confirmation.
- If npm times out or the job reports `npm publication not confirmed`, read the exact version first with `npm view "@ccoalm/ccl-skills@$version" version dist.integrity` and check `npm view @ccoalm/ccl-skills dist-tags.latest`. Once the version shows the expected integrity and `latest` points to it, rerun the failed job and approve the `npm` environment again. A rerun before `latest` moves stops at `Published version does not match npm latest`. A full rerun verifies the rebuilt tarball against registry integrity. Only a missing new version is published. A differing digest, conflicting draft or moved tag requires investigation.
- An interrupted asset upload can leave a draft. Automation stops to preserve any edits. Check the tag, title, notes and all three expected assets against the verified run. A release owner must resolve conflicts, complete missing uploads and publish the verified draft with the right Latest setting before retrying. Do not delete or publish an unknown draft.
- If the page is complete but the promotion check reports differing workflows, compare the tagged workflow changes with the default branch. Keep `stable` unchanged if any of those files have since changed. Publish a newer reviewed version containing the corrections. Unrelated workflow edits do not block a retry.
- If GitHub rejects the workflow file changes in a `stable` push, preserve the published tag and artifacts. An authorized maintainer must verify npm and GitHub Latest, asset digests, tag SHA, branch ancestry and absence of a newer release, then fast-forward only `stable` to that tag under normal protections. Confirm the remote SHA and rerun the failed job. Do not grant broader token permissions or force push.
- If only the page or a branch failed, rerun the failed job while its artifact is available. Otherwise rerun the workflow. Existing pages must match the title and notes. Only missing files can be uploaded. Never overwrite a conflicting asset. Check protection and the recorded remote SHA before retrying a failed branch update.
- A lower version cannot take npm latest, GitHub Latest or a release branch. An unpublished older version is superseded. A matching published older version can recover its page with `--latest=false`.
- The [read-only audit](../.github/workflows/distribution-audit.yml) runs daily and on manual dispatch. It checks tags carrying the new workflow for missed uploads or pages, reports superseded versions and compares current pointers. Inspect cancelled or missing runs as well as failures. The shared queue is bounded. Restore missing releases from their original verified tags.

## Bad release

Published npm versions are immutable and cannot be reused. Prefer a fixed patch release and deprecate the bad version with a message that names the replacement:

```bash
npm deprecate @ccoalm/ccl-skills@<bad-version> "Use <fixed-version>: <reason>"
```

Unpublish only when the current npm unpublish policy allows it and a release owner explicitly approves it. Moving a dist-tag, deprecating, or unpublishing is an external registry mutation and is never implied by a code change.
