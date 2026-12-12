#!/usr/bin/env bash
# CCL merge guard runtime: split
# PreToolUse guard — merge-authorization hard gate (Bash tool only).
#
# WHY: merge authorization used to be prose-only (bootstrap 硬纪律 1 /
# worktree-isolation 合并执行协议). In a continuous commit→push→MR flow an
# agent can slide past the prose and auto-merge to main. This guard is the
# mechanical control at the firing moment: it DENIES merge-executing commands
# so the agent must stop at the pending-review MR. It complements
# guard-edit-isolation.sh (which guards edits; this guards landings).
#
# DENY set (best-effort string heuristic over the Bash tool's command):
#   - `glab mr merge ...`
#   - `gh pr merge ...`
#   - `glab api ... merge_requests/<id>/merge` (platform merge API)
#   - `git push` whose refspec targets the default branch (main/master,
#     incl. `HEAD:main`, `feat:main`, `:main`), or a bare `git push`/`push
#     origin`/`push origin HEAD` while the current branch IS the default
#   - `git merge ...` executed while the current branch IS the default
#     branch (merging INTO main locally). Carve-out: `git merge --ff-only
#     origin/<default>` on the default branch stays allowed (post-merge local
#     sync is sanctioned by product-rd-workflow).
# ALLOW (must not false-positive): push to non-default branches; local
# merge/rebase between dev branches; merging main INTO a feature branch;
# glab/gh view/create/list; quoted mentions (commit messages) are masked.
#
# RELEASE VALVE (user-directive — specs:
# specs/007-merge-gate-user-directive-valve/spec.md +
# specs/008-batch-merge-grant/spec.md): the prose contract says the USER's
# explicit merge directive ("合并"/"merge") IS the authorization.
# hooks/merge-authorization-prompt.sh (UserPromptSubmit) observes the
# harness-delivered human prompt and arms a session-scoped sentinel; at the
# would-deny moment this guard consumes it and ALLOWS platform merge shapes
# only (glab mr merge / gh pr merge / merge API / merge GraphQL). Two grant
# kinds:
#   `armed` / `armed <id>`  — ONE-SHOT (≤60 min), optionally bound to an
#                             MR/PR number ("merge !546").
#   `armed batch <N>`       — COUNTED batch (≤240 min from arming), armed by
#                             "批量合并 <N>": each platform merge consumes ONE
#                             unit; unbound by design (dependent-repo MRs do
#                             not exist yet when a dependency chain starts) —
#                             the duty to merge only the presented release
#                             plan stays prose (worktree-isolation 合并执行
#                             协议). Any new user prompt revokes the rest.
#   JSON target-goal     — 1–10 explicit PR/MR targets, ≤60 min from arming,
#                          repository + PR/MR bound, consumed one ID at a time;
#                          neutral prompts preserve, unknown prompts suspend.
# Direct default-branch advancement (git push main, git merge on main, …)
# is NEVER released by the valve — the sanctioned landing path is the MR.
# The sentinel is legitimately written only by the prompt hook; an agent
# forging it via Bash is deliberate circumvention, same declared
# out-of-scope class as the obfuscation exclusions below.
#
# Degrade semantics (per hooks/AGENTS.md):
#   - jq or git missing → visible warning, NOT enforced (do not brick Bash).
#   - Internal parse errors → fail-open (allow), same as the edit guard.
#   - The deny itself is fail-closed for the matched command shapes: an agent
#     cannot self-clear this gate. Release paths: the user's explicit merge
#     directive (valve above) or a human disabling the hook via /hooks.
#   - Valve failure modes (no session_id, unreadable/stale/foreign sentinel,
#     malformed grant/count, session lock unavailable) fall back to deny —
#     fail-closed.
# Enforcement is Claude-Code-hard only; hosts that ignore PreToolUse deny
# (e.g. Codex) get advisory coverage via bootstrap + worktree-isolation.
# NOT a security boundary: obfuscation (eval, subshell, interpreter -e,
# xargs) is out of scope — this catches the ROUTINE direct spellings.
# Also out of scope by the same declaration: branch names reaching push/merge
# through variable expansion or command substitution (`git push origin
# $BRANCH`, `$(echo main)`) — the guard cannot evaluate shell expansion and
# refusing every `$` token would over-block routine scripted feature pushes.
# `cd`/`git checkout`/`git switch` in EARLIER segments of the same command
# ARE tracked (they are routine spellings, not obfuscation).
# Redirections are stripped so routine plumbing (`… 2>&1 | tail`, `… >log`,
# `… main>/log` attached, `… origin main 2>&1` trailing) does not misparse (see
# the token-strip block below). Declared best-effort gaps in the SAME
# non-adversarial spirit — a cooperating developer never types these, each
# pinned by an allow-probe so a future tightening is a visible upgrade, and all
# PRE-EXISTING (the pre-redirection-fix guard allowed them too):
#   1. An `&`-bearing fd-dup redirect (`2>&1`, `1>&2`, `&>`) placed BEFORE the
#      complete refspec: the `tr … '&' …` segment split (unchanged by this fix)
#      tears the refspec off the command — `2>&1 git push main`,
#      `git push 2>&1 origin main`. (`git push origin main 2>&1`, redirect AFTER
#      the full refspec, is handled correctly.)
#   2. A digit-led redirect used as a command PREFIX that hides the command word
#      (`10>/log git push main`, `2>/dev/null git push main`).
#   3. Heredoc bodies (`<<EOF`… whose data lines are walked as commands).
# Raw HTTP merge REST coverage reuses the SAME normalized segment and release
# valve as glab/gh; it is not a second shell tokenizer or grant state machine.
# Routine direct `curl` PUT spellings (`-X`/`--request`, upload-file implicit
# PUT) and `wget --method PUT` are classified for exact GitLab v4 and GitHub
# REST merge paths on any non-empty HTTP(S) host. Query/fragment are removed;
# path case is preserved and percent escapes are not decoded. Header, body,
# output, referer, DoH, proxy, and user-agent values are not URL operands.
# An unrecognized option adjacent to a merge-shaped value is ambiguous and
# cannot consume a grant. Repeated curl request options follow curl's
# last-option-wins rule; conflicting wget methods, curl `--next` with a changed
# method, and multiple merge URLs deny without consuming a grant.
# Deliberate command construction remains out of scope with the general
# non-security-boundary declaration above: dynamic/eval/interpreter/xargs URLs,
# external curl/wget config, and encoded path or command obfuscation. The raw
# HTTP allow/deny probes in test_guard_merge_authorization.sh pin each boundary.

# Tokenization below uses unquoted word-splitting on purpose; disable
# pathname expansion so a `*` in the command cannot glob the filesystem.
set -f

input=$(cat)

if ! command -v jq >/dev/null 2>&1; then
  printf '{"systemMessage":"⚠️ merge-authorization guard degraded: jq not found; merge gate NOT enforced this session"}\n'
  exit 0
fi
if ! command -v git >/dev/null 2>&1; then
  printf '{"systemMessage":"⚠️ merge-authorization guard degraded: git not found; merge gate NOT enforced this session"}\n'
  exit 0
fi

# Resolve the installed hook once. Payload cwd and PATH do not choose modules.
merge_guard_directory() {
  local path="$1" target hops=0
  while [ -L "$path" ]; do
    hops=$((hops + 1))
    [ "$hops" -le 8 ] || return 1
    target=$(readlink "$path") || return 1
    case "$target" in
      /*) path="$target" ;;
      *) path="$(dirname "$path")/$target" ;;
    esac
  done
  [ -f "$path" ] || return 1
  CDPATH= cd -P -- "$(dirname "$path")" && pwd -P
}

if ! merge_guard_dir=$(merge_guard_directory "${BASH_SOURCE[0]}") || [ -z "$merge_guard_dir" ]; then
  printf '%s\n' 'merge-authorization guard: could not resolve hook directory; reinstall the hook runtime' >&2
  exit 2
fi
for merge_guard_part in merge-guard-scan.sh merge-guard-grant.sh; do
  merge_guard_file="$merge_guard_dir/$merge_guard_part"
  if [ -L "$merge_guard_file" ] || [ ! -f "$merge_guard_file" ] || [ ! -r "$merge_guard_file" ] \
      || [ ! -s "$merge_guard_file" ] || ! source "$merge_guard_file"; then
    printf 'merge-authorization guard: cannot load %s; reinstall the hook runtime\n' "$merge_guard_part" >&2
    exit 2
  fi
done
if ! declare -F merge_guard_scan ensure_base_git_context merge_guard_use_grant >/dev/null; then
  printf '%s\n' 'merge-authorization guard: incomplete hook runtime; reinstall the hook runtime' >&2
  exit 2
fi

# One jq call reads every field (jq start-up dominates this hook). Each value
# is what `$(jq -r '.x // empty')` gives, trailing newlines stripped. jq prints
# nothing, and the per-field reads below run as before, unless the payload is
# one JSON document whose fields are strings of at most 65,536 characters with
# no NUL and at most 16 trailing newlines. The length is checked first. Beyond
# those bounds, dropping NULs, trimming newlines or evaluating the quoted value
# costs more than linear time or memory, and a crafted payload could stall the
# hook past the host timeout, where it no longer blocks.
# The values land in hf_* variables, unset first so an inherited export of
# these names cannot pass them to children; cmd, cwd, sid and tpath are then
# assigned where the per-field reads assign them.
unset fields fields_read hf_cmd hf_cwd hf_sid hf_tpath
fields=$(printf '%s' "$input" | jq -rs '
  def trim_nl($n): if endswith("\n") then (if $n == 0 then null else .[:-1] | trim_nl($n - 1) end) else . end;
  select(length == 1) | .[0]
  | [(.tool_input.command // ""), (.cwd // ""), (.session_id // ""), (.transcript_path // "")]
  | select(all(.[]; type == "string" and length <= 65536
      and (split("\u0000") | length) < 2))
  | map(trim_nl(16)) | select(all(.[]; type == "string"))
  | "hf_cmd=\(.[0] | @sh) hf_cwd=\(.[1] | @sh) hf_sid=\(.[2] | @sh) hf_tpath=\(.[3] | @sh) fields_read=1"' 2>/dev/null)
fields_read=""
case "$fields" in *' fields_read=1') eval "$fields" ;; esac   # every value is @sh-quoted

if [ -n "$fields_read" ]; then cmd=$hf_cmd; else
  cmd=$(printf '%s' "$input" | jq -r '.tool_input.command // empty' 2>/dev/null)
fi
[ -z "$cmd" ] && exit 0
if [ -n "$fields_read" ]; then cwd=$hf_cwd; else
  cwd=$(printf '%s' "$input" | jq -r '.cwd // empty' 2>/dev/null)
fi
[ -n "$cwd" ] && [ -d "$cwd" ] || cwd=$(pwd)

# Release-valve sentinel (armed by hooks/merge-authorization-prompt.sh on an
# explicit user merge directive; consumed below on platform merge shapes —
# one-shot grants whole, batch grants one unit at a time). KEEP IN SYNC with
# that script's path derivation and lock protocol.
if [ -n "$fields_read" ]; then sid=$hf_sid; tpath=$hf_tpath; else
  sid=$(printf '%s' "$input" | jq -r '.session_id // empty' 2>/dev/null)
  tpath=$(printf '%s' "$input" | jq -r '.transcript_path // empty' 2>/dev/null)
fi
case "$sid" in */*|*..*) sid="" ;; esac   # session_id is a path component
sentinel=""; lock_dir=""
if [ -n "$sid" ]; then
  sentinel="${TMPDIR:-/tmp}/ccl-skills-merge-auth-$(id -u)/$sid"
  lock_dir="${TMPDIR:-/tmp}/ccl-skills-merge-auth-$(id -u)/$sid.lock"
fi

deny() {
  jq -nc --arg r "$1" \
    '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"deny",permissionDecisionReason:$r}}'
  exit 0
}

DENY_TEXT_MR="合并授权闸：该命令会合并 MR/PR，但本闸没有可核验的有效执行额度（可能缺失、过期、撤销或因未识别消息而暂停）。这不等于用户的目标授权不存在。先检查已有目标和宿主正常审批路径；没有可用路径时说明限制并请求最小放行，不得自行写哨兵或绕过。支持独立合并指令、批量合并 N，以及当前 origin 仓库的明确指令：完成并合并 PR #123 / 完成并合并 MR !123。任意发布目标及后续 PR 归属不由正则推断。"
DENY_TEXT_GOAL="合并授权闸：目标授权仅适用于原仓库和指定 PR/MR。请使用单条直接 gh pr merge / glab mr merge 命令，显式编号；gh 使用 --repo host/owner/repo，glab 使用 --repo https://host/namespace/repo。gh 指定 --merge/--squash/--rebase，glab 指定 --auto-merge=false --yes，可附完整 head SHA。其他参数、API、shell 组合或不同目标未核验，额度未消费。"
DENY_TEXT_GIT="合并授权闸：该命令会直接推进 main/默认分支（push/merge/pull 到默认分支）。该形态不适用用户回复\"合并\"的放行阀——落地必须走 MR 流程（push 功能分支 → MR → 用户授权后平台合并）；人工确需直推可经 /hooks 关闭本闸。"
# Same deny, accurate reason. This闸 reads the command TEXT, so a `-C`/--git-dir/
# --work-tree target written as a shell variable cannot be expanded here; the branch
# context then falls back to the cwd (fail-closed, because that unknown path may be
# the default checkout). Tell the caller how to make it decidable instead of letting
# them read it as "the gate is broken" — merging main INTO a feature worktree is
# explicitly allowed, it just has to be legible.
DENY_TEXT_GIT_UNRESOLVED="合并授权闸：命令用 -C/--git-dir/--work-tree 指向了另一个仓库，但目标路径写成了 shell 变量，本闸读的是命令文本、展开不了，因此无法确认它不是默认分支检出——按闭式失败处理。若这是「把 main 合进功能分支/worktree」（允许的形态），把目标写成**字面绝对路径**（git -C /abs/path/to/worktree merge origin/main），或直接 cd 进该 worktree 再执行；若确实要推进 main/默认分支，仍按 MR 流程走。"
DENY_TEXT_AUTO="合并授权闸：该命令会开启 auto-merge / merge-when-pipeline-succeeds / 排队合并，或用 --admin 绕过平台检查。即便用户已授权合并，执行也必须一次性立即合并且不绕过检查（如 glab mr merge <iid> --auto-merge=false --yes），不得转 auto-merge/排队/--admin（见 worktree-isolation 合并执行协议）；该形态不适用放行阀。"
DENY_TEXT_SPELL="合并授权闸：授权有效但命令拼写不满足一次性立即合并要求——glab 需显式 --auto-merge=false（pipeline 运行中裸 merge 会默认转 auto-merge），gh 需显式 --merge/--squash/--rebase 策略，merge REST API 需显式 -X PUT。授权未消费，按上述拼写改写命令直接重试即可（无需用户重新授权）。"
DENY_TEXT_TARGET="合并授权闸：用户授权指向了特定 MR/PR 编号，但该命令的合并对象与之不符或无法识别。授权未消费——请显式点名该编号（如 glab mr merge <授权编号> --auto-merge=false --yes）后重试；确需合并其他 MR 请让用户重新授权。"
DENY_TEXT_MULTI="合并授权闸：同一条命令内检测到多个平台合并调用。每条命令只放行一个合并——把命令拆开逐条执行（单个授权下每个合并由用户分别授权；批量授权下每条命令消费 1 个额度，无需用户再次回复）。"
DENY_TEXT_HELP="合并授权闸：命令带 -h/--help，只会打印帮助、不会合并，因此拒绝且不消费授权。查看帮助请用 glab help mr merge 或 gh help pr merge；正式合并时去掉帮助参数，用户已给的授权仍然有效。"
DENY_TEXT_AMBIGUOUS="合并授权闸：检测到原始 HTTP 客户端、变更 method 的选项和 merge endpoint，但 method、transfer 边界、目标或动作数无法可靠关联。授权未消费——请改写成单个 curl/wget、单个明确 PUT method 和单个 merge URL 后重试。"

merge_guard_scan

# A genuine default-branch advance outranks an unresolved target: if any segment is
# unambiguously advancing the default branch, say that, not "I could not tell".
if printf '%s\n' "$verdicts" | grep -q '^DENY_GIT$'; then
  deny "$DENY_TEXT_GIT"
fi
if printf '%s\n' "$verdicts" | grep -q '^DENY_GIT_UNRESOLVED$'; then
  deny "$DENY_TEXT_GIT_UNRESOLVED"
fi
if printf '%s\n' "$verdicts" | grep -q '^DENY_HELP$'; then
  deny "$DENY_TEXT_HELP"
fi
if printf '%s\n' "$verdicts" | grep -q '^DENY_AUTO'; then
  deny "$DENY_TEXT_AUTO"
fi
if printf '%s\n' "$verdicts" | grep -q '^DENY_HTTP_AMBIGUOUS'; then
  deny "$DENY_TEXT_AMBIGUOUS"
fi
# Exactly ONE platform merge per COMMAND: a compound command with several
# merge calls is denied whole (grant intact). Under a one-shot grant the
# split commands each need a fresh directive; under a batch grant each
# split command consumes one unit.
if [ "$(printf '%s\n' "$verdicts" | grep -c '^DENY_MR')" -gt 1 ]; then
  deny "$DENY_TEXT_MULTI"
fi
if printf '%s\n' "$verdicts" | grep -q '^DENY_MR'; then
  merge_guard_use_grant
fi

# Visible-degrade warning (allow still stands): the repo has an origin remote
# but its default branch could not be resolved, and this command touches
# push/merge — tell the session the gate is narrowed to main|master instead
# of silently half-enforcing. Non-push/merge commands stay quiet (no noise).
if printf '%s' "$masked" | grep -Eq '(^|[^[:alnum:]_-])git([^|;&]*[[:space:]])?(push|merge)([[:space:]]|$)'; then
  ensure_base_git_context
  if [ "$base_origin_exists" = 1 ] && [ -z "$base_default_branch" ]; then
    printf '{"systemMessage":"⚠️ merge-authorization guard: 无法解析该仓的默认分支（origin/HEAD 未设置）；本闸按 main/master/dev/develop/trunk 兜底判定，其余名字的默认分支可能漏拦。修复：git remote set-head origin -a"}\n'
  fi
fi

exit 0
