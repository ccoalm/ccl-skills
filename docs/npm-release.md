# Publish a release

One tag publishes a release. When you push `ccl-skills-vX.Y.Z`, the [publish workflow](../.github/workflows/npm-publish.yml) does three things:

1. It tests and builds the tagged commit, and publishes our only npm package, `@ccoalm/ccl-skills`.
2. It creates the page of the release on GitHub, with your release notes and four files: `antigravity.zip`, `opencode.zip`, the Antigravity catalogue `marketplace.json`, and `distribution.json` with the checksums.
3. It moves the branch `stable` to the tagged commit.

Nothing undoes a step that is done. If the workflow stops after the first one, the package is out, but the release is not complete: see [Recover partial releases](#recover-partial-releases).

This is how a new version reaches the users:

| Installed with | Gets the version from |
| --- | --- |
| npm | `@ccoalm/ccl-skills@latest` |
| A Git checkout, or the command of OpenCode or Antigravity | The branch `stable` |
| dsh, under Plugins | The [index in the npm package](../packages/ccl-skills-npm/README.md#dsh-plugin-index), which lists exactly one version |
| Antigravity's marketplace | Not possible yet. Google checks and hosts such plugins itself, see [Antigravity's marketplace](#antigravitys-marketplace) |

A user who has pinned a version keeps it. To install the same version again later, use the exact npm version or the release tag. So never move a tag after it is published.

## Publish a version

### 1. Know what you may do

If someone who decides about releases asks you to publish a version, this covers every step that the release needs: commits, pushes, the pull request, the merge on GitHub, the tag, and the approval of the workflow, if you are allowed to give it. Do not ask again for each prerequisite. Before each step, check the scope, the branches, CI, the reviews and the package. If you repair something that belongs to the release, check again, but do not ask again.

If the request is only to prepare a release, or to stop, keep to that. Some actions always need a permission of their own:

- changing permissions on npm, the Trusted Publisher, or the protection of a branch or an environment
- publishing changes that do not belong to the release
- removing or changing something on npm that is already published

### 2. Set the version

The version is in `packages/ccl-skills-npm/package.json`, and twice in the `package-lock.json` next to it. It has the form `MAJOR.MINOR.PATCH`, without an ending such as `-beta`. Once the user wants a release, or has approved a plan with one, setting the version is part of the work and needs no question.

First look at the version in the files, the versions on npm and the tags. Then take

1. the version that the user has named, if there is one. If the user has frozen the version, leave it as it is
2. the version in the files, if it is not on npm and has no tag
3. the next patch version, or the next minor version if the release changes what a shared check decides in every tool: when the hooks let the agent end its turn, or what `agent-context/session-start.md` tells it

If the content changes after the review, it needs a new review, a new package and new checks, even if the version stays the same.

Do not write a version into the three `plugin.json` files of the plugins. The build adds it to the packaged Antigravity plugin and its catalogue.

### 3. Write the release notes

Write them to `specs/<round>/release-notes-<version>.md`: how to update, what works together with what, which settings have changed, and what to do if something goes wrong.

The release page gets its text from this file in the tagged commit, not from your working copy. The workflow stops if there is no such file or more than one, or if it is empty, not UTF-8, not a regular file, or longer than 125,000 characters.

### 4. Check the commit

Take a commit on `main` that is reviewed and that has passed CI. CI has then run all tests and built the npm package and both plugin archives, so do not repeat `make test` and `make npm-publish-dry` on your machine. Run them only if CI is not available.

If the release has code or texts by others, check what their license asks for, and add a file `NOTICE` if it needs one.

Run these commands in the root of the repository, and stop if one of them fails:

```bash
version=$(node -p "require('./packages/ccl-skills-npm/package.json').version")
tag="ccl-skills-v$version"
git status --short                                # prints nothing
git rev-parse HEAD                                # the commit that you want to publish
gh run list --commit "$(git rev-parse HEAD)"      # CI has passed
git ls-remote origin "refs/tags/$tag"             # prints nothing
npm view @ccoalm/ccl-skills versions --json       # does not list the version
CCL_SKILL_BASE_REF=origin/main python3 scripts/check-release-version.py .
bash scripts/create-github-release.sh notes "$tag"  # prints the path of the release notes
```

If a query fails, you do not know whether the version is free. Then find out first.

Also look at whether a workflow file has changed since the last release:

```bash
git fetch origin stable
git diff --name-only origin/stable HEAD -- .github/workflows/
```

If this prints a file, make sure that the rules of the repository allow the workflow to push this change to `stable`. The workflow cannot check this itself. It only compares the workflow files of the tagged commit with those on `main`, and stops before it publishes if they differ.

### 5. Push the tag

Check once more that `HEAD` is the commit that you want to publish. Then run

```bash
git tag "$tag"
git push origin "$tag"
```

A reviewer now has to approve the environment `npm` on the page of the run. After that, follow both jobs, `publish` and `github-release`, until they end. A new version can take 5 to 10 minutes until npm shows it. The job looks every 30 seconds, for up to 25 minutes.

### 6. Check the result

The workflow has already compared the package on npm, the title, the text and the files of the release page with what it built. It moves `stable` only if everything is right. So three commands are enough:

```bash
gh release view "$tag" --json name,isDraft,url,assets  # not a draft, with four files
npm view @ccoalm/ccl-skills dist-tags.latest            # the new version
git ls-remote origin "refs/tags/$tag" refs/heads/stable  # the same commit twice
```

Do more if the release changes how something is built, published or installed: see [Test the published files](#test-the-published-files).

## Test a branch before the release

`make update BRANCH=main` installs a branch in your normal Git installation: see [Update from a Git checkout](installation.md#update-from-a-git-checkout). Compare the commit that it prints with the one that you want to publish.

For a single tool, use `make update-opencode-no-agent BRANCH=main` or `make update-antigravity BRANCH=main`. The branches on GitHub stay where they are. `BRANCH=stable` works only if the branch belongs to a release tag.

## Test the published files

These tests need the tools themselves, so CI does not run them. Use throwaway profiles and folders.

**Before the tag.** Build the archives with `make npm-publish-dry`, and then run

```bash
bash packages/ccl-skills-npm/scripts/smoke-plugin-assets.sh
```

This needs OpenCode 2.5, `agy`, Git, `jq`, OpenSSL, `zip` and `unzip`. It installs both archives from local copies, and checks that `agy` refuses an archive with a wrong checksum. Read every warning.

**npm.** Look at the version, the checksum and the repository of the package, and at its provenance: it names this repository, the workflow and the commit.

```bash
npm view "@ccoalm/ccl-skills@$version" version dist.integrity repository --json
```

Download the package, compare its checksum with the one in `distribution.json`, and pass its full path to the test for Codex and Antigravity:

```bash
TGZ_PATH=/full/path/to/package.tgz npm --prefix packages/ccl-skills-npm run smoke:host
```

This also installs, updates and removes the skills in four tools, but with made-up versions. So test a real installation too, with the approval of the hooks and a hook that runs after a restart.

**OpenCode.** Install the plugin from `stable`, restart OpenCode, and compare the version in `opencode plugin list` with the commit of the release. Check that skills, commands and hooks work.

**dsh.** Compare `dist/dsh-index.json` on jsDelivr with the file in the npm package, for the exact version and for `@latest`. The second one can be old for a while, because jsDelivr caches it. Refresh the index in dsh, check the version that it offers, install it, load a skill, and remove it again. dsh gets no hooks.

**Antigravity.** Check the catalogue of this release:

```bash
curl --fail --location --output marketplace.json "https://github.com/ccoalm/ccl-skills/releases/download/$tag/marketplace.json"
agy plugin validate --json marketplace.json
```

Check the name, the version, the number of skills, and the hooks. If this is the latest release, `releases/latest/download/marketplace.json` has the same file. `agy` warns about skills longer than 24,000 bytes: they are complete in the archive, but it loads only this much by itself.

Write down one line for each way to install: the version and commit, the workflow run, the installed commit or checksum, what you tested for real, what you tested with made-up versions, and the result. The result is verified, failed, not active, waiting for a store, or not tested.

## Antigravity's marketplace

`marketplace.json` names the address of `antigravity.zip` for this tag, and its SHA-256. Users can check it, but they can install the plugin by its name only when Google lists it.

1. Remove all errors and the remaining warnings before you [submit the plugin to Google](https://antigravity.google/docs/build-plugins/). Submit the tagged source, the archive of this version, the catalogue, the release notes and the checksum. The workflow sends nothing to Google.
2. Ask Google for each version how it gets updated.
3. The summary of the release run and the daily check say what [Google's catalogue](https://www.gstatic.com/antigravity/plugins-partners/marketplace.json) has. If the plugin is missing, the review may still be open. If it has an older version, ask Google. If the catalogue cannot be read or does not show who published the plugin, look at the official listing.
4. When the plugin is listed, run `agy plugin install ccl-skills@antigravity-plugins-partners` in a new profile that is signed in, restart, and check `agy plugin list --json`. Google can pack the archive again, so the same version does not prove that the files are the same.

## Recover partial releases

After the upload, the job reads npm again and again until it shows the version with the right checksum, and `latest` points to it. It goes on after network errors, rate limits and errors of the npm server. It stops at once if the checksum is different, or if npm gives another error or an invalid answer. Without this confirmation, it touches neither the release page nor `stable`.

First read the failed job, and then what npm has:

```bash
npm view "@ccoalm/ccl-skills@$version" version dist.integrity
npm view @ccoalm/ccl-skills dist-tags.latest
```

The log of the job has the right checksum in the line `publishing-verified-artifact`, under `integrity`.

| What happened | What to do |
| --- | --- |
| npm timed out, or the job says `npm publication not confirmed` | Wait until npm shows the version with the right checksum and `latest` points to it. Then run the failed job again and approve `npm` again. The job builds the package again, compares it with npm, and publishes only what is missing. If you do this too early, it stops with `Published version does not match npm latest` |
| Only the release page or `stable` is missing | Run the failed job again. If its files have expired, run the whole workflow again. It adds only what is missing, and stops if the title, the text or a file is different. Never overwrite such a file. If the push to `stable` has failed, check the protection of the branch and its current commit first |
| There is a draft of the release page | An upload was interrupted. The workflow stops, so that nobody's changes get lost. A person who is responsible for releases compares the tag, the title, the text and the four files with the run, adds what is missing, and publishes the draft with the right setting for "Latest". Then run the job again. Do not publish or delete a draft that you cannot explain |
| The job says `Default branch workflow files differ from the release` | Compare the workflow files of the tag with those on `main`. If one that this release would bring to `stable` has changed on `main` since, leave `stable` where it is and publish a new version. Other changes do not stop a second run |
| GitHub refuses the push to `stable`, because workflow files have changed | Keep the tag and everything that is published. A maintainer who may do this checks npm, the latest release on GitHub, the checksums of the files and the commit of the tag, that `stable` is an ancestor of it, and that there is no newer release. Then the maintainer moves only `stable` forward to the tag, under the normal protection, checks the commit on GitHub, and runs the failed job again. Do not give the workflow more permissions, and never force the push |
| The checksum on npm is different, or the tag has moved | Do not run anything again. Find out why first |
| You repeat the workflow for an older version | It never takes `latest`, the latest release on GitHub or `stable` from a newer one. If the older version was never published, the workflow leaves it out. If it was, the workflow can still complete its page |

Every day, [another workflow](../.github/workflows/distribution-audit.yml) checks all releases, without changing anything. You can also start it yourself. It finds versions that are missing on npm, incomplete pages, and pointers that do not agree. Look also for runs that were cancelled or never started, because only a limited number can wait. Repair a missing release from its original tag.

## Replace a bad release

A version on npm cannot be changed, and its number cannot be used again. So publish a new patch version, and mark the bad one:

```bash
npm deprecate @ccoalm/ccl-skills@<bad-version> "Use <fixed-version>: <reason>"
```

Remove a version from npm only if npm's rules still allow it and a person who is responsible for releases has agreed. Deprecating or removing a version, or moving `latest`, is a change on npm. A change to the code never includes the permission for it.

## The settings behind this

Look here if a release fails without a clear reason, or before you change one of these settings.

- **npm:** the account `ccoalm` owns the package. A second maintainer should be able to manage it too, in case the first one loses access. Both need two-factor authentication.
- **Trusted Publisher:** this setting lets our workflow publish the package without a password or token. On npm, the settings of the package name: GitHub Actions, organization `ccoalm`, repository `ccl-skills`, workflow `npm-publish.yml`, environment `npm`, and the action `npm publish`.
- **GitHub environment `npm`:** a reviewer has to approve each run, and only the tags `ccl-skills-v*` can use it.
- **Tags `ccl-skills-v*`:** only the maintainers of releases can create, change or delete them. A release page belongs to the name of its tag, so a tag that moves changes what the page points to.
- **Branch `stable`:** nobody can delete it or force a push. GitHub does not stop a normal push by someone who can write to the repository, so leave this branch to the workflow.
- **Workflow:** releases run one after the other. The job `publish` may ask npm for access, and only the job `github-release` may write to the repository. No job uses a stored npm token or a cache of dependencies.
- **Catalogues for Claude Code and Codex:** both name the branch `stable` as the source of the plugin, because a tool downloads the plugin separately from the catalogue. A release does not change them.
- **OpenCode:** the `package.json` in the root of the repository points to `packages/opencode-plugin/git.ts`, and has no version. The plugin has to be the whole repository, because it also needs `skills/` and `hooks/`.
- **License:** the repository and the package have the Apache License 2.0, and `package.json` says `Apache-2.0`.
