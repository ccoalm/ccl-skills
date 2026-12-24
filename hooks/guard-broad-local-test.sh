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
# a decision point, not an authority boundary.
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
unset fields fields_read hf_tool hf_cmd hf_event hf_intr
fields=$(printf '%s' "$input" 2>/dev/null | jq -rs '
  def trim_nl($n): if endswith("\n") then (if $n == 0 then null else .[:-1] | trim_nl($n - 1) end) else . end;
  def str: if type == "string" then . else "" end;
  select(length == 1) | .[0]
  | [(.tool_name // ""), (.tool_input.command // ""), (.hook_event_name | str),
     (if (.tool_response | type) == "object" and .tool_response.interrupted == true then "1" else "" end)]
  | select(all(.[]; type == "string" and length <= 65536
      and (split("\u0000") | length) < 2))
  | map(trim_nl(16)) | select(all(.[]; type == "string"))
  | "hf_tool=\(.[0] | @sh) hf_cmd=\(.[1] | @sh) hf_event=\(.[2] | @sh) hf_intr=\(.[3] | @sh) fields_read=1"' 2>/dev/null)
fields_read=""
case "$fields" in *' fields_read=1') eval "$fields" ;; esac   # every value is @sh-quoted
# The PostToolUse reminder below needs the combined read; without it a payload
# that names that event is left alone rather than judged as a pre-run command.
if [ -n "$fields_read" ]; then event=$hf_event; else
  event=$(printf '%s' "$input" 2>/dev/null | jq -r '.hook_event_name | strings' 2>/dev/null)
  case "$event" in PostToolUse*) exit 0 ;; esac
fi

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

# A cheap exit for the common case, since this runs before every Bash call.
# After a run the raw command is read, so a heredoc cannot hide the lane.
case "$event" in PostToolUse*) quick=$cmd ;; *) quick=$masked ;; esac
printf '%s' "$quick" 2>/dev/null | grep -Eq 'make|npm|pnpm|yarn|bun|pytest|go|playwright|node|cargo' 2>/dev/null || exit 0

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

# AFTER THE RUN (PostToolUse). Session replay found most whole-lane runs repeated
# a lane already run in the same session, after a flaky case, a review fix or a
# rebase, and a paired eval showed small tasks never load the skill that says
# what to rerun. The moment that choice is made is right after a lane returns, so
# the reminder rides on its result. It never blocks and keeps no state: an
# earlier attempt to deny "the same lane on the same tree" could not tell a
# reworded rerun from a new run, and a git tree does not cover what a lane reads
# (ignored files, environment, databases).
if [ "$event" = PostToolUse ] || [ "$event" = PostToolUseFailure ]; then
  [ -z "$hf_intr" ] || exit 0   # an interrupted run did not finish; nothing to advise
  # Here heredoc BODIES are skipped instead of everything after the first one
  # dropped: `cat > f <<'EOF' … EOF` followed by a lane is a common shape, and a
  # missed note is the worst a misread opener can cause. The scope check keeps
  # its own reading.
  scan=$(printf '%s' "$cmd" 2>/dev/null | awk '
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
    | tr '\036' ';' 2>/dev/null \
    | sed -E 's/[0-9]*(>>?|<)&?[[:space:]]*[^;&|()[:space:]]+/ /g; s/[;[:space:]]+$//' 2>/dev/null) || exit 0
  lane="($broad)|($pos(make($sp+$tok+)*$sp+(check|verify|ci|test$tok*)"
  lane="$lane|(npm|pnpm|yarn|bun)$jsopt$sp+(run|run-script)$jsopt$sp+(verify|ci|check)|cargo$sp+test)$end)"
  printf '%s' "$scan" 2>/dev/null | grep -Eq -- "$lane" 2>/dev/null || exit 0
  after_run=1
else
  printf '%s' "$scan" 2>/dev/null | grep -Eq -- "$broad" 2>/dev/null || exit 0
  after_run=""
fi

# Anything that names tests, reads instead of runs, or states a reason. A grep
# error (status 2) allows, like a match.
selects="(^|$sp)(-run|-bench|-k|-g|-t|--grep|--test-name-pattern|--testNamePattern|--testPathPattern|--filter|--project|--lf|--last-failed|--failed)([=[:space:]]|\$)"
selects="$selects|(^|$sp)[A-Z_]*RUN=[^[:space:]]"
selects="$selects|(^|$sp)(-h|--help|--version|--collect-only|--co|--list|-list|--dry-run|--just-print)($sp|=|\$)"
selects="$selects|(^|$sp)make$sp+-n($sp|\$)"
# Positional selections after the entry. Jest, Vitest, Bun and Playwright filter
# by any word. pytest and node take paths, so only a path-like word counts there,
# which keeps an option's value (`pytest --tb short`) from reading as one. A glob
# is not a selection.
arg="[^-;&|<>()[:space:]*][^;&|<>()[:space:]*]*$end"
patharg="[^-;&|<>()[:space:]*][^;&|<>()[:space:]*]*(/|\\.[A-Za-z]+|::)[^;&|<>()[:space:]*]*$end"
selects="$selects|$jsrun$sp+(t|$entry)$sp+(--$sp+)?$arg"
selects="$selects|playwright$sp+test($sp+-$tok+)*$sp+$arg"
selects="$selects|(pytest|node$sp+--test)($sp+$tok+)*$sp+$patharg"
if [ -n "$after_run" ]; then
  # A run that selected cases, or ran none, gets no note. Cargo filters by a
  # positional word (an option's value is not one) or a target flag; pytest by
  # marker; a repository lane by a TESTS-style variable.
  cval="-j|--jobs|-p|--package|-F|--features|--target|--target-dir|--profile|--manifest-path|--color|--message-format|-Z|--config"
  # Drop valued options with their values first, so `-j 4` is not read as a filter.
  cargo=$(printf '%s' "$scan" 2>/dev/null | sed -E "s/$sp($cval)$sp+$tok+/ /g" 2>/dev/null) || exit 0
  printf '%s' "$cargo" 2>/dev/null | grep -Eq -- "cargo$sp+test($sp+-$tok+)*$sp+[^-;&|<>()[:space:]]" 2>/dev/null && exit 0
  selects="$selects|cargo$sp+test($sp+$tok+)*$sp+--(test|tests|lib|bin|bins|doc|example|examples|bench|benches|no-run)([=[:space:]]|\$)"
  selects="$selects|pytest($sp+$tok+)*$sp+-m($sp|=)|(^|$sp)[A-Z_]*TESTS?=[^[:space:]]"
  selects="$selects|make($sp+$tok+)*$sp+(-n|--dry-run|--just-print|--recon)([[:space:];&|)]|\$)"
  selects="$selects|(^|$sp)(--collect-only|--co|--list)([[:space:];&|)=]|\$)"
  printf '%s' "$scan" 2>/dev/null | grep -Eq -- "$selects" 2>/dev/null && exit 0
  note="That ran a whole test lane. What to do next depends on the result. If a case failed for a reason unrelated to this change, rerun only that case (Go: -run; pytest: -k or a file path; Node: a file path). If no code changed, do not run the whole lane again; the result is already in this run's output. If the failure kept later steps of the lane from running, run the steps that were missed. After a fix, run the checks that fix touches first, then run the lane the repository requires once more on the version you will merge. If the repository requires the lane on every change, or requires the whole lane to pass before a commit, do what it requires."
  jq -nc --arg c "$note" --arg e "$event" '{hookSpecificOutput:{hookEventName:$e,additionalContext:$c}}'
  exit 0
fi
selects="$selects|(^|$sp)FULL=1($sp|\$)"
selects="$selects|(^|$sp)CCL_BROAD_TEST_REASON=(user-request|ci-failure|repo-wide|repo-required)($sp|\$)"
printf '%s' "$scan" 2>/dev/null | grep -Eq -- "$selects" 2>/dev/null
[ $? -eq 1 ] || exit 0

# A named file or directory selects, unless it is a glob or a Go package tree.
# Only "the last grep found nothing, and the filter before it ran cleanly" means
# no selector. A match, a grep error at either stage, or SIGPIPE after an early
# match allows.
words=$(printf '%s' "$scan" 2>/dev/null | tr -s '[:space:]' '\n' 2>/dev/null) || exit 0
printf '%s\n' "$words" 2>/dev/null | grep -Ev '[*]|\.\.\.$' 2>/dev/null \
  | grep -Eq '(\.test\.|\.spec\.|_test\.(go|py)|(^|/)test_[^/]*\.py|::|(^|/)tests?/[^/]|(^|/)__tests__/)' 2>/dev/null
st=("${PIPESTATUS[@]}")
[ "${st[2]}" -eq 1 ] && [ "${st[1]}" -le 1 ] || exit 0

reason="Blocked: this runs a whole group of tests. Nothing was run. CI usually runs the full set, so run only the tests your change affects: -run for Go, -k or a file path for pytest, a file path or --test-name-pattern for Node and front-end tests. If the repository has an entry such as RUN=, use it.
If you do need the whole group, run the command again with the reason in front: CCL_BROAD_TEST_REASON=user-request (the user asked for it), ci-failure (investigating a CI failure), repo-wide (the change affects the whole repository) or repo-required (the repository requires this run locally)."

jq -nc --arg r "$reason" \
  '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"deny",permissionDecisionReason:$r}}'
exit 0
