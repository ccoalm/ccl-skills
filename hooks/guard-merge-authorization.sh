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
# SESSION GRANTS: the user's own words authorize a merge, and the agent registers
# them with `ccl-merge-grant add --project host/owner/repo <scope> --quote '<words>'`.
# That is a command shape, not a program: merge-guard-grant.py answers it here and
# the deny text carries the result, so nothing runs. It checks the quote against
# what merge-authorization-prompt.sh recorded, then a platform merge shape (glab mr
# merge / gh pr merge) whose repository and number a grant covers is released. The
# grant lasts for the session until revoked; ordinary messages do not affect it.
# Direct default-branch advancement (git push main, git merge on main, …)
# is NEVER released by a grant — the sanctioned landing path is the MR.
# The timeline is legitimately written only by these hooks; an agent forging
# it via Bash is deliberate circumvention, same declared out-of-scope class
# as the obfuscation exclusions below.
#
# Degrade semantics (per hooks/AGENTS.md):
#   - jq or git missing → visible warning, NOT enforced (do not brick Bash).
#   - Internal parse errors → fail-open (allow), same as the edit guard.
#   - The deny itself is fail-closed for the matched command shapes: an agent
#     cannot self-clear this gate. Release paths: a registered grant (above)
#     or a human disabling the hook via /hooks.
#   - No session_id, no python3, an unreadable or foreign timeline, or a failed
#     branch lookup falls back to deny — fail-closed.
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
# Raw HTTP merge REST coverage reuses the SAME normalized segment as glab/gh;
# it is not a second shell tokenizer, and no grant releases an API merge.
# Routine direct `curl` PUT spellings (`-X`/`--request`, upload-file implicit
# PUT) and `wget --method PUT` are classified for exact GitLab v4 and GitHub
# REST merge paths on any non-empty HTTP(S) host. Query/fragment are removed;
# path case is preserved and percent escapes are not decoded. Header, body,
# output, referer, DoH, proxy, and user-agent values are not URL operands.
# An unrecognized option adjacent to a merge-shaped value is ambiguous and
# is denied. Repeated curl request options follow curl's
# last-option-wins rule; conflicting wget methods, curl `--next` with a changed
# method, and multiple merge URLs deny.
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
for merge_guard_part in merge-guard-scan.sh merge-guard-grant.py; do
  merge_guard_file="$merge_guard_dir/$merge_guard_part"
  if [ -L "$merge_guard_file" ] || [ ! -f "$merge_guard_file" ] || [ ! -r "$merge_guard_file" ] \
      || [ ! -s "$merge_guard_file" ]; then
    printf 'merge-authorization guard: cannot load %s; reinstall the hook runtime\n' "$merge_guard_part" >&2
    exit 2
  fi
done
if ! source "$merge_guard_dir/merge-guard-scan.sh" \
    || ! declare -F merge_guard_scan ensure_base_git_context >/dev/null; then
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
# these names cannot pass them to children; cmd and cwd are then
# assigned where the per-field reads assign them.
unset fields fields_read hf_cmd hf_cwd
fields=$(printf '%s' "$input" | jq -rs '
  def trim_nl($n): if endswith("\n") then (if $n == 0 then null else .[:-1] | trim_nl($n - 1) end) else . end;
  select(length == 1) | .[0]
  | [(.tool_input.command // ""), (.cwd // "")]
  | select(all(.[]; type == "string" and length <= 65536
      and (split("\u0000") | length) < 2))
  | map(trim_nl(16)) | select(all(.[]; type == "string"))
  | "hf_cmd=\(.[0] | @sh) hf_cwd=\(.[1] | @sh) fields_read=1"' 2>/dev/null)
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

deny() {
  jq -nc --arg r "$1" \
    '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"deny",permissionDecisionReason:$r}}'
  exit 0
}

# merge-guard-grant.py decides from the original payload. No answer is a deny.
merge_guard_grant() {
  local answer
  if ! command -v python3 >/dev/null 2>&1; then
    deny "合并授权闸：登记和核对合并授权需要 python3，当前 PATH 里没有，命令未放行。"
  fi
  answer=$(printf '%s' "$input" | python3 -I "$merge_guard_dir/merge-guard-grant.py" guard "$@" 2>/dev/null)
  case $? in
    0) if [ -n "$answer" ] && printf '%s' "$answer" | jq -e '.hookSpecificOutput.permissionDecision // .systemMessage | strings' >/dev/null 2>&1; then
         printf '%s\n' "$answer"; exit 0
       fi ;;
    3) [ "$*" = --merge ] || return 0 ;;   # a merge always needs a decision
  esac
  deny "合并授权闸：授权记录核对失败，命令未放行。重试一次；仍失败时重新安装 ccl-skills 钩子。"
}

DENY_TEXT_GIT="合并授权闸：该命令会直接推进 main/默认分支（push/merge/pull 到默认分支）。会话合并授权不适用于这种形态——落地必须走 MR 流程（推送功能分支 → MR → 用户授权后平台合并）；人工确需直推可经 /hooks 关闭本闸。"
# Same deny, accurate reason. This闸 reads the command TEXT, so a `-C`/--git-dir/
# --work-tree target written as a shell variable cannot be expanded here; the branch
# context then falls back to the cwd (fail-closed, because that unknown path may be
# the default checkout). Tell the caller how to make it decidable instead of letting
# them read it as "the gate is broken" — merging main INTO a feature worktree is
# explicitly allowed, it just has to be legible.
DENY_TEXT_GIT_UNRESOLVED="合并授权闸：命令用 -C/--git-dir/--work-tree 指向了另一个仓库，但目标路径写成了 shell 变量，本闸读的是命令文本、展开不了，因此无法确认它不是默认分支检出——按闭式失败处理。若这是「把 main 合进功能分支/worktree」（允许的形态），把目标写成**字面绝对路径**（git -C /abs/path/to/worktree merge origin/main），或直接 cd 进该 worktree 再执行；若确实要推进 main/默认分支，仍按 MR 流程走。"
DENY_TEXT_AUTO="合并授权闸：该命令会开启 auto-merge / merge-when-pipeline-succeeds / 排队合并，或用 --admin 绕过平台检查。会话合并授权不适用于这些形态：执行必须一次性立即合并且不绕过检查（如 glab mr merge <iid> --repo https://host/group/repo --auto-merge=false --yes，见 worktree-isolation 合并执行协议）。"
DENY_TEXT_MULTI="合并授权闸：同一条命令内检测到多个平台合并调用。每条命令只放行一个合并，拆开逐条执行；授权不受影响。"
DENY_TEXT_HELP="合并授权闸：-h/--help 和其他参数写在一起，无法确认只是查看帮助。查看帮助时合并命令后面只写 --help（可接 2>&1 或管道），或用 glab help mr merge、gh help pr merge；正式合并时去掉帮助参数，授权不受影响。"
DENY_TEXT_AMBIGUOUS="合并授权闸：检测到原始 HTTP 客户端、变更 method 的选项和 merge endpoint。API 合并一律不放行，请改用 gh pr merge 或 glab mr merge，并写明编号和仓库；授权不受影响。"

case "$cmd" in *ccl-merge-grant*) merge_guard_grant ;; esac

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
# Exactly ONE platform merge per COMMAND: a compound command with several merge
# calls is denied whole, so each released command names one verified target.
if [ "$(printf '%s\n' "$verdicts" | grep -c '^DENY_MR')" -gt 1 ]; then
  deny "$DENY_TEXT_MULTI"
fi
if printf '%s\n' "$verdicts" | grep -q '^DENY_MR'; then
  merge_guard_grant --merge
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
