# Source-only merge guard scanner. Reads cmd and cwd, sets masked and verdicts.

# Does any single quoted span of the raw command look like a GraphQL merge
# MUTATION? Per-span check (must contain `mutation` AND a merge-mutation
# name) so a compound command that merely MENTIONS the identifier in an
# unrelated quoted value (commit message, note body) cannot trip it.
graphql_merge_mutation() { # $1 = ERE of mutation names
  printf '%s\n' "$cmd" | grep -Eo '"[^"]*"|'"'[^']*'" | grep -E 'mutation' | grep -Eq "$1"
}

# Print the numeric MR/PR id when a raw HTTP URL is exactly one supported
# platform merge endpoint. The detector deliberately accepts any non-empty
# host (internal and public installations share authorization semantics),
# strips query/fragment without percent-decoding, and rejects path prefixes.
http_merge_id() { # $1 = normalized URL operand
  hurl="$1"
  case "$hurl" in
    [Hh][Tt][Tt][Pp]://*|[Hh][Tt][Tt][Pp][Ss]://*) ;;
    *) return 1 ;;
  esac
  authority_path="${hurl#*://}"
  authority="${authority_path%%/*}"
  [ -n "$authority" ] && [ "$authority_path" != "$authority" ] || return 1
  hostport="${authority##*@}"
  case "$hostport" in
    \[*\]*) host="${hostport#\[}"; host="${host%%\]*}" ;;
    *) host="${hostport%%:*}" ;;
  esac
  [ -n "$host" ] || return 1
  hpath="/${authority_path#*/}"
  hpath="${hpath%%\#*}"
  hpath="${hpath%%\?*}"
  mid=$(printf '%s\n' "$hpath" | sed -nE 's#^/api/v4/projects/[^/]+/merge_requests/([1-9][0-9]*)/merge/?$#\1#p')
  if [ -z "$mid" ]; then
    mid=$(printf '%s\n' "$hpath" | sed -nE 's#^/api/v3/repos/[^/]+/[^/]+/pulls/([1-9][0-9]*)/merge/?$#\1#p')
  fi
  if [ -z "$mid" ]; then
    mid=$(printf '%s\n' "$hpath" | sed -nE 's#^/repos/[^/]+/[^/]+/pulls/([1-9][0-9]*)/merge/?$#\1#p')
  fi
  [ -n "$mid" ] || return 1
  printf '%s\n' "$mid"
}

# Lazily resolve the hook-cwd repository baselines on demand. Platform CLI/HTTP
# merge arms (gh, glab, tea, hub, curl/wget) deny merges unconditionally without
# consulting branch names; only git push/merge/pull and the post-loop
# unset-origin/HEAD warning read these variables.
ensure_base_git_context() {
  [ "$base_git_loaded" = 1 ] && return 0
  base_git_loaded=1
  if git -C "$cwd" rev-parse --git-dir >/dev/null 2>&1; then
    git -C "$cwd" config --get remote.origin.url >/dev/null 2>&1 && base_origin_exists=1
    base_default_branch=$(git -C "$cwd" symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null | sed 's|^origin/||')
  fi
  base_current_branch=$(git -C "$cwd" rev-parse --abbrev-ref HEAD 2>/dev/null)
  origin_exists="$base_origin_exists"
}

# Is this token the default-branch name? When the repo's default IS resolved
# (origin/HEAD), gate on that value alone — hardcoding main|master on top
# would over-block an ordinary non-default branch literally named `main`
# (common during trunk migrations). The main|master union is only the
# fallback for the unresolved case (which warns visibly below).
is_default_name() {
  if [ "${seg_git_loaded:-0}" = 0 ]; then
    ensure_base_git_context
    default_branch="$base_default_branch"
    origin_flag="$base_origin_exists"
  fi
  if [ -n "$default_branch" ]; then
    [ "$1" = "$default_branch" ]
  elif [ "$origin_flag" = 1 ]; then
    # Origin exists but its default is unresolved: gate the COMMON
    # default-branch names, not just main|master — dev/develop/trunk are
    # integration branches in the wild and essentially never casual feature
    # branches, so the over-block risk is negligible next to the bypass
    # risk (and the visible warning below explains the narrowing).
    case "$1" in
      main|master|dev|develop|trunk) return 0 ;;
      *) return 1 ;;
    esac
  else
    # No origin remote (local-only repo): no remote MR flow to protect —
    # keep the narrow main|master set so a local branch named dev/trunk
    # is not blocked without any warning surface.
    case "$1" in
      main|master) return 0 ;;
      *) return 1 ;;
    esac
  fi
}

# Print the command with every quoted span made safe for the line-based masking in
# merge_guard_scan: a quote or newline INSIDE a span becomes a neutral character,
# so `"Bob's"` cannot pair its apostrophe with a later one and hide what is between.
# Fails when the pairing is not certain (an escaped quote, `$'`, a heredoc, a quote
# in a comment, nested quotes or several lines in a substitution, an open quote) or
# a line continues.
merge_guard_plain_quotes() {
  awk '
BEGIN { RS = "\001"; q = sprintf("%c", 39) }
{
  n = length($0); state = ""; out = ""; prev = " "
  for (i = 1; i <= n; i++) {
    c = substr($0, i, 1); d = substr($0, i + 1, 1)
    if (state == "") {
      if (c == "\\") {
        if (d == q || d == "\"" || d == "\n") exit bad = 1
        out = out c d; i++; prev = "x"; continue
      }
      if (c == "$" && d == q) exit bad = 1
      if (c == "<" && d == "<") {
        if (substr($0, i + 2, 1) != "<") exit bad = 1
        out = out "<<<"; i += 2; prev = " "; continue
      }
      if (c == "#" && prev ~ /[[:space:];|&()]/) {
        rest = substr($0, i); sub(/\n.*/, "", rest)
        if (index(rest, q) || index(rest, "\"")) exit bad = 1
      }
      if (c == q || c == "\"") { state = c; from = i }
      out = out c; prev = c; continue
    }
    if (c == state) {
      if (c == "\"") {
        span = substr($0, from, i - from)
        opened = gsub(/\(/, "", span); closed = gsub(/\)/, "", span)
        ticks = gsub(/`/, "", span)
        if (ticks % 2 || (span ~ /\$/ && opened != closed)) exit bad = 1
        if (span ~ /\n/ && (ticks || (span ~ /\$/ && opened))) exit bad = 1
      }
      state = ""; out = out c; prev = "x"; continue
    }
    if (state == "\"" && c == "\\") {
      if (d == "\n") exit bad = 1
      out = out "XX"; i++; continue
    }
    if (c == q || c == "\"") c = "X"
    else if (c == "\n") c = " "
    out = out c
  }
  if (state != "") exit bad = 1
  printf "%s", out
}
END { exit bad }
'
}

merge_guard_scan() {
# Default branch of the repo at cwd; empty when cwd is not a git repo.
# origin/HEAD is the only per-repo authoritative signal, and it is frequently
# unset on cloned/CI repos (needs an explicit `git remote set-head`).
# Deliberately NO init.defaultBranch fallback: that is a new-repo template
# knob (often set globally on the host) and does not describe THIS repo's
# default — using it would silently mask the unresolved state. When the repo
# has an origin remote but origin/HEAD is unresolvable, the gate narrows to
# main|master and that degradation is made VISIBLE (warning below), not
# silent, or a develop/trunk-default repo bypasses the gate unnoticed.
default_branch=""
current_branch=""
origin_exists=0
origin_flag=0
base_default_branch=""
base_current_branch=""
base_origin_exists=0
base_git_loaded=0

# Quote handling, two-step: (1) quoted spans containing whitespace or shell
# metacharacters (prose: commit messages, MR titles) become QUOTED so
# `git commit -m "revert glab mr merge"` cannot false-positive; (2) remaining
# quotes around single words are stripped so `git push origin "main"` still
# resolves to the branch name instead of hiding behind the mask.
# Heredoc bodies stay a known best-effort gap.
# Stage 0 folds a backslash-escaped redirection metachar (`\<`, `\>`, `\&`) to a
# neutral letter: the shell passes it as a LITERAL word char, not syntax, so a
# refspec like `feature\>:main` (→ `feature>:main`, which targets `main`) or a
# bare `feature\> main` must not be read as a redirection later. Scoped to only
# `<>&` so an escaped command word (`\git`, a routine alias-bypass spelling)
# keeps its backslash for the `${1#\\}` normalization below and is unaffected.
# Order matters: fold escapes; strip query/fragment from a quoted single-word
# HTTP URL before the segment splitter can mistake its literal `&` for shell
# syntax; then unwrap single-word quotes (left-to-right pair consumption); then
# mask remaining metachar spans. A "span-with-whitespace" pattern run first
# would cross-pair a closing quote with the next opening one.
# A help spelling is released below only when the quotes around it pair exactly;
# otherwise the text is masked as written and the help spelling keeps its deny.
to_mask="$cmd"
help_released=0
help_spelling="(merge|accept)[[:space:]]+[\"']?(--help|-h)"
if [[ "$cmd" =~ $help_spelling ]] \
   && plain=$(printf '%s' "$cmd" | merge_guard_plain_quotes 2>/dev/null) && [ -n "$plain" ]; then
  to_mask="$plain"
  help_released=1
fi
masked=$(printf '%s' "$to_mask" | sed -E \
  -e 's/\\([<>&])/X/g' \
  -e 's/>\|/>/g' \
  -e 's#"([Hh][Tt][Tt][Pp][Ss]?://[^"[:space:]?#]*)([?#][^"]*)"#"\1"#g' \
  -e "s#'([Hh][Tt][Tt][Pp][Ss]?://[^'[:space:]?#]*)([?#][^']*)'#'\\1'#g" \
  -e 's/"([^"[:space:];|&<>()]*)"/\1/g' \
  -e "s/'([^'[:space:];|&<>()]*)'/\\1/g" \
  -e 's/"[^"]*"/QUOTED/g' \
  -e "s/'[^']*'/QUOTED/g")
# A merge subcommand followed by nothing but its help flag prints help and merges
# nothing, so that one spelling becomes `true` and the rest of the command is
# judged as usual. Only `2>&1` or a /dev/null redirect may follow,
# up to `;`, `|`, `)`, `&&` or the line end: any other word could still turn the
# call into a merge (`--help --help=false 45`), so it keeps DENY_HELP. This runs
# before the segment split, which would tear `2>&1` away from the words after it.
if [ "$help_released" = 1 ]; then
  masked=$(printf '%s\n' "$masked" | sed -E \
    -e ':a' \
    -e 's#(^|[[:space:];|&(])(gh[[:space:]]+pr[[:space:]]+merge|glab[[:space:]]+mr[[:space:]]+(merge|accept))[[:space:]]+(--help|-h)([[:space:]]+(2>&1|[12]?>/dev/null))*[[:space:]]*($|[;|)]|&&)#\1true \7#' \
    -e 'ta')
fi
# `>|` (clobber-override) is redirection-equivalent to `>`, but its `|` would be
# torn by the `tr ';|&(){}'` segment split below and strand the command word in
# a fragment (e.g. `git merge>|/log --ff-only origin/main` → the sync's flags
# split off, leaving a bare `git merge`). Fold it to `>` before the split. The
# `&`-bearing fd-dup operators (`2>&1`, `&>`) have the same tearing property but
# stay a declared best-effort gap — see the header — because normalizing them is
# ambiguous (the digit/`&` also carry fd meaning), whereas `>|`→`>` is exact.

# Walk simple-command segments (;, |, &&, ||, &, newlines, parens).
# Cross-segment state: `cd` moves the effective cwd for LATER segments
# (so `cd ../main-checkout && git push` is judged in the target repo), and
# `git checkout <branch>` / `git switch <branch>` moves the effective
# current branch (so `git checkout main && git merge feature` denies).
# The state lives inside the pipeline subshell — sequential by design.
eff_cwd="$cwd"
prev_cwd=""     # last dir before the most recent cd/pushd (for `cd -`)
eff_branch=""   # empty = ask the repo at eff_cwd
# Verdicts are TYPED: DENY_GIT (direct default-branch advancement — never
# released by the valve; emitting it breaks the walk, nothing can weaken it)
# vs DENY_MR (platform merge — valve-eligible; emitting it does NOT break,
# so a later DENY_GIT segment in the same compound command still registers).
# Collected via a temp file, not $(...): macOS bash 3.2 cannot parse case
# patterns inside command substitution. mktemp failure → fail-open (allow)
# with a VISIBLE degrade warning, same class as the jq/git degrades above —
# never a silent unenforced gate.
vfile=$(mktemp "${TMPDIR:-/tmp}/merge-guard-verdict.XXXXXX" 2>/dev/null) || {
  printf '{"systemMessage":"⚠️ merge-authorization guard degraded: mktemp failed; merge gate NOT enforced for this command"}\n'
  exit 0
}
printf '%s\n' "$masked" | tr ';|&(){}' '\n' | while IFS= read -r seg; do
  # Strip leading whitespace and env VAR=x / transparent wrapper prefixes.
  # Wrappers with their OWN arguments are walked properly: `timeout 30 git`,
  # `nice -n 10 git`, `sudo -u bob git`, `env -i FOO=1 git` all land on the
  # real command word instead of the wrapper's operand.
  set -- $seg
  # Reduce each token to the word the shell would hand the command, stripping
  # REDIRECTIONS so they are not miscounted as git refspec args — the real
  # defect was `git pull --ff-only origin main 2>&1 | tail -1` denying: the `&`
  # split left `… origin main 2>` and `2>` counted as a third (non-default)
  # refspec. Quote-masking already turned any quoted `>`/`<` into QUOTED, so a
  # surviving operator here is real unquoted shell syntax. For each token with
  # a `<`/`>`, split at the FIRST operator; `pre` is the word before it:
  #   • pre empty (operator-led `>file`, `<in`, bare `>`): a pure redirection →
  #     drop it; a bare operator also eats the following target word (`> file`).
  #   • pre has a non-digit (`main>/log`, `main2>/log`, `HEAD:main>/log`): a
  #     refspec/arg with an attached redirect → keep `pre`, drop the redirect.
  #     This is why `main>/log` still denies (keeps `main`) while `main2>/log`
  #     is allowed (keeps `main2`) — the shell lexes them exactly so.
  #   • pre all-digits (`2>`, `10>/dev/null`): a file descriptor ONLY after the
  #     git/glab/gh tool word (real plumbing like `2>&1`) → drop it; BEFORE the
  #     tool word an all-digit token is indistinguishable from a wrapper's
  #     numeric operand whose quotes were normalized away (`timeout '5'>/dev/null
  #     git …` → `timeout 5>/dev/null git …`), so keep it whole for the
  #     wrapper/command-word walk, or the wrapper would swallow `git`.
  # KNOWN best-effort gaps (footgun reminder, not an adversarial boundary — see
  # the header; each pinned by an allow-probe so a future tightening is visible):
  # a DIGIT-led redirection used as a command PREFIX that hides the command word
  # (`2>&1 git push…`, `10>/tmp/log git push…`), and heredoc bodies (`<<EOF`…).
  rfiltered=""; rskip=0; seen_tool=0
  for rtok in "$@"; do
    if [ "$rskip" = 1 ]; then rskip=0; continue; fi
    case "$rtok" in
      *[\<\>]*)
        pre="${rtok%%[<>]*}"; rest="${rtok#"$pre"}"
        case "$pre" in
          "")
            # operator-led: bare operator eats its target word; else drop whole
            case "$rtok" in
              \>|\>\>|\<|\<\<|\<\<\<|\<\>|\>\|) rskip=1; continue ;;
              *) continue ;;
            esac ;;
          *[!0-9]*)
            # word + attached redirect → keep the word, drop the redirect.
            # Deliberately NO rskip on a bare trailing operator (`main> file`):
            # the space-separated form already denies on the pre-existing path
            # (its target becomes a stray arg), so skipping the rskip loses
            # nothing and stays fail-closed.
            rfiltered="$rfiltered $pre"
            # the kept word may itself BE the tool (`git>/tmp/out pull …`) — mark
            # it before the `continue`, or a later `2>` stays unstripped and the
            # pull parser miscounts it (false-deny of a valid sync)
            bn="${pre##*/}"; bn="${bn#\\}"
            case "$bn" in git|glab|gh|curl|wget) seen_tool=1 ;; esac
            continue ;;
          *)
            # all-digit prefix: real fd only after the tool word
            if [ "$seen_tool" = 1 ]; then
              case "$rest" in
                \>|\>\>|\<|\<\>|\>\|) rskip=1; continue ;;
                *) continue ;;
              esac
            fi
            # before the tool word → wrapper operand; keep whole (fall through)
            ;;
        esac
        ;;
    esac
    bn="${rtok##*/}"; bn="${bn#\\}"
    case "$bn" in git|glab|gh|curl|wget) seen_tool=1 ;; esac
    rfiltered="$rfiltered $rtok"
  done
  set -- $rfiltered
  [ $# -eq 0 ] && continue
  seg_git_loaded=0
  while [ $# -gt 0 ]; do
    case "$1" in
      *=*) shift ;;
      # Transparent prefixes: they execute the following word as the command.
      # `exec`/`builtin` are POSIX special BUILTINS, not reserved words, so the
      # reserved-word completeness argument below does not reach them — an
      # earlier version of this fix claimed the class was closed while
      # `exec git push origin main` still ALLOWed. `eval` stays out of scope by
      # the header declaration (it takes a string to re-parse, not a command).
      command|nohup|time|exec|builtin) shift ;;
      # Leading shell keywords left by tokenizing on ;|&(){} — a loop/if body
      # `for id in …; do glab mr merge …; done` splits to a `do glab …`
      # segment (challenge R2 P0). Strip them so the routine loop spelling is
      # still detected. (Dynamic merge COUNT under a loop stays a declared
      # best-effort gap — see the not-a-security-boundary header.)
      #
      # This list is the COMPLETE set, derived from the POSIX reserved-word list
      # (`! { } case do done elif else esac fi for if in then until while`) by
      # asking which members can sit immediately before a simple command in a
      # segment this tokenizer produces — NOT another word added because someone
      # found one more bypass. `for`/`in`/`case` are followed by a word list, not
      # a command; `fi`/`done`/`esac` terminate; `{`/`}` are already tokenizer
      # delimiters. That leaves exactly these eight.
      #
      # An earlier version stripped only `do|then|else|elif`, so every one of
      # these was a silent bypass of a gate whose whole job is to stop an
      # unauthorized merge — `if <merge>; then …; fi` and `! <push to main>` are
      # ordinary scripted spellings, not the eval/subshell obfuscation the header
      # declares out of scope:
      #   if glab mr merge 546 --yes; then echo ok; fi   -> was ALLOW, now DENY
      #   while glab mr merge 546 --yes; do echo x; done -> was ALLOW, now DENY
      #   ! git push origin main                         -> was ALLOW, now DENY
      do|then|else|elif|if|while|until|'!') shift ;;
      env)
        shift
        while [ $# -gt 0 ]; do
          case "$1" in
            -u|--unset) if [ $# -ge 2 ]; then shift 2; else shift; fi ;;
            -*) shift ;;
            *=*) shift ;;
            *) break ;;
          esac
        done
        ;;
      sudo|doas)
        shift
        while [ $# -gt 0 ]; do
          case "$1" in
            -u|-g|-h|-p) if [ $# -ge 2 ]; then shift 2; else shift; fi ;;
            -*) shift ;;
            *) break ;;
          esac
        done
        ;;
      nice)
        shift
        while [ $# -gt 0 ]; do
          case "$1" in
            -n|--adjustment) if [ $# -ge 2 ]; then shift 2; else shift; fi ;;
            -*) shift ;;
            *) break ;;
          esac
        done
        ;;
      timeout)
        shift
        while [ $# -gt 0 ]; do
          case "$1" in
            -k|--kill-after|-s|--signal) if [ $# -ge 2 ]; then shift 2; else shift; fi ;;
            -*) shift ;;
            *) break ;;
          esac
        done
        [ $# -gt 0 ] && shift   # the DURATION operand
        ;;
      *) break ;;
    esac
  done
  [ $# -eq 0 ] && continue

  # Normalize the command word: `\git` and `/usr/bin/git` are routine
  # spellings of the same tool, not obfuscation — match on the basename.
  cmdword="${1#\\}"; cmdword="${cmdword##*/}"

  case "$cmdword" in
    cd|pushd)
      t="${2:-}"
      [ -z "$t" ] && { [ "$cmdword" = "cd" ] && { prev_cwd="$eff_cwd"; eff_cwd="$HOME"; }; eff_branch=""; continue; }
      case "$t" in
        /*) prev_cwd="$eff_cwd"; eff_cwd="$t" ;;
        -)
          # cd - : swap with the tracked previous dir (routine one-hop use);
          # without one tracked, keep the current context.
          if [ -n "$prev_cwd" ]; then
            t="$eff_cwd"; eff_cwd="$prev_cwd"; prev_cwd="$t"
          fi
          ;;
        *) prev_cwd="$eff_cwd"; eff_cwd="$eff_cwd/$t" ;;
      esac
      eff_branch=""
      continue
      ;;
    popd)
      # Single-level pushd/popd is the routine pattern; restore hook cwd.
      prev_cwd="$eff_cwd"
      eff_cwd="$cwd"
      eff_branch=""
      continue
      ;;
    curl|wget)
      tool="$cmdword"; shift
      explicit_method=""; method_conflict=0; upload_seen=0; next_seen=0
      operand_ambiguous=0; merge_count=0; first_mid=""
      while [ $# -gt 0 ]; do
        case "$1" in
          -X|--request)
            if [ "$tool" != curl ]; then
              if [ $# -ge 2 ]; then shift 2; else shift; fi
            elif [ $# -ge 2 ]; then
              next_method=$(printf '%s' "$2" | tr '[:lower:]' '[:upper:]')
              explicit_method="$next_method"; shift 2
            else method_conflict=1; shift
            fi
            ;;
          --method)
            if [ "$tool" != wget ]; then
              if [ $# -ge 2 ]; then shift 2; else shift; fi
            elif [ $# -ge 2 ]; then
              next_method=$(printf '%s' "$2" | tr '[:lower:]' '[:upper:]')
              if [ -n "$explicit_method" ] && [ "$explicit_method" != "$next_method" ]; then method_conflict=1; fi
              explicit_method="$next_method"; shift 2
            else method_conflict=1; shift
            fi
            ;;
          -X?*)
            if [ "$tool" = curl ]; then
              next_method=$(printf '%s' "${1#-X}" | tr '[:lower:]' '[:upper:]')
              explicit_method="$next_method"
            fi
            shift
            ;;
          --request=*)
            if [ "$tool" = curl ]; then
              next_method=$(printf '%s' "${1#*=}" | tr '[:lower:]' '[:upper:]')
              explicit_method="$next_method"
            fi
            shift
            ;;
          --method=*)
            if [ "$tool" = wget ]; then
              next_method=$(printf '%s' "${1#*=}" | tr '[:lower:]' '[:upper:]')
              if [ -n "$explicit_method" ] && [ "$explicit_method" != "$next_method" ]; then method_conflict=1; fi
              explicit_method="$next_method"
            fi
            shift
            ;;
          -T|--upload-file)
            [ "$tool" = curl ] && upload_seen=1
            if [ $# -ge 2 ]; then shift 2; else shift; fi
            ;;
          -T?*) [ "$tool" = curl ] && upload_seen=1; shift ;;
          --upload-file=*) [ "$tool" = curl ] && upload_seen=1; shift ;;
          -O|--output-document)
            if [ "$tool" = wget ] && [ $# -ge 2 ]; then shift 2; else shift; fi
            ;;
          --output-document=*) shift ;;
          -s|--silent)
            if [ "$tool" = curl ]; then
              shift
            else
              if [ $# -ge 2 ] && http_merge_id "$2" >/dev/null; then operand_ambiguous=1; fi
              shift
            fi
            ;;
          -x)
            if [ "$tool" = curl ] && [ $# -ge 2 ]; then shift 2; else shift; fi
            ;;
          --doh-url|--proxy|--preproxy)
            if [ "$tool" = curl ]; then
              if [ $# -ge 2 ]; then shift 2; else shift; fi
            else
              if [ $# -ge 2 ] && http_merge_id "$2" >/dev/null; then operand_ambiguous=1; fi
              shift
            fi
            ;;
          -x?*) shift ;;
          --doh-url=*|--proxy=*|--preproxy=*)
            if [ "$tool" = curl ]; then
              shift
            else
              if http_merge_id "${1#*=}" >/dev/null; then operand_ambiguous=1; fi
              shift
            fi
            ;;
          -A|--user-agent)
            if [ $# -ge 2 ]; then shift 2; else shift; fi
            ;;
          -A?*|--user-agent=*) shift ;;
          -H|-d)
            if [ "$tool" = curl ] && [ $# -ge 2 ]; then shift 2; else shift; fi
            ;;
          --header|--data|--data-ascii|--data-binary|--data-raw|--data-urlencode|--json|-o|--output|-e|--referer|--post-data|--post-file|--body-data|--body-file)
            if [ $# -ge 2 ]; then shift 2; else shift; fi
            ;;
          -H?*|-d?*|-o?*|-e?*|--header=*|--data=*|--data-ascii=*|--data-binary=*|--data-raw=*|--data-urlencode=*|--json=*|--output=*|--referer=*|--post-data=*|--post-file=*|--body-data=*|--body-file=*) shift ;;
          --next) [ "$tool" = curl ] && next_seen=1; shift ;;
          --url)
            if [ "$tool" = curl ] && [ $# -ge 2 ]; then
              if candidate_mid=$(http_merge_id "$2"); then
                merge_count=$((merge_count+1)); [ -n "$first_mid" ] || first_mid="$candidate_mid"
              fi
            fi
            if [ $# -ge 2 ]; then shift 2; else shift; fi
            ;;
          --url=*)
            if [ "$tool" = curl ] && candidate_mid=$(http_merge_id "${1#--url=}"); then
              merge_count=$((merge_count+1)); [ -n "$first_mid" ] || first_mid="$candidate_mid"
            fi
            shift
            ;;
          [Hh][Tt][Tt][Pp]://*|[Hh][Tt][Tt][Pp][Ss]://*)
            if candidate_mid=$(http_merge_id "$1"); then
              merge_count=$((merge_count+1)); [ -n "$first_mid" ] || first_mid="$candidate_mid"
            fi
            shift
            ;;
          -*)
            candidate_value=""
            case "$1" in
              *=*) candidate_value="${1#*=}" ;;
              *) [ $# -ge 2 ] && candidate_value="$2" ;;
            esac
            if [ -n "$candidate_value" ] && http_merge_id "$candidate_value" >/dev/null; then
              operand_ambiguous=1
            fi
            shift
            ;;
          *) shift ;;
        esac
      done
      method="$explicit_method"
      [ -n "$method" ] || { [ "$upload_seen" = 1 ] && method=PUT || method=GET; }
      if [ "$operand_ambiguous" = 1 ] && { [ "$method" = PUT ] || [ "$method_conflict" = 1 ]; }; then
        echo DENY_HTTP_AMBIGUOUS
      elif [ "$merge_count" -gt 0 ]; then
        if [ "$method_conflict" = 1 ] || { [ "$next_seen" = 1 ] && { [ -n "$explicit_method" ] || [ "$upload_seen" = 1 ]; }; }; then
          echo DENY_HTTP_AMBIGUOUS
        else
          if [ "$method" = PUT ]; then
            echo "DENY_MR $first_mid SPELLOK"
            [ "$merge_count" -gt 1 ] && echo "DENY_MR $first_mid SPELLOK"
          fi
        fi
      fi
      ;;
    glab|gh)
      tool="$cmdword"; shift
      # Skip global flags before the subcommand (`gh -R owner/repo pr merge`);
      # value-taking globals also skip their value. `shift 2` is guarded so a
      # trailing value-flag cannot leave $@ unchanged and spin the loop.
      # retarget: an explicit -R/--repo/--hostname redirects the platform
      # call away from the cwd repo — a number-bound grant must not release
      # it (the bound number is only meaningful in the discussed repo).
      retarget=0
      while [ $# -gt 0 ]; do
        case "$1" in
          -R|--repo|--host|--hostname) retarget=1; if [ $# -ge 2 ]; then shift 2; else shift; fi ;;
          -R=*|--repo=*|--host=*|--hostname=*) retarget=1; shift ;;
          -*) shift ;;
          *) break ;;
        esac
      done
      # Each merge-executing SEGMENT emits exactly ONE verdict (hit=1 gate
      # below): the valve's exactly-one-merge check counts DENY_MR lines,
      # so double-emitting for one call (REST regex + GraphQL span check)
      # would over-deny a legitimate single merge. Auto-merge/queued
      # spellings become DENY_AUTO — NEVER released by the valve: even an
      # authorized landing must merge immediately, not schedule (worktree-
      # isolation merge protocol).
      # hit: this segment executes a platform merge. auto: it schedules/
      # queues or bypasses checks (never released). spell: SPELLOK when the
      # spelling is guaranteed-immediate (glab explicit --auto-merge=false;
      # gh explicit strategy; REST/GraphQL calls are immediate by API
      # semantics). mid: the merge target id when statically extractable
      # ("?" otherwise) — matched against a number-bound grant below.
      hit=0; auto=0; spell=SPELLBAD; mid="?"; multi_seg=0; help=0
      if [ "$tool" = "glab" ]; then
        # `accept` is glab's documented alias of `mr merge` (same help text).
        if [ "${1:-}" = "mr" ] && { [ "${2:-}" = "merge" ] || [ "${2:-}" = "accept" ]; }; then
          hit=1; shift 2
          while [ $# -gt 0 ]; do
            case "$1" in
              --auto-merge=false) spell=SPELLOK ;;
              --auto-merge|--auto-merge=*|--when-pipeline-succeeds*) auto=1 ;;
              -R|--repo|--host|--hostname) retarget=1; [ $# -ge 2 ] && shift ;;
              -R=*|--repo=*|--host=*|--hostname=*) retarget=1 ;;
              # value-taking flags: consume the value so it is not mistaken
              # for the MR id positional (`glab mr merge --sha abc 546`).
              --sha|-m|--message|--squash-message) [ $# -ge 2 ] && shift ;;
              -h|--help) help=1 ;;
              -*) : ;;
              *)
                if [ "$mid" = "?" ] && [ -z "${id_seen:-}" ]; then
                  id_seen=1
                  t="${1#!}"; t="${t##*#}"
                  case "$t" in
                    *[!0-9]*)
                      mid=$(printf '%s' "$t" | sed -n 's|.*/merge_requests/\([0-9][0-9]*\)$|\1|p')
                      [ -n "$mid" ] || mid="?"
                      ;;
                    "") ;;
                    *) mid="$t" ;;
                  esac
                fi
                ;;
            esac
            shift
          done
          unset id_seen
        elif [ "${1:-}" = "api" ]; then
          # Scan the MASKED segment: single-word quoted API paths survive the
          # mask (quotes stripped), while prose values with whitespace (e.g.
          # -f body="see merge_requests/9/merge") are already QUOTED and
          # cannot false-positive here.
          # Left boundary: path/URL starts ('/', '=', space, quote, start) —
          # not a word char or '-', so `note=see-merge_requests/9/merge`
          # (a mere reference inside a value) cannot trip it.
          if printf '%s' "$seg" | grep -Eq '(^|[^a-zA-Z0-9_.-])merge_requests/[^ /]+/merge([^a-zA-Z_-]|$)'; then
            hit=1
            # REST release needs the explicit mutating method: glab/gh api
            # default to GET, and a GET to the merge endpoint must not burn
            # the one-shot grant (final-review P2).
            printf '%s' "$seg" | grep -Eiq '(-X|--method)[= ]*(PUT|POST)' && spell=SPELLOK
            mid=$(printf '%s' "$seg" | sed -n 's|.*[^a-zA-Z0-9_.-]merge_requests/\([0-9][0-9]*\)/merge.*|\1|p')
            [ -n "$mid" ] || mid="?"
          fi
          # GraphQL merge mutation: quoted query bodies are prose-masked, so
          # check quoted spans of the raw command (per-span, mutation-scoped)
          # plus the masked segment for unquoted single-word forms. Gated on
          # the SEGMENT actually calling a graphql endpoint, so a mutation
          # string quoted inside an unrelated REST body (issue note, comment)
          # cannot classify that segment as a merge (challenge round-2 P2).
          if printf '%s' "$seg" | grep -qi 'graphql'; then
            if printf '%s' "$seg" | grep -q 'mergeRequestAccept' \
               || graphql_merge_mutation 'mergeRequestAccept'; then
              hit=1; spell=SPELLOK
              # Multi-alias undercount (challenge R2 P0): a single GraphQL body
              # can carry several aliased mergeRequestAccept fields → several
              # platform merges. If more than one merge mutation appears, mark
              # the segment multi so the exactly-one-per-command guard trips.
              [ "$(printf '%s' "$cmd" | grep -o 'mergeRequestAccept' | grep -c .)" -gt 1 ] && multi_seg=1
            fi
          fi
          if [ "$hit" = 1 ]; then
            # REST auto-merge params (merge_when_pipeline_succeeds / auto_merge)
            printf '%s' "$seg" | grep -Eq 'merge_when_pipeline_succeeds=(true|1)|auto_merge=(true|1)' && auto=1
          fi
        fi
      else
        if [ "${1:-}" = "pr" ] && [ "${2:-}" = "merge" ]; then
          hit=1; shift 2
          while [ $# -gt 0 ]; do
            case "$1" in
              --auto|--auto=true) auto=1 ;;
              --admin) auto=1 ;;    # bypasses checks/queue: never released
              --merge|--squash|--rebase) spell=SPELLOK ;;
              -R|--repo) retarget=1; [ $# -ge 2 ] && shift ;;
              -R=*|--repo=*) retarget=1 ;;
              # value-taking flags: consume the value so it is not mistaken
              # for the PR id positional.
              -b|--body|-F|--body-file|-t|--subject|--match-head-commit|-A|--author-email) [ $# -ge 2 ] && shift ;;
              -h|--help) help=1 ;;
              -*) : ;;
              *)
                if [ "$mid" = "?" ] && [ -z "${id_seen:-}" ]; then
                  id_seen=1
                  t="${1#!}"; t="${t##*#}"
                  case "$t" in
                    *[!0-9]*)
                      mid=$(printf '%s' "$t" | sed -n 's|.*/pull/\([0-9][0-9]*\)$|\1|p')
                      [ -n "$mid" ] || mid="?"
                      ;;
                    "") ;;
                    *) mid="$t" ;;
                  esac
                fi
                ;;
            esac
            shift
          done
          unset id_seen
        elif [ "${1:-}" = "api" ]; then
          # GitHub merge-API mirror of the glab path: pulls/<n>/merge.
          if printf '%s' "$seg" | grep -Eq '(^|[^a-zA-Z0-9_.-])pulls/[^ /]+/merge([^a-zA-Z_-]|$)'; then
            hit=1
            # Same mutating-method requirement as the glab REST path.
            printf '%s' "$seg" | grep -Eiq '(-X|--method)[= ]*(PUT|POST)' && spell=SPELLOK
            mid=$(printf '%s' "$seg" | sed -n 's|.*[^a-zA-Z0-9_.-]pulls/\([0-9][0-9]*\)/merge.*|\1|p')
            [ -n "$mid" ] || mid="?"
          fi
          # GraphQL merge mutations — segment-gated like the glab side.
          if printf '%s' "$seg" | grep -qi 'graphql'; then
            if printf '%s' "$seg" | grep -q 'mergePullRequest' \
               || graphql_merge_mutation 'mergePullRequest'; then
              hit=1; spell=SPELLOK
              # Multi-alias undercount (challenge R2 P0): see the glab side.
              [ "$(printf '%s' "$cmd" | grep -o 'mergePullRequest' | grep -c .)" -gt 1 ] && multi_seg=1
            fi
            # enablePullRequestAutoMerge schedules an auto-merge: always AUTO.
            if printf '%s' "$seg" | grep -q 'enablePullRequestAutoMerge' \
               || graphql_merge_mutation 'enablePullRequestAutoMerge'; then
              hit=1; auto=1
            fi
          fi
        fi
      fi
      if [ "$hit" = 1 ]; then
        # Explicit repo retargeting makes the static id meaningless for a
        # number-bound grant (546 in ANOTHER repo is a different MR): force
        # the id unresolvable so bound grants deny (unbound grants keep the
        # agent-side duty to target the discussed MR — documented residual).
        [ "$retarget" = 1 ] && mid="?"
        # The bare help spelling was already replaced above. A help flag mixed
        # with other words most likely prints help too, but that is not proven;
        # deny it without touching any grant. A help token taken as a
        # known flag's value never reaches here, and an unknown value-taking
        # flag only makes this deny a real merge, never release one.
        if [ "$help" = 1 ]; then echo DENY_HELP; elif [ "$auto" = 1 ]; then echo DENY_AUTO; else
          echo "DENY_MR $mid $spell"
          # A single segment carrying multiple aliased merge mutations emits a
          # second DENY_MR so the >1 exactly-one-per-command guard denies it.
          [ "$multi_seg" = 1 ] && echo "DENY_MR $mid $spell"
        fi
      fi
      ;;
    git)
      shift
      # Walk git global options. `-C <path>` REDIRECTS the repo the command
      # acts on — capture it so current/default-branch checks below evaluate
      # THAT repo, not the effective cwd (else `git -C /path/to/main merge
      # feat` from a feature worktree slips the on-default-branch checks).
      gdir="$eff_cwd"; used_C=0; inline_pd=""; gd_path=""; wt_path=""
      while [ $# -gt 0 ]; do
        case "$1" in
          -C)
            if [ $# -ge 2 ]; then
              case "$2" in /*) gdir="$2" ;; *) gdir="$gdir/$2" ;; esac
              used_C=1
              shift 2
            else shift; fi
            ;;
          -c)
            # Inline config counts: `git -c push.default=matching push` must
            # be judged with THAT value, not only the persisted repo config.
            if [ $# -ge 2 ]; then
              case "$2" in push.default=*) inline_pd="${2#push.default=}" ;; esac
              shift 2
            else shift; fi
            ;;
          # --git-dir/--work-tree retarget the acted-on repo like -C does.
          --git-dir=*) gd_path="${1#--git-dir=}"; shift ;;
          --git-dir) if [ $# -ge 2 ]; then gd_path="$2"; shift 2; else shift; fi ;;
          --work-tree=*) wt_path="${1#--work-tree=}"; shift ;;
          --work-tree) if [ $# -ge 2 ]; then wt_path="$2"; shift 2; else shift; fi ;;
          --*|-*) shift ;;
          *) break ;;
        esac
      done
      if [ -n "$wt_path" ] || [ -n "$gd_path" ]; then
        t="${wt_path:-$gd_path}"
        [ -z "$wt_path" ] && t="${t%/.git}"   # …/.git → its checkout dir
        case "$t" in /*) gdir="$t" ;; *) gdir="$gdir/$t" ;; esac
        used_C=1
      fi
      # Per-segment branch context (reset each segment): baselines when the
      # segment acts on the hook cwd, else ask the repo at gdir; a tracked
      # `git checkout`/`git switch` overrides the current branch unless the
      # segment -C-targets a different repo.
      # When a segment REDIRECTS the repo but the target cannot be resolved, the
      # branch context below silently falls back to the hook's cwd. That fallback is
      # right (an unknown target may well BE the default checkout, so assuming
      # otherwise would open the gate), but the resulting message then blames
      # "this command advances main" for what is really "I could not tell which repo
      # this is". The overwhelmingly common cause is an unexpanded shell variable —
      # `git -C "$WT" merge origin/main` — because this guard reads the command text
      # and cannot expand it. Tag it so the deny can say that instead.
      sub="${1:-}"; [ -n "$sub" ] && shift
      case "$sub" in
        checkout|switch)
          # Track the branch move for LATER segments in this command.
          [ "$used_C" = 1 ] && continue   # affects another repo, not eff_cwd
          nb=""
          for t in "$@"; do
            [ "$t" = "--" ] && break      # `checkout -- <paths>`: no branch move
            case "$t" in
              -*) continue ;;
            esac
            nb="$t"; break
          done
          [ -n "$nb" ] && eff_branch="$nb"
          continue
          ;;
        push|merge|pull)
          seg_git_loaded=1
          deny_git_tag="DENY_GIT"
          if [ "$gdir" = "$cwd" ]; then
            ensure_base_git_context
            default_branch="$base_default_branch"
            current_branch="$base_current_branch"
            origin_flag="$base_origin_exists"
          elif git -C "$gdir" rev-parse --git-dir >/dev/null 2>&1; then
            default_branch=$(git -C "$gdir" symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null | sed 's|^origin/||')
            current_branch=$(git -C "$gdir" rev-parse --abbrev-ref HEAD 2>/dev/null)
            origin_flag=0
            git -C "$gdir" config --get remote.origin.url >/dev/null 2>&1 && origin_flag=1
          else
            ensure_base_git_context
            default_branch="$base_default_branch"
            current_branch="$base_current_branch"
            origin_flag="$base_origin_exists"
            [ "$used_C" = 1 ] && deny_git_tag="DENY_GIT_UNRESOLVED"
          fi
          if [ -n "$eff_branch" ] && [ "$used_C" = 0 ]; then
            current_branch="$eff_branch"
          fi
          ;;
        *)
          continue
          ;;
      esac
      case "$sub" in
        push)
          # Positional #1 is the remote; #2+ are refspecs. argi tracks that
          # so `git push origin <feature>` counts as having a refspec while
          # `git push` / `git push origin` stay refspec-less.
          has_default_target=0; has_refspec=0; pushes_head=0; argi=0
          for t in "$@"; do
            case "$t" in
              # --all/--mirror push every branch, unavoidably incl. the default.
              --all|--mirror) has_default_target=1; continue ;;
              -*) continue ;;
            esac
            argi=$((argi+1))
            t="${t#+}"   # force-push refspec prefix (+main, +HEAD:main)
            case "$t" in
              *:*)
                has_refspec=1
                dest="${t##*:}"; dest="${dest#refs/heads/}"
                is_default_name "$dest" && has_default_target=1
                ;;
              HEAD) has_refspec=1; pushes_head=1 ;;
              *)
                t="${t#refs/heads/}"   # non-colon fully-qualified form
                is_default_name "$t" && has_default_target=1
                [ "$argi" -ge 2 ] && has_refspec=1
                ;;
            esac
          done
          [ "$has_default_target" = 1 ] && { echo "$deny_git_tag"; break; }
          # bare push / push origin / push origin HEAD while ON the default branch
          if [ -n "$current_branch" ] && is_default_name "$current_branch"; then
            { [ "$has_refspec" = 0 ] || [ "$pushes_head" = 1 ]; } && { echo "$deny_git_tag"; break; }
          fi
          # Refspec-less push from a NON-default branch can still advance the
          # default under non-simple push.default: `matching` pushes every
          # same-named branch (incl. the default), and `upstream`/`tracking`
          # pushes INTO whatever branch.<cur>.merge names.
          if [ "$has_refspec" = 0 ]; then
            pd=$(git -C "$gdir" config --get push.default 2>/dev/null)
            [ -n "$inline_pd" ] && pd="$inline_pd"
            [ "$pd" = "matching" ] && { echo "$deny_git_tag"; break; }
            if [ "$pd" = "upstream" ] || [ "$pd" = "tracking" ]; then
              up=$(git -C "$gdir" config --get "branch.$current_branch.merge" 2>/dev/null)
              up="${up#refs/heads/}"
              if [ -n "$up" ] && is_default_name "$up"; then echo "$deny_git_tag"; break; fi
            fi
          fi
          ;;
        merge)
          if [ -n "$current_branch" ] && is_default_name "$current_branch"; then
            # carve-out: fast-forward-only sync from origin/<default> is allowed
            ff_only=0; src_origin_default=0
            for t in "$@"; do
              [ "$t" = "--ff-only" ] && ff_only=1
              case "$t" in
                origin/*) is_default_name "${t#origin/}" && src_origin_default=1 ;;
              esac
            done
            { [ "$ff_only" = 1 ] && [ "$src_origin_default" = 1 ]; } || { echo "$deny_git_tag"; break; }
          fi
          ;;
        pull)
          # pull = fetch + merge INTO the current branch. On the default
          # branch: bare pull / pull <remote> / pull <remote> <default> is
          # upstream sync (allowed); an explicit NON-default branch arg
          # merges that branch into the default -> deny.
          if [ -n "$current_branch" ] && is_default_name "$current_branch"; then
            argn=0; deny_pull=0
            for t in "$@"; do
              case "$t" in
                -*) continue ;;
              esac
              argn=$((argn+1))
              if [ "$argn" -ge 2 ]; then
                t="${t#+}"; t="${t#refs/heads/}"
                src="${t%%:*}"   # refspec src decides what merges in
                is_default_name "$src" || deny_pull=1
              fi
            done
            [ "$deny_pull" = 1 ] && { echo "$deny_git_tag"; break; }
          fi
          ;;
      esac
      ;;
  esac
done >"$vfile"
verdicts=$(cat "$vfile" 2>/dev/null)
rm -f "$vfile"
}
