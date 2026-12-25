# Release Closeout Evidence

Do not say “release complete” unless you have read back all the evidence that this release requires.

Sections of the closeout report:

- **Completed**: each action → the evidence that was read back.
- **Waiting / blocked**: the object and its status → the next action or authorization that it needs.
- **Production state**: tags, pipelines and jobs, images and digests, deployments, config and runtime, worker state, and the smoke-test, log and metric evidence that you actually inspected.
- **Deferred / intentionally not done**: scripts, workers, queues, flags, migrations or integrations that were not enabled or not run, with the remaining risk.
- **Required user decisions**: the exact MR, tag, job, config or resource, with its current ID, SHA and status.

Evidence depth labels:

- `read-back`: the state was inspected on the platform, or through its API or CLI.
- `runtime-verified`: the running workload or its behavior was checked.
- `documented-only`: the release document says so, but no runtime or platform proof was inspected.
- `not-run`: explicitly not executed.

Partial evidence is acceptable only if it is labeled honestly and names what is missing.
