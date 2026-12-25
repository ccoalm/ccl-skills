# Config and Runtime Read-back

`platform-release-engineering` owns changes to production config and resources. This skill only enforces the order of the release steps and the evidence for each one.

Before any change to live config or resources:

- Reread the decision in the release document.
- Inspect the current state first, without changing anything.
- Identify only the keys, resources or workloads that you intend to change.
- Never print the values of Secrets.
- Prefer to prove the state by key presence, value class, hash, revision or effective environment instead of dumping the full config.

For config that is mounted as a file or injected through the environment, distinguish these layers of evidence:

1. The key exists in the source.
2. The deployment or runtime receives it.
3. The pod, container or process has the effective value or file.
4. Application behavior, a log or a metric confirms that the process used it.

When a decision concerns workers, keep multi-replica API pods separate from singleton or dedicated workers. After the rollout, read back the replica count, the image or digest, readiness, and whether the relevant config keys are present.
