#!/usr/bin/env ruby
# frozen_string_literal: true

# Reports whether the current diff adds a pending/interim source-register row.
# stdout is exactly 0 or 1 on success; diagnostics go to stderr. A failed
# `git diff` exits 2 with empty stdout, which the full checker treats as a hard
# failure. An unresolvable merge base prints 0: the impact-chain gate in the
# same checker already fails that run (`impact_chain_merge_base_missing`).

require "open3"

GIT_SCRUB_KEYS = %w[
  GIT_DIR
  GIT_WORK_TREE
  GIT_IMPLICIT_WORK_TREE
  GIT_INDEX_FILE
  GIT_COMMON_DIR
  GIT_NAMESPACE
  GIT_OBJECT_DIRECTORY
  GIT_ALTERNATE_OBJECT_DIRECTORIES
  GIT_CEILING_DIRECTORIES
  GIT_DISCOVERY_ACROSS_FILESYSTEM
  GIT_GRAFT_FILE
  GIT_SHALLOW_FILE
  GIT_NO_REPLACE_OBJECTS
  GIT_REPLACE_REF_BASE
  GIT_PREFIX
  GIT_INTERNAL_SUPER_PREFIX
  GIT_QUARANTINE_PATH
  GIT_GLOB_PATHSPECS
  GIT_NOGLOB_PATHSPECS
  GIT_LITERAL_PATHSPECS
  GIT_ICASE_PATHSPECS
  GIT_EXTERNAL_DIFF
  GIT_DIFF_OPTS
  GIT_TEMPLATE_DIR
  GIT_CONFIG
  GIT_CONFIG_COUNT
  GIT_CONFIG_GLOBAL
  GIT_CONFIG_SYSTEM
  GIT_CONFIG_NOSYSTEM
  GIT_CONFIG_PARAMETERS
].freeze
GIT_SCRUB_PREFIXES = %w[GIT_CONFIG_KEY_ GIT_CONFIG_VALUE_].freeze

def clean_git_env
  env = ENV.to_h
  env.keys.each do |key|
    if GIT_SCRUB_KEYS.include?(key) || GIT_SCRUB_PREFIXES.any? { |p| key.start_with?(p) }
      env.delete(key)
    end
  end
  env
end

def run_git(env, root, *args)
  Open3.capture3(
    env,
    "git",
    "--no-pager",
    "--no-replace-objects",
    "-c", "core.fsmonitor=false",
    "-c", "core.hooksPath=/dev/null",
    "-C", root,
    *args,
    unsetenv_others: true
  )
end

root = ARGV.fetch(0)
env = clean_git_env
base = ENV["CCL_SKILL_BASE_REF"].to_s.strip
if base.empty?
  up_out, _up_err, up_st = run_git(env, root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
  upstream_ref = up_st.success? ? up_out.strip : ""
  base = upstream_ref.empty? ? "origin/main" : upstream_ref
end

mb_out, _mb_err, mb_st = run_git(env, root, "merge-base", "--end-of-options", base, "HEAD")
merge_base = mb_st.success? ? mb_out.strip : ""

# The impact-chain gate owns the missing-merge-base failure. This helper stays
# neutral so it cannot independently upgrade or downgrade the final token.
if merge_base.empty?
  puts "0"
  exit 0
end

diff, diff_err, diff_st = run_git(
  env,
  root,
  "diff",
  "--end-of-options",
  merge_base,
  "--",
  "skills/skill-extraction-workflow/references/source-register.md"
)
unless diff_st.success?
  warn "register_pending_status_diff_failed: #{diff_err.to_s.lines.first.to_s.strip}"
  exit 2
end

hits = []
diff.lines.each do |line|
  next unless line.start_with?("+")

  body = line.sub(/\A\+/, "").strip
  next unless body.start_with?("|") && body.end_with?("|")

  inner = body[1..-2].to_s
  esc_bs = "\u0001"
  esc_pipe = "\u0002"
  cells = inner.gsub("\\\\", esc_bs).gsub("\\|", esc_pipe).split("|", -1).map do |cell|
    cell.gsub(esc_pipe, "|").gsub(esc_bs, "\\\\").strip
  end
  nonterminal = lambda do |cell|
    status = cell.delete("`").strip.downcase
    status == "pending" || status == "interim"
  end
  if cells.length == 5
    next unless nonterminal.call(cells[3])
  else
    next unless cells.any? { |cell| nonterminal.call(cell) }
  end
  hits << body
end

if hits.empty?
  puts "0"
else
  warn "register_nonterminal_status_added: the changed source-register diff adds #{hits.length} row(s) with a `pending`/`interim` status; a pending/interim ledger row blocks a clean-landing/complete claim, so this run is forced to interim (NOT clean-landing)"
  hits.each { |hit| warn "  row: #{hit}" }
  puts "1"
end
