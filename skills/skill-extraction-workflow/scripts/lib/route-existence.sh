# Routing-skill existence check: when a route-like line points at another skill
# by name, verify the named skill directory exists at the top level of the skill
# tree. External skills must be allowed explicitly by the caller, not hard-coded
# here, so organization validation does not silently depend on one developer's local
# skill set. BLOCKING since 2026-08-02 (was warn-only advisory): a stale route
# fails the gate — a renamed/removed skill must never leave a live routing chain
# behind under a green CI.
route_check_rc=0
ruby -rset -rdigest -e '
begin
root = ARGV.fetch(0)
skills = Dir[File.join(root, "skills", "*", "SKILL.md")].map { |path| File.basename(File.dirname(path)) }.to_set
allowed_external = ENV.fetch("CCL_SKILL_ROUTE_ALLOWLIST", "").split(/[,\s]+/).reject(&:empty?).to_set
# Repo-internal vocabulary that is NOT a skill route: feature-risk-router risk
# tags. Only tags matching skillish_suffix can ever trip the check, but the
# whole tag set is listed so a future tag rename stays a one-line edit here.
# These are repo-wide vocabulary, so the exemption is unscoped.
# MUST stay in sync with the canonical tag list in
# skills/feature-risk-router/SKILL.md (the route-word saturation case in
# test_check_ccl_route_drift.sh fails when a mentioned tag is missing here).
risk_tags = %w[
  visible-ui client-plumbing api-contract permission-access money-quota
  write-finality ai-output ai-action genai-compliance data-migration
  external-integration release-ops shared-gate security-review
  verification-scope-unclear docs-only
].to_set
# Identifiers owned by ANOTHER namespace that happen to be route-shaped. Unlike
# risk tags these are only non-routes where their owning integration is being
# described, so each is scoped to the skill package that documents it: the same
# token elsewhere in the tree most likely IS someone routing to a skill that does
# not exist, which is exactly what this check exists to report.
# `ccl-review` is the agent OpenCode invokes (`agent.<name>.model`), so it is
# a non-route only inside the package that documents the OpenCode lane.
# `targeted-workflow` is one enum value of the source-map `coverage` column, so
# it is a non-route only inside the package that defines that column.
scoped_non_route_vocab = {
  "ccl-review" => "skills/code-review/",
  "targeted-workflow" => "skills/product-ui-ux-design/",
}
# Append-only ledger rows may legitimately name a renamed/removed skill as
# historical provenance: the ledger must never be edited, so a stale mention
# there has no legal fix and would otherwise hard-red the gate forever (same
# shape as register-firing-path-resolution EXEMPT). Keyed by [repo-relative
# path, token] with a per-key OCCURRENCE CAP: only the first N recorded
# historical mentions are exempt (the ledger is append-only, so the known
# mentions are always the earliest lines); any FURTHER occurrence of the same
# token in the same path — a NEW row routing to the dead name — blocks like
# any other stale route. The same token anywhere else also still blocks.
# Every entry needs a reason; applied exemptions are printed, never silent.
# Trust model: this table catches ACCIDENTAL drift (renames, dangling history,
# cap/count mismatch). A deliberate cap bump paired with a new mention is the
# same shape as the legitimate bump workflow — distinguishing them is intent,
# which no table inside the gated repo can adjudicate. Adversarial authorship
# is owned by the mandatory independent review (dual-track), with the printed
# exempt lines and the diff of this table itself as the reviewer-visible
# artifacts; machinery defending against the gated-repo author would defend
# against an adversary the trust model of this gate already excludes.
# Each entry pins the SHA-256 of every ledger LINE the waiver was written for, not
# a bare occurrence count. A count alone says "one row", never "WHICH row": delete
# the waived historical row and let a different row gain the same token and the
# count is still one, so the waiver silently transfers onto a brand-new stale route
# under a green gate (observed by applying that exact mutation — the exemption moved
# from register row 70 to a row appended 1100 lines later, rc=0, no block). Digests
# are stable under the append-only rule of the ledger (rows added elsewhere do not change
# a pinned line) and red on a rewrite with nobody having to touch code, which is what
# makes them worth having: the realistic failure is an accidental reflow or a
# repurposed row, not an author who edits both this table and the row to match. Same
# shape as EXEMPT_ROW_DIGESTS in register-firing-path-resolution.rb. Regenerate a
# digest only when the row itself legitimately changes, and say why in that commit.
exempt_historical_routes = {
  ["skills/skill-extraction-workflow/references/source-register.md", "claude-code-review"] =>
    ["legacy installed skill directory name recorded in append-only ledger history (register rows 959, 1153, and 1154); the live skill is code-review",
     %w[
       4099584cc48babbfbda07b828e42a8066cf4f1f3f7b4fe9898bc37fa872685df
       9379f50564f42671e0f0a41fed83a2ab21d8ed64c73979fa0941da42b92d02eb
       ed78f65c3a3e5fbfc185931eac40b2cbf06f71de7ead851dcf1ecaa1fb187f56
     ]],
  ["skills/platform-observability/references/source-register.md", "go-microservice-architecture"] =>
    ["the Go architecture skill was merged into software-architecture; row 11 of the observability owner source register records a rule that was left unchanged in the two former architecture skills",
     %w[83bb928a4aeac202c13210857f28bf5aae6375f8ec6952f8a20edd785cb27a4a]],
  ["skills/platform-observability/references/source-register.md", "python-service-architecture"] =>
    ["the Python architecture skill was merged into software-architecture; row 11 of the observability owner source register records a rule that was left unchanged in the two former architecture skills",
     %w[83bb928a4aeac202c13210857f28bf5aae6375f8ec6952f8a20edd785cb27a4a]],
  ["skills/skill-extraction-workflow/references/source-register.md", "resume-fit-evaluator"] =>
    ["recruitment-domain skill split out of this repo into common/hr-skills; the append-only ledger row (register row 70) records the org-screening-policy extraction that landed while it still lived here",
     %w[88111b77874de4bb63822288861be00bd7a78beb51801946136c06dec1266a37]],
  ["skills/skill-extraction-workflow/references/source-register.md", "go-microservice-architecture"] =>
    ["the Go architecture skill was merged into software-architecture; these append-only ledger rows record rules that landed while it was a separate skill, and the rules now live under skills/software-architecture",
     %w[
       8526134cde4d39583c6534de180ebb2c6f6cffaaa7e38a969476784cc90d53cd
       46bfd05ba4fc2568eeab33a640d225fbaccedaff0f4b116f07985a21e9260a86
       f411d3528cb5f25a1f451e8a3097f43af64f3ac6ad87503722c26b92b65dab37
       ea1ad535ebf7f1c7c973a8077aa63448ad6c9b3b581cd2981692c193cece207c
       4e2ceda74bd90e3441920b88b60d539f93494acc9b8ec9f15fe2d45a98243bc0
       cea397d2253928a06d6e373c12b41361dd2dfc301a5e67155a6a1cac3970b556
       2d5236b693292edaf455d6948e95db62bb80084e77fc60585018bb5f2ab64fe0
       9170d43d6898b0b4371441ee26509345b39e684cafc5ed726eed78f4a312e9e8
     ]],
  ["skills/skill-extraction-workflow/references/source-register.md", "python-service-architecture"] =>
    ["the Python architecture skill was merged into software-architecture; these append-only ledger rows record rules that landed while it was a separate skill, and the rules now live under skills/software-architecture",
     %w[
       aa10ce10e31f0833ecd062ec588233813cbe5f6adbd7f028ebae693812529946
       a04c2b6e5e557ac27f600af3f5a3d36724cd42fe5dc15d5e943a56d924208b74
       f9c75d4307b466aa2a217da324677a598a9124fa98d29f8de881dca298324283
       3c8bb02b84a0b7efc58125615d7d83d70e08d5905fb22c9644efd688cb961758
       f760a88cc7450c1af3c5203bc8afe14edf6b743a8ab7e238f497985cb37a062f
       24ee322ffa8b1f979292bdeb0f2f5fb46c39f30b473ba4e112b45d3338d9081b
       a5c4ea974d890a45a1da077288c79e64aed7b75cf06e483906f66efc4687b3e9
     ]],
  ["skills/skill-extraction-workflow/references/source-register.md", "jd-writer"] =>
    ["recruitment-domain skill split out of this repo into common/hr-skills; the append-only ledger row (register row 808) is a provenance note recording why the artifact-egress gate scopes recruitment JDs out",
     %w[dc4e874f9e430e711eb7c6909d2a3d876f650d1736a5d0100e09e91ced3750b0]],
}
exemption_seen = Hash.new { |h, k| h[k] = Hash.new(0) }
root_prefix = root.chomp("/") + "/"
repo_relative = lambda do |path|
  path.start_with?(root_prefix) ? path[root_prefix.length..] : path
end
files = [File.join(root, "README.md")] + Dir[File.join(root, "skills", "*", "SKILL.md")] + Dir[File.join(root, "skills", "*", "references", "*.md")]
# The always-on routing layer is itself a routing surface: a renamed/removed
# skill otherwise leaves stale backticked routes in agent-context/session-start.md invisible to
# this check (observed gap: the layer had prose-only sync while README and
# SKILL.md/references were scanned).
files << File.join(root, "agent-context/session-start.md") if File.file?(File.join(root, "agent-context/session-start.md"))
route_words = /\b(route|routes|routing|owner|owners|ownership|belong|belongs|belonging|skill|skills|use|uses)\b|路由|负责|用|走|先|再|回到|实现|设计|→|->/i
skillish_suffix = /-(dev|workflow|strategy|design|architecture|diagnosis|router|review|rollout|observability|connectivity|integration|execution|evaluator|writer|doc)\z/
stale = []
exempted = []
allowlisted = []
cap_drift = false
files.each do |path|
  next unless File.file?(path)
  File.readlines(path, chomp: true).each_with_index do |line, idx|
    next unless line.match?(route_words)
    candidates = {}
    # A skill route reference is recognized ONLY when the skill name is wrapped in
    # backticks (the repo convention: skills are always written in backticks).
    # Bare hyphenated prose, even beside an arrow (e.g. review then fix then
    # re-review), is NOT treated as a route, so English compounds that happen to
    # end in a skillish suffix do not produce false positives. A genuine stale
    # route stays detectable because real route references are backtick-wrapped,
    # including a mistyped or renamed name such as cross-platform-dev.
    # (Keep this block apostrophe-free: it runs inside a single-quoted ruby -e.)
    line.scan(/`([^`]+)`/).flatten.each { |token| candidates[token] ||= :backtick }
    candidates.each do |candidate, source|
      next if candidate.end_with?(".md") || candidate.include?("/")
      next if candidate == "unresolved"
      next if risk_tags.include?(candidate)
      scope = scoped_non_route_vocab[candidate]
      # Containment against the repo-relative path, never a substring of the
      # absolute one: a checkout living under a directory that happens to spell
      # the scope would otherwise exempt the token tree-wide.
      next if scope && repo_relative.call(path).start_with?(scope)
      looks_like_skill = candidate.match?(/\A[a-z][a-z0-9_-]*\z/) && candidate.include?("-")
      next unless looks_like_skill
      next if skills.include?(candidate)
      next unless candidate.match?(skillish_suffix)
      # The caller-controlled allowlist suppresses a block — so every genuine
      # suppression is printed (an installed skill or a non-skill-shaped value
      # in the allowlist prints nothing: it suppressed nothing). An invisible
      # escape hatch on a blocking gate would let a one-line CI/env edit reach
      # green while skipping the gate with no reviewer-visible artifact.
      if allowed_external.include?(candidate)
        allowlisted << [path, idx + 1, candidate]
        next
      end
      exempt_key = [repo_relative.call(path), candidate]
      exempt_entry = exempt_historical_routes[exempt_key]
      # Identity AND multiplicity. Identity: the waiver applies to THIS line only
      # when its digest is one the table pinned, so a different line carrying the
      # same token is a live stale route no matter how many waived lines exist.
      # Multiplicity: a digest is spent as many times as the table pins it and no
      # more, because a byte-identical COPY of a waived line hashes the same and
      # would otherwise ride the same pin for free.
      line_digest = Digest::SHA256.hexdigest(line)
      allowance = exempt_entry ? exempt_entry[1].count(line_digest) : 0
      if allowance.positive? && (exemption_seen[exempt_key][line_digest] += 1) <= allowance
        exempted << [path, idx + 1, candidate, exempt_entry[0]]
      else
        stale << [path, idx + 1, candidate]
      end
    end
  end
end
# Digest-drift fail-closed: a pinned digest that no line matches means the RECORDED
# historical row was edited or removed (the append-only ledger forbids both) or a
# digest was added without a real row. A dead pin is a slot nothing occupies, and
# leaving it unreported would let the table claim coverage it no longer has.
# Zero observed mentions for an entry is NOT drift, unchanged from the count era:
# with nothing observed there is nothing being wrongly exempted, and a synthetic or
# foreign register (the fixtures several suites build) is outside a table that
# describes THIS ledger. KNOWN RESIDUAL, deliberately not closed here: delete the
# sole waived row outright and nothing is observed, nothing is stale, so an
# append-only deletion passes. Closing it needs the declared injection seam the
# sibling gate uses (production forces the built-in table, a fixture injects its
# own, injection is announced and downgrades the clean token) — that is ledger
# INTEGRITY work, a scope this repo already deferred when it mechanized only the
# waived rows, and it does not belong to a skill-package removal. What IS closed
# here is every axis the waiver entries themselves widen: a line whose digest is
# not pinned is a live stale route, never a free slot, and a copy beyond the
# pinned multiplicity lands there too.
exempt_historical_routes.each do |(exempt_path, token), (_reason, digests)|
  seen = exemption_seen[[exempt_path, token]]
  next if seen.empty?
  missing = digests.tally.reject { |digest, count| seen[digest] >= count }
  next if missing.empty?
  next unless File.file?(File.join(root, exempt_path))
  warn "route_existence_block: #{exempt_path} no longer contains the pinned historical line(s) for #{token.inspect} (unmatched digest(s): #{missing.keys.join(", ")}) — a recorded ledger row was edited/removed (append-only forbids both) or a digest was pinned without a real row; restore the history or regenerate the digest with a reason"
  cap_drift = true
end
stale.each do |path, lineno, candidate|
  warn "route_existence_block: #{path}:#{lineno} references #{candidate.inspect} but #{root}/#{candidate} is not a directory at the skill root"
end
exempted.each do |path, lineno, candidate, reason|
  puts "route_existence_exempt: #{path}:#{lineno} references #{candidate.inspect} — exempt: #{reason}"
end
allowlisted.each do |path, lineno, candidate|
  puts "route_existence_allowlisted: #{path}:#{lineno} references #{candidate.inspect} — suppressed via CCL_SKILL_ROUTE_ALLOWLIST (visible, never silent)"
end
if stale.any?
  puts "route_existence_check: #{stale.length} stale route reference(s) above — blocking; update the reference, restore the renamed skill, or allowlist a genuine external skill via CCL_SKILL_ROUTE_ALLOWLIST"
end
exit(stale.empty? && !cap_drift ? 0 : 1)
rescue StandardError, ScriptError => e
  warn "route_existence_check_error: #{e.class.name}: #{e.message.lines.first.to_s.strip}"
  exit 2
end
' "$root" || route_check_rc=$?
case "$route_check_rc" in
  0|1) : ;;
  *) echo "route_existence_check_infra_failed rc=$route_check_rc (route-drift scan could not run — fail-closed)" >&2; exit 2 ;;
esac
echo "route_existence_check_done"
echo "bootstrap_route_scan: $([ -f "$root/agent-context/session-start.md" ] && echo covered || echo skipped-missing)"
