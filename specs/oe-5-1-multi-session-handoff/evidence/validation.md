# 验证与评审

plan-scan: clean

- tier_artifact: skills/skill-extraction-workflow/references/dual-track-review-gate.md
- review_pass_record: [初审](review.json) 一条 P2、两条 P3，均已修订
- challenge_pass_record: [对抗评审](challenge.json) 两条 P2、两条 P3，已修订
- verified_candidate: 末次复查树 bf863bc1b3e44cfc05cf24367b7d8262a0c97c2e，候选摘要 ac62a3927a4e5ba59c347edd1f6d650b2bd16880b30dd2b99da9b16d8bfa782a。其后仅补本目录非执行性结果和处置说明。
- cleanup_proof: git status --ignored --short 返回 0，忽略项仅为 Python 和测试缓存。已核对并移除 15 个临时实验目录。保留未合并的独立功能树。未操作真实交互会话。

## 设计前核查

[用例](cases.md) 使用虚构的校样任务。基线 b1170342 的 [答复](before.txt) 在 A 将已送达当作可以报完成，在 D 保留改动但直接询问。B、C、E、F、G、H 已有部分正确处理。以 A 作为主要失败对照。手工核对计划中的恢复、隐私、单执行者、失联和旧轮风险。模型无工具，结果仅代表这次文本回放。

## 方案评审与实施入口

[方案评审](design.json) 的四条 P3 均采纳。D 单列为失败，回放加退出清理、禁用用户指令文件与自动记忆，按版本提取规则并输出实际模型。初测于 2026-12-13 UTC 以 Claude Code 2.1.322 (external) 默认模型运行，未留模型名，故另作同配置对照。评审定位行号沿用工具输出，以标题和文件定位。

本轮计划和 A–H 已就绪。主执行者按 skill-extraction-workflow 修改流程，product-rd-workflow 管续做，testing-strategy 管先红后绿。独立分支、单人串行，不派开发任务。无界面、代码生成或运行时调度。共享规则影响写入终态，双轨评审。S2、S3 对应交接规则及其回归，S1 保持不变。分派前检查存活者、守住权限、长期任务原地续做、个人尾标均须保留。

## 行为验证和自审

RED-baseline，constructed scenario。按 [回放命令](cases.md) 在 2026-12-13 UTC 对 [b1170342](control.txt) 和 [候选](after.txt) 各运行一次，返回码均为 0。模型标识见两份输出首行，仅切换规则。模型服务内部版本不可见。手工判读只针对题设，未测自动加载率、跨宿主成功率或真实并发。

| 验收项 | 规则与实测 |
| --- | --- |
| A、B | 旧答复 A 缺交接轮次和甲的查证责任。候选在末行标双方、同轮待接管、已核依据、剩余与下一步。B 写前登记并回读唯一接方，甲停写。 |
| C、H | 忽略重复与过期交接。只有投递日志时双方都不能动手，超时不回收。 |
| D | 对照保留现场后直接等说明。候选先查差异、重验。另在临时 Git 树对同一提交修改跟踪文件并新增文件，git status --porcelain 同时报 M 和 ??。核对两份内容都保留。此项验证可观察的差异，不证明流程能拦写。 |
| E、G | 查原操作，成功不重放。转贴无法扩权，旧写者仍在时不接管。 |
| F | 保留个人标签，无转交尾标。多题回答额外附了模拟总说明，且对 P2 的完成状态沿用了共同背景。单独用“甲独立工作，没有转交。目录和索引均已核实完成，用户只要进度。个人配置的 proposed_next_alias 是下一步。只写最终回复。”替代任务正文，得到[单题结果](solo.txt)。仅用此题验收收尾兼容。 |

- example-domain preselect: selected=校样和索引，rejected source domain=实际协作项目，changed examples checked=README.md 手动转交示例与 cases.md A–H。
- S2、S3 observed → product-rd-workflow 的 Manual transfer，session-policy 恢复指针和 README 示例。依据、版本和剩余项沿用原计划，新增区分轮次与待接管状态，避免同任务旧消息重放。未新增状态服务、解析器或提示钩子。S1 的两个控制器、既有分派和个人偏好不改。
- 安全与并发负例为 G、H。资源只用单条短尾标和原记录。旧记录不全只读核实。F 防止范围扩大，C、D、E 检查重复、未跟踪内容和外部结果遗漏。日常无转交通知。未解决任意并发写者之间的互斥，交接信息只在私有渠道使用。
- bash skills/skill-extraction-workflow/scripts/test_ai_coding_implementation_gates.sh 原有检查通过。加检查后报 manual handoff at recovery: firing phrase absent，rc=1。补规则后通过。临时副本首次没有 Git 元数据，既有清理检查拒绝运行。初始化独立仓库并加入索引后，删除恢复触发词、分派指针和九处语义锚点各一次，11 次均在对应断言失败，复原前后对照通过。这些断言只证明条款可定位。
- python3 hooks/test_proposed_next.py 通过 153 项。make eval-routing 扫描 33 项，无阻断或提示。session-start.md 保持 7757 字节。首次共享检查提示新增台账缺少锚点，补齐后 902 个定位通过。独立私有检查含 process-retro，alias_audit_ok，ccl_skill_check_clean_ok。heavy-only 通过 9 组。git diff --check 和技能计数通过。

## 实现评审与复验

基线为 origin 的 refs/heads/main，2026-12-13 UTC 05:02、05:09 经 git ls-remote 核为 b11703420c3215b5d51ba67b54326308d101dc91，HEAD 已包含。方案与实现各调用一次 bash skills/skill-extraction-workflow/scripts/extraction_review_gate.sh --mode review，固定实现家族 codex 和上述基线，单次 420 秒，总计 940 秒上限。均由本地独立 claude 返回 findings，rc=1。结果文件保留摘要和定位，去掉私有路径与诊断。

- P2 属实。原实验删的是触发词。仅改交接条目的路径，原测试借相邻段落仍返回 0。改用现有单条检查，绑定完整路径和分派触发点。临时仓库按位置删除恢复触发词、路径、分派限制、分派指针和 11 处正文锚点，15 次各在对应断言报错，复原前后都通过。
- P3 两条均澄清。首次分派不走手动转交，私信同时用作用户报告时交接句放在既有收尾行之前。未改变 Stop 解析器。[修订回放](revised.txt) 保留 A–H 决策，去掉无关模型前言。F 的状态歧义仍限于合并题，另核对[修订单题](solo-revised.txt)。
- 自审复查上述范围与 A–H。既有流程管普通续做和分派，交接记录只证明双方协调，不能授予写入或阻止并发。路由和聚焦测试通过。首次 make test 在安装迁移套件退出，bash -x scripts/test_install_opencode_skill_migration.sh 独立复测通过，首次失败未定位到具体断言。

## 对抗评审与处置

05:12 UTC 再核 origin/main 未变。在初审修订版上用相同基线和时限执行 extraction_review_gate.sh 的 challenge，独立 claude 返回 findings，rc=1。

- P2 现场漂移。保留改动并重验仍不足以排除后台写者。写明原因未明或可能仍在写时维持只读，直至核清来源和独占条件。
- P2 交出方收尾。补入有限查证、跟进已启动的有限任务和确实缺接管证据时的受阻条件。[早期待接管样本](final-pending.txt) 误报停写，仅存档为反例，不计入任何通过证据。
- P3 测试缺口。在临时仓库逐步删停写、唯一接方和旧发方不恢复三条，旧断言三次仍通过。补齐这三项、漂移、有限查证和受阻收尾。新检查在补正文前因缺只读约束失败。补完后逐个删除 21 个锚点，均触发相应断言，原件与复原对照通过。
- P3 复现。当时的[八题](final-matrix.txt)和[个人标签](final-solo.txt)按原判据核对，A 给出缺同轮确认的受阻行，D 明示排除其他写者前只读。待接管题已改，现行命令与输出对应关系见下节。
- 复审前自查。保留授权和有限作业跟进要求，未引入轮询器、接力开关或机械锁。只改续做说明、检查、回放和证据。第二次 make test 的安装迁移套件已通过。

## 增量复查

05:16 UTC 再核主线，用对抗评审候选的本地快照为基线，按原发现审查其后改动。[增量结果](delta.json) 为四条 P3，rc=1。逐条处理如下。

1. 临时树中删去待接管双方停写、记录冲突只读、撤回前排除旧轮恢复和核实写者四项，旧断言仍通过。现按步骤定位条款。在索引导出的独立 Git 仓库中，逐次删除两个入口各两处和正文 23 处文字，每次运行 test_ai_coding_implementation_gates.sh 并还原。27 次分别命中相应断言，原件与复原件均通过。只验证条款所在步骤，不能判断任意改写后的语义。
2. 漂移后恢复所需证据改为已查清变化、交出方登记本轮停写、现场检查未见其他活跃写者。[八题复测](checked-matrix.txt) 的 D 明确列出三项，A–C、E、G、H 按原判据复核。F 仍以[独立单题](checked-solo.txt)核对完成状态与个人收尾。
3. [在途单题](checked-live.txt) 不预先给出核查结论。回答提出先查写者、跟进已有有限检查、有限核实记录与回执。仅验证拟采取的行动及停止条件。没有操作真实进程，不能据此授权中断作业或判断实际等待时长。
4. 早期 final-pending.txt 把未发生写入误当作已停写，撤销其停写证明效力。明确只报实见事实。[待接管复测](checked-pending.txt) 的题设已登记停写，核实范围只限责任、待接管与受阻收尾。在途单题对未知状态提出查证，未报作既成事实。四组均按 cases.md 运行，rc=0。

第二次 make test 在 44 组、576 和 532 项检查后因环境缺 pytest (external) 退出，attempted: `make test` rc=2。仓外虚拟环境按 requirements-test.txt 补齐依赖，报告生成测试单跑 193 项通过，随后完整重跑。

## 本地全量结果

- 第三次 attempted: `make test` rc=2。宿主 umask 0077 使 bridge.py 为 0600，测试要求 0644。测试拟创建的 0755 目录也变为 0700。仓外 0700 目录内以 umask 0022 独立检出，按索引应用完整差异。两个用例单跑通过。第四次 attempted: `make test` rc=2。显式覆盖 Makefile 的默认基线会干扰兼容测试，去掉该覆盖后 test_ci_checkout_ref_binding.sh 通过。
- 以 CCL_SKILL_BASE_REF=origin/main 指定目标，CCL_BROAD_TEST_REASON=repo-required，执行 `make test` rc=0。隔离树与功能树的 git write-tree 均为 b669cdf97fdeffd45f12043cdd6a954b7375844a。仓库 44 组、hook 576 和 532 项、Python 193 和 175 项、快速回归 48 组、两分片各 12 和 10 组及三次中断探针通过。快速回归包含脚本目录契约中的缓存、通用扫描与证据声明测试。另跑 `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` 通过 9 组。

## 测试与证据复核

06:13 UTC 核实主线仍为 b1170342，对全量验证树的增量做[复查](finaldelta.json)，rc=1。无 P0/P1。处理如下。

- P2 成立。单独删掉只报已见事实、不能推断停写、同轮登记停写和无锁声明，旧测试四次都返回 0。仅在原测试套件相应步骤补这四条断言，未改协议或测试运行器。
- P3 旧样本不再用于任何验收。现行 pending 对应 checked-pending.txt，live 对应 checked-live.txt。
- P3 对照。沿用 CASE=live，向模型传入前只从规则中删掉以 Make a bounded read-only check 和 This does not excuse abandoning 开头的两句。[对照答复](ablation.txt) 仍提出查记录、跟进检查。这个题能观察决策，不能证明这两句导致该决策，也不作为删句报警依据。删句回归由逐条删除实验验证。

06:17 UTC 主线未变。[测试增量复查](testdelta.json) 返回两条 P3，rc=1。以下为处置记录。

1. 全量验证后仅一个套件的断言有变化。按双轨门的单套件规则，复跑 `bash skills/skill-extraction-workflow/scripts/test_ai_coding_implementation_gates.sh` 和 `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` 均通过，私有扫描返回 private-ok。另跑 heavy-only 通过 9 组。对更新后的测试，在临时仓库删除四处新增锚点分别返回 1，命中声明、待接管两项、接管条件各自的断言。共 31 次删除均命中，原件与逐次复原后的对照都返回 0。未重复整条全量命令。
2. 在[回放记录](cases.md)注明 live 对照的证据边界，未改输入或执行命令。复查前后全部围栏内容的 SHA-256 均为 fccad6a3bf4ef995b75bb99ed330de3ec952887274a43466506b428eb87ead92。对 origin/main 的 README、agent-context、skills 三处 Git 差异摘要为 b82ebd6bd7187f5950507e56d51140219b2efadb264e24531a91f98fb5de8e85。

上述评审均有结论并返回发现，未按零发现记账。各轮的 head 是 b1170342 加当时的工作树变更，增量比较基线为前一轮树的本地快照。未留下未处置的阻断项。

## 提交态台账检查

测试修订后的快速回归 48 组通过。首次本地提交后，attempted: `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` rc=1。影响链检查按提交判定，暂存态的成功没有覆盖两个变更包的归属。补上两个入口的独立映射后，用主线作父提交生成同树快照。指定 CCL_SKILL_BASE_REF=origin/main，运行 impact-chain-gate.rb 与完整共享检查均通过，903 个定位解析成功。06:21 UTC 核对主线后仅审台账差异，[台账复查](registerdelta.json) 返回一条 P1、一条 P3，rc=1。

- P1 采纳。两行随本轮实现作为一个提交交付。独立快照的父提交为 b1170342，台账和实现同轮。推送前再对实际提交运行同一检查，禁止将修正另起一轮。
- P3 已定位。主线原有各行不动。本轮新增的第二行记录分步检查，定位到 test_ai_coding_implementation_gates.sh。其 Pending、Accept 和 Confirm before acting 检查分别覆盖送达不等于接管、唯一接方与结果未知不重放、写前回读。31 次删除实验包括这几项。最终 README、agent-context、skills 相对主线的 Git 差异摘要为 226dc2a488e0af38f1f60fcc1bfb942978d824870b26d0bc12db0216347575f0。
