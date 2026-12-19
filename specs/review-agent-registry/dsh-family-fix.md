# dsh 在 Orca 上不能只凭名字算 DeepSeek

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | 防止这种失败：在 Orca 上跑 dsh，Orca 的启动回执没有报模型时，runner 只凭客户端名字把它当作 DeepSeek。可 dsh 能指定任何一家的模型，于是同家模型可能评审自己写的改动，结果却记成通过。 |
| Scope | `code-review` 的 Orca host（`review_diff_orca.py` 的 `Worker.run`），加上相应的测试和文档：`test_review_agents.py`、`references/review-agents.md`、`references/diff-first-runner.md`、本轮 plan。不改：本地 dsh 路径（它从 dsh 自己的配置读模型）、`reviewer_identity.CLIENT_FAMILY` 在选人阶段用于提前跳过同家的作用，以及其它客户端。没有 watermark，这一轮不是迭代型来源。 |
| Depth | Generator/tooling change：改确定性的 runner 代码，附回归测试。 |
| Result classification | failure/correction。证据：`test_review_agents.py` 原先断言 Orca 上的 dsh 在 `FAKE_ORCA_MODEL=""` 时 `passed`、`family_source=client`；`test_dsh_packet.py` 的 a11 说明 dsh 可以指定 `anthropic-gw/claude-opus-5`；`reviewer_identity.py` 模块说明写着 "never by a client name alone"。 |
| Matching analysis | 直接原因：`Worker.run` 只把 `source == "default"` 视为未知，漏了 `"client"`。上层原因：`CLIENT_FAMILY` 是为选人阶段的提前跳过加的，运行阶段复用了同一个 `identify()`，把"按名字推测"当成了"模型已确认"。为什么没拦住：本轮测试把这个行为写成了期望值，评审也没有对照模块说明里那条硬规则。预防：在运行阶段只认请求或回执里的模型；补一条测试，断言"没有模型名时结果是 `reviewer_family_unknown`"。 |
| Failure mode or success boundary | 改得不彻底会留下这种情况：Orca 回执带了别家的模型，或者用户声明的 family 被 `client` 来源覆盖掉。本次只管 `client` 来源，`declared`、`reported`、`model` 三种来源的规则不变。 |
| Lifecycle impact | 只影响评审阶段：独立评审的家族判定。用户的 Orca 配置要给 dsh 写 `model`，或者等 Orca 回执报模型，dsh 才能被选上。其它阶段不受影响。 |
| Evidence plan | 1. 本 PR 的 diff：`review_diff_orca.py`、`reviewer_identity.py`、`test_review_agents.py`。2. `test_dsh_packet.py` a11。3. 本轮 plan 第 67–68 行。4. 子代理挑战报告：同家模型，只作为假设来源。 |
| Completion standard | 新测试在修复前失败、修复后通过；`test_review_agents.py` 全部通过；`make test` 的失败项和 `main` 基线一致；登记表 impact-chain 门禁通过。修复后再按 `code-review` 跑一次独立评审，在本容器跑不了，见下文。 |

## Target-output map

- `code-review`：`updated`。修改 runner 代码、测试，以及 `review-agents.md`、`diff-first-runner.md` 两份文档。
- `skill-extraction-workflow`：`updated`。在登记表追加一行 impact-chain。
- `testing-strategy`：`not-applicable`。只在现有测试层里加一个用例。
- `product-rd-workflow`：`not-applicable`。不涉及跨阶段的门禁。

## Validation

见 `evidence/validation.md` 末尾"dsh 家族判定修复"一节。
