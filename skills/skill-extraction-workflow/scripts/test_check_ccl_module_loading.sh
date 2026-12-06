#!/usr/bin/env bash
# Exercise an installed checker separately from the Git export it examines.
set -euo pipefail

scripts="$(CDPATH= cd -- "$(dirname "$0")" && pwd -P)"
repo="$(git -C "$scripts" rev-parse --show-toplevel)"
scratch="$(mktemp -d "${TMPDIR:-/tmp}/ccl-module-loading.XXXXXX")"
trap 'rm -rf "$scratch"' EXIT
scratch="$(CDPATH= cd -- "$scratch" && pwd -P)"

relative_scripts="installed checker/skills/skill-extraction-workflow/scripts"
installed="$scratch/$relative_scripts"
target="$scratch/target tree"
checker="$installed/check-ccl-skills.sh"
module="skill-metadata.sh"

mkdir -p "$(dirname "$installed")" "$target" "$scratch/aliases"
cp -R "$scripts" "$installed"
git -C "$repo" archive HEAD | tar -xf - -C "$target"

# Poison only copies owned by this test. Each decoy would end the check
# with a distinctive result if it were ever sourced.
decoy="$scratch/decoy.sh"
printf '%s\n' 'echo unexpected_module_location >&2' 'exit 47' >"$decoy"
for location in "$scratch/lib" "$target/lib" \
  "$target/skills/skill-extraction-workflow/scripts/lib" \
  "$scratch/aliases/lib" "$scratch/cdpath/$relative_scripts/lib"; do
  mkdir -p "$location"
  cp "$decoy" "$location/$module"
done

run() {
  local entry="$1"
  status=0
  (cd "$scratch" && env -u ALIAS_AUDIT_CMD -u CCL_SKILL_BASE_REF \
    LC_ALL=C RUBYOPT= CDPATH="$scratch/cdpath" bash "$entry" "$target") \
    >"$scratch/stdout" 2>"$scratch/stderr" || status=$?
}

fail() {
  printf 'FAIL: %s (checker rc=%s)\n' "$1" "$status" >&2
  tail -n 4 "$scratch/stdout" "$scratch/stderr" >&2
  exit 1
}

expect_installed() {
  [ "$status" -eq 0 ] || fail "$1"
  grep -qx 'ccl_skill_check_interim_ok' "$scratch/stdout" || fail "$1: missing final verdict"
  local phases
  phases="$(grep -Ex 'frontmatter_name_description_ok|recurring_antipattern_scan_ok|liveness_predicate_scan_ok|r0_status=public-fallback|route_existence_check_done' "$scratch/stdout" || true)"
  [ "$phases" = 'frontmatter_name_description_ok
recurring_antipattern_scan_ok
liveness_predicate_scan_ok
r0_status=public-fallback
route_existence_check_done' ] || fail "$1: missing or out-of-order phase"
}

expect_module_error() {
  local path="$1"
  [ "$status" -eq 2 ] || fail "expected module installation failure"
  grep -Fqx "checker_module_infra_failed: $path" "$scratch/stderr" || fail "expected the module diagnostic"
  if grep -qx 'unexpected_module_location' "$scratch/stderr" ||
     grep -Eq '^ccl_skill_check_(interim_|clean_)?ok$' "$scratch/stdout"; then
    fail "invalid installation was executed or certified"
  fi
}

# RED on the unsplit checker: it still certifies the target without the module.
mkdir -p "$installed/lib"
if [ -f "$installed/lib/$module" ]; then
  mv "$installed/lib/$module" "$scratch/real-module"
fi
run "$checker"
expect_module_error "$installed/lib/$module"
printf '%s\n' 'missing module fails closed'
mv "$scratch/real-module" "$installed/lib/$module"

# A late missing or empty module still blocks after earlier diagnostics.
late_module="$installed/lib/route-existence.sh"
mv "$late_module" "$scratch/late-module"
run "$checker"
expect_module_error "$late_module"
grep -qx 'r0_status=public-fallback' "$scratch/stdout" || fail "the late failure must follow earlier phases"
: > "$late_module"
run "$checker"
expect_module_error "$late_module"
mv "$scratch/late-module" "$late_module"

run "$relative_scripts/check-ccl-skills.sh"
expect_installed "relative checker with a foreign cwd and CDPATH"
cp "$scratch/stdout" "$scratch/direct.stdout"
cp "$scratch/stderr" "$scratch/direct.stderr"

# One absolute and one relative link, with a different lib/ beside the entry link.
ln -s "../$relative_scripts/check-ccl-skills.sh" "$scratch/aliases/target"
ln -s "$scratch/aliases/target" "$scratch/aliases/check"
run aliases/check
expect_installed "mixed symlink chain"
cmp "$scratch/direct.stdout" "$scratch/stdout"
cmp "$scratch/direct.stderr" "$scratch/stderr"

# The ninth link is outside the entrypoint's supported resolution depth.
link="$checker"
for hop in {1..9}; do
  ln -s "$link" "$scratch/aliases/hop-$hop"
  link="$scratch/aliases/hop-$hop"
done
run "$link"
[ "$status" -eq 2 ] || fail "expected entrypoint resolution failure"
grep -Fqx "checker_module_infra_failed: could not resolve checker directory from $link" "$scratch/stderr" ||
  fail "expected the resolver diagnostic"

rm "$installed/lib/$module"
ln -s "$decoy" "$installed/lib/$module"
run "$checker"
expect_module_error "$installed/lib/$module"

mv "$installed/lib" "$installed/lib.saved"
ln -s "$scratch/lib" "$installed/lib"
run "$checker"
expect_module_error "$installed/lib"

echo 'checker_module_loading_ok'
