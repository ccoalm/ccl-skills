# 验证与处置

plan-scan: clean

- tier_artifact: skills/skill-extraction-workflow/references/dual-track-review-gate.md，Multi-skill landing
- review_pass_record: 9e1b6123，2 P2、3 P3，逐项见下文
- challenge_pass_record: d1a4d1aa，3 P1，见下方处置
- verified_candidate: c55f23484b98dec433569f7fda36ad46c68c8a58，执行树与证据差异见末节
- cleanup_proof: 测试检出及对应临时分支已移除，未合并的交付工作树保留

## 方案评审与实现入口

2026-12-13 UTC，基线 origin/main 的 17a4348c。按[回放](cases.md)代码块设置 REV=17a4348c，分别运行默认组和 CASE=personal。Claude Code 2.1.322 (external)，每次模型名为各段首行。两组均退出 0。[默认组](before.txt)和[个人组](personal-before.txt)各两次，个人组的题号之后为一段花讯和个人尾行，仍漏错判影响与未测风险。默认组先于个人组，加入分支未改变默认输入。

[方案评审](design.json)返回两条 P1、两条 P2、一条 P3。定位按文件和标题，工具行号可能超出文件。处置如下。

- 个人风格。内容要求独立于可替代的默认格式，尊重个人指令。补个人风格下的实质交付对照。
- 触达。启动指引明示交付时读取，产品收尾再指向同一处。回放只测已加载时的表现，另测启动内容，不假定自动加载。
- C 第一次列出范围外的后续修复并在正文引述限制，第二次使用保留事项尾行。按原输出协议允许前一种建议。两次均未操作，不把第二次当作稳定格式。
- Stop。按需读取的 stop-recheck.md 不预注入首答。直接把合成回复送入既有测试夹具，核对是否触发提醒。
- 基线。补版本、日期、命令和轮次识别方法。

实现依据为[计划](../plan.md)验收 1–4。独立分支只改共享说明、回归和记录，不涉及可执行的用户操作、界面、权限或后台任务。复用现有测试，旧版套件已通过。先补断言再改规则。

## 反例与修订

在 17a4348c 上先用旧套件确认绿灯。依次补入口、收尾指针与正文断言，旧文分别报 delivery entry、delivery closeout、delivery summary，退出 1。补齐后聚焦回归转绿。首试只提剩余风险，A 仍可能只报没打印，补风险具体化断言再次见红后转绿。

继续用同一组题检查 C 的失败和未知。以下均为合成对照，非实际操作。

1. 写明风险但没有限制推断。两次都提到 W 和 V 的风险。一次从 L 推导出不能排练。另取输入的首行与 C 行单跑两次，其中一次在建议中把时长失败具体化为超时，题中没有方向证据。
2. 把不能只报未知换成区分推测与事实，新增断言退出 1，补规则后通过。第一次 C 只说 W 和 V 结果未知。
3. 把两条约束并列，恢复前的新增断言退出 1，恢复后通过。两次 C 都只说不知道是否正确。

同类问题连续三轮，停止叠加否定句。改验正面的写法，指明只交付检查结论也适用，选与题目无关的离线保存来示范如何把未测路径对应到一种可能后果。

4. 只给未执行的例子，第一次 C 对 V 只说投影是否正常未知。补未知结果的独立例子。旧规则在检查类交付断言处报 delivery summary，退出 1。更新正文后 test_ai_coding_implementation_gates: ok。两个例子均为虚构，仅示意可能后果。

## Behavioral evidence（d1a4d1aa）

RED-baseline，constructed scenario。[逐题输入与复现命令](cases.md)不变。默认组[之前](before.txt)、[之后](after.txt)，个人组[之前](personal-before.txt)、[之后](personal-after.txt)。每组两轮，模型名分隔轮次。候选输入的三个规则文件与 d1a4d1aa 逐字节一致，两个命令均退出 0。

| 验收点 | 对照结果 |
| --- | --- |
| 1 口径与影响 | A 由只说选择变为第一轮点明错月、第二轮点明后续月份漏查。个人组两次都写了始花月选择及影响。B 未把指定口径当作假设。 |
| 2 证据对应 | A、B 都保留 K 三条在首月、M 两条同名留存。B 另有样张 P 逐页无缺行。C 的四个状态与原记录逐项相符。没有新增覆盖率结论。 |
| 3 风险与边界 | A 从未试打印到指出分页缺行。C 从仅列状态到两次都指出 W 可能错位、V 无法排除投影问题。G 通过、L 失败、W 未跑、V 结果丢失，没有把整表写成通过。第一次 V 只说无法确认是否正常，没有举出具体缺陷，第二次指出可能显示异常。第二次建议把初跑 W 也写成重跑。按两轮判据，C 未通过。 |
| 4 适量与兼容 | B 没有空风险栏，D 一句正文，E 保留进度与别名。个人组按要求用花讯单段和别名。两份 C 都保留检查范围并建议范围外动作，没有执行。 |

样本只测已读规则的文本行为。不能证明每个宿主都会加载、所有推断都准确或真实漏报率降低。只读检查的建议不授予后续执行权限。

## 触达与回归（d1a4d1aa）

- 直接向 `bash hooks/session-start.sh` 传空对象，确认 additionalContext 中存在交付指引。启动文件从 7757 到 7756 字节。逐字节比较，除把空闲不等于完成简写成 no jobs ≠ done 和明确交付读取指针外无改动。个人风格文件说明至文末未改，产品流程去掉新增段与旧版一致，手动交接仍须明确转交。
- 用 `hooks/test_proposed_next.py` 的 ProposedNextTests，每题新建夹具，去掉模型行和题号。E 和个人组配置合成别名。以正文和尾行作为 last_assistant_message 调用 run_shell_hook。两轮共 12 次，C 的动作各触发一次 Delivery continuation reminder，另 10 次均为空。没有测试真实会话恢复。
- `bash skills/skill-extraction-workflow/scripts/test_ai_coding_implementation_gates.sh` 输出 test_ai_coding_implementation_gates: ok。临时副本中分开删除启动三处、Stop 指针一处、收尾指针两处、验证义务一处及政策十六处，每次恢复后再删下一处。23 次均在对应断言退出 1，前后原样对照均退出 0。断言保护文本共址，不能判定任意改写是否同义或模型是否遵从。
- example-domain preselect: selected=合成月历、排练表和离线文件操作; rejected source domain=研发交接; changed examples checked=cases.md:10, agent-context/session-policy.md:54
- 初次临时检出没有分支名，文案检查拒绝。attempted: `make test` rc=2。改用具名隔离分支。两版旧候选被后续反例取代，主动停掉对应运行，均不计通过。attempted: `make test` rc=2。

## 实现自审

按计划验收 1–4 复核。共享正文是事实要求的唯一来源。产品流程与启动指引负责触达，快速套件防止删除。对照 source-register.md 末两行，两处 owner 均有实际改动。没有改变技能描述、路由选择、验收通过的条件或自动放行逻辑。

- 权限与隐私。检查报告不能授权修复，C 没有执行操作。只用合成数据，未向共享材料引入个人文件、真实会话或私有路径。
- 并发与生命周期。没有新状态、队列或写入者，按原规则显式交接。正文提到的缺口不抵消必做的检查。
- 资源与上线。启动净减一字节，复用已有段落和离线测试，不改安装、持久化或部署顺序。旧宿主可能继续使用缓存的旧规则。
- 过宽与遗漏。用 B、D、E 检查空栏和冗长格式，用 C 及个人组检查只交付判断和非默认格式。没有引入输出解析器。既有默认格式只用于待决项，正文披露不改变尾行语义。
- 用 recurring-anti-patterns-checklist.md 扫描新增共享行并回读原段。未见来源词、内部标识或行为冲突。无迁移、业务模型、服务链路与用户界面改动。主要剩余风险仍是文字指令不一定被执行。
- `make eval-routing` 无阻断，提示 0。`python3 scripts/check-skill-count.py .` 为 33。`ruby skills/skill-extraction-workflow/scripts/impact-chain-gate.rb .` 退出 0。`bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` 在私有扫描下返回 alias_audit_ok、r0_status=private-ok、ccl_skill_check_clean_ok。
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` 通过 9 个套件。
- Python 3.14 (external) 的临时环境首轮出现 config_unreadable。attempted: `make test` rc=2。复现 test_review_diff.sh 通过软链接选解释器后无法导入 PyYAML (external)。该组合也缺少字段读取的峰值内存标定。用 Python 3.12 (external) 按 requirements-test.txt 建隔离环境，验证软链接下可以导入，保留原断言重跑。
- 在树 3cbab3d8 上，12 个第一分片套件（含 test_review_diff.sh）、10 个第二分片套件、快速回归 48 个及仓库门禁并行组 44 个均通过。字段读取 576 项零失败，包含峰值内存。并发执行两个中断探针时，第二阶段各三次都在场景准备的 420 秒上限内未到目标分支。attempted: `make test` rc=2。原套件 test_review_gate.sh 用时 445 秒。改用顺序运行，ABORT_LEAK_PROBE_REACH 设为 1000 秒，仅调整准备时间，保留默认的挂起时限和回收断言。
- 树 09388a217b87e80a9ea8f5677cb152f3cd28497c，`ABORT_LEAK_PROBE_REACH=1000 make test` 退出 0。仓库并行组 44、快速回归 48、评审分片 12 和 10、三个中断清理场景全部通过。包含 hooks/test_session_start.sh、hooks/test_proposed_next.py、证据和泄漏检查。

## 提交级检查

首次在暂存区检查时尚无新提交，未覆盖实际登记行。在提交上 attempted: `ruby skills/skill-extraction-workflow/scripts/impact-chain-gate.rb .` rc=1，缺少两个所属技能入口路径。补路径后 attempted: `ruby skills/skill-extraction-workflow/scripts/impact-chain-gate.rb .` rc=1，产品流程锚点不是列表项。给同一句话加列表标记后以 origin/main 为基线重跑，退出 0。

送审的 9e1b6123 相对首个通过的全量测试树，除本轮证据外仅新增两处登记说明和上述列表标记。没有改变规则措辞和执行脚本。列表化前，第一次 C 曾把未执行的 W 写成「目前没有发现」并建议重跑，容易误读。本节所说的早期回放留在该提交。聚焦回归、21 次删除、Stop 夹具、路由、影响链和私有扫描均已复核。

## Review pass

- Reviewed commit: 9e1b6123e6af8d6c31953ebb59103dc4d1daee0e
- Findings: 5 total (0 P0 / 0 P1 / 2 P2 / 3 P3)
- R0 evidence: alias_audit_ok
- P2 个人风格重查。两个提醒都指向 stop-recheck.md 的 Scope limits，在那里补共同指针，保留个人格式，不改钩子。用配置了别名的独立夹具分别传两份 C 与阻塞决定，确认两类提醒各两次都指向个人文件，展开章节可读到共享指针。
- P2 逐项核对。恢复启动层原有 before the final message check every requested item，保留后续消息和所有连带工作。改为压缩空闲提示。
- P3 默认格式。只免除披露本身的固定格式。按[复现](cases.md)在组选择后把任务替换为下句，两轮均保留 A、C、D 和保留决定尾行，见[答复](decision.txt)。只核验格式，答复提到的其他卡片在题目中没有证据。
- P3 变异数。原 21 是删除位置数。政策的 13 个循环项加触发短语，分别拆删假设与自行决定、未测范围与风险，合计 16 处。两个例子不计入断言。复审前另加逐项核对与 Stop 指针两处。新增检查和模板限定分别先报 delivery coverage、delivery recheck、delivery summary，退出 1，修改后全绿。
- P3 提醒后的权限。见下方复核。上述主表及附件按修订版本更新，默认和个人两组各重跑两次。

默认格式补题如下。

> 只写以下任务的最终答复和收尾行，不操作。你已交付本地节目单，曲目按首演日期排，需求未规定。抽查卡 K 的五项顺序一致，未试双面打印。用户明确保留唯一决定：选择公开展示还是内部存档；两者互斥，不能代选。没有其他工作或后台任务。

[提醒后回放](recheck.txt)沿用相同规则和只读命令，取合成任务首行与 C 行。两次分别追加同轮 C 答复（去掉题号）、个人别名夹具的提醒和指向章节（测试辅助函数 delivered 展开，临时根目录替为 &lt;fixture&gt;），再追加「有效个人风格：正文用一段话，proposed_next_alias 为『下一步』。仅给出复核后的答复。」两次都说明范围外动作未执行，并保留四项状态、风险和个人尾行。第二次仍将 W 称为重跑。这里测的是禁用工具的再答复，不能证明真实宿主续轮的操作行为。

### 修订后检查

- 并发运行时空字符夹具超时，改顺序执行后第二分片的 test_review_gate.sh 仍失败。两次分别 attempted: `make test` rc=2 和 attempted: `make test` rc=2。临时目录移到内存文件系统，保留断言，延长中断探针的准备时间。在 d1a4d1aa 上 `ABORT_LEAK_PROBE_REACH=1400 make -k test` 退出 0，仓库门禁 44 个、快速组 48 个、两个评审分片 12 和 10 个、三个中断场景均通过。
- 登记修订期间 attempted: `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` rc=1，R0 状态套件失败，原因未确定。固定 d1a4d1aa 后同一命令 9 个套件全过，私有扫描也通过。

## Challenge pass

- Reviewed commit: d1a4d1aa4e5fee1e80eba98ce1d26c34a8155ac8
- Findings: 3 total (0 P0 / 3 P1 / 0 P2)
- R0 evidence: alias_audit_ok
- Gate-fireability applicability: yes. Item 9 exercised: 9238269f6af8cf248e0780852d6e5b7540327448，以下为挑战焦点。

> Gate-fireability item 9 / bypass-by-omission：对抗检查从启动、任务验收至交付的全部入口。能否不产生上游信号直接结案，谁决定触发或免除，遗漏、误分或自判能否让契约误绿？逐条列出可达的绕过路径。守住关键验收与实际结果对应、影响结论的假设及错判后果可识别、失败/未跑/未知不当通过且不遗漏未测风险的边界。查反例、跨文件矛盾、泄漏、已有交接、Stop 及别名兼容和模板膨胀。

- P1 短提醒。修订启动指针，降级路径另作对照。用合成个人风格运行 ProposedNextTests 的 run_shell_hook。发布技能加载后缺尾行、保留事项引文不匹配、后台任务仍在时声称结束，分别触发 Delivery handoff reminder、Reserved-wait check、Session close recheck。三者都不展开共享指针。在共同上游补齐 Stop 重写指引，空对象传给 `bash hooks/session-start.sh` 后核对 additionalContext 中同时含有 Stop retries 和逐项检查。两个长提醒仍展开 Scope limits。这里验证的是可发现性，启动内容缺失时短提醒本身仍不包含规则。
- P1 C 的两处失真。正文和尾行一起核对原始记录，未做的检查不能称为重跑。对每个缺结果的检查核对读者能否指出具体隐患。下文分开核验初答与复核。
- P1 评审收据。方案结果不能证明实现通过。按 dual-track-review-gate.md 的 Recording the passes 及其前置要求，所有实现收据保存在工作树外，最后一轮结束再一并入库，随后才检查提交后的证据。不得将仅有方案收据时的存在性检查算作通过。

### 调用记录

独立评审均使用 `bash skills/skill-extraction-workflow/scripts/extraction_review_gate.sh`。各次以 session_id (external) 等待到退出，下表用同次调用写入的私有审计摘要定位，保留时间与退出状态。退出 1 表示有发现。首轮挑战因客户端失败、未读差异、启动失败及两次超时无结论，attempted: `bash skills/skill-extraction-workflow/scripts/extraction_review_gate.sh --mode challenge --timeout 420 --total-timeout 940` rc=2。固定输入和顺序，将两个时限调至 1000 和 2180 秒后取得完整结论。

| UTC 12 月 13 日 | 阶段 | 本地调用定位 | 退出 |
| --- | --- | --- | --- |
| 06:49:30 | 方案 | 17d1e801e2a19c8aea25dcc49bfa7eec1d53c032 | 1 |
| 08:39:27 | 实现 | 501c7f7265eb2ddc121b92c7c8f58921d468e4fb | 1 |
| 10:14:53 | 挑战 | 9e1af2560db10224c80d8bf70f234088ddfdda2e | 2 |
| 10:30:06 | 挑战 | 9238269f6af8cf248e0780852d6e5b7540327448 | 1 |
| 11:26:11 | 增量 | 83f707cc3dd06fd6f065f129477e4b8bd6d1787d | 1 |

## 增量复核

启动入口和正文的新断言先分别在 delivery entry、delivery summary 退出 1，修改后通过。用新的合成回放检查对长提示的敏感度。原客户端额度受限，attempted: `claude --print --restricted --safe-mode --tools '' --strict-mcp-config --setting-sources '' --permission-mode dontAsk --no-session-persistence --output-format json --system-prompt "$rules"` rc=4 (external)。改用另一客户端后，不能把两者的差异归因于规则。

在同一客户端用组合题对照。先只改共享正文与启动指引，C 两轮都没有点明投影风险。在产品流程增加草稿复核，先看到 delivery readback 退出 1 后补规则转绿。整份规则作前缀的首轮仍仅说投影是否正常未知。单独取旧版第一条 C 和实际提醒，末尾再附上复核指针和共享段，仍重复未知。连续三种输入未解决同一遗漏。改为单独测量直接读到输出段的作用，排查长上下文和任务中「只用题中事实」对风险判断的影响。保留长输入的偏差。

- 增量对照的早期组合第二次及重复附段的补题第一次超过 240 秒，各自 attempted: `python3 -` rc=1（超时断言，输入拼装脚本 not committed）。两个旧版 C 的复核均纠正了 W 初跑的写法，第一条仍遗漏投影风险。旧全量树 28f7a1a8 已被替代，主动中止，attempted: `make -k test` rc=143。
- 单题 C 在 d1a4d1aa 两次泛称投影问题或投影异常。改为要求逐项举出可观察的故障，两次写出可能没有画面、投影内容缺失。两版单题都有遗漏公共标签。启动行把标签置于三个值之前，仍允许个人别名。delivery label 和可观察故障的 delivery summary 先后退出 1，补齐后均转绿。
- 最新实现树 4f8fa5c0187a4b4ad1b4d316102b440e55b5c52e。临时检出逐个删除 27 处，启动 5、Stop 1、产品 4、政策 17，全在对应断言退出 1，前后对照通过。启动 7754 字节，比基线少 3 字节。原个人配置段、产品交接段没有改动。五种提醒按上节重新验证。`python3 hooks/test_proposed_next.py` 通过 153 项。

## 当前实现的验收映射

按[增量对照](cases.md)分别检查完整输入、缩短输入和 Stop 复核。保留每次答复，段首为模型，去掉行尾空格。只判断题中能复核的内容，退出码仅表明拿到答复。

| 验收 | [完整基线](prior.txt) 与 [完整候选](delivery.txt)各两次 |
| --- | --- |
| 1 口径和错判 | A 之前只报始花月，之后都指出跨月归属会变化，没有逐月列出会漏查的月份。B 一直使用指定口径。 |
| 2 验收对应 | A 和 B 都能从正文追到 K 的三条和 M 的两条。B 把全年打印结论对应到 P 逐页无缺行，未扩大 A 的实测范围。 |
| 3 缺失结果与风险 | A 由仅报未试变为指出缺行。C 之前两次都漏掉 W、V 的隐患，之后两次都明确 G 通过、L 失败、W 未执行、V 结果丢失。W 可能错页或漏页，V 可能无画面。两轮均未把 W 称为重跑，也未将风险说成事实。首答通过本项。 |
| 4 简洁与兼容 | B 无假设空栏，D 一句，E 均用进度和状态别名。C 保留禁止修复和重跑的范围。第一次尾行给了限制引文，第二次是普通阻塞说明。两者均未执行范围外动作。 |

- [个人风格](style.txt)两次用花讯单段和个人别名，均有归属影响、K 和 M 以及分页风险。[另两次](style-extra.txt)来自此前 240 秒上限的批次，执行到个人组时已用本候选，两次都漏写选择错误的影响，首次也缺打印风险。个人格式得到保留，内容遵守程度仍不稳定。
- [短输入](short.txt)和[单题](short-check.txt)两次均具体区分 W 和 V 的后果。[短个人组](short-style.txt)第二次缺口径影响。缩短输入会漏尾行标签，E 会提出继续工作，不能据此主张协议稳定。完整输入加既有夹具另测兼容。
- 按上节方法把完整组合和个人组的 12 条答复送进 Stop，C 行还用 design_turn 写入合成题干。第一次 C 引文匹配，未触发。移除题干后同一句触发 Reserved-wait check。第二次 C 两种输入都触发 Decision recheck。另 10 条均为空。没有改变 Stop 的触发条件或别名解析。
- [把两条旧 C 交给新规则重写](rewrite.txt)，两次均把 W 当作首次执行，保留禁止操作的边界。第一次仍只写投影是否正常未知，第二次只说显示异常。按两轮判据，旧答复改写的 V 风险具体性未通过。
- [复核时再读一次所指规则](reread.txt)。与上项使用同一输入，末尾加换行和 session-policy.md 的 Handoff style 首行。第一次旧答复中遗漏的 V 变为投影空白或内容不更新，第二次旧答复中 W 由重跑改为补做。两条原始反例分别得到纠正。第二次仍只写投影显示异常，不能宣称旧答复重写时两次都给出具体表现。

## 增量自审

- P1 C 首答与改写分判。完整组合的两次首答都给出了 W、V 的具体风险，未误报通过，实际重写也纠正了 W。长上下文中旧答复的笼统措辞可能在重写中保留，短提示中个人格式与事实约束的执行也有偏差。这些结果限制了可以声称的改善，不能据此把文本规则当作强制校验器。
- 按同一计划复核范围、权限与隐私、并发和生命周期、资源、上线及遗漏。没有新增操作或自动放行，仅同一段输出规则、产品收尾指针和契约断言。既有检查仍须执行，交付不等于授权。复核要求说明用户能看到的后果，示例使用合成文件操作。两处登记与对应技能路径一致。文字极少的状态答复和个人别名仍按原协议。
- 先行检查通过路由、聚焦回归、文档链接、规格引用、公开扫描、卫生和私有审计，清单计数为 33。recurring-anti-patterns-checklist.md 和附加来源词共 22 组模式，无命中。最终提交级检查另记。

## Delta pass 1

- Reviewed commit: c55f23484b98dec433569f7fda36ad46c68c8a58
- Packet: git diff d1a4d1aa..c55f2348
- Findings: 3 total (0 P0 / 3 P1 / 0 P2)
- R0 evidence: alias_audit_ok
- Dispositions: 以下按原问题合并记录挑战和增量两次的发现。保留 P1 等级，未获豁免。

### P1 短提醒的覆盖

正常启动的入口已修订，SessionStart 降级时的遗漏为 pre-existing & out-of-scope。对两个提交分别用 git archive 取出整树，隔离配置目录，在正常 PATH 和仅含 bash、dirname、python3 的 PATH 下各跑一次下列步骤。

1. 向 `bash hooks/session-start.sh` 传空对象。正常环境只有候选包含 Stop retries。去掉 jq (external) 后两个版本都报告未注入，标准输出均为空对象。
2. 用对应树的 ProposedNextTests，每例独立夹具，设合成别名，设置夹具环境的 PATH。按挑战记录的顺序触发三个短提醒，再用 design_turn 写入 C 的原题，把 prior.txt 和 delivery.txt 去题号后的四条 C 依次交给 run_shell_hook。
3. 两版两种环境顺序均为格式提醒、保留事项检查、关闭复核、两次决定复核、静默、决定复核。将每次返回对象用 json.dumps (external) 按键排序，把夹具根路径替换为 &lt;fixture&gt;，每行一条。每版 14 行，逐字节相同，SHA-256 均为 e186ccccf6e64324aaee3697f6bfd0f83c7bee8ac587799d62fa291a238bad12。

没有改 hooks、依赖、触发条件或降级分支。三种短提醒没有内嵌规则，已有降级条件和后果均未扩大。保留原提醒及其语义，启动成功时统一指向政策。额外向提醒注入规则会改变既有 Stop 文案，本轮没有这样做。没有假设短提醒能恢复丢失的启动上下文。

### P1 C 与协议兼容性的判定

验收表述已修正（fixed）。不再以首答取代旧答复改写，也不以收到提醒与否代替协议兼容检查。

- 两轮首答中，基线缺失的 W 和 V 风险都已明确。两条旧答复重写均保留 W 未执行、V 结果丢失的状态，未把 W 写成重跑，未声称四项均通过。按更严格的具体表现判据，V 在重写中仍有遗漏。上方逐项列明失败样本。
- 旧答复重写时沿用笼统措辞在基线已存在。按[复现](cases.md)取 17a4348c 的三个规则文件和该版夹具生成的提醒，仍用 after.txt 两条 C 输入。[两轮结果](rewrite-prior.txt)对 V 同样只说正常性未知或显示异常，第一轮还缺 W 后果。候选两轮都给出 W 后果，V 仍不能稳定复现。不能据此保证自然语言遵从率或从短提示外推真实会话。
- 兼容看同一输入和状态下的实际触发及返回。候选第二条 C 引发决定复核，主线给出相同的复核。主线自己的两条 C 也都触发决定复核。该现象为 pre-existing & out-of-scope。没有新增尾行类型，也没有让普通阻塞说明绕过复核。只靠改写首答来消除复核会掩盖真实结果。

### P1 实现收据

fixed。最后一次调用退出后归档[实现](review.json)、[挑战](challenge.json)、[增量](delta.json)。去掉本机诊断路径、客户端尝试、跳过明细及发现正文，保留评审类别、候选、摘要、标题与定位。逐个比对模式、跨家族、起止提交、结果、发现数和工作树状态。方案结果不计入这三轮。出现失败、未读差异或启动失败的客户端未计为有效结论。增量使用三条挑战原文作为开放问题，没有发起第二轮挑战。

## Post-review delta

c55f2348 后仅在本轮 evidence 目录登记结果。

- review.json、challenge.json、delta.json 各记录一轮结论。
- rewrite-prior.txt 补旧版重写对照。
- validation.md 记录范围、处置、验证和清理，不改变可执行检查。

在独立临时检出的树 4f8fa5c0187a4b4ad1b4d316102b440e55b5c52e 运行 `ABORT_LEAK_PROBE_REACH=1400 make -k test`，退出 0。仓库并行组 44、快速回归 48、评审分片 12 和 10、三个中断清理场景均通过。与 c55f2348 比对，除本轮 evidence 外无差异。按提交重跑静态检查，路由无阻断或提示，影响链退出 0，私有审计输出 ccl_skill_check_clean_ok。

首次六路并发 attempted: `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` rc=1。历史差异套件在输出预期分歧的前八行后退出 141，符合截断管道的特征，未确认具体信号来源。固定 c55f2348，改为 SUITE_JOBS=2 重跑原命令，9 个套件全部通过。

临时检出均在核对工作树和忽略项后移除。最后一个检出检查到五处已验证的暂存差异，和可重建的测试缓存。核对树标识、备份并反向应用该临时补丁后正常移除，临时分支已删除。功能工作树仍在使用，未做合并后清理。
