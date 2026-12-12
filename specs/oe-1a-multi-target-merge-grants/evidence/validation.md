# 验证记录 — `oe-1a-multi-target-merge-grants`

基线：`main` `82855f45`（初版基于 `dc4279a8`，推送前无冲突变基至 `82855f45`）。对应说明：[plan.md](../plan.md)。

## 1. 先红后绿与变异校验

- **基线成对复现（`dc4279a8`）**：`'完成并合并 PR #123'` 正常武装并放行；仅将编号扩为两个的 `'完成并合并 PR #123 #124'` 不生成哨兵、合并被拒。
- **RED（仅加测试，未改实现）**：
  - 首轮多编号：`bash hooks/test_merge_authorization_prompt.sh` `FAIL pass=137 fail=14`（`rc=1`）；`bash hooks/test_guard_merge_authorization.sh` `FAIL pass=538 fail=28`（`rc=1`）。
  - 短指令与取消 `PR`/`MR` 死绑增量：`bash hooks/test_merge_authorization_prompt.sh` `FAIL pass=206 fail=23`（`rc=1`）；`bash hooks/test_guard_merge_authorization.sh` `FAIL pass=581 fail=5`（`rc=1`）。
- **GREEN（合入实现后）**：
  - `bash hooks/test_merge_authorization_prompt.sh`：`test_merge_authorization_prompt_ok pass=229`（`rc=0`）。
  - `bash hooks/test_guard_merge_authorization.sh`：`test_guard_merge_authorization_ok pass=586`（`rc=0`）。
- **临时副本变异校验（不触碰工作树）**：在仓外临时副本依次注入 15 项破坏性变异（不移除已消费编号、写回刷新 `mtime`、跳过消费后 `epoch_is_current`、锁前退回 `[ -f "$sentinel" ]`、去掉 `acquire_lock`、跳过编号成员与 `--repo` 校验、放宽 10 编号上限、重复编号提前 `exit 0`、移除 schema 长度下限/上限、`\A...\z` 退回 `^...$`、半角逗号允许无空格裸数字、短指令下限改为 1 号劫持旧 `armed <id>`、纯空格允许 `#12 3` 前缀混写），对应套件全部以 `rc=1` 变红拦截。

## 2. 本地门禁与全量通道

- `python3 hooks/test_hook_field_reads.py`：`576 cases, 0 failures`（`rc=0`）。
- `REQUIRE_BASELINE=1 python3 hooks/test_hook_remaining_field_reads.py`：`532 remaining-hook differential cases match baseline`，`merge-prompt-target-goal` 保持 `2` 个 `jq` 进程（`rc=0`）。
- `python3 hooks/test_agy_bridge.py`：`Ran 74 tests OK`（`rc=0`）。
- `make test-repo-gates`（`CCL_SKILL_BASE_REF=origin/main`）：`repo_gates_ok: 41 suites`（`rc=0`）。
- `make test-regressions-fast`：`regression_fast_lane_ok: 48 suites`（`rc=0`）。
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`：`regression_heavy_lane_ok: 9 suites`（`rc=0`）。
- `make test-code-review-1` / `make test-code-review-2`：`code_review_shard_1_ok`、`code_review_shard_2_ok: 10 suites`（`rc=0`）。
- `make test-code-review-abort-leak-1` / `make test-code-review-abort-leak-2`（`unshare` `(external)` PID 命名空间）：三条腿全部 `review_gate_abort_leak_ok`（`rc=0`）。
- `npm --prefix packages/ccl-skills-npm test`（`483 pass, 0 fail`）与 `npm --prefix packages/ccl-skills-npm run test:pack`（`26 pass, 0 fail`）。
- `python3 scripts/check-skill-count.py .`（`skill_count_ok: READMEs agree with skills/ (33)`，`rc=0`）、`python3 scripts/check-public-sanitization.py .`（`public_sanitization_ok`，`rc=0`）、`python3 scripts/check-spec-references.py .`（`spec_reference_check_ok`，`rc=0`）、`python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main`（`shared_git_surface_gate_ok`，`rc=0`）、`python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py`（`review_evidence_present_ok`，`rc=0`）及私有 R0 审计（`alias_audit_ok`、`r0_status=private-ok`、`ccl_skill_check_clean_ok`，`rc=0`）。

## 3. 安全初筛与跨家族外部评审回执

- **安全评审门（`security-review`）**：`pending-dedicated-review`（已完成只读威胁初筛与 `TC-SEC-01..03`、`TC-1A-EDGE-01..02` 验证；本仓无独立专职安全评审方签字，按 `skills/feature-risk-router/references/security-review-gate.md` 保持 `pending-dedicated-review`，由维护者在合并时裁决）。
- **跨家族评审回执**（`extraction_review_gate.sh`，评审器 `claude`，实现家族 `gemini`；提交号含变基前后对照 `dc4279a8` → `82855f45`）：
  - [reviews/review-1.json](reviews/review-1.json)：候选 `62d0f7dc`（变基后 `6a9a8a8c`），`review` 模式，3 条 P3（部分写回失败提示文案、schema 长度与 `\A...\z` 边界测试）——全部修复。
  - [reviews/challenge-1.json](reviews/challenge-1.json)：候选 `cc24f503`（变基后 `321f1201`），`challenge` 模式，1 条 P2（`#1,234` 千分位逗号拆号）——已限制半角 `,` 后须有空白或 `[!#]` 前缀。
  - [reviews/delta-1.json](reviews/delta-1.json)：候选 `08cf8cf2`（变基后 `cf21ed5c`），`review` 增量模式，2 条 P3（恢复全角 `，` 无空格列表 `123，124`、补 `LC_ALL=C` 负向循环）——全部修复。
  - [reviews/delta-2.json](reviews/delta-2.json)：候选 `521cee1b`（变基后 `623d4bff`），`review` 增量模式，1 条 P3（与 `delta-1` 第 1 条对称的中文输入法 `#1，234` vs `123，124` 取舍）——保留自然中文全角逗号列表写法，半角 `,` 拒绝千分位拆号。
  - [reviews/delta-3.json](reviews/delta-3.json)：候选 `4d0ad82a`（对比 `ce51298e`，精简对外开源方案与验证文档），`review` 增量模式，2 条 P3（补回各门禁输出标志与 `TC-1A-EDGE-02` `touch`/`find` 双握手说明）——已补入本文件与 `plan.md`。
  - [reviews/review-2.json](reviews/review-2.json)：候选 `ee2002ee`（对比 `a4ba62e5`，新增短多编号指令与取消 `PR`/`MR` 死绑），`review` 模式，`passed`（0 条发现）。
  - [reviews/challenge-2.json](reviews/challenge-2.json)：候选 `ee2002ee`（对比 `a4ba62e5`），`challenge` 模式，2 条（0 P0/P1、1 P2、1 P3：法式空格千分位 `merge 1 234` 与全角逗号千分位 `合并 12，345` 可能被拆为多个编号）——已按用户明确交互取舍保留无前缀短写法 `合并 101 102` 与自然中文全角逗号列表写法（仅对半角 `,` 拒绝 `#1,234` 千分位拆号，且混合前缀 `#12 3` 仍拒绝），后续仅提交 `review-2.json`、`challenge-2.json` 与本非可执行验证记录。
