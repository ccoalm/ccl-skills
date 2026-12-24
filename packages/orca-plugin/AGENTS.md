# orca-plugin Agent Contract

Source of the Orca plugin. `../ccl-skills-npm/scripts/orca-plugin.mjs` combines it
with the skills and hooks and publishes the result as the `vX.Y.Z` tag, which the
Orca plugin directory lists.

Rules:

- `worker.mjs` runs with the user's full access on every Claude Code launch. Any
  doubt or error must leave the launch unchanged. It must not write files or make
  network requests.
- Use only Node.js built-ins, in plain JavaScript that needs no build step.
- Keep `version` out of `orca-plugin.json`: the release adds it. Do not set
  `publisher`; Orca derives it from the repository owner.
- A new capability or hook makes Orca ask every user for approval again. Add one
  only when a feature needs it, and say so in the release notes.
- Keep `README.md` in step with what the worker covers and reads.

Validation:

- `node --test test/orca-plugin.test.mjs` from `packages/ccl-skills-npm/`
- `orca plugin inspect <folder>` on a built tree, when Orca is installed
