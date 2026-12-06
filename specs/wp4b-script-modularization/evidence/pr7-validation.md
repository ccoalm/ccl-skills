# WP-4b PR 7 validation

Base: `74b2ad20a1afe26c4145bb3e0c8c7963175fbaac`.

## Pre-review self-check

The shell registration stays unchanged. The new scanner only classifies
command text and records typed verdicts. The entrypoint still prioritizes
direct default-branch advancement over grant decisions. The grant module
keeps the prompt hook's lock, epoch checks, atomic consume, batch re-arm,
and exit trap in the same shell. No new network or authenticated inputs
are used. Missing jq or Git is handled before module loading. Missing
modules return an invocation error before any classification or grant use.

A byte comparison against the base (not committed) matched the moved
scanner and grant ranges, the existing messages, and the retained
entrypoint blocks. The 18-case differential replay (not committed)
matched stdout, stderr, exit status, and grant-file state. Cases include
feature push, default-branch denial, one-shot and batch consumption,
epoch mismatch, missing jq/Git, and verdict-tempfile failure.

Before the split, `bash hooks/test_guard_merge_authorization.sh` returned
rc=1 at all eight module-loss and malformed-module assertions. The same
suite after the split returned rc=0 with 515 checks.
`python3 hooks/test_agy_bridge.py CommandTests` passed (rc=0).
`bash scripts/test_install_opencode_skill_migration.sh` passed (rc=0),
including the guard invocation from the installed layout.
`python3 scripts/test_select_affected_tests.py` returned rc=1 before the
selector update and rc=0 afterward. The focused OpenCode override test
returned rc=1 before the closure check and rc=0 afterward. It exercises
a padded CRLF marker, individual and total sibling loss, and a legacy
monolith. Source files and comparison fixtures contain no live grant
state or real merge commands executed against a platform.

The technical plan and hook contract were read back for clarity against
the source, including the installation error and rollback boundaries.
