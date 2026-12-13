# ccl-skills 安装与更新（薄封装，逻辑在 scripts/install*.sh）
.PHONY: help test test-affected test-affected-plan test-repo-gates test-regressions-fast test-code-review test-code-review-1 test-code-review-2 test-code-review-abort-leak test-code-review-abort-leak-1 test-code-review-abort-leak-2 test-check-ccl-regressions test-verify-sandbox install install-npm uninstall-npm install-antigravity update-antigravity install-opencode install-opencode-no-agent install-opencode-commands install-gates install-codex-cron update update-npm update-opencode update-opencode-no-agent prune-cache eval-routing eval-routing-bank eval-body-compliance eval-golden-trace eval-health eval-paired npm-build npm-test npm-pack-verify npm-host-smoke npm-publish-dry
.DEFAULT_GOAL := help
CCL_SKILL_DEFAULT_BASE_REF ?= origin/dev
# Ruby takes its encoding from the locale; under a POSIX/unset locale it reads the
# UTF-8 skill text as US-ASCII and crashes. Targets that call ruby directly pin
# UTF-8 here (the gate scripts pin themselves).
# Keep export separate: combining it with target-specific override does not
# parse on GNU Make 3.81 (the system make on macOS).
export RUBYOPT
eval-routing eval-routing-bank eval-body-compliance eval-golden-trace eval-health: override RUBYOPT := $(if $(filter -Ku,$(RUBYOPT)),$(RUBYOPT),-Ku $(RUBYOPT))

help: ## 显示可用目标
	@grep -E '^[a-z0-9-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-20s %s\n", $$1, $$2}'

# `test` 是纯 prerequisites 聚合、无自有 recipe：往本地全量测试加套件必须落进某个
# 子目标，而每个叶子子目标都被 CI 消费（repository-gates / code-review-regressions-1/-2
# / code-review-abort-leak-1/-2 直跑，fast lane 由 regression-fast job 直跑），杜绝"进了 make test 却不进
# 任何 CI job"的 false-green（specs/035-ci-critical-path-split/plan.md、
# specs/036-ci-parallel-shards/plan.md）。
test: test-repo-gates test-regressions-fast test-code-review ## 运行本仓确定性 gate、脚本测试和 Python 回归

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

test-affected: ## 按改动路径快速运行相关检查与并行套件（内环辅助工具，推送前仍须跑 make test；FULL=1 含慢速套件）
	python3 scripts/select-affected-tests.py --repo . --run

test-affected-plan: ## 预览按改动路径选中的辅助测试命令（只读干跑）
	python3 scripts/select-affected-tests.py --repo . --dry-run

test-repo-gates: ## 仓库确定性 gate 与脚本/Python 回归（CI repository-gates job；不含 code-review 族与 fast 回归 lane）
	bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .
	CCL_SKILL_EVIDENCE_CARD_STRICT_SELFTEST=1 bash skills/skill-extraction-workflow/scripts/check-evidence-card-leak.sh --self-test
	bash skills/skill-extraction-workflow/scripts/generic-r0-leak-scan.sh --self-test
	python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --default-base-ref "$(CCL_SKILL_DEFAULT_BASE_REF)"
	bash skills/product-rd-workflow/scripts/check-agent-contract-coverage.sh --repo . --enforce
	python3 scripts/check-markdown-links.py .
	python3 scripts/check-spec-references.py .
	python3 scripts/check-release-version.py .
	python3 scripts/check-public-sanitization.py .
	python3 scripts/check-repo-hygiene.py .
	python3 skills/tighten-doc/scripts/doc-lint-repo.py .
	bash scripts/test_run_parallel_suites.sh
	python3 scripts/test_lane_isolation.py
	REQUIRE_BASELINE=1 bash scripts/run-parallel-suites.sh --label repo_gates \
	  skills/product-rd-workflow/scripts/test_check_agent_contract_coverage.sh \
	  scripts/test_check_markdown_links.py \
	  scripts/test_check_spec_references.py \
	  scripts/test_check_release_version.py \
	  scripts/test_create_github_release.py \
	  scripts/test_check_public_sanitization.py \
	  scripts/test_check_repo_hygiene.py \
	  skills/tighten-doc/scripts/test_doc_lint_repo.py \
	  scripts/test_install_opencode_skill_migration.sh \
	  scripts/test_install_antigravity.sh \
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
	  hooks/test_merge_authorization_prompt.sh \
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
	  scripts/owner-dispatch/test.sh \
	  scripts/control-plane/test.sh
	# test_hook_field_reads.py and test_hook_remaining_field_reads.py run their
	# own ThreadPoolExecutor with a 5s wall-clock STALL_SECONDS budget and
	# RUSAGE_CHILDREN peak-RSS probes; run them outside run-parallel-suites.sh to
	# avoid 4-vCPU runner oversubscription timeouts.
	python3 hooks/test_hook_field_reads.py
	python3 hooks/test_hook_remaining_field_reads.py
	python3 -m pytest -q skills/test-artifact-management/references/test_gen_report.py
	python3 -m unittest eval.test_subagent_owner_audit eval.test_skill_effectiveness_bridge eval.test_skill_effectiveness_trial eval.test_reviewer_calibration_protocol eval.test_design_judge eval.test_owner_role_audit

test-regressions-fast: ## fast 回归 lane（CI regression-fast 并行 job；本地 make test 直跑）
	bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --fast

# 两个分片按 CI 实测耗时均分（run 32593624728 量级：分片 1 ≈ init_policy_matrix
# 251s + opencode_packet（替代 opencode_review_retry 86s）+ 小件；分片 2 ≈ review_gate 165s +
# cli_review_wrappers 141s + claude_packet（替代 claude_review_probe 35s）+ 小件；各 ≈ 350s）。
# 新增套件时按该基准挑分片，别都堆一边。
# review_gate_abort_leak 独占一个 job，不进任何并行分片：它两条腿各要跑一整轮
# test_review_gate.sh 并等到某个 hang 用例在飞，与别的套件抢同一台 runner 时
# 那一轮会拖到远超预算——实测放进分片 1 后烧掉 408s 仍未到达目标用例而红。
# CI 实测：两条腿合跑 213s/214s，是最长分支（次长 code-review-regressions-2 188s/190s）。
# 上界 45s→25s 只动了 1s——成本大头是每条腿各一整轮 test_review_gate.sh，不是那段等待。
# 故 CI 把两条腿拆成两个并行 job：终态实测 177s / 114s，最长分支 188s，关键路径零增长。
# 本地 make test 仍全跑。
test-code-review: test-code-review-1 test-code-review-2 test-code-review-abort-leak ## code-review 技能回归族（CI 两个并行分片 job + abort-leak job）

test-code-review-1: ## code-review 分片 1（CI code-review-regressions-1 job）
	bash scripts/run-parallel-suites.sh --label code_review_shard_1 \
	  skills/code-review/scripts/test_concern_excerpt.sh \
	  skills/code-review/scripts/test_parse_probe_result.sh \
	  skills/code-review/scripts/test_init_policy_matrix.sh \
	  skills/code-review/scripts/test_opencode_packet.py \
	  skills/code-review/scripts/test_abort_leak_state_helpers.sh \
	  skills/code-review/scripts/test_review_diff.sh \
	  skills/code-review/scripts/test_review_diff_acp.py \
	  skills/code-review/scripts/test_review_scratch_cleanup.py \
	  skills/code-review/scripts/test_reviewer_identity.py \
	  skills/code-review/scripts/test_review_reliability.py \
	  skills/code-review/scripts/test_review_receipt.py \
	  skills/code-review/scripts/test_codex_packet.py

test-code-review-2: ## code-review 分片 2（CI code-review-regressions-2 job）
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

# 覆盖结构：回收器是**一份共享代码**，leg 1 证一次即够；上界是**每个 stub 各一份**
# （假 Claude CLI，与 fallback 用的假 Kimi CLI），故 leg 2 要对两个 fixture 各跑一次
# ——实测（当时 fallback 还是 candidate stub）：只把 fallback 的上界改回无界，leg2/fallback 红而 leg2/claude 仍绿。
test-code-review-abort-leak: test-code-review-abort-leak-1 test-code-review-abort-leak-2 ## 中断后不留 reviewer wrapper 的探针（本地全跑；CI 两个并行 job）

test-code-review-abort-leak-1: ## 探针 leg 1（假 Claude CLI）+ leg 2（fallback stub）（CI code-review-abort-leak-1 job）
	ABORT_LEAK_PROBE_LEG=1 ABORT_LEAK_PROBE_CLIENT=claude bash skills/code-review/scripts/test_review_gate_abort_leak.sh
	ABORT_LEAK_PROBE_LEG=2 ABORT_LEAK_PROBE_CLIENT=fallback bash skills/code-review/scripts/test_review_gate_abort_leak.sh

test-code-review-abort-leak-2: ## 探针 leg 2（假 Claude CLI）：不可 trap 的中断由 fixture 自身上界兜住（CI code-review-abort-leak-2 job）
	ABORT_LEAK_PROBE_LEG=2 ABORT_LEAK_PROBE_CLIENT=claude bash skills/code-review/scripts/test_review_gate_abort_leak.sh

test-check-ccl-regressions: ## 运行 check-ccl-skills shell wrapper 全量回归（CI changes-gated 同入口）
	bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --full

test-verify-sandbox: ## verify-sandbox 行为套件（需本机 docker，故不进默认 test；改 scripts/verify-sandbox 必跑）
	bash scripts/verify-sandbox/test.sh

install: ## 安装检测到的 Claude Code、Codex、OpenCode 和 Antigravity 集成
	bash scripts/install.sh

install-antigravity: ## 从当前 checkout 安装/刷新 Antigravity 原生插件（只替换本脚本装过的 ccl-skills 插件）
	bash scripts/install-antigravity.sh

update-antigravity: ## 先 ff-only 拉取当前分支，再刷新 Antigravity 原生插件
	git pull --ff-only
	bash scripts/install-antigravity.sh

install-opencode: ## 安装/刷新 OpenCode 原生全局 skills、兼容 skills、plugin 和 commands
	bash scripts/install-opencode.sh

install-opencode-no-agent: ## 同 install-opencode，但跳过 ~/.agents/skills 兼容同步（技能只进 ~/.config/opencode/skills）
	bash scripts/install-opencode.sh --no-agent

install-opencode-commands: ## 给目标项目安装 OpenCode command（用 TARGET=/path/to/project）
	bash scripts/install-opencode-commands.sh "$${TARGET:-.}"

install-gates: ## 给产品仓安装 gate backstop（默认 warn-only；各 gate 按确定性与仓库就绪度单独决定是否阻断，见 README）
	@[ -n "$(TARGET)" ] || { echo "用法: make install-gates TARGET=/path/to/repo"; exit 2; }
	bash scripts/install-gates.sh "$(TARGET)"

eval-routing: ## F4 Tier-1 静态路由分析器（触发词碰撞 / 悬空重定向；客观失败非 0 退出）
	ruby skills/skill-extraction-workflow/scripts/eval-routing.rb .

eval-routing-bank: ## F4 Tier-2 路由 task-bank 廉价 grader（advisory dashboard；需本机 claude CLI）
	ruby skills/skill-extraction-workflow/scripts/eval-routing-bank.rb .

eval-body-compliance: ## 技能正文硬规则是否真被执行（advisory；需本机 claude CLI）
	ruby eval/body-compliance-eval.rb . --json /tmp/body-compliance.json

eval-golden-trace: ## F4 Tier-3 hub golden trace 真 agent 回放（advisory，人工判定；需本机 claude CLI）
	ruby skills/skill-extraction-workflow/scripts/eval-golden-trace.rb .

eval-health: ## F4 描述性信号仪表盘（advisory 0-10 显示值 + 同尺子变化；T2/T3 报告按需喂入）
	ruby skills/skill-extraction-workflow/scripts/eval-health.rb .

eval-paired: ## 技能改动前后的配对行为评测（advisory；需本机 claude CLI；BASE=<ref> CANDIDATE=<ref> OUT=<仓外私有目录>）
	@test -n "$(OUT)" -a -n "$(BASE)" -a -n "$(CANDIDATE)" || { echo "usage: make eval-paired BASE=<ref> CANDIDATE=<ref> OUT=<dir outside this checkout> [PAIRED_ARGS=...]" >&2; exit 2; }
	python3 skills/skill-extraction-workflow/scripts/skill-paired-eval.py --out "$(OUT)" --base "$(BASE)" --candidate "$(CANDIDATE)" $(PAIRED_ARGS)

install-codex-cron: ## 同 install，并给 Codex 装每日 cron 伪自动更新（改 crontab）
	bash scripts/install.sh --codex-cron

update: ## 刷新 Claude Code、Codex、OpenCode 和 Antigravity 集成
	# Claude：必须用 `plugin update`。`plugin install` 对已装插件只会 no-op（"already installed"），不会更新。
	-claude plugin marketplace update ccl-skills && claude plugin update ccl-skills@ccl-skills
	# Codex：upgrade 刷新 marketplace git 快照，plugin add 再把快照装进运行缓存（安装是快照的拷贝，
	# 单 upgrade 只刷快照、不动安装）。同 install.sh。
	@if command -v codex >/dev/null 2>&1; then \
	  if ! { codex plugin marketplace upgrade ccl-skills && codex plugin add ccl-skills@ccl-skills; }; then \
	    echo "  ⚠ Codex 更新失败：检查 GitHub 访问和本地 marketplace 配置后重试"; \
	  fi; \
	else echo "  ⓘ 未检测到 codex CLI，跳过 Codex 更新"; fi
	# OpenCode：原生 skills/plugin/commands 从当前 checkout 安装（install-opencode.sh 不联网拉远端；
	# 此处也不动本地 git）。要装最新 main 先自行 `git pull`，或用 `make update-opencode-no-agent`（它会先 ff-only 拉）。
	# --no-agent：技能只进 ~/.config/opencode/skills。整块非致命，
	# 失败不影响上面已完成的 Claude/Codex 更新。
	@if command -v opencode >/dev/null 2>&1; then \
	  echo "  ⟳ 刷新 OpenCode 原生 skills（--no-agent，从当前 checkout）"; \
	  if ! bash scripts/install-opencode.sh --no-agent; then \
	    echo "  ⚠ OpenCode 更新失败，运行 make update-opencode-no-agent 重试"; \
	  fi; \
	else echo "  ⓘ 未检测到 opencode CLI，跳过 OpenCode 更新"; fi
	# Antigravity：同样从当前 checkout 安装，不联网拉远端；只替换带本安装器归属标记的插件。整块非致命。
	@if command -v agy >/dev/null 2>&1; then \
	  echo "  ⟳ 刷新 Antigravity 原生插件（从当前 checkout）"; \
	  if ! bash scripts/install-antigravity.sh; then \
	    echo "  ⚠ Antigravity 更新失败，查看上方提示后运行 make install-antigravity 重试"; \
	  fi; \
	else echo "  ⓘ 未检测到 agy CLI，跳过 Antigravity 更新"; fi

update-opencode: ## 手动刷新 OpenCode skills、plugin、commands 和 install manifest
	git pull --ff-only
	bash scripts/install-opencode.sh

update-opencode-no-agent: ## 同 update-opencode，但跳过 ~/.agents/skills 兼容同步
	git pull --ff-only
	bash scripts/install-opencode.sh --no-agent

prune-cache: ## 删除 Claude 端 ccl-skills 旧版本插件缓存（保留当前安装版本）
	# `claude plugin prune` 只清自动装的依赖，不清旧版本目录；Claude 每次更新会留一个旧版本目录。
	# Codex 端缓存原地替换（恒为 local），不累积，无需处理。安全起见：拿不到当前版本就不删。
	@base="$$HOME/.claude/plugins/cache/ccl-skills/ccl-skills"; \
	[ -d "$$base" ] || { echo "无缓存目录，跳过"; exit 0; }; \
	active=$$(jq -r '.plugins["ccl-skills@ccl-skills"][0].version // empty' "$$HOME/.claude/plugins/installed_plugins.json" 2>/dev/null); \
	[ -n "$$active" ] || { echo "⚠ 无法确定当前版本（缺 jq 或无安装记录），为安全不删，请手动清理 $$base"; exit 0; }; \
	[ -d "$$base/$$active" ] || { echo "⚠ 当前版本 $$active 的缓存目录不存在，安装记录可能不一致，为安全不删"; exit 0; }; \
	removed=0; for d in "$$base"/*/; do v=$$(basename "$$d"); [ "$$v" = "$$active" ] && continue; echo "删除旧版本缓存 $$v"; rm -rf "$$d"; removed=1; done; \
	[ "$$removed" = 0 ] && echo "无旧版本缓存可清（当前 $${active}）" || echo "完成，保留当前版本 $$active"

# --- 统一 npm 分发（Claude Code + Codex + OpenCode + Antigravity）---
NPM_PKG_DIR := packages/ccl-skills-npm

install-npm: ## 从 @ccoalm/ccl-skills 安装所有检测到的宿主
	@out=$$(npm view @ccoalm/ccl-skills version 2>&1) || { case "$$out" in *E404*) echo "@ccoalm/ccl-skills 尚未完成首次发布；当前请使用 make install" >&2 ;; *) echo "npm registry 查询失败；请检查网络、registry 和登录状态" >&2 ;; esac; exit 4; }
	npm install --global @ccoalm/ccl-skills
	ccl-skills install

update-npm: ## 升级 npm 包并刷新所有检测到的宿主
	@out=$$(npm view @ccoalm/ccl-skills version 2>&1) || { case "$$out" in *E404*) echo "@ccoalm/ccl-skills 尚未完成首次发布；当前请使用 make update" >&2 ;; *) echo "npm registry 查询失败；请检查网络、registry 和登录状态" >&2 ;; esac; exit 4; }
	ccl-skills update --yes

uninstall-npm: ## 卸载 npm 管理的注册；OpenCode 共享文件保留并报告
	ccl-skills uninstall --yes
	npm uninstall --global @ccoalm/ccl-skills

npm-build: ## npm ci + 构建统一 npm 包
	cd $(NPM_PKG_DIR) && npm ci && npm run build

npm-test: ## 运行四端 adapter、事务和安全回归
	cd $(NPM_PKG_DIR) && npm ci && npm test

npm-pack-verify: ## 构建并验证统一包的精确 tarball closure
	cd $(NPM_PKG_DIR) && npm run test:pack

npm-host-smoke: ## 用临时 HOME 和真实宿主 CLI 跑 lifecycle smoke
	cd $(NPM_PKG_DIR) && npm run smoke:host

npm-publish-dry: ## 构建 + 预览 pack + 验证，不发布（发布只走受保护的 tag workflow）
	cd $(NPM_PKG_DIR) && npm ci && npm test && npm run test:pack && npm pack --dry-run
