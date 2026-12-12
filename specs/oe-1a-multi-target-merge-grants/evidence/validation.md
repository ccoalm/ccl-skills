# Batch 1a (`OE-1.3`): 验证与评审记录

基线：`origin/main` `dc4279a8`。对应方案：[plan.md](../plan.md)。

## 1. 基线成对复现（`dc4279a8`，修改代码前）

- 单编号对照臂（`'完成并合并 PR #123'`）：`hooks/merge-authorization-prompt.sh` 生成 `{"kind":"target-goal","state":"active","id":"123","repo":"forge.example.invalid/team/project","family":"gh"}`，`hooks/guard-merge-authorization.sh` 返回 `permissionDecision: "allow"`。
- 双编号实验臂（仅将编号扩为两个：`'完成并合并 PR #123 #124'`）：`hooks/merge-authorization-prompt.sh` 不生成哨兵，`hooks/guard-merge-authorization.sh` 返回 `permissionDecision: "deny"`。
- 基线既有套件通过数：`bash hooks/test_merge_authorization_prompt.sh` → `test_merge_authorization_prompt_ok pass=119`（`rc=0`）；`bash hooks/test_guard_merge_authorization.sh` → `test_guard_merge_authorization_ok pass=516`（`rc=0`）。

## 2. 先红后绿（RED → GREEN）实测记录

1. **RED（仅合入新增测试，未改运行时脚本）**：
   - `bash hooks/test_merge_authorization_prompt.sh`：`test_merge_authorization_prompt: FAIL pass=137 fail=14`（`rc=1`，14 条 2–10 编号 `target-goal` 武装断言全部未生成哨兵）。
   - `bash hooks/test_guard_merge_authorization.sh`：`test_guard_merge_authorization: FAIL pass=538 fail=28`（`rc=1`，`TC-SEC-01..03`、`TC-1A-EDGE-01..02` 多编号逐项核销以及 `.id`/`.ids` 同时存在、`.id` 含尾随换行的闭式拒绝用例变红）。
2. **GREEN（合入 `hooks/merge-authorization-prompt.sh` 与 `hooks/merge-guard-grant.sh` 实现后）**：
   - `bash hooks/test_merge_authorization_prompt.sh`：`test_merge_authorization_prompt_ok pass=175`（`rc=0`）。
   - `bash hooks/test_guard_merge_authorization.sh`：`test_guard_merge_authorization_ok pass=571`（`rc=0`）。
   - `python3 hooks/test_hook_field_reads.py`：`576 cases, 0 failures`（`rc=0`）。
   - `REQUIRE_BASELINE=1 python3 hooks/test_hook_remaining_field_reads.py`：`ok: 532 remaining-hook differential cases match baseline`，`merge-prompt-target-goal` 保持 `2` 个 `jq` 进程（参考基线 `4` 个，节省 `2` 个，`rc=0`）。
   - `python3 hooks/test_agy_bridge.py`：`Ran 74 tests in 53.011s OK`（`rc=0`）。
   - `make test-repo-gates`（`CCL_SKILL_BASE_REF=origin/main`）：`repo_gates_ok: 41 suites, jobs=8`、`576 cases, 0 failures`、`532 remaining-hook differential cases match baseline`、`193 passed`、`175 tests OK`（`rc=0`）。
   - `make test-regressions-fast`：`regression_fast_lane_ok: 48 suites, jobs=8`（`rc=0`）。
   - `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`：`regression_heavy_lane_ok: 9 suites, jobs=8`（`rc=0`）。
   - `make test-code-review-1`：`code_review_shard_1_ok`（`rc=0`）。
   - `make test-code-review-2`：`code_review_shard_2_ok: 10 suites, jobs=8`（`rc=0`）。
   - `make test-code-review-abort-leak-1` 与 `make test-code-review-abort-leak-2`（`unshare` `(external)` PID 命名空间内执行）：`review_gate_abort_leak_ok leg=1 client=claude`、`leg=2 client=fallback`、`leg=2 client=claude`（`rc=0`）。
   - `npm --prefix packages/ccl-skills-npm test`（`umask 022` 下运行）：`tests 486, pass 483, fail 0, skipped 3`（`rc=0`）。
   - `npm --prefix packages/ccl-skills-npm run test:pack`：`tests 26, pass 26, fail 0`（`rc=0`）。
   - `python3 scripts/check-skill-count.py .` 与 `python3 scripts/test_check_skill_count.py`：`skill_count_ok: READMEs agree with skills/ (33)`、`Ran 6 tests OK`（`rc=0`）。

## 3. 一次性临时副本变异走查（Killing-Mutation Walk）

全部变异均在仓外临时副本中执行，执行前后校验工作树 `hooks/` 文件摘要一致（未触碰活工作树）：

| 变异代号 | 变异操作 | 执行套件 | 实测结果 |
| --- | --- | --- | --- |
| `M1_no_id_removal` | `hooks/merge-guard-grant.sh` 将 `.ids` 移除表达式替换为恒等 `.` | `bash hooks/test_guard_merge_authorization.sh` | `rc=1`（`FAIL multi-goal first consume 123 must leave 124 active`） |
| `M2_goal_refresh_mtime` | `hooks/merge-guard-grant.sh` 删除 `target-goal` 写回时的 `touch -r` | `bash hooks/test_guard_merge_authorization.sh` | `rc=1`（`FAIL partial consumption must preserve original arming mtime`） |
| `M3_skip_goal_post_consume_epoch` | `hooks/merge-guard-grant.sh` 对 `goal` 跳过核销临界区内两次 `epoch_is_current` 复核 | `bash hooks/test_guard_merge_authorization.sh` | `rc=1`（`FAIL goal invalidation during consume must deny without residual grant`） |
| `M4a_prelock_file_check` | `hooks/merge-guard-grant.sh` 将锁前 `[ -d "$_adir" ]` 退回旧版 `[ -f "$sentinel" ]` | `bash hooks/test_guard_merge_authorization.sh` | `rc=1`（`FAIL concurrent distinct-ID (124, 125) lost removal or false-denied`：`125` 在 `124` 写回窗口被误拒） |
| `M4b_unlocked_rmw` | `hooks/merge-guard-grant.sh` 移除 `acquire_lock` 串行保护 | `bash hooks/test_guard_merge_authorization.sh` | `rc=1`（`FAIL [valve want=deny got=allow]` 锁竞争用例失守） |
| `M5a_skip_id_membership` | `hooks/merge-guard-grant.sh` 在 `verify_goal_command` 中跳过编号集合成员检查 | `bash hooks/test_guard_merge_authorization.sh` | `rc=1`（`FAIL [valve want=deny got=allow]` 未授权编号被放行） |
| `M5b_skip_repo_check` | `hooks/merge-guard-grant.sh` 在 `verify_goal_command` 中跳过 `--repo` 值比对 | `bash hooks/test_guard_merge_authorization.sh` | `rc=1`（`FAIL [valve want=deny got=allow]` 跨仓命令被放行） |
| `M6a_over_10_cap` | `hooks/merge-authorization-prompt.sh` 将上限放宽为 16 个编号 | `bash hooks/test_merge_authorization_prompt.sh` | `rc=1`（`FAIL [want=not-armed got=armed]` 11 编号提示词被武装） |
| `M6b_early_exit_on_dup` | `hooks/merge-authorization-prompt.sh` 在重复编号分支无条件 `exit 0` | `bash hooks/test_merge_authorization_prompt.sh` | `rc=1`（`FAIL duplicate-ID prompt must clear prior counted grant`） |
| `M7a_11_ids_cap` | `hooks/merge-guard-grant.sh` 移除 `.ids` 长度 `<= 10` 上限 | `bash hooks/test_guard_merge_authorization.sh` | `rc=1`（`FAIL malformed target-goal JSON must fail schema validation`：含 `123` 的 11 元素数组被误放行） |
| `M7b_empty_ids_schema` | `hooks/merge-guard-grant.sh` 移除 `.ids` 长度 `>= 1` 下限 | `bash hooks/test_guard_merge_authorization.sh` | `rc=1`（`FAIL malformed target-goal JSON must fail schema validation`：空数组未在 schema 层按 `DENY_TEXT_MR` 拒绝） |
| `M8_anchor_z_to_caret` | `hooks/merge-guard-grant.sh` 将编号正则 `\A...\z` 退回 `^...$` | `bash hooks/test_guard_merge_authorization.sh` | `rc=1`（`FAIL malformed target-goal JSON must fail schema validation`：`["123","124\n"]` 中兄弟元素尾随换行未拦下 `123`） |
| `M9_comma_thousands` | `hooks/merge-authorization-prompt.sh` 允许逗号后无空格接无前缀裸数字 | `bash hooks/test_merge_authorization_prompt.sh` | `rc=1`（`FAIL [want=not-armed got=armed] finish and merge PR #1,234`） |

## 4. 安全初筛与文档收尾回读

- **安全评审门状态（`feature-risk-router` `security-review`）**：`pending-dedicated-review`。已完成只读 STRIDE / OWASP 初筛走查（覆盖提示词注入/通知伪装、千分位与空格拆号越权、编号重放、未授权编号、跨仓/跨平台/未核验命令越权、并发丢失更新、时间戳续期、符号链接哨兵与尾随换行注入，`TC-SEC-01..03` 与 `TC-1A-EDGE-01..02` 全绿）。按 `skills/feature-risk-router/references/security-review-gate.md`，本仓无独立安全专员技能或外部专业机构签字，上限状态为 `pending-dedicated-review`；残余风险沿用 `hooks/guard-merge-authorization.sh` 既有信任边界（不防同 UID 下恶意进程直接改写临时哨兵文件或 `git update-ref` 篡改本地跟踪引用），由请求者作为唯一风险负责人在合并时裁决。
- **`tighten-doc` 收尾回读（`closeout-reread.md`）**：已整体回读 `skills/worktree-isolation/references/hook-authorization.md`、`hooks/AGENTS.md`、`specs/oe-1a-multi-target-merge-grants/plan.md` 与 `specs/oe-1a-multi-target-merge-grants/evidence/AGENTS.md`；新句沿用宿主文档既有词库（`额度`、`编号`、`消费`、`原始 60 分钟`），无元语自证、无跨节重复、无语域漂移，`changed_reference_line_delta` 在 `hook-authorization.md` 上为 `+0` 行。

## 5. 跨家族外部评审收据（原样入库）

| 轮次与回执 | 模式 | 评审家族 / 实现家族 | 候选提交 | 发现与处置 |
| --- | --- | --- | --- | --- |
| [reviews/plan-review-1.json](reviews/plan-review-1.json) | `review`（方案阶段） | `claude` / `gemini` | `dc4279a8` 工作区未提交初稿（摘要 `8cb30e60ac2f`） | 6 条（0 P0/P1、2 P2、4 P3）：重复编号落回清除/暂停、纯空白分隔第 2 号起带 `[!#]`、`LC_ALL=C` 多字节标点分支、`[ -d "$_adir" ]` 锁获取、双握手并发测试、`curl -X PUT` 明确写法——全部采纳后进入实现 |
| [reviews/review-1.json](reviews/review-1.json) | `review`（实现评审） | `claude` / `gemini` | `62d0f7dc`（摘要 `b9ff02de121b`） | 3 条（0 P0/P1/P2、3 P3）：① 部分写回失败与 `plan.md` 描述对齐并在 `systemMessage` 显式告警剩余编号已清除 + 补 `touch` 失败回归；② `> 10` 编号与空数组 schema 用例改为包含 `123` 并校验 `DENY_TEXT_MR`；③ 尾随换行改用 `["123","124\n"]` 合并 `123` 使 `\A...\z` 退回 `^...$` 确定性变红（`M7a`、`M7b`、`M8`）——全部采纳修复 |
| [reviews/challenge-1.json](reviews/challenge-1.json) | `challenge`（对抗挑战） | `claude` / `gemini` | `cc24f503`（摘要 `d99d8abe09d6`） | 1 条（0 P0/P1、1 P2）：`#1,234` / `12,345` 千分位逗号无空格接裸数字会被拆为 `["1","234"]` 误授未点名 PR——已收紧半角 `,` 后须有空白或显式 `[!#]` 前缀（保留 `#123,#124`、`123, 124`、`123、124`），先红（`fail=4`）后绿并补变异 `M9_comma_thousands` |
| [reviews/delta-1.json](reviews/delta-1.json) | `review`（挑战后增量复查 1） | `claude` / `gemini` | `08cf8cf2`（对比 `cc24f503`，摘要 `14f490bb7b18`） | 2 条（0 P0/P1/P2、2 P3）：① 中文全角 `，` 归入 `(，\|、)` 分支恢复自然写法 `完成并合并 PR 123，124`（先红 `fail=2` 后绿 `pass=175`）；② 全部 `bad_multi` 拒绝集与 `#123,#124` 均在默认 locale 与 `LC_ALL=C` 双重执行 |
| [reviews/delta-2.json](reviews/delta-2.json) | `review`（增量复查 2，覆盖全部可执行与技能文档终态） | `claude` / `gemini` | `521cee1b`（对比 `08cf8cf2`，摘要 `4c4fcff1a6c8`） | 1 条（0 P0/P1/P2、1 P3）：与 `delta-1` 第 1 条构成对称 P3 取舍（中文输入法全角 `#1，234` 千分位与无空格中文列表 `完成并合并 PR 123，124` 互斥）——保留中文全角 `，` 无空格列表自然写法并对半角 `,` 强制空白或 `[!#]` 前缀（`#1,234` 拒绝），后续仅提交 `delta-2.json` 与本非可执行验证记录 |

基线推进记录：推送前 `origin/main` 由 `dc4279a8` 合入 PR #311 推进至 `82855f45`（仅触碰 `specs/oss-evolution-plan/`，与本分支碰撞集为空）。分支变基至 `82855f45` 后树内容保持不变，提交号对应关系：`62d0f7dc` → `6a9a8a8c`、`cc24f503` → `321f1201`、`08cf8cf2` → `cf21ed5c`、`521cee1b` → `623d4bff`。
