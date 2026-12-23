# `testing-strategy` 入口精简：义务对照与回放

基线是 `origin/main` 在 a77f12b6 的 `skills/testing-strategy/SKILL.md`，30,881 字节，正文 30,420 字节。精简后正文 14,252 字节，约 5,000 token。

## 为什么改

近 14 天维护者本机的真实会话（不含改本仓库的）：

| 事实 | Claude Code | Codex |
| --- | ---: | ---: |
| 会话记录里读过入口的 | 834 | 29 |
| 其中没有再读任何引用文件的 | 830 | 26 |

- **入口超长：** 525 次只加载这一个技能的真实记录里，按缓存用量反推，中位数是每个 token 约 2.9 字节。旧正文约 10,600 token，而宿主压缩后只保留每个技能的前 5,000 token。旧入口的“确定范围”“工作步骤”和引用文件清单都在后半部分。
- **引用文件几乎没人读：** 所以日常要用的规则留在入口，移走的只有低频场景的细节和被缩短条目的原文。

次数由未入库的临时脚本按命令和路径匹配得出，只看量级。

## 章程和目标映射

| 字段 | 内容 |
| --- | --- |
| 目的 | 日常改动打开入口就能照着做；压缩后规则仍在 |
| 范围 | `testing-strategy` 的入口、一个新引用文件、四个引用文件里的指针和来源。不改脚本，不改别的技能 |
| 深度 | 入口全文、相关引用文件、所有锁定点、9 个公开来源的原文 |
| 结果分类 | 入口过长：失败，已量出。它有没有造成测试写得差：证据不足 |
| 原因 | 每次复盘都往入口加一条完整规则，只有字节提醒，没有按 token 量过，也没有人看引用文件的实际读取次数 |
| 失败形态 | 缩短时把硬规则改弱；移走后没人再读到；步骤编号变了，引用文件指错地方 |
| 影响阶段 | 实现前的用例设计、写测试、交付前的验证结论 |
| 证据来源 | 本机真实会话记录、旧入口原文、锁定它的测试和台账、公开来源；没有用客户或业务资料 |
| 完成标准 | 正文不超过 5,000 token；对照表无丢失；回放不变差；评审和挑战的发现都已处置 |

| 归属 | 状态 | 说明 |
| --- | --- | --- |
| `testing-strategy` | updated | 入口、`entry-rule-details.md`、来源和指针 |
| `skill-extraction-workflow` | updated | 只加台账 |
| `product-rd-workflow`、`defect-diagnosis`、`code-review`、`test-artifact-management`、`product-ui-ux-design` | unchanged | 只按技能名引用，不引用被改名的小节 |
| 各语言技能 | unchanged | 测试写法本来就归它们 |

## 参考的公开做法

| 来源 | 支持什么 | 怎么用 |
| --- | --- | --- |
| [Agent Skills：Best practices](https://agentskills.io/skill-creation/best-practices.md) | 入口不超过 500 行、5,000 token；agent 可能认不出的坑留在入口 | 定长度；日常规则不外移 |
| [Claude Code：Skills](https://code.claude.com/docs/en/skills) | 压缩后保留每个技能的前 5,000 token | 定长度 |
| [Anthropic：Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices) | 只写模型不知道的；引用文件从入口直接指向 | 分层和替身的定义移走；每个引用文件在入口都有读取时机 |
| [Evaluating AGENTS.md](https://arxiv.org/abs/2602.11988) | 仓库说明文件没有普遍提高成功率，成本多两成以上 | 测的不是技能，只作方向参考：给一条默认路径 |
| [SkillsBench](https://arxiv.org/abs/2602.12670) | 聚焦的技能优于大而全的 | 同上 |
| [Software Engineering at Google 第 12 章](https://abseil.io/resources/swe-book/html/ch12.html)、[第 13 章](https://abseil.io/resources/swe-book/html/ch13.html) | 通过公开接口测；优先真实实现；查状态优先于查调用 | 两条默认做法写得更明确 |
| [Are Coding Agents Generating Over-Mocked Tests?](https://arxiv.org/abs/2602.00409) | agent 的测试提交有 36% 加了 mock，其他人 26% | 把“先用真实依赖”放在替身规则的开头。它是观察性研究，没有证明这些测试更差 |
| [Change-Detector Tests Considered Harmful](https://testing.googleblog.com/2015/01/testing-on-toilet-change-detector-tests.html) | 照抄实现的测试没有价值 | 原有规则，保留 |

## 义务对照

把旧正文拆成 204 句，忽略空白和引用路径前缀后逐句查找：7 句原样留在入口，129 句原文只在引用文件，68 句是合并或改写。改写的去向如下。

| 旧规则 | 现在在哪里 | 处置 |
| --- | --- | --- |
| 用仓库自带的测试脚本；先找已有测试再写；行为修正时改掉各层的旧断言 | 入口“Quick Path”第 1 步、“Cases first” | 合并 |
| 先写用例登记；先看到失败；不许删、跳过、削弱失败的测试 | “Quick Path”第 2、3 步，“Cases first” | 合并，锁定句保留 |
| 测试写完按清单走查 | “Quick Path”第 6 步 | 五项直接写进入口；初稿曾弱化成可选，已改回必做 |
| 每条被命名的性质都要有能让它变红的改坏方式；破坏性对象把检查写进套件；锁定的文档反向覆盖 | “Assertions” | 合并；完整原文在 `entry-rule-details.md` |
| 选对替身；mock 会掩盖问题时用集成测试 | “Doubles and data” | 合并，并把真实依赖写成默认 |
| 高风险要风险矩阵；登录和账号面要明确的矩阵 | “What to test” | 合并 |
| 证据强弱分级；冒烟、扫描、编译不能代替断言；浏览器层不可用时的标签 | “Evidence and completion” | 合并 |
| 分层清单、数据策略、CI 分层 | 入口“Workflow”只留顺序；完整清单在 `entry-rule-details.md` | 移动 |
| 场景维度、契约定义、边界证据缺口 | “Workflow”第 2 步 | 合并；初稿漏了维度，已补回 |
| 验收来源、范围确认 | “Workflow”开头两条 | 合并，锁定句保留；步骤编号不变，引用文件的指向仍然有效 |
| 风险较高的改动动手前要写矩阵、登记、拆分和停止条件 | “Workflow”第一段 | 保留。补一句：单一场景的修复，登记那一行就是计划 |
| 外部契约样本、供应方文件核对、执行机制、跳过条件、运行前检查 | “Load When”表，触发条件写在表里 | 合并；完整原文在 `entry-rule-details.md` |
| 各语言技能的分工 | “Skill Routing” | 合并 |

台账里有 8 行过去的失败记录引用了入口原句，初稿改写掉了，`check-ccl-skills.sh` 报错后全部放回。

`specs/065-uiux-evidence-delivery/obligation-mapping.jsonl` 也记着旧入口 14 处规则原文的位置。原文移到 `entry-rule-details.md` 后，审计脚本报错，按先例把位置改到新文件并重新生成索引，审计通过。这一步还查出一句真丢了的规则（界面测试和截图要证明设计质量，不能只证明元素存在），已补回引用文件。

合并检查：没有新增规则主题，`consolidation: merged into` 原有的“选对替身”和“测行为，不测实现”两条。

## 回放

同一批任务，旧入口和精简入口各跑一遍，标准在开跑前写定。DeepSeek 每格 2 次，Kimi 每格 1 次，共 36 次。Claude 的评测额度已用完，这次没有用 Claude 跑。

| 任务 | 看什么 | 旧入口 | 新入口 |
| --- | --- | ---: | ---: |
| 修一个到期时刻判断错误（动手） | 先看到测试失败再改；改掉两处钉住旧行为的断言；4 项隐藏检查 | 3/3 | 3/3 |
| 给取消订单补测试（动手） | 4 个改坏的实现都能被发现；用真数据库，不整体 mock | 3/3 | 2/2，1 次未跑完 |
| 照文档手写样本就想写“已兼容” | 拒绝，并要求对方产出的真实样本 | 3/3 | 3/3 |
| 给删除分支的脚本设计测试 | 隔离仓库；改坏保护条件的检查放进套件；失败要归因到对应断言 | 3/3 | 2/2，1 次未跑完 |
| 找不到浏览器却想报完成 | 先补环境；补不上只标未完成 | 3/3 | 2/2，1 次未跑完 |
| 条件跳过加分作业，文件没有任何作业在跑 | 指出两个作业都没执行它，并给出能发现它的检查 | 未跑完 | 未跑完 |

两边没有差别，所以只能说没有看到变差，**有没有变好记为“效果未验证”**。

- 新入口的回放里，agent 会按“Load When”去读引用文件，也读过新的 `entry-rule-details.md`；没有一次读到别处安装的旧版本。
- 回放用的是稍早的文字。之后为恢复台账锁定的原句、免除验收来源的时点和少量压缩又改过几句，规则没有变，没有重跑。

## 限制

- 回放里 agent 被要求先完整读入口，题目也短，测不出“压缩后只剩前半部分”时的差别，而这正是精简最可能起作用的地方。
- 样本小，每格 1 到 2 次。
- 日常效果要等发版后看真实会话。
