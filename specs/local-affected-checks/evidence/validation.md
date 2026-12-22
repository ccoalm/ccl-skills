# 验证记录

## 评审

三次都由 Codex 完成，原始结果在同目录。

| 评审 | 发现 | 处理 |
| --- | --- | --- |
| `review.json` | P2：`scripts/verify-sandbox/` 的测试 CI 不跑，不能留给 CI | 已修：规则写明改了它要在本地跑 |
| | P3：旁边有测试的脚本也被报成“没有对应测试” | 已修，用例补了这种情况 |
| | P3：预览命令和执行命令可能对比不同的分支 | 已修：两者用同一个前缀 |
| `challenge.json` | P1：公开数据采集的测试 CI 不跑，选择器也不选 | 已修：改到相关文件就选中。同时核对了全部测试文件，没有其他遗漏 |
| | P2：测试文件缺失时选择器不提示 | 不采纳：CI 按文件名运行，文件缺失会直接失败。实测 `bash scripts/run-parallel-suites.sh --label x -- scripts/test_nope.py` 返回 1（该文件故意不存在） |
| `delta.json` | P2：上面那套测试需要 `openpyxl`，但测试依赖里没有 | 已修：加进 `requirements-test.txt` |
| | P3：只改目录说明也会选中那套测试 | 已修，用例补了这种情况 |

增量复查是最后一次外部评审。之后只有它那两条的修复，由用例和下面的实跑证明。

## 实跑

- `CCL_SKILL_BASE_REF=origin/main make test-affected`：通过。机器负载较高时用了 43 秒；同一天同一台机器上，`make test` 跑了约 50 分钟仍没结束。
- `python3 scripts/test_select_affected_tests.py`：通过。“没有对应测试的文件不再触发全跑”这个用例，在改脚本前失败。
- 按新的测试依赖建环境后，`bash skills/multi-perspective-research/scripts/test-public-data-acquisition-recipes.sh` 通过；没有 `openpyxl` 时有 1 项失败。
