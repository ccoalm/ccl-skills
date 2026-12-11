# npm release

`@ccoalm/ccl-skills` is the only npm package for this repository. Releases are immutable, tag-driven, and built once in GitHub Actions from the tagged commit.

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
- The release tag is exactly `ccl-skills-v<version>` and points to the reviewed commit on the protected default branch.
- The tagged commit carries the release notes as exactly one `<round>/release-notes-<version>.md` under `specs/`: a committed regular file, non-empty, UTF-8, at most 125,000 characters. The release body is the committed file, not the working copy. `bash scripts/create-github-release.sh notes ccl-skills-v<version>` checks HEAD locally.
- `.github/workflows/npm-publish.yml` checks the tag and the release notes, runs the full package and tarball tests, verifies `release.json` against the tagged SHA, and publishes that exact tarball through OIDC. Its `github-release` job then creates the GitHub Release: title `@ccoalm/ccl-skills <version>`, body from the release notes file. Only that job holds `contents: write`. It runs only after npm publishes and only when the tag still points at the published commit, and it skips a release that already exists. It marks the release Latest only when no higher version is published. Do not create the release by hand before the workflow runs; a draft for the tag stops the job until it is published or deleted.
- No release job uses a long-lived npm token or dependency cache.
- An explicit request to publish this release covers its necessary commits, pushes, PR creation/update, platform merges, tag creation, and the established npm publication workflow, including its expected environment approval when the caller has that authority. Do not ask again for each prerequisite. Verify current scope, refs, CI, reviews and artifact identity before each action; a new in-scope repair refreshes verification, not permission. A preparation-only request or explicit stop remains binding. Changing npm permissions, Trusted Publisher settings or branch/environment protection, publishing unrelated changes, and destructive registry operations need their own authority.

Local release rehearsal does not publish:

```bash
make npm-publish-dry
```

## Post-release verification

Verify the GitHub Release, then registry metadata and install from a clean temporary HOME:

```bash
gh release view ccl-skills-v<version> --json name,tagName,isDraft,url
npm view @ccoalm/ccl-skills version dist.integrity repository --json
npx @ccoalm/ccl-skills@<version> --version
```

Then run the four-host lifecycle smoke (`codex`, `claude`, `opencode`, and `agy` on `PATH`) with `TGZ_PATH=<tarball> npm --prefix packages/ccl-skills-npm run smoke:host`. Confirm the npm package page shows provenance from `ccoalm/ccl-skills` and the expected workflow.

If npm published but the `github-release` job failed, re-run that failed job; re-running the whole workflow cannot publish the same npm version again. The `github-release` job is skipped when the `publish` job fails, including when npm stored the version but the CLI lost the response; check `npm view @ccoalm/ccl-skills@<version> version` after any failed publish. When the version is on npm but the job did not run, or the job cannot succeed from the tagged commit (for example a defect in the script at that commit), create the release with the current script from a checkout of the commit the publish run built. First confirm that the npm version's provenance (the package page) names that commit; a version published from another commit gets no release from this run. The script reads the notes from that commit and stops if the tag no longer points at it:

```bash
git checkout --detach "$(gh run view <publish-run-id> --json headSha --jq .headSha)"
GH_REPO=ccoalm/ccl-skills bash <path-to-current>/scripts/create-github-release.sh publish ccl-skills-v<version>
```

## Bad release

Published npm versions are immutable and cannot be reused. Prefer a fixed patch release and deprecate the bad version with a message that names the replacement:

```bash
npm deprecate @ccoalm/ccl-skills@<bad-version> "Use <fixed-version>: <reason>"
```

Unpublish only when the current npm unpublish policy allows it and a release owner explicitly approves it. Moving a dist-tag, deprecating, or unpublishing is an external registry mutation and is never implied by a code change.
