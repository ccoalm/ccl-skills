# Install and update ccl-skills (a thin wrapper; the logic is in scripts/install*.sh)
.PHONY: help test test-affected test-affected-plan test-repo-gates test-regressions-fast test-code-review test-code-review-1 test-code-review-2 test-code-review-abort-leak test-code-review-abort-leak-1 test-code-review-abort-leak-2 test-check-ccl-regressions test-verify-sandbox test-code-quality-tasks install install-dsh prepare-stable-marketplaces update-local install-npm uninstall-npm install-antigravity update-antigravity install-opencode install-opencode-no-agent install-opencode-commands install-gates install-codex-cron update update-npm update-opencode update-opencode-no-agent prune-cache eval-routing eval-routing-bank eval-body-compliance eval-golden-trace eval-health eval-paired npm-build npm-test npm-pack-verify npm-host-smoke npm-publish-dry
.DEFAULT_GOAL := help
CCL_SKILL_DEFAULT_BASE_REF ?= refs/remotes/origin/main
# Ruby takes its encoding from the locale; under a POSIX/unset locale it reads the
# UTF-8 skill text as US-ASCII and crashes. Targets that call ruby directly pin
# UTF-8 here (the gate scripts pin themselves).
# Keep export separate: combining it with target-specific override does not
# parse on GNU Make 3.81 (the system make on macOS).
export RUBYOPT
eval-routing eval-routing-bank eval-body-compliance eval-golden-trace eval-health: override RUBYOPT := $(if $(filter -Ku,$(RUBYOPT)),$(RUBYOPT),-Ku $(RUBYOPT))

help: ## Show the available targets
	@grep -E '^[a-z0-9-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-20s %s\n", $$1, $$2}'

# `test` only lists prerequisites and has no recipe of its own: a suite added to the full local test must go
# into one of the sub-targets, and CI runs every leaf sub-target (repository-gates, code-review-regressions-1/-2
# and code-review-abort-leak-1/-2 directly; the fast lane in the regression-fast job). That rules out a false
# green where a suite is in `make test` but in no CI job (specs/035-ci-critical-path-split/plan.md,
# specs/036-ci-parallel-shards/plan.md).
test: test-repo-gates test-regressions-fast test-code-review ## Run this repository's deterministic gates, script tests and Python regressions

ifneq ($(filter test-affected test-affected-plan,$(MAKECMDGOALS)),)
_AFFECTED_CLI_VARS := $(foreach v,$(.VARIABLES),$(if $(filter command line,$(origin $(v))),$(v)))
ifneq ($(_AFFECTED_CLI_VARS),)
unexport $(_AFFECTED_CLI_VARS)
endif
ifneq ($(filter-out FULL,$(_AFFECTED_CLI_VARS)),)
$(error Pass environment prefixes before make or invoke python3 scripts/select-affected-tests.py directly)
endif
ifeq ($(origin FULL),command line)
ifneq ($(value FULL),1)
$(error Only FULL=1 is accepted on the make command line; pass environment prefixes before make)
endif
override FULL := 1
export FULL
endif
endif

test-affected: ## Run the checks and suites the changed paths affect, in parallel (run this before a push; CI runs the full set; FULL=1 adds the slow suites)
	python3 scripts/select-affected-tests.py --repo . --run

test-affected-plan: ## Preview the test commands selected for the changed paths (read-only dry run)
	python3 scripts/select-affected-tests.py --repo . --dry-run

test-repo-gates: ## Repository gates and script/Python regressions (CI job repository-gates; without the code-review family and the fast regression lane)
	bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .
	CCL_SKILL_EVIDENCE_CARD_STRICT_SELFTEST=1 bash skills/skill-extraction-workflow/scripts/check-evidence-card-leak.sh --self-test
	bash skills/skill-extraction-workflow/scripts/generic-r0-leak-scan.sh --self-test
	python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --default-base-ref "$(CCL_SKILL_DEFAULT_BASE_REF)"
	bash skills/product-rd-workflow/scripts/check-agent-contract-coverage.sh --repo . --enforce
	python3 scripts/check-markdown-links.py .
	python3 scripts/check-plugin-limits.py .
	python3 scripts/check-release-version.py .
	python3 scripts/check-public-sanitization.py .
	python3 scripts/check-repo-hygiene.py .
	python3 skills/tighten-doc/scripts/doc-lint-repo.py .
	bash scripts/test_run_parallel_suites.sh
	python3 scripts/test_lane_isolation.py
	REQUIRE_BASELINE=1 bash scripts/run-parallel-suites.sh --label repo_gates \
	  skills/product-rd-workflow/scripts/test_check_agent_contract_coverage.sh \
	  scripts/test_check_markdown_links.py \
	  scripts/test_check_plugin_limits.py \
	  scripts/test_ci_workflow_contract.py \
	  scripts/test_check_release_version.py \
	  scripts/test_create_github_release.py \
	  scripts/test_check_public_sanitization.py \
	  scripts/test_check_repo_hygiene.py \
	  skills/tighten-doc/scripts/test_doc_lint_repo.py \
	  skills/defect-diagnosis/scripts/test_show_settings.py \
	  scripts/test_install_opencode_skill_migration.sh \
	  scripts/test_install_antigravity.sh \
	  scripts/test_stable_update.py \
	  scripts/test_install_status.py \
	  scripts/test_build_codex_marketplace.py \
	  scripts/test_install_gates_runtime.py \
	  scripts/test_select_affected_tests.py \
	  skills/skill-extraction-workflow/scripts/test_eval_runtime.py \
	  skills/skill-extraction-workflow/scripts/test_skill_paired_eval.py \
	  hooks/test_host_input.py \
	  hooks/test_long_session.py \
	  hooks/test_codex_session.py \
	  hooks/test_pipeline_advisory.py \
	  hooks/test_skill_loading.py \
	  hooks/test_task_entry.py \
	  hooks/test_proposed_next.py \
	  hooks/test_agy_bridge.py \
	  hooks/test_guard_delegation_owner.sh \
	  hooks/test_guard_edit_isolation.sh \
	  hooks/test_guard_merge_authorization.sh \
	  hooks/test_headless_background_stop.sh \
	  hooks/test_merge_guard_grant.py \
	  hooks/test_remind_post_merge_cleanup.sh \
	  hooks/test_remind_review_covers_head.sh \
	  hooks/test_guard_broad_local_test.sh \
	  hooks/test_remind_unverified_cli_flag.sh \
	  hooks/test_remind_untracked_background.sh \
	  hooks/test_session_start.sh \
	  hooks/test_codex_hook_trust_sync.py \
	  skills/testing-strategy/scripts/client-terminal-ansi-check.test.sh \
	  skills/testing-strategy/scripts/lang-basics-ast-check.test.sh \
	  skills/testing-strategy/scripts/lang-basics-go-check.test.sh \
	  skills/tighten-doc/scripts/test_figure_and_doc_lint.sh \
	  skills/worktree-isolation/scripts/test_worktree_status.sh \
	  skills/worktree-isolation/scripts/test_worktree_sweep.sh \
	  skills/worktree-isolation/scripts/test_worktree_self_cleanup.sh \
	  skills/worktree-isolation/scripts/test_orca_cleanup.py \
	  scripts/owner-dispatch/test.sh \
	  scripts/control-plane/test.sh
	# test_hook_field_reads.py and test_hook_remaining_field_reads.py run their
	# own ThreadPoolExecutor with a 5s wall-clock STALL_SECONDS budget and
	# RUSAGE_CHILDREN peak-RSS probes; run them outside run-parallel-suites.sh to
	# avoid 4-vCPU runner oversubscription timeouts.
	python3 hooks/test_hook_field_reads.py
	python3 hooks/test_hook_remaining_field_reads.py
	python3 -m pytest -q skills/test-artifact-management/references/test_gen_report.py
	python3 -m unittest eval.test_subagent_owner_audit eval.test_skill_effectiveness_bridge eval.test_skill_effectiveness_trial eval.test_reviewer_calibration_protocol eval.test_design_judge eval.test_owner_role_audit eval.test_code_quality_summary eval.test_code_quality_agents

test-regressions-fast: ## Fast regression lane (parallel CI job regression-fast; `make test` runs it directly)
	bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --fast

# The two shards split the time measured in CI evenly (on the scale of run 32593624728: shard 1 is about
# init_policy_matrix 251s + opencode_packet (which replaced opencode_review_retry, 86s) + small suites; shard 2 is
# about review_gate 165s + cli_review_wrappers 141s + claude_packet (which replaced claude_review_probe, 35s) +
# small suites; about 350s each). Use these figures to pick a shard for a new suite; do not pile them on one side.
# review_gate_abort_leak has a job of its own and joins no parallel shard: each of its two legs runs a whole round
# of test_review_gate.sh and waits until a hanging case is in flight. When it shares a runner with other suites,
# that round runs far past its budget: in shard 1 it used 408s without reaching the target case, and failed.
# Measured in CI: both legs together took 213s/214s, the longest branch (next was code-review-regressions-2 at
# 188s/190s). Lowering the upper bound from 45s to 25s saved only 1s, because most of the cost is the whole
# test_review_gate.sh round in each leg, not that wait. So CI runs the legs as two parallel jobs: the final
# measurement was 177s / 114s with the longest branch at 188s, so the critical path did not grow.
# `make test` still runs everything locally.
test-code-review: test-code-review-1 test-code-review-2 test-code-review-abort-leak ## code-review skill regressions (CI: two parallel shard jobs + the abort-leak jobs)

test-code-review-1: ## code-review shard 1 (CI job code-review-regressions-1)
	bash scripts/run-parallel-suites.sh --label code_review_shard_1 \
	  skills/code-review/scripts/test_concern_excerpt.sh \
	  skills/code-review/scripts/test_parse_probe_result.sh \
	  skills/code-review/scripts/test_init_policy_matrix.sh \
	  skills/code-review/scripts/test_opencode_packet.py \
	  skills/code-review/scripts/test_abort_leak_state_helpers.sh \
	  skills/code-review/scripts/test_review_diff.sh \
	  skills/code-review/scripts/test_review_diff_acp.py \
	  skills/code-review/scripts/test_review_agents.py \
	  skills/code-review/scripts/test_review_scratch_cleanup.py \
	  skills/code-review/scripts/test_reviewer_identity.py \
	  skills/code-review/scripts/test_review_reliability.py \
	  skills/code-review/scripts/test_review_receipt.py \
	  skills/code-review/scripts/test_codex_packet.py

test-code-review-2: ## code-review shard 2 (CI job code-review-regressions-2)
	bash scripts/run-parallel-suites.sh --label code_review_shard_2 \
	  skills/code-review/scripts/test_claude_packet.py \
	  skills/code-review/scripts/test_review_gate.sh \
	  skills/code-review/scripts/test_review_gate_fixture_reuse.sh \
	  skills/code-review/scripts/test_update_review_plan_intent.sh \
	  skills/code-review/scripts/test_review_client_order.sh \
	  skills/code-review/scripts/test_review_client_compat.py \
	  skills/code-review/scripts/test_kimi_packet.py \
	  skills/code-review/scripts/test_dsh_packet.py \
	  skills/code-review/scripts/test_acp_packet.py \
	  skills/code-review/scripts/test_code_review_identity.sh

# What the legs cover: the reaper is **one piece of shared code**, so proving it once in leg 1 is enough. The upper
# bound exists **once per stub** (the fake Claude CLI, and the fake Kimi CLI the fallback uses), so leg 2 runs once
# for each fixture. Measured when the fallback was still the candidate stub: removing only the fallback's upper
# bound turned leg2/fallback red while leg2/claude stayed green.
test-code-review-abort-leak: test-code-review-abort-leak-1 test-code-review-abort-leak-2 ## Probe that an interrupted review leaves no reviewer wrapper behind (all of it locally; two parallel CI jobs)

test-code-review-abort-leak-1: ## Probe leg 1 (fake Claude CLI) + leg 2 (fallback stub) (CI job code-review-abort-leak-1)
	ABORT_LEAK_PROBE_LEG=1 ABORT_LEAK_PROBE_CLIENT=claude bash skills/code-review/scripts/test_review_gate_abort_leak.sh
	ABORT_LEAK_PROBE_LEG=2 ABORT_LEAK_PROBE_CLIENT=fallback bash skills/code-review/scripts/test_review_gate_abort_leak.sh

test-code-review-abort-leak-2: ## Probe leg 2 (fake Claude CLI): the fixture's own upper bound covers an interrupt that cannot be trapped (CI job code-review-abort-leak-2)
	ABORT_LEAK_PROBE_LEG=2 ABORT_LEAK_PROBE_CLIENT=claude bash skills/code-review/scripts/test_review_gate_abort_leak.sh

test-check-ccl-regressions: ## Run the full check-ccl-skills shell wrapper regressions (same entry point as the CI job changes-gated)
	bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --full

test-verify-sandbox: ## verify-sandbox behavior suite (needs local docker, so it is not in the default test; required after a change to scripts/verify-sandbox)
	bash scripts/verify-sandbox/test.sh

install: ## Install for every detected host: Claude Code, Codex, OpenCode and Antigravity
	bash scripts/install.sh

install-antigravity: ## Install or refresh the native Antigravity plugin from this checkout (replaces only a ccl-skills plugin this script installed)
	bash scripts/install-antigravity.sh

update-antigravity: ## Refresh Antigravity from the Git update channel, without switching or pulling your branch
	python3 -I scripts/stable-update.py $@

install-dsh: ## Install the dsh skills from this checkout (optional)
	bash scripts/install-dsh.sh install

prepare-stable-marketplaces: ## For maintainers: check the remote stable branch and the release tag, then switch both plugin sources locally
	python3 -I scripts/stable-update.py prepare

install-opencode: ## Install or refresh the native global OpenCode skills, compatibility skills, plugin and commands
	bash scripts/install-opencode.sh

install-opencode-no-agent: ## Same as install-opencode, but skips the ~/.agents/skills compatibility sync (skills go only to ~/.config/opencode/skills)
	bash scripts/install-opencode.sh --no-agent

install-opencode-commands: ## Install the OpenCode commands into a target project (TARGET=/path/to/project)
	bash scripts/install-opencode-commands.sh "$${TARGET:-.}"

install-gates: ## Install the gates into a product repository (warn-only by default; whether a gate blocks is decided per gate, by how deterministic it is and how ready the repository is; see docs/installation.md)
	@[ -n "$(TARGET)" ] || { echo "Usage: make install-gates TARGET=/path/to/repo"; exit 2; }
	bash scripts/install-gates.sh "$(TARGET)"

eval-routing: ## F4 Tier-1 static routing analyzer (trigger collisions, dangling redirects; exits non-zero on an objective failure)
	ruby skills/skill-extraction-workflow/scripts/eval-routing.rb .

eval-routing-bank: ## F4 Tier-2 low-cost grader for the routing task bank (advisory dashboard; needs the local claude CLI)
	ruby skills/skill-extraction-workflow/scripts/eval-routing-bank.rb .

eval-body-compliance: ## Check whether agents really follow the hard rules in skill bodies (advisory; needs the local claude CLI)
	ruby eval/body-compliance-eval.rb . --json /tmp/body-compliance.json

eval-golden-trace: ## F4 Tier-3 hub golden trace replayed with a real agent (advisory, judged by a person; needs the local claude CLI)
	ruby skills/skill-extraction-workflow/scripts/eval-golden-trace.rb .

eval-health: ## F4 dashboard of descriptive signals (advisory 0-10 display values and changes on the same scale; feed in T2/T3 reports as needed)
	ruby skills/skill-extraction-workflow/scripts/eval-health.rb .

test-code-quality-tasks: ## Check the code-quality task graders against good and bad examples (no model calls; needs Go and Node 22.18+, which runs TypeScript directly)
	python3 skills/skill-extraction-workflow/scripts/skill-paired-eval.py --check-oracles --tasks-dir=eval/code-quality-tasks --jobs 6

eval-paired: ## Paired behavior evaluation before and after a skill change (advisory; needs the local claude CLI; BASE=<ref> CANDIDATE=<ref> OUT=<private directory outside the repository>)
	@test -n "$(OUT)" -a -n "$(BASE)" -a -n "$(CANDIDATE)" || { echo "usage: make eval-paired BASE=<ref> CANDIDATE=<ref> OUT=<dir outside this checkout> [PAIRED_ARGS=...]" >&2; exit 2; }
	python3 skills/skill-extraction-workflow/scripts/skill-paired-eval.py --out "$(OUT)" --base "$(BASE)" --candidate "$(CANDIDATE)" $(PAIRED_ARGS)

install-codex-cron: ## Same as install, plus a daily cron job that stands in for Codex auto-update (changes your crontab)
	bash scripts/install.sh --codex-cron

# Only a command-line override selects a branch. Keep it out of recipe text.
unexport BRANCH
unexport CCL_UPDATE_BRANCH
ifeq ($(origin BRANCH),command line)
override BRANCH := $(value BRANCH)
override CCL_UPDATE_BRANCH := $(value BRANCH)
export CCL_UPDATE_BRANCH
endif

update: ## Refresh the Git-based installs, and dsh if enabled; BRANCH=main tests an official branch
	python3 -I scripts/stable-update.py $@

update-local: ## Development mode: refresh local assets from this checkout; plugins still refresh through their own marketplace
	python3 -I scripts/stable-update.py $@

update-opencode: ## Refresh OpenCode from the Git update channel and also sync ~/.agents/skills
	python3 -I scripts/stable-update.py $@

update-opencode-no-agent: ## Same as update-opencode, but skips the ~/.agents/skills compatibility sync
	python3 -I scripts/stable-update.py $@

prune-cache: ## Delete cached old ccl-skills plugin versions for Claude (keeps the installed version)
	# `claude plugin prune` removes only automatically installed dependencies, not old version directories; each Claude update leaves one behind.
	# The Codex cache is replaced in place (always `local`), so nothing piles up there. To be safe, delete nothing when the current version is unknown.
	@base="$$HOME/.claude/plugins/cache/ccl-skills/ccl-skills"; \
	[ -d "$$base" ] || { echo "No cache directory, skipped"; exit 0; }; \
	active=$$(jq -r '.plugins["ccl-skills@ccl-skills"][0].version // empty' "$$HOME/.claude/plugins/installed_plugins.json" 2>/dev/null); \
	[ -n "$$active" ] || { echo "⚠ Cannot tell which version is current (jq or the install record is missing), so nothing was deleted. Clean up $$base by hand"; exit 0; }; \
	[ -d "$$base/$$active" ] || { echo "⚠ The cache directory of the current version $$active does not exist, so the install record may be wrong and nothing was deleted"; exit 0; }; \
	removed=0; for d in "$$base"/*/; do v=$$(basename "$$d"); [ "$$v" = "$$active" ] && continue; echo "Deleting cached old version $$v"; rm -rf "$$d"; removed=1; done; \
	[ "$$removed" = 0 ] && echo "No cached old version to delete (current: $${active})" || echo "Done; kept the current version $$active"

# --- Single npm package (Claude Code + Codex + OpenCode + Antigravity) ---
NPM_PKG_DIR := packages/ccl-skills-npm

install-npm: ## Install every detected host from @ccoalm/ccl-skills
	@out=$$(npm view @ccoalm/ccl-skills version 2>&1) || { case "$$out" in *E404*) echo "@ccoalm/ccl-skills has not had its first release yet; use make install for now" >&2 ;; *) echo "The npm registry query failed; check the network, the registry and your login" >&2 ;; esac; exit 4; }
	npm install --global @ccoalm/ccl-skills
	ccl-skills install

update-npm: ## Upgrade the npm package and refresh every detected host
	@out=$$(npm view @ccoalm/ccl-skills version 2>&1) || { case "$$out" in *E404*) echo "@ccoalm/ccl-skills has not had its first release yet; use make update for now" >&2 ;; *) echo "The npm registry query failed; check the network, the registry and your login" >&2 ;; esac; exit 4; }
	ccl-skills update --yes

uninstall-npm: ## Remove the registrations npm manages; shared OpenCode files are kept and reported
	ccl-skills uninstall --yes
	npm uninstall --global @ccoalm/ccl-skills

npm-build: ## npm ci, then build the npm package
	cd $(NPM_PKG_DIR) && npm ci && npm run build

npm-test: ## Run the host adapter, transaction and security regressions
	cd $(NPM_PKG_DIR) && npm ci && npm test

npm-pack-verify: ## Build the package and verify the exact contents of its tarball
	cd $(NPM_PKG_DIR) && npm run test:pack

npm-host-smoke: ## Run the lifecycle smoke test with a temporary HOME and the real host CLIs
	cd $(NPM_PKG_DIR) && npm run smoke:host

npm-publish-dry: ## Build and verify the npm package and the plugin ZIP without publishing (publishing goes only through the protected tag workflow)
	cd $(NPM_PKG_DIR) && npm ci && npm test && npm run test:pack && node scripts/build-plugin-assets.mjs && npm pack --dry-run
