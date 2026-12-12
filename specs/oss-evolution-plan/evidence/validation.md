# 验证记录

合入 `main` 的候选：PR #310，源分支 head `b8c022e2`，合并提交 `dc4279a8`。只改了 `specs/oss-evolution-plan/` 下的文档。

## 外部评审回执

三份回执都由 `skills/code-review/scripts/review_diff.py` 生成，原样入库；评审器为 Codex，实现者家族为 claude。

| 回执 | 模式 | 候选 head | 基线 | 候选摘要前 12 位 | 发现 |
| --- | --- | --- | --- | --- | --- |
| [review-1.json](review-1.json) | review | `5ad28934` | `bc158a94` | `26bdf15441a1` | 20（7 P1、10 P2、3 P3） |
| [challenge-1.json](challenge-1.json) | challenge | `25d93b3e` | `bc158a94` | `d4674c5362a1` | 10（2 P1、7 P2、1 P3） |
| [delta-1.json](delta-1.json) | review（增量） | `0b306c5f` | `25d93b3e` | `1434667f660b` | 11（9 P2、2 P3） |
| [review-2.json](review-2.json) | review（第九节） | `d3064266` | `0b2a159c` | 见回执 | 8（5 P2、3 P3） |
| [challenge-2.json](challenge-2.json) | challenge（第九节） | `4e13dc64` | `0b2a159c` | 见回执 | 5（4 P2、1 P3） |
| [delta-2.json](delta-2.json) | review（第九节增量） | `9f634012` | `4e13dc64` | 见回执 | 8（6 P2、2 P3） |

每条发现的处置见 [plan-review.md](plan-review.md)。增量复查之后的提交 `b8c022e2` 没有外部评审回执，它的处置依据也写在 `plan-review.md`。

## 本地检查（候选 `b8c022e2`）

- 命令：`CCL_BROAD_TEST_REASON=repo-required make -k test`，在 umask 022 下运行，并把带 pytest 的本机测试虚拟环境放在 `PATH` 最前。
- 结果：regression-fast（`regression_fast_lane_ok: 48 suites`）与 code-review lane（`review_gate_tests_ok`、`review_client_order_tests_ok`、`code_review_identity_tests_ok`、abort-leak 两个 leg）通过。
- `test-repo-gates` 失败一项：`eval.test_skill_effectiveness_bridge` 的 `test_bridge_never_spawns_a_process_or_opens_a_socket` 断言 `eval/skill-effectiveness/bridge.py` 的权限为 `0o644`，实际为 `0o600`。原因是本机检出时的 umask 是 0077，git 记录的权限是 `100644`。
- 对照：umask 022 下 `git archive HEAD` 解出的副本里该文件为 644，`python3 -m unittest eval.test_skill_effectiveness_bridge` 运行 24 项全部通过。
- 把该文件改回 `0644`（内容不变，`git status` 无改动）后重跑 `make test-repo-gates`，退出码 0。

## 其他检查

- `scripts/check-spec-references.py`、`scripts/check-public-sanitization.py`、`skills/skill-extraction-workflow/scripts/check-ccl-skills.sh`、`git diff --check`：均通过。
- 私有 R0 审计经 `check-ccl-skills.sh` 运行：`r0_status=private-ok`，审计输出为“区间内无新增行”，说明它不扫描 `specs/`，因此不构成对本轮文档的泄漏审计。
- 出站密钥扫描（`review_gate.scan_egress_secrets`，对 `git diff origin/main`）：无命中。
- `skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py`（提交、分支名、PR 标题与正文）：`shared_git_surface_gate_ok`。

## CI

PR #310 的 8 项检查全部通过：`repository-gates`、`regression-fast`、`regression-heavy`、`code-review-regressions-1/2`、`code-review-abort-leak-1/2`、`npm-packages`。
