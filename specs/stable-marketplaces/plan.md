# Host marketplaces and scheduled updates

Baseline d43d40cf. The release workflow supplies a verified npm package. The
two Git catalogues select Claude Code and Codex plugin sources. OpenCode can
also follow a native Git package, Antigravity can use a Google listing, and
dsh supports custom plugin indexes for optional Skills. A Git catalogue update cannot refresh these npm
installations. Git channel activation follows docs/npm-release.md separately.

## Design and acceptance

Extend the macOS launchd runner that already refreshes OpenCode. Keep the
existing opt-in command and one job per host. Installation, Git pins, the
Codex default and the 24-hour interval stay unchanged. A separate downloader
or marketplace would duplicate the npm package and its ownership checks.

1. The CLI accepts antigravity and dsh for enable, status and disable. Use
   the public agy executable and the default dsh profile. Refuse custom dsh
   locations or discovery settings instead of silently choosing another
   profile. A missing or unsupported host must never register a job.
2. Each job uses the existing private npm prefix and one package per run.
   Require a healthy installation from the npm adapter before registration
   and before writing. Reuse the adapter's lock, conflict checks and recovery.
   Compare the structured source and version from doctor after updating.
   Do not adopt a Git install, overwrite edits or downgrade. A failed or
   interrupted run must remain visible through status. Disable fences future
   writes and unloads only this job.
3. Treat host, profile paths, receipts and package metadata as untrusted.
   A misdirected job could replace another installation. Bind the host to
   its local profile, job label and verified receipt. Reject an unrelated
   package identity or changed source. Never log child output or profile data.

## Verification

Use the TypeScript CLI and existing Node test runner. For point 1 check
help, invalid arguments and JSON in a plain terminal and a pipe. Keep exit
4 on Linux, exit 2 for usage errors and Codex as the default. For points
2–3 run the real CLI in temporary homes with fake launchctl, npm and host
commands. Check the exact receipt, installed assets, repeated runs, drift,
failure logs and independent disable. Run npm test, pack verification,
host smoke and make test. CI checks the PR separately. Verify live launchd
registration on macOS before claiming platform validation. A real release
also needs registry, asset and stable commit readback.

## Native plugin sources

Keep the existing Claude Code and Codex Git source switch atomic. OpenCode
tracks its Git plugin ref directly. Antigravity accepts a GitHub Release
catalogue for validation, but agy 1.5.30 resolves an install URL as a Git
repository path. Test the HTTPS catalogue with a local release fixture,
including redirects and a wrong checksum. Document both host commands.

For dsh, publish a format 1 index in the existing npm package. Serve it
through a direct HTTPS file URL at the latest dist-tag. Use the release
commit time for the index timestamp and the package version for the exact
npm target. The host owns user confirmation, install, refresh and removal.
A Cordis bundle registers a read-only provider for the packaged skill
directories. Use bundled priority, read bodies on demand and resolve only
known names. A forged locator must never select another file. No hooks,
profile writes, new dependencies or automatic adoption of filesystem copies.

Verify the package entry, index and complete skill list, body identity and
invalid lookups with Node tests and a temporary real dsh registry. Check
the tarball, installation and reload in an isolated profile. Reuse the host
plugin and validation diagnostics. No background polling is added. Check
the deployed index and GitHub URLs separately after publication. Leave
stable inactive until its first matching release and protection are verified.
