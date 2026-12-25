# Release Scope Confirmation Gate

Before you create a production MR, ask for authorization to merge, push a production tag, or start a production deploy job, confirm the **actual release scope** against first-hand evidence from source control.

Minimum evidence:

1. Resolve the exact ref of the production target and of the release source.
2. Fetch or read the refs again immediately before you confirm the scope.
3. Compare `base...release-head`: use the commit log, the changed files with their status and diff stats, and a line-level diff for high-risk or unclear areas.
4. Classify user-visible capability changes and operational changes: config or defaults, migrations, scripts, jobs, workers, queues, dependencies, external integrations, feature flags, and manual steps.
5. Compare the actual scope to the user's intended scope and the release document.

Stop and ask the user to confirm again when:

- The release source contains unrelated capabilities, or many more commits or files than intended.
- The wrong source or target branch/ref appears to be selected.
- The production target has advanced since the scope was documented, which changes the base of the diff.
- The diff contains changes to config, migrations, scripts, workers, queues, dependencies or manual jobs that the release document does not mention.
- Only commits or file lists were inspected, but the conclusion claims line-level or runtime verification.

Do not infer the scope from branch names, MR titles, memory, release notes or another model's summary without checking the evidence in source control. Once the scope is confirmed, hand the document's substance over to `release-doc-writer`, and include the exact scope evidence when you ask for authorization to merge an MR or push a tag.
