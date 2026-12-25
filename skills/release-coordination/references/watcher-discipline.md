# Watcher Discipline

Use a watcher when a CI run, build or deploy takes a long time, but keep it bounded, and read-only by default.

Watcher rules:

- Start one only for a named object: an MR/PR, pipeline, job, deploy, rollout or health check.
- Record the ID, ref or SHA of the object, and the states in which the watcher is expected to stop.
- Poll with a timeout and a clear interval.
- Stop on success, failure, cancellation, a state that needs a manual action, a timeout, or when the object is replaced.
- Never let a watcher start or retry jobs, merge, push tags, change config or delete branches, unless that exact action was authorized separately.
- Reconcile the watcher's output in the main release report. If the action is sensitive, do not claim completion from a stale background result without reading the state back again.

If a watcher times out, report the last state that it observed and the next safe action. Do not keep polling without a limit in the main thread.
