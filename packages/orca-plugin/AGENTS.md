# orca-plugin Agent Contract

The code of the Orca plugin. Orca installs the whole repository at the newest tag
`vX.Y.Z` as the plugin. Its manifest is `orca-plugin.json` in the repository root,
where Orca looks for it, and its `main` names `worker.mjs` here.

Rules:

- `worker.mjs` runs with the user's full access on every Claude Code launch. Any
  doubt or error must leave the launch unchanged. It must not write files or make
  network requests.
- Use only Node.js built-ins, in plain JavaScript that needs no build step.
- `worker.mjs` finds the plugin folder from its own path. If it moves, change that
  path and `main` together.
- `version` in `orca-plugin.json` is the version of the npm package: Orca reads it
  from the tagged commit. `scripts/check-release-version.py` compares them. Do not
  set `publisher`; Orca derives it from the repository owner.
- A new capability or hook makes Orca ask every user for approval again. Add one
  only when a feature needs it, and say so in the release notes.
- Keep `README.md` in step with what the worker covers and reads.

Validation:

- `node --test test/orca-plugin.test.mjs` from `packages/ccl-skills-npm/`
- `python3 scripts/check-release-version.py .` from the repository root
- `orca plugin inspect <folder>` on a copy of the commit, when Orca is installed
