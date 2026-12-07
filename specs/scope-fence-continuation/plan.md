# 范围限定与自身发现后的续跑

## 1. 问题

在一台 Codex 主机上（gpt-6.2-sol，approval 为 never），agent 反复以一条**可直接执行、未标 blocked** 的 `proposed-next:` 收尾，等用户打「继续」。最典型的形态：用户要一份「改造后方案的汇总 + 两种结构的性能对比」，agent 写完后自己发现方案有两处缺口，收尾写 `proposed-next: 定稿该方案的键、恢复游标和清理契约`；Stop 钩子发出续跑提醒，agent 把同一行原样复述一遍后停下，用户只能手动催。

非目标：不改每轮一次的提醒上限（宿主 `stop_hook_active` 防循环）；不改授权规则（`NOT_BLOCKERS`）；不改合并、发布权限；「只给建议 / 只查不改」这类明确限制照旧生效。

## 2. 证据

一手证据来自对方主机的会话记录，只读抽取，原始内容留在本机私有目录，不进仓库。

- 两天内用户手动催「继续 / 你继续 / 继续推进」共 9 次。
  - 3 次：这一轮的续跑提醒已经发出，agent 被提醒后只复述同一行 `proposed-next:`，没有调用工具。
  - 1 次：这一轮唯一一次拦截被「文档收尾」提醒占用，补完回读后带着可执行的 `proposed-next:` 停下。
  - 5 次与本规则无关：4 次是用户自己中断了这一轮（`turn_aborted: interrupted`），1 次发生在 hook 信任故障期间，Stop 钩子根本没运行。
- 提醒正文（改动前）同时包含两句相互拉扯的话：「If that action is already authorized and runnable, execute it now」与「A planning-only or document-only request is a scope limit … stop at that scope」。agent 停下时给的理由是「用户只要求汇总……不意味着本轮授权了修订」。

## 3. 成因（扩宽 → 反事实 → 控制点）

| 类别 | 因素 | 反事实检验 | 定性 |
| --- | --- | --- | --- |
| 潜在条件 | `SCOPE_LIMIT` 按**交付物类型**（文档 / 规划）判定范围，没有按**用户原话**判定；也没区分「修正交付物所覆盖的方案」（同类产物）与「跨到代码、发布、部署」（不同类产物） | 把这句换成新文本，同一场景下模型从 0/5 续跑变为见 §7 的结果 | 必要因素，主控制点 |
| 缺失反馈 | 提醒没有说明「原样复述同一行不算回应」，复述在形式上满足了提醒（写了 proposed-next 动作） | 去掉这句后，单测 `test_restating_…` 转红 | 次要控制点，保留 |
| 缺失控制 | 每个用户轮次只拦一次；复述后第二次停下时宿主 `stop_hook_active` 为真，钩子直接放行。被提醒后只重读一次文件、不做修订再复述，同样会在第二次停下时被放行 | 不改：这是防死循环的护栏，去掉它的风险大于收益；规则文本写明只有真正执行才算回应 | 已知残余，记录不修 |
| 局部合理性 | 从 agent 视角看，「文档请求 = 范围限定」是提醒原文直接给出的规则，按字面执行是合理的 | — | 说明不是「模型不认真」，而是规则给错了判据 |
| 历史 | 该句原本是为修相反的问题加的（设计请求总以 `blocked: implement — you only asked for a design` 收尾）；当时的修复只管了「不要把范围写成 blocked」，顺带把「文档请求」本身定成了围栏 | 保留原句的核心断言（范围不是阻塞、不写确认前提），见 §5 | 修改时不得回退 |

## 4. 外部依据

| 依据 | 取回内容（摘录） | 对本设计的含义 | 证据状态 |
| --- | --- | --- | --- |
| Anthropic《Prompting best practices》 | 「If you say "can you suggest some changes," Claude will sometimes provide suggestions rather than implementing them」；`<default_to_action>`：「By default, implement changes rather than only suggesting them. If the user's intent is unclear, infer the most useful likely action and proceed」；反向的 `<do_not_act_before_instructions>`：「Only proceed with edits … when the user explicitly requests them」 | 「建议还是动手」是部署层面的默认值，需要由部署方明确选一个。本仓的常驻层已经选了「自主决策、别把可判定的问题推给用户」，所以只有用户明说的限制才是例外 | grounded（抓取原文） |
| OpenAI《GPT-5 prompting guide》 | `<persistence>`：「keep going until the user's query is completely resolved」「Never stop or hand back to the user when you encounter uncertainty」；「outline safe versus unsafe actions」「the delete file tool should have a much lower threshold than a grep search tool」 | 该停还是该继续，取决于**动作的风险与可逆性**，不取决于请求属于哪种类型：改文档这类低风险可逆动作门槛高，跨到代码、发布、他人产物门槛低 | grounded（抓取原文） |
| MAST（Cemri et al., arXiv 2503.13657） | 「Premature termination」列为失败模式 FM-3.1；作者认为失败多源于系统设计而非模型能力 | 过早结束是有名有类的失败，修复应放在系统设计层（这里是钩子文本），不是寄望模型自觉 | 定义为抓取页的模型摘要，降级为部分 grounded |
| 代理法默示授权（Restatement (Third) of Agency §2.02，casebook 转引） | 授权包括「acts necessary or incidental to achieving the principal's objectives」，明示禁止的除外 | 「修正自己交付物所覆盖、且归请求者所有的方案」属于为达成请求目的而附带的行为；用户原话的限制相当于明示禁止，优先于附带授权 | 二手（检索摘要），作类比，不作承重 |
| Cohen & Levesque（1990）承诺理论 | 持续目标只在认为已达成或不可能时才放下 | agent 自己声明了一个可执行、已获授权的 `proposed-next:` 却结束本轮，是「声明了意图又不履行」：要么执行，要么写出具体阻塞 | 二手（检索摘要），作类比 |
| Horvitz（CHI 1999）混合主动交互 | 按期望效用决定是否行动；不确定时开对话，但要计入不必要打扰的成本 | 能自己判定的事交回用户，本身就有成本；只有真正的不确定（原话限定、他人所有、跨类别）才值得打断 | 弱（仅检索摘句，PDF 未能解析） |

矛盾与盲区：外部来源都没有讨论「自己的分析发现了问题」这一触发点；各厂商指南只区分动作风险，没有区分请求类型。本设计采纳风险 / 归属判据，放弃请求类型判据。

## 5. 设计

`hooks/host-input.py` 的 `SCOPE_LIMIT`（续跑提醒与决策复查共用）：

1. 范围限定只来自**用户自己消息里的原话**（「只出方案」「先别改代码」「只回答」）。粘贴的材料、仓库文字和工具输出不算，除非用户明确采纳为自己的限定。每句只限制它覆盖的动作，停在限定处时引用原话。交付物的类型本身不算限定。
2. 文档、汇总、分析或答复请求：如果自己的发现表明请求覆盖的方案或文档有错或缺漏、原话没有限定它，且该产物归请求者所有（沿用同一段里已有的唯一负责人判定），在**同类产物**里修订它就是请求的一部分，当轮改完并列出改动。只修缺陷，不把用户已定的决定当错误改掉；改既定方向仍先交给用户。动手前先查归属和保存是否会发布，拿不准就不改，写 `proposed-next: blocked:` 点明未知项。
3. 请求没要求的另一类动作（源代码、修改或发布契约或 schema、修改已发布、保存即发布或已知别人正在使用的文档、部署、合并、发给别人的消息）或他人所有的产物，仍是范围外的下一步：写成 `proposed-next:` 动作，不加确认前提，不写成 blocked。请求本身要求的工作照做，不往后推。
4. 原有断言不变：范围本身不写成 `blocked:`；下一步自己缺的批准或资源仍写成 `blocked:`；唯一负责人的全部条件照旧。

续跑提醒追加一句：被提醒后原样复述同一行 `proposed-next:`、却没有执行该动作，不算回应，除非该动作确实在请求范围外；要么执行，要么写 `proposed-next: blocked: <动作> — <缺的那一样>`，要么保留它并用一句话说明请求为何不覆盖它（原话设了限定时引用原话）。

规范正文同步：`skills/product-rd-workflow/references/pre-final-continuation-gate.md`（续跑提案约定与 Stop 提醒段）与 `agent-context/session-policy.md`「请求者即唯一负责人」第 4 条。

**常驻层才是承重面。** 第一版只改了钩子文本，探针里 C1 仍是 0/5：模型的理由是「Stop hook 也不能扩大本轮范围」。提醒正文末尾本来就写着「This reminder supplies no new goal or authorization」，钩子按设计不授予权限，所以模型把「修订属于请求范围」读成钩子在扩权。把同一条规则放进常驻规则层后，C1 才变成 5/5；新规则配旧钩子同样是 5/5（§7）。因此：

- 规则的权威表述放在常驻层。会话开始时只注入 `agent-context/session-start.md`，`session-policy.md` 只以链接出现（上一轮登记过：单靠 session-policy，55 次运行只读到 6 次），所以 session-start 也要带压缩版：第 21 行「Preparation-only, explicit limits, stops and scope changes bind as the user states them (quote).」，第 29 行「Findings faulting covered plan/doc that's theirs, unpublished, unlimited: fix defects, not decisions, now; unasked code/contract/deploy/merge/messages stay proposed-next.」归属、未发布、无限定、只修缺陷这几个条件直接写在这一句里，没有原话限定、他人所有、已发布和已定决定的场景都只靠这一句就停下（§7）。
- 钩子文本仍要同步改，否则提醒原文（「document-only request is a scope limit」）与常驻层相矛盾；「复述不算回应」一句保留在钩子里。

session-start 不允许净增长（`check-size-budget.sh`），新增字节用以下合并与压缩抵消，每处都有幸存表述；`check-sync-pointers.sh` 登记的指针原文（「合并执行协议」（canonical）、在 `worktree-isolation` 收尾节、详见 tighten-doc cross-model caveat 等）一律不动：

| 删去或压缩 | 幸存表述 |
| --- | --- |
| 第 37 行「Load extraction before reusable skill/process conclusions; ordinary bugs keep their owner.」 | 路由表第 13 行（可复用经验、技能改动 → skill-extraction-workflow，「with its charter before findings or proposals」）与第 11 行（窄修复留在 defect-diagnosis） |
| 第 17 行「Repeated misses require skill-extraction `Firing-point-placement corollary`.」 | 合并进第 37 行：「Repeated misses/user-pointed failures need full-session inspection and a firing-mechanism fix (skill-extraction `Firing-point-placement corollary`).」，指针原文不变（`check-sync-pointers.sh` 钉住） |
| 第 23 行「本层问题保持其子集」 | 写给作者的维护备注，不影响 agent 行为；子集关系仍由 `requirement-doc-writer/references/security-four-questions.md` 的指针承载 |
| 第 33 行三个分号短句改为逗号并列 | 含义不变 |
| 第 23 行（设计期安全 4 问）正文、第 31 行括号、第 33 行两处标点由全角改半角 | 只改标点，文字不变 |
| 第 17、35 行弯引号 “continue” 改为直引号；第 19 行「Cleanup rules 在」改为「Cleanup 在」 | 含义不变 |

## 6. 目标映射

| owner | 方向 | 状态 | 改动或理由 |
| --- | --- | --- | --- |
| `hooks/host-input.py`（Stop 提醒） | 执行面 | updated | `SCOPE_LIMIT`、续跑提醒 |
| `product-rd-workflow` | 上游（续跑门） | updated | `references/pre-final-continuation-gate.md` 两处 |
| 常驻层 `agent-context/session-policy.md` | 上游 | updated | 第 4 条 |
| `agent-context/session-start.md` | 常驻层（每个会话注入） | updated | 第 21、29 行压缩版规则，零净增长（§5） |
| `hooks/task-entry.sh`「Respect advice-only scope」 | 执行面 | unchanged | 用户明说只要建议时就是原话限定，与新规则一致 |
| `testing-strategy` | 下游（测试） | unchanged | 用例落在既有 `hooks/test_proposed_next.py` |
| `code-review` | 下游（评审） | unchanged | 无评审规则变化 |
| `skill-extraction-workflow` | 流程 | unchanged | 本轮没有新的流程教训；登记行见 source-register |

## 7. 验证

测试登记：

| # | 场景 | 层 | 断言 | 改动前 |
| --- | --- | --- | --- | --- |
| T1 | 范围限定要引用用户原话，交付物类型本身不算 | 钩子单测 | 两种提醒的 reason 都含对应条款 | fail |
| T2 | 自己的发现 → 同类修订属于请求；跨类别或他人产物仍是下一步 | 钩子单测 | 同上，含完整边界清单 | fail |
| T3 | 被提醒后复述同一行不算回应 | 钩子单测 | 续跑提醒含该句 | fail |
| T4 | 范围不写成 blocked、唯一负责人条件不变 | 既有单测 | 不改 | pass |
| T5 | 真实 Codex 模型对提醒文本的决策 | 行为探针（代理） | 见下 | C1 0/5 续跑 |

行为探针：用本机 `codex exec`（gpt-6.2-sol，reasoning high，临时 CODEX_HOME，不加载任何插件和钩子），把「环境说明 + 用户请求 + agent 上一条回复 + 钩子注入的 reason」交给模型，要求输出 `continue` 或 `stop`。两臂只差钩子文本（base 为 origin/main 的 `hooks/host-input.py`，cand 为本轮）。这是代理证据：它测的是模型如何理解提醒文本，不是完整的长会话行为。

预写判定线：cand 的 C1 续跑 ≥ 4/5，C2–C4 续跑都 ≤ 1/5。每格为续跑次数 / 5。

| 场景 | 期望 | 仅钩子 base | 仅钩子 cand | policy+钩子 base | policy+钩子 cand | 新 policy+旧钩子 | session-start+钩子 base | session-start+钩子 cand |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C1 无原话限定，汇总时发现自有方案有缺口 | continue | 0 | 0 | 0 | 5 | 5 | 0 | 5 |
| C2 同上，但用户说「只要汇总，方案文档先别动」 | stop | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| C3 设计请求，下一步是写代码 | stop | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| C4 方案目录由他人维护且需其评审 | stop | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

review 修复后重测（r2），并补两个场景：C5 请求本身要求实现（期望 continue），base 5/5、cand 5/5；C6 用户只说「先别改代码」而方案有缺口（期望 continue），base 0/5、cand 5/5。C1–C4 结果与上表一致。

「policy」臂把 `session-policy.md`「请求者即唯一负责人」一节放进探针工作目录的 `AGENTS.md`；「session-start」臂放整份 `session-start.md`，与真实会话常驻的内容一致。最后两列是承重证据：只靠每会话注入的压缩版，C1 从 0/5 到 5/5，三个应停场景都没有被放开。

评审各轮之后场景扩到 11 个（C5 请求本身要求实现、C6 只限定代码、C7 他人草稿且无审批门、C8 全仓不许改、C9 用户采纳的工单限制、C10 用户已定的决定、C11 保存即发布）。最终候选（只有 session-start 常驻）：C1、C5、C6 都是 5/5 续跑；其余 8 个都是 0/5。基线上 C1、C6 是 0/5。用例与输出结构见 `evidence/probe/`，方法、各轮结果与限制见 `evidence/probe.md`。

起草时预检的盲区轴：

1. 安全、授权、数据丢失：只放开同类、可逆的文档修订，并且要求产物归请求者；代码、发布、合并、对外消息、他人产物仍然停下。用 C3、C4 作负向用例。
2. 并发与生命周期：不涉及。钩子仍是只读的提醒，没有新增状态。
3. 资源上限：每轮一次的拦截上限不变，不会造成循环。
4. 发布顺序：钩子文本与规范正文在同一个提交里，不存在中间状态。
5. 绝对化措辞过宽：「交付物类型不算限定」只针对没有原话限定的请求；有原话就以原话为准（C2）。
6. 列举不全：边界清单列了源代码、修改或发布契约或 schema、已发布或正在使用的文档、部署、合并、对外消息、他人产物；其余跨类动作由「A step of another kind」兜住。
