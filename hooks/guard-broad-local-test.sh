#!/usr/bin/env bash
# PreToolUse guard: stop a local test run that selects nothing, before it runs.
#
# WHY A DENY. `testing-strategy` Local Evidence Selection already says to run the
# narrowest check that would fail, and the delivery gates repeat it. It still did
# not fire at the moment that matters: an agent writing a verification command.
# Host documentation says context from a PreToolUse hook arrives next to the tool
# result, so an advisory reaches the agent after the run. Only a deny costs less
# than the run it prevents.
#
# ONE ROUND TRIP, NOT A BAN. The rule has real exceptions, so the deny names them
# and the agent states which one applies by prefixing the command:
#   CCL_BROAD_TEST_REASON=user-request|ci-failure|repo-wide|repo-required
# The first three are the cases Local Evidence Selection allows. `repo-required`
# covers a lane the repository's contract requires locally. A repository's own
# `FULL=1` opt-in counts too, so a Makefile gate and this hook read as one rule.
# The reason is the agent's own claim and stays visible in the transcript; this is
# a decision point, not an authority boundary. Session replay showed that claim
# turning into a reflex (`repo-required` on lint runs it never blocked), and that
# most whole-lane runs repeated a lane already run in the session, so the repeat
# check below does not accept it.
#
# PREDICATE. A runner word in command position, plus nothing that selects tests.
# Deliberately no shell parser: `remind-unverified-cli-flag.sh` records why one
# does not converge. Every unhandled spelling falls on the quiet side.
#   - Repository lanes such as `make check` and `npm run verify` never match. The
#     repository chose them as its local gate, and their names say nothing about
#     their scope.
#   - `test:unit` and other named subsets never match. Only the bare entry and
#     names carrying a slow-lane word do. Lane names belong to each repository, so
#     the list holds the small, slow-moving words seen across stacks.
#
# ACCEPTED residuals, not to be chased with more string rules:
#   - NON-FIRE: a payload inside a launcher (`sh -c 'npm test'`), an unlisted
#     prefix, or a compound command where any segment carries a selector.
#   - NON-FIRE: an option's value read as a Playwright name filter
#     (`playwright test --reporter line`). Telling them apart needs each runner's
#     option table, the vocabulary this hook does not own. pytest and node take
#     paths, so a bare word after an option does not clear them.
#   - FALSE FIRE: a target that mentions a slow-lane word but is narrow. It costs
#     one round trip and the reason prefix clears it.
#
# Degrade semantics (per hooks/AGENTS.md): jq missing or any internal issue allows
# the command. Blocking tests because this hook broke is worse than one long run.

set -f

# Every tool this hook leans on must be present; otherwise allow.
for t in jq sed awk grep tr head; do command -v "$t" >/dev/null 2>&1 || exit 0; done

input=$(head -c 1048576) || exit 0

# One jq call reads both fields. Each value is what `$(jq -r '.x // empty')`
# gives, trailing newlines stripped. jq prints nothing, and the per-field reads
# below run as before, unless the payload is one JSON document whose fields are
# strings of at most 65,536 characters with no NUL and at most 16 trailing
# newlines. The length is checked first. Beyond those bounds, dropping NULs,
# trimming newlines or evaluating the quoted value costs more than linear time
# or memory. The values land in hf_* variables, unset first so an inherited
# export of these names cannot pass them to children.
unset fields fields_read hf_tool hf_cmd hf_sid hf_cwd
# The session id and cwd ride along for the repeat check below; a missing or
# non-string value reads as empty and only turns that check off.
fields=$(printf '%s' "$input" 2>/dev/null | jq -rs '
  def trim_nl($n): if endswith("\n") then (if $n == 0 then null else .[:-1] | trim_nl($n - 1) end) else . end;
  def str: if type == "string" then . else "" end;
  select(length == 1) | .[0]
  | [(.tool_name // ""), (.tool_input.command // ""), (.session_id | str), (.cwd | str)]
  | select(all(.[]; type == "string" and length <= 65536
      and (split("\u0000") | length) < 2))
  | map(trim_nl(16)) | select(all(.[]; type == "string"))
  | "hf_tool=\(.[0] | @sh) hf_cmd=\(.[1] | @sh) hf_sid=\(.[2] | @sh) hf_cwd=\(.[3] | @sh) fields_read=1"' 2>/dev/null)
fields_read=""
case "$fields" in *' fields_read=1') eval "$fields" ;; esac   # every value is @sh-quoted

if [ -n "$fields_read" ]; then tool=$hf_tool; else
  tool=$(printf '%s' "$input" 2>/dev/null | jq -r '.tool_name // empty' 2>/dev/null)
fi
case "$tool" in ''|Bash) ;; *) exit 0 ;; esac

if [ -n "$fields_read" ]; then cmd=$hf_cmd; else
  cmd=$(printf '%s' "$input" 2>/dev/null | jq -r '.tool_input.command // empty' 2>/dev/null)
fi
[ -z "$cmd" ] && exit 0

# Same mask as the sibling hooks, after dropping escaped characters so `\"`
# cannot close a quote early: quoted prose cannot fire, single-word quoted
# values keep their content. The awk stops printing at the first heredoc while
# draining the remaining lines so upstream `tr` never hits EPIPE when a host
# invokes the hook with SIGPIPE ignored: the heredoc body is text, often a
# commit message naming the very targets this hook matches. Commands after the
# heredoc go unchecked, on the quiet side. Last, redirection targets go: an
# output file under tests/ is not a test selection.
# Newlines become a placeholder for the mask so a quote can span lines.
masked=$(printf '%s' "$cmd" 2>/dev/null | tr '\n' '\036' 2>/dev/null | sed -E \
  -e 's/\\.//g' \
  -e $'s/"([^"[:space:];|&<>()\036]*)"/\\1/g' \
  -e $'s/\'([^\'[:space:];|&<>()\036]*)\'/\\1/g' \
  -e 's/"[^"]*"/QUOTED/g' \
  -e "s/'[^']*'/QUOTED/g" 2>/dev/null \
  | tr '\036' '\n' 2>/dev/null \
  | awk '!s { print } /<</ { s = 1 }' 2>/dev/null \
  | sed -E 's/[0-9]*(>>?|<)&?[[:space:]]*[^;&|()[:space:]]+/ /g' 2>/dev/null) || exit 0

# The repeat check below reads the same mask with heredoc BODIES skipped rather
# than everything after the first heredoc dropped: `cat > f <<'EOF' … EOF` and a
# lane in one command is a common shape, and a lane the check never records
# cannot be recognised when it runs again. The scope check keeps `masked`.
rmasked=$(printf '%s' "$cmd" 2>/dev/null | awk '
  skip { t = $0; if (dash) sub(/^\t+/, "", t); if (t == term) skip = 0; next }
  { print }
  match($0, /<<-?[ \t]*["\047]?[A-Za-z_][A-Za-z0-9_]*["\047]?/) {
    h = substr($0, RSTART, RLENGTH); dash = (h ~ /^<<-/)
    sub(/^<<-?[ \t]*["\047]?/, "", h); sub(/["\047]$/, "", h); term = h; skip = 1 }' 2>/dev/null \
  | tr '\n' '\036' 2>/dev/null | sed -E \
  -e 's/\\.//g' \
  -e $'s/"([^"[:space:];|&<>()\036]*)"/\\1/g' \
  -e $'s/\'([^\'[:space:];|&<>()\036]*)\'/\\1/g' \
  -e 's/"[^"]*"/QUOTED/g' \
  -e "s/'[^']*'/QUOTED/g" 2>/dev/null \
  | tr '\036' '\n' 2>/dev/null \
  | sed -E 's/[0-9]*(>>?|<)&?[[:space:]]*[^;&|()[:space:]]+/ /g' 2>/dev/null) || rmasked=$masked

# A cheap exit for the common case, since this runs before every Bash call.
printf '%s' "$rmasked" 2>/dev/null | grep -Eq 'make|npm|pnpm|yarn|bun|pytest|go|playwright|node|cargo' 2>/dev/null || exit 0

sp='[[:space:]]'
tok='[^;&|()[:space:]]'
end="($sp|[;&|)]|\$)"
pos="(^|[;&|(])$sp*(([A-Za-z_][A-Za-z0-9_]*=$tok*|time|env|nice|command|exec|npx|bunx|timeout$sp+$tok+|(uv|poetry)$sp+run|python3?$sp+-m)$sp+)*"
slow="[A-Za-z0-9_:.-]*(integration|scenario|e2e|chaos|acceptance)[A-Za-z0-9_:.-]*"
entry="(tests?|test[-_:](all|full)|$slow)"
# Before the entry, a package runner takes only options and `run`; a directory
# or file option to make is not a target.
jsopt="($sp+-$tok+($sp+[^-;&|()[:space:]]$tok*)?)*"
jsrun="(npm|pnpm|yarn|bun)$jsopt($sp+(run|run-script)$jsopt)?"
scan=$(printf '%s' "$masked" 2>/dev/null | sed -E "s/(^|$sp)(-C|-f|--directory|--file|--makefile)$sp+$tok+/ /g" 2>/dev/null) || exit 0

broad="$pos(make($sp+$tok+)*$sp+$entry"
broad="$broad|$jsrun$sp+(t|$entry)"
broad="$broad|pytest|playwright$sp+test"
broad="$broad|node$sp+--test($sp+$tok*\\*$tok*)*"
broad="$broad|go$sp+test($sp+$tok+)*$sp+(\\./\\.\\.\\.|\\./$tok*(integration|scenario|e2e)$tok*))$end"

# Anything that names tests, reads instead of runs, or states a reason. A grep
# error (status 2) allows, like a match.
named="(^|$sp)(-run|-bench|-k|-g|-t|--grep|--test-name-pattern|--testNamePattern|--testPathPattern|--filter|--project|--lf|--last-failed|--failed)([=[:space:]]|\$)"
named="$named|(^|$sp)[A-Z_]*RUN=[^[:space:]]"
named="$named|(^|$sp)(-h|--help|--version|--collect-only|--co|--list|-list|--dry-run|--just-print)($sp|=|\$)"
named="$named|(^|$sp)make$sp+-n($sp|\$)"
# Positional selections after the entry. Jest, Vitest, Bun and Playwright filter
# by any word. pytest and node take paths, so only a path-like word counts there,
# which keeps an option's value (`pytest --tb short`) from reading as one. A glob
# is not a selection.
arg="[^-;&|<>()[:space:]*][^;&|<>()[:space:]*]*$end"
patharg="[^-;&|<>()[:space:]*][^;&|<>()[:space:]*]*(/|\\.[A-Za-z]+|::)[^;&|<>()[:space:]*]*$end"
named="$named|$jsrun$sp+(t|$entry)$sp+(--$sp+)?$arg"
named="$named|playwright$sp+test($sp+-$tok+)*$sp+$arg"
named="$named|(pytest|node$sp+--test)($sp+$tok+)*$sp+$patharg"
# Cargo filters by a positional word, like Jest.
picks="$named|cargo$sp+test($sp+-$tok+)*$sp+[^-;&|<>()[:space:]]"
# The scope check also takes the explicit opt-in and the stated reasons.
selects="$named|(^|$sp)FULL=1($sp|\$)"
selects="$selects|(^|$sp)CCL_BROAD_TEST_REASON=(user-request|ci-failure|repo-wide|repo-required|interrupted)($sp|\$)"

# A named file or directory selects, unless it is a glob or a Go package tree.
names_tests() { # names_tests <text>
  printf '%s' "$1" 2>/dev/null | tr -s '[:space:]' '\n' 2>/dev/null | grep -Ev '[*]|\.\.\.$' 2>/dev/null \
    | grep -Eq '(\.test\.|\.spec\.|_test\.(go|py)|(^|/)test_[^/]*\.py|::|(^|/)tests?/[^/]|(^|/)__tests__/)' 2>/dev/null
}

# REPEAT CHECK. An unselected lane that already ran in this session on the same
# working tree (same HEAD, same diff, same untracked files) is denied: nothing it
# reads changed, so the run can only repeat the last result or fish for a flaky
# pass. It covers the repository's own lanes (`make check`, `npm run verify`) as
# well as the runners above, because most observed reruns were of those.
# `repo-required` does not clear it; `user-request` and `interrupted` (the last
# run did not finish, or never started) do.
#   - KEY. The whole command, minus redirection targets and the stated reason, so
#     a different directory, argument, variable or companion lane is a different
#     key. No lane is parsed out of it.
#   - TREE. The payload cwd, or one leading `cd DIR` (after `set` options). Any
#     other change of directory in the command (`cd` later on, `pushd`, `-C`,
#     `--prefix`, `--cwd`, `--dir`, `-chdir`) turns the check off.
#   - Untracked files count by name, size and mtime (sub-second where the
#     platform has it); the hook never opens them, so a symlink or FIFO is safe.
# ACCEPTED residuals: the record is written when the command is allowed here, so
# a command that another hook or the shell then never starts still counts as
# run (cleared by `interrupted`); a lane inside a quoted remote payload
# (`kubectl exec … sh -c '…'`) is invisible, like it is to the scope check.
# Every failure to read a session, a directory, git state or the state file allows.
lane="($broad)|($pos(make($sp+$tok+)*$sp+(check|verify|ci|test$tok*|$tok*(integration|scenario|e2e)$tok*)"
lane="$lane|(npm|pnpm|yarn|bun)$jsopt$sp+(run|run-script)$jsopt$sp+(verify|ci|check$tok*)"
lane="$lane|cargo$sp+test)$end)"

file_stats() { # one "name size mtime" line per untracked path, never opening it
  local f s
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    s=$(stat -c '%s %y' -- "$f" 2>/dev/null || stat -f '%z %Fm' -- "$f" 2>/dev/null) || return 1
    printf '%s %s\n' "$f" "$s"
  done
}

tree_state() { # tree_state <dir>: prints "<toplevel>\t<fingerprint>", or fails
  local top head diff names stats
  set -o pipefail
  top=$(git -C "$1" rev-parse --show-toplevel 2>/dev/null) || return 1
  head=$(git -C "$top" rev-parse -q --verify HEAD 2>/dev/null) || return 1
  diff=$(git -C "$top" diff HEAD --binary --no-ext-diff --no-textconv 2>/dev/null | cksum) || return 1
  names=$(git -C "$top" -c core.quotepath=off ls-files -o --exclude-standard 2>/dev/null) || return 1
  [ "$(printf '%s' "$names" | grep -c .)" -le 500 ] || return 1
  stats=$(cd "$top" 2>/dev/null && printf '%s\n' "$names" | file_stats) || return 1
  printf '%s\t%s %s %s\n' "$top" "$head" "$diff" "$(printf '%s' "$stats" | cksum)"
}

repeat_check() {
  local sid=$hf_sid text key dir base state file line r
  [ -n "$fields_read" ] || return 0
  case "$sid" in ''|.*|*[!A-Za-z0-9._-]*) return 0 ;; esac
  [ "${#sid}" -le 128 ] || return 0
  text=$(printf '%s' "$rmasked" | tr '\n' ';')
  printf '%s' "$text" | grep -Eq -- "$lane" 2>/dev/null || return 0
  printf '%s' "$text" | grep -Eq -- "$picks" 2>/dev/null && return 0
  names_tests "$text" && return 0
  # The tree: an optional `set …;` prefix, then at most one leading `cd DIR`.
  text=$(printf '%s' "$text" | sed -E "s/^$sp*(set$sp+[-+][A-Za-z]+($sp+[A-Za-z]+)?$sp*;$sp*)*//")
  base=${hf_cwd:-$PWD}
  dir=""
  case "$text" in
    cd[[:space:]]*)
      dir=$(printf '%s' "$text" | sed -nE "s/^cd$sp+([^;&|()[:space:]]+)$sp*(&&|;).*/\\1/p")
      [ -n "$dir" ] || return 0
      text=$(printf '%s' "$text" | sed -E "s/^cd$sp+[^;&|()[:space:]]+$sp*(&&|;)//") ;;
  esac
  printf '%s' "$text" | grep -Eq -- "(^|[;&|(]|$sp)(cd|pushd|popd)($sp|\$)|(^|$sp)(-C|--directory|--prefix|--cwd|--dir|-chdir)([=[:space:]]|\$)" 2>/dev/null && return 0
  case "$dir" in
    '') dir=$base ;;
    '$PWD'|'${PWD}') dir=$base ;;
    '$PWD/'*) dir=$base/${dir#\$PWD/} ;;
    '${PWD}/'*) dir=$base/${dir#\$\{PWD\}/} ;;
    *[\$\`\"\'\\]*|-|QUOTED) return 0 ;;
    '~'|'~/'*) [ -n "${HOME:-}" ] || return 0; dir=$HOME${dir#\~} ;;
    /*) ;;
    *) dir=$base/$dir ;;
  esac
  [ -d "$dir" ] || return 0
  state=$(tree_state "$dir") || return 0
  [ -n "${HOME:-}${XDG_STATE_HOME:-}" ] || return 0
  key=$(printf '%s' "$rmasked" | tr '\n\t' '  ' | sed -E "s/(^|$sp)CCL_BROAD_TEST_REASON=$tok*//g; s/$sp+/ /g; s/^ //; s/ \$//")
  r="${XDG_STATE_HOME:-$HOME/.local/state}/ccl-skills/lane-runs"
  file="$r/$sid"
  line=$(printf '%s\t%s' "$key" "$state")
  if [ -f "$file" ] && grep -Fxq -- "$line" "$file" 2>/dev/null; then
    printf '%s' "$rmasked" | grep -Eq "(^|$sp)CCL_BROAD_TEST_REASON=(user-request|interrupted)($sp|\$)" 2>/dev/null && return 0
    reason="这条测试命令在这份代码上已经跑过（之后没有文件改动），已拦下，命令没有执行。偶发失败只重跑失败的那个用例：Go 用 -run，pytest 用 -k 或文件路径，Node 用文件路径；要看上次的结果就读它的输出或日志。
上次没有跑完（超时、被中断、没有启动）时写 CCL_BROAD_TEST_REASON=interrupted，用户要求重跑时写 CCL_BROAD_TEST_REASON=user-request，再执行。"
    jq -nc --arg r "$reason" \
      '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"deny",permissionDecisionReason:$r}}'
    exit 0
  fi
  (umask 077; mkdir -p "$r" 2>/dev/null && printf '%s\n' "$line" >> "$file" 2>/dev/null) || return 0
  find "$r" -maxdepth 1 -type f -mtime +14 -exec rm -f {} + 2>/dev/null
  return 0
}

# Every path below that would allow a run goes through the repeat check first.
lane_allow() { repeat_check; exit 0; }

printf '%s' "$scan" 2>/dev/null | grep -Eq -- "$broad" 2>/dev/null || lane_allow

printf '%s' "$scan" 2>/dev/null | grep -Eq -- "$selects" 2>/dev/null
[ $? -eq 1 ] || lane_allow

# Only "the last grep found nothing, and the filter before it ran cleanly" means
# no selector. A match, a grep error at either stage, or SIGPIPE after an early
# match allows.
words=$(printf '%s' "$scan" 2>/dev/null | tr -s '[:space:]' '\n' 2>/dev/null) || exit 0
printf '%s\n' "$words" 2>/dev/null | grep -Ev '[*]|\.\.\.$' 2>/dev/null \
  | grep -Eq '(\.test\.|\.spec\.|_test\.(go|py)|(^|/)test_[^/]*\.py|::|(^|/)tests?/[^/]|(^|/)__tests__/)' 2>/dev/null
st=("${PIPESTATUS[@]}")
[ "${st[2]}" -eq 1 ] && [ "${st[1]}" -le 1 ] || exit 0

reason="这条命令会跑一整组测试，已拦下，命令没有执行。全量通常由 CI 跑，本地按改动选用例：Go 用 -run，pytest 用 -k 或文件路径，Node 与前端用文件路径或 --test-name-pattern。仓库有 RUN= 这类入口时用它。
确实要跑这一组时，在命令前写明原因再执行：CCL_BROAD_TEST_REASON=user-request（用户要求）、ci-failure（排查 CI 失败）、repo-wide（改动波及全仓）、repo-required（仓库约定本地必跑）。"

jq -nc --arg r "$reason" \
  '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"deny",permissionDecisionReason:$r}}'
exit 0
