#!/usr/bin/env ruby
# frozen_string_literal: true

require "digest"
require "json"
require "ripper"

# `Ripper.sexp` omits positions from tokenless statement nodes such as
# `return0` and `zsuper`. Append an inert location child to every semantic parser
# node so dead-subtree line collection also covers those statements without
# changing the event's existing child indexes.
class PositionedRubySexpBuilder < Ripper::SexpBuilderPP
  Ripper::PARSER_EVENTS.each do |event|
    define_method("on_#{event}") do |*arguments|
      node = super(*arguments)
      if node.is_a?(Array) && node[0].is_a?(Symbol) && !node[0].to_s.start_with?("@")
        node << [:@__location, "", [lineno, column]]
      end
      node
    end
  end
end

#
# Register firing-path RESOLUTION gate: every `firing-path:` locator recorded in
# `references/source-register.md` must still resolve, for the WHOLE ledger — not
# only for rows added in the current diff.
#
# Why this exists as a separate gate from impact-chain-gate.rb: that gate is
# diff-scoped by design (it adjudicates whether an ADDED row earns its landing),
# so a historical row is validated exactly once, at the commit that wrote it.
# Nothing re-checks it afterwards. The ledger is append-only while the prose it
# anchors into is living text, so any later edit that MOVES or REWORDS an
# anchored sentence silently voids that row's firing evidence: the row keeps
# asserting a mechanical firing path that no longer exists, and every gate stays
# green because no gate looks. Observed shape: an entrypoint-slimming change
# relocated an anchored rule out of a `SKILL.md` into a reference and reworded it
# in the same commit; the full checker passed, and the break was found only by a
# human reading the register by hand.
#
# Contract: exits 1 and names every unresolved locator; exits 0 when all resolve.
# Invoked by check-ccl-skills.sh with the target repo root as ARGV[0].
#
# Locator forms accepted (mirroring the impact-chain gate's vocabulary):
#   command:<repo-relative path>          -> must exist and be executable
#   file:<repo-relative path>#<anchor>    -> file must exist and carry the anchor
#   file:<path>.rb#line-sha256:<hex>       -> a trimmed Ruby code line must hash to hex
#
# An anchor resolves EITHER as literal text in the file (the convention the
# impact-chain gate enforces on added rows) OR as a GitHub-style heading slug
# naming a real heading. The slug form is accepted because the ledger is
# append-only: a historical row that spelled its anchor as `#some-heading-slug`
# cannot be rewritten to the literal form, and the section it names genuinely
# exists, so failing it would be a false red with no legal repair.
#
# One declaration may carry several comma-separated locators; each is resolved
# independently. The split is on a comma that INTRODUCES another locator
# (`,` followed by `file:`/`command:`), never on every comma: literal anchors are
# natural-language rule text and three in this ledger already contain a comma
# ("...before landing it, not after challenge rounds"). Splitting naively would
# validate only the fragment before the comma, so deleting the rest of the
# anchored sentence would still pass — a false negative in exactly the direction
# this gate exists to close.
#
# `line-sha256:` is intentionally exact-line rather than substring evidence. It
# is for Ruby guard implementation lines where replacing executable-looking text
# with a comment must not preserve the locator. The digest is SHA-256 over
# `line.strip` bytes and may group its lowercase hex in four-character chunks
# with hyphens; whitespace-only reindentation is allowed, while commenting,
# rewording, or deleting the line turns the whole-ledger gate red. The matching
# line must also carry at least one Ripper token outside whitespace, comments,
# embedded docs, and heredoc/string content, and it must not sit in a statically
# unreachable branch or an uncalled lambda body. Other target languages fail
# closed until they have an equivalent classifier.

root = ARGV.fetch(0) { abort "usage: register-firing-path-resolution.rb <repo-root>" }

REGISTER = "skills/skill-extraction-workflow/references/source-register.md"

register_path = File.join(root, REGISTER)
unless File.file?(register_path)
  warn "register_firing_path_gate_failed: #{REGISTER} not found under #{root}"
  exit 1
end

# Reviewed waivers cover the immutable historical rows whose locator was retired
# by an explicit superseding round. The digest table below binds each waiver to
# those exact rows (one digest, or an array when several rows cited the retired
# locator); a new row cannot inherit it by reusing the locator.
EXEMPT = {
  "file:hooks/host-input.py#whole quote must have this form" =>
    "The rule was taken back before a release, because it also dropped useful reminders; a later row supersedes this one",
  "command:scripts/check-spec-references.py" =>
    "Plans and records left the repository, and this check only compared their citations with the files; scripts/check-plugin-limits.py now refuses a file in specs/",
  "command:scripts/test_check_spec_references.py" =>
    "Plans and records left the repository, and this check only compared their citations with the files; scripts/check-plugin-limits.py now refuses a file in specs/",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#c3_regrade_contract_tests_pending_dirty_owners" =>
    "Plans and records left the repository, and this test lay among them; it stays in the Git history up to the tag ccl-skills-v0.28.0",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#CANONICAL_FILE_SHA256" =>
    "Plans and records left the repository, and this test lay among them; it stays in the Git history up to the tag ccl-skills-v0.28.0",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#C3_EVIDENCE_JSON_PREFIXES" =>
    "Plans and records left the repository, and this test lay among them; it stays in the Git history up to the tag ccl-skills-v0.28.0",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#C3_CONTROL_WORKTREE_PATHS" =>
    "Plans and records left the repository, and this test lay among them; it stays in the Git history up to the tag ccl-skills-v0.28.0",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#make_test_candidate_invocation?" =>
    "Plans and records left the repository, and this test lay among them; it stays in the Git history up to the tag ccl-skills-v0.28.0",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#effective_c3_invocations" =>
    "Plans and records left the repository, and this test lay among them; it stays in the Git history up to the tag ccl-skills-v0.28.0",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#line-sha256:5172-b00d-c562-745a-83e9-d49b-2881-464c-cc65-0836-8782-6c54-1ccb-5466-124d-40d0" =>
    "Plans and records left the repository, and this test lay among them; it stays in the Git history up to the tag ccl-skills-v0.28.0",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#line-sha256:7f8e-93c0-5652-31f3-d4c0-f1cf-8f70-399e-11c9-512c-10a6-20ac-14ac-f9f4-e533-9c51" =>
    "Plans and records left the repository, and this test lay among them; it stays in the Git history up to the tag ccl-skills-v0.28.0",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#line-sha256:cfb5-50a0-c72b-db21-0fd8-16db-4798-7e01-57bd-07ad-497a-f268-ab70-c06a-a7b0-9ae0" =>
    "Plans and records left the repository, and this test lay among them; it stays in the Git history up to the tag ccl-skills-v0.28.0",
  "command:skills/skill-extraction-workflow/scripts/test_obligation_ledger_repo_audit.sh" =>
    "Records left the repository, so nothing remains for this audit to read; test_obligation_ledger.sh still tests obligation-ledger.py itself",
  "command:skills/skill-extraction-workflow/scripts/test_check_review_evidence_present.sh" =>
    "Review results and evidence records are no longer committed, and this check read nothing else; reviews themselves are still required",
  "command:skills/skill-extraction-workflow/scripts/test_check_evidence_claims.sh" =>
    "Review results and evidence records are no longer committed, and this check read nothing else; reviews themselves are still required",
  "command:skills/skill-extraction-workflow/scripts/check_review_evidence_present.py" =>
    "Review results and evidence records are no longer committed, and this check read nothing else; reviews themselves are still required",
  "file:skills/test-artifact-management/SKILL.md#but it is optional and must not trigger creation" =>
    "The external table, its commands and the CI templates are gone. The row added with the HTML report (specs/html-test-report/evidence/validation.md) says what took their place",
  "file:skills/test-artifact-management/references/update-lifecycle.md#do not run concurrent uncoordinated RMW updaters against the same record" =>
    "The external table, its commands and the CI templates are gone. The row added with the HTML report (specs/html-test-report/evidence/validation.md) says what took their place",
  "file:skills/test-artifact-management/references/ci_templates/README.md#Never install `@larksuiteoapi/lark-cli`" =>
    "The external table, its commands and the CI templates are gone. The row added with the HTML report (specs/html-test-report/evidence/validation.md) says what took their place",
  "file:skills/test-artifact-management/references/ci_templates/README.md#projects with different Feishu apps must not share a CI machine, unless each has its own user account there" =>
    "The external table, its commands and the CI templates are gone. The row added with the HTML report (specs/html-test-report/evidence/validation.md) says what took their place",
  "file:skills/test-artifact-management/references/update-lifecycle.md#the pre-check of a batch update must reject a direct write to the `信息流转` field" =>
    "The external table, its commands and the CI templates are gone. The row added with the HTML report (specs/html-test-report/evidence/validation.md) says what took their place",
  "file:skills/test-artifact-management/references/update-lifecycle.md#**stop and fix the source record first**" =>
    "The page was rewritten for a case file in Git. The row added with the HTML report (specs/html-test-report/evidence/validation.md) cites the sentence that now holds this rule",
  "file:skills/test-artifact-management/references/update-lifecycle.md#stop and assign the work by hand or give it all to one worker, and do not continue on the strength of a read-back" =>
    "The page was rewritten for a case file in Git. The row added with the HTML report (specs/html-test-report/evidence/validation.md) cites the sentence that now holds this rule",
  "file:skills/test-artifact-management/references/update-lifecycle.md#It must record the suite as missing, as an infrastructure failure, and keep the existing `last-run.json` baseline" =>
    "The page was rewritten for a case file in Git. The row added with the HTML report (specs/html-test-report/evidence/validation.md) cites the sentence that now holds this rule",
  "file:skills/test-artifact-management/references/update-lifecycle.md#It must not overwrite the complete snapshot, in minimal mode just as in full Bitable mode" =>
    "The page was rewritten for a case file in Git. The row added with the HTML report (specs/html-test-report/evidence/validation.md) cites the sentence that now holds this rule",
  "file:skills/test-artifact-management/references/update-lifecycle.md#it must not count as a missing gate suite or stop the remaining valid gate suites from updating the snapshot" =>
    "The page was rewritten for a case file in Git. The row added with the HTML report (specs/html-test-report/evidence/validation.md) cites the sentence that now holds this rule",
  "file:skills/skill-extraction-workflow/references/harness-patterns-and-eval.md#可执行落点在 llm-inference-integration" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/skill-extraction-workflow/references/eval-routing.md#中间稿的通过数在措辞再变的那一刻作废" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/skill-extraction-workflow/references/external-practice-controls.md#必须先在本机读过该 CLI 的 help 输出" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/skill-extraction-workflow/references/eval-routing.md#已修复的路由 miss 必须把其 utterance 冻结成 bank task" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/skill-extraction-workflow/references/eval-routing.md#一次改前/改后对照只准动**一个路由变量**" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/skill-extraction-workflow/references/eval-routing.md#平均改善不得抵消单条冻结案例的失守" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/skill-extraction-workflow/references/harness-patterns-and-eval.md#必须先按 MAST 类别定位该修哪一层" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/skill-extraction-workflow/references/eval-routing.md#改 bank 的那一轮必须同轮重建基线" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/skill-extraction-workflow/references/harness-patterns-and-eval.md#必须用被测 agent 看不到的隐藏测试判分" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/skill-extraction-workflow/references/harness-patterns-and-eval.md#隐藏测试会运行它写的代码，也要进沙箱" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/skill-extraction-workflow/references/harness-patterns-and-eval.md#禁止把 Claude 的登录文件或密钥复制、挂载" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/test-artifact-management/references/update-lifecycle.md#停下先修源记录**，不得按旧版实现后事后补" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/test-artifact-management/references/update-lifecycle.md#停下改走人工/单线分配，不得按回读结果继续" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/test-artifact-management/references/update-lifecycle.md#必须按基础设施失败记录缺失套件并保留既有" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/test-artifact-management/references/update-lifecycle.md#批量更新预检必须拒绝直写信息流转字段" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/test-artifact-management/references/update-lifecycle.md#遇到截断、非法/不支持的多字节编码、元素或属性带 XML 命名空间" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/test-artifact-management/references/update-lifecycle.md#不得覆盖完整快照（精简模式与完整 Bitable 模式一致）" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/test-artifact-management/references/update-lifecycle.md#不得计入门禁缺失套件或误阻断其余有效门禁套件更新快照" =>
    "The page is now written in English. The row added with the test-case and skill-extraction pages (specs/english-first/evidence/tests-extraction-text.md) cites the English sentence that holds this rule",
  "file:skills/product-rd-workflow/references/delivery-lifecycle.md#由生产事故引发的非计划部署占全部部署的比例" =>
    "The page is now written in English. The row added with the delivery and testing pages (specs/english-first/evidence/delivery-text.md) cites the English sentence that holds this rule",
  "file:skills/testing-strategy/references/test-code-authoring-patterns.md#必须走每栈 lint 执行器登记面处置" =>
    "The page is now written in English. The row added with the delivery and testing pages (specs/english-first/evidence/delivery-text.md) cites the English sentence that holds this rule",
  "file:skills/tighten-doc/SKILL.md#会话视角泄漏：句子立足于写作会话而非文档" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/references/doc-charter-first.md#也是 charter 与 Genre 两格必须先锁的原因" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/references/doc-charter-first.md#反过来不成立：润色本身就是多轮收敛的" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/SKILL.md#门里若含「同类怎么做」的前提，它仍欠本条" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/SKILL.md#歧义代词消歧：它 / 它们 / 其 必须先有名词、后有代词" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/SKILL.md#旧版退役只用可逆做法，本条不授权删除" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/references/delivery-face-closeout.md#放置前必须现读目标结构**：目录树 / 容器层级以本次实时读取为准" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/SKILL.md#逐面判定，未判定不得报「已更新 / 已同步」：**①投放与定位都要回读远端" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/references/annotation-driven-revision.md#必须全文扫同类位置一起修，不得只改被标记的那一句" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/references/annotation-driven-revision.md#不得以「修同类」为名越权改动已定内容" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/SKILL.md#首句须准确预告本段内容，叙事或推导可按阅读目的组织" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/SKILL.md#改写时新句用词不得高出原文水位、抬高读者门槛" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/references/closeout-reread.md#没有「发布前」这一刻**：每一刀落地即发布，读者随时可能正在读。触发点顺延到**最后一次写操作之后**：收工前必须把整篇（或受影响那一面）整体回读一遍" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/references/closeout-reread.md#每个候选必须二选一：换成原文已经在用的说法，或当场用一句白话把它解释掉" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/references/closeout-reread.md#必须把本轮**新写的句子**单独拎出来单独看" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/references/closeout-reread.md#逐个术语查它**在改动之前的文本里**出现过没有；不得拿改完的文档做对照，否则新词自己就在里面，永远查不出候选。没出现过的就是候选" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/SKILL.md#清除 AI 腔、广告腔、宏大意义词、动词堆砌、模糊归因或套路结尾时，必须加载" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/SKILL.md#改写任何断言的口气、措辞或主张状态前" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/SKILL.md#每次调用都必须先读两份细则，不按场景挑" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/SKILL.md#在哪个词、哪句话会停下来问或误解" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/SKILL.md#当自己是第 1 问写下的那位读者" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/references/writing-judgments.md#素材没给启用日期，不能编一个，也不能说成" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/SKILL.md#第一次出现时说明它是什么、干什么用" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/SKILL.md#动笔前把原文每一项（指标、步骤、规则、例外、链接、目标" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/tighten-doc/SKILL.md#每条新消息，必须把页里受影响的地方都改到" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/multi-perspective-research/references/public-data-acquisition.md#证实不了就进待核验清单，不得因为「复检过了」而升格为结论" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/multi-perspective-research/SKILL.md#形式超出证据时必须改结构，免责声明删除判据见" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/multi-perspective-research/SKILL.md#宿主另外装了深度调研类技能时，必须仍走本流程" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/worktree-isolation/SKILL.md#已推送 / 挂着 MR / 别人可能在上面工作的分支" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/worktree-isolation/SKILL.md#右侧（远端独有）非" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/worktree-isolation/references/merge-and-teardown.md#禁止整批执行" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/worktree-isolation/references/merge-and-teardown.md#只按用途判断，不看分支名" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/worktree-isolation/references/hook-authorization.md#一次登记在会话内一直有效" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/worktree-isolation/references/pre-merge-landing-checks.md#更新后跑哪些测试也由碰撞集决定" =>
    "the rule was rewritten in English with its meaning unchanged; the superseding register row anchors the English text",
  "file:skills/code-review/references/development-completion.md#the user's language unless the repository contract sets one" =>
    "the git-text-readability round drops the language requirement from development-completion step 5; the superseding register row anchors the readability rule; the fourth row is the review-agents branch's earlier sync of that rule from main",
  "file:skills/worktree-isolation/references/merge-and-teardown.md#当前宿主、后续钩子" =>
    "the self-cleanup round restores deletion of the session's own tree after idle; the superseding row anchors the self-cleanup test",
  "file:skills/worktree-isolation/references/merge-and-teardown.md#不留给“下一个会话”" =>
    "the self-cleanup round retires the cleanup handoff to a new session; the superseding row anchors the self-cleanup test",
  "file:skills/worktree-isolation/references/merge-and-teardown.md#执行清理的本会话不算这种进程，不得把它报成 blocker" =>
    "the host-release rule replaces the self-occupancy exemption; the superseding row anchors the release check",
  "file:skills/code-review/references/development-completion.md#no further reviewer call when it only fixes findings below P0/P1" =>
    "the post-challenge-fix-delta round sends every non-exempt post-challenge fix to one delta pass; its superseding register row anchors the new rule",
  "file:skills/skill-extraction-workflow/references/dual-track-review-gate.md#After five delta passes a still-open P0/P1" =>
    "147 replaces the task-wide review stop with a progress checkpoint; the superseding register row preserves required delta review",
  "file:skills/product-ui-ux-design/references/external-ui-ux-quality-benchmarks.md#Disabled semantics are real, not painted" =>
    "065 replaced the combined platform walkthrough with an authority-classed claim ledger and executable delivery contract",
  "file:skills/product-ui-ux-design/references/external-ui-ux-quality-benchmarks.md#predictive-back geometry routes to" =>
    "065 moved platform mechanics to the canonical client-owner return while keeping platform guidance scoped",
  "file:skills/product-ui-ux-design/references/external-ui-ux-quality-benchmarks.md#Interaction-state matrix is complete" =>
    "065 replaced walkthrough-level proof with criterion IDs, test-layer selection, runtime evidence, and a candidate-bound verdict",
  "command:skills/skill-extraction-workflow/scripts/test_validate_extraction_review_state.sh" =>
    "127 retired the closeout ledger and its validator; the extraction lane records single-shot passes instead",
  "command:skills/skill-extraction-workflow/scripts/test_review_ledger_binding.sh" =>
    "127 retired the merge-side candidate binding; the post-review delta and the human merge replace it",
  "command:skills/skill-extraction-workflow/scripts/review_ledger_binding.py" =>
    "127 retired the merge-side candidate binding; the post-review delta and the human merge replace it",
  "file:skills/skill-extraction-workflow/references/dual-track-review-gate.md#Sum spent rounds across all chains before opening one more" =>
    "127 replaced the round budget with one review, one challenge and bounded delta passes",
  "file:skills/skill-extraction-workflow/references/dual-track-review-gate.md#accumulate every fix unapplied, run the challenge on the frozen" =>
    "127 lets the challenge run after the review's fixes; nothing is bound to one candidate",
  "file:skills/skill-extraction-workflow/references/extraction-quickstart.md#still owes the two-round chain before it can land" =>
    "127 retired the merge-side binding that imposed the chain on wording-only changes",
  "file:skills/skill-extraction-workflow/references/extraction-quickstart.md#must exclude every evidence JSON the round has already added" =>
    "127 retired the merge-side binding whose evidence exclusion this rule mirrored",
  "command:skills/skill-extraction-workflow/scripts/check-parallel-stack-parity.sh" =>
    "the architecture-skill merge put each mirrored pair into one file, so the cross-file parity gate has nothing left to compare; the superseding register row records the single-file form",
  "file:skills/nodejs-service-dev/SKILL.md#Do not borrow the Go or Python architecture skill" =>
    "the architecture-skill merge gave Node.js/TypeScript architecture a named owner (software-architecture, read with its Node.js/TypeScript part), so the no-sibling wording was replaced; the superseding register row anchors the new route and its guard against borrowing the Go or Python stack defaults",
  "file:skills/defect-diagnosis/SKILL.md#must not be filed under a sibling stack's architecture skill" =>
    "the architecture-skill merge gave Node.js/TypeScript architecture a named owner (software-architecture, read with its Node.js/TypeScript part), so the no-sibling wording was replaced; the superseding register row anchors the new route and its guard against borrowing the Go or Python stack defaults",
  "file:skills/llm-inference-integration/SKILL.md#never to a Node architecture sibling" =>
    "the architecture-skill merge gave Node.js/TypeScript architecture a named owner (software-architecture, read with its Node.js/TypeScript part), so the no-sibling wording was replaced; the superseding register row anchors the new route and its guard against borrowing the Go or Python stack defaults",
  "command:skills/code-review/scripts/codex_review.sh" =>
    "slice 7 of the review-runner convergence program deleted the Codex packet wrapper: the packet controller drives Codex through its adapter, and the superseding register row fires through test_codex_packet.py, which holds the transport-failure, kept-diagnostics and home-elision rules these rows recorded",
  "command:skills/code-review/scripts/claude_review.sh" =>
    "slice 8a of the review-runner convergence program deleted the Claude packet wrapper and the helpers and suites only it used: the packet controller drives Claude through its adapter, consult moved to claude_consult.py, and the superseding register row fires through test_claude_packet.py, which holds the isolation, failure-class and consult rules these rows recorded",
  "command:skills/code-review/scripts/test_claude_review_probe.sh" =>
    "slice 8a of the review-runner convergence program deleted the Claude packet wrapper and the helpers and suites only it used: the packet controller drives Claude through its adapter, consult moved to claude_consult.py, and the superseding register row fires through test_claude_packet.py, which holds the isolation, failure-class and consult rules these rows recorded",
  "command:skills/code-review/scripts/test_classify_envelope.sh" =>
    "slice 8a of the review-runner convergence program deleted the Claude packet wrapper and the helpers and suites only it used: the packet controller drives Claude through its adapter, consult moved to claude_consult.py, and the superseding register row fires through test_claude_packet.py, which holds the isolation, failure-class and consult rules these rows recorded",
  "command:skills/code-review/scripts/test_parse_review_json.sh" =>
    "slice 8a of the review-runner convergence program deleted the Claude packet wrapper and the helpers and suites only it used: the packet controller drives Claude through its adapter, consult moved to claude_consult.py, and the superseding register row fires through test_claude_packet.py, which holds the isolation, failure-class and consult rules these rows recorded",
  "command:skills/code-review/scripts/opencode_review.sh" =>
    "slice 8b of the review-runner convergence program deleted the OpenCode packet wrapper and the parser, egress schema and suites only it used: the packet controller drives OpenCode through its adapter with the packet on stdin, and the superseding register row fires through test_opencode_packet.py, which holds the isolation, completion, family and failure-class rules these rows recorded",
  "command:skills/code-review/scripts/parse_opencode_review.py" =>
    "slice 8b of the review-runner convergence program deleted the OpenCode packet wrapper and the parser, egress schema and suites only it used: the packet controller drives OpenCode through its adapter with the packet on stdin, and the superseding register row fires through test_opencode_packet.py, which holds the isolation, completion, family and failure-class rules these rows recorded",
  "command:skills/code-review/scripts/test_egress_schema.sh" =>
    "slice 8b of the review-runner convergence program deleted the OpenCode packet wrapper and the parser, egress schema and suites only it used: the packet controller drives OpenCode through its adapter with the packet on stdin, and the superseding register row fires through test_opencode_packet.py, which holds the isolation, completion, family and failure-class rules these rows recorded",
  "command:skills/code-review/scripts/test_opencode_review_retry.sh" =>
    "slice 8b of the review-runner convergence program deleted the OpenCode packet wrapper and the parser, egress schema and suites only it used: the packet controller drives OpenCode through its adapter with the packet on stdin, and the superseding register row fires through test_opencode_packet.py, which holds the isolation, completion, family and failure-class rules these rows recorded",
  "command:skills/code-review/scripts/kimi_review.sh" =>
    "slice 8c of the review-runner convergence program deleted the Kimi packet wrapper and the parser, packet MCP server, timeout helpers and suites only it used: the packet controller drives Kimi through its adapter over ACP with the whole prompt in one message, and the superseding register row fires through test_kimi_packet.py, which holds the isolation, delivery, completion, family and failure-class rules these rows recorded",
  "command:skills/code-review/scripts/parse_cli_review.py" =>
    "slice 8c of the review-runner convergence program deleted the Kimi packet wrapper and the parser, packet MCP server, timeout helpers and suites only it used: the packet controller drives Kimi through its adapter over ACP with the whole prompt in one message, and the superseding register row fires through test_kimi_packet.py, which holds the isolation, delivery, completion, family and failure-class rules these rows recorded",
  "command:skills/code-review/scripts/test_cli_review_wrappers.sh" =>
    "slice 8c of the review-runner convergence program deleted the Kimi packet wrapper and the parser, packet MCP server, timeout helpers and suites only it used: the packet controller drives Kimi through its adapter over ACP with the whole prompt in one message, and the superseding register row fires through test_kimi_packet.py, which holds the isolation, delivery, completion, family and failure-class rules these rows recorded",
  "file:hooks/host-input.py#their own instruction makes its intent and target" =>
    "the stop-reminder-brief round moved the blocker rules out of the Stop reason into agent-context/stop-recheck.md unchanged; the superseding register row anchors the same sentence there",
  "file:skills/product-rd-workflow/SKILL.md#Create or reuse only the requested resource" =>
    "the entry-slimming round moved this rule to references/stage-plan-and-design.md unchanged; the superseding register row anchors the line that now leads there",
  "file:skills/product-rd-workflow/SKILL.md#must read `opted-in: yes`" =>
    "the entry-slimming round moved this rule to references/stage-plan-and-design.md unchanged; the superseding register row anchors the line that now leads there",
  "file:skills/product-rd-workflow/SKILL.md#merely because it is a command" =>
    "the entry-slimming round moved this rule to references/stage-classify-and-route.md unchanged; the superseding register row anchors the line that now leads there",
  "file:skills/product-rd-workflow/SKILL.md#you must use the R&D standards checklist in Workflow" =>
    "the entry-slimming round moved this rule to references/stage-classify-and-route.md unchanged; the superseding register row anchors the line that now leads there",
  "file:skills/product-rd-workflow/SKILL.md#explicit stop/pause needs no reconfirmation. A `continuing:` outcome" =>
    "the entry-slimming round moved this rule to references/pre-final-continuation-gate.md unchanged; the superseding register row anchors the same text there",
  "file:skills/product-rd-workflow/SKILL.md#form and classifies the turn `interim`" =>
    "the entry-slimming round moved this rule to references/pre-final-continuation-gate.md unchanged; the superseding register row anchors the same text there"
}.freeze

# Recorded relocations. A file that MOVED keeps its rule text, but the append-only
# row that anchors into it cannot be rewritten to name the new path, and an EXEMPT
# waiver would be the wrong repair: it stops checking the anchor text altogether.
# An entry here resolves the old path to the new one and then runs every ordinary
# check there — containment, existence, anchor text, line digest — so rewording
# the rule after the move still reds. Three guards keep the table honest: the old
# path must be absent (an old path that exists again is ambiguous, so it fails
# closed instead of silently preferring either file), every entry must be cited by
# a ledger row (dead configuration reds), and the new path passes the same
# containment checks as any locator. Like the digest table it is injectable for
# fixtures and vendoring repositories (REGISTER_FIRING_PATH_MOVED_PATHS, a JSON
# object of old path => new path); production uses the built-in table.
MOVED_PATHS = {
  # The Go and Python architecture skills were merged into `software-architecture`.
  "skills/go-microservice-architecture/references/architecture-playbook.md" =>
    "skills/software-architecture/references/go-architecture-playbook.md",
  "skills/go-microservice-architecture/references/cross-cutting-concerns.md" =>
    "skills/software-architecture/references/cross-cutting-concerns.md",
  "skills/go-microservice-architecture/references/event-driven-architecture.md" =>
    "skills/software-architecture/references/event-driven-architecture.md",
  "skills/go-microservice-architecture/references/multi-tenant-isolation.md" =>
    "skills/software-architecture/references/multi-tenant-isolation.md",
  "skills/python-service-architecture/SKILL.md" =>
    "skills/software-architecture/SKILL.md",
  "skills/python-service-architecture/references/architecture-playbook.md" =>
    "skills/software-architecture/references/python-architecture-playbook.md",
  "skills/python-service-architecture/references/multi-tenant-isolation.md" =>
    "skills/software-architecture/references/multi-tenant-isolation.md",
  "skills/python-service-architecture/references/packaging-runtime-readiness.md" =>
    "skills/software-architecture/references/packaging-runtime-readiness.md",
  "skills/python-service-architecture/references/workflow-state-architecture.md" =>
    "skills/software-architecture/references/python-workflow-state-architecture.md"
}.freeze

moved_table_path = ENV["REGISTER_FIRING_PATH_MOVED_PATHS"].to_s
moved_paths =
  if moved_table_path.empty?
    MOVED_PATHS
  else
    begin
      parsed = JSON.parse(File.read(moved_table_path))
      unless parsed.is_a?(Hash) && parsed.all? { |k, v| k.is_a?(String) && v.is_a?(String) }
        raise JSON::ParserError, "expected an object of old path => new path strings"
      end
      puts "register_firing_path_moved_paths_injected: #{moved_table_path} (#{parsed.length} entries)"
      parsed
    rescue SystemCallError, IOError, JSON::ParserError => e
      warn "register_firing_path_moved_paths_table_unreadable: #{moved_table_path}: #{e.message}"
      exit 2
    end
  end
moved_uses = Hash.new(0)
moved_lookups = {}

# `\p{Word}` rather than `[a-z0-9]`: GitHub keeps non-ASCII characters in a slug,
# and most headings in this repository are Chinese. Stripping them would collapse
# a CJK heading to an empty slug and permanently false-red a locator that names
# it — unrepairable, because the ledger row cannot be edited.
def slugify(heading)
  heading.downcase.gsub(/[^[[:word:]]\s-]/, "").strip.gsub(/\s+/, "-")
end

# Fenced blocks are examples, not operative text. Both the anchor search and the
# heading scan run against the stripped body: a rule that was deleted but still
# appears inside a code sample is NOT a living carrier, and a `## Heading` inside
# a fence is not a real heading. Fence matching follows CommonMark — a fence
# closes only on a run of the SAME character at least as long as the opener — so
# a shorter inner run cannot terminate a longer outer fence.
def strip_fences(body)
  out = []
  opener = nil
  body.each_line do |line|
    if (m = line.match(/\A\s{0,3}(`{3,}|~{3,})/))
      run = m[1]
      if opener.nil?
        opener = run
        next
      elsif run[0] == opener[0] && run.length >= opener.length
        opener = nil
        next
      end
    end
    out << line if opener.nil?
  end
  out.join
end

# GitHub's own duplicate-heading disambiguation: the first `## Setup` is `setup`,
# the second `setup-1`, the third `setup-2`. Reproduced exactly rather than by
# stripping a trailing `-N`, because stripping accepts `#setup-99` when no such
# anchor exists — trading a false positive for a false negative in a gate whose
# whole job is detecting dead anchors.
def heading_slugs(body)
  seen = Hash.new(0)
  body.scan(/^\#+\s+(.+?)\s*$/).flatten.map do |h|
    base = slugify(h)
    n = seen[base]
    seen[base] += 1
    n.zero? ? base : "#{base}-#{n}"
  end
end

# Repo-relative containment. A locator that escapes the repository would resolve
# against content this gate does not govern, so a dead in-repo anchor could be
# "satisfied" from outside. Rejects absolute paths, `..` traversal, and symlinked
# targets that land outside the root.
# Split deliberately in two so a MISSING target reports "not found" rather than
# a misleading containment error: the two failures need different fixes.
def syntactically_contained?(rel)
  !rel.start_with?("/") && !rel.split("/").include?("..")
end

REAL_ROOT = File.realpath(root)
RESOLVES_INSIDE_CACHE = {}

def resolves_inside?(root, rel)
  return RESOLVES_INSIDE_CACHE[rel] if RESOLVES_INSIDE_CACHE.key?(rel)

  real = File.realpath(File.join(root, rel))
  RESOLVES_INSIDE_CACHE[rel] = (real == REAL_ROOT || real.start_with?(REAL_ROOT + File::SEPARATOR))
rescue Errno::ENOENT, Errno::ELOOP, Errno::ENAMETOOLONG
  RESOLVES_INSIDE_CACHE[rel] = false
end

RUBY_NON_CODE_LINE_TOKENS = %i[
  on_sp on_ignored_sp on_comment on_nl on_ignored_nl
  on_tstring_content on_words_sep on_heredoc_end
  on_embdoc on_embdoc_beg on_embdoc_end
].freeze

def ruby_code_line_numbers(body)
  Ripper.lex(body).each_with_object({}) do |((line_number, _column), token_type, _text, _state), lines|
    lines[line_number] = true unless RUBY_NON_CODE_LINE_TOKENS.include?(token_type)
  end
end

def ruby_ast_each(node, &block)
  return unless node.is_a?(Array)

  yield node if node.first.is_a?(Symbol)
  node.each { |child| ruby_ast_each(child, &block) if child.is_a?(Array) }
end

def ruby_ast_each_with_ancestors(node, ancestors = [], &block)
  return unless node.is_a?(Array)

  node_type = node.first if node.first.is_a?(Symbol)
  yield node, ancestors if node_type
  child_ancestors = node_type ? ancestors + [node] : ancestors
  node.each do |child|
    ruby_ast_each_with_ancestors(child, child_ancestors, &block) if child.is_a?(Array)
  end
end

def ruby_ast_line_numbers(node)
  lines = {}
  ruby_ast_each(node) do |child|
    next unless child.first.to_s.start_with?("@")
    next unless child[2].is_a?(Array) && child[2][0].is_a?(Integer)

    lines[child[2][0]] = true
  end
  lines
end

def ruby_dead_body_line_numbers(body, preceding, code_lines)
  body_lines = ruby_ast_line_numbers(body)
  return {} if body_lines.empty?

  preceding_line = ruby_ast_line_numbers(preceding).keys.max || 0
  last_body_line = body_lines.keys.max
  code_lines.select do |line_number, _|
    line_number > preceding_line && line_number <= last_body_line
  end
end

def ruby_local_name(node, wrapper)
  return unless node.is_a?(Array) && node[0] == wrapper

  token = node[1]
  token[1] if token.is_a?(Array) && token[0] == :@ident
end

def ruby_condition_truthiness(node)
  return :unknown unless node.is_a?(Array)

  if node[0] == :var_ref && node[1].is_a?(Array) && node[1][0] == :@kw
    return :falsey if %w[false nil].include?(node[1][1])
    return :truthy if node[1][1] == "true"
  end

  return ruby_condition_truthiness(node[1][0]) if node[0] == :paren &&
                                                   node[1].is_a?(Array) &&
                                                   node[1].length == 1

  :unknown
end

def ruby_method_definition_name(node)
  return unless node.is_a?(Array) && node[0] == :def

  token = node[1]
  token[1] if token.is_a?(Array) && token[0] == :@ident
end

def ruby_direct_method_call(node)
  token = case node[0]
          when :vcall, :fcall, :command then node[1]
          end
  return unless token.is_a?(Array) && token[0] == :@ident

  [token[1], token[2][0]]
end

def ruby_reachable_method_definition_ids(ast, unreachable)
  definitions = Hash.new { |hash, key| hash[key] = [] }
  top_level_calls = []
  method_calls = Hash.new { |hash, key| hash[key] = [] }

  ruby_ast_each_with_ancestors(ast) do |node, ancestors|
    if (name = ruby_method_definition_name(node))
      definition_line = node[1][2][0]
      deferred = ancestors.any? do |ancestor|
        %i[class module sclass def defs lambda].include?(ancestor[0])
      end
      definitions[name] << [node.object_id, definition_line] unless
        deferred || unreachable[definition_line]
    end

    call = ruby_direct_method_call(node)
    next unless call

    name, call_line = call
    next if unreachable[call_line]
    next if ancestors.any? { |ancestor| %i[class module sclass defs lambda].include?(ancestor[0]) }

    enclosing_definitions = ancestors.select { |ancestor| ancestor[0] == :def }
    if enclosing_definitions.empty?
      top_level_calls << [name, call_line]
    elsif enclosing_definitions.length == 1
      method_calls[enclosing_definitions[0].object_id] << name
    end
  end

  reachable = {}
  pending = top_level_calls.filter_map do |name, entry_line|
    target = definitions[name].select { |_id, line| line < entry_line }.max_by(&:last)
    [target[0], entry_line] if target
  end
  visited = {}

  until pending.empty?
    definition_id, entry_line = pending.shift
    next if visited[[definition_id, entry_line]]

    visited[[definition_id, entry_line]] = true
    reachable[definition_id] = true
    method_calls[definition_id].each do |name|
      target = definitions[name].select { |_id, line| line < entry_line }.max_by(&:last)
      pending << [target[0], entry_line] if target
    end
  end

  reachable
end

def ruby_direct_lambda_receiver(receiver)
  candidate = receiver
  loop do
    return candidate if candidate.is_a?(Array) && candidate[0] == :lambda
    return unless candidate.is_a?(Array) && candidate[0] == :paren
    return unless candidate[1].is_a?(Array) && candidate[1].length == 1

    candidate = candidate[1][0]
  end
end

def ruby_lambda_invocations(ast, unreachable)
  bindings = {}
  assignments = Hash.new { |hash, key| hash[key] = [] }
  invocation_lines = Hash.new { |hash, key| hash[key] = [] }
  invoked_lambdas = {}
  reachable_methods = ruby_reachable_method_definition_ids(ast, unreachable)

  ruby_ast_each_with_ancestors(ast) do |node, ancestors|
    enclosing_scope = ancestors.reverse.find do |ancestor|
      %i[lambda def defs].include?(ancestor[0])
    end
    scope_id = enclosing_scope&.object_id

    if node[0] == :assign
      name = ruby_local_name(node[1], :var_field)
      if name
        assignment_line = node[1][1][2][0]
        next if unreachable[assignment_line]

        assignments[[scope_id, name]] << assignment_line
        bindings[node[2].object_id] = [scope_id, name, assignment_line] if
          node[2].is_a?(Array) && node[2][0] == :lambda
      end
    end

    next unless node[0] == :call
    next unless node[3].is_a?(Array) && node[3][0] == :@ident && node[3][1] == "call"
    next if unreachable[node[3][2][0]]
    next if ancestors.any? { |ancestor| ancestor[0] == :lambda }
    next if enclosing_scope&.first == :defs
    next if enclosing_scope&.first == :def && !reachable_methods[scope_id]

    receiver = node[1]
    name = ruby_local_name(receiver, :var_ref)
    invocation_lines[[scope_id, name]] << node[3][2][0] if name
    direct_lambda = ruby_direct_lambda_receiver(receiver)
    invoked_lambdas[direct_lambda.object_id] = true if direct_lambda
  end

  bindings.each do |lambda_id, (scope_id, name, binding_line)|
    key = [scope_id, name]
    next_assignment = assignments[key].select { |line| line > binding_line }.min
    called = invocation_lines[key].any? do |line|
      line > binding_line && (next_assignment.nil? || line < next_assignment)
    end
    invoked_lambdas[lambda_id] = true if called
  end

  invoked_lambdas
end

def ruby_unreachable_line_numbers(ast, code_lines)
  unreachable = {}

  ruby_ast_each(ast) do |node|
    case node[0]
    when :if, :elsif, :unless
      truthiness = ruby_condition_truthiness(node[1])
      body = node[2]
      alternate = node[3]
      positive_condition = %i[if elsif].include?(node[0])
      unreachable.merge!(ruby_dead_body_line_numbers(body, node[1], code_lines)) if
        (positive_condition && truthiness == :falsey) ||
        (node[0] == :unless && truthiness == :truthy)
      unreachable.merge!(ruby_dead_body_line_numbers(alternate, [node[1], body], code_lines)) if
        (positive_condition && truthiness == :truthy) ||
        (node[0] == :unless && truthiness == :falsey)
    when :if_mod, :unless_mod
      truthiness = ruby_condition_truthiness(node[1])
      statement = node[2]
      unreachable.merge!(ruby_ast_line_numbers(statement)) if
        (node[0] == :if_mod && truthiness == :falsey) ||
        (node[0] == :unless_mod && truthiness == :truthy)
    when :while
      unreachable.merge!(ruby_dead_body_line_numbers(node[2], node[1], code_lines)) if
        ruby_condition_truthiness(node[1]) == :falsey
    when :while_mod
      unreachable.merge!(ruby_ast_line_numbers(node[2])) if
        node[2][0] != :begin && ruby_condition_truthiness(node[1]) == :falsey
    when :until
      unreachable.merge!(ruby_dead_body_line_numbers(node[2], node[1], code_lines)) if
        ruby_condition_truthiness(node[1]) == :truthy
    when :until_mod
      unreachable.merge!(ruby_ast_line_numbers(node[2])) if
        node[2][0] != :begin && ruby_condition_truthiness(node[1]) == :truthy
    end
  end

  invoked_lambdas = ruby_lambda_invocations(ast, unreachable)
  ruby_ast_each(ast) do |node|
    next unless node[0] == :lambda
    next if invoked_lambdas[node.object_id]

    unreachable.merge!(ruby_dead_body_line_numbers(node[2], node[1], code_lines))
  end

  unreachable
end

def ruby_line_classification(body)
  code_lines = ruby_code_line_numbers(body)
  builder = PositionedRubySexpBuilder.new(body)
  ast = builder.parse
  return [code_lines, {}, false] if ast.nil? || builder.error?

  unreachable = ruby_unreachable_line_numbers(ast, code_lines)
  reachable = code_lines.reject { |line_number, _| unreachable[line_number] }
  [code_lines, reachable, true]
end

unresolved = []
malformed = []
locator_count = 0
# Advisory only. A `file:` locator whose target is an EXECUTABLE artifact asserts
# firing evidence that some runner reaches; when no entry point outside specs/ names
# that file, the anchor still resolves (the text is there) while nothing can run it.
# Observed 2026-08: ten locators across nine ledger rows anchored into an executable
# nothing runs, green
# for the whole life of the retirement. Prose anchors (.md) are a different class --
# they are read, not run -- and are deliberately NOT flagged.
unrunnable = []
skipped_runners = []
# Built once, lazily: a repo with no executable locators never pays for it, and a
# repo with many does not re-walk the tree per locator (O(locators x files)).
runner_corpus = nil
reachable_cache = {}
target_cache = {}
build_runner_corpus = lambda do |root|
  (Dir.glob(File.join(root, "**", "*.{sh,py,rb,yml,yaml}"), File::FNM_DOTMATCH) +
   Dir.glob(File.join(root, "**", "{Makefile,makefile}"), File::FNM_DOTMATCH)).reject do |cand|
    cand.start_with?(File.join(root, "specs") + File::SEPARATOR) ||
      cand.start_with?(File.join(root, ".git") + File::SEPARATOR) ||
      !File.file?(cand)
  end.filter_map do |cand|
    # An advisory must never change the exit status, so an unreadable candidate is
    # skipped rather than raised: one chmod-000 file in the tree previously took
    # the whole gate red with Errno::EACCES. Skipping biases toward silence on
    # that candidate, which is the safe direction for a non-blocking report.
    begin
      [cand, File.read(cand, encoding: "UTF-8", invalid: :replace)]
    rescue SystemCallError, IOError
      skipped_runners << cand
      nil
    end
  end
end
# Where each EXEMPT locator was actually cited. A waiver is written for ONE
# historical row that can no longer be repaired; a second row quoting the same
# retired locator is a new claim, not that row, and must not inherit the waiver.
# Counting uses is what makes that decidable without a row identity — the ledger
# is append-only and its line numbers shift, so nothing else is stable.
# Pages that were deleted on purpose. For every other page, a missing file is an error even
# if the locator is in EXEMPT.
DELETED_PAGES = [
  "skills/test-artifact-management/references/ci_templates/README.md",
  "specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb"
].freeze
exempt_uses = {}
EXEMPT_USE_ALLOWANCE = 1
EXEMPT_ROW_DIGESTS = {
  "file:hooks/host-input.py#whole quote must have this form" =>
    "32dae1d86114dbd710d7eafed2c5b986c0d599688f7e3faa22835404150c8403",
  "command:scripts/check-spec-references.py" => [
    "4208f5810008dfe82dbefc9b9fa8f5e10e8d27bf56f132e63bc666147dca6fff",
    "411fcc212f966b1eabcf867245fdfb7b0b6e844ab01b8b18e48538681c65a0d8",
    "e34c4a510acc4a5259a7bd04bf7e6e48a75363416bd8269193a1b571304f5a3a",
    "a3e26467898ea282269e1a42da7b35422b08d3c8c8982506f161f68aeb6262f7",
    "1d98c9086e464f5e3bf030465f1aef3d07d095638cb3450028873b6b81402cee"
  ],
  "command:scripts/test_check_spec_references.py" => [
    "799dd1cae4c3310e0517ae93629f6be92ffc661051414fd6d23df4c109adcfbe",
    "978df26c1a825c079c46e74659a583c13db98c7496af4666d0b7a5218f107fb6",
    "b07e5dd6ed27661e01e39e263642858c8aa51fd17815dca068688b0dd3b5d329",
    "ce58c59b8224e06f8ecfb231c1ebde65ddca5b3583a7be085cbd38f86532fe5f",
    "bc7f3fb66ab9a1525b6353d2d41adb050589a0d652791739821794bf98b1a3ab",
    "0a1621ca4b0b801c6300a5d9e56d48acbc531cae875a1eb84cee9e111fbc9ec3",
    "02458ec76dd07efcfd8a191bca059d5c309c389cbca847c96ef33271fd45516c",
    "6dee5afce63ff3e4d484e89df9e11f73890df21995b600a7f47eade1eaf43b03",
    "374640e94a5992004a39d43ae2b12d7114c1e6f4bc383fd4acd24938f75ece6e",
    "fb3079d7f9ba22e5cd124d5aece30769ced564a8ac4b7c22792c41215c9c49e7",
    "2c6a771c08347995b741b223fbae742e236e1dcec749b31a345154480263601d",
    "166c0b8bf33233c2aa143e77bf94ca7ab38d30c4bf12baef96aeb2a7219d038e",
    "fe5fd2defd87ab7368023f294eb4b07027eac1ca6701b0753f32d3d2133317b4",
    "d46302d2063bb0ce81550fa39a9f2cf098b6cc7bf3009714d05f7c531e3e87ba",
    "ee3d001cb447d36f222bc64a12a3ef16d562781c1225ee734ab0aef568d0b321",
    "6d4383df7a21f07bfc4c85773504dde35f6d05073b0eebbc3a5ea316adcb5478",
    "eb0fb8c99f40c29d76ec3aa5886575ecbadea4d98c8934a6eb058c1b29f610cf",
    "bfb4fc3abbcea408fd787ae9641da351872f5c92a46b8af429f7a7d2b264b15b",
    "3afb19c22b93f8571733cbdfb5907fefc021680a1bd1895a4e43b2f1700c11cc",
    "0ebc4dbea0a5905a80130bfae3b20c4a2818d372e1012949f485e238c479aeb9"
  ],
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#c3_regrade_contract_tests_pending_dirty_owners" =>
    "eb09c9071306f8799f3779a2ed149722a6a785997a25a24392450e0c48d0060b",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#CANONICAL_FILE_SHA256" =>
    "f27f87711253a960370b7dd15155bcd2fb23ce0d324c2d1d351316ac851a20b0",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#C3_EVIDENCE_JSON_PREFIXES" =>
    "9c4bb53b03797357e5309d0e5fcdaadc5ac15e480e2b5063fd30587a777e0478",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#C3_CONTROL_WORKTREE_PATHS" =>
    "d0461cdd2eb3186b57612f02c76b78a8762ad456c1791194850bf0be0fe38b3e",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#make_test_candidate_invocation?" => [
    "b02e3bc5e422f012a6d8aa448966257d07d509c7f44c83c18ed5e6ad62b88e80",
    "5364c858506247b70c6005a6204edeafa55e19ef55f6d80e31262028d958409f"
  ],
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#effective_c3_invocations" =>
    "ca6dc0689729fdf3466a64ab0a6f07894d6d020813d52724c6e0db90246f3b79",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#line-sha256:5172-b00d-c562-745a-83e9-d49b-2881-464c-cc65-0836-8782-6c54-1ccb-5466-124d-40d0" =>
    "0c424afe4fb63442f483e8bd3fb24f139ff285a0e3548091cec75f088542256d",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#line-sha256:7f8e-93c0-5652-31f3-d4c0-f1cf-8f70-399e-11c9-512c-10a6-20ac-14ac-f9f4-e533-9c51" =>
    "0c424afe4fb63442f483e8bd3fb24f139ff285a0e3548091cec75f088542256d",
  "file:specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb#line-sha256:cfb5-50a0-c72b-db21-0fd8-16db-4798-7e01-57bd-07ad-497a-f268-ab70-c06a-a7b0-9ae0" =>
    "9fa5f6f44423c6f88829ba6fb713704f4c003b1cd9bbfe11fdc9b41c2fca5116",
  "command:skills/skill-extraction-workflow/scripts/test_obligation_ledger_repo_audit.sh" => [
    "29e27a01841737a58d07bc80caa22fb889b6df583bb9338316c503411b7ce97a",
    "7382fc36181731d7788c7d4ce6bb677e382e35aec9a35c703ac9870bf28956ca"
  ],
  "command:skills/skill-extraction-workflow/scripts/test_check_review_evidence_present.sh" => [
    "7c8ee0ff833fb56e99e1eead98484bc07aed70a37e9414dc94e10416612ce08e",
    "df44194c9937e0394cf0db00ee18356521c05bf497bc398e86bcadf7474e1a03",
    "6737a4468167dcb98bb41cb453a2fadc3d6401b3af3e253b61595ace3dd21ccc",
    "667d8200670dfdeef6956ccf0315227d2b18ffc16586322a50e2956a0d24a69d"
  ],
  "command:skills/skill-extraction-workflow/scripts/test_check_evidence_claims.sh" =>
    "08c10b89a980f3d752b51ee9fb2653e488f848c746278d04aee71cd79298cfe6",
  "command:skills/skill-extraction-workflow/scripts/check_review_evidence_present.py" =>
    "a6eee2c4a67aeb867d4f1350ebd0c73d6a4014d51f8ae524bf0a309efc2098b8",
  "file:skills/test-artifact-management/SKILL.md#but it is optional and must not trigger creation" =>
    "cdfc71e61627e545fb89de9e05dec6186da7e40798ce71776bae14d26aa92e1a",
  "file:skills/test-artifact-management/references/update-lifecycle.md#do not run concurrent uncoordinated RMW updaters against the same record" =>
    "4907ea4a0197e46e19f94240b6ee34f744baddb6e4ebd058a50945b89c763f6c",
  "file:skills/test-artifact-management/references/ci_templates/README.md#Never install `@larksuiteoapi/lark-cli`" =>
    "6823d42283be9e2c80c4461cb93e89bc78505b5c60ecc181778935e584212f30",
  "file:skills/test-artifact-management/references/ci_templates/README.md#projects with different Feishu apps must not share a CI machine, unless each has its own user account there" =>
    "be3b781f29b313d666e485595b0b33e67273d59f86d43a37048064ff8fbc1b12",
  "file:skills/test-artifact-management/references/update-lifecycle.md#the pre-check of a batch update must reject a direct write to the `信息流转` field" => [
    "03761a4db5568f2eaa5fef19569006008e76690b94d4c3c41f1832ae4b4c85cc",
    "9da92c7bdc0a6a3f045d7c1f3af41b8fa01f58f924277f6a3774f3ffa1a5b9b1"
  ],
  "file:skills/test-artifact-management/references/update-lifecycle.md#**stop and fix the source record first**" =>
    "9da92c7bdc0a6a3f045d7c1f3af41b8fa01f58f924277f6a3774f3ffa1a5b9b1",
  "file:skills/test-artifact-management/references/update-lifecycle.md#stop and assign the work by hand or give it all to one worker, and do not continue on the strength of a read-back" =>
    "9da92c7bdc0a6a3f045d7c1f3af41b8fa01f58f924277f6a3774f3ffa1a5b9b1",
  "file:skills/test-artifact-management/references/update-lifecycle.md#It must record the suite as missing, as an infrastructure failure, and keep the existing `last-run.json` baseline" =>
    "9da92c7bdc0a6a3f045d7c1f3af41b8fa01f58f924277f6a3774f3ffa1a5b9b1",
  "file:skills/test-artifact-management/references/update-lifecycle.md#It must not overwrite the complete snapshot, in minimal mode just as in full Bitable mode" =>
    "9da92c7bdc0a6a3f045d7c1f3af41b8fa01f58f924277f6a3774f3ffa1a5b9b1",
  "file:skills/test-artifact-management/references/update-lifecycle.md#it must not count as a missing gate suite or stop the remaining valid gate suites from updating the snapshot" =>
    "9da92c7bdc0a6a3f045d7c1f3af41b8fa01f58f924277f6a3774f3ffa1a5b9b1",
  "file:skills/skill-extraction-workflow/references/harness-patterns-and-eval.md#可执行落点在 llm-inference-integration" =>
    "c3b51e14f22cb0b9557d37ccd60ac0792da591d5cca2d55760fd549ba829422b",
  "file:skills/skill-extraction-workflow/references/eval-routing.md#中间稿的通过数在措辞再变的那一刻作废" =>
    "1a77713fe00712a0786e510304ad737c498923de39832c8ebca5630a2b008d9d",
  "file:skills/skill-extraction-workflow/references/external-practice-controls.md#必须先在本机读过该 CLI 的 help 输出" =>
    "670235de3e74ef6857f10628f0ae7d4006f8a6c652006a90532ac1b8a32efcc1",
  "file:skills/skill-extraction-workflow/references/eval-routing.md#已修复的路由 miss 必须把其 utterance 冻结成 bank task" =>
    "5e1ebd92a9cb915272a9d85eb5635b1f232529c19ed4839bf2f1da3bf79b3ab0",
  "file:skills/skill-extraction-workflow/references/eval-routing.md#一次改前/改后对照只准动**一个路由变量**" =>
    "0c3620e1733ab846d4dfd2878263a3f7bcc8cffd7bb25f55ee1bf4a40bb03138",
  "file:skills/skill-extraction-workflow/references/eval-routing.md#平均改善不得抵消单条冻结案例的失守" =>
    "948c711a8862949aa9428512d08e59188721033aa62e5667fbebabf4103b58e0",
  "file:skills/skill-extraction-workflow/references/harness-patterns-and-eval.md#必须先按 MAST 类别定位该修哪一层" =>
    "dd5c905042bbfddbfe2a16040fc3520f6a368b2e4fbef9c6a8cf7813cbf5f220",
  "file:skills/skill-extraction-workflow/references/eval-routing.md#改 bank 的那一轮必须同轮重建基线" =>
    "d7d8fecd9ec019a588264fa386356c3061dd7292abc236eeddafbaebbe40fa45",
  "file:skills/skill-extraction-workflow/references/harness-patterns-and-eval.md#必须用被测 agent 看不到的隐藏测试判分" =>
    "fb6225e7302164a3012359700e4487097d010b278bfb971def8a95b5afbdde8f",
  "file:skills/skill-extraction-workflow/references/harness-patterns-and-eval.md#隐藏测试会运行它写的代码，也要进沙箱" =>
    "ccb021cd996f5d54844bcb45a97d0822a410d510e7508f25a370baf3bf2f9645",
  "file:skills/skill-extraction-workflow/references/harness-patterns-and-eval.md#禁止把 Claude 的登录文件或密钥复制、挂载" =>
    "3ab6c760cfa25df6d3f2187bfcb3e68ef7bc954936bf6ef1e60830dbe9238f92",
  "file:skills/test-artifact-management/references/update-lifecycle.md#停下先修源记录**，不得按旧版实现后事后补" =>
    "6f35a844cfd18973ba367dee3852acf591e2970692d937d9cfd7fe18a1a35a25",
  "file:skills/test-artifact-management/references/update-lifecycle.md#停下改走人工/单线分配，不得按回读结果继续" =>
    "2e853024a09f6520ee90284970fba493d2de00d09ca07dc2a7a83cb1543c9ddf",
  "file:skills/test-artifact-management/references/update-lifecycle.md#必须按基础设施失败记录缺失套件并保留既有" =>
    "2f4391ac748f44e1d94a0793677f3da7acc1c7c3cfbec8a8cf26948de9cbc828",
  "file:skills/test-artifact-management/references/update-lifecycle.md#批量更新预检必须拒绝直写信息流转字段" =>
    "f308f48ab3a8a561b944579c66fbc73cceb612edb474e40e7dffc0d34bb583f4",
  "file:skills/test-artifact-management/references/update-lifecycle.md#遇到截断、非法/不支持的多字节编码、元素或属性带 XML 命名空间" =>
    "3feca7cfbbc080a8a64ba581360d0b0e87da47ebf9f163298e8fbb84308cce05",
  "file:skills/test-artifact-management/references/update-lifecycle.md#不得覆盖完整快照（精简模式与完整 Bitable 模式一致）" =>
    "8814b871caae13954ce36fde1ac52e8eff6cd6bf2e7aac385b91f30acee9e71f",
  "file:skills/test-artifact-management/references/update-lifecycle.md#不得计入门禁缺失套件或误阻断其余有效门禁套件更新快照" =>
    "acfd7bbbbc8204dcc42c16466b51dbaac011df7c0ec39ba3d203c8b1fe0379a5",
  "file:skills/product-rd-workflow/references/delivery-lifecycle.md#由生产事故引发的非计划部署占全部部署的比例" =>
    "59d3916764f273fba449f34a92d1493c177b5958d1381fa1b58dab03c82aa2e6",
  "file:skills/testing-strategy/references/test-code-authoring-patterns.md#必须走每栈 lint 执行器登记面处置" =>
    "372db051eba9c166833ed9cf24ba271dedca3382a73a32402c0bfb5acf471478",
  "file:skills/tighten-doc/SKILL.md#会话视角泄漏：句子立足于写作会话而非文档" => [
    "122810d3ade23e75b520baade062da1a3d36d8d46642932a8a07de37d1c1495b",
    "37bb919d2c0f341072233ac6cbff6b24b6ce09a81d590dc07ddb303d63890861"
  ],
  "file:skills/tighten-doc/references/doc-charter-first.md#也是 charter 与 Genre 两格必须先锁的原因" =>
    "478e6668e67ac69b6d534a17393a5435e885b0b2b2a4782c6eb54a4199cfc5a8",
  "file:skills/tighten-doc/references/doc-charter-first.md#反过来不成立：润色本身就是多轮收敛的" =>
    "b5675b7cc49befa24451d6cdba91e8f86b56eb3f394d31e71de1952fc5536377",
  "file:skills/tighten-doc/SKILL.md#门里若含「同类怎么做」的前提，它仍欠本条" =>
    "e00827c2f3ada3ae37fcc60767325e8368f9ae14b3e36842422966da94543486",
  "file:skills/tighten-doc/SKILL.md#歧义代词消歧：它 / 它们 / 其 必须先有名词、后有代词" =>
    "724491c27c0f85c8dbbd3d3a10a6766903669535252d301a6e180ac294f2e962",
  "file:skills/tighten-doc/SKILL.md#旧版退役只用可逆做法，本条不授权删除" =>
    "5aab658c944a78c71a4fbdb89fc25ca43cf11fb2dd7288470de45bcf3220c1fb",
  "file:skills/tighten-doc/references/delivery-face-closeout.md#放置前必须现读目标结构**：目录树 / 容器层级以本次实时读取为准" =>
    "6d2d2f9a16f427b7de149475d2655d375bda4e3adfc0e1386155fb507d51ea0f",
  "file:skills/tighten-doc/SKILL.md#逐面判定，未判定不得报「已更新 / 已同步」：**①投放与定位都要回读远端" =>
    "2e2f82459c980223997ef38419f298f6d582da6494b2b932a3ebb137849b419d",
  "file:skills/tighten-doc/references/annotation-driven-revision.md#必须全文扫同类位置一起修，不得只改被标记的那一句" =>
    "0d5388fa9bab9b24b1c8b6599a7668caaaa1f375506b178bc13bebdc6e5454c8",
  "file:skills/tighten-doc/references/annotation-driven-revision.md#不得以「修同类」为名越权改动已定内容" =>
    "789c650dbaee8d6ef3b3914c1d5ea36a45dc9e4d2ebacb7465fe4ea2386fb3dd",
  "file:skills/tighten-doc/SKILL.md#首句须准确预告本段内容，叙事或推导可按阅读目的组织" =>
    "5b8fea61fbdd0797a0ef0905aa64063f45ddd8eb6d526231bf9fdf466322298e",
  "file:skills/tighten-doc/SKILL.md#改写时新句用词不得高出原文水位、抬高读者门槛" =>
    "40cdf9d5d035c04a9d62b35c3bd78441afe6ba15e5fd5e9a245b6135b5446211",
  "file:skills/tighten-doc/references/closeout-reread.md#没有「发布前」这一刻**：每一刀落地即发布，读者随时可能正在读。触发点顺延到**最后一次写操作之后**：收工前必须把整篇（或受影响那一面）整体回读一遍" =>
    "10de0e0e46fdc192a7370a82e917d58574abbb4959432f5bc30f67ed204b2561",
  "file:skills/tighten-doc/references/closeout-reread.md#每个候选必须二选一：换成原文已经在用的说法，或当场用一句白话把它解释掉" =>
    "516fcaed5793c361ec9a9b028a2fa2400c4f4526898803b90643c2028dcdf7b9",
  "file:skills/tighten-doc/references/closeout-reread.md#必须把本轮**新写的句子**单独拎出来单独看" =>
    "906fa6ec77bd4d22a77e9866fb56f7f178461b2a9097d38cd65f5768dd5e2345",
  "file:skills/tighten-doc/references/closeout-reread.md#逐个术语查它**在改动之前的文本里**出现过没有；不得拿改完的文档做对照，否则新词自己就在里面，永远查不出候选。没出现过的就是候选" =>
    "4f29d847d43b248dc831b9fb711d9d1407027f743625c371dacc7ecc667550a6",
  "file:skills/tighten-doc/SKILL.md#清除 AI 腔、广告腔、宏大意义词、动词堆砌、模糊归因或套路结尾时，必须加载" =>
    "3b526bdd3d2b0020df48c112d72a80f7ffdae7a25004799f80715e8a69e22e90",
  "file:skills/tighten-doc/SKILL.md#改写任何断言的口气、措辞或主张状态前" =>
    "9322537ce7e4ff342d6e8feb181150067d85de7444d5c27f15a287208c7c5ce3",
  "file:skills/tighten-doc/SKILL.md#每次调用都必须先读两份细则，不按场景挑" =>
    "83294e3c0d1455c6f9462ac2a8865fe556d584cef53c4c91175249753b189193",
  "file:skills/tighten-doc/SKILL.md#在哪个词、哪句话会停下来问或误解" =>
    "c5e3c014ac24095b9d3df4171f531d7289c47f43801f34b5f7c974a7a76905a9",
  "file:skills/tighten-doc/SKILL.md#当自己是第 1 问写下的那位读者" =>
    "26235e4debb7af8a99d723bba87aba5e1dfb17b2eda19bacc9a881d2091ebd54",
  "file:skills/tighten-doc/references/writing-judgments.md#素材没给启用日期，不能编一个，也不能说成" =>
    "181a222bd6ae75a5dd8d3804488269d50fe6d09e20b2b123c6b53fcb18fc6ec3",
  "file:skills/tighten-doc/SKILL.md#第一次出现时说明它是什么、干什么用" =>
    "d48d12775cdb0673c048eb0a393120cfffc19aaed86bfc46a425c1d98ec2b5e5",
  "file:skills/tighten-doc/SKILL.md#动笔前把原文每一项（指标、步骤、规则、例外、链接、目标" =>
    "11312238bec247237cf7e275d7be039c8e9327feafcc057978ebe364130b2b29",
  "file:skills/tighten-doc/SKILL.md#每条新消息，必须把页里受影响的地方都改到" =>
    "65cd87c75c397474adc9cd2a62208be79acb61bf958ce89e15604dcc12224c18",
  "file:skills/multi-perspective-research/references/public-data-acquisition.md#证实不了就进待核验清单，不得因为「复检过了」而升格为结论" =>
    "1719c7ed294e666a7a48c10aa7f0a61895c9116d879d5aa376fd68c341ffc807",
  "file:skills/multi-perspective-research/SKILL.md#形式超出证据时必须改结构，免责声明删除判据见" =>
    "9b3d777a06375b8fdba9e61f36ef4d688ac7463fab3baf184954883e5432ab12",
  "file:skills/multi-perspective-research/SKILL.md#宿主另外装了深度调研类技能时，必须仍走本流程" =>
    "21355a2200822cc42b67b52b78a391d122af98ce07e5863d7244c9bb07bc2632",
  "file:skills/worktree-isolation/SKILL.md#已推送 / 挂着 MR / 别人可能在上面工作的分支" => [
    "c11c6a25f5eeab465dc7b5ed5db6bc20b3008fbad05eeef633dcd691f94f8386",
    "5acc3d93b6d9089ea74502fbc6476e579a0a50b89a042349469d8c39791c82b4",
    "5a218adadc76013f6c0fb903b10e828a955af085382868ff7da70c7dddf9e726",
    "cf5774fda9f6c864e232e46a16bad25f7b8d9b3df1c6b4117c97b66c3c7e8d0f",
    "eb24df57013e7cfe2f4d8c84c6a9ac7ed5c1411983ccd6bdb273d3c9a04a7213"
  ],
  "file:skills/worktree-isolation/SKILL.md#右侧（远端独有）非" =>
    "3cb673b64e551f3a0fcd1266e8d632c13589461a7f8e0549fecc5cbdc9a079f0",
  "file:skills/worktree-isolation/references/merge-and-teardown.md#禁止整批执行" =>
    "45c81ece35b77736e855525f9c5f94ad4afcffd5e0d8abfc0a92693419411f66",
  "file:skills/worktree-isolation/references/merge-and-teardown.md#只按用途判断，不看分支名" =>
    "3d99aea3fb6b8e924474a2661595fd7610ec4b8b5fa04fb39f9b3306e80e8cb7",
  "file:skills/worktree-isolation/references/hook-authorization.md#一次登记在会话内一直有效" =>
    "45115aac22da0cab0a5232ea073cd65c1c9a6e22580c67dbcf355a6f660c1bf9",
  "file:skills/worktree-isolation/references/pre-merge-landing-checks.md#更新后跑哪些测试也由碰撞集决定" =>
    "97d370771b140d5ace1d7d6da0d98c4516a86665cfd38bd826b1b81cdd804eeb",
  "file:skills/code-review/references/development-completion.md#the user's language unless the repository contract sets one" => [
    "934a9e010de1e2ba272c85661fd2874325f78d410fa5dd3d919df1ab5d48b1c0",
    "c78a6abb2dcafff2eefc61dc37340af3f1a0b5d423b04e17414e1e5aef143720",
    "57ba0c59ab78fe0a63c153342d1df6577d51239609895d9992064865a2cf70bf",
    "312c737076bb664a262a956278f064697513b7d8d5e80ee12b3d7bde42ec2ce3"
  ],
  "file:skills/worktree-isolation/references/merge-and-teardown.md#当前宿主、后续钩子" =>
    "e9a00ffa9803262def64cc13383022347c6ffedde08bac4fc804f7230f2e02d1",
  "file:skills/worktree-isolation/references/merge-and-teardown.md#不留给“下一个会话”" =>
    "d958f65eefa9a33cc036f408eaa75ecaf6d777e092a3632c81645c6240093102",
  "file:skills/worktree-isolation/references/merge-and-teardown.md#执行清理的本会话不算这种进程，不得把它报成 blocker" =>
    "b3d121abf3bf367050bb6db23db6c43cc459b640fb72e6e98d55cc81a73afada",
  "file:hooks/host-input.py#their own instruction makes its intent and target" =>
    "3922566f5bd9fbf666f63c152756b1f7929e162ae68d6bbb8120d0cdd0a20d7d",
  "file:skills/code-review/references/development-completion.md#no further reviewer call when it only fixes findings below P0/P1" =>
    "73af10f3442cccb8ed9a0fd677317a7bef43770bd71adc2c91d3ccc756570b0e",
  "file:skills/skill-extraction-workflow/references/dual-track-review-gate.md#After five delta passes a still-open P0/P1" =>
    "44d4bf30abb863fd031f4bc47b12d1a3685062514ca3e344481f7faa1598bc5e",
  "file:skills/product-ui-ux-design/references/external-ui-ux-quality-benchmarks.md#Disabled semantics are real, not painted" =>
    "729839dab2f900b92a3f7e866eb6602eb5261c112d39973d9eb470a797f8ca41",
  "file:skills/product-ui-ux-design/references/external-ui-ux-quality-benchmarks.md#predictive-back geometry routes to" =>
    "6847e68f062c2fe65a32f34bc743a6162a4e245a3a5d858c020faa841868f929",
  "file:skills/product-ui-ux-design/references/external-ui-ux-quality-benchmarks.md#Interaction-state matrix is complete" =>
    "9671789a4bac36787dc26965ca03c98c7ab1c10de3312c6792587cb34e7c548e",
  "command:skills/skill-extraction-workflow/scripts/test_validate_extraction_review_state.sh" => [
    "da20ca2ada11f70a55bbfbffde84a80d0a8a8a46c9e4010a96a9614ca854fd34",
    "b8eede70a62910f0a7f2d11cfd854537c3450889bc294cfc933b37f2a13c55b8",
    "1c575fdad17f3fca00569832d487dcf0ac0f28fe5f8fb4bfa21e784d9111a243",
    "b40a21a554cbc8bb3484c345160403a69f1cfb0b41702559fc2442572f52afce",
    "0579ef1411fc866c0e612f9475634f073cfc0e0be429482ee9e8b4fd7abafe10"
  ],
  "command:skills/skill-extraction-workflow/scripts/test_review_ledger_binding.sh" => [
    "0579ef1411fc866c0e612f9475634f073cfc0e0be429482ee9e8b4fd7abafe10",
    "fdb08300002289dc5b3d0bcd279589ec8eca7dd5d3b14f0b7b079d34372b41f7",
    "4a593029ba36b128519adeb8a3b9cbee32053caec7953c884ad587efaf88a3aa",
    "f56d544525a45d0b26e8752eec4f2ff516239c3ca866df600506ea3ccb39f4b2",
    "6f3b518a04ea8c20adc1ec3cf377a7eda2ef775903354cf54bed59268a8332b4",
    "dfa47eac33add5ce0a7a73ce237b8bf4a1589bd325eb34b4531e25f9adbb574d",
    "c6e6f74ca2407db2d98124e0517e6d70fae6f9df669f190bb7336ab76f13eb56",
    "16f862e9df7fea0ea817e392e78e561690b0120f97125c2db5f7c7b987154385",
    "c450336b8031f4ea9b3a614db3908b1f21c37559098b4e24672947172bb42de4",
    "aaa569c4934575aae78c2a3901ef44696501ee56d0cb700bfa2559ac79677d6c",
    "a9a2484c102a9392ffa00edc684b8feddea9ccc6a881d35433c72594e72959c5",
    "f9cfc29b561d55da7838d371f1307bf015822bdea2961cfb6dd0b6da6232eede",
    "1e769efadec0325d53de5d0c1023eea675499d9d67b086bcfc4c507ca0f25dac",
    "749ef2d63c4dda83e3885b7c2dfaedc9f2970dc09ae310082ad5367bc322cebc",
    "2402bf5b6b7a00aba5e6200c47277bdf6bb65e4d255f8126b8615eb9d1168545",
    "7f68e4204587602d53d135152d9a0b4fa7e8da1cc0c43f02813debb8c3a99528",
    "0d7e1a6de3ced156e54b9a50737835f49c424846e86adf28f1b19a1aa46f0f5a",
    "2c894914dd47b1764c63bd525891246c8adcb14b0f00c446e84e28320451a213",
    "0ab74921c2222979701499bc12d53c5a0942f51a7b1dd3a090ef58e83cea42f9"
  ],
  "command:skills/skill-extraction-workflow/scripts/review_ledger_binding.py" =>
    "6216104a650a7c30f78d0163d0a7cde37c9d809eb5967f291a30ebd516b1e337",
  "file:skills/skill-extraction-workflow/references/dual-track-review-gate.md#Sum spent rounds across all chains before opening one more" =>
    "988cd8128ee6f93b4ea5a0cc8ada170401a1790831b2cd7b95a79642a76f1112",
  "file:skills/skill-extraction-workflow/references/dual-track-review-gate.md#accumulate every fix unapplied, run the challenge on the frozen" =>
    "d999fadd8e3778bfdb9d54d34d3cabf965547ed39448a6ffba5e8310ca151612",
  "file:skills/skill-extraction-workflow/references/extraction-quickstart.md#still owes the two-round chain before it can land" =>
    "bf1fa382021b079b200b6d8d367e407bd0adbbac1d862e22d78062d83906c05e",
  "file:skills/skill-extraction-workflow/references/extraction-quickstart.md#must exclude every evidence JSON the round has already added" =>
    "d762cbab094279d26461843dfe12c5dd28ae41a1e9a40b7ae9f7f806fee51c36",
  "command:skills/skill-extraction-workflow/scripts/check-parallel-stack-parity.sh" =>
    "4e476a5f137ec3add88696125b6eb0f6941afd388dd356bf129f28caa573e5a2",
  "file:skills/nodejs-service-dev/SKILL.md#Do not borrow the Go or Python architecture skill" =>
    "470e4e4c375afa3f5cce3be6d7e4899c3637b2954f20aacddaad2e7d4d3fef37",
  "file:skills/defect-diagnosis/SKILL.md#must not be filed under a sibling stack's architecture skill" =>
    "0976c129bfec4c415fc1a0e0e06ce59954bdac348b82363c61670d0daa5a0fdf",
  "file:skills/llm-inference-integration/SKILL.md#never to a Node architecture sibling" =>
    "fb4cf36af0fd812d9581129e8ac53ed4bc7fae17ab6b73ae209ca924eb49916c",
  "command:skills/code-review/scripts/codex_review.sh" => [
    "6e022b57b18aa839d3783d0c0a86b5fb2e68ec1a13cfdb10159c39c29f808a09",
    "8cd54086a44cf795e7cada8d7c7f306fa54125c2ce3196a764e6bb5145f0789a",
    "3d1483da033db78392823c26d7cd12fa025ca03937f38cc5244f85967d27ceb4",
    "f5914eb88de6fb64071202b938439fd48d72d94155a1798045fa34e34f032e6a",
    "ab16109673347cc8d5a4c656a7b5d8e7659a2c2acdd0a4d221c21b1745220be8",
    "ee842c3711f2bfa6a8a546add50a96a12461b711455dd46e6b075fbd204c7145",
    "69bfb1cea216c3778aaacb976519187db7a35980132b8eebcd9f09996c1aee25"
  ],
  "command:skills/code-review/scripts/claude_review.sh" => [
    "dda3a5a4de7d888a7f81aaceb115cc463af56a1fea9f8522e519d06e124fc44f",
    "aa7d1f75b82930199badf937b710eb70e56c02be7be531e1c374e368470b8547"
  ],
  "command:skills/code-review/scripts/test_claude_review_probe.sh" => [
    "a9a07b6248a668961fa2de7fb62c601041364975e97276fabc526109d8d116f1",
    "db7b592410218cc8e682d362fb65f1ccb93657ed3876701b572a9271bd291380"
  ],
  "command:skills/code-review/scripts/test_classify_envelope.sh" => [
    "ad77b2f500b89851ef264a55b0db7ad94dc64d4bf375ad9cbde55b046758e7ca",
    "b19a241db285bd641806c38d5b667a4d8e00339dda1fb728fc157ad0f720e411",
    "49658ea14f60be8afc2128f57ef850beaafd1bcf060c25d000b23ea653624828"
  ],
  "command:skills/code-review/scripts/test_parse_review_json.sh" =>
    "d02b4634138f487feb13be9f3452df535d17ffe36e9c4c57f6f7876395baa96b",
  "command:skills/code-review/scripts/opencode_review.sh" => [
    "ac509a7fe7c167b952397bda7a19347d0eb0b9a903cd4ea45ff864a5fb8aab5e",
    "11c11818acb0601614918792acf7970faba68e4de1837183ae675219703c5c93"
  ],
  "command:skills/code-review/scripts/parse_opencode_review.py" =>
    "ad533dcb517fc51497ca76208c729511205d0d4a1fb5b1cc72b505f9345a9082",
  "command:skills/code-review/scripts/test_egress_schema.sh" =>
    "d1b84b431c1ca9e46d0f57917bff7c6c4e96077c062fdf2035ee588f8ea809c2",
  "command:skills/code-review/scripts/test_opencode_review_retry.sh" => [
    "9c931935a38cc2d576b5df8c1e7f3c43aa63f0375784b3c685a573a3cd54edc0",
    "017090f29faceec95675d94005856660ab103d5f3e763477d36d5df307aa5e99",
    "18d5989db6cdbd04a7594e814dbb00dc0944ac636c72a0aea4854eb625a4cee6",
    "d8149267f5b381df79e96f73c9941db09e22c27e73a7adfe20a236f136a3037e",
    "34fcf188b55b8610b37f0dfeca038fcdf028adb063962abf43f168cb799f76c2",
    "ee5d4330335856a554829f34492cebcc591631dd96bf7ffe7cfee4841840c1a0",
    "6f580259f803ed130c5dbda655f7d71edc8ff0124386d3250f2b4f8d34f5f88e",
    "aeb7ce0b4939f96a3eca0478eb5b5e773dcb7625b26b7460f823319fc6f2d681",
    "64fa8c780bf6a51bfa1cd93cb08fbcb04c03958dbeecaa7d02c44da378af3fd8",
    "3679b1ee5186aaa208de13aeacc9bbb9a0da742bc516c6cec3828af0aa264f81",
    "908ac4ac1370358f589c7d2ad1a38c56c4b2ecb93b7577a74c67f4f98ae78f4f",
    "1bbf6245b5f2e4ce2acbb7b4314c11a902783732a7d9c2931436f9a2016752bd",
    "cee19f4253522df58799ea871c9f5b37c06bfa709645ef7a2ed71952cba03e61",
    "06e370d8c2aeb5baa1a0db3ce86232a8332aaca0112241c9edd4e1db088fd2c6",
    "e3e8ee8aa1667fea9558aa24f32e37403ec9679b62bb368e73733487c846b6d8",
    "2b12dc404046026b06d94f1cdba6a36082ff1282786b10fa3cb401820f369800",
    "9df44c33cbbdb656e53515cf1365e98d856ae3cc9de12b20b64430c55ec59ab1",
    "eb07215ab816d42762af176829e75b02a0ca72b8444a5d5c7347225a129e2178",
    "a6461bf2054a3be4d25a673b7252f65bd3c98d88770dabca633053032a9650d7"
  ],
  "command:skills/code-review/scripts/kimi_review.sh" => [
    "f3001c2d3a96e85988a73c1c22b99d26a8eaeadf61773d99764f777b120dea86",
    "4fef4e8225a95e587a134e43745d6473737bc7c766fe402b1e8e0eec08e9ff6c",
    "12f3c991c11253ee99390bd87e1bb0628adc072b8c20f56610ca0bef54471b2f"
  ],
  "command:skills/code-review/scripts/parse_cli_review.py" =>
    "13cd531e46ebdd1d02329e40a6457dc246eb285d210ffed575089dbe43956287",
  "command:skills/code-review/scripts/test_cli_review_wrappers.sh" => [
    "1e87cf4be9a903b65ba7cb9a8925aa5b0ca58cfe720613f9eb4db580ad69139e",
    "52947508e4c6e7e20151e4c1f30f41427a0c82e331db8c3f03a3a117621d62d2",
    "fad79cec71f81a40c1995d7fa4514ee3209c13c3a35d0bfd3fee8cb09a45ae3e",
    "be358bcec40e2f781f81587bf809707eb371898af8cf78d5941bb7deaae113f1",
    "993dba7cd8a60c801a3c91b08b541ede9c39c9fd077dc69b2a4785eea11faf56",
    "38aa0024ea0c3d73ff6dfed0b23a2001a02e44873aaf257bc00bb583ae7e9561",
    "377667cec0515ec32277609e9b50d954ef326f72d55fcabb7476134d49bff36a",
    "bced6c784da7022aae115470be6213f25ee48dc0177a57eb17f9de28178d7b14",
    "f0dc5e00f8f362f96e4c5de04b2137446fed9788aca13f337934aaec1bbeefcf",
    "58aca01ae50d8956cb6858fe56baeeb338048d7e3eb4f5b7821e4671a48a32f0"
  ],
  "file:skills/product-rd-workflow/SKILL.md#Create or reuse only the requested resource" =>
    "f0be01b2092e1afc3062d1f1b4e6765e903ee89c1abb9e4388fe6d5d95024c17",
  "file:skills/product-rd-workflow/SKILL.md#must read `opted-in: yes`" =>
    "2c406c3d6ac1191ac13b613e35be919b9d7009f809fddd2a3d4a1d3197edcf17",
  "file:skills/product-rd-workflow/SKILL.md#merely because it is a command" =>
    "816c0978533886d6df16559f1074605a150be188011a5ad7e85a80ef63c03fee",
  "file:skills/product-rd-workflow/SKILL.md#you must use the R&D standards checklist in Workflow" =>
    "a9297cb087915b586ae50965cc5b1e1a98a0d56b68cba601fe419806c7e4cca3",
  "file:skills/product-rd-workflow/SKILL.md#explicit stop/pause needs no reconfirmation. A `continuing:` outcome" =>
    "72e65c368c03afde35de946d74e738f0f0eec38e7fbb567f86a2fb92818c1265",
  "file:skills/product-rd-workflow/SKILL.md#form and classifies the turn `interim`" =>
    "d83ac81bac6c6d6f706868ccafce65bc604d0ba7fb3b585b3eb957a53393329e"
}.freeze
# TRUST BOUNDARY. The count answers "one row"; it cannot answer "WHICH row", so
# it is paired with the digest of the citing row in EXEMPT_ROW_DIGESTS above.
# An earlier version of this comment argued the opposite — that no stable
# identity exists because any candidate drifts or must be regenerated by the
# author it constrains. That was wrong for a digest specifically: the ledger is
# append-only, so rows added elsewhere do not change this line, and the failure
# this defends against is an accidental reflow or a repurposed row, which reds
# without anyone touching code.
# What it does NOT defend against is an author who edits EXEMPT and its digest
# together — a visible code change under normal review, the same posture the two
# legacy anchorless entries have carried since they landed.
fence = nil

File.foreach(register_path).with_index(1) do |line, lineno|
  # Same CommonMark rule as strip_fences: a naive boolean toggle would close a
  # ```` fence on an inner ``` run and then treat the REAL closing run as an
  # opener, silently skipping every live row after it.
  if (m = line.match(/\A\s{0,3}(`{3,}|~{3,})/))
    run = m[1]
    if fence.nil?
      fence = run
      next
    elsif run[0] == fence[0] && run.length >= fence.length
      fence = nil
      next
    end
  end
  # Only table rows carry declarations; fenced examples and narrative prose do
  # not, and treating a documentation example as a live locator would be an
  # unrepairable false positive.
  next unless fence.nil?
  next unless line.start_with?("|")

  # `(?<!`)` skips an inline-code mention such as `` `firing-path:` `` — that is
  # prose ABOUT the key (this file's own methodology rows do it), not a
  # declaration, and must not be demanded to yield a locator.
  line.scan(/(?<!`)firing-path:\s*([^|;]*)/) do |(value)|
    locators = value.split(/,(?=\s*(?:file|command):)/)
                    .map(&:strip)
                    .select { |l| l.start_with?("file:", "command:") }

    # A declaration that parses to nothing is not "clean" — it is a row whose
    # firing evidence this gate silently failed to check.
    if locators.empty?
      malformed << [lineno, value.strip]
      next
    end

    locators.each do |locator|
      locator_count += 1
      anchor_waived = EXEMPT.key?(locator)
      if anchor_waived
        exempt_uses[locator] ||= []
        exempt_uses[locator] << lineno
      end

      kind, _, rest = locator.partition(":")
      if kind == "command"
        rel = rest.strip
        target = File.join(root, rel)
        if !syntactically_contained?(rel)
          unresolved << [lineno, locator, "path escapes the repository"]
        elsif !File.file?(target) && anchor_waived
          # A waived command locator names an executable a superseding round
          # deliberately retired; its absence is the recorded retirement, and the
          # digest check below still pins which historical rows may cite it.
          next
        elsif !File.file?(target)
          unresolved << [lineno, locator, "executable not found"]
        elsif !resolves_inside?(root, rel)
          unresolved << [lineno, locator, "path escapes the repository"]
        elsif !File.executable?(target)
          unresolved << [lineno, locator, "not executable"]
        end
      else
        rel, _, anchor = rest.partition("#")
        rel = rel.strip
        anchor = anchor.strip
        if anchor.empty? && !anchor_waived
          unresolved << [lineno, locator, "file locator carries no #anchor"]
          next
        end
        if (moved_to = moved_paths[rel])
          moved_uses[rel] += 1
          if File.exist?(File.join(root, rel))
            unresolved << [lineno, locator, "moved-path entry is stale: #{rel} exists again, so the recorded " \
                                            "relocation is ambiguous — retire the entry or remove the old file"]
            next
          end
          moved_lookups[[lineno, locator]] = moved_to
          rel = moved_to
        end
        target = File.join(root, rel)
        if !syntactically_contained?(rel)
          unresolved << [lineno, locator, "path escapes the repository"]
          next
        end
        if !File.file?(target)
          unresolved << [lineno, locator, "file not found"] unless anchor_waived && DELETED_PAGES.include?(rel)
          next
        end
        if %w[.rb .sh .py].include?(File.extname(rel)) && !anchor_waived
          # Match the basename WITH its extension at a non-word boundary. The
          # stripped stem matched anywhere was trivially satisfiable: `run.sh`
          # became `run`, which any `run_tests` identifier or prose mention
          # cleared, so a decayed anchor read as reachable and this stayed quiet.
          # Reachability is either a literal mention of the file, or a runner
          # that sweeps its directory with a wildcard -- `for t in dir/*.sh` names
          # no basename yet fires every file there. Missing the second shape is a
          # FALSE ALARM on a live locator, which the acceptance bars, so both count.
          reachable = reachable_cache.fetch(rel) do
            needle = /(?<![\w.-])#{Regexp.escape(File.basename(rel))}(?![\w-])/
            dirn = File.dirname(rel)
            sweep = /#{Regexp.escape(dirn)}\/[^\s"']*[*?]/
            # FNM_DOTMATCH is required, not cosmetic: the yml/yaml shapes this glob
            # seeks live in .github/workflows, and without it the glob never
            # descends there -- a target fired only by CI read as unrunnable.
            runner_corpus ||= build_runner_corpus.call(root)
            reachable_cache[rel] = runner_corpus.any? do |cand, body|
              next false if File.identical?(cand, target)
              body.match?(needle) || body.match?(sweep)
            end
          end
          unrunnable << [lineno, locator, rel] unless reachable
        end
        if !resolves_inside?(root, rel)
          unresolved << [lineno, locator, "path escapes the repository"]
          next
        end

        next if anchor.empty? # exempt legacy locator: existence checked above
        # An EXEMPT entry that names the anchor waives the anchor-CONTENT check
        # as well: the rule was deliberately relocated, so the recorded text
        # will never sit at this path again and the append-only row cannot be
        # repaired. File existence (checked above) still applies, so deleting or
        # renaming the target still reds, and the use-count check below stops a
        # NEW row from inheriting the waiver by quoting the retired locator.
        next if anchor_waived

        entry = (target_cache[target] ||= begin
          raw = File.read(target)
          { raw_body: raw, body: nil, slugs: nil, ruby_info: nil, digest_map: nil }
        end)
        if anchor.start_with?("line-sha256:")
          encoded_line_sha256 = anchor.delete_prefix("line-sha256:")
          expected_line_sha256 = encoded_line_sha256.delete("-")
          unless expected_line_sha256.match?(/\A[0-9a-f]{64}\z/)
            unresolved << [lineno, locator, "line-sha256 anchor is not 64 lowercase hex characters after grouping"]
            next
          end

          unless File.extname(target) == ".rb"
            unresolved << [lineno, locator, "line-sha256 target language has no code-token classifier"]
            next
          end

          ruby_code_lines, ruby_reachable_lines, ruby_parsed =
            (entry[:ruby_info] ||= ruby_line_classification(entry[:raw_body]))
          digest_map = (entry[:digest_map] ||= begin
            map = Hash.new { |h, k| h[k] = [] }
            entry[:raw_body].each_line.with_index(1) do |source_line, line_number|
              normalized_line = source_line.strip
              next if normalized_line.empty?

              map[Digest::SHA256.hexdigest(normalized_line)] << line_number
            end
            map
          end)
          digest_lines = digest_map[expected_line_sha256]
          next if digest_lines.any? { |line_number| ruby_reachable_lines[line_number] }

          if digest_lines.any? { |line_number| ruby_code_lines[line_number] }
            reason = if ruby_parsed
                       "line-sha256 source line is not statically reachable"
                     else
                       "line-sha256 target Ruby did not parse"
                     end
            unresolved << [lineno, locator, reason]
            next
          end

          unresolved << [lineno, locator, "line-sha256 source line absent from target"]
          next
        end
        body = (entry[:body] ||= strip_fences(entry[:raw_body]))
        next if body.include?(anchor)
        slugs = (entry[:slugs] ||= heading_slugs(body).each_with_object({}) { |s, h| h[s] = true })
        next if slugs[anchor.downcase]

        unresolved << [lineno, locator, "anchor text absent from target"]
      end
    end
  end
end

# Over-use of a waiver is a violation, reported against the EXTRA citations only
# (the first use is the historical row the waiver was written for). Reporting
# every use would red the legitimate row and leave no repair path in an
# append-only ledger.
# Over-use of a waiver is a violation, reported against the EXTRA rows only
# (the first row is the historical one the waiver was written for). Reporting
# every use would red the legitimate row and leave no repair path in an
# append-only ledger. Distinct ROWS, not raw citations: one row that happens to
# name the same retired locator twice is still that one unrepairable row, and
# counting citations would false-red it.
register_lines = File.readlines(register_path)
# The digest table is INJECTED, not self-calibrated. An earlier version enabled
# the layer only once some recorded row still matched, so that a synthetic
# fixture ledger would not red — but that made "rewrite every waived row at
# once" disable the whole layer, which is precisely the case it should catch.
# Production takes the built-in table and enforces it unconditionally; a test or
# a repository vendoring this gate supplies its own table (an empty one means it
# binds no waivers). Injection is a declared seam, visible in the environment and
# never set in CI, rather than an inference the gate makes about which ledger it
# is looking at.
digest_table_path = ENV["REGISTER_FIRING_PATH_EXEMPT_DIGESTS"].to_s
exempt_row_digests =
  if digest_table_path.empty?
    EXEMPT_ROW_DIGESTS
  else
    begin
      parsed = JSON.parse(File.read(digest_table_path))
      raise TypeError, "not an object" unless parsed.is_a?(Hash)
      parsed
    rescue StandardError => e
      warn "register_firing_path_exempt_digest_table_unreadable: #{digest_table_path}: #{e.message}"
      exit 2
    end
  end
# The seam is usable but never silent: an injected table can only ever be weaker
# than the built-in one for this ledger, so a run that used it is not a clean
# landing — including the case where a test environment leaks into a real run.
# The caller keys off this line and downgrades to interim; without it the seam
# would be a quiet bypass of the digest and missing-row layers.
unless digest_table_path.empty?
  puts "register_firing_path_exempt_digests_injected: #{digest_table_path} " \
       "(built-in waiver-row bindings not enforced; this run is interim, not clean-landing)"
end
# Iterate the EXPECTED entries, not only the ones still cited: a waived row that
# was DELETED leaves its locator out of `exempt_uses` entirely, so a loop over
# observed uses would never look at it and the run would report success while a
# recorded historical row silently vanished. Only meaningful once the digest
# layer is calibrated to this ledger; on a foreign register every entry is
# legitimately uncited.
exempt_row_digests.each_key do |locator|
  next unless (exempt_uses[locator] || []).empty?
  unresolved << [1, locator,
                 "EXEMPT entry has no citing row in the ledger; the waived historical row was deleted " \
                 "or its locator was edited, so the waiver now covers nothing — restore the row, or " \
                 "retire the EXEMPT entry and its digest in the same change"]
end

exempt_uses.each do |locator, linenos|
  rows = linenos.uniq.sort
  # A waiver binds either one row (a digest string) or a fixed set of rows (an
  # array of digests): a retired script or rule that several historical rows
  # cited is still one retirement, and each of those rows is named by its digest.
  expected = exempt_row_digests[locator]
  expected_digests = expected.is_a?(Array) ? expected : [expected].compact
  # How many rows a waiver covers is a property of the waiver, so it is read from
  # the built-in table even when a test injects its own identity table.
  builtin = EXEMPT_ROW_DIGESTS[locator]
  builtin_rows = builtin.is_a?(Array) ? builtin.length : (builtin ? 1 : 0)
  allowance = [expected_digests.length, builtin_rows, EXEMPT_USE_ALLOWANCE].max
  if rows.length > allowance
    rows.drop(allowance).each do |lineno|
      unresolved << [lineno, locator,
                     "EXEMPT locator cited by #{rows.length} rows (allowance #{allowance}); " \
                     "a waiver covers the recorded historical rows starting at line #{rows.first}, " \
                     "not a new row quoting the same retired locator"]
    end
    next
  end
  # The count says how many rows; the digests say WHICH rows. Without them,
  # deleting a historical row and writing a different claim that cites the same
  # locator keeps the count and silently inherits the waiver.
  if expected_digests.empty?
    # A waiver with no recorded row identity keeps only the use-count layer,
    # which cannot tell a rewritten or repurposed row from the one that was
    # waived. On the BUILT-IN table that is a silent downgrade, so a new EXEMPT
    # entry added without its digest fails here rather than quietly landing
    # weaker than its siblings. An INJECTED table is the injector's declaration
    # about its own ledger — the missing binding is the point, and that run is
    # already downgraded to interim by the announcement above.
    if digest_table_path.empty?
      unresolved << [rows.first, locator,
                     "EXEMPT entry has no recorded citing-row digest; every waiver must bind the row it " \
                     "covers — add the row's SHA-256 to EXEMPT_ROW_DIGESTS in the same change"]
    end
    next
  end
  remaining = expected_digests.tally
  mismatched = 0
  rows.each do |lineno|
    actual = Digest::SHA256.hexdigest(register_lines[lineno - 1].to_s.rstrip)
    if remaining[actual].to_i.positive?
      remaining[actual] -= 1
      next
    end
    mismatched += 1
    unresolved << [lineno, locator,
                   "EXEMPT citing row does not match the waived row (digest #{actual[0, 12]} not recorded); " \
                   "a waiver covers specific unrepairable historical rows, so a rewritten or replaced row " \
                   "does not inherit it — restore the row, or land a new waiver entry with its own digest and reason"]
  end
  # A rewritten row is already reported above; only rows that are gone entirely
  # are left to name here.
  missing = remaining.values.sum - mismatched
  next unless missing.positive?
  unresolved << [rows.first, locator,
                 "EXEMPT entry has no citing row in the ledger for #{missing} of its #{expected_digests.length} " \
                 "recorded rows; a waived historical row was deleted or its locator was edited — restore the row, " \
                 "or retire its digest in the same change"]
end

# A moved-path entry nothing cites is dead configuration: either the row it served
# was deleted from an append-only ledger, or the entry was added speculatively.
moved_paths.each_key do |old_rel|
  next if moved_uses[old_rel].positive?

  unresolved << [0, "file:#{old_rel}",
                 "moved-path entry has no citing row in the ledger; retire the entry in the same change"]
end

# Both groups print before exiting. Bailing out on `malformed` alone would hide
# every unresolved locator and every EXEMPT over-use in the same run, so a fixer
# would have to rerun the gate once per class to discover them.
unless malformed.empty?
  warn "register_firing_path_malformed: a firing-path declaration parsed to zero locators"
  warn "  cause: the value is not `file:<repo-relative path>#<anchor>` or `command:<repo-relative path>`."
  warn "         An anchor containing `;` or `|` is truncated by the cell grammar — reword it."
  malformed.each { |lineno, value| warn "  #{REGISTER}:#{lineno}: #{value.inspect}" }
end

unless unresolved.empty?
  warn "register_firing_path_unresolved: a recorded firing path no longer resolves"
  warn "  cause: the anchored rule was moved, reworded, or deleted after its row landed,"
  warn "         so that row now asserts firing evidence that does not exist."
  warn "  fix: restore the anchored text at its recorded location, or (when the move was"
  warn "       intended) append a superseding row and add the old locator to EXEMPT with a reason."
  unresolved.each do |lineno, locator, why|
    looked_at = moved_lookups[[lineno, locator]]
    where = looked_at ? " (relocated; looked at #{looked_at})" : ""
    warn "  #{REGISTER}:#{lineno}: #{why}: #{locator}#{where}"
  end
end

unless unrunnable.empty?
  warn "register_firing_path_unrunnable_target: ADVISORY -- an anchored executable has no runner"
  warn "  cause: the anchor resolves (its text is present) but no entry point outside specs/"
  warn "         names that file, so nothing can execute what the row claims fires."
  warn "  fix: point the row at a live command, or supersede it if the mechanism retired."
  unrunnable.each do |lineno, locator, rel|
    warn "  #{REGISTER}:#{lineno}: #{rel}"
    anchor = locator.split("#", 2)[1]
    warn "      anchor: #{anchor}" if anchor && !anchor.empty?
  end
  warn "  covered runner shapes: *.{sh,py,rb,yml,yaml} and **/{Makefile,makefile} outside specs/ and .git/,"
  warn "    matched by literal basename or by a wildcard sweep over the target's directory. NOT covered:"
  warn "    Rakefiles, extensionless bin scripts, and `find <dir> -name` style invocation — a target fired"
  warn "    only through those reads as unrunnable here."
  unless skipped_runners.empty?
    warn "  #{skipped_runners.size} candidate(s) were unreadable and skipped; if a named row is fired only by"
    warn "    one of those, this report is a false alarm rather than a decayed anchor."
  end
  warn "  advisory only: this never changes the exit status."
end

exit 1 unless malformed.empty? && unresolved.empty?

# NO zero-locator self-check here, deliberately. Two rounds of it each shipped a
# false RED: as a caller-side non-zero floor it red a legitimately
# declaration-free register, and as a marker count here it red a register whose
# only declaration-looking row was a fenced example — because any oracle cheap
# enough to be independent of the row/cell parser is also too cheap to tell a
# live declaration from an illustration of one, and any oracle that CAN tell
# them apart has re-implemented the parser it was meant to check.
# The threat it chased is "the parser stopped recognizing the ledger", which is
# a code defect in this file, caught by the resolution suite's own RED cases
# (an anchor mutation must turn the gate red) rather than by the gate grading
# its own eyesight at runtime.

# Visibility only, and printed BEFORE the terminal line: the checker's contract is
# that the last non-empty stdout line is the ok token in its exact shape.
moved_total = moved_uses.values.sum
puts "register_firing_path_moved_paths_used: #{moved_total}" if moved_total.positive?
puts "register_firing_path_resolution_ok (#{locator_count} locators resolved)"
