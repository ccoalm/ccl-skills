# Test Data And Determinism

Use this when tests need realistic data or must be repeatable run to run.

## Test Data Strategy

- Build data with named factories or builders that produce valid data by default and let each scenario override it.
- Derive test data from intent, such as "expired token" or "over limit", not from production identifiers.
- If production-shaped data is required, anonymize structurally: replace identifiers, redact PII/secrets, preserve the shape and the distribution of edge cases.
- Keep one canonical minimal fixture per scenario; do not grow a shared mega-fixture.
- Commit only data that is safe, readable, and needed for the assertion.

## Test-owned files

- Use temp directories and cleanup hooks for file output. A temporary smoke/instrumentation test file created only as delivery evidence must be removed (or promoted to a maintained test) before the MR/PR (or equivalent review gate) is ready for review. The recorded run output/transcript is the evidence, not the lingering file.
- Prefer a temp dir or a dry-run/`--no-write` flag over mutating a real tracked repo file in place. If a test or verification MUST seed or mutate a tracked file, undo only the exact thing you added (delete that line/file) and re-check `git status` before continuing.
- In a non-disposable working tree (one that has other uncommitted work or that you are not about to delete entirely), never clean up with a blanket `git checkout .` / `git checkout -- <file>` / `git reset --hard` / `rm` unless `git status` first proves that the change you seeded is the only change present. Otherwise the cleanup also discards unrelated uncommitted edits or deletes committed files. (A throwaway worktree or fresh clone you will remove entirely is exempt.)

## Determinism Controls

Make these injectable, pinned, or normalized in tests:

- Clock/time: use a fake or fixed clock; avoid wall-clock `now()` assertions.
- Randomness: seed RNG or assert on invariants when output is sampled.
- IDs/UUIDs: inject a generator or assert the shape instead of the exact value.
- Ordering: sort or compare as sets when order is not part of the contract.
- Locale, timezone, currency, and number/date formatting: pin explicitly.
- Concurrency: use synchronization, deterministic schedulers, channels, latches, or condition polling instead of sleeps.
- Network, DNS, and filesystem: isolate by default; keep them out of fast tests unless that boundary is itself the behavior under test.
- Generated integrity manifests verified by regenerate-and-diff (a committed `sha256` list, a lockfile-like sorted artifact, a content-digest drift gate): the **generating sort must be byte-stable, not locale-collated**. Use `LC_ALL=C sort` (and a fixed field/key order) so that the manifest `gen` writes on the author's machine matches the one `verify` regenerates on a CI runner with a different locale. With a locale-dependent sort, the gate reports a false positive ("DRIFT") on identical content across machines. This is the artifact-generation analogue of pinning `TZ`/`LANG` for test runs: pin the collation wherever a sort feeds a comparison or an integrity check, not only in fixtures.

## Property-Based And Fuzz Testing

- Use property-based tests for parsers, serializers, encoders, normalizers, math, and round-trip invariants.
- Use fuzzing for untrusted input boundaries such as public payloads, protocol decoders, and file parsers.
- Pin or record the seed and persist a failing case as a named regression fixture.
- Property tests complement named scenario tests; they do not replace high-risk examples.
- **Baseline of mature libraries per stack**: Python → **Hypothesis** (`hypothesis.readthedocs.io`, strategy-based generators, automatic shrinking, stateful via `RuleBasedStateMachine`); JavaScript/TypeScript → **fast-check** (`fast-check.dev`, integrates with Vitest/Jest/Mocha/`node:test`); Java/Kotlin → **jqwik** (`jqwik.net`); Go → built-in `testing.F` fuzz target (Go 1.18+ stdlib, coverage-guided, persists failing inputs to `testdata/fuzz/<name>/`); Rust → **proptest** + cargo-fuzz. The owning stack-dev skill covers the implementation per stack; this skill owns the decision whether to use property-based tests and the algebraic-invariant trigger.
- **Decision rule: when to use property-based tests**: the cost of a property-based test is teaching the team to read shrunk counterexamples and to write generators that explore the input space; the value is finding edge cases the example-based suite missed. Use property-based tests when: (a) the function under test has an algebraic invariant (round-trip `decode(encode(x)) == x`, idempotence `f(f(x)) == f(x)`, commutativity, associativity, ordering preservation); (b) the input space is large and bug history shows edge cases the team keeps re-discovering by hand; (c) the function is high-risk (parser / encoder / auth / billing / quota math). Skip them when the function is straight-line business logic with few branches and named examples already cover the contract: the maintenance overhead doesn't pay off.
- **High-risk domains override the rule for skipping.** Default to writing a property-based test alongside named examples for auth (token validation, signature verification, scope resolution), billing / money / quota math, parsers / serializers / encoders / decoders, and any function where wrong output silently corrupts downstream state. The team cannot enumerate every edge case the input grammar admits, and these are precisely the domains where the bug the team didn't think of becomes the production incident. Treat "named examples cover this" as a self-audit prompt ("can I write down the equivalence classes I think I covered?"), not as a license to skip.

## Avoid

- Time, locale, or timezone-dependent assertions without pinning.
- Tests that pass only on first run, in one timezone, or in serial order.
- Snapshotting nondeterministic output without normalization.
- Raw production dumps, secrets, or private user data.
