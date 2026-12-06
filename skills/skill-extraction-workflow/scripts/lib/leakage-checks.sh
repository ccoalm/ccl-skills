# Evidence-card leak PREFLIGHT (best-effort, NOT the gate of record): catches obvious
# card-shaped markdown accidentally committed under skills/** (L0 storage rule, see
# l0-l1-l2-routing.md). Delegated to a dedicated, self-tested detector. The gate runs the
# detector's --self-test FIRST (fixture regression: the detector's own logic must be green
# before we trust its verdict), then the real scan. Scope is CHANGED markdown *.md under
# skills/** (integration base..worktree plus untracked / intent-to-add; base-less runs
# report a degraded warning); it does not re-police unchanged historical docs and does
# not enforce the L0 rule. R0 (actually run, not skipped) is the comprehensive
# L0-storage / leakage gate of record.
evidence_card_script="$root/skills/skill-extraction-workflow/scripts/check-evidence-card-leak.sh"
if [[ ! -f "$evidence_card_script" ]]; then
  echo "missing_evidence_card_leak_script: $evidence_card_script" >&2
  exit 2
fi
# Invoke via `bash` so a missing +x bit (common after checkout / on CI) is not a false miss.
# `--self-test-cached` runs the detector's fixture regression on cold runs and whenever the
# detector's SHA-256 changes, reusing a per-UID 0700 stamp across unchanged repeat invocations
# (strict / no-cache flags bypass the stamp; `make test-repo-gates` also runs uncached strict
# `--self-test`). A self-test FAILURE (a pure-shape assertion failed, or
# CCL_SKILL_EVIDENCE_CARD_STRICT_SELFTEST=1 flagged missing fixture infra) is BLOCKING — a
# broken detector must not be silently trusted. By default, missing git fixture infra SKIPS the
# changed-scope sub-tests inside the self-test (returning success with a printed warning and no
# cache stamp), so unrelated authors on minimal images are not blocked. The changed-file scan
# below blocks on a real offender; a base-less degraded scan is warning-pass by default (set
# CCL_SKILL_EVIDENCE_CARD_STRICT_BASE=1 to enforce coverage).
if ! bash "$evidence_card_script" --self-test-cached; then
  echo "evidence_card_leak_self_test_failed: detector self-test failed — blocking. (Set CCL_SKILL_EVIDENCE_CARD_STRICT_SELFTEST only to make missing fixture infra fail; it is not needed to pass normally.)" >&2
  exit 1
fi
if ! bash "$evidence_card_script" "$root"; then
  exit 1
fi

# Label-discovery: list every <angle-bracket-token> introduced anywhere under the
# skill tree. The script does NOT have access to the maintainer's private alias
# YAML (that file lives outside the repo), so it cannot verify each label maps to
# a sanitized capability. It prints the inventory so the maintainer can confirm
# every label is registered in the alias YAML before committing.
label_inventory="$(rg -o --no-filename '<[a-z][a-z0-9-]+>' "$root"/skills/*/SKILL.md "$root"/skills/*/references/*.md 2>/dev/null | sort -u)"
label_rg_status=$?
if [[ "$label_rg_status" -ne 0 && "$label_rg_status" -ne 1 ]]; then
  echo "label_inventory_scan_error: rg exited $label_rg_status" >&2
  exit 1
fi
if printf '%s\n' "$label_inventory" | rg -q '^(USAGE:|ripgrep |  -|    --)'; then
  echo "label_inventory_scan_error: rg help text captured instead of labels" >&2
  exit 1
fi
if [[ -n "$label_inventory" ]]; then
  echo "label_inventory_discovered (verify each exists in private alias YAML):"
  echo "$label_inventory" | sed 's/^/  /'
fi

# R0 clean-landing status, consumed by the final machine-distinguishable token.
# "private-ok"     => the private alias audit ran clean (clean-landing R0 evidence).
# "public-fallback" => no ALIAS_AUDIT_CMD; only the public diff-scoped fallback ran
#                      (interim evidence only — private R0 has NOT run).
# It defaults to interim/public-fallback so a missing/short-circuited assignment can
# never silently upgrade a run to clean.
r0_clean_landing_status="public-fallback"

# Fail-closed hook: if the maintainer has exported ALIAS_AUDIT_CMD, run it.
# The command is sourced from the maintainer's environment (typically pointing
# at a script that opens the private alias YAML and verifies every label and
# pattern). A non-zero exit blocks the check.
#
# The value is split on whitespace and exec'd directly — NOT passed to a shell —
# so a polluted environment variable cannot inject `;`/`&&`/pipes/substitutions.
# Use "<script-path> <args>" form; anything needing shell features belongs in a
# wrapper script the variable points at.
if [[ -n "${ALIAS_AUDIT_CMD:-}" ]]; then
  echo "alias_audit_cmd_running: $ALIAS_AUDIT_CMD"
  read -r -a alias_audit_argv <<<"$ALIAS_AUDIT_CMD"
  # No shell means no tilde expansion; expand a leading ~/ per word so the
  # documented `bash ~/.../run-r0-audit.sh` form keeps working.
  for i in "${!alias_audit_argv[@]}"; do
    [[ "${alias_audit_argv[$i]}" == "~/"* ]] && alias_audit_argv[$i]="$HOME/${alias_audit_argv[$i]:2}"
  done
  if ! "${alias_audit_argv[@]}"; then
    echo "alias_audit_failed" >&2
    exit 1
  fi
  echo "alias_audit_ok"
  r0_clean_landing_status="private-ok"
  echo "r0_status=private-ok"
else
  # No private alias profile on this host (a normal local machine). Instead of
  # leaving only an "audit skipped" notice, run the deterministic PUBLIC fallback:
  # a high-signal leak scan over the ADDED lines of the current diff (shared-skill
  # markdown only). The private audit, when present above, stays the strongest /
  # clean-landing R0 evidence; this fallback is public interim evidence only.
  generic_r0_scan="$root/skills/skill-extraction-workflow/scripts/generic-r0-leak-scan.sh"
  if [[ ! -f "$generic_r0_scan" ]]; then
    echo "missing_generic_r0_leak_scan_script: $generic_r0_scan" >&2
    exit 2
  fi
  # Run the matcher's own fixture self-test first (cached by 0700 per-UID SHA-256
  # stamp across unchanged runs; uncached `--self-test` runs in `make test-repo-gates`),
  # then the real diff scan. A leak hit blocks (exit 1).
  if ! bash "$generic_r0_scan" --self-test-cached >/dev/null; then
    echo "generic_r0_leak_scan_self_test_failed: matcher self-test failed — blocking" >&2
    exit 1
  fi
  if ! bash "$generic_r0_scan" "$root"; then
    exit 1
  fi
  echo "alias_audit_unavailable: ALIAS_AUDIT_CMD unset; ran the generic public leak scan over added diff lines as the public R0 fallback. Before recording interim on a multi-host machine, check whether ~/.<host>/.private-aliases/run-r0-audit.sh exists in another host profile (.claude, .codex, .gemini, .config/opencode) and rerun with ALIAS_AUDIT_CMD set. Public fallback permits interim commit/push/Draft MR, but is NOT private-alias clean-landing evidence — clean landing still requires alias_audit_ok, a named private profile, or an explicit risk-owner waiver (see skill-extraction-workflow/references/r0-leakage-audit.md)."
  r0_clean_landing_status="public-fallback"
  echo "r0_status=public-fallback"
fi
