# Verify Enforcement Mechanisms

Mechanics and full rules for verifying an enforcement mechanism, as `SKILL.md` (Core Rules) requires.

- Require a behavioral matrix before a completion claim: one blocked case per deny-condition, allowed cases that show no collateral damage, the bypass set (fail-open/swallowed-exception paths), and the canonicalization/symlink/worktree edge cases. Run the matrix only against scratch/synthetic targets (a throwaway checkout/worktree, fixture repo, or dry-run mode), never against a live workspace, real user data, or live credentials. Parity claimed from code reading alone is a hypothesis, not evidence.

## Behavioral Matrix Cells

- **Blocked set**: one blocked case per externally observable deny condition (not only the easiest violation).
- **Allowed set**: allowed cases proving legitimate operations are not collateral damage.
- **Bypass set**: the paths that open up when the environment varies, that is, every swallowed-exception path. A catch that falls through to "allow" is fail-open: make it deny, degrade visibly, or prove the swallowed case is genuinely outside enforcement scope.
- **Canonicalization/read edge cases**, derived from what the guard canonicalizes or reads. For the target path and cwd, cover not-yet-existing directories and at least one case where the raw path and the canonicalized path differ, e.g. under a symlinked root. When the guard reads VCS metadata/state, cover linked worktrees and detached or other edge-case ref states.

If a case cannot be exercised safely, record it as a safe-unavailable gap with its residual risk; do not skip it silently.

## Port/Mirror Parity

When the mechanism ports or mirrors an existing guard, the documented enforcement contract is the spec and the original's behavior is an input to the parity comparison. Diff condition-by-condition, record each divergence as intentional-divergence or legacy-bug-closed, and run the same matrix on both. Never silently inherit a bypass.

When the *test* (not the guard) is ported to a sibling stack, the corresponding obligation is to port the adversarial inputs themselves faithfully: see `test-code-authoring-patterns.md` §9.
