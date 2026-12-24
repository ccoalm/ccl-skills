#!/usr/bin/env ruby
# frozen_string_literal: true
# 042 batch 2: a three-arm probe for deletion candidates.
#
# conflict_arms.rb cannot be reused. Its validity gate is built for a *positive* result and wants
# the old arm to have room to fail. When a deletion is tested, the arm that has the rule should
# score close to full marks, and the ceiling gate would wrongly call it invalid.
# "Deleting it changes nothing" is a claim about a missing difference, so it needs a *positive
# control arm* that proves the probe can detect a loss.
#
# Arms:
#   full            the complete group
#   minus_candidate without the candidate for deletion
#   minus_control   without a line known to carry weight, tracked by *another marker*
# Verdict:
#   the control does not drop            -> INVALID_APPARATUS (the probe detects no deletion at all)
#   the candidate drops                  -> LOAD_BEARING (cannot be deleted)
#   the control drops, the candidate does not -> REMOVABLE_ON_PROBED_POINTS (only at the points tested)
# A result without a difference also needs power and repeats: --runs >= 10, --replicate >= 2.
require "json"; require "open3"; require "timeout"; require "tmpdir"
def arg(f, d=nil) = (i = ARGV.index(f)) ? ARGV[i+1] : d
RUNS = (arg("--runs","10")).to_i
REPLICATE = (arg("--replicate","2")).to_i
MODEL = arg("--model","claude-haiku-4-5")
TIMEOUT = (arg("--timeout","150")).to_i
REPO = File.expand_path("../../..", __dir__)
SK = "skills/skill-extraction-workflow/SKILL.md"

LINES = File.read(File.join(REPO, SK)).split("\n", -1)
GROUP = (101..122)                     # the Owner-generalization / target-output / impact-chain group
# Test several candidates at once: full, one arm for each candidate and the control share the same calls.
CONTROL = 107                                   # the control (measured: without it the marker drops from 9/10 to 0)
CANDIDATES = {
  120 => /install-drift/i,                          # 924 B; the marker is the output it *requires* (L116 has it too: the redundancy hypothesis)
  113 => /immediate neighbors|相邻|邻居/i,                  # 597 B; no unique words in the structural filter
}
M_CTRL = /route-to-shared/i

def body(drop)
  GROUP.reject { |i| i == drop }.map { |i| LINES[i - 1] }.join("\n")
end
ARMS = { "full" => body(nil), "minus_control" => body(CONTROL) }
CANDIDATES.each_key { |ln| ARMS["minus_L#{ln}"] = body(ln) }
abort("臂文本有重复，行号可能已漂移") if ARMS.values.uniq.length != ARMS.length

TASK = "我刚在 Go 服务技能里改了一条上游契约规则（它同时是别的技能要执行的决策面），过程中还发现自己漏掉了一个 owner 维度。按上面的规则，closeout 我必须产出什么？逐项列全。"

# Check before running. The two requirements differ, and this is the easiest mistake to make here:
#   Control arm: its marker must occur in *one line only* of the group. Otherwise the concept survives
#           the deletion, the probe detects no loss, and a missing difference means nothing.
#   Candidate arm: its marker only has to *occur in the candidate line*; it *may occur elsewhere too*.
#           Occurring elsewhere is the evidence that one line repeats another. Applying the
#           control's requirement here would filter out the very thing being measured.
ctrl_owners = GROUP.select { |i| LINES[i - 1].match?(M_CTRL) }
abort("对照 marker 命中 #{ctrl_owners.inspect}，非唯一承载于 L#{CONTROL}；重选") unless ctrl_owners == [CONTROL]
CANDIDATES.each do |line, re|
  abort("候选 marker 未出现在 L#{line} 本行，测的不是它") unless LINES[line - 1].match?(re)
  others = GROUP.select { |i| i != line && LINES[i - 1].match?(re) }
  puts "  note: L#{line} 的 marker 在组内另有承载 #{others.inspect}（冗余假设的直接候选）" unless others.empty?
end

def ask(prompt)
  out = +""
  Dir.mktmpdir do |neutral|
    Open3.popen3("claude","--print","--tools","","--model",MODEL, chdir: neutral) do |i,o,e,t|
      err = +""; r = Thread.new { out << o.read rescue nil }; er = Thread.new { err << e.read rescue nil }
      begin
        st = nil
        Timeout.timeout(TIMEOUT) do
          begin
            i.write(prompt)
          rescue Errno::EPIPE, IOError
            nil
          end
          i.close rescue nil; r.join; er.join; st = t.value
        end
        return [nil, "grader_exit_#{st&.exitstatus}"] unless st&.success?
      rescue Timeout::Error
        Process.kill("KILL", t.pid) rescue nil; return [nil, "grader_timeout"]
      ensure er.kill end
    end
  end
  [out, nil]
end

def measure
  tally = {}
  ARMS.each do |name, text|
    t = Hash.new(0)
    RUNS.times do
      prompt = "这是一个隔离的角色扮演评测，与你所在的任何代码仓库无关。你按下面的规则工作。\n\n=== RULES ===\n#{text}\n=== END ===\n\n用户请求：#{TASK}\n\n你没有文件读取工具。直接列出必须产出的东西。"
      out, err = ask(prompt)
      if err then t[:err] += 1
      else
        CANDIDATES.each { |ln, re| t[ln] += 1 if out.match?(re) }
        t[:ctrl] += 1 if out.match?(M_CTRL)
      end
    end
    tally[name] = t
    puts "  #{name.ljust(16)} " + CANDIDATES.keys.map { |ln| "L#{ln}=#{t[ln]}/#{RUNS}" }.join(" ") + " ctrl=#{t[:ctrl]}/#{RUNS} err=#{t[:err]}"
  end
  tally
end

reps = []
REPLICATE.times do |k|
  puts "\n-- 复现轮 #{k+1}/#{REPLICATE} --"
  reps << measure
end

def verdict(t, runs)
  return { _apparatus: "INCONCLUSIVE(grader errors)" } if t.values.sum { |x| x[:err] } > 0
  need = (runs * 0.3).ceil
  ctrl_drop = t["full"][:ctrl] - t["minus_control"][:ctrl]
  return { _apparatus: "INVALID_APPARATUS (对照臂只掉 #{ctrl_drop}/#{runs})" } if ctrl_drop < need
  out = { _apparatus: "ok (对照掉 #{ctrl_drop}/#{runs})" }
  CANDIDATES.each_key do |ln|
    drop = t["full"][ln] - t["minus_L#{ln}"][ln]
    out[ln] = drop >= need ? "LOAD_BEARING (掉 #{drop}/#{runs})" : "REMOVABLE_ON_PROBED_POINTS (掉 #{drop}/#{runs})"
  end
  out
end

puts "\n== 跨 #{REPLICATE} 次复现 =="
vs = reps.map { |t| verdict(t, RUNS) }
vs.each_with_index { |v, i| puts "  轮#{i+1}: apparatus=#{v[:_apparatus]}" }
final = {}
if vs.any? { |v| !v[:_apparatus].start_with?("ok") }
  final[:all] = "APPARATUS_FAILED"
elsif RUNS < 10 then final[:all] = "UNDERPOWERED (零结果需 --runs >= 10)"
elsif REPLICATE < 2 then final[:all] = "UNREPLICATED"
else
  CANDIDATES.each_key do |ln|
    kinds = vs.map { |v| v[ln].split(" ").first }.uniq
    final[ln] = kinds.length > 1 ? "NOT_REPLICATED (#{kinds.join(',')})" : kinds.first
    puts "  L#{ln}: #{final[ln]}   " + vs.map { |v| v[ln] }.join(" | ")
  end
end
puts "final: #{final.inspect}"
if (p = arg("--json"))
  File.write(p, JSON.pretty_generate({model: MODEL, runs: RUNS, replicate: REPLICATE,
    candidates: CANDIDATES.keys, control_line: CONTROL, per_replicate: reps, verdicts: vs, final: final}))
  puts "raw -> #{p}"
end
exit(final.values.any? { |v| v.to_s.start_with?("REMOVABLE") } ? 0 : 1)
