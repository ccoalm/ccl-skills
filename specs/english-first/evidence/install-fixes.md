# Fixes for the two install problems

Every run below used a temporary home folder, `DISABLE_TELEMETRY=1`, Linux, Claude Code 2.1.354 and the installed Codex, OpenCode and Antigravity command lines. "0.27.0" is the published package. "Fixed" is this branch, packed with `npm pack` and installed from that file.

## Causes

**Uninstall.** The installer limited the Claude Code marketplace removal to user scope. Claude Code then keeps the registration while the project in the working directory still declares the marketplace. In the home directory, the project settings and the user settings are the same file.

| Working directory of the removal | Registration afterwards |
| --- | --- |
| Home directory | Kept |
| A project that also declares the marketplace | Kept |
| A folder inside home, with and without a Git repository in home | Removed |
| A folder outside home | Removed |

The user settings no longer declare the marketplace after such a run, so repeating the uninstall failed as well: `Marketplace 'ccl-skills-npm' is not declared in user settings`.

**Install.** The first suspicion was that our own copy step applies the umask. It does not: a package unpacked under `022` installs under `0077`. npm applies the umask when it unpacks the package, and the installer compared those modes with the release. OpenCode recorded them instead, reported `installed`, and then refused its own record in `doctor`, `update` and `uninstall`.

| Umask during `npm install` | Modes in the package folder | 0.27.0 |
| --- | --- | --- |
| `022` | 644, 755 | Installs |
| `002` | 664, 775 | Claude Code, Codex and Antigravity refuse; OpenCode gets stuck |
| `027` | 640, 750 | Same |
| `077` | 600, 700 | Same |

## Changes

- The marketplace removal covers every scope and runs in the installer's own folder. It clears a registration that an earlier uninstall left behind, and it does not edit the settings of the project the user is in.
- Claude Code, Codex and Antigravity install from a copy. A mode that a umask explains is set to the release's mode there; any other mode is left alone. The check of names, content and modes then runs on that copy and is unchanged, so it still refuses a hook that lost its executable bit, a document made executable and a world-writable file. That last case includes a package unpacked under umask `000`.
- OpenCode records the release's mode and refuses a source file whose mode no umask explains. For a checkout given by the user there is no release to compare with, so the executable bit decides between 644 and 755. It also accepts records with the modes a umask can produce, so installs made by 0.27.0 can be updated and removed. A file whose mode differs from the record still counts as changed.

## Tests that failed first

Run on the old source with the new tests: 18 new cases failed, with the messages users see. All pass on the fixed source. The review below added cases that failed on the first version of the fix.

| Test file | Failed before | Cases |
| --- | --- | --- |
| `host-adapters.test.mjs` | 12 | Uninstall from home; leftover registration; removal outside the caller's project; Claude Code and OpenCode under three umasks; OpenCode records from three umasks |
| `antigravity.test.mjs` | 3 | Three umasks |
| `operations.test.mjs` | 3 | Codex under three umasks |

Three more cases passed before and after. They guard what must stay strict: changed content is refused for Claude Code; changed, extra, missing and linked files are refused for Antigravity; OpenCode refuses a recorded mode that no umask can produce.

## Real runs

| Run | 0.27.0 | Fixed |
| --- | --- | --- |
| Install, doctor, uninstall from home, umask `022` | Uninstall: `partial`, marketplace left | All four tools removed, no marketplace left |
| The same from home, umask `077` | Install refused, OpenCode stuck | All four tools installed and removed |
| The same from another folder, umask `002` and `027` | Install refused, OpenCode stuck | All four tools installed and removed |
| Uninstall after 0.27.0 left the marketplace behind | `safety-refusal` | `uninstalled` |
| Update, then uninstall, after 0.27.0 left OpenCode stuck | `safety-refusal` | `updated`, `healthy`, removed |
| Update from 0.26.0 in home, new package unpacked under `077` | Claude Code, Codex and Antigravity stay on 0.26.0, OpenCode gets stuck | All four tools updated, then removed |

`install` and `doctor` still exit with 3 in these runs because Codex waits for the user to approve its hooks. The runs cover Linux only, not macOS, and stop at the plugin state each tool reports: none of them opens a session.

The workarounds in the docs were run on 0.27.0. With OpenCode stuck, `ccl-skills update --yes` stops with `safety-refusal`, so the new package has to be installed with npm first. Removing the marketplace by hand works before the uninstall and after its error. Setting the umask works only before the first install: once that has failed, OpenCode stays stuck until the update.

## Independent review

The review runner tried Codex first, which exited after two seconds without an answer, and then used Gemini. [install-fixes-review.json](install-fixes-review.json), [install-fixes-challenge.json](install-fixes-challenge.json) and [install-fixes-delta-review.json](install-fixes-delta-review.json) hold the full results.

| Pass | Finding | Result |
| --- | --- | --- |
| Review | The OpenCode record check accepted numbers beyond 32 bits, and modes where only the group can execute | Fixed; the new values failed first |
| Review | Setting every mode from the release hid changes that no umask explains | Fixed; seven new cases for Claude Code, Codex and Antigravity failed first |
| Review | The docs told users with a stuck OpenCode install to update, but 0.27.0 cannot update itself in that state | Confirmed on 0.27.0; the docs give the order that works |
| Challenge | OpenCode still corrected modes that no umask explains, while the other three refused them | Fixed; four new cases failed first |
| Review of the last fix | OpenCode installs a file that the package contains but the release does not list | Not changed here. The published 0.27.0 does the same: a file added to its package folder was installed. OpenCode has never compared the package with the release list, so closing this is a separate change |
