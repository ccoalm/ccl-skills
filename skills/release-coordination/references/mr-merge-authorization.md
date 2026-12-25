# MR/PR Merge Authorization Gate

Authorization covers the goal that the user stated:

- "Complete and merge" or "publish this release" already covers the in-scope platform merges needed to reach that goal, including PRs created later to deliver it. Show the concrete refs, scope and order as they become known. This documents what you are doing; it is not a new request for permission.
- It does not authorize unrelated releases, changes to protection settings, or destructive data operations.
- An instruction to stop, or only to prepare, takes precedence.
- A single "merge" covers the one MR/PR under discussion. An explicit "批量合并 N" remains limited to N merges in the plan that you presented.

Execution rules and the session grant registration are canonical in the `worktree-isolation` "Merge protocol".

Before you ask for authorization or act on it, read back the current MR/PR (for a single one), or present the concrete delivery sequence (for a goal or a batch):

- URL / number.
- Source and target refs.
- Current head SHA.
- CI / pipeline status and URL.
- Whether it can be merged or has conflicts.
- The state of discussions and approvals, when the platform exposes it.
- The auto-merge or merge-when-pipeline-succeeds flag.

Rules:

- If the authorization covers a goal or a batch, in-scope repairs and newly created PRs need renewed validation and review, but no new permission. If it covers a single MR/PR, a changed head needs confirmation. Third-party or out-of-scope changes need a scope decision.
- Before you merge, resolve failed gates. If CI, mergeability, the target head or the auto-merge state has changed, read it again first. Ordinary checks finishing does not revoke the authorization for a goal.
- Do not enable auto-merge, merge queue, or merge-when-pipeline-succeeds unless the user explicitly authorizes it for the current MR/PR.
- Prefer a platform, CLI or API option that enforces the expected source head SHA. If there is none, fetch and verify immediately before you act, and report the remaining race condition.

After the merge, read back the merged state, the merge commit or its equivalent, and the head of the target branch.
