# Source-only merge grant protocol. Run in the entrypoint shell so EXIT
# releases the prompt hook lock on every grant verdict.

# Per-session critical-section lock shared with the prompt hook (review P1):
# the guard's parse→consume→batch-re-arm sequence must not interleave with
# the prompt hook's revoke/arm, or a user's kill-switch message could be
# lost between the atomic consume (mv) and the batch re-create. Stale locks
# (≥1 min — critical sections are milliseconds) are broken.
acquire_lock() {
  i=0
  while ! mkdir "$lock_dir" 2>/dev/null; do
    i=$((i+1))
    if [ "$i" -ge 20 ]; then
      if [ -z "$(find "$lock_dir" -mmin -1 2>/dev/null)" ]; then
        rm -rf "$lock_dir" 2>/dev/null
        mkdir "$lock_dir" 2>/dev/null && return 0
      fi
      return 1
    fi
    sleep 0.05
  done
  return 0
}

# Missing legacy epoch files are compatible with pre-upgrade grants. Once
# epoch bookkeeping exists, missing/unreadable/foreign state is not approval.
epoch_is_current() {
  local current
  if [ -e "$sentinel.epoch" ] || [ -e "$sentinel.grant-epoch" ]; then
    [ -f "$sentinel.epoch" ] && [ -O "$sentinel.epoch" ] \
      && [ -f "$sentinel.grant-epoch" ] && [ -O "$sentinel.grant-epoch" ] \
      && [ -n "$grant_epoch" ] || return 1
    current=$(cat "$sentinel.epoch" 2>/dev/null) || return 1
    [ "$current" = "$grant_epoch" ]
  else
    [ -z "$grant_epoch" ]
  fi
}

# Target-goal grants use a closed command grammar, independent of the
# best-effort legacy detector. Explicit --repo removes ambient CLI repository
# selection; arbitrary shell composition, API calls and unknown flags cannot
# claim that the goal's repository/PR pair has been verified.
verify_goal_command() {
  local family="$1" expected_ids="$2" expected_repo="$3"
  # glab treats slash-only names as namespaces on its default host. A full
  # HTTPS URL is required so its actual host is explicit as well.
  [ "$family" = glab ] && expected_repo="https://$expected_repo"
  local repo_seen=0 strategy=0 immediate=0 yes=0 sha=0 token
  printf '%s' "$cmd" | LC_ALL=C grep -Eq '^[A-Za-z0-9./:_= -]+$' || return 1
  case "$cmd" in *$'\n'*|*$'\r'*) return 1 ;; esac
  set -- $cmd
  [ $# -ge 4 ] && [ "$1" = "$family" ] || return 1
  if [ "$family" = gh ]; then [ "$2" = pr ] || return 1
  else [ "$2" = mr ] || return 1; fi
  [ "$3" = merge ] || return 1
  case "$4" in ""|0*|*[!0-9]*) return 1 ;; esac
  case " $expected_ids " in
    *" $4 "*) goal_id="$4" ;;
    *) return 1 ;;
  esac
  shift 4
  while [ $# -gt 0 ]; do
    token="$1"; shift
    case "$token" in
      --repo)
        [ "$repo_seen" = 0 ] && [ $# -gt 0 ] && [ "$1" = "$expected_repo" ] || return 1
        repo_seen=1; shift ;;
      --merge|--squash|--rebase)
        [ "$family" = gh ] && [ "$strategy" = 0 ] || return 1
        strategy=1 ;;
      --auto-merge=false)
        [ "$family" = glab ] && [ "$immediate" = 0 ] || return 1
        immediate=1 ;;
      --yes)
        [ "$family" = glab ] && [ "$yes" = 0 ] || return 1
        yes=1 ;;
      --sha|--match-head-commit)
        [ "$sha" = 0 ] && [ $# -gt 0 ] || return 1
        { [ "$family:$token" = 'gh:--match-head-commit' ] || [ "$family:$token" = 'glab:--sha' ]; } || return 1
        printf '%s' "$1" | grep -Eq '^([0-9a-f]{40}|[0-9a-f]{64})$' || return 1
        sha=1; shift ;;
      *) return 1 ;;
    esac
  done
  [ "$repo_seen" = 1 ] || return 1
  if [ "$family" = gh ]; then [ "$strategy" = 1 ]
  else [ "$immediate" = 1 ] && [ "$yes" = 1 ]; fi
}

merge_guard_use_grant() {
  # Release valve: consume a fresh, uid-owned, session-scoped grant armed by
  # the user's explicit merge directive. Grant kinds (specs 007 + 008):
  #   `armed` / `armed <id>` — one-shot, TTL 60 min, optionally id-bound.
  #   `armed batch <N>`      — counted batch, TTL 240 min anchored to the
  #                            ARMING time (decrement preserves mtime), one
  #                            unit per platform merge, unbound.
  # Every failure mode (no session_id, missing/foreign/stale sentinel,
  # malformed grant line or count) falls through to deny — fail-closed.
  mr_line=$(printf '%s\n' "$verdicts" | sed -n 's/^DENY_MR //p' | head -1)
  mr_id="${mr_line%% *}"; mr_spell="${mr_line##* }"
  # Everything from parse to consume/re-arm runs INSIDE the session lock so
  # a concurrent prompt-hook revoke/arm cannot be lost or mis-sequenced.
  # Lock unavailable → treated as no grant (fail-closed deny; grant intact,
  # the agent simply retries). The EXIT trap releases the lock on every
  # deny/allow path below.
  # Hygiene sweep (challenge R2 P2): a SIGKILL between mv and cleanup can
  # orphan .used.*/.rearm.* temp files and .lock dirs. Best-effort remove
  # any older than the stale-lock threshold so repeated kills cannot exhaust
  # inodes and wedge arming. Cheap, bounded to this session's auth dir.
  _adir=""
  if [ -n "$sentinel" ]; then
    _adir=$(dirname "$sentinel")
    find "$_adir" -maxdepth 1 \( -name '*.used.*' -o -name '*.rearm.*' \) -mmin +1 -exec rm -f {} + 2>/dev/null
    find "$_adir" -maxdepth 1 -name '*.lock' -type d -mmin +1 -exec rm -rf {} + 2>/dev/null
  fi
  locked=0
  if [ -n "$sentinel" ] && [ -d "$_adir" ] && acquire_lock; then
    locked=1
    trap 'rmdir "$lock_dir" 2>/dev/null' EXIT
  fi
  grant_kind=""; grant_num=""; batch_count=0; ttl_min=60; grant_epoch=""
  goal_id=""; goal_ids=""; goal_multi=0
  if [ "$locked" = 1 ] && [ ! -L "$sentinel" ] && [ -f "$sentinel" ] && [ -O "$sentinel" ]; then
    grant_line=$(sed -n '1p' "$sentinel" 2>/dev/null)
    grant_epoch=$(cat "$sentinel.grant-epoch" 2>/dev/null)
    epoch_is_current || deny "$DENY_TEXT_MR"
    case "$grant_line" in
      '{'*)
        [ -n "$grant_epoch" ] || deny "$DENY_TEXT_MR"
        goal_parsed=$(jq -rs '
          select(length == 1) | .[0]
          | select(
              type == "object" and .kind == "target-goal" and .state == "active"
              and (.repo | type == "string" and test("\\A[A-Za-z0-9.-]+/[A-Za-z0-9_-][A-Za-z0-9._-]*(/[A-Za-z0-9_-][A-Za-z0-9._-]*)+\\z"))
              and (.family == "gh" or .family == "glab")
              and (
                (has("id") and (has("ids") | not) and (.id | type == "string" and test("\\A[1-9][0-9]{0,5}\\z")))
                or
                (has("ids") and (has("id") | not) and (.ids | type == "array" and length >= 1 and length <= 10 and all(.[]; type == "string" and test("\\A[1-9][0-9]{0,5}\\z")) and ((unique | length) == length)))
              )
            )
          | [ (if has("ids") then "1" else "0" end), .family, .repo, ((.ids // [.id]) | join(" ")) ]
          | @tsv' "$sentinel" 2>/dev/null)
        if [ -n "$goal_parsed" ]; then
          goal_multi="${goal_parsed%%	*}"
          _grest="${goal_parsed#*	}"
          goal_family="${_grest%%	*}"
          _grest="${_grest#*	}"
          goal_repo="${_grest%%	*}"
          goal_ids="${_grest#*	}"
          verify_goal_command "$goal_family" "$goal_ids" "$goal_repo" || deny "$DENY_TEXT_GOAL"
          grant_kind=goal; mr_spell=SPELLOK
        fi
        ;;
      "armed batch "*)
        batch_count="${grant_line#armed batch }"
        # Count must be a well-formed 1–999 integer (matches the prompt
        # hook's grammar); anything else is treated as no grant.
        case "$batch_count" in
          [1-9]|[1-9][0-9]|[1-9][0-9][0-9]) grant_kind=batch; ttl_min=240 ;;
          *) batch_count=0 ;;
        esac
        ;;
      armed) grant_kind=oneshot ;;
      "armed "*)
        # Number-bound one-shot ("merge !546" arms `armed 546`): the
        # released command must merge THAT id.
        grant_num="${grant_line#armed }"
        case "$grant_num" in
          ""|*[!0-9]*) grant_num="" ;;   # malformed → no grant
          *) grant_kind=oneshot ;;
        esac
        ;;
    esac
  fi
  if [ -n "$grant_kind" ] \
     && [ -n "$(find "$sentinel" -mmin "-$ttl_min" 2>/dev/null)" ]; then
    # Pre-consume checks: deny WITHOUT consuming (agent fixes and retries).
    [ "$mr_spell" = "SPELLOK" ] || deny "$DENY_TEXT_SPELL"
    if [ -n "$grant_num" ] && [ "$mr_id" != "$grant_num" ]; then
      deny "$DENY_TEXT_TARGET"
    fi
  fi
  # Atomic consume: mv succeeds for exactly one contender, so two parallel
  # merge commands cannot both ride a single grant/unit.
  if [ -n "$grant_kind" ] \
     && [ -n "$(find "$sentinel" -mmin "-$ttl_min" 2>/dev/null)" ] \
     && epoch_is_current \
     && mv "$sentinel" "$sentinel.used.$$" 2>/dev/null; then
    # Batch decrement: re-arm with count-1, PRESERVING the arming mtime so
    # the 4h TTL anchors to the user's directive, not the last merge (a
    # rolling window would extend the grant indefinitely). Publish is
    # atomic (review P2): write a temp file, stamp it from the consumed
    # grant, then mv into place — the decremented grant only ever becomes
    # visible already carrying the original arming mtime. ANY failure
    # (unwritable dir, touch -r failure) drops the remaining units —
    # fail-closed — and never publishes a fresh-mtime grant.
    # Linearize release after the last epoch check. An invalidation before
    # that point denies this command and destroys any rearmed remainder.
    if ! epoch_is_current; then
      rm -f "$sentinel.used.$$" "$sentinel"
      deny "$DENY_TEXT_MR"
    fi
    remaining=0
    goal_remaining_csv=""
    goal_rearm_dropped=0
    if [ "$grant_kind" = batch ] && [ "$batch_count" -gt 1 ]; then
      remaining=$((batch_count-1))
      rearm="$sentinel.rearm.$$"
      if printf 'armed batch %s\n' "$remaining" >"$rearm" 2>/dev/null \
         && touch -r "$sentinel.used.$$" "$rearm" 2>/dev/null \
         && mv "$rearm" "$sentinel" 2>/dev/null; then
        :
      else
        rm -f "$rearm" 2>/dev/null
        remaining=0
      fi
    elif [ "$grant_kind" = goal ] && [ "$goal_multi" = 1 ]; then
      for _gid in $goal_ids; do
        [ "$_gid" = "$goal_id" ] && continue
        remaining=$((remaining+1))
        goal_remaining_csv="${goal_remaining_csv:+$goal_remaining_csv, }$_gid"
      done
      if [ "$remaining" -gt 0 ]; then
        rearm="$sentinel.rearm.$$"
        if jq -ce --arg used "$goal_id" '
             .ids |= map(select(. != $used))
             | select((.ids | length) > 0)
           ' "$sentinel.used.$$" >"$rearm" 2>/dev/null \
           && touch -r "$sentinel.used.$$" "$rearm" 2>/dev/null \
           && mv "$rearm" "$sentinel" 2>/dev/null; then
          :
        else
          rm -f "$rearm" "$sentinel" 2>/dev/null
          remaining=0
          goal_remaining_csv=""
          goal_rearm_dropped=1
        fi
      fi
    fi
    if ! epoch_is_current; then
      rm -f "$sentinel.used.$$" "$sentinel"
      deny "$DENY_TEXT_MR"
    fi
    rm -f "$sentinel.used.$$" 2>/dev/null
    # Host-aware emission: Claude Code supports permissionDecision "allow"
    # (skips the permission prompt). Other hosts that execute these hooks
    # (e.g. the codex plugin bridge) accept deny but REJECT "allow" — they
    # error the hook after the grant was already consumed. For them, emit
    # the advisory systemMessage only (no decision): the merge command then
    # proceeds through that host's own approval flow.
    # Nested-host guard (review P1 + challenge P1): codex spawned FROM a
    # Claude session inherits CLAUDECODE=1, and an env blocklist alone is
    # structurally best-effort — so "allow" additionally requires the
    # POSITIVE Claude-Code input signal: this hook invocation's own
    # transcript_path living under a .claude directory (Claude Code always
    # sends it; a codex bridge's input would not point into .claude).
    # Every misdetection direction degrades to advisory (a popup), never
    # to a host error that burns the consumed grant.
    claude_host=0
    if [ "${CLAUDECODE:-}" = "1" ] \
       && [ -z "${CODEX_THREAD_ID:-}${CODEX_SANDBOX:-}${CODEX_CI:-}${CODEX_MANAGED_BY_NPM:-}${CODEX_HOME:-}" ]; then
      case "$tpath" in */.claude/*) claude_host=1 ;; esac
    fi
    if [ "$grant_kind" = batch ]; then
      if [ "$remaining" -gt 0 ]; then
        used_msg="✅ 合并授权闸：批量合并授权已消费 1 个额度，剩余 ${remaining} 个（自武装起 4 小时内有效；用户发送任何新消息即清除剩余额度）。"
      else
        used_msg="✅ 合并授权闸：批量合并授权已消费最后 1 个额度；再次合并需用户重新回复\"合并/merge\"或\"批量合并 <N>\"。"
      fi
    elif [ "$grant_kind" = goal ]; then
      if [ "$remaining" -gt 0 ]; then
        used_msg="✅ 合并授权闸：已消费当前仓库 PR/MR #${goal_id} 的目标授权额度，剩余编号：${goal_remaining_csv}（原始有效期 60 分钟，不随消费刷新）；这不代表任意发布目标或未列出 PR 已获机械核验。"
      elif [ "$goal_rearm_dropped" = 1 ]; then
        used_msg="✅ 合并授权闸：已消费当前仓库 PR/MR #${goal_id} 的目标授权额度；因剩余额度写回失败，已闭式清除剩余编号（合并后续 PR/MR 需用户重新授权）。"
      else
        used_msg="✅ 合并授权闸：已消费当前仓库和 PR/MR 的目标授权额度（原始有效期 60 分钟）；这不代表任意发布目标或后续 PR 已获机械核验。"
      fi
    else
      used_msg="✅ 合并授权闸：用户合并指令一次性放行已消费；再次合并需用户重新回复\"合并/merge\"。"
    fi
    if [ "$claude_host" = 1 ]; then
      jq -nc --arg m "$used_msg" \
        '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"allow",permissionDecisionReason:"合并授权闸：检测到用户明确合并指令（授权额度已消费），放行平台合并命令。"},systemMessage:$m}'
    else
      jq -nc --arg m "$used_msg" \
        '{systemMessage:($m + "（本宿主不支持免弹窗放行，命令按宿主正常审批流继续。）")}'
    fi
    exit 0
  fi
  deny "$DENY_TEXT_MR"
}
