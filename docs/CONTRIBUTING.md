# Contributing

Contributions must preserve skill routing, safety boundaries, and deterministic validation. Start with [AGENTS.md](../AGENTS.md); a nearer `AGENTS.md` may add rules for the path you change.

## Prepare an isolated checkout

Do not edit the primary `main` checkout. Create a dedicated branch and worktree:

```bash
git fetch origin
git worktree add ../ccl-skills-my-change -b my-change origin/main
cd ../ccl-skills-my-change
```

Confirm the checkout before editing:

```bash
git branch --show-current
git status --short
```

## Choose the owning workflow

- Change a skill rule, trigger, route, validator, or reusable workflow through `skill-extraction-workflow`.
- Change a product or engineering delivery process through `product-rd-workflow`.
- Diagnose a failing test or defect through `defect-diagnosis` before implementing a fix.
- Finalize reader-facing prose with `tighten-doc` after the substantive owner has settled the content.

Read the owning `SKILL.md` and only the references required for the change.

## Write in English

Follow the English rule and its exceptions in [AGENTS.md](../AGENTS.md) ("Rules for changes").

## Keep shared skills portable

- Do not add credentials, private hostnames, local absolute paths, customer data, or organization-specific examples.
- Keep triggers, routing, hard rules, and stable reference links in `SKILL.md`.
- Put long checklists, examples, and implementation detail in `references/`.
- Treat description, trigger, skip, and redirect edits as routing changes, not wording-only edits.
- Add an `AGENTS.md` to each source directory covered by the repository contract.
- Do not add `version` to `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json` or `.antigravity-plugin/plugin.json`.

## Preserve behavioral evidence

A non-wording shared-skill change needs reviewable evidence. Record the expected behavior, the observed baseline, the changed path, and the verification command in the source register or the artifact required by the owning workflow.

Use one of these terminal states:

- `RED-baseline`: behavior, routing, validation, or acceptance changed and the original failure is reproducible.
- `semantic-control`: a reviewer confirmed that a mechanical refactor preserves behavior.
- `not-applicable: docs-only`: only reader-facing documentation changed; no executable skill, reference, validator, template, hook, or installer behavior changed.

Do not store private provenance in the distributed repository. Keep restricted source details in an access-controlled task artifact.

## Validate the change

Install the declared Python test dependencies once in your development
environment:

```bash
python3 -m pip install -r requirements-test.txt
```

Before pushing, commit and run the checks your change affects:

```bash
CCL_SKILL_BASE_REF=origin/main make test-affected
```

It always runs `check-ccl-skills.sh`, the shared Git text gate, and the `AGENTS.md` coverage gate, then picks the remaining checks and suites from the changed paths. Put `test-affected-plan` in the same command to preview them. Suites it reports as skipped or does not select run in CI; run one locally when you changed that suite or the script it tests. CI cannot cover a suite it does not run: `test-affected` selects the public-data recipe suite of `multi-perspective-research` itself, but skips `scripts/verify-sandbox/` by default, so after changing that run `make test-verify-sandbox` locally (needs Docker). After a fix, rerun only what the fix affects. When CI fails, reproduce the failing suite alone. Every CI check must pass before merge.

`make test` runs everything CI splits into the jobs below. Use it when CI is unavailable or a change is too broad for a narrower selection:

| Lane | What it runs | CI job |
| --- | --- | --- |
| `make test-repo-gates` | `check-ccl-skills.sh`, strict `check-evidence-card-leak.sh --self-test`, agent-contract coverage, markdown-link, spec-reference, release-version, public-sanitization, and repo-hygiene checks, parallel hook/script/Python suites, `pytest`, and `eval` unittest modules | `repository-gates` |
| `make test-regressions-fast` | the fast regression lane | `regression-fast` |
| `make test-code-review` | the `code-review` regression family and the abort-leak probes | `code-review-regressions-1/2`, `code-review-abort-leak-1/2` |

Some CI checks are outside `make test`:

- `regression-heavy` runs `test_check_ccl_regressions.sh --heavy-only`.
- `repository-gates` also runs `check-skill-count.py` and, on pull requests touching `skills/` or `hooks/`, `check_review_evidence_present.py`. Run the second one locally after fetching the target branch.
- `npm-packages` runs `npm ci`, `npm test`, and `npm run test:pack` in `packages/ccl-skills-npm`.

When you change the unified npm package, also run:

```bash
npm --prefix packages/ccl-skills-npm ci
npm --prefix packages/ccl-skills-npm test
npm --prefix packages/ccl-skills-npm run test:pack
(cd packages/ccl-skills-npm && node scripts/build-plugin-assets.mjs)
```

Install the optional local pre-push hook for an extra check before pushing:

```bash
git config core.hooksPath .githooks
```

GitHub Actions reruns the repository and package checks. Branch protection and required reviews remain repository-administration settings; the workflow file alone cannot enforce them.

Release maintainers must follow the [npm and plugin release runbook](npm-release.md). An explicit request to publish this release, or a release-scoped item in a user-approved delivery plan, covers patch preparation and the necessary commit, push, PR, merge, tag and established publication workflow. Complete verification without requesting each permission again. A general mention of a future release does not authorize publication or a version bump; preparation-only, stop and scope constraints prevail. Permission/protection changes and destructive registry operations remain separately scoped.

## Submit a focused change

- Keep unrelated edits out of the branch.
- Explain the user-visible behavior and validation evidence in the pull request.
- Link findings to exact files or commands.
- State skipped checks and unresolved risks explicitly.
- Do not publish npm packages, create releases, or change protected settings as part of an ordinary code change.
