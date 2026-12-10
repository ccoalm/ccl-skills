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
4. Protect the GitHub `npm` environment with required reviewers, and restrict creation of `ccl-skills-v*` tags to release maintainers.

Trusted Publisher settings live on the npm package settings page. If npm does not expose that page before the package exists, the initial namespace bootstrap is a separate, explicitly authorized release operation: publish once with a human-controlled, two-factor-authenticated or short-lived granular credential, configure Trusted Publishing immediately, then revoke the bootstrap credential. Never add that credential to the workflow.

## Release contract

- The version in `packages/ccl-skills-npm/package.json` and `package-lock.json` is the source of truth. Releases currently accept only stable `MAJOR.MINOR.PATCH` versions; prerelease identifiers fail before build and publish.
- Once the user or a user-approved release plan establishes npm release intent, preparing the patch version and synchronizing both files are part of implementation and need no separate confirmation. Before editing versions, check any explicit version or freeze, declared and published versions, and existing release tags. Honor the explicit constraint; otherwise reuse an already-prepared, untagged and unpublished version for the same release batch, or choose the next available patch version. A change that alters a shared gate's verdict for every host — when the Stop or continuation hooks let a turn end, or the always-on `agent-context/session-start.md` contract — takes the next minor version instead; patch stays the default for everything else. Changed source bytes require fresh candidate review and a rebuilt, verified tarball; reusing a version never reuses stale evidence.
- The release tag is exactly `ccl-skills-v<version>` and points to the reviewed commit on the protected default branch.
- `.github/workflows/npm-publish.yml` checks the tag, runs the full package and tarball tests, verifies `release.json` against the tagged SHA, and publishes that exact tarball through OIDC.
- No release job uses a long-lived npm token or dependency cache.
- An explicit request to publish this release covers its necessary commits, pushes, PR creation/update, platform merges, tag creation, and the established npm publication workflow, including its expected environment approval when the caller has that authority. Do not ask again for each prerequisite. Verify current scope, refs, CI, reviews and artifact identity before each action; a new in-scope repair refreshes verification, not permission. A preparation-only request or explicit stop remains binding. Changing npm permissions, Trusted Publisher settings or branch/environment protection, publishing unrelated changes, and destructive registry operations need their own authority.

Local release rehearsal does not publish:

```bash
make npm-publish-dry
```

## Post-release verification

Verify registry metadata and install from a clean temporary HOME:

```bash
npm view @ccoalm/ccl-skills version dist.integrity repository --json
npx @ccoalm/ccl-skills@<version> --version
```

Then run the four-host lifecycle smoke (`codex`, `claude`, `opencode`, and `agy` on `PATH`) with `TGZ_PATH=<tarball> npm --prefix packages/ccl-skills-npm run smoke:host`. Confirm the npm package page shows provenance from `ccoalm/ccl-skills` and the expected workflow.

## Bad release

Published npm versions are immutable and cannot be reused. Prefer a fixed patch release and deprecate the bad version with a message that names the replacement:

```bash
npm deprecate @ccoalm/ccl-skills@<bad-version> "Use <fixed-version>: <reason>"
```

Unpublish only when the current npm unpublish policy allows it and a release owner explicitly approves it. Moving a dist-tag, deprecating, or unpublishing is an external registry mutation and is never implied by a code change.
