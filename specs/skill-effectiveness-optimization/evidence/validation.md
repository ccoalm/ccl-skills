# S1 验证记录

## 路由与展示

最终措辞在题库上与改前同分：516/519。宿主列表里最短的说明从 9 个字符升到 86 个。做法和逐题结果见 `routing-bank.md`。

## 先失败、后通过

- 总量检查：新增用例在改脚本前失败，报缺少 `skill_listing_chars_head`；实现后 `test_check_ccl_size_budget.sh` 通过。
- 撞词检查：新增用例在改脚本前失败，两个技能用同一句开头却没有报出；实现后 `test_eval_routing_prose_target.sh` 通过。
- 故意改坏总量检查，下面五种都让用例失败，未改动的对照通过：
  - 按字节计数
  - 上限放宽 1
  - 总量没变也拦
  - 缺少基线时放行
  - 只读说明的第一行

原有用例 f1 用 6,000 个词的说明来证明元数据不占正文字数，会触发新的总量检查。这些词改放到另一个元数据字段；把元数据算进正文后，该用例仍会失败。

## 移出说明的规则

说明改短后，四条分工在技能文件里完全搜不到，已补进正文：

- `multi-perspective-research`：另装的深度调研技能只能当检索工具
- `multi-perspective-research`：查根因转 `defect-diagnosis`，复盘转 `skill-extraction-workflow`
- `agents-file-coverage-gate`：智能体的工具调用格式转 `llm-inference-integration`
- `tighten-doc`：发布文档的内容转 `release-doc-writer`

## 评审发现的处理

方案评审的 10 条都已采纳，处理结果写在 `plan.md`。

实现评审由 Codex 完成，共 11 条 P2、3 条 P3：

| 发现 | 处理 |
| --- | --- |
| 没有对应语言技能时的服务边界、重新开发类触发词、单独咨询 Claude、pentest review 丢失 | 已恢复到说明 |
| 三个技能的去向丢失 | 已补进正文，见上一节 |
| 撞词检查：Skip 段以外指向不存在的技能时不报；Skip 段的列举被当成触发词；没有引号的 Use when 会关掉检查 | 先补失败用例，再修复 |
| 前 100 字一组的目录指纹对不上 | 原因是截断处的末尾空格，已写进 `routing-bank.md` |
| 方案里有三处说法超出证据 | 已改正 |
