# A variable expansion immediately followed by a multibyte character: bash folds
# those bytes into the NAME, so `$arg（可用…）` reads a variable literally called
# `arg（可用…）`. Under `set -u` the script aborts with an unbound-variable error;
# without it the value AND the punctuation silently vanish. It hides in error
# branches and summary lines nobody exercises by hand, so only a static scan finds
# it. This class was already mechanized in the repo — but only over the ```bash
# blocks of one reference doc, so the repo's OWN scripts were never covered and
# both live instances survived (scripts/install.sh usage error: aborts instead of
# printing usage; Makefile prune-cache summary: prints mojibake instead of the
# version). Widened here to every tracked shell script plus the Makefile.
fullwidth_var_exempt="skills/multi-perspective-research/scripts/test-public-data-acquisition-recipes.sh"
fullwidth_files=()
while IFS= read -r f; do
  [ "$f" = "$fullwidth_var_exempt" ] && continue
  fullwidth_files+=("$f")
done < <(git -C "$root" ls-files '*.sh' 2>/dev/null)
[ -f "$root/Makefile" ] && fullwidth_files+=("Makefile")
if [ "${#fullwidth_files[@]}" -gt 0 ]; then
  fullwidth_hits="$(cd "$root" && ruby -e '
ARGV.each do |path|
  next unless File.file?(path)
  File.readlines(path, chomp: true).each_with_index do |line, idx|
    next if line.lstrip.start_with?("#")
    next unless line.match?(/\$[A-Za-z_][A-Za-z0-9_]*(?![A-Za-z0-9_])[^[:ascii:]]/)
    puts "#{path}:#{idx + 1}: #{line.strip}"
  end
end
' "${fullwidth_files[@]}" 2>&1)" || {
    echo "fullwidth_var_scan_error: scanner exited non-zero (fail-closed)" >&2
    exit 1
  }
  if [ -n "$fullwidth_hits" ]; then
    printf '%s\n' "$fullwidth_hits"
    echo "fullwidth_var_scan_failed: a variable expansion above is immediately followed by a multibyte character, so the shell reads it as part of the NAME; brace it as \${var}. Exempt by path only for deliberate negative fixtures." >&2
    exit 1
  fi
fi
echo "fullwidth_var_scan_ok (${#fullwidth_files[@]} files)"

# Anti-pattern 27 — repo/worktree identity decided by PATH SHAPE (see
# references/recurring-anti-patterns-checklist.md). A control that matches a git-dir
# against `*/worktrees/*` is predicating on the USER'S directory naming, not on git
# structure: a primary checkout living under a directory called `worktrees/` is misread
# as already-isolated, so an isolation/deny gate silently fails open. This promoted the
# checklist row to a gate because the class recurred twice (owner-dispatch state key,
# guard-edit-isolation deny bypass) within one day.
# Scope: executable shell under hooks/ and scripts/ — the surface where such a predicate
# makes a control decision. Excluded on purpose: `test_*.sh` / `test.sh` (a fixture
# legitimately asserts a git-dir CONTAINS the component, which is not a control
# decision), and WHOLE-LINE comments (the fix itself documents the banned spelling).
# A trailing comment or a string literal carrying the pattern IS flagged, deliberately:
# deciding "is this `#` a comment or part of a glob/string" needs a shell parser, and a
# half-parser is the kind of thing a later maintainer loosens after one false positive —
# which silently re-blinds the gate. The contract is therefore the simple checkable one:
# outside a whole-line comment, this literal must not appear in non-test shell here; put
# explanatory mentions on their own comment line (as these very lines do).
# The predicate requires a glob star on BOTH sides of the component, optionally quoted
# (`*/worktrees/*`, `*"/worktrees/"*`, `*'/worktrees/'*`) — that shape is a MATCH pattern,
# never an ordinary path, so a legitimate `rm -rf .work/worktrees/*` cleanup glob does not
# trip it. Matching bare `worktrees` + `*` instead would flag exactly such cleanup code.
# Recall limits — three, all deliberate and all stated so the contract is not overclaimed:
#   1. a fully dynamic pattern (`*"/$seg/"*`);
#   2. a pattern split across physical lines by a backslash continuation (the match is
#      per physical line; joining continuations first would move every reported line
#      number off the real source line, for a spelling nobody writes by accident);
#   3. `--absolute-git-dir` used as an identity key — the same call legitimately locates
#      the CURRENT worktree, so grepping it is false-positive-prone.
# Those stay checklist/challenge checks. This gate catches the literal spellings a
# developer writes by hand; it is not an obfuscation-proof barrier and does not claim to be.
# Traversal hardening — every leg here exists because the failure it prevents makes the
# gate print "ok" for a scan that did not happen, which is worse than no gate at all:
#   -print0/read -d ''  a newline in a file name would split into two non-existent paths
#                       and silently drop the real file
#   -L                  a symlinked hooks//scripts/ dir, or a symlinked .sh, is otherwise
#                       skipped entirely (`-type f` alone excludes symlinks)
#   find status check   a failed traversal (unreadable dir; a symlink loop where the find
#                       implementation reports one) must not read as "clean". Loop
#                       reporting is implementation-dependent — bfs was measured to be
#                       nondeterministic about it — so the pinned case is the unreadable
#                       dir; loops are caught only when find says so.
# Ordering is applied to the collected HITS, not the file list, so there is no `sort -z`
# portability assumption.
gid_hits=""
if [[ -d "$root/hooks" || -d "$root/scripts" ]]; then
  gid_list=$(mktemp "${TMPDIR:-/tmp}/ccl-skills-gid.XXXXXX") || { echo "git_identity_predicate_scan_error: mktemp failed" >&2; exit 1; }
  # Every normal and error path below removes this explicitly; the trap only covers a
  # signal or an unrelated `set -e` abort further down the checker.
  trap 'rm -f "${gid_list:-/dev/null}"' EXIT
  # Pass ONLY the roots that exist, so a non-zero find status always means a genuine walk
  # failure (symlink loop, unreadable dir) and never merely "one of the two is absent".
  # Gating the error on "both dirs exist" instead would silently accept a failed walk in
  # the common single-root repo — the same fail-open shape this gate exists to stop.
  gid_roots=()
  [[ -d "$root/hooks" ]] && gid_roots+=( "$root/hooks" )
  [[ -d "$root/scripts" ]] && gid_roots+=( "$root/scripts" )
  # if-guarded: under this script's `set -e`, a bare `find ...; rc=$?` would exit the
  # whole checker before the status is ever inspected (verified, not assumed).
  if find -L "${gid_roots[@]}" -name '*.sh' -type f -print0 > "$gid_list" 2>/dev/null; then
    gid_find_rc=0
  else
    gid_find_rc=$?
  fi
  if [[ "$gid_find_rc" -ne 0 ]]; then
    rm -f "$gid_list"
    echo "git_identity_predicate_scan_error: find exited $gid_find_rc walking ${gid_roots[*]#"$root"/} — the walk is INCOMPLETE, which is not the same as clean" >&2
    exit 1
  fi
  if gid_hits="$(ruby -e '# encoding: BINARY
    STDOUT.binmode
    STDERR.binmode
    root = ARGV.fetch(0).b
    list_path = ARGV.fetch(1)
    prefix = root.end_with?("/") ? root : (root + "/")
    pat = /\*[\x27"]?\/worktrees\/[\x27"]?\*/n
    comment_re = /\A[[:space:]]*#/n
    hits = []
    File.binread(list_path).split("\0").each do |file|
      next if file.empty?
      base = File.basename(file)
      next if base == "test.sh" || (base.start_with?("test_") && base.end_with?(".sh"))
      rel = file.start_with?(prefix) ? file[prefix.bytesize..] : file
      begin
        raw = File.binread(file)
      rescue SystemCallError => e
        warn "git_identity_predicate_scan_error: cannot read #{rel} (#{e.class}) — unreadable or I/O failure means the result is UNKNOWN, not clean"
        exit 2
      end
      raw.lines.each_with_index do |raw_line, idx|
        line = raw_line.delete_suffix("\n")
        next unless line.match?(pat)
        next if line.match?(comment_re)
        hits << "#{rel}:#{idx + 1}:#{line}"
      end
    end
    hits.sort.each { |h| STDOUT.write(h); STDOUT.write("\n") }
  ' "$root" "$gid_list")"; then
    gid_scan_rc=0
  else
    gid_scan_rc=$?
  fi
  rm -f "$gid_list"
  if [[ "$gid_scan_rc" -ne 0 ]]; then
    exit 1
  fi
  [[ -n "${gid_hits//[$'\n']/}" ]] && gid_hits+=$'\n'
fi
if [[ -n "${gid_hits//[$'\n']/}" ]]; then
  printf '%s' "$gid_hits"
  echo "git_identity_predicate_scan_failed: the lines above decide repo/worktree identity from a PATH NAME (\`*/worktrees/*\`), which the user's directory layout controls — a primary checkout under a \`worktrees/\`-named path is misread as isolated and the control fails open silently. Use git structure instead: identity => \`rev-parse --path-format=absolute --git-common-dir\`; is-linked-worktree => absolute-git-dir != common dir. See skill-extraction-workflow/references/recurring-anti-patterns-checklist.md (Anti-pattern 27)." >&2
  exit 1
fi
echo "git_identity_predicate_scan_ok"

# Anti-pattern 28 — process liveness decided by an EXISTENCE test that a corpse answers
# (see references/recurring-anti-patterns-checklist.md). A pid whose process has exited
# but has not been reaped is still in the process table: it answers `kill -0`, and its
# ppid still reads — as 1 once it is reparented. A check that concludes "alive" or
# "orphaned and alive" from existence alone therefore says yes about a corpse, while the
# verdict scans in the same suite exclude zombies and say gone — one process state, two
# answers, and a probe that reds while the code under test is behaving.
# Promoted from checklist to gate because the class recurred three times in CI on the
# abort-leak probe, each time on a different assertion, each time asserting the probe's
# environment rather than the suite.
# Scope: `test_*.sh` / `test.sh` under the repo — the surface where such a predicate is a
# TEST VERDICT rather than a signalling guard. Excluded on purpose: non-test shell (a
# `kill -0` before signalling asks about existence, which is the right question there),
# and WHOLE-LINE comments (this comment block names the banned spelling).
# The predicate is the orphan-oracle shape specifically: a `ps -o ppid=` read compared
# against init's pid on the same line. That shape has exactly one meaning — "has this
# been reparented, i.e. is it a live orphan" — so precision is high; a ppid read used to
# IDENTIFY a parent (the common use) is untouched. A process-state consult (`stat=` or a
# helper whose name ends in `_state`) within the window clears the line, which is the fix.
# Recall limits — stated so the contract is not overclaimed, per the checklist's
# promotion guidance (high precision plus a documented recall limit beats broad matching
# for a BLOCKING gate):
#   1. `while kill -0 "$pid"` watchdog loops are NOT flagged. Two exist here; both wait on
#      a direct child and `wait` for it immediately after, so the shell reaps it and the
#      loop ends — a narrower risk than the shape above, and forcing churn on them would
#      trade a real false-positive cost for an unproven gain.
#   2. a liveness branch spelled with a bare `kill -0` inside a loop BODY.
#   3. any dynamic or indirect spelling.
# Those stay checklist plus adversarial-challenge checks.
liveness_hits=""
liveness_list=$(mktemp "${TMPDIR:-/tmp}/ccl-skills-liveness.XXXXXX") || {
  echo "liveness_predicate_scan_error: mktemp failed" >&2; exit 1; }
# Guarded rather than the `${var:-/dev/null}` idiom: this trap is installed
# unconditionally, so an unset var would make the cleanup `rm -f /dev/null` — a no-op for
# an unprivileged user and a deleted device node for a root container. Never name a path
# in a removal that a fallback can turn into someone else's file.
liveness_scan_cleanup() {
  [ -n "${liveness_list:-}" ] && [ -e "${liveness_list:-}" ] && rm -f "$liveness_list"
  [ -n "${gid_list:-}" ] && [ -e "${gid_list:-}" ] && rm -f "$gid_list"
  return 0
}
trap liveness_scan_cleanup EXIT
# Same traversal hardening as Anti-pattern 27, and for the same reason: every leg here
# exists because its absence makes the gate print "ok" for a scan that did not happen.
if find -L "$root" -name '*.sh' -type f -print0 > "$liveness_list" 2>/dev/null; then
  liveness_find_rc=0
else
  liveness_find_rc=$?
fi
if [[ "$liveness_find_rc" -ne 0 ]]; then
  rm -f "$liveness_list"
  echo "liveness_predicate_scan_error: find exited $liveness_find_rc — the walk is INCOMPLETE, which is not the same as clean" >&2
  exit 1
fi
# Single binary-safe Ruby pass over NUL-delimited paths (replaces per-file grep/sed/awk
# subprocess loops while keeping exact operator, +-2 window, and helper-body semantics).
if liveness_hits="$(ruby -e '# encoding: BINARY
  STDOUT.binmode
  STDERR.binmode
  root = ARGV.fetch(0).b
  list_path = ARGV.fetch(1)
  prefix = root.end_with?("/") ? root : (root + "/")
  pat = /ps[[:space:]]+-o[[:space:]]+ppid=[^=]*[^!=]=[[:space:]]*"?1"?[[:space:]]*\]/n
  comment_re = /\A[[:space:]]*#/n
  stat_re = /-o[[:space:]]*stat=/n
  helper_call_re = /[A-Za-z_][A-Za-z0-9_]*_state/n
  close_brace_re = /\A[[:space:]]*\}/n
  hits = []
  File.binread(list_path).split("\0").each do |file|
    next if file.empty?
    base = File.basename(file)
    next unless base == "test.sh" || (base.start_with?("test_") && base.end_with?(".sh"))
    rel = file.start_with?(prefix) ? file[prefix.bytesize..] : file
    begin
      raw = File.binread(file)
    rescue SystemCallError => e
      warn "liveness_predicate_scan_error: cannot read #{rel} (#{e.class}) — unreadable or I/O failure means the result is UNKNOWN, not clean"
      exit 2
    end
    lines = raw.lines.map { |l| l.delete_suffix("\n") }
    lines.each_with_index do |line, idx|
      next unless line.match?(pat)
      next if line.match?(comment_re)
      lineno = idx + 1
      lo = [lineno - 2, 1].max
      hi = [lineno + 2, lines.length].min
      win = lines[(lo - 1)..(hi - 1)].reject { |wl| wl.match?(comment_re) }
      next if win.any? { |wl| wl.match?(stat_re) }
      helpers = win.flat_map { |wl| wl.scan(helper_call_re) }.uniq.sort
      helper_ok = helpers.any? do |fn|
        decl_re = /\A[[:space:]]*(?:function[[:space:]]+)?#{Regexp.escape(fn)}[[:space:]]*\(\)/n
        inbody = false
        found = false
        lines.each do |fl|
          if fl.match?(decl_re)
            if fl.match?(stat_re)
              found = true
              break
            end
            break if fl.include?("}")
            inbody = true
            next
          end
          if inbody && fl.match?(stat_re)
            found = true
            break
          end
          break if inbody && fl.match?(close_brace_re)
        end
        found
      end
      next if helper_ok
      hits << "#{rel}:#{lineno}:#{line}"
    end
  end
  hits.sort.each { |h| STDOUT.write(h); STDOUT.write("\n") }
' "$root" "$liveness_list")"; then
  liveness_scan_rc=0
else
  liveness_scan_rc=$?
fi
rm -f "$liveness_list"
if [[ "$liveness_scan_rc" -ne 0 ]]; then
  exit 1
fi
if [[ -n "${liveness_hits//[$'\n']/}" ]]; then
  # Trailing newline restored explicitly: command substitution strips it, which ran the
  # last hit and the diagnosis together on one line.
  printf '%s\n' "$liveness_hits"
  echo "liveness_predicate_scan_failed: the lines above decide that a process is a LIVE orphan from a ppid read alone, which an unreaped corpse answers the same way — the check says alive while the suite's own verdict scans exclude zombies and say gone. Consult process STATE (\`ps -o stat=\`, or a helper that returns live/zombie/absent) before concluding liveness. See skill-extraction-workflow/references/recurring-anti-patterns-checklist.md (Anti-pattern 28)." >&2
  exit 1
fi
echo "liveness_predicate_scan_ok"
