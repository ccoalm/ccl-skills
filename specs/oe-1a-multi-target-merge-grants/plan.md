# Batch 1a (`OE-1.3`): one merge authorization for several PRs

**Status:** implemented and verified, later replaced. Since 2026-12-19 an authorization is registered for the whole session; see [the plan for that change](../session-merge-grants/plan.md). The rest of this page describes the earlier design. Baseline `main` `82855f45`. This is batch 1a of `specs/oss-evolution-plan/plan.md`. Change type: `gate implementation`. Risk labels: `shared-gate`, `permission-access`, `write-finality`, `security-review`.

## Problem

Two hooks, `hooks/merge-authorization-prompt.sh` and `hooks/guard-merge-authorization.sh`, refuse platform merges (`gh pr merge`, `glab mr merge`) and direct pushes to the default branch unless the user has clearly asked for a merge. There were three kinds of authorization:

1. **Single** (`合并`, `merge !123`): allows one merge. Any later user message clears it, including `status`, `continue` and a notification from a background task.
2. **Counted batch** (`批量合并 N`, `batch merge N`): bound to no repository or number, and cleared by any later message too.
3. **Bound to a target**, `target-goal` (`完成并合并 PR #123`, `finish and merge PR #123`): bound to the current `origin` repository, its CLI (`gh` or `glab`) and a closed set of arguments that merge immediately. For 60 minutes neutral messages such as `continue` and `status` do not affect it, an unknown message pauses it (`continue` cannot resume it), and `stop` or `停止` revokes it. It could hold **only one number**.

To arm is to register an authorization. The hooks store it in a file per session, the sentinel.

A maintainer who had reviewed several PRs in one repository, such as a stack or a split batch of 2 to 10, had to authorize again after each merge or fall back to `批量合并 N`, which is bound to neither repository nor number.

## What changed

`target-goal` now holds **1 to 10 distinct numbers**. Short everyday instructions work, and the words `PR` and `MR` no longer decide between `gh` and `glab`. Plain `合并` / `merge`, the single `merge !123` and the counted `批量合并 N` behave as before.

**`hooks/merge-authorization-prompt.sh`, which reads the instruction**

- Two kinds of one-line instruction create a `target-goal`. `PR`, `PRs`, `MR` and `MRs` are optional in both, so the user need not think about GitHub or GitLab:
  - Short, with 2 to 10 distinct numbers: `合并 101 102`, `合并 #101 #102`, `合并 101、102`, `merge 101, 102`, `merge !101 !102`, `land 101 102`. A short instruction with one number, such as `合并 546` or `merge !546`, still arms the single kind, stored as `armed 546`, and the merge command needs no `--repo`.
  - Full, with 1 to 10 distinct numbers: `完成并合并 123`, `完成并合并 PR #123 #124`, `finish and merge 123, 124`.
- Numbers may be separated by whitespace, `,`, `，`, `、`, `和` or `and`, and full-width digits are normalized. The result is the same under `LC_ALL=C` and UTF-8.
- With whitespace only, either every number has a `#` or `!` in front or none has. Mixed input such as `#12 3` or `12 #3` is refused as a typing error.
- After a half-width comma without a space, the next number needs a `[!#]` prefix, so a thousands separator (`#1,234`, `12,345`) is not split into two numbers.
- One number still writes `{kind:"target-goal",state:"active",id,repo,family}`, byte-identical to before and with the same 2 `jq` calls. 2 to 10 numbers write `{kind:"target-goal",state:"active",ids:[...],repo,family}`.
- More than 10 numbers, or a repeated one, arms nothing. The existing logic still runs: it clears a counted or single authorization and pauses an existing `target-goal`.

**`hooks/merge-guard-grant.sh`, the part of `hooks/guard-merge-authorization.sh` that uses up the authorization**

- The condition for taking the lock changed from `[ -f "$sentinel" ]`, tested outside the lock, to `[ -d "$_adir" ]`. Before, a concurrent request could find no sentinel file while another process was between `mv sentinel -> used` and `mv rearm -> sentinel`, and was wrongly refused. The lock still waits 1 second and refuses on timeout.
- Under the session lock it refuses a symlinked sentinel. One `jq -rs` call checks that only one of `.id` and `.ids` is present, that there are `1..10` distinct numbers matching `\A[1-9][0-9]{0,5}\z`, and that `.repo` as a whole (`\A` to `\z`) is a literal path: a host followed by at least two more parts, such as `host/owner/repo`.
- `verify_goal_command` checks the arguments that belong to the command actually used, `gh pr merge` or `glab mr merge`: the closed set for an immediate merge, an explicit `--repo` (`host/owner/repo` for `gh`, `https://host/namespace/repo` for `glab`), and that the number is authorized. Leaving out `MR`, or writing `PR`, in a GitLab repository is no longer a reason to refuse. Another repository or host, arguments of the other CLI, or another tool or API is still refused with `DENY_TEXT_GOAL` before any number is used up, and the remaining numbers stay.
- An allowed merge removes its number atomically under the session lock. `touch -r` keeps the original arming time, so using a number does not extend the 60 minutes. The sentinel is deleted once it is empty.
- The revocation epoch is checked before and after (`epoch_is_current`). If a stop or an unknown message arrives in between, the current command is refused and all remaining numbers are revoked. If writing back fails halfway, the remaining numbers are cleared and `systemMessage` says so.

**Documents:** `skills/worktree-isolation/references/hook-authorization.md`, the header of `hooks/guard-merge-authorization.sh` and `hooks/AGENTS.md`.

## What did not change

- Any new message still clears single and counted authorizations, and a `<task-notification>` still counts as an ordinary message (`specs/157-merge-grant-consumption/plan.md`).
- `--delete-branch` and `--remove-source-branch` stay refused. A failed merge command does not give its number back. `--ff-only` into the default branch allows only the literal `origin/<default>`. `-h/--help` is refused before any number is used up. See sections 5 and 8 of `specs/oss-evolution-plan/plan.md`.
- Writing the sentinel file directly under the same UID, or rewriting a local tracking ref with `git update-ref`, still counts as deliberate bypass, which `hooks/guard-merge-authorization.sh` declares outside its protection.

## Rejected

- **Storing one number as `ids: ["42"]` too.** It breaks the byte-for-byte comparison with the baseline sentinel in `hooks/test_hook_remaining_field_reads.py`, and an existing single-number sentinel would not survive the upgrade.
- **Reading the list outside the lock and locking only the write.** When two requests use different numbers at once, such as `124` and `125`, the later write would put back a number that had already been used.
- **Dropping repeated numbers silently.** `#123 #123` is often a mistyped `#123 #124`; refusing it shows the mistake.

## Acceptance cases

| Case | Input and scenario | Expected | Suite |
| --- | --- | --- | --- |
| `TC-PROMPT-MULTI` | 2–10 distinct numbers in the short form (`合并 123 124`, `merge !123 !124`) and the full form (`PR`/`MR` optional, `LC_ALL=C`). Controls that stay as they were: `合并`, `merge`, `merge !546`, `批量合并 N`. Refused: 11 numbers, repeats, `#12 3` and `12 #3`, the thousands separator in `#1,234`, leading zeros, ranges, free text | Valid lists write `.ids`. Single and counted forms keep their format. Invalid input arms nothing, and clears or pauses the previous authorization | `hooks/test_merge_authorization_prompt.sh` |
| `TC-SEC-01` | After `批量合并 3`, a notification arrives with `<summary>先别合并</summary>`. With `123` and `124` authorized: allow `123`, replay `123`, request the unauthorized `125`, then make a valid request for `124` | The counted authorization is cleared. The replay and `125` are refused and `124` is kept. `124` is allowed once, and the sentinel is deleted | `hooks/test_merge_authorization_prompt.sh`, `hooks/test_guard_merge_authorization.sh` |
| `TC-1A-EDGE-01` | With `123` and `124` authorized and `123` used, try `124` with another repository, another host, arguments mixed between the CLIs, `gh api`, `curl -X PUT`, `--delete-branch` and a `;` chain. Also: `glab mr merge` works in a matching `origin` when the user left out `MR` or wrote `PR` | All out-of-bounds commands are refused and do not use up `124`. The valid command for `124` is then allowed once and the sentinel deleted. In a matching `origin`, the closed `gh` and `glab` commands both work | `hooks/test_guard_merge_authorization.sh` |
| `TC-SEC-02` | After some of the numbers are used: `mtime` is not refreshed and the rest still expires after 60 minutes. While `124` is being used, inside the `mv` window, `停止` or an unknown message arrives. Two requests use `124` at the same time | After expiry the remaining numbers are refused. The interleaved revocation refuses the current command and revokes the remaining `125`. Of two requests for the same number one is allowed, and `125` is kept | `hooks/test_guard_merge_authorization.sh` |
| `TC-1A-EDGE-02` | With `123`, `124` and `125` authorized, a double handshake with `touch` and `find` makes request 2 arrive exactly while request 1 holds the lock and writes back. The overlap (`<= 500 ms`) stays within the 1-second lock wait, so `124` and `125` are used at the same time | Both are allowed and both removals are kept: only `123` is left, and replays of `124` and `125` are refused | `hooks/test_guard_merge_authorization.sh` |
| `TC-SEC-03` | While several numbers are authorized: `git merge --ff-only <40-digit SHA>` into the default branch; a merge command with `-h` or `--help` | Refused before any number is used up, and the authorization keeps all its numbers | `hooks/test_guard_merge_authorization.sh` |
