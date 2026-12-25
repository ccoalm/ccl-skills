#!/usr/bin/env bash
set -euo pipefail

# Agent-contract coverage gate (per source/code directory).
#
# Team norm: the repo root and every source-code directory carry an AGENTS.md (or
# the configured contract filename). Each code directory is a unit/package with its
# own role — and a manifest does NOT mark one: in Go a single module has one go.mod
# at the root while dal/service/handler/logic/utils are each distinct packages with
# distinct contracts. So scope is "a directory that directly contains source code",
# not "a directory with a build manifest".
#
# This aligns with the agents.md convention — agents read the NEAREST AGENTS.md in
# the directory tree (closest wins), placed "inside each package". There is no root
# index of children to maintain; this gate only checks COVERAGE and never rewrites a
# human-authored file.
#
# Legacy repos rarely satisfy the norm yet, so the default mode REPORTS gaps and
# prints guidance WITHOUT failing — adoption is incremental and automated, not
# dependent on humans remembering.
#
# Modes (default = check):
#   --check    report missing/empty/symlinked contracts; exit 0 (guide; legacy-safe)
#   --enforce  same checks against the INDEX (tracked + staged files: what a commit contains),
#              exit 1 on any gap (wire into CI / pre-commit once the repo has adopted the norm)
#   --fix      scaffold a stub contract in each code dir that lacks one (additive only — never
#              edits or overwrites an existing file)

repo="."
contract_name="AGENTS.md"
mode="check"
exclude_segments="node_modules vendor third_party dist build out target bin obj .git .venv venv env .tox .mypy_cache .pytest_cache __pycache__ .next .nuxt .svelte-kit .output coverage .gradle generated gen kitex_gen hertz_gen .idea .vscode testdata fixtures"
source_exts=".go .py .ts .tsx .js .jsx .mjs .cjs .java .kt .kts .scala .rs .rb .php .swift .c .cc .cpp .cxx .h .hh .hpp .cs .m .mm .vue .svelte .dart .ex .exs .clj .cljs .erl .hs .ml .lua .sh .bash .sql .proto"

usage() {
  cat <<'EOF'
usage: check-agent-contract-coverage.sh [--repo DIR] [--name FILENAME]
                                        [--check | --enforce | --fix]
                                        [--source-ext ".ext1 .ext2 ..."] [--exclude "seg1 seg2 ..."]

Checks that the repo root and every source-code directory carry an agent-contract
file (default AGENTS.md). A directory is in scope when it directly contains a tracked
source file (by extension). Default mode reports gaps and exits 0 (legacy-safe
guidance); --enforce blocks; --fix scaffolds missing contracts (additive).

  --check         report only, exit 0 (default)
  --enforce       exit 1 on any missing/empty/symlinked contract; checks only tracked and
                  staged files, so an unstaged contract does not count
  --fix           create a stub contract in each in-scope dir that lacks one
  --source-ext S  space-separated extra source extensions (e.g. ".tf .razor")
  --exclude S     space-separated extra path segments to skip
  --repo DIR      repository root to scan (default .)
  --name FILE     contract filename to require (default AGENTS.md)
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --repo) repo="${2:?missing value for --repo}"; shift 2 ;;
    --name) contract_name="${2:?missing value for --name}"; shift 2 ;;
    --source-ext) source_exts="$source_exts ${2:?missing value for --source-ext}"; shift 2 ;;
    --exclude) exclude_segments="$exclude_segments ${2:?missing value for --exclude}"; shift 2 ;;
    --check) mode="check"; shift ;;
    --enforce) mode="enforce"; shift ;;
    --fix) mode="fix"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ ! "$contract_name" =~ ^[A-Za-z0-9_.-]+$ ]]; then
  echo "unsupported contract filename: $contract_name" >&2
  exit 2
fi

cd "$repo"

# Group / parent-of-repos guard. This gate checks ONE repository. If the target is
# NOT inside any git work tree yet contains nested git repos, it is a GitLab-group /
# parent-of-repos checkout (sibling repos cloned side by side), not a single repo —
# scanning it as one repo conflates siblings and reports a spurious missing-root
# contract (there is no repo root to own one). A subdirectory *inside* a repo, or a
# repo with submodules, is inside a work tree, so the guard does not fire there.
# (Known limitation: symlinked repo dirs are not followed.) Refuse, in every mode.
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  # -prune stops descent into each found repo (fast; handles arbitrary group nesting).
  nested_repos="$(find . -name .git \
      -not -path '*/node_modules/*' -not -path '*/vendor/*' -not -path '*/third_party/*' \
      -not -path '*/testdata/*' -not -path '*/fixtures/*' -not -path '*/examples/*' \
      -not -path '*/samples/*' -not -path '*/.cache/*' \
      -prune -print 2>/dev/null | sed -e 's#/\.git$##' -e 's#^\./##' | sort -u)"
  if [[ -n "$nested_repos" ]]; then
    count="$(printf '%s\n' "$nested_repos" | grep -c .)"
    {
      echo "error: '$repo' is not a git repository but contains $count nested repo(s) —"
      echo "this looks like a group / parent-of-repos checkout. Run the gate PER REPO:"
      printf '%s\n' "$nested_repos" | sed 's#^#  - #'
      mode_flag=""; [[ "$mode" != "check" ]] && mode_flag=" --$mode"
      echo "  e.g.  (cd \"$repo\" && for d in <each repo above>; do \"$0\" --repo \"\$d\"$mode_flag; done)"
    } >&2
    exit 2
  fi
fi

exclude_set="/"
simple_ext_set="/"
extra_source_suffixes=()
set -f
for _e in $exclude_segments; do
  [[ "$_e" != */* ]] && exclude_set="${exclude_set}${_e}/"
done
for _e in $source_exts; do
  if [[ "$_e" == .* && "${_e#.}" != *.* && "$_e" != */* && -n "${_e#.}" ]]; then
    simple_ext_set="${simple_ext_set}${_e}/"
  else
    extra_source_suffixes+=("$_e")
  fi
done
set +f

_seg_excluded() {
  local seg="$1"
  [[ "$seg" == .* && "$seg" != "." ]] && return 0
  [[ "$exclude_set" == *"/$seg/"* ]]
}
is_excluded() {
  local rest="$1" seg
  while [[ "$rest" == */* ]]; do
    seg="${rest%%/*}"; rest="${rest#*/}"
    _seg_excluded "$seg" && return 0
  done
  _seg_excluded "$rest"
}
is_source() {
  local b="$1" e
  if [[ "$b" == *.* && "$simple_ext_set" == *"/.${b##*.}/"* ]]; then
    return 0
  fi
  if ((${#extra_source_suffixes[@]})); then
    for e in ${extra_source_suffixes[@]+"${extra_source_suffixes[@]}"}; do
      [[ "$b" == *"$e" ]] && return 0
    done
  fi
  return 1
}

tmp_dir="$(mktemp -d)"
trap 'rm -rf "$tmp_dir"' EXIT

# 1. Enumerate files (fall back to find outside a work tree). --check/--fix also see untracked
#    work so new directories get scaffolded; --enforce sees only the index, so a contract
#    that was never staged cannot satisfy a commit-time or CI check. --enforce reads the
#    tree a commit would record (`git write-tree`): intent-to-add entries are not in it,
#    unresolved conflicts make it fail, and each contract's mode and blob come from it.
index_mode=0
empty_blob=""
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  if [[ "$mode" == "enforce" ]]; then
    index_mode=1
    empty_blob="$(git hash-object -t blob --stdin </dev/null)"
    # Work on a private copy of the index: write-tree may refresh the index it reads, and
    # the live one can be locked by a concurrent git command.
    cp "$(git rev-parse --git-path index)" "$tmp_dir/index" 2>/dev/null || rm -f "$tmp_dir/index"   # no index yet = empty
    if [[ -n "$(GIT_INDEX_FILE="$tmp_dir/index" git ls-files -u 2>/dev/null | head -n 1)" ]]; then
      echo "error: the index has unresolved entries; resolve them before --enforce" >&2
      exit 1
    fi
    if ! index_tree="$(GIT_INDEX_FILE="$tmp_dir/index" git write-tree 2>"$tmp_dir/write-tree.err")"; then
      echo "error: cannot read the staged tree:" >&2; cat "$tmp_dir/write-tree.err" >&2
      exit 2
    fi
    # Replacement refs must not substitute another tree for what a commit would record.
    GIT_NO_REPLACE_OBJECTS=1 git ls-tree -r -z "$index_tree" >"$tmp_dir/files.z"
  else
    git ls-files -co --exclude-standard -z >"$tmp_dir/files.z"
  fi
else
  find . -type f -print0 >"$tmp_dir/files.z"
fi

# 2. Derive in-scope dirs (root + every dir with a direct source file) and existing contracts.
last_checked_dir=""
last_dir_excluded=1
dir_is_excluded() {
  local d="$1"
  [[ "$d" == "." ]] && return 1
  if [[ "$d" == "$last_checked_dir" ]]; then
    return "$last_dir_excluded"
  fi
  last_checked_dir="$d"
  if is_excluded "$d"; then
    last_dir_excluded=0
  else
    last_dir_excluded=1
  fi
  return "$last_dir_excluded"
}

printf '.\n' >"$tmp_dir/dirs"
: >"$tmp_dir/contracts"
: >"$tmp_dir/index_symlinked"
: >"$tmp_dir/index_empty"
while IFS= read -r -d '' file; do
  [[ -n "$file" ]] || continue
  meta=""
  if ((index_mode)); then meta="${file%%$'\t'*}"; file="${file#*$'\t'}"; fi   # "<mode> <type> <object>"
  file="${file#./}"
  case "$file" in *$'\n'*) echo "skipping path containing a newline: $file" >&2; continue ;; esac
  if [[ "$file" == */* ]]; then
    base="${file##*/}"
    dir="${file%/*}"
    [[ -z "$dir" ]] && dir="/"
  else
    base="$file"
    dir="."
  fi
  if [[ "$base" == "$contract_name" ]]; then
    if ! dir_is_excluded "$dir"; then
      if ((index_mode)); then
        # Only a regular file is a contract; a symlink is reported; anything else (a
        # gitlink) leaves the directory missing its contract.
        case "${meta%% *}" in
          100644|100755) printf '%s\n' "$file" >&4
                         [[ "${meta##* }" == "$empty_blob" ]] && printf '%s\n' "$file" >&6 ;;
          120000)        printf '%s\n' "$file" >&4; printf '%s\n' "$file" >&5 ;;
        esac
      else
        printf '%s\n' "$file" >&4
      fi
    fi
    continue
  fi
  if is_source "$base"; then
    if ! dir_is_excluded "$dir"; then printf '%s\n' "$dir" >&3; fi
  fi
done <"$tmp_dir/files.z" 3>>"$tmp_dir/dirs" 4>>"$tmp_dir/contracts" 5>>"$tmp_dir/index_symlinked" 6>>"$tmp_dir/index_empty"
sort -u "$tmp_dir/dirs" -o "$tmp_dir/dirs"
sort -u "$tmp_dir/contracts" -o "$tmp_dir/contracts"

# True when any existing component of <dir> is a symlink: index paths survive a directory
# being replaced by a link, and writing through it would land outside the repository.
has_symlinked_parent() {
  local rest="$1" probe="" seg
  [[ "$rest" == "." ]] && return 1
  while [[ -n "$rest" ]]; do
    seg="${rest%%/*}"
    [[ "$rest" == */* ]] && rest="${rest#*/}" || rest=""
    probe="${probe:+$probe/}$seg"
    [[ -L "$probe" ]] && return 0
  done
  return 1
}

contract_path() { [[ "$1" == "." ]] && printf '%s\n' "$contract_name" || printf '%s/%s\n' "$1" "$contract_name"; }

scaffold() {
  local target="$1" dir="$2"
  cat >"$target" <<EOF
# Agent Contract — ${dir}

<!-- Scaffolded by check-agent-contract-coverage.sh. Replace this with the rules an
agent must follow when working in this directory: its role/responsibility; allowed and
forbidden dependencies and layering rules (e.g. a logic layer must not access the
database directly — go through the data-access layer); invariants; build/test commands;
and a link to the nearest parent contract. An empty contract is still reported as a gap
and blocks --enforce. -->
EOF
}

# 3a. Missing contracts in in-scope dirs (only these are scaffolded). Skip symlinks here;
#     they are reported in 3b without being followed.
missing=(); created=(); symlinked=(); empty=()
if ((index_mode)); then
  # Index mode: a required contract is missing unless it has a staged entry (one sorted
  # comparison, no per-directory scan); symlinked and empty come from that entry.
  # Each step writes a file and is checked, so a failing sort/comm stops the run instead
  # of leaving the lists empty.
  while IFS= read -r dir; do contract_path "$dir"; done <"$tmp_dir/dirs" >"$tmp_dir/expected.raw"
  LC_ALL=C sort -u "$tmp_dir/expected.raw" -o "$tmp_dir/expected" \
    && LC_ALL=C sort -u "$tmp_dir/contracts" -o "$tmp_dir/contracts" \
    && LC_ALL=C comm -23 "$tmp_dir/expected" "$tmp_dir/contracts" >"$tmp_dir/missing" \
    || { echo "error: could not compare contracts against source directories" >&2; exit 2; }
  while IFS= read -r c; do missing+=("$c"); done <"$tmp_dir/missing"
  while IFS= read -r c; do symlinked+=("$c"); done <"$tmp_dir/index_symlinked"
  while IFS= read -r c; do empty+=("$c"); done <"$tmp_dir/index_empty"
else
  while IFS= read -r dir; do
    cpath="$(contract_path "$dir")"
    [[ -L "$cpath" ]] && continue
    if has_symlinked_parent "$dir"; then symlinked+=("$cpath"); continue; fi
    if [[ ! -f "$cpath" ]]; then
      if [[ "$mode" == "fix" ]]; then scaffold "$cpath" "$dir"; created+=("$cpath"); else missing+=("$cpath"); fi
    fi
  done <"$tmp_dir/dirs"

  # 3b. Every existing contract must be a real, non-empty file (anywhere — an empty or
  #     symlinked AGENTS.md is a defect wherever it sits).
  while IFS= read -r c; do
    [[ -n "$c" ]] || continue
    if [[ -L "$c" ]]; then symlinked+=("$c")
    elif [[ -f "$c" && ! -s "$c" ]]; then empty+=("$c")
    fi
  done <"$tmp_dir/contracts"
fi

# 4. Report.
status=0
report_list() { local label="$1"; shift; (($#)) || return 0; echo "$label" >&2; printf '  %s\n' "$@" >&2; }
if [[ "$mode" == "fix" ]]; then
  report_list "scaffolded contract files (now fill them in):" ${created[@]+"${created[@]}"}
elif ((${#missing[@]})); then
  echo "source directories missing a $contract_name contract:" >&2
  printf '  %s\n' "${missing[@]}" >&2
  echo "  → adopt incrementally: run with --fix to scaffold stubs, then fill them in." >&2
  status=1
fi
report_list "empty contract files (fill them in):" ${empty[@]+"${empty[@]}"}
[[ ${#empty[@]} -eq 0 ]] || status=1
report_list "symlinked contract paths (not followed; replace with a real file):" ${symlinked[@]+"${symlinked[@]}"}
[[ ${#symlinked[@]} -eq 0 ]] || status=1

if [[ "$status" -eq 0 ]]; then
  echo "agent contract coverage ok"
  exit 0
fi
# Gaps found. Block only in --enforce; guide (exit 0) otherwise so legacy CI is not broken.
if [[ "$mode" == "enforce" ]]; then exit 1; fi
echo "(guidance mode: gaps reported, not blocking — use --enforce in CI once the repo has adopted the norm)" >&2
exit 0
