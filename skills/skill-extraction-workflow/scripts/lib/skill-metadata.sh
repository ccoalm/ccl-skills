ruby -ryaml -e '
root = ARGV.fetch(0)
skill_files = Dir[File.join(root, "skills", "*", "SKILL.md")].sort
skills = skill_files.map { |path| File.basename(File.dirname(path)) }
abort "no_ccl_skills_found: #{root}" if skills.empty?

changed_entrypoints = []
begin
  if system("git", "-C", root, "rev-parse", "--is-inside-work-tree", out: File::NULL, err: File::NULL)
    base = ENV.fetch("CCL_SKILL_BASE_REF", "").strip
    if base.empty?
      upstream_ref = IO.popen(["git", "-C", root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}", err: File::NULL], &:read).strip
      base = upstream_ref.empty? ? "origin/main" : upstream_ref
    end
    merge_base = IO.popen(["git", "-C", root, "merge-base", base, "HEAD"], &:read).strip
    changed_paths = []
    changed_paths.concat(IO.popen(["git", "-C", root, "diff", "--name-only", merge_base, "HEAD"], &:read).lines.map(&:strip)) unless merge_base.empty?
    changed_paths.concat(IO.popen(["git", "-C", root, "diff", "--name-only"], &:read).lines.map(&:strip))
    changed_paths.concat(IO.popen(["git", "-C", root, "diff", "--cached", "--name-only"], &:read).lines.map(&:strip))
    changed_paths.concat(IO.popen(["git", "-C", root, "ls-files", "--others", "--exclude-standard", "--", "skills/*/SKILL.md"], &:read).lines.map(&:strip))
    changed_entrypoints = changed_paths.map { |path| path[%r{\Askills/[^/]+/SKILL\.md\z}] }.compact.uniq
  end
rescue StandardError => e
  warn "entrypoint_recommended_size_changed_file_scan_skipped: #{e.class.name} #{e.message.lines.first.to_s.strip}"
end

# Catalog contract. docs/SKILLS.md is the single authoritative human catalog and
# agent-context/session-start.md is the always-on entry routing layer; without a
# gate binding them they drift apart on the next skill added, and a drifting
# hand-maintained skill index is the one artifact this workflow tells you not to
# build. Rows are anchored on their own header (- `name` `entry|leaf` — ...), not
# on a loose backtick scan: a loose scan counts a name mentioned in some OTHER
# entry redirect as coverage, so deleting a skill row went undetected.
catalog = File.join(root, "docs", "SKILLS.md")
catalog = File.join(root, "README.md") unless File.file?(catalog)
bootstrap_path = File.join(root, "agent-context", "session-start.md")
skill_token = /\A[a-z0-9]+(?:-[a-z0-9]+)+\z/
catalog_bad = []
if File.file?(catalog)
  catalog_lines = File.readlines(catalog)
  rows = []
  catalog_lines.each_with_index do |line, idx|
    header = line.match(/\A- `([a-z0-9-]+)` `(entry|leaf)` /)
    next unless header
    rows << { name: header[1], kind: header[2], use: line, skip: catalog_lines[idx + 1].to_s }
  end
  # One format, no compatibility branch. The old loose backtick scan counted a name
  # mentioned in some OTHER row as coverage, so it could not see a deleted row --
  # keeping it alongside the contract would just preserve the hole it created.
  if rows.empty?
    catalog_bad << "skill_catalog_missing_markers: #{catalog} carries no `name` `entry|leaf` rows"
    catalog_bad << "  the catalog format is the contract: each skill needs one row plus a 不用 line beneath it"
  end

  # Initialize on every path. The routing block below lives in the else-branch, so
  # today nothing reads these when rows is empty -- but only because catalog_bad is
  # non-empty there and short-circuits the reader. That is one edit away from a
  # NameError, so do not leave it resting on an unrelated branch staying non-empty.
  names = []
  entry_names = []
  entry_coverage_unevaluated = false
  unless rows.empty?
  names = rows.map { |row| row[:name] }
  missing = skills - names
  extra = names - skills
  duplicated = names.select { |name| names.count(name) > 1 }.uniq
  unless missing.empty? && extra.empty? && duplicated.empty?
    catalog_bad << "skill_catalog_map_mismatch"
    catalog_bad << "  missing_in_catalog=#{missing.join(",")}" unless missing.empty?
    # Live check now: the previous one filtered candidates down to real skills
    # first, so this could never fire.
    catalog_bad << "  extra_in_catalog=#{extra.join(",")}" unless extra.empty?
    catalog_bad << "  duplicated_in_catalog=#{duplicated.join(",")}" unless duplicated.empty?
  end

  rows.each do |row|
    # Two lines per skill: when to use it, and when to use something else. The
    # second one is the part that only ever existed inside a description Skip
    # clause, invisible to a human reading the catalog.
    # Anchor on the dash-introduced clause: a bare include?("用：") is satisfied by
    # 不用：, so a row whose only clause is a redirect would pass the two-line
    # contract while never saying when to USE the skill.
    unless row[:use].match?(/—\s*用：/)
      catalog_bad << "skill_catalog_missing_use_line: #{row[:name]}"
    end
    unless row[:skip].match?(/\A\s+- 不用：/)
      catalog_bad << "skill_catalog_missing_skip_line: #{row[:name]}"
      next
    end
    row[:skip].scan(/`([a-z0-9-]+)`/) do |match|
      target = match[0]
      next unless target.match?(skill_token)
      next if skills.include?(target)
      catalog_bad << "skill_catalog_dangling_pointer: #{row[:name]} redirects to #{target}"
    end
  end

  entry_names = rows.select { |row| row[:kind] == "entry" }.map { |row| row[:name] }
  # The routing layer covers the entry set only. Leaf skills are reached through
  # their owner, so putting them in an every-session injection is pure token cost.
  # Fail closed. Marking a skill entry is a claim that the always-on layer routes to
  # it, so a missing layer file means that claim was never evaluated -- skipping here
  # would print contract_ok over an unverified assertion. Other checks in this script
  # degrade to skipped-missing for the same file; this one cannot, because it is the
  # one that asserts the coverage.
  # Do not fail, and do not abort. This script only runs against this repository
  # (Makefile, AGENTS.md, .githooks/pre-push, the opencode commands; install-gates.sh
  # does not ship it), so a checkout without the layer is a fixture, not a deployment.
  # The reason to keep going is that consumers read the later sections *_done markers
  # to tell "checked and clean" from "never ran", and an early exit masks all of them.
  # What this must not do is read as clean:
  # marking a skill entry claims the always-on layer routes to it, and with no layer
  # that claim was never evaluated. Same honesty shape as the size-gate
  # *_unevaluated token and sync_pointer_skipped -- skip is not a pass.
  entry_coverage_unevaluated = !entry_names.empty? && !File.file?(bootstrap_path)
  if entry_coverage_unevaluated
    puts "skill_catalog_entry_coverage_unevaluated: #{bootstrap_path} is absent, so entry coverage for #{entry_names.length} entry skills was NOT evaluated — this is not a pass"
  end
  if File.file?(bootstrap_path)
    region = File.read(bootstrap_path)[/ccl:entry-routing:start -->(.*?)<!-- ccl:entry-routing:end/m, 1]
    if region.nil?
      catalog_bad << "skill_bootstrap_region_missing: agent-context/session-start.md has no ccl:entry-routing markers"
    else
      routed = region.scan(/\*\*([a-z0-9-]+)\*\*/).flatten.select { |name| name.match?(skill_token) }.uniq
      uncovered = entry_names - routed
      dangling = routed - skills
      catalog_bad << "skill_bootstrap_entry_uncovered: #{uncovered.join(",")}" unless uncovered.empty?
      catalog_bad << "skill_bootstrap_dangling_pointer: #{dangling.join(",")}" unless dangling.empty?
      # entry means: this skill has a routing rule in the resident layer. A leaf named
      # there contradicts its own mark, and the mark is what the catalog tells readers.
      leaf_in_region = routed & (names - entry_names)
      catalog_bad << "skill_bootstrap_leaf_in_region: #{leaf_in_region.join(",")} — routed in the always-on layer but marked leaf; mark them entry or remove the routing rule" unless leaf_in_region.empty?
    end
  end

  end

  # Do NOT exit here. A catalog failure must fail the gate, but aborting the program
  # masks every later section and its *_done marker -- consumers read those markers to
  # tell "checked and clean" from "never ran", so a masked section reports as neither.
  # The findings ride the terminal bad list below instead.
  if catalog_bad.empty?
    puts "skill_catalog_map_ok"
    unless entry_coverage_unevaluated
      puts "skill_catalog_contract_ok entries=#{rows.length} entry=#{entry_names.length} leaf=#{rows.length - entry_names.length}"
    end
  end
else
  puts "skill_catalog_map_skipped"
end

bad = catalog_bad.dup
warns = []
overlay_keys = %w[display_name short_description default_prompt]
skill_files.each do |path|
  text = File.read(path)
  body = text.sub(/\A---\n.*?\n---\n/m, "")
  frontmatter_raw = text[/\A---\n(.*?)\n---\n/m, 1].to_s
  dir = File.basename(File.dirname(path))
  begin
    fm = YAML.safe_load(frontmatter_raw, aliases: false) || {}
  rescue Psych::Exception => e
    bad << "#{dir}: yaml_parse_error #{e.class.name.split("::").last} #{e.message.lines.first.to_s.strip}"
    next
  end
  name = fm["name"].to_s.strip
  desc = fm["description"].to_s.strip
  rel_path = path.start_with?(root + "/") ? path[(root.length + 1)..] : path.sub(%r{\A\./}, "")
  changed_entrypoint = changed_entrypoints.include?(rel_path)
  bad << "#{dir}: name_mismatch frontmatter=#{name}" unless name == dir
  bad << "#{dir}: empty_description" if desc.empty?
  # OpenCode skill routing relies heavily on the frontmatter description. Long
  # or multi-line descriptions dilute the trigger signal and can be truncated in
  # the host skill listing, so keep detailed routing rules in the body instead.
  bad << "#{dir}: description_too_long_for_opencode #{desc.length}/800" if desc.length > 800
  bad << "#{dir}: description_multiline_for_opencode" if frontmatter_raw.match?(/^description:\s*[>|]/)
  warns << "#{dir}: description_long_for_opencode #{desc.length}/800" if desc.length > 600 && desc.length <= 800
  # Skill directories show the description to people who do not know the skill, so
  # Chinese belongs only in the trigger list. eval-routing.rb reads the same
  # "Triggers:" label; format: references/description-authoring.md. A Chinese
  # sentence end or a redirect inside the list means other text is hiding there.
  # "→" is always a redirect; "->" is one only before a skill name, because it is
  # also a code operator.
  trigger_list = /(?:\A|\s)Triggers:\s*(.*?)(?:\.(?=\s|\z)|\z)/m
  triggers = desc[trigger_list, 1].to_s
  prose = desc.sub(trigger_list, " ")
  if prose.match?(/\p{Han}/) || triggers.match?(/[。；→]|->[^\p{Alnum}_,]*(?:#{Regexp.union(skills)})(?![\w-])/)
    bad << "#{dir}: description_not_english (write everything outside the Triggers: list in English, and end the list with a period)"
  end

  long_lines = body.lines.each_with_index.map do |line, idx|
    line_length = line.chomp.length
    [idx + 1, line_length] if line_length > 600
  end.compact
  # Report the true largest hotspots; line number is a deterministic tie-breaker.
  longest_lines = long_lines.sort_by { |line_number, line_length| [-line_length, line_number] }.first(5).map do |line_number, line_length|
    "L#{line_number}:#{line_length}"
  end
  warns << "#{dir}: entrypoint_body_large #{body.length}/50000" if body.length > 50000
  if changed_entrypoint
    warns << "#{dir}: entrypoint_body_below_recommended_for_changed_file #{body.length}/1000 verify_trigger_owner_hard-stop_pointer_do_not_pad" if body.length < 1000
    warns << "#{dir}: entrypoint_body_above_recommended_for_changed_file #{body.length}/5000" if body.length > 5000
  end
  warns << "#{dir}: entrypoint_long_lines #{longest_lines.join(",")}" unless long_lines.empty?

  # Codex overlay parity: every skill ships agents/openai.yaml so the Codex side
  # gets a $skill interface (display_name / short_description / default_prompt),
  # matching the Claude side. Missing or incomplete overlay = two-end drift.
  overlay = File.join(File.dirname(path), "agents", "openai.yaml")
  if !File.file?(overlay)
    bad << "#{dir}: missing_codex_overlay agents/openai.yaml"
  else
    begin
      oy = YAML.safe_load(File.read(overlay), aliases: false) || {}
      iface = oy["interface"]
      if !iface.is_a?(Hash)
        bad << "#{dir}: codex_overlay_missing_interface"
      else
        missing = overlay_keys.reject { |k| !iface[k].to_s.strip.empty? }
        bad << "#{dir}: codex_overlay_incomplete missing=#{missing.join(",")}" unless missing.empty?
      end
    rescue Psych::Exception => e
      bad << "#{dir}: codex_overlay_yaml_error #{e.message.lines.first.to_s.strip}"
    end
  end
end

warns.each { |item| warn "  WARN #{item}" } unless warns.empty?

if bad.empty?
  puts "frontmatter_name_description_ok"
  puts "codex_overlay_ok"
else
  warn "frontmatter_name_description_failed"
  bad.each { |item| warn "  #{item}" }
  exit 1
end
' "$root"
