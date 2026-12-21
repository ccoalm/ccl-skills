# Let worktree self-cleanup pass a Claude session that loaded context-mode

## Problem

In an Orca Claude Code session, `worktree-self-cleanup.sh <worktree>` always refuses with "another process uses the tree or terminal" when the context-mode plugin is loaded.

Reproduced on `main` at d2c522df from a live Claude session. `own_processes()` allows the ancestor chain plus helpers that `tool_transport()` accepts. Claude's context-mode runs as:

```
claude
└─ node <plugins>/cache/context-mode/context-mode/<ver>/start.mjs   stdin=socket, cwd=<ver> directory
   └─ bun  <same start.mjs>                                          stdin=socket, cwd=<ver> directory
```

`tool_transport(node, claude)` and `tool_transport(bun, node)` both return `False`. The pipe-stdin rules (`--mcp`, `codex-code-mode-host`, Codex `node ./server.mjs --agent`) and the socket-stdin CodeGraph watchdog rule do not cover this shape.

The same machine was also audited: 12 Claude sessions and 1 Codex session. Every other helper process is already allowed. Only this shape is refused, and the `bun` child is refused with it.

The refusal does not name the process, so a new helper shape is hard to tell apart from a real occupant.

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Stop the self-cleanup gate from refusing every Claude session that loaded context-mode, and make the next unrecognized helper shape show up in the refusal text. |
| Scope | `skills/worktree-isolation/scripts/orca_cleanup.py` and its tests. No skill prose, routing surface or other helper shape. Not an iterative program, so no watermark applies. |
| Depth | Generator/tooling change to a deterministic script. |
| Result classification | Failure. Observed first-hand: `tool_transport()` returns `False` for both context-mode processes in a live Claude session. |
| Matching analysis | Immediate cause: the allow list never covered Claude's socket-stdin launch of context-mode. It covered only Codex's pipe-stdin `server.mjs --agent`. Contributing cause: the refusal does not name the process, so the gap looked like a real occupant. Prevention: an exact rule, tests that fail if any single predicate is dropped, and named refusals. |
| Failure mode / success boundary | A rule that is too loose would let a real occupant through, and the tree could be deleted under it. A rule that is too tight breaks again on a plugin layout change, but then the named refusal shows why. |
| Lifecycle impact | Implementation, debugging and testing. No product intent, design or launch change. A release ships it to installed hosts. |
| Evidence plan | Produced artifact: the live `/proc` shapes of this session's helpers. Also the audit of the other running sessions from the dispatch message, and the existing rules and tests in the script. |
| Completion standard | RED then GREEN unit tests, including the predicate mutation walk. Live `tool_transport()` returns `True` on this session's helpers. `make test`, the evidence gate and the shared Git surface gate pass. Review and challenge are recorded under `evidence/`. |

## Implementation boundary

- Baseline: this plan, on the unmerged branch `ccoalm/fix-cleanup-context-mode`.
- Implementation owner: `python-service-dev` (loaded). Diagnosis: `defect-diagnosis`. Tests: `testing-strategy`.
- Delegation: `local`, a single linear change to one file and its test.
- Visible surface: no, apart from the refusal text on stderr and in the log.
- Test-case-first: the cases in the matrix below are written and run RED before the code changes.

## Classification

- Artifact: `gate implementation`. The change alters the allow verdict of the shared cleanup gate and the wording of its two refusals.
- Risk tags (feature-risk-router):
  - `shared-gate`: every host's self-cleanup verdict.
  - `write-finality`: the verdict gates worktree and branch deletion.
  - `security-review`, change-triggered arm: the refusal now writes argv to stderr and to the cleanup log.
  - `permission-access`, `api-contract`, `money-quota`, `data-migration`: not applicable.
- Release: a shared gate verdict changes on every host, so per `docs/npm-release.md` this takes the next minor version.

## Scope

1. `tool_transport()` gets one more socket-stdin rule. All of these must hold:
   - exe basename is `node` or `bun`;
   - argv is exactly `[argv0, script]`;
   - `script` is absolute;
   - the script's name is `start.mjs`;
   - the script path's last components are literally `plugins/cache/context-mode/context-mode/<ver>/start.mjs`, and no component is `..` (otherwise `..` could stand in for `<ver>`);
   - the resolved cwd equals the script's resolved directory;
   - that cwd is not the tree being removed and is not inside it, because a copy of the layout inside the tree is a user of the tree.

   The `bun` child passes through the existing `own_processes()` loop, because its parent `node` is already allowed. No other rule changes.
2. Both refusals, in `own_processes()` and `Cleanup.check_processes()`, list the processes that were not allowed. Each entry gives the pid, the exe basename and only `argv[0]` and `argv[1]`, each cut to 80 characters. URI credentials (`scheme://user:pass@`) become `scheme://***@`. Non-printable characters become `?`, so argv cannot inject log lines. The list stops at 5 entries, followed by `+N more`. A process that exits before it is described shows as `<pid> (gone)`. Environment, cwd and later arguments are never printed.

Out of scope: any other helper shape, and the Orca/terminal checks.

## Security four questions

1. Caller-controlled inputs: any same-uid process controls its own argv, cwd and exe name. The `occupants()` uid filter is unchanged.
2. If forged: a same-uid process could mimic the shape. To be allowed it must also be a child of the session's ancestor chain (`parent in allowed`), and its cwd is the plugin directory, not the tree. A mimic that is the session's own child already runs with the session's authority, and the existing checks still verify the tree's files, Git state and terminal. Blast radius: the same as the existing Codex context-mode rule.
3. Trust root: `/proc` as read by the cleanup process (kernel-reported exe, cwd, parent), not anything the process asserts about itself.
4. Negative cases: listed in the matrix below.

The diagnostic sink, argv in the log: only `argv[0..1]` is printed, truncated. Tokens that follow flags (`argv[2:]`) are never printed. The log lives in the local Git common directory.

## Acceptance matrix (decision table)

`tool_transport(pid, parent)` for a socket-stdin process (`T` = allowed):

| exe | argv | script path | cwd | Verdict |
| --- | --- | --- | --- | --- |
| node | `[node, <plugin>/start.mjs]` | plugin layout | = script dir | T |
| bun (parent: allowed node) | same | plugin layout | = script dir | T |
| other name (e.g. `deno`) | same | plugin layout | = script dir | F |
| node | same | not under `plugins/cache/context-mode/context-mode/` | = script dir | F |
| node | `[node, <plugin>/server.mjs]` | plugin layout | = script dir | F |
| node | same | plugin layout | elsewhere | F |
| node | `[node, <plugin>/start.mjs, --x]` | plugin layout | = script dir | F |
| node | relative path to the plugin script | plugin layout | = script dir | F |
| node | `[node, <plugins>/cache/context-mode/context-mode/../start.mjs]` | `..` as version | = resolved script dir | F |
| any, stdin closed | any | any | any | F (no exception) |
| node | same | plugin layout inside the tree being removed | = script dir | F |
| node, pipe stdin | same | plugin layout | = script dir | F |

`own_processes()`:

| Pane processes | Verdict |
| --- | --- |
| ancestors + context-mode node + its bun child | allowed |
| ancestors + context-mode node + an unrelated socket-stdin node | refused, message names the unrelated pid, exe and argv[0..1], and nothing from argv[2:] |
| ancestors + a child with stdin closed | refused, message names it (before: an unexplained preflight failure) |

`Cleanup.check_processes()`: a new occupant after scheduling is refused, and the message names its pid.

Sensitivity: an in-suite mutation walk replaces each predicate of the new rule with `True` and asserts that the matching negative row flips to allowed.

## Test and register coverage

| Layer | Decision | Command |
| --- | --- | --- |
| unit | add | `python3 skills/worktree-isolation/scripts/test_orca_cleanup.py` (new `Transport` cases, with real `/proc` processes from renamed shell copies) |
| integration | run | existing `Cleanup` probes in the same file, plus `bash skills/worktree-isolation/scripts/test_worktree_self_cleanup.sh` |
| host smoke | run | `tool_transport()` against the live Claude context-mode processes, before and after |
| E2E | not applicable | a real cleanup would close the active session's pane |

## Status sync and review

- Status sync target: this plan and `evidence/validation.md`; the release notes ship in this round.
- Review/challenge gate: code-review review, then a challenge on the fixed candidate, then at most one batched delta pass. All of these run before push. Results go under `evidence/`.
