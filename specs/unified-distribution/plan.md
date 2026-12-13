# Unified distribution

Baseline at 17a4348c. A tag already publishes a verified npm tarball and then a page. Per-tag concurrency allows npm latest to regress. A lost npm response blocks retries. The two catalogues follow main, while checkout installs for OpenCode and Antigravity use local bytes. dsh only participates as an optional reviewer.

The goal is one verifiable release and predictable upgrades without editing each host for every version. Keep package.json authoritative, synchronize the lock, preserve the committed notes rule, and retain both checkout and npm entry points. No version bump, publication, store submission or change to repository protections is part of implementation.

## Boundaries and checks

- Release engineering owns the tag workflow, scripts and runbook. Serialize the entire workflow across tags. Compare registry, latest page and protected stable before npm publication and again before promotion. Exact artifact integrity binds the verified source in release.json. Reconcile a lost response, repair missing assets, refuse mismatches and prevent out-of-order rollback. Test normal, interrupted, conflicting, stale, invalid and repeated releases using synthetic inputs. Audit missed releases read-only.
- Git delivery owns Make targets, installers and scheduled updates. Stage catalogue activation behind a verified remote stable branch. Preserve explicit local installs and pins. Check clean, dirty, offline and repeated updates with isolated homes. Default updates must reject unpublished commits after activation.
- CLI and Git delivery support one explicit branch override for testing in the existing installation. Treat the branch as untrusted input. Restrict selection to official heads, validate the name and resolve one commit. Only the native plugin process gets a temporary local Git mapping. Keep subscriptions, pins and unrelated files intact. Test invalid input, missing branches, repeated runs, restoration of defaults, and host readback. Run installer code only from a trusted branch.
- Plugin packaging owns deterministic ZIPs from the tracked runtime and OpenCode's standalone Git entry. Only the Antigravity distribution copy receives a version. Verify archive layout, runtime paths and discovery. Gate native distribution separately from external store review.
- The dsh adapter owns opt-in skill installation, receipts and isolated profile checks. Test missing CLI, ownership conflicts, update and removal. dsh is outside the hook contract.
- Documentation owns command examples, migration, recovery and per-channel evidence in docs/npm-release.md. Test the workflow shape, links and actual CLI output. No new graphical surface.
- Treat caller-provided tags, paths, receipts and remote versions as untrusted. A substituted artifact could change executable hooks across hosts. Derive identity from the protected tag, default-branch ancestry, workflow permissions, verified artifact bytes and managed file ownership. Reject a moved tag or conflicting digest before promotion. Never log credentials.
- Bound network work with timeouts, reuse one pack and one snapshot per release/update. Record phase, version, commit and per-channel result in existing logs. Check repeated work and payload sizes in rehearsal. CI validates the candidate. Production separately verifies registry provenance, page and asset digests, branch tips and live host installations.

## Delivery

The design review identified queue loss and stale publication risks. Use one maximum-depth queue, a pre-write version check and an independent audit. Local gates include focused regressions, make test, package tests, pack verification, host smoke, dry publish and independent review. Stop promotion on unavailable evidence or conflicts. Do not move tags, silently fall back from an active stable channel or automatically undo published versions. Recovery uses the same verified version or a newer fix.
