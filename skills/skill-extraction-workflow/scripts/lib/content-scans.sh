# Public DOMAIN word list: a weak-proxy FALLBACK, not the authoritative R0 gate.
# The real invariant — "this public text identifies one specific organization or
# project" — is not decidable by a public regex, which is why the private alias
# audit (ALIAS_AUDIT_CMD -> r0_status=private-ok) is authoritative and this list
# only covers environments without it. Consequence, stated rather than fought:
# these terms are ANOTHER domain's ordinary vocabulary, so they decay — a term
# outlives the project it proxied for and then only produces false positives.
# Maintain by RETIREMENT, not by growth: when a term no longer proxies anything
# live, delete it (quantify current hits first, and keep a retained-term control
# so the scan is proven still able to fail). Do not add generic technical words.
# Both directions are pinned by test_entrypoint_domain_scan_terms.sh. Long digit
# runs are scanned separately so canonical public DOI/W3C identifiers are not
# mistaken for private object IDs while an unrelated ID on the same line still
# fails closed.
if leak_output="$(rg -n 'code\.[[:alnum:].-]+|figma\.com/files|\x{6559}\x{5e08}|\x{5b66}\x{751f}|\x{8003}\x{8bd5}|\x{5b66}\x{6821}|\x{9605}\x{5377}|\x{51fa}\x{5377}|\x{5b66}\x{60c5}' "$root"/skills/*/SKILL.md "$root"/skills/*/references/*.md 2>/dev/null)"; then
  echo "$leak_output"
  echo "entrypoint_or_reference_domain_scan_failed" >&2
  exit 1
else
  rg_status=$?
  if [[ "$rg_status" -ne 1 ]]; then
    echo "entrypoint_scan_error: rg exited $rg_status" >&2
    exit 1
  fi
fi

if ! long_digit_output="$(ruby -e '
  allowed_url = %r{https://(?:
    doi\.org/10\.[0-9]{4,9}/(?<doipayload>[A-Za-z0-9._;()/:+\-]+)
    |
    www\.w3\.org/community/reports/[a-z0-9-]+/CG-FINAL-[A-Za-z0-9._-]*(?<w3cdate>[0-9]{8})/?
  )}ix
  ARGV.each do |path|
    next unless File.file?(path)
    File.foreach(path).with_index(1) do |line, line_number|
      allowed_spans = []
      line.to_enum(:scan, allowed_url).each do
        match = Regexp.last_match
        url = match[0]
        next if url.include?("?") || url.include?("#")
        # The allowlist is shape-only (no registrant validation), so a
        # fabricated DOI-shaped wrapper could otherwise launder any private
        # numeric ID. A span grants exemption only when its identifier
        # payload (the DOI suffix after the registrant slash, or the W3C
        # report date) carries no merged digit run above 9 digits, where a
        # merged run joins digit groups across one or MORE consecutive
        # punctuation separators — every punctuation char the DOI payload
        # charset accepts, so no accepted punctuation can split an ID into
        # exempt halves. Letters stay run boundaries because real DOI
        # suffixes legitimately interleave them (s15516709cog1202_4). This
        # keeps real citations green (10.1038/35057062 has an 8-digit
        # payload; the registrant prefix is bounded to 9 digits by shape)
        # while a split or padded identifier such as 123456789-123456789,
        # 20260830--123456, or 123456789+123456789 voids its span entirely.
        payload_name = match[:doipayload] ? :doipayload : :w3cdate
        payload = line[match.begin(payload_name)...match.end(payload_name)]
        payload_ok = payload.scan(/[0-9]+(?:[-._\/;():+]+[0-9]+)*/).all? do |run|
          run.delete("^0-9").length <= 9
        end
        next unless payload_ok
        # The exempt span is the identifier payload, not the whole URL: a
        # W3C report NAME has no business carrying a long digit run, so only
        # the trailing date is exempt there; a DOI suffix is the identifier
        # itself, so its whole payload is exempt once it passes the cap.
        allowed_spans << (match.begin(payload_name)...match.end(payload_name))
      end

      leaked = line.to_enum(:scan, /[0-9]{8,}/).any? do
        match = Regexp.last_match
        # Per-match cap: even inside a payload-clean span, a single raw run
        # above 9 digits (timestamp/snowflake scale) is never exempt.
        exempt = match[0].length <= 9 && allowed_spans.any? do |span|
          span.begin <= match.begin(0) && match.end(0) <= span.end
        end
        !exempt
      end
      puts "#{path}:#{line_number}:#{line.chomp}" if leaked
    end
  end
' "$root"/skills/*/SKILL.md "$root"/skills/*/references/*.md 2>&1)"; then
  echo "$long_digit_output" >&2
  echo "entrypoint_long_digit_scan_error" >&2
  exit 1
fi
if [[ -n "$long_digit_output" ]]; then
  echo "$long_digit_output"
  echo "entrypoint_or_reference_domain_scan_failed" >&2
  exit 1
fi
echo "entrypoint_and_reference_domain_scan_ok"

# Recurring anti-pattern scan: a TARGETED mechanical backstop (NOT a comprehensive
# detector) for the grep panel in
# skill-extraction-workflow/references/recurring-anti-patterns-checklist.md, which is
# otherwise only run from memory. It catches the one high-signal class with a written
# architectural rule and zero legitimate occurrences in product-agnostic skills:
# a framework's reserved envelope/base field NUMBER (the byted/Kitex base is always
# field 255) presented as a contract convention, plus bare `Base{...}` struct literals.
# The rule it enforces:
#   "Do not inherit a framework's reserved envelope/base field number as a contract
#    convention. New products should choose an explicit envelope field and document it."
#   (software-architecture/references/protobuf-contract-architecture.md)
# The comprehensive net stays the human/agent checklist + the dual-track challenge;
# this gate is the fast deterministic catch for the exact shape that has leaked before.
# Additional per-class mechanical gates may be added as a symptom recurs across 2+
# skills, mirroring the checklist's growth rule; do NOT bulk-copy the checklist here.
#
# `platform-service-connectivity` legitimately owns the canonical base struct (it frames
# these as named examples of a generic concept) and the checklist file defines the
# symptom — both are allowlisted by repo-relative PATH (not by match text, and not via
# any runtime env override: a security backstop must not be skippable from the caller's
# environment). Bare `base.Request` mentions are NOT flagged (legitimate routing-pointer
# uses exist). Scan surface includes SKILL.md, references, the Codex overlays, and README.
# Allowlist by ANCHORED repo-relative path: a trailing-slash entry is a directory
# prefix; any other entry is an exact file path (a bare basename would wrongly exempt
# a same-named file under another skill).
antipattern_allow_paths=( "skills/platform-service-connectivity/" "skills/skill-extraction-workflow/references/recurring-anti-patterns-checklist.md" )
antipattern_files=( "$root"/skills/*/SKILL.md "$root"/skills/*/references/*.md "$root"/skills/*/agents/*.yaml )
[[ -f "$root/README.md" ]] && antipattern_files+=( "$root/README.md" )
# rg stage-1 is a CANDIDATE net (lines with a base-token near `=`/`{`); the bash stage-2
# below confirms precisely. The gate is HIGH-PRECISION by design: it flags only the
# base-NAMED field bound to the reserved field number 255 — the byted/Kitex base
# convention that actually leaked (`base = 255`, `base.Request base = 255`,
# `baseResp = 255`), incl. case variants — plus a bare `Base {` struct literal.
# It deliberately does NOT flag:
#   - a bare reserved number `= 255` on a non-base field (exit codes, uint8/varchar 255);
#   - a base-named field bound to OTHER numbers (`base = 2 seconds` backoff math, etc);
#   - a base var holding 255 as a VALUE with a unit/decimal (`base = 255 ms`, `255.0`,
#     `255-byte`): the 255 must be terminated by a proto-ish boundary (closing backtick,
#     `;`, `,`, `)`, `]`, `}`) — exactly how every real leak appeared (inline-code
#     `` `…base = 255` `` or a `… = 255;` proto field decl) — not by a space+unit/decimal;
#   - `baseline = 3`/`database = 255` (the base token must be exactly `base`, `baseResp`,
#     or `base.<Word>`, never an arbitrary `base*` word).
# Renamed-field, non-255, non-terminated, and pure-prose variants are the accepted recall
# limit; the comprehensive net is the human/agent checklist + the dual-track challenge.
antipattern_candidate='\bbase[a-z0-9._]*[[:space:]]*[={]'
# Note: bash [[ =~ ]] is POSIX ERE — no `\b`. The trailing group is the proto-terminator
# set ( ` ; , ) ] } ); `)` is escaped so it does not close the group.
re_base_assign='(^|[^a-z0-9_])base(resp|\.[a-z0-9_]+)?[[:space:]]*=[[:space:]]*255(`|;|,|\)|]|})'
re_base_struct='(^|[^a-z0-9_])base[[:space:]]*\{'
if antipattern_raw="$(rg -ni "$antipattern_candidate" "${antipattern_files[@]}" 2>/dev/null)"; then
  antipattern_hits=""
  shopt -s nocasematch
  while IFS= read -r line; do
    [[ -z "$line" ]] && continue
    # Strip the known "$root/" prefix first so the path field is repo-relative and
    # colon-safe even if $root itself contains a colon; then split path:lineno:text.
    rel="${line#"$root"/}"
    hitpath="${rel%%:*}"
    rest="${rel#*:}"; linetext="${rest#*:}"
    skip=0
    for sub in "${antipattern_allow_paths[@]}"; do
      if [[ "$sub" == */ ]]; then
        [[ "$hitpath" == "$sub"* ]] && { skip=1; break; }
      else
        [[ "$hitpath" == "$sub" ]] && { skip=1; break; }
      fi
    done
    [[ "$skip" -eq 1 ]] && continue
    if [[ "$linetext" =~ $re_base_assign ]] || [[ "$linetext" =~ $re_base_struct ]]; then
      antipattern_hits+="$line"$'\n'
    fi
  done <<< "$antipattern_raw"
  shopt -u nocasematch
  if [[ -n "${antipattern_hits//[$'\n']/}" ]]; then
    printf '%s\n' "$antipattern_hits"
    echo "recurring_antipattern_scan_failed: one-organization reserved-field/base-struct convention above appears outside platform-service-connectivity; generalize it (name the platform's documented field without a hardcoded number) or route to that owner — see skill-extraction-workflow/references/recurring-anti-patterns-checklist.md" >&2
    exit 1
  fi
else
  antipattern_status=$?
  if [[ "$antipattern_status" -ne 1 ]]; then
    echo "recurring_antipattern_scan_error: rg exited $antipattern_status" >&2
    exit 1
  fi
fi
echo "recurring_antipattern_scan_ok"
