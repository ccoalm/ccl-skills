# Post-release Environment Branch Reset

Resetting integration environment branches after a release only moves remote branch pointers. It does not involve a local checkout.

Before you start:

- Confirm that the closeout of the production release is complete enough to serve as the baseline.
- Identify the target production ref and every environment branch to reset.
- Fetch the target and environment refs.
- Record the SHAs from before the reset.
- Prefer a dry run, or an equivalent, before the push that makes the change.

Safe implementation pattern:

```bash
git fetch origin <target> <env-branch-1> <env-branch-2>
git push --force-with-lease origin \
  origin/<target>:refs/heads/<env-branch-1> \
  origin/<target>:refs/heads/<env-branch-2>
git fetch origin <env-branch-1> <env-branch-2>
```

Proof that it is complete:

```bash
git rev-parse origin/<target>
git rev-parse origin/<env-branch-1>
git rev-parse origin/<env-branch-2>
```

The reset is complete only when every environment branch that you reset equals the target SHA. Avoid scripts that check out local branches and hard-reset them: they modify the working tree, and can leave local and remote refs inconsistent if a hook or a push fails.
