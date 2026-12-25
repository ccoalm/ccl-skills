#!/usr/bin/env bash
set -euo pipefail
# Ruby takes its encoding from the locale; under a POSIX/unset locale it reads the UTF-8 skill text as US-ASCII and crashes. Pin UTF-8, as CI runs.
case " ${RUBYOPT:-} " in *" -Ku "*) ;; *) export RUBYOPT="-Ku${RUBYOPT:+ $RUBYOPT}" ;; esac

root="${1:-.}"

if [[ ! -d "$root" ]]; then
  echo "ccl_skill_root_not_found: $root" >&2
  exit 2
fi

if [[ ! -x "$root/skills/skill-extraction-workflow/scripts/validate-skill.sh" ]]; then
  echo "missing_validate_script: $root/skills/skill-extraction-workflow/scripts/validate-skill.sh" >&2
  exit 2
fi

for required_cmd in ruby rg git; do
  if ! command -v "$required_cmd" >/dev/null 2>&1; then
    echo "missing_required_command: $required_cmd" >&2
    exit 2
  fi
done

resolve_checker_scripts_dir() {
  local checker_source="$1"
  local checker_target
  local checker_hops=0

  while [[ -L "$checker_source" ]]; do
    checker_hops=$((checker_hops + 1))
    if (( checker_hops > 8 )); then
      return 1
    fi
    checker_target="$(readlink "$checker_source")" || return 1
    if [[ "$checker_target" == /* ]]; then
      checker_source="$checker_target"
    else
      checker_source="$(dirname "$checker_source")/$checker_target"
    fi
  done

  CDPATH= cd -- "$(dirname "$checker_source")" && pwd -P
}

"$root/skills/skill-extraction-workflow/scripts/validate-skill.sh" "$root/skills"

# Source checks from this installation, not from the tree being checked.
if ! checker_module_parent="$(resolve_checker_scripts_dir "${BASH_SOURCE[0]}")" || [[ -z "$checker_module_parent" ]]; then
  echo "checker_module_infra_failed: could not resolve checker directory from ${BASH_SOURCE[0]}" >&2
  exit 2
fi
checker_lib_dir="$checker_module_parent/lib"
if [[ -L "$checker_lib_dir" || ! -d "$checker_lib_dir" ]]; then
  echo "checker_module_infra_failed: $checker_lib_dir" >&2
  exit 2
fi

# Keep these as top-level sources so errexit, state and EXIT traps are shared.
for checker_module_name in skill-metadata.sh content-scans.sh shell-scans.sh leakage-checks.sh route-existence.sh; do
  checker_module="$checker_lib_dir/$checker_module_name"
  if [[ -L "$checker_module" || ! -f "$checker_module" || ! -r "$checker_module" || ! -s "$checker_module" ]]; then
    echo "checker_module_infra_failed: $checker_module" >&2
    exit 2
  fi
  source "$checker_module"
done

# Cross-skill .md reference existence check: when a reference points at
# another .md file (e.g. `../product-ui-ux-design/references/foo.md`,
# `product-ui-ux-design/references/foo.md`, or `references/foo.md`), verify
# the target file actually exists. A rename or removal of the target file
# otherwise breaks the routing chain silently. BLOCKING since 2026-08-02 (was
# warn-only advisory): a broken reference fails the gate.
# Append-only ledger rows may legitimately cite a renamed/removed references
# file as historical provenance (the ledger must never be edited, so a stale
# citation there has no legal fix). Exemptions key on "<repo-relative path>
# <cited ref> <sha256 of the citing line>": the digest binds the waiver to the
# historical row it was written for, so a NEW row reusing the same dead path
# still blocks, and an edited historical row reds instead of riding the waiver.
# Anything else still blocks. Add an entry with a reason only
# when a real rename or a deletion on purpose creates the collision; applied exemptions are printed,
# never silent.
md_ref_exempt() {
  case "$1" in
    # The Go and Python architecture skills were merged into software-architecture.
    # These four ledger rows cite reference files by their path in the old skills;
    # the files now live under skills/software-architecture/references/, and each
    # row's firing-path anchor is still checked there through the moved-path table
    # in register-firing-path-resolution.rb.
    "skills/skill-extraction-workflow/references/source-register.md go-microservice-architecture/references/cross-cutting-concerns.md 46bfd05ba4fc2568eeab33a640d225fbaccedaff0f4b116f07985a21e9260a86") return 0 ;;
    "skills/skill-extraction-workflow/references/source-register.md python-service-architecture/references/packaging-runtime-readiness.md a04c2b6e5e557ac27f600af3f5a3d36724cd42fe5dc15d5e943a56d924208b74") return 0 ;;
    "skills/skill-extraction-workflow/references/source-register.md go-microservice-architecture/references/architecture-playbook.md f411d3528cb5f25a1f451e8a3097f43af64f3ac6ad87503722c26b92b65dab37") return 0 ;;
    "skills/skill-extraction-workflow/references/source-register.md python-service-architecture/references/architecture-playbook.md f9c75d4307b466aa2a217da324677a598a9124fa98d29f8de881dca298324283") return 0 ;;
    # The page about the online table of test cases was deleted with that feature.
    "skills/skill-extraction-workflow/references/source-register.md test-artifact-management/references/bitable-setup.md cdfc71e61627e545fb89de9e05dec6186da7e40798ce71776bae14d26aa92e1a") return 0 ;;
    *) return 1 ;;
  esac
}
md_ref_broken=0
bootstrap_arg=()
if [ -f "$root/agent-context/session-start.md" ]; then
  bootstrap_arg=("$root/agent-context/session-start.md")
  bootstrap_scan_state="covered"
else
  bootstrap_scan_state="skipped-missing"
fi
rg_err_tmp="$(mktemp "${TMPDIR:-/tmp}/mdref-rg-err.XXXXXX")" || { echo "md_reference_scan_error: mktemp failed" >&2; exit 1; }
rg_rc=0
rg_out="$(rg -n '`(\.\./)?[a-z][a-z0-9_-]*(/references)?/[a-z][a-z0-9_./-]+\.md`' "$root"/skills/*/references/*.md "$root"/skills/*/SKILL.md "${bootstrap_arg[@]+"${bootstrap_arg[@]}"}" 2>"$rg_err_tmp")" || rg_rc=$?
if [ "$rg_rc" -gt 1 ] && [ -z "$rg_out" ]; then
  cat "$rg_err_tmp" >&2
  echo "md_reference_scan_error: rg exited $rg_rc with no usable output" >&2
  rm -f "$rg_err_tmp"
  exit 1
fi
if [ -z "$rg_out" ]; then
  # Zero candidates: this repo always carries at least one <pkg>/references/*.md
  # citation, so an empty stream means the scan broke (glob/pattern/path
  # regression), not that there is nothing to check.
  echo "md_reference_scan_error: zero candidate lines" >&2
  rm -f "$rg_err_tmp"
  exit 1
fi
if [ "$rg_rc" -gt 1 ]; then
  # rg exits 2 on hard errors AND on partial failures (an unreadable file or a
  # broken glob): with partial failures it still prints usable matches, so only
  # an EMPTY result is a scan failure worth blocking every downstream gate for.
  echo "md_reference_scan_partial: rg exited $rg_rc; continuing with the matched subset:" >&2
  cat "$rg_err_tmp" >&2
  bootstrap_scan_state="partial-unverified"
fi
rm -f "$rg_err_tmp"
md_ref_tmp="$(mktemp "${TMPDIR:-/tmp}/mdref-scan.XXXXXX")" || { echo "md_reference_scan_error: mktemp failed" >&2; exit 1; }
md_ref_scan_rc=0
printf '%s\n' "$rg_out" | ruby -Ku -rdigest -e '
  STDIN.binmode
  STDOUT.binmode
  root = ARGV[0].dup.force_encoding(Encoding::BINARY)
  colon = ":".b
  slash = "/".b
  lf = "\n".b
  nul = "\0".b
  root_clean = root.sub(%r{/\z}n, "".b)
  prefix_raw = root + slash
  prefix_clean = root_clean + slash
  ref_re = /`((?:\.\.\/)?(?:[a-z][a-z0-9_-]+\/)?references\/[a-z][a-z0-9_.\/-]+\.md)`/
  STDIN.each_line(lf) do |raw|
    line = raw.chomp(lf)
    next if line.empty?
    if line.start_with?(prefix_raw)
      rel_and_rest = line.byteslice(prefix_raw.bytesize, line.bytesize - prefix_raw.bytesize)
      rel_part, lineno, match = rel_and_rest.split(colon, 3)
      path = prefix_raw + rel_part.to_s.b
    elsif line.start_with?(prefix_clean)
      rel_and_rest = line.byteslice(prefix_clean.bytesize, line.bytesize - prefix_clean.bytesize)
      rel_part, lineno, match = rel_and_rest.split(colon, 3)
      path = prefix_clean + rel_part.to_s.b
    else
      path, lineno, match = line.split(colon, 3)
      rel_part = path
    end
    next if match.nil? || match.empty?
    match_utf8 = match.dup.force_encoding(Encoding::UTF_8).scrub("?")
    refs = match_utf8.scan(ref_re).flatten.uniq
    next if refs.empty?
    path_rel = rel_part.sub(%r{\A(?:\./|/)+}n, "".b)
    calling_skill = path_rel.start_with?("skills/".b) ? path_rel.split(slash, 3)[1].to_s.b : "".b
    digest = nil
    refs.each do |ref|
      ref_b = ref.dup.force_encoding(Encoding::BINARY)
      candidate = if ref.start_with?("../")
        root + "/skills/".b + ref.delete_prefix("../").b
      elsif ref.include?("/references/") && !ref.start_with?("references/")
        root + "/skills/".b + ref_b
      else
        root + "/skills/".b + calling_skill + slash + ref_b
      end
      next if File.file?(candidate)
      digest ||= Digest::SHA256.hexdigest(match)
      STDOUT.write([path_rel, ref_b, digest.b, path, lineno, candidate].join(nul) + nul)
    end
  end
' -- "$root" >"$md_ref_tmp" || md_ref_scan_rc=$?
while IFS= read -r -d '' path_rel &&
      IFS= read -r -d '' ref &&
      IFS= read -r -d '' line_digest &&
      IFS= read -r -d '' path &&
      IFS= read -r -d '' lineno &&
      IFS= read -r -d '' candidate; do
  if md_ref_exempt "$path_rel $ref $line_digest"; then
    echo "md_reference_exempt: $path:$lineno cites \`$ref\` — exempt (append-only historical citation)"
  else
    echo "md_reference_block: $path:$lineno cites \`$ref\` but $candidate does not exist" >&2
    md_ref_broken=$((md_ref_broken + 1))
  fi
done <"$md_ref_tmp"
rm -f "$md_ref_tmp"
if [ "$md_ref_scan_rc" -ne 0 ]; then
  echo "md_reference_block: md_reference_check Ruby scanner exited $md_ref_scan_rc — failing closed" >&2
  echo "md_reference_scan_error: ruby exited $md_ref_scan_rc" >&2
  md_ref_broken=$((md_ref_broken + 1))
fi
if [[ "$md_ref_broken" -gt 0 ]]; then
  echo "md_reference_check: $md_ref_broken broken .md reference(s) above — blocking; a routed-to file was renamed or removed, update the citation or restore the target"
fi
echo "md_reference_check_done"
if [ "$bootstrap_scan_state" = "covered" ]; then
  bootstrap_ref_hits="$(printf '%s\n' "$rg_out" | grep -cF "$root/agent-context/session-start.md:" || true)"
  echo "bootstrap_scan: covered refs=$bootstrap_ref_hits"
else
  echo "bootstrap_scan: $bootstrap_scan_state"
fi
# The two sync checks above are BLOCKING but their exit verdict is deferred to
# just after the impact-chain / register gates (search: sync_reference_blocking_failed)
# so one run shows THOSE gates' diagnostics alongside the sync violations. Later
# sections (eval-routing, size gate, final tokens) keep the script's fail-fast
# per-section shape: a sync failure exits before them by design.
# Structural guard for the deferral: no earlier exit path (including a future
# early-return added to an intervening section) may drop a pending sync
# verdict. The guard fires ONLY when the process is exiting 0 with violations
# pending — the explicit verdict below and every non-zero exit pass through
# silently with their original status.
sync_verdict_guard() {
  _guard_rc=$?
  if [ "$_guard_rc" -eq 0 ] && { [ "$route_check_rc" -eq 1 ] || [ "$md_ref_broken" -gt 0 ] || [ "${sync_pointer_rc:-0}" -eq 1 ]; }; then
    echo "sync_reference_blocking_failed: stale route reference(s) and/or broken .md reference(s) and/or semantic sync registry violation(s) above block the gate (reached via an early-exit path; blocking since 2026-08-02)" >&2
    exit 1
  fi
  exit "$_guard_rc"
}
trap sync_verdict_guard EXIT

# Semantic tier of the sync family (C-1): declared pinned pairs (always-on
# pointer literals AND their canonical anchors) plus the security-four-questions
# predicate-subset registry. Same blocking strength as the syntactic tier; its
# verdict joins the deferred combined verdict below. The gate program resolves
# NEXT TO THIS VALIDATOR (never from the judged tree — an in-tree copy could be
# doctored to `exit 0`), following the impact-chain gate's one-versioned-unit
# rule. The output is captured so a marked skip (missing agent-context/session-start.md /
# package) downgrades the final clean token — a skip must never read as a
# clean full evaluation.
sync_pointer_rc=0
sync_pointer_out=""
sync_pointer_err=""
sync_pointer_skipped=0
if [[ -z "${checker_scripts_dir:-}" ]]; then
  if ! checker_scripts_dir="$(resolve_checker_scripts_dir "${BASH_SOURCE[0]}")"; then
    checker_scripts_dir=""
    echo "sync_pointer_infra_failed: could not resolve the validator script directory from ${BASH_SOURCE[0]}" >&2
    exit 2
  fi
fi
sync_pointer_script="$checker_scripts_dir/check-sync-pointers.sh"
if [[ -L "$sync_pointer_script" || ! -f "$sync_pointer_script" ]]; then
  echo "sync_pointer_infra_failed: check-sync-pointers.sh missing or not a regular file beside the validator: $sync_pointer_script" >&2
  exit 2
fi
sync_pointer_err_tmp="$(mktemp "${TMPDIR:-/tmp}/sync-pointer-err.XXXXXX")" || { echo "sync_pointer_infra_failed: mktemp failed" >&2; exit 2; }
sync_pointer_out="$(bash "$sync_pointer_script" "$root" 2>"$sync_pointer_err_tmp")" || sync_pointer_rc=$?
sync_pointer_err="$(cat "$sync_pointer_err_tmp")"
rm -f "$sync_pointer_err_tmp"
# Replay on the original channels: markers to stdout, diagnostics to stderr.
printf '%s\n' "$sync_pointer_out"
[ -n "$sync_pointer_err" ] && printf '%s\n' "$sync_pointer_err" >&2
if [ "$sync_pointer_rc" -ne 0 ] && [ "$sync_pointer_rc" -ne 1 ]; then
  echo "sync_pointer_infra_failed rc=$sync_pointer_rc (semantic sync gate could not run — fail-closed)" >&2
  exit 2
fi
case "$sync_pointer_out" in
  *check_skipped*) sync_pointer_skipped=1 ;;
esac

# Shared process gates that are easy to weaken by updating only an entrypoint
# while leaving the default template or retrospective reference with old exits.
project_assessment_template="$root/skills/product-rd-workflow/references/existing-project-assessment-report.md"
if [[ ! -f "$project_assessment_template" ]]; then
  echo "project_assessment_template_missing: $project_assessment_template" >&2
  exit 1
fi
project_assessment_template_text="$(<"$project_assessment_template")"
for required_phrase in \
  "Assessment launch checklist" \
  "product/user paths" \
  "architecture/implementation owners" \
  "test-layer matrix owner" \
  "UI/UX surfaces" \
  "runtime/host evidence surface" \
  "unavailable/live/manual boundaries" \
  "extraction/learning trigger" \
  "Closeout outputs" \
  "project findings or fixes" \
  "verification evidence by layer" \
  "issue/risk registration" \
  "reusable-process disposition"; do
  if [[ "$project_assessment_template_text" != *"$required_phrase"* ]]; then
    echo "project_assessment_template_gate_missing: $required_phrase" >&2
    exit 1
  fi
done
echo "project_assessment_template_gate_ok"

skill_extraction_entry="$root/skills/skill-extraction-workflow/SKILL.md"
task_retro_reference="$root/skills/skill-extraction-workflow/references/source-to-skill-extraction.md"
if [[ ! -f "$skill_extraction_entry" ]]; then
  echo "skill_extraction_entry_missing: $skill_extraction_entry" >&2
  exit 1
fi
if [[ ! -f "$task_retro_reference" ]]; then
  echo "task_retro_reference_missing: $task_retro_reference" >&2
  exit 1
fi
skill_extraction_entry_text="$(<"$skill_extraction_entry")"
task_retro_reference_text="$(<"$task_retro_reference")"
for required_phrase in \
  "would other teammates hit this" \
  "will we forget next time" \
  "teamwide recurrence" \
  "reusable routing/process/team failure" \
  "memory-only landing as insufficient"; do
  if [[ "$skill_extraction_entry_text" != *"$required_phrase"* ]]; then
    echo "skill_extraction_teammate_trigger_gate_missing: $required_phrase" >&2
    exit 1
  fi
done
for required_phrase in \
  "shared-skill vs memory-only boundary" \
  "not a reusable process, routing, testing, design, review, or teamwide failure" \
  "Do not classify reusable process defects" \
  "others will hit this too" \
  "shared skill/reference/validator/checklist/project-template landing"; do
  if [[ "$task_retro_reference_text" != *"$required_phrase"* ]]; then
    echo "task_retro_memory_escape_gate_missing: $required_phrase" >&2
    exit 1
  fi
done
echo "task_retro_memory_escape_gate_ok"

testing_strategy_entry="$root/skills/testing-strategy/SKILL.md"
product_rd_entry="$root/skills/product-rd-workflow/SKILL.md"
if [[ ! -f "$testing_strategy_entry" ]]; then
  echo "testing_strategy_entry_missing: $testing_strategy_entry" >&2
  exit 1
fi
if [[ ! -f "$product_rd_entry" ]]; then
  echo "product_rd_entry_missing: $product_rd_entry" >&2
  exit 1
fi
testing_strategy_entry_text="$(<"$testing_strategy_entry")"
if ! product_rd_entry_text="$(<"$product_rd_entry")" 2>/dev/null; then
  echo "product_rd_entrypoint_anchor_gate_scan_error: failed reading $product_rd_entry" >&2
  exit 1
fi
for required_phrase in \
  "先写测试用例" \
  "test cases first" \
  "test-case register first" \
  "expected current result" \
  "RED-before-implementation rule" \
  "run RED before implementation" \
  "Do not answer \"tests are complete\" from command output alone"; do
  if [[ "$testing_strategy_entry_text" != *"$required_phrase"* ]]; then
    echo "testing_strategy_test_case_first_gate_missing: $required_phrase" >&2
    exit 1
  fi
done
for required_phrase in \
  "test-case register" \
  "test-case-first is the default gate" \
  "run it RED before coding" \
  "not applicable: behavior-neutral/docs/config-only" \
  "do not claim TDD"; do
  if [[ "$product_rd_entry_text" != *"$required_phrase"* ]]; then
    echo "product_rd_test_case_first_gate_missing: $required_phrase" >&2
    exit 1
  fi
done
# Product-rd entrypoint semantic-anchor gate: a targeted, non-comprehensive
# backstop for B0 entrypoint slimming. It protects high-risk semantic phrases and
# section anchors; full semantic-control still requires the B0 checklist,
# behavioral evidence, and dual-track review. Intentional replacements should
# update this list in the same MR.
for required_phrase in \
  "Implementation entry / re-entry gate" \
  "a context summary, compacted memory or the remains of an earlier answer do not establish the plan/spec" \
  "Reaching the first implementation edit without this boundary record is a process defect" \
  "High-risk resilience gating: when a feature touches money" \
  "Diagnostic spec-match baseline gate" \
  "do NOT treat the description in the user's message as the authoritative spec" \
  "Owner-dispatch firing gate" \
  "the START of work on the substance of the design, not only its completion" \
  "this workflow classifies the artifact before implementation" \
  "### Pre-Final Continuation Gate" \
  "Run this gate before finalizing a product R&D turn after any delivery slice lands" \
  "fetch/update the target ref from its remote immediately before classifying the slice landed" \
  'Deferred-evidence continuation check (`DFE-CONT`)' \
  "Report deferred real evidence as" \
  "Stop only for an explicit stop/pause instruction" \
  "while a required review/challenge is pending or inconclusive, do not send a final answer that only reports completion or calls the work solved, fixed or fully closed" \
  "### Feature Deprecation" \
  'A deprecation slice is `complete` only when steps'; do
  if [[ "$product_rd_entry_text" == *"$required_phrase"* ]]; then
    continue
  else
    echo "product_rd_entrypoint_anchor_gate_missing: $required_phrase" >&2
    echo "fix: keep the stable anchor in product-rd-workflow/SKILL.md, or update this gate in the same MR when intentionally replacing the anchor" >&2
    exit 1
  fi
done
echo "product_rd_entrypoint_anchor_gate_ok"
for required_phrase in \
  "Test-case register before fixes/tests" \
  "RED/pass-existing/blocked/gap status" \
  "Running test commands before writing the test-case register"; do
  if [[ "$project_assessment_template_text" != *"$required_phrase"* ]]; then
    echo "project_assessment_test_case_first_gate_missing: $required_phrase" >&2
    exit 1
  fi
done
for required_phrase in \
  "tests were run before test cases" \
  'target-output map must include `testing-strategy`' \
  'coordinating workflow such as `product-rd-workflow`' \
  "durable test-case-first prevention rule"; do
  if [[ "$skill_extraction_entry_text" != *"$required_phrase"* ]]; then
    echo "skill_extraction_test_case_first_gate_missing: $required_phrase" >&2
    exit 1
  fi
done
echo "test_case_first_gate_ok"

# Contract-anchor gate: declarative wording-existence pins for load-bearing
# prose contracts that structural checks cannot see (verdict-taxonomy
# discriminators, stop-condition predicates, externally verified numeric
# tiers). Checker and its contract-anchors.tsv table resolve NEXT TO THIS
# VALIDATOR (one-versioned-unit rule, same as the sync-pointer gate — an
# in-tree copy could be doctored to exit 0). Red = a pinned contract sentence
# drifted, was deleted, or became ambiguous; the remedy is printed by the
# checker (restore the wording, or update the anchor row in the same MR for an
# intentional contract change). Self-proof: test_check_contract_anchors.sh
# (fast) and test_pinned_phrase_mutation_walk.sh (heavy).
contract_anchor_script="$checker_scripts_dir/check-contract-anchors.sh"
if [[ -L "$contract_anchor_script" || ! -f "$contract_anchor_script" ]]; then
  echo "contract_anchor_infra_failed: check-contract-anchors.sh missing or not a regular file beside the validator: $contract_anchor_script" >&2
  exit 2
fi
contract_anchor_rc=0
contract_anchor_out="$(bash "$contract_anchor_script" "$root")" || contract_anchor_rc=$?
[ -n "$contract_anchor_out" ] && printf '%s\n' "$contract_anchor_out"
if [ "$contract_anchor_rc" -eq 1 ]; then
  echo "contract_anchor_gate_blocking_failed: pinned contract wording drifted (diagnostics above)" >&2
  exit 1
elif [ "$contract_anchor_rc" -ne 0 ]; then
  echo "contract_anchor_infra_failed: rc=$contract_anchor_rc (contract-anchor gate could not run — fail-closed)" >&2
  exit 2
fi
if ! printf '%s\n' "$contract_anchor_out" | grep -qE '^contract_anchor_gate_ok \([0-9]+ anchors\)$'; then
  echo "contract_anchor_infra_failed: green output grammar missing (expected: contract_anchor_gate_ok (N anchors))" >&2
  exit 2
fi

# Post-cleanup register check: after a project-specific extraction batch is
# migrated out of the shared skill tree, the source-register.md template must
# not silently grow new project-specific dated entries. The rule in
# skill-extraction-workflow/SKILL.md (Extraction lifecycle handoff) forbids
# adding new project-specific provenance to that file. This check enforces it.
if [[ -f "$root/skills/skill-extraction-workflow/references/source-register.md" ]]; then
  ct_count=$(rg -c "^## Current Task:" "$root/skills/skill-extraction-workflow/references/source-register.md" 2>/dev/null || echo 0)
  if [[ "$ct_count" -gt 0 ]]; then
    echo "warn_project_specific_register_entries: skill-extraction-workflow/references/source-register.md contains $ct_count '## Current Task:' section(s); per the Extraction lifecycle handoff rule, project-specific dated entries must live in the private alias archive, not in the shared skill tree" >&2
    echo "post_cleanup_register_pattern_failed"
    exit 1
  fi
  echo "post_cleanup_register_pattern_ok"
fi

# `--is-inside-work-tree` alone is not the right predicate: an exported copy
# unpacked INSIDE some other checkout answers `true`, and every gate below would
# then adjudicate that enclosing repository's git state while reading $root's
# files — the wrong tree, reported as a clean landing. Require $root to be the
# work tree's own top level, so a nested export takes the interim branch with a
# real non-git export.
root_worktree_toplevel=""
if git -C "$root" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  if git_toplevel_raw="$(git -C "$root" rev-parse --show-toplevel 2>/dev/null)" \
     && [ -n "$git_toplevel_raw" ] && [ -d "$git_toplevel_raw" ]; then
    # Normalize both sides: $root may be given with symlinked or relative
    # components, and a textual comparison against git's physical path would
    # false-negative a legitimate repository root.
    root_physical="$(cd "$root" 2>/dev/null && pwd -P)" || root_physical=""
    toplevel_physical="$(cd "$git_toplevel_raw" 2>/dev/null && pwd -P)" || toplevel_physical=""
    if [ -n "$root_physical" ] && [ "$root_physical" = "$toplevel_physical" ]; then
      root_worktree_toplevel="$toplevel_physical"
    fi
  fi
fi

if [ -n "$root_worktree_toplevel" ]; then
  # The gate program lives beside this checker (impact-chain-gate.rb) and is
  # resolved from THIS script's directory, not from $root: the checker and the
  # gate are one versioned unit, and a harness pointing CHECK_SCRIPT_UNDER_TEST
  # at a working-tree checker must exercise the same working-tree gate rather
  # than a stale committed copy inside the target repo.
  # Resolve file- and directory-level symlinks once so every checker-adjacent
  # helper comes from the same versioned script directory.
  if ! checker_scripts_dir="$(resolve_checker_scripts_dir "${BASH_SOURCE[0]}")"; then
    echo "missing_impact_chain_gate: could not resolve checker script directory from ${BASH_SOURCE[0]}" >&2
    exit 2
  fi
  impact_chain_gate="$checker_scripts_dir/impact-chain-gate.rb"
  if [[ -L "$impact_chain_gate" || ! -f "$impact_chain_gate" ]]; then
    echo "missing_impact_chain_gate: $impact_chain_gate (must be a regular file beside the checker, not a symlink)" >&2
    exit 2
  fi
  ruby "$impact_chain_gate" "$root"

  # No merge-side ledger-binding probe runs here, deliberately: this checker also
  # runs against synthetic fixtures inside other suites, where such a probe cannot
  # operate and reddens suites that do not own it. That gate's own suite covers the
  # real-checkout path and the CI step enforces it. Do not re-add one here.

  # Whole-ledger firing-path resolution. The impact-chain gate above is
  # diff-scoped by design, so a row's firing path is machine-checked exactly once
  # — at the commit that added it. Nothing re-checks it afterwards, while the
  # prose it anchors into stays living text, so a later move/reword of an
  # anchored rule silently voids that row's firing evidence with every gate
  # green. This one re-resolves every locator in the ledger, historical rows
  # included.
  firing_path_gate="$checker_scripts_dir/register-firing-path-resolution.rb"
  if [[ -L "$firing_path_gate" || ! -f "$firing_path_gate" ]]; then
    echo "missing_register_firing_path_gate: $firing_path_gate (must be a regular file beside the checker, not a symlink)" >&2
    exit 2
  fi
  # Consumption is a symmetric contract: a clean rc must pair with the gate's
  # clean terminal line. A bare call site cannot tell a real clean run from a
  # gate that died quietly (a crash where `set -e` is disarmed, a reworded
  # token, an early `exit 0`) — both arrive as rc=0, and the checker would
  # certify a gate that adjudicated nothing. The rc is captured without early
  # exit so the gate's own diagnostics still reach the log on every tier.
  # stdout and stderr are captured SEPARATELY. Merging them makes the terminal
  # line unlocatable: with `2>&1` any stderr write can land after the gate's
  # final puts, so the check can only ask "does some line carry the token",
  # which a gate that printed its token and then died silently also satisfies.
  # Split streams let the contract be "the LAST non-empty stdout line is the
  # token", which that failure cannot meet.
  # One checked directory plus a trap, not two bare `mktemp`s: an unchecked
  # mktemp failure exits with whatever rc it happened to have (typically 1,
  # indistinguishable from an adjudicated ledger violation) and a second failure
  # would leak the first file. A signal mid-run would leak both.
  if ! fp_tmp_dir="$(mktemp -d "${TMPDIR:-/tmp}/firingpath.XXXXXX")"; then
    echo "register_firing_path_gate_failed: could not create a temporary directory for the gate's output (infrastructure failure, not an adjudicated ledger violation)" >&2
    exit 2
  fi
  # COMPOSE with the script-level EXIT trap, never replace it: `sync_verdict_guard`
  # is armed above and converts a would-be rc=0 early exit into the deferred sync
  # verdict. A bare `trap ... EXIT` here would silently disarm it for the rest of
  # the checker, and a bare `trap - EXIT` afterwards would leave it disarmed all
  # the way to its own teardown — harmless only for as long as every exit in that
  # span happens to be non-zero, which is not a property anyone editing later
  # would know they have to preserve.
  # Capture `$?` FIRST and restore it before delegating: `rm -rf` succeeds and
  # overwrites the pending status with 0, so a naive `rm; sync_verdict_guard`
  # makes the guard read 0 and `exit 0` — turning this block's `exit 2` for a
  # failed output read into a silent success while the trap is armed.
  trap 'fp_trap_rc=$?; rm -rf "${fp_tmp_dir:-}"; (exit "$fp_trap_rc"); sync_verdict_guard' EXIT
  ruby "$firing_path_gate" "$root" >"$fp_tmp_dir/out" 2>"$fp_tmp_dir/err" && fp_rc=0 || fp_rc=$?
  if ! firing_path_out="$(cat "$fp_tmp_dir/out")" || ! firing_path_err="$(cat "$fp_tmp_dir/err")"; then
    echo "register_firing_path_gate_failed: could not read back the gate's captured output (infrastructure failure, not an adjudicated ledger violation)" >&2
    exit 2
  fi
  rm -rf "$fp_tmp_dir"
  trap sync_verdict_guard EXIT
  # Not a bare AND-list: under `set -e` an empty-success print would abort the
  # checker unexplained. Diagnostics always replay to stderr (CI scrapes stderr
  # for causes); the contract checks below read the captured strings.
  [ -n "$firing_path_err" ] && printf '%s\n' "$firing_path_err" >&2
  if [ -n "$firing_path_out" ]; then
    if [ "$fp_rc" -eq 0 ]; then
      printf '%s\n' "$firing_path_out"
    else
      printf '%s\n' "$firing_path_out" >&2
    fi
  fi
  if [ "$fp_rc" -ne 0 ]; then
    # A non-zero rc alone does not say WHICH tier failed. The gate reports a
    # ledger violation by naming it; a Ruby syntax error, an uncaught exception,
    # or a silent `exit 1` also arrive as rc=1 with no such diagnostic, and
    # forwarding that as rc=1 tells CI "the ledger is wrong" when the truth is
    # "the gate did not run". Only a diagnosed rc=1 stays a rule failure.
    if [ "$fp_rc" -eq 1 ] \
       && grep -qE '^register_firing_path_(malformed|unresolved)' <<<"$firing_path_err"; then
      exit 1
    fi
    echo "register_firing_path_gate_failed: gate exited $fp_rc without a register_firing_path_malformed/unresolved diagnostic (gate malfunction or infrastructure failure, not an adjudicated ledger violation)" >&2
    exit 2
  fi
  # The token must be the LAST non-empty stdout line and be complete.
  #   - last line, not any line: a gate that prints its token and then dies on a
  #     later path would otherwise still read as clean.
  #   - whole-line anchored: an unanchored fragment also accepts the truncated
  #     line a gate crashing mid-print emits.
  #   - the COUNT is not constrained here. Zero is only suspicious when the
  #     ledger actually carries declarations, and only the gate can see that;
  #     it owns the scanner-failure verdict (a checker-side non-zero floor
  #     false-reds a legitimately declaration-free register).
  # Here-string, NOT `printf | grep -q`: under this script's `pipefail`, `grep -q`
  # exits at the first match while the writer still has data queued, the writer
  # takes SIGPIPE, and the pipeline reports 141 — inverting the check into a
  # false RED on any sufficiently chatty gate (the failure this repository
  # already hit once in the review-gate CLI wrappers).
  # awk, not `grep -v ... | tail`: on empty gate output grep matches nothing and
  # exits 1, which under `pipefail` fails the assignment and aborts the whole
  # checker with rc=1 — turning the "gate printed nothing" case into an
  # unexplained checker crash instead of the rc=2 malfunction verdict below.
  # awk exits 0 whether or not it saw a non-empty line.
  # The gate's waiver-row bindings can be replaced through an injected table so
  # fixtures can describe their own synthetic ledger. That seam must never yield
  # a clean landing — an inherited test environment would otherwise silently
  # disable the digest and missing-row layers on a real run.
  if grep -q '^register_firing_path_exempt_digests_injected:' <<<"$firing_path_out"; then
    echo "ccl_skill_check_interim_notice: the firing-path gate ran with an injected EXEMPT digest table, so the built-in waiver-row bindings were not enforced; this run is interim, not clean-landing"
    firing_path_digests_injected=1
  fi
  firing_path_last_line="$(awk 'NF { last = $0 } END { print last }' <<<"$firing_path_out")"
  if ! grep -qE '^register_firing_path_resolution_ok \([0-9]+ locators resolved\)$' <<<"$firing_path_last_line"; then
    echo "register_firing_path_terminal_missing: gate exited 0 but its last non-empty stdout line is not a complete ok terminal line (gate malfunction, not a clean run)" >&2
    exit 2
  fi

  # Register pending/interim status <-> clean-landing mutual exclusion.
  # The prose rule ("any `pending` row blocks a complete/final claim", and an
  # `interim` checkpoint is not complete either) had no machine firing point, so
  # the dual-track challenge had to catch "claimed clean/complete while a changed
  # register row is still pending/interim" by hand across rounds. This wires the
  # two together: if the ADDED source-register diff introduces any row whose
  # status cell is a non-terminal `pending`/`interim`, the run is forced to
  # interim (clean_ok is suppressed at the final token below). It is a downgrade,
  # NOT a hard block — committing an interim/pending checkpoint is legitimate;
  # calling it a clean landing is not. Scoped to the ADDED diff (not the whole
  # historical ledger) so pre-existing pending/interim rows never block a fresh
  # commit. A WHOLE-cell match (`pending`/`interim` after stripping backticks)
  # targets the status column only: prose cells are sentences, never a lone
  # status word, and impact-chain rows can only be updated/unchanged/routed/
  # not-applicable, so this fires only on the non-impact-chain row families that
  # legitimately use pending/interim.
  pending_status_gate="$checker_scripts_dir/source-register-pending-status.rb"
  if [[ -L "$pending_status_gate" || ! -f "$pending_status_gate" ]]; then
    echo "missing_source_register_pending_status_gate: $pending_status_gate (must be a regular file beside the checker, not a symlink)" >&2
    exit 2
  fi
  register_nonterminal_status="$(ruby "$pending_status_gate" "$root")"
  case "$register_nonterminal_status" in
    0|1) ;;
    *)
      echo "register_pending_status_gate_failed: expected 0 or 1 from $pending_status_gate" >&2
      exit 2
      ;;
  esac

  # Evidence-record claims. The prose rules that a blocked verification step is
  # not closed by naming the blockage, and that a recorded result comes from a
  # run, had no firing point: a handoff closed three steps as "unrunnable" with
  # no attempt and cited identifiers absent from the code, and every gate the
  # executor ran stayed green. This reads only the lines the change adds under
  # a round's evidence/ Markdown and blocks: an unable-to-run line with no
  # `attempted: `<command>` -> rc=<n>` record, and identifiers, repository
  # scripts or script flags found at neither the merge base nor the working
  # tree. It never executes text from the records.
  evidence_claims_gate="$checker_scripts_dir/check_evidence_claims.py"
  if [[ -L "$evidence_claims_gate" || ! -f "$evidence_claims_gate" ]]; then
    echo "missing_evidence_claims_gate: $evidence_claims_gate (must be a regular file beside the checker, not a symlink)" >&2
    exit 2
  fi
  evidence_claims_rc=0
  evidence_claims_out="$(python3 "$evidence_claims_gate" --repo "$root")" || evidence_claims_rc=$?
  case "$evidence_claims_rc" in
    0)
      if ! grep -qE '^evidence_claims_(ok \([0-9]+ lines checked\)|skipped: .+)$' <<<"$evidence_claims_out"; then
        echo "evidence_claims_terminal_missing: gate exited 0 without its terminal line (gate malfunction, not a clean run)" >&2
        exit 2
      fi
      echo "$evidence_claims_out"
      ;;
    1)
      echo "$evidence_claims_out"
      echo "evidence_claims_blocking_failed: added evidence lines above cite what the repository does not contain, or close a step as unable to run without an attempt record; record the attempted command and its rc=, fix the identifier/path/flag to what the run used, or mark the code span \`X\` (external) for a third-party name, (absent) for a name quoted as missing, or (not committed) for a scratch script" >&2
      exit 1
      ;;
    *)
      echo "evidence_claims_gate_failed: $evidence_claims_gate exited $evidence_claims_rc" >&2
      exit 2
      ;;
  esac

  git -C "$root" diff --check
  echo "diff_check_ok"
else
  # $root is not a work tree's own top level — either no git at all (exported
  # copy, build artifact directory, unpacked package) or an export nested inside
  # some other checkout, where running the gates would adjudicate the enclosing
  # repository instead. Either way the four git-dependent gates below did not
  # run against $root. Silence would let the run reach the clean-landing token
  # with all four skipped, so mark it interim — skip must never read as clean.
  echo "ccl_skill_check_interim_notice: $root is not a git work tree root — git-dependent gates (impact-chain, firing-path resolution, register pending-status, diff --check) not run; this run is interim, not clean-landing"
  git_dependent_gates_skipped=1
fi

# Combined blocking verdict for the two sync checks (route existence +
# cross-skill .md reference, diagnostics printed in their own sections above).
# Deferred to exactly here so the impact-chain / register gates above still
# report their diagnostics in the same run; the sections BELOW (lifecycle
# report, eval-routing, size gate) keep the script's fail-fast per-section
# shape and are not accumulated — each failure class exits at its own section.
# Either violation class fails the gate.
if [ "$route_check_rc" -eq 1 ] || [ "$md_ref_broken" -gt 0 ] || [ "$sync_pointer_rc" -eq 1 ]; then
  echo "sync_reference_blocking_failed: stale route reference(s) and/or broken .md reference(s) and/or semantic sync registry violation(s) above block the gate (blocking since 2026-08-02); fix the citation, restore the renamed/removed target, reword both sides of a registered sync pair together, or allowlist a genuine external skill via CCL_SKILL_ROUTE_ALLOWLIST" >&2
  exit 1
fi
# Verdict evaluated: disarm the early-exit guard so the clean path continues.
trap - EXIT

# Source-register lifecycle report (advisory — NEVER blocks, NEVER changes exit code).
# Scans only shared-ledger table rows (lines beginning with `|`) so methodology prose
# and examples do not inflate counts. Reports machine-visible cue counts for
# `supersedes:` and `revalidate-when:` without judging stale state or event truth.
# Names any `revalidate-by: <date>` marker whose date has passed (local calendar day),
# so a stale externally-anchored rule (per the "Row lifecycle" convention) gets
# re-checked instead of trusted blind. Uses Ruby (already a hard dependency for
# eval-routing.rb): Date.strptime validates a REAL calendar date, so the `<date>`
# placeholder, ISO timestamps (`...T..`), and invalid dates (e.g. 2020-99-99) do NOT
# match; Date.today avoids any external `date` command. The whole call is guarded
# with `|| true` so nothing here — even a Ruby error — can change the exit code.
# One-shot scan, not a prune/telemetry/event-monitoring job.
register="$root/skills/skill-extraction-workflow/references/source-register.md"
if [ -f "$register" ]; then
  if [[ -z "${checker_scripts_dir:-}" ]]; then
    if ! checker_scripts_dir="$(resolve_checker_scripts_dir "${BASH_SOURCE[0]}")"; then
      checker_scripts_dir=""
      echo "revalidate_check_skipped: could not resolve checker script directory from ${BASH_SOURCE[0]}" >&2
    fi
  fi
  if [[ -n "$checker_scripts_dir" ]]; then
    lifecycle_gate="$checker_scripts_dir/source-register-lifecycle.rb"
    if [[ -L "$lifecycle_gate" || ! -f "$lifecycle_gate" ]]; then
      echo "revalidate_check_skipped: missing lifecycle helper beside checker: $lifecycle_gate" >&2
    else
      ruby "$lifecycle_gate" "$register" || true
    fi
  fi
fi

# F4 Tier-1 static routing analyzer: block on objective routing-surface defects
# (dangling backticked redirects, exact trigger collisions without disambiguation).
# Advisory findings (fuzzy/possible-dangling) print but never block.
eval_routing_rc=0
ruby "$root/skills/skill-extraction-workflow/scripts/eval-routing.rb" "$root" || eval_routing_rc=$?
if [ "$eval_routing_rc" -eq 0 ]; then
  echo "eval_routing_ok"
elif [ "$eval_routing_rc" -eq 2 ]; then
  # parse/usage error (bad or absent SKILL.md frontmatter) — distinct from a routing defect
  echo "eval_routing_error: analyzer parse/usage error (see above)" >&2
  exit 2
else
  echo "eval_routing_blocking: objective routing-surface defects (see above; run: make eval-routing)" >&2
  exit 1
fi

# Entrypoint size gate (delta-blocking since 2026-07-30): gives the "consolidate; a rule
# set must not grow monotonically" Core Rule a mechanical firing path. Delta-scoped — a
# changed entrypoint that is new/crossing over
# 50KB, or an already-severe entrypoint that grew, fails the gate; the debt counters
# and recommended-band tokens stay visibility/debt-management only (not a
# clean-landing waiver and not authorization to keep growing entrypoints). The
# legacy markers (size_budget_advisory_ok|partial, size_budget_info:) are preserved.
# Since 2026-08-02 the same delta shape gates agent-context/session-start.md: a changed agent-context/session-start.md
# that grew fails the gate (the 13000B band stays advisory visibility only).
size_budget_script="$root/skills/skill-extraction-workflow/scripts/check-size-budget.sh"
if [[ -f "$size_budget_script" ]]; then
  size_budget_rc=0
  bash "$size_budget_script" "$root" || size_budget_rc=$?
  if [[ "$size_budget_rc" -eq 1 ]]; then
    echo "entrypoint_size_budget_blocking_failed (block or partial: see entrypoint_size_block lines above)" >&2
    exit 1
  elif [[ "$size_budget_rc" -ne 0 ]]; then
    echo "entrypoint_size_budget_infra_failed rc=$size_budget_rc (size gate could not run — ruby missing/crash; fail-closed)" >&2
    exit 1
  fi
else
  # The size gate is part of this gate's contract — a missing script is a broken
  # checkout, not a skippable advisory.
  echo "entrypoint_size_budget_blocking_failed: check-size-budget.sh missing" >&2
  exit 1
fi

# Final status token. The legacy `ccl_skill_check_ok` is still printed for
# backward-compatible consumers, but it is NO LONGER the last line and NO LONGER
# the sole success signal: a machine (or human) MUST read the final
# `ccl_skill_check_(clean|interim)_ok` token to tell a clean-landing R0 pass
# (private alias audit ran clean) from an interim pass (only the public fallback
# ran — private R0 NOT run). Never treat the legacy token, or the interim token,
# as clean-landing R0 evidence (see skill-extraction-workflow/references/r0-leakage-audit.md).
# Clean landing requires BOTH a private-ok R0 audit AND no pending/interim register
# rows added in this diff: a changed ledger row that is still `pending`/`interim`
# is by definition not-yet-complete work, which cannot be a clean landing.
# Likewise a partially-SKIPPED semantic sync tier (missing agent-context/session-start.md or a
# missing package) is not a full evaluation: the run keeps rc 0 for the legal
# skip states, but skip must never read as clean (same honesty shape as the
# size gate's `*_unevaluated` token).
echo "ccl_skill_check_ok"
if [[ "$r0_clean_landing_status" == "private-ok" && "${register_nonterminal_status:-0}" != "1" && "${sync_pointer_skipped:-0}" != "1" && "${git_dependent_gates_skipped:-0}" != "1" && "${firing_path_digests_injected:-0}" != "1" ]]; then
  echo "ccl_skill_check_clean_ok"
else
  if [[ "$r0_clean_landing_status" != "private-ok" ]]; then
    echo "ccl_skill_check_interim_notice: private R0 alias audit did not run (r0_status=${r0_clean_landing_status}); this is interim, NOT clean-landing — do not merge or mark R0-clean without alias_audit_ok, a named private profile, or a risk-owner waiver"
  fi
  if [[ "${register_nonterminal_status:-0}" == "1" ]]; then
    echo "ccl_skill_check_interim_notice: the changed source-register diff adds pending/interim status row(s) (see register_nonterminal_status_added above); a pending/interim ledger row blocks a clean-landing/complete claim — resolve or supersede those rows before marking this landing clean/complete"
  fi
  if [[ "${sync_pointer_skipped:-0}" == "1" ]]; then
    echo "ccl_skill_check_interim_notice: semantic sync checks were partially skipped (missing agent-context/session-start.md or package) — skip is NOT a full evaluation (sync_semantic_check_unevaluated semantics); this run is interim, not clean-landing"
  fi
  echo "ccl_skill_check_interim_ok"
fi
