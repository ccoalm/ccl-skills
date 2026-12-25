# Publish a release

One tag publishes a release. When you push `vX.Y.Z`, the [publish workflow](../.github/workflows/npm-publish.yml) does three things:

1. It tests and builds the tagged commit, and publishes our only npm package, `@ccoalm/ccl-skills`.
2. It creates the release page on GitHub, with your release notes and four files: `antigravity.zip`, `opencode.zip`, `marketplace.json` (the catalog for Antigravity), and `distribution.json` with the checksums.
3. It moves the branch `stable` to the tagged commit.

The workflow never undoes a step. If it stops after the first one, the package is published, but the release is not complete: see [Recover partial releases](#recover-partial-releases).

Where users get the new version from depends on their install method:

| Install method | Where the version comes from |
| --- | --- |
| npm | `@ccoalm/ccl-skills@latest` |
| Git checkout, or the install command of OpenCode or Antigravity | The branch `stable` |
| dsh ([DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness)), under Plugins | The [plugin index in the npm package](../packages/ccl-skills-npm/README.md#dsh-plugin-index), which lists exactly one version |
| Orca plugin | The commit of the newest tag `vX.Y.Z`: see [Orca plugin](#orca-plugin) |
| Antigravity's marketplace | Not possible yet. Google reviews and hosts such plugins itself: see [Antigravity's marketplace](#antigravitys-marketplace) |

Users who have pinned a version keep it. With the exact npm version or the release tag, they can install the same files again at any time. So never move a tag after it is published.

### The old tag name

Releases up to 0.28.0 have the tag `ccl-skills-vX.Y.Z`. Until 31 March 2027, a new release has both names on the same commit, because the update scripts from 0.28.0 and earlier look only for the old one. After that day, a release has only `vX.Y.Z`.

The date of the released commit decides, in UTC. If you release a commit from March in April, it still needs both names. The last day and the last version with only the old name are in [`release-tags.json`](../packages/ccl-skills-npm/scripts/release-tags.json).

## Publish a version

### 1. Know what you may do

Release maintainers are the people who may create a release tag. If one of them asks you to publish a version, this covers every step that the release needs: commits, pushes, the pull request, the merge on GitHub, the tag, and approving the workflow run, if you have the permission for it. Do not ask again for each prerequisite. Before each step, check the scope, the branches, CI, the reviews and the package. If you fix something that belongs to the release, check again, but do not ask again.

If the request is only to prepare a release, or to stop, do only that. Some actions always need separate approval:

- changing permissions on npm, the Trusted Publisher (the npm setting that lets our workflow publish), or the protection rules of a branch or an environment
- publishing changes that do not belong to the release
- removing or changing something on npm that is already published

### 2. Set the version

The version is in `packages/ccl-skills-npm/package.json`, twice in the `package-lock.json` next to it, and in `orca-plugin.json` in the root of the repository. CI fails if they differ. The version has the form `MAJOR.MINOR.PATCH`, without a suffix such as `-beta`. Once a release maintainer has asked for a release, or has approved a plan that includes one, set the version without asking again.

First look at the version in the files, the versions on npm and the tags. If the release maintainer has named a version, use it. If they have frozen the version, leave it as it is. Otherwise:

1. Find the highest version that is on npm or has a release tag. A version can have a tag without being on npm, because its release stopped halfway.
2. Raise the patch number of this version. Raise the minor number instead if the release changes behavior in every tool: when the hooks let the agent end its turn, or what `agent-context/session-start.md` tells the agent at the start of a session.
3. If the files already contain the result or a higher version, somebody has prepared it for this release. Keep it.

If the content changes after the review, it needs a new review, a new package and new checks, even if the version stays the same.

Do not write a version into the files named `plugin.json` in `.claude-plugin/`, `.codex-plugin/` and `.antigravity-plugin/`. The build adds it to the packaged plugin for Antigravity, and to Antigravity's catalog.

### 3. Write the release notes

Write the notes to `docs/release-notes/<version>.md`. Cover how to update, compatibility, changed settings, and what to do if something goes wrong.

Until 31 March 2027, also ask users who update from a Git checkout, or with the daily macOS job for Codex, to [renew their update script](installation.md#renew-an-old-update-script) once. Otherwise they get no more releases after that day.

The release page gets its text from this file in the tagged commit, not from your working copy. The workflow stops if there is no such file, or if it is empty, not UTF-8, not a regular file, or longer than 125,000 characters.

### 4. Check the commit

Choose a commit on `main` that has been reviewed and has passed CI. CI has then run all tests and built the npm package and both plugin archives, so do not repeat `make test` and `make npm-publish-dry` on your machine. Run them only if CI is not available.

If the release includes third-party code or text, check what its license requires, and add a `NOTICE` file if needed.

Run these commands in the root of the repository, and stop if one of them fails:

```bash
version=$(node -p "require('./packages/ccl-skills-npm/package.json').version")
tag="v$version"
git status --short                                # prints nothing
git rev-parse HEAD                                # the commit that you want to publish
gh run list --commit "$(git rev-parse HEAD)"      # CI has passed
git ls-remote origin "refs/tags/$tag" "refs/tags/ccl-skills-$tag"  # prints nothing
npm view @ccoalm/ccl-skills versions --json       # does not list the version
CCL_SKILL_BASE_REF=origin/main python3 scripts/check-release-version.py .
bash scripts/create-github-release.sh notes "$tag"  # prints the path of the release notes
```

If a query fails, you do not know whether the version is free. Find out before you continue.

Also check whether a workflow file has changed since the last release:

```bash
git fetch origin stable
git diff --name-only origin/stable HEAD -- .github/workflows/
```

If this prints a file, make sure that the repository rules allow the workflow to push this change to `stable`. The workflow cannot check this itself. It only compares the workflow files of the tagged commit with those on `main`, and stops before it publishes if they differ.

### 5. Push the tag

Check once more that `HEAD` is the commit that you want to publish. Then run:

```bash
names=$(node packages/ccl-skills-npm/scripts/print-release-tags.mjs)
printf '%s\n' "$names"  # $tag, and until 31 March 2027 also ccl-skills-$tag
printf '%s\n' "$names" | sed 's|^.|HEAD:refs/tags/&|' | xargs -r git push --atomic origin
```

This gives the names to `HEAD` on GitHub without creating local tags, so an old local tag cannot be pushed by mistake. `--atomic` pushes both names or neither. Only `vX.Y.Z` starts the workflow. If the old name is missing or on another commit, the workflow stops before it publishes anything.

A reviewer now has to approve the environment `npm` on the page of the workflow run. After that, follow both jobs, `publish` and `github-release`, until they end. npm can take 5 to 10 minutes to show a new version. The job checks every 30 seconds, for up to 25 minutes.

### 6. Check the result

The workflow has already compared the package on npm, and the title, the text and the files of the release page, with what it built. It moves `stable` only if everything matches. So three commands are enough:

```bash
gh release view "$tag" --json name,isDraft,url,assets  # not a draft, with four files
npm view @ccoalm/ccl-skills dist-tags.latest            # the new version
git ls-remote origin refs/heads/stable "refs/tags/$tag" "refs/tags/ccl-skills-$tag"  # all at the same commit
```

Do more if the release changes how something is built, published or installed: see [Test the published files](#test-the-published-files).

## Test a branch before the release

If you installed from a Git checkout, `make update BRANCH=main` replaces the release that you use with the branch `main`: see [Update from a Git checkout](installation.md#update-from-a-git-checkout). Compare the commit that it prints with the one that you want to publish.

For a single tool, use `make update-opencode-no-agent BRANCH=main` or `make update-antigravity BRANCH=main`. None of these commands changes a branch on GitHub. `BRANCH=stable` works only if a release tag points to the same commit as `stable`.

## Test the published files

These tests need the tools themselves, so CI does not run them. Use temporary profiles and folders.

**Before the tag.** Build the archives with `make npm-publish-dry`, and then run:

```bash
bash packages/ccl-skills-npm/scripts/smoke-plugin-assets.sh
```

This needs OpenCode 2.5, `agy` (the command line of Antigravity), Git, `jq`, OpenSSL, `zip` and `unzip`. It installs both archives from local copies, and checks that `agy` refuses an archive with a wrong checksum. Read every warning.

**npm.** Check the version, the checksum and the repository of the package. Its provenance must name this repository, the workflow and the commit.

```bash
npm view "@ccoalm/ccl-skills@$version" version dist.integrity repository --json
```

Download the package, compare its checksum with the one in `distribution.json`, and pass its full path to this test:

```bash
TGZ_PATH=/full/path/to/package.tgz npm --prefix packages/ccl-skills-npm run smoke:host
```

The test only unpacks your package, starts its command, and checks that it finds nothing installed for Codex and Antigravity. What it installs, updates and removes in Claude Code, Codex, OpenCode and Antigravity are test packages with invented versions, built from your checkout. So also install your package in a real tool: approve the hooks, restart the tool, and check that a hook runs.

**OpenCode.** Install the plugin from `stable`, restart OpenCode, and compare the version in `opencode plugin list` with the commit of the release. Check that skills, commands and hooks work.

**dsh.** Compare `dist/dsh-index.json` on jsDelivr with the file in the npm package, for the exact version. If this is the latest release, also compare it for `@latest`. That copy can be out of date for a while, because jsDelivr caches it. Refresh the index in dsh, check which version it offers, install it, load a skill, and remove the plugin again. dsh does not run hooks.

**Antigravity.** Check the catalog of this release:

```bash
curl --fail --location --output marketplace.json "https://github.com/ccoalm/ccl-skills/releases/download/$tag/marketplace.json"
agy plugin validate --json marketplace.json
```

Check the name, the version, the number of skills, and the hooks. If this is the latest release, `releases/latest/download/marketplace.json` is the same file. `agy` warns about skills longer than 24,000 bytes. The archive contains the whole skill, but Antigravity loads only its first 24,000 bytes automatically.

**Orca.** The page `https://orca.dev/plugins/ccoalm/ccl-skills` shows the new version, or says why the plugin is not listed.

**Report the result** with one line for each install method. Say which version and commit you tested, name the workflow run, and give the installed commit or checksum. Say what you tested in a real installation and what only with invented versions. The result of each line is one of these: verified, failed, not active yet, waiting for Google's review, or not tested.

## Antigravity's marketplace

`marketplace.json` contains the address of `antigravity.zip` for this tag, and its SHA-256 checksum. Users can check it, but they can install the plugin by its name only when Google lists it.

1. Fix all errors and the remaining warnings before you [submit the plugin to Google](https://antigravity.google/docs/build-plugins/). Submit the tagged source, the archive of this version, the catalog, the release notes and the checksum. The workflow sends nothing to Google.
2. For each version, ask Google how it updates the listing.
3. The summary of the release run and the daily check show what is in [Google's catalog](https://www.gstatic.com/antigravity/plugins-partners/marketplace.json). If the plugin is missing, Google may still be reviewing it. If the version there is older, ask Google. If the catalog cannot be read or does not show who published the plugin, look at the official listing.
4. When the plugin is listed, run `agy plugin install ccl-skills@antigravity-plugins-partners` in a new profile that is signed in, restart, and check `agy plugin list --json`. Google can repackage the archive, so the same version does not prove that the files are the same.

## Orca plugin

Orca installs the [plugin](../packages/orca-plugin/README.md) from the newest tag `vX.Y.Z`. The plugin is the whole repository at this commit, so the release needs no extra step for Orca. Orca finds it by the file `orca-plugin.json`, which must be in the root of the repository and contain the version.

- Orca accepts at most 2,000 files and 50 MiB. CI warns when the repository gets close to these limits, and fails when it exceeds one.
- Orca lists a repository only if it has the topic `orca-plugin` on GitHub.
- Never move a tag `vX.Y.Z`, and never use it again for another commit. Orca remembers the first commit that it has seen for each version.

CI does not check whether Orca accepts `orca-plugin.json`. If you change this file, commit the change. Then run these commands in the root of the repository. They let Orca check a copy of the commit:

```bash
folder=$(mktemp -d)
git archive HEAD | tar -x -C "$folder"
orca plugin inspect "$folder"
```

## Recover partial releases

After the upload, the job asks npm until npm shows the version with the right checksum and `latest` points to it. It keeps trying after network errors, rate limits and errors of the npm server. It stops immediately if the checksum is different, or if npm reports another error or sends an invalid response. Without this confirmation, the workflow changes neither the release page nor `stable`.

First read the log of the failed job, and then check what npm has:

```bash
npm view "@ccoalm/ccl-skills@$version" version dist.integrity
npm view @ccoalm/ccl-skills dist-tags.latest
```

The log of the job has the right checksum in the line `publishing-verified-artifact`, under `integrity`.

| What happened | What to do |
| --- | --- |
| npm timed out, or the job says `npm publication not confirmed` | Wait until npm shows the version with the right checksum and `latest` points to it. Then run the failed job again and approve `npm` again. The job builds the package again, compares it with npm, and publishes only what is missing. If you do this too early, it stops with `Published version does not match npm latest` |
| Only the release page or `stable` is missing | Run the failed job again. If GitHub has already deleted the files that the first job built, run the whole workflow again. It adds only what is missing, and stops if the title, the text or a file is different. Never overwrite such a file. If the push to `stable` has failed, first check the branch protection and which commit `stable` points to |
| There is a draft of the release page | An upload was interrupted. The workflow stops, so that nobody's changes get lost. A release maintainer compares the tag, the title, the text and the four files with the run, adds what is missing, and publishes the draft with the right setting for "Latest". Then run the job again. Do not publish or delete a draft that you cannot explain |
| The job says `Default branch workflow files differ from the release`, and npm does not have the version | A workflow file of the tag is different from the one on `main`, and nothing was published. Another run stops at the same place. Publish a new version, from a commit with the workflow files of `main` |
| The job says the same, and npm has the version | This release would bring a workflow file to `stable` that has changed on `main` in the meantime. Leave `stable` where it is, and publish a new version. Changes in other workflow files do not stop a second run |
| GitHub refuses the push to `stable`, because workflow files have changed | Keep the tag and everything that is published. A release maintainer who may push to `stable` checks npm, the latest release on GitHub, the checksums of the files and the commit of the tag, that `stable` is an ancestor of this commit, and that there is no newer release. Then they move only `stable` forward to the tag, under the normal protection, check the commit on GitHub, and run the failed job again. Do not give the workflow more permissions, and never force the push |
| The job `publish` says `Cannot read the remote tag ccl-skills-v…` | Nothing was published. If the tag is missing on GitHub, push it to the commit of `vX.Y.Z`, and run the failed job again. If it is there, GitHub could not be reached: only run the job again |
| The checksum on npm is different, or the tag has moved | Do not run anything again. Find out why first |
| You run the workflow again for an older version | It never moves `latest`, the latest release on GitHub or `stable` back from a newer release. If the older version was never published, the workflow skips it. If it was, the workflow can still complete its release page |

Every day, [another workflow](../.github/workflows/distribution-audit.yml) checks all releases without changing anything. You can also start it yourself. It finds versions that are missing on npm, incomplete release pages, releases without the [old tag name](#the-old-tag-name) that they still need, and cases where npm's `latest`, the latest release on GitHub and `stable` do not match. Also look for runs that were cancelled or never started, because only a limited number of runs can wait in the queue. Repair a missing release from its original tag.

## Replace a bad release

A published version cannot be changed on npm, and its number cannot be used again. So publish a new patch version, and mark the bad one:

```bash
npm deprecate @ccoalm/ccl-skills@<bad-version> "Use <fixed-version>: <reason>"
```

Remove a version from npm only if npm's rules still allow it and a release maintainer has agreed. Deprecating or removing a version, or moving `latest`, changes what users get from npm. Permission to change the code does not cover this.

## Settings that a release depends on

Look here if a release fails without a clear reason, or before you change one of these settings.

- **npm:** the account `ccoalm` owns the package. A second maintainer should be able to manage it too, in case the first one loses access. Both need two-factor authentication.
- **Trusted Publisher:** this npm setting lets our workflow publish the package without a password or token. It must contain GitHub Actions, the organization `ccoalm`, the repository `ccl-skills`, the workflow `npm-publish.yml`, the environment `npm`, and the action `npm publish`.
- **GitHub environment `npm`:** a reviewer has to approve each run, and only the tags `v*` and `ccl-skills-v*` can use it.
- **Tags `v*` and `ccl-skills-v*`:** only release maintainers can create, change or delete them. A release page belongs to the name of its tag, so moving a tag changes what the page points to.
- **Branch `stable`:** nobody can delete it or force a push. GitHub does not stop a normal push by someone who can write to the repository, so leave this branch to the workflow.
- **Workflow:** releases run one after the other. The job `publish` signs in to npm through the Trusted Publisher, and only the job `github-release` may write to the repository. No job uses a stored npm token or a cache of dependencies.
- **Catalogs for Claude Code and Codex** (`marketplace.json` in `.claude-plugin/` and `.agents/plugins/`): both name the branch `stable` as the source of the plugin, because a tool downloads the plugin separately from the catalog. A release does not change them.
- **OpenCode:** the `package.json` in the root of the repository points to `packages/opencode-plugin/git.ts`, and has no version. The plugin has to be the whole repository, because it also needs `skills/` and `hooks/`.
- **License:** the repository and the package have the Apache License 2.0, and the `package.json` of the package says `Apache-2.0`.
