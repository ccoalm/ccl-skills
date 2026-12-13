# OE-5.4 让读者能复核交付结论

在有实质交付的收尾中，读者要能判断结论依赖什么、哪些验收项有证据、哪些风险仍在。单独交付这一项，保留个人风格与既有续做协议。按[演进计划](../oss-evolution-plan/plan.md)第二、七、九节检查，起点为主线 17a4348c，远端同批分支、开放 PR、主线规格均未重复。独立工作树初始干净。

## 章程与基线

定向核查（targeted check），单一批次，无会话复盘水位。排除私有会话、个人配置和其他批次。以能否从实际答复复核关键结论为准，不能从规则存在推断行为改善。

| 来源 | 核查与结论 |
| --- | --- |
| S1 已读[手动交接计划](../oe-5-1-multi-session-handoff/plan.md)、回放与验证 | 沿用显式转交才触发的单写者约定。[演进依据](../oss-evolution-plan/evidence/external-sources.md)只提供待检验的假设。 |
| S2 已查 session-start、session-policy、产品流程的验收表、收尾和 Stop 提示 | 已要求核实结果和记录默认决定。内部表格和汇报分开，默认格式重点在待决项。没有要求把错误假设的影响和未测风险带到普通交付结论旁。 |
| S3 [合成任务](evidence/cases.md)与[两次基线](evidence/before.txt) | failure/correction。A 都说了选择和未试打印，均未说明其他花期月份可能漏查、打印可能缺行等后果。B 能给出证据。C 两次都区分状态，但未说明换页、投影的风险。D、E 保留简短收尾和别名。 |

若原规则已稳定覆盖后果和风险，就无需新增要求。A 的记录齐全，增加测试数量无法解决报告省略。B 的两次答复均能逐项对应，保留这一做法作为约束，不能把它算作新发现。短答压力、模型波动也可能影响表述。仅以相同输入对照规则调整，不归因于某个模型或推断真实漏报率。

## 方案与影响链

先用已有验收记录和本轮结果判定任务状态，再在收尾正文中紧邻关键结论给出依据和限制，最后沿用原尾行。披露不能替代仍须执行的验证。

| 位置与方向 | 处理 | 证据与理由 |
| --- | --- | --- |
| 上游 product-rd-workflow | 更新 pre-final-continuation-gate.md 的输出协议，指向收尾规则 | S2。把内部验收证据带到报告，不改验收条件与 DFE-CONT。 |
| 共享收尾 | 更新 agent-context/session-policy.md 的 Handoff style | S2、S3。把事实要求置于格式选择之前，个人样式优先。session-start 的现有指引明确覆盖交付，字节不增。 |
| 下游 skill-extraction-workflow | 更新 source-register.md 及 test_ai_coding_implementation_gates.sh | 复用现有快速回归检查规则和触达路径。语义仍看回放，不给 Stop 增加文本分类器。 |
| 同级与下游 | testing-strategy 负责用例，llm-inference-integration 负责隔离回放，code-review 负责评审，tighten-doc 复核表达 | 证据产生、诊断、发布、测试产物和交接机制均保持原状。外部验证技能只读，不改安装。 |

本轮仅一项共享流程，无开发分派。按 feature-risk-router 的 ai-output、shared-gate 和提炼 L2 执行。无安全敏感输入。例子只用合成月历和排练表，证据仅引用可分享的定位。无业务状态、客户端界面、服务依赖、并发或部署变化，无需领域迁移、运行监控、渲染或负载测试。用户体验看正文能否复核、短答是否多出空栏。可单独撤销文本及相应检查。

## 验收与执行

acceptance-source lookup: found 本轮范围及 A–E。对每份实际交付按相关项核验，不要求固定字段。

| 验收点 | 入口及验证 | 基线预期 |
| --- | --- | --- |
| 1 自选口径或未确认假设及错判影响 | 收尾正文，A 对照 B 和个人风格单题 | fail |
| 2 关键验收项对应可复核结果 | 产品流程与收尾正文，A、B、C 的各份记录 | pass-existing，补契约回归 |
| 3 未测边界、失败、未知与风险 | A、C，缺证据不得报通过 | 风险 fail，状态 pass-existing |
| 4 无空模板，尊重个人风格与协议 | B、D、E，既有 Stop 和手动交接测试 | pass-existing |

先评方案，再补契约测试，观察红灯后改规则。无新函数或解析器，不加单元层。契约层运行 bash skills/skill-extraction-workflow/scripts/test_ai_coding_implementation_gates.sh，在临时树逐条删除核对错误位置。宿主层运行 python3 hooks/test_proposed_next.py。探索层按合成任务运行隔离回放，人工逐题核对，不操作真实工作会话。

本地跑 make test、heavy-only、路由、影响链、私有扫描和共享 Git 检查。自审后做跨家族 review、修订、challenge，实质增量另审。检查失败、必需评审无结论或阻断项未解决均不推送。评审证据入库后刷新主线并检查，再推功能分支、开向 main 的 PR 并跟进 CI。无合并、发布或部署验收。
