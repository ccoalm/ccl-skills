#!/usr/bin/env bash
# Deterministic behavioral, edge-case, and zero-external-fork suite for
# skills/product-rd-workflow/scripts/check-agent-contract-coverage.sh.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd -P)"
GATE="${GATE:-$SCRIPT_DIR/check-agent-contract-coverage.sh}"
[[ -f "$GATE" ]] || { echo "FAIL: gate script not found: $GATE" >&2; exit 1; }

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_CEILING_DIRECTORIES
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null

TMP="$(mktemp -d "${TMPDIR:-/tmp}/agent-contract-cov-test.XXXXXX")"
TMP="$(cd "$TMP" && pwd -P)"
trap 'rm -rf "$TMP"' EXIT

pass=0
fail=0
skip=0
ok() { pass=$((pass + 1)); }
bad() { fail=$((fail + 1)); printf 'FAIL: %s\n' "$1" >&2; }
skipped() { skip=$((skip + 1)); printf 'SKIP: %s\n' "$1" >&2; }

init_git() {
  git init -q -b main "$1"
  git -C "$1" config user.email "t@example.invalid"
  git -C "$1" config user.name "t"
}

# Shim basename and dirname so any external fork during the per-file scan is counted.
SHIM="$TMP/shim"
mkdir -p "$SHIM"
REAL_BASENAME="$(command -v basename)"
REAL_DIRNAME="$(command -v dirname)"
cat >"$SHIM/basename" <<EOF
#!/bin/sh
echo basename >> "\$FORK_COUNT_FILE"
exec "$REAL_BASENAME" "\$@"
EOF
cat >"$SHIM/dirname" <<EOF
#!/bin/sh
echo dirname >> "\$FORK_COUNT_FILE"
exec "$REAL_DIRNAME" "\$@"
EOF
chmod +x "$SHIM/basename" "$SHIM/dirname"

run_gate() {
  local out_file="$TMP/out" err_file="$TMP/err" count_file="$TMP/forks"
  : >"$count_file"
  set +e
  FORK_COUNT_FILE="$count_file" PATH="$SHIM:$PATH" bash "$GATE" "$@" >"$out_file" 2>"$err_file"
  RC=$?
  set -e
  OUT="$(cat "$out_file")"
  ERR="$(cat "$err_file")"
  FORKS="$(wc -l <"$count_file" | tr -d ' ')"
}

# 1. Missing contracts: --check exits 0, --enforce exits 1, --fix scaffolds and exits 0,
#    and zero external basename/dirname forks occur.
r1="$TMP/r1"
init_git "$r1"
mkdir -p "$r1/pkg/service" "$r1/dir with space" "$r1/node_modules/ ignored" "$r1/.hidden"
printf 'package service\n' >"$r1/pkg/service/svc.go"
printf 'print(1)\n' >"$r1/dir with space/app.py"
printf 'console.log(1)\n' >"$r1/node_modules/ ignored/index.js"
printf 'x = 1\n' >"$r1/.hidden/secret.py"
# Dash-leading filenames at root and nested dir must not trip option parsing.
printf 'x = 1\n' >"$r1/-dash.py"
printf 'x = 1\n' >"$r1/pkg/service/-nested.py"

run_gate --repo "$r1" --check
[[ "$RC" -eq 0 ]] && [[ -z "$OUT" ]] && [[ "$ERR" == *"AGENTS.md"* ]] \
  && [[ "$ERR" == *"dir with space/AGENTS.md"* ]] && [[ "$ERR" == *"pkg/service/AGENTS.md"* ]] \
  && [[ "$ERR" != *"node_modules"* ]] && [[ "$ERR" != *".hidden"* ]] \
  && ok || bad "case 1a --check output/rc mismatch (rc=$RC out=$OUT err=$ERR)"
[[ "$FORKS" -eq 0 ]] && ok || bad "case 1b expected 0 basename/dirname forks, got $FORKS"

run_gate --repo "$r1" --enforce
[[ "$RC" -eq 1 ]] && ok || bad "case 1c --enforce expected rc=1, got $RC"

run_gate --repo "$r1" --fix
[[ "$RC" -eq 0 ]] && [[ "$OUT" == "agent contract coverage ok" ]] \
  && [[ -s "$r1/AGENTS.md" ]] && [[ -s "$r1/pkg/service/AGENTS.md" ]] \
  && [[ -s "$r1/dir with space/AGENTS.md" ]] \
  && ok || bad "case 1d --fix failed (rc=$RC out=$OUT err=$ERR)"

# --enforce checks the index (what a commit contains), so stage the scaffolded tree first.
git -C "$r1" add .
run_gate --repo "$r1" --enforce
[[ "$RC" -eq 0 ]] && [[ "$OUT" == "agent contract coverage ok" ]] && [[ -z "$ERR" ]] \
  && ok || bad "case 1e clean --enforce failed (rc=$RC out=$OUT err=$ERR)"

# 2. Empty and symlinked contracts are reported and never overwritten/followed by --fix.
r2="$TMP/r2"
init_git "$r2"
printf '# Root\n' >"$r2/AGENTS.md"
mkdir -p "$r2/empty_pkg" "$r2/sym_pkg"
printf 'package a\n' >"$r2/empty_pkg/a.go"
: >"$r2/empty_pkg/AGENTS.md"
printf 'package b\n' >"$r2/sym_pkg/b.go"
printf '# Outside\n' >"$TMP/outside_contract.md"
ln -s "$TMP/outside_contract.md" "$r2/sym_pkg/AGENTS.md"
git -C "$r2" add .

run_gate --repo "$r2" --fix
[[ "$RC" -eq 0 ]] && [[ ! -s "$r2/empty_pkg/AGENTS.md" ]] && [[ -L "$r2/sym_pkg/AGENTS.md" ]] \
  && [[ "$ERR" == *"empty contract files"* ]] && [[ "$ERR" == *"symlinked contract paths"* ]] \
  && ok || bad "case 2a --fix must preserve empty and symlinked contracts (rc=$RC err=$ERR)"

run_gate --repo "$r2" --enforce
[[ "$RC" -eq 1 ]] && [[ "$ERR" == *"empty_pkg/AGENTS.md"* ]] && [[ "$ERR" == *"sym_pkg/AGENTS.md"* ]] \
  && ok || bad "case 2b --enforce must fail on empty and symlinked contracts (rc=$RC err=$ERR)"

# 3. Custom --source-ext (single-dot, multi-dot, dotless) and literal --exclude metacharacters.
r3="$TMP/r3"
init_git "$r3"
printf '# Root\n' >"$r3/AGENTS.md"
mkdir -p "$r3/infra" "$r3/types" "$r3/docker" "$r3/gen*" "$r3/gen_keep"
printf 'resource "x" "y" {}\n' >"$r3/infra/main.tf"
printf 'export type T = string;\n' >"$r3/types/api.d.ts"
printf 'FROM scratch\n' >"$r3/docker/Dockerfile"
printf 'x = 1\n' >"$r3/gen*/skip.py"
printf 'x = 1\n' >"$r3/gen_keep/must_check.py"
git -C "$r3" add .   # --enforce reads the index

run_gate --repo "$r3" --enforce --source-ext ".tf .d.ts Dockerfile" --exclude "gen*"
[[ "$RC" -eq 1 ]] \
  && [[ "$ERR" == *"infra/AGENTS.md"* ]] \
  && [[ "$ERR" == *"types/AGENTS.md"* ]] \
  && [[ "$ERR" == *"docker/AGENTS.md"* ]] \
  && [[ "$ERR" == *"gen_keep/AGENTS.md"* ]] \
  && [[ "$ERR" != *"gen*/AGENTS.md"* ]] \
  && ok || bad "case 3 custom --source-ext / literal --exclude failed (rc=$RC err=$ERR)"

# 4. Non-git plain directory fallback and group / parent-of-repos refusal (exit 2).
r4="$TMP/r4-plain"
mkdir -p "$r4/sub"
printf '# Root\n' >"$r4/AGENTS.md"
printf 'fn main() {}\n' >"$r4/sub/main.rs"
run_gate --repo "$r4" --enforce
[[ "$RC" -eq 1 ]] && [[ "$ERR" == *"sub/AGENTS.md"* ]] && [[ "$FORKS" -eq 0 ]] \
  && ok || bad "case 4a non-git fallback failed (rc=$RC forks=$FORKS err=$ERR)"

grp="$TMP/group-parent"
mkdir -p "$grp"
init_git "$grp/repo-a"
init_git "$grp/repo-b"
run_gate --repo "$grp" --enforce
[[ "$RC" -eq 2 ]] && [[ "$ERR" == *"parent-of-repos"* ]] && [[ "$ERR" == *"repo-a"* ]] && [[ "$ERR" == *"repo-b"* ]] \
  && ok || bad "case 4b group-parent guard expected rc=2 (rc=$RC err=$ERR)"

# 5. CLI validation: bad --name and unknown option both exit 2.
run_gate --repo "$r4" --name "../AGENTS.md"
[[ "$RC" -eq 2 ]] && ok || bad "case 5a bad --name expected rc=2, got $RC"
run_gate --repo "$r4" --unknown-flag
[[ "$RC" -eq 2 ]] && ok || bad "case 5b unknown flag expected rc=2, got $RC"

# 5c. Differential parity against baseline 0ee3a4a on standard inputs (excluding the two
#     bounded bug fixes covered in 1a -dash.py and 3 literal --exclude "gen*"). Both trees are
#     staged after every run: --enforce now reads the index (case 8), and on a fully staged
#     tree the index and the working tree agree, so the two versions must still match.
BASE_COMMIT="0ee3a4a89f51098768830fe628bff525a94a3dee"
if git -C "$REPO_ROOT" cat-file -e "${BASE_COMMIT}:skills/product-rd-workflow/scripts/check-agent-contract-coverage.sh" 2>/dev/null; then
  git -C "$REPO_ROOT" show "${BASE_COMMIT}:skills/product-rd-workflow/scripts/check-agent-contract-coverage.sh" >"$TMP/base_gate.sh"
  rdiff_a="$TMP/rdiff-a"
  rdiff_b="$TMP/rdiff-b"
  for d in "$rdiff_a" "$rdiff_b"; do
    init_git "$d"
    mkdir -p "$d/cmd/server" "$d/pkg/logic" "$d/vendor/x" "$d/.cache/y" "$d/dir space"
    printf 'package main\n' >"$d/cmd/server/main.go"
    printf 'export const v = 1;\n' >"$d/pkg/logic/idx.ts"
    printf 'package x\n' >"$d/vendor/x/v.go"
    printf 'y = 1\n' >"$d/.cache/y/c.py"
    printf 'resource "r" "n" {}\n' >"$d/dir space/infra.tf"
    : >"$d/pkg/logic/AGENTS.md"
    git -C "$d" add -A
  done
  diff_ok=1
  for args in "--check --source-ext .tf" "--enforce --source-ext .tf" "--fix --source-ext .tf" "--enforce --source-ext .tf"; do
    set +e
    # shellcheck disable=SC2086
    bash "$TMP/base_gate.sh" --repo "$rdiff_a" $args >"$TMP/b_out" 2>"$TMP/b_err"; b_rc=$?
    # shellcheck disable=SC2086
    bash "$GATE" --repo "$rdiff_b" $args >"$TMP/n_out" 2>"$TMP/n_err"; n_rc=$?
    set -e
    git -C "$rdiff_a" add -A; git -C "$rdiff_b" add -A
    if [[ "$b_rc" -ne "$n_rc" ]] || ! cmp -s "$TMP/b_out" "$TMP/n_out" || ! cmp -s "$TMP/b_err" "$TMP/n_err"; then
      diff_ok=0
      bad "case 5c differential mismatch on '$args' (base_rc=$b_rc new_rc=$n_rc)"
      break
    fi
  done
  [[ "$diff_ok" -eq 1 ]] && ok
else
  is_shallow="$(git -C "$REPO_ROOT" rev-parse --is-shallow-repository 2>/dev/null || echo unavailable)"
  if [[ "${REQUIRE_BASELINE:-0}" == "1" ]] || [[ "$is_shallow" == "false" ]]; then
    bad "case 5c baseline $BASE_COMMIT missing (is_shallow=$is_shallow REQUIRE_BASELINE=${REQUIRE_BASELINE:-0})"
  else
    skipped "case 5c baseline $BASE_COMMIT unavailable in shallow/snapshot checkout"
  fi
fi

# 6. Full-repo dogfood + deterministic zero-fork check (plus optional PERF_BOUND_MS advisory bound).
elapsed_ms="$(
  FORK_COUNT_FILE="$TMP/repo_forks" PATH="$SHIM:$PATH" GATE="$GATE" REPO_ROOT="$REPO_ROOT" python3 - <<'PY'
import os, subprocess, sys, time
open(os.environ["FORK_COUNT_FILE"], "w").close()
t0 = time.perf_counter()
proc = subprocess.run(["bash", os.environ["GATE"], "--repo", os.environ["REPO_ROOT"], "--enforce"],
                      capture_output=True, text=True)
dt_ms = int((time.perf_counter() - t0) * 1000)
if proc.returncode != 0 or proc.stdout.strip() != "agent contract coverage ok":
    sys.stderr.write(f"repo gate failed: rc={proc.returncode} out={proc.stdout!r} err={proc.stderr!r}\n")
    sys.exit(1)
print(dt_ms)
PY
)" || { bad "case 6a full-repo --enforce failed"; elapsed_ms=99999; }
repo_forks="$(wc -l <"$TMP/repo_forks" | tr -d ' ')"
[[ "$repo_forks" -eq 0 ]] && ok || bad "case 6b full-repo scan spawned $repo_forks basename/dirname forks"
if [[ -n "${PERF_BOUND_MS:-}" ]]; then
  [[ "$elapsed_ms" -lt "$PERF_BOUND_MS" ]] && ok || bad "case 6c full-repo scan took ${elapsed_ms}ms (expected < ${PERF_BOUND_MS}ms)"
fi

# 7. --fix must not write through a symlinked PARENT directory: the index still lists the
#    original source paths, so the final AGENTS.md component alone is not a safe check.
r7="$TMP/r7"; outside7="$TMP/outside7"
init_git "$r7"; mkdir -p "$r7/pkg" "$outside7"
printf '# Root\n' >"$r7/AGENTS.md"; printf 'package p\n' >"$r7/pkg/p.go"
printf '# P\n' >"$r7/pkg/AGENTS.md"
git -C "$r7" add . && git -C "$r7" commit -qm init
git -C "$r7" rm -q --cached pkg/AGENTS.md && git -C "$r7" commit -qm drop-contract
rm -rf "$r7/pkg"; ln -s "$outside7" "$r7/pkg"
run_gate --repo "$r7" --fix
[[ ! -e "$outside7/AGENTS.md" ]] && ok || bad "case 7a --fix wrote a contract through a symlinked parent dir"
[[ "$ERR" == *"symlinked contract paths"*"pkg/AGENTS.md"* ]] && [[ "$ERR" != *"scaffolded"*"pkg/AGENTS.md"* ]] \
  && ok || bad "case 7b symlinked parent not reported as symlinked (rc=$RC err=$ERR)"

# 8. --enforce checks what a commit would contain: a contract that exists only as an
#    untracked file does not cover a staged source directory.
r8="$TMP/r8"
init_git "$r8"; mkdir -p "$r8/svc"
printf '# Root\n' >"$r8/AGENTS.md"; git -C "$r8" add AGENTS.md && git -C "$r8" commit -qm root
printf 'package svc\n' >"$r8/svc/s.go"; git -C "$r8" add svc/s.go
printf '# Svc\n' >"$r8/svc/AGENTS.md"                       # present but never staged
run_gate --repo "$r8" --enforce
[[ "$RC" -eq 1 ]] && [[ "$ERR" == *"svc/AGENTS.md"* ]] && ok \
  || bad "case 8a --enforce accepted an unstaged contract (rc=$RC err=$ERR)"
git -C "$r8" add svc/AGENTS.md
run_gate --repo "$r8" --enforce
[[ "$RC" -eq 0 ]] && ok || bad "case 8b staged contract must satisfy --enforce (rc=$RC err=$ERR)"
printf 'package other\n' >"$r8/svc/o.go"; mkdir -p "$r8/wip"; printf 'package wip\n' >"$r8/wip/w.go"
run_gate --repo "$r8" --enforce
[[ "$RC" -eq 0 ]] && ok || bad "case 8c untracked work outside the commit must not fail --enforce (rc=$RC err=$ERR)"
run_gate --repo "$r8" --check
[[ "$ERR" == *"wip/AGENTS.md"* ]] && ok || bad "case 8d --check still reports untracked source dirs (err=$ERR)"

# 8e-8h. --enforce judges the staged entry, not the working copy.
r8e="$TMP/r8e"
init_git "$r8e"; mkdir -p "$r8e/svc"
printf '# Root\n' >"$r8e/AGENTS.md"; printf 'package svc\n' >"$r8e/svc/s.go"
: >"$r8e/svc/AGENTS.md"; git -C "$r8e" add .
printf '# Svc\n' >"$r8e/svc/AGENTS.md"                       # filled, never re-staged
run_gate --repo "$r8e" --enforce
[[ "$RC" -eq 1 ]] && [[ "$ERR" == *"empty contract files"*"svc/AGENTS.md"* ]] && ok \
  || bad "case 8e staged-empty contract passed because the working copy is filled (rc=$RC err=$ERR)"
git -C "$r8e" add svc/AGENTS.md; rm "$r8e/svc/AGENTS.md"     # staged filled, working copy gone
run_gate --repo "$r8e" --enforce
[[ "$RC" -eq 0 ]] && ok || bad "case 8f staged contract must pass when the working copy is deleted (rc=$RC err=$ERR)"
r8g="$TMP/r8g"; outside8g="$TMP/outside8g.md"
init_git "$r8g"; mkdir -p "$r8g/svc"; printf '# Out\n' >"$outside8g"
printf '# Root\n' >"$r8g/AGENTS.md"; printf 'package svc\n' >"$r8g/svc/s.go"; git -C "$r8g" add .
ln -s "$outside8g" "$r8g/svc/AGENTS.md"                       # untracked symlink
run_gate --repo "$r8g" --enforce
[[ "$RC" -eq 1 ]] && [[ "$ERR" == *"svc/AGENTS.md"* ]] && ok \
  || bad "case 8g untracked symlinked contract satisfied --enforce (rc=$RC err=$ERR)"
r8h="$TMP/r8h"
init_git "$r8h"; mkdir -p "$r8h/svc"
printf '# Root\n' >"$r8h/AGENTS.md"; printf 'package svc\n' >"$r8h/svc/s.go"; git -C "$r8h" add .
printf '# Svc\n' >"$r8h/svc/AGENTS.md"; git -C "$r8h" add -N svc/AGENTS.md   # intent-to-add only
run_gate --repo "$r8h" --enforce
[[ "$RC" -eq 1 ]] && [[ "$ERR" == *"svc/AGENTS.md"* ]] && ok \
  || bad "case 8h intent-to-add contract satisfied --enforce (rc=$RC err=$ERR)"

# 8i. A gitlink at the contract path is not a contract.
r8i="$TMP/r8i"
init_git "$r8i"; mkdir -p "$r8i/svc"
printf '# Root\n' >"$r8i/AGENTS.md"; printf 'x = 1\n' >"$r8i/svc/main.py"; git -C "$r8i" add .
git -C "$r8i" update-index --add --cacheinfo "160000,$(printf 'gitlink\n' | git -C "$r8i" hash-object -w --stdin),svc/AGENTS.md"
run_gate --repo "$r8i" --enforce
[[ "$RC" -eq 1 ]] && [[ "$ERR" == *"svc/AGENTS.md"* ]] && ok || bad "case 8i gitlink satisfied --enforce (rc=$RC err=$ERR)"
# 8j. An intent-to-add source is not in the commit and needs no contract yet.
r8j="$TMP/r8j"
init_git "$r8j"; printf '# Root\n' >"$r8j/AGENTS.md"; git -C "$r8j" add .
mkdir -p "$r8j/wip"; printf 'x = 1\n' >"$r8j/wip/new.py"; git -C "$r8j" add -N wip/new.py
run_gate --repo "$r8j" --enforce
[[ "$RC" -eq 0 ]] && ok || bad "case 8j intent-to-add source demanded a contract (rc=$RC err=$ERR)"
# 8k. An unresolved contract conflict fails --enforce.
r8k="$TMP/r8k"
init_git "$r8k"; mkdir -p "$r8k/svc"
printf '# Root\n' >"$r8k/AGENTS.md"; printf 'x = 1\n' >"$r8k/svc/main.py"; printf '# Svc\n' >"$r8k/svc/AGENTS.md"
git -C "$r8k" add . && git -C "$r8k" commit -qm base
git -C "$r8k" checkout -qb side; git -C "$r8k" rm -q svc/AGENTS.md; git -C "$r8k" commit -qm del
git -C "$r8k" checkout -q main; printf '# Svc v2\n' >"$r8k/svc/AGENTS.md"; git -C "$r8k" commit -qam mod
git -C "$r8k" merge -q side >/dev/null 2>&1 || true
run_gate --repo "$r8k" --enforce
[[ "$RC" -ne 0 ]] && [[ "$ERR" == *"unresolved"* ]] && ok || bad "case 8k unresolved contract conflict passed --enforce (rc=$RC err=$ERR)"
# 8l. A failing comparison step fails the run instead of reporting coverage.
NOCOMM="$TMP/nocomm"; mkdir -p "$NOCOMM"
IFS=: read -r -a _pd <<< "$PATH"
for _d in "${_pd[@]}"; do for _f in "$_d"/*; do
  [[ "${_f##*/}" == comm ]] && continue
  [[ -x "$_f" && ! -e "$NOCOMM/${_f##*/}" ]] && ln -s "$_f" "$NOCOMM/${_f##*/}" 2>/dev/null
done; done
set +e; err8l="$(cd "$r8" && PATH="$NOCOMM" bash "$GATE" --enforce 2>&1 >/dev/null)"; rc8l=$?; set -e
[[ "$rc8l" -ne 0 ]] && [[ "$err8l" == *"could not compare"* ]] && ok \
  || bad "case 8l missing comm: expected the comparison diagnostic (rc=$rc8l err=$err8l)"
# 8m. A locked live index (a concurrent git command) does not fail --enforce.
: >"$(git -C "$r8" rev-parse --absolute-git-dir)/index.lock"
run_gate --repo "$r8" --enforce
rm -f "$(git -C "$r8" rev-parse --absolute-git-dir)/index.lock"
[[ "$RC" -eq 0 ]] && ok || bad "case 8m locked index failed --enforce (rc=$RC err=$ERR)"
# 8n. A replacement ref cannot substitute a tree that contains the missing contract.
r8n="$TMP/r8n"
init_git "$r8n"; mkdir -p "$r8n/svc"
printf '# Root\n' >"$r8n/AGENTS.md"; printf 'x = 1\n' >"$r8n/svc/main.py"; git -C "$r8n" add .
t_real="$(git -C "$r8n" write-tree)"
printf '# Svc\n' >"$r8n/svc/AGENTS.md"; git -C "$r8n" add svc/AGENTS.md
t_fake="$(git -C "$r8n" write-tree)"
git -C "$r8n" rm -q --cached svc/AGENTS.md; rm "$r8n/svc/AGENTS.md"
git -C "$r8n" replace "$t_real" "$t_fake"
run_gate --repo "$r8n" --enforce
[[ "$RC" -eq 1 ]] && [[ "$ERR" == *"svc/AGENTS.md"* ]] && ok || bad "case 8n replace ref satisfied --enforce (rc=$RC err=$ERR)"

# 9. Common RPC/HTTP code-generation output directories are not contract scope.
r9="$TMP/r9"
init_git "$r9"; mkdir -p "$r9/kitex_gen/api" "$r9/biz/hertz_gen/model"
printf '# Root\n' >"$r9/AGENTS.md"
printf 'package api\n' >"$r9/kitex_gen/api/a.go"; printf 'package model\n' >"$r9/biz/hertz_gen/model/m.go"
git -C "$r9" add .
run_gate --repo "$r9" --enforce
[[ "$RC" -eq 0 ]] && ok || bad "case 9 generated kitex_gen/hertz_gen dirs must be excluded (rc=$RC err=$ERR)"

echo "check_agent_contract_coverage_suite: $pass passed, $fail failed, $skip skipped (repo scan ${elapsed_ms}ms)"
[[ "$fail" -eq 0 ]]
