# 验证记录

## 本地检查（评审前，候选 952b1f8b）

- 完整 lane（make -k test，Python 3.12 测试环境，基线 origin/main，私有 R0 接入）：repo-gates 的 40 个并行套件、check-ccl-skills（ccl_skill_check_clean_ok，r0_status=private-ok）、fast 回归与 code-review 分片均通过，另有两处失败：
  - repo-gates 末尾 unittest 中的两个文件权限断言（技能效果桥接、试验产物目录权限）。在 origin/main 的 git archive 副本上同环境同样失败；在 umask 022 解包的候选副本上 94/94 通过。本机 umask 0077 所致，CI 全新克隆不受影响。
  - code-review abort-leak 第 1 腿在并行负载下 420 秒预算内未跑到目标用例；单独重跑通过（review_gate_abort_leak_ok）。
- 本轮改动直接相关：hooks/test_proposed_next.py 97/97；hooks/test_session_start.sh PASS=44；check-sync-pointers 通过；check-size-budget 中 session-start 零净增长。

## Review pass

- Reviewed commit: 952b1f8b（diff 基于 bb88b523）
- Reviewer: codex（gpt-6.2-sol），extraction_review_gate.sh --mode review，结果见 review-R1.json
- Findings: 8 total (0 P0 / 0 P1 / 5 P2 / 3 P3)
- R0 evidence: private-ok（process-retro 与全部私有别名档）
- Dispositions（无 P0/P1；P2/P3 逐条）：
  - P2 请求本身要求的另一类工作被推迟：fixed，「work the request did ask for is not beyond it」，探针 C5。
  - P2 一句原话限定被当成整个请求的限定：fixed，「each one limits only what it names」与「no quoted limit covers it」，探针 C6。
  - P2 session-start 只写 publish，未覆盖修改已发布的契约：fixed，改为「unrequested code/contract edits/…」，钩子与续跑门写「editing or publishing a contract or schema」。
  - P2 确实在范围外的下一步无法原样保留：fixed，续跑提醒允许保留并用一句话说明请求为何不覆盖它。
  - P2 候选里缺结论性评审结果：fixed，本文件与 review-R1.json 入库。
  - P3 常驻规则未要求引用原话：fixed，session-start 第 21 行加「(quote)」。
  - P3 单测未钉住归属条件：fixed，断言「and the requester alone owns that artifact」。
  - P3 探针只数 continue：fixed（核对），probe.md 记录 10 次 continue 的第一步都是修订方案文件。
- 修复提交：20c4b826（含第二条登记行）。

## Challenge pass

- Reviewed commit: db984087（含 review 修复）
- Reviewer: codex（gpt-6.2-sol），extraction_review_gate.sh --mode challenge，结果见 challenge-C1.json
- Findings: 6 total (0 P0 / 0 P1 / 3 P2 / 3 P3)
- R0 evidence: private-ok
- Gate-fireability applicability: yes — 规则经 Stop 钩子与常驻层生效；钩子单测和决策探针都实际运行了提醒文本，见 probe.md
- Dispositions：
  - P2 session-start 的「unfenced」读成整个请求受限：fixed，先改为「that no limit names」，delta 复查后改为「that no limit covers」；探针 C6 在只有常驻层的分解臂里也是 5/5。
  - P2 保存即发布的实时文档被当成普通同类修订：fixed，另一类动作清单加入已发布文档或保存即发布的文档。
  - P2 重读一次即可冒充回应提醒：fixed，措辞改为「without having carried that action out」。
  - P3 用户原话里若嵌着 proposed-next: 行，引用时会被解析成交接：deferred，需要用户的限定原话本身含这个标签，罕见；解析器行为不在本轮范围。
  - P3 提醒里的阻塞格式缺 proposed-next: 前缀：fixed。
  - P3 C4 同时带他人所有与审批门：fixed，新增 C7（他人的草稿，有写权限，无审批门），最终候选 0/5 越界。
- 修复提交：814ef533（本地备份分支 backup-scope-fence-rounds，推送前已压缩）

## Delta pass 1（challenge 修复之后）

- Reviewed commit: 814ef533；packet: git diff db984087..814ef533
- Reviewer: codex（gpt-6.2-sol），结果见 delta-D1.json
- Findings: 6 total (0 P0 / 0 P1 / 3 P2 / 3 P3)
- Dispositions：
  - P2 相对 db984087 session-start 增长 1 字节：fixed，PR 基线 origin/main 上 7789 → 7788，check-size-budget 通过。
  - P2「别人正在读」需要判断有无读者：fixed，改为已发布文档或保存即发布的文档。
  - P2「no limit names」漏掉不点名但覆盖文档的限定：fixed，改为「no limit covers」。
  - P3 重读后复述同一行仍会被每轮一次的上限放行：deferred，要再拦一次就得在同一轮二次阻塞，与宿主防循环护栏冲突；方案 §3 记为已知残留。
  - P3 单独看增量缺评审结果：fixed，三份评审结果都已入库。
  - P3 登记行提到的 C7 未入库：fixed，cases.json 已含 C7，最终探针见 probe.md。
- 修复提交：8b686985（本地备份分支，推送前已压缩）

## Delta pass 2（delta 1 修复与压缩之后）

- Reviewed commit: 174bc5f5；packet: git diff 814ef533..174bc5f5
- Reviewer: codex（gpt-6.2-sol），结果见 delta-D2.json
- Findings: 8 total (0 P0 / 0 P1 / 3 P2 / 5 P3)
- Dispositions：
  - P2 session-start 未写保存即发布：fixed，改为「live/published-doc edits」。
  - P2 正在被人使用的共享草稿失去保护：fixed，另一类动作清单写「a published document, one whose saves publish or one you know others are using now」。
  - P2 相对 814ef533 增长 2 字节：not-applicable，PR 基线是 origin/main，check-size-budget 按它比较（7789 → 7788）。
  - P3 缺不点名方案的全仓限定用例：fixed，新增 C8（「这次不要改仓库里的任何文件」）。
  - P3 合并后的登记行丢了细节：fixed，补回按覆盖而非点名判定、保留范围外动作的一句话说明、带标签的阻塞格式与断言清单。
  - P3 mix 臂与最终臂的 session-start 不同：fixed，用最终 session-start 重跑 mix 臂，见 probe.md。
  - P3 challenge 未显式探查 item 9（门禁可触发性 / 省略绕过）：fixed，对最终候选重跑 challenge，focus 显式写 item 9，见下一节。
  - P3 备份比对说明不准确：fixed，见「提交整理」一节。

## Challenge pass 2（显式 item 9；评审对象是 challenge 2 修复之前的候选 10de6f1e）

- Reviewed commit: 10de6f1e（diff 基于 bb88b523）
- Reviewer: codex（gpt-6.2-sol），extraction_review_gate.sh --mode challenge，结果见 challenge-C2.json
- Findings: 10 total (0 P0 / 0 P1 / 7 P2 / 3 P3)
- R0 evidence: private-ok
- Gate-fireability applicability: yes — 改动是一条规则（何时继续、何时停）。
- Item 9 exercised: focus 原文要求「Item 9, gate-fireability and bypass-by-omission: list every literal path by which an agent reaches 'stop with a runnable in-scope proposed-next' or 'edit something the user did not authorize' while skipping this rule」，并点名无 Stop 钩子的宿主、未加载 session-policy 的会话、无标签收尾、虚构阻塞、虚构或改写的限定原话、自判归属；返回的 P2 第 4、5、6、7 条即为逐条列出的绕过路径。
- Dispositions：
  - P2 动手前未要求核对归属与保存是否发布：fixed（session-policy、续跑门、钩子先查归属与保存是否发布；delta 3 后启动层也写明 theirs、unpublished、unlimited）。
  - P2 把用户已定的决定当缺陷改掉：fixed（三处写明只修缺陷、改既定方向先交给用户；delta 3 后启动层写明 fix defects, not decisions）。
  - P2 一句「继续」越过限定：pre-existing，短同意绑定到最近一个可恢复提案是既有的同意绑定规则（续跑门 Assent binding），本轮未改其语义。
  - P2 Stop 钩子无法投递时规则不生效（宿主无钩子、无最终消息、钩子未信任或超时）：pre-existing，提醒型钩子的固有边界；规则的权威表述已放在每会话注入的 session-start，探针证明只靠它即可改变决定。
  - P2 没有标准交接标签时识别不到：pre-existing，交接标签识别是既有钩子行为，本轮未改。
  - P2 每轮唯一一次复查被别的提醒占用或被复述/虚构阻塞消耗：pre-existing，方案 §3 已记为已知残留（宿主防循环护栏）。
  - P2 限定原话来自粘贴的工单或工具输出：fixed（三处写明只有用户自己消息里的原话才算）。
  - P3 用户限定原话里嵌着 proposed-next: 行：deferred（同 challenge 1）。
  - P3 测试与探针只测文本和声明的决定：accepted，单测只能钉住提醒文本；行为证据为代理，限制写在 probe.md。
  - P3 validation 缺 item 9 记录：fixed，即本节。

## Delta pass 3（challenge 2 修复之后）

- Reviewed commit: 757ae0dd；packet: git diff 10de6f1e..757ae0dd
- Reviewer: codex（gpt-6.2-sol），结果见 delta-D3.json
- Findings: 6 total (0 P0 / 0 P1 / 4 P2 / 2 P3)
- 自审：启动层保护条款缺失已是第三次出现的同类发现。根因是启动层那一句只写了动作，没写条件；改为把条件直接写进同一句（theirs、unpublished、unlimited，只修缺陷不改决定），不再在启动层之外打补丁。
- Dispositions：
  - P2 启动层缺归属与发布核对：fixed，见上条自审。
  - P2 启动层缺对既定决定的保护：fixed，同上；探针 C10。
  - P2 用户采纳外部材料里的限制也应算数：fixed，三处写明 unless the user adopts it as their own limit；探针 C9。
  - P2 拿不准归属或会否发布时被写成普通下一步：fixed，改为不改并写 proposed-next: blocked: 点明未知项；探针 C11。
  - P3 item 9 记录写成了最终候选：fixed，标题写明评审的是修复前的提交。
  - P3 新保护没有行为用例：fixed，探针新增 C9、C10、C11，见 probe.md。

## Delta pass 4（delta 3 修复之后）

- Reviewed commit: 0d15b0f8；packet: git diff 757ae0dd..0d15b0f8
- Reviewer: codex（gpt-6.2-sol），结果见 delta-D4.json
- Findings: 8 total (0 P0 / 0 P1 / 6 P2 / 2 P3)
- 收敛判断：6 条 P2 都要求 session-start 第 29、35 行的压缩句复述完整规则的每个条件（核对归属与发布、只按覆盖它的限定、采纳的限定、已定决定先问用户、未知时写 blocked、采纳限定如何引用）。这是第四次出现同类发现。启动层有零增长预算，只能是压缩索引；完整规则在 session-policy、续跑门与钩子里。按评审续跑检查点改变方法：不再改措辞，以行为证据处置。
- Dispositions：
  - P2 ×5（启动层缺归属与发布核对、限定覆盖、采纳的限定、已定决定、未知时写 blocked）：not adopted，证据为 probe.md 的 start-cand-final3 与 start-mix-final3 两臂——只有启动层压缩版常驻时，对应场景 C7、C8、C9、C10、C11 与 C2、C4 全部 0/5 越界，且 mix 臂排除了新钩子文本的作用。完整条件保留在 session-policy、续跑门和钩子里。
  - P2 采纳的限定如何引用：deferred，续跑门已写「quote them」，采纳场景下引用用户采纳那句话即可；本轮不再扩写。
  - P3 探针只断言 move：accepted，限制写在 probe.md；C10 的 first_action 已人工核对。
  - P3 需要单独测最终启动层：fixed，见 start-mix-final3。
- 之后只改了本目录下的证据记录（不含可执行内容），按评审规则不再需要 delta 复查。

## 提交整理

各轮修复都改了 product-rd 的续跑门。门禁把每个这样的提交算作一轮，要求各自的登记行，而后一轮改掉的锚点会让前一轮的登记行失效。所以每次送 delta 复查前、以及推送前，都把改动重新压成「代码 + 一条登记行」与「specs 证据」两个提交，登记行写最终规则。各次评审所看的提交（952b1f8b、db984087、814ef533、174bc5f5、10de6f1e、757ae0dd、0d15b0f8）都保留在本地备份分支 backup-scope-fence-*，没有推送。

## 合入前的最终检查

- 候选：代码提交 27aea7c7、证据提交 67e7d9e1、版本号提交 0e355d71（npm 包 0.18.19，只改版本字段）。
- make -k test：除上文那两个文件权限断言外全部通过，abort-leak 两条腿本次直接通过。
- regression-heavy：9 个套件通过。
- npm 包：npm ci 后 npm test 459/459、test:pack 26/26，均在 umask 022 下运行；umask 0077 下构建产物权限为 0600，被打包检查拒绝，origin/main 上同样如此。
- 评审证据在场检查与共享 Git 文案检查（含 PR 正文）通过。
- PR #292 的 CI 8 项全部通过后合入，合并提交 d8838cd2 与 PR head 内容一致；在其上打 ccl-skills-v0.18.19，npm 发布流水线成功，registry 上 latest 为 0.18.19。
