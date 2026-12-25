# Tag and Production Pipeline Gate

Before creating or pushing a production tag:

1. Resolve the exact target commit after the merge.
2. Verify that the tag name does not already exist locally or on the remote.
3. Verify that the target commit is the intended head of the production target.
4. For each repository or service, state what the tag is expected to do: trigger the build or deploy automatically, create manual jobs, or nothing.

Do not assume every repository uses the same tag rules.

After pushing a tag, read back:

- The commit that the remote tag points to.
- The tag's pipeline, or the documented fact that there is none.
- The state of the pipeline and its jobs.
- Manual jobs that need separate authorization.
- Evidence of the image, digest or version that was produced, when available.

If the tag points to the wrong commit after the push, do not force-move a published production tag. Stop and ask the release owner which version or tag corrects it.

## The version pointer is just as immutable, one step earlier

A published version cannot be changed or reused, so the version in the source tree may never be **lower** than the highest version already released. Treat that as an invariant that is checked, not as a convention:

- **Check it at merge time, not only at tag time.** A check at tag time blocks the bad release, but the wrong version stays on the integration branch until somebody happens to notice, and the next bump then starts from the wrong base.
- **The commit that lowers it is usually not a release commit.** Both sides change the version line, so the usual cause is a merge conflict that was resolved the wrong way inside a change about something else entirely. The commit subject gives no warning, and reviewers who read the change for its stated purpose skip that hunk.
- **Repair every occurrence.** The version appears in the manifest and again in the lockfile (twice, in current npm lockfile versions). A partial repair leaves them out of sync, which is a release defect of its own.
- **Compare against the released record, not against a base branch.** "Did this branch lower it?" is a different and weaker question than "Is the version in the tree lower than something already published?" Take the released record from the release tags or the registry.
