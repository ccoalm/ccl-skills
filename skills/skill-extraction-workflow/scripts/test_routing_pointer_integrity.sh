#!/usr/bin/env bash
# Contract test: the routing pointers and doc-vs-executor consistency landed by
# the deep-review-fix round must stay in place. Each grep targets the landed
# RULE TEXT (not a bare skill name), so deleting the rule while leaving the
# name elsewhere in the file still turns the lane red — these are the RED
# oracles cited by the corresponding source-register impact-chain rows (the
# Python arch/dev boundary's RED oracle is the eval bank fixture
# miss-refactor-python-unqualified, replayed in the same round, not this suite —
# and that replay is a one-time MANUAL advisory run: the bank grader needs a live
# `claude` CLI, so no registered lane re-runs it. This suite pins TEXT, never
# routing behaviour; see test_routing_bank_integrity.sh for the structural half.)
# Accepted-maintenance note: this is a literal-phrase anchor check over text the
# repo owns (same class as the anchor gates inside check-ccl-skills.sh);
# when one of these rules is intentionally reworded, update the token in the
# same diff.
set -u
# POINTER_ROOT overrides the tree under test (used by the RED-baseline proof
# and fixture tests); default is the repo this script is installed in.
ROOT="${POINTER_ROOT:-$(cd "$(dirname "$0")/../../.." && pwd)}"
# A redirected lane must be loud: env-injected POINTER_ROOT (CI/dev shell) makes
# the suite test a different tree than the caller expects.
[ -n "${POINTER_ROOT:-}" ] && echo "NOTICE: POINTER_ROOT set — testing tree: $ROOT" >&2
fail=0
check() { # <file> <token> <label>
  if ! grep -qF "$2" "$1"; then
    echo "FAIL: $3 missing ($1 :: $2)" >&2
    fail=1
  fi
}
check_frontmatter_present() { # <file> <token> <label> — token present in the
  # YAML frontmatter block.
  if [ ! -f "$1" ]; then
    echo "FAIL: $3 target file missing ($1)" >&2
    fail=1
    return
  fi
  awk '/^---$/{c++; next} c==1' "$1" | grep -qF "$2"     || { echo "FAIL: $3 missing from frontmatter ($1 :: $2)" >&2; fail=1; }
}

check_frontmatter_absent() { # <file> <token> <label> — token absent from the
  # YAML frontmatter block (body may legitimately discuss the same words).
  if [ ! -f "$1" ]; then
    echo "FAIL: $3 target file missing ($1)" >&2
    fail=1
    return
  fi
  if awk '/^---$/{c++; next} c==1' "$1" | grep -qF "$2"; then
    echo "FAIL: $3 present in frontmatter ($1 :: $2)" >&2
    fail=1
  fi
}

check_threshold_consistency() { # <root> <label> — the description-length numbers
  # the authoring doc STATES must equal the ones check-ccl-skills.sh
  # ENFORCES. This replaces four literal-value anchors (doc says "800", doc must
  # not say "1024", script says 800, script says 600) with the property those
  # anchors were standing in for. It is strictly stronger AND cheaper to keep:
  #   - stronger: any doc/executor disagreement fails, including numbers nobody
  #     hardcoded here, so a NEW stale value cannot slip in the way "1024" did;
  #   - cheaper: an intentional threshold change (e.g. 800 -> 700 on both sides
  #     in one diff) now passes instead of red-lining a correct change and
  #     forcing an unrelated edit to this file.
  local root="$1" label="$2"
  local doc="$root/skills/skill-extraction-workflow/references/description-authoring.md"
  local exe="$root/skills/skill-extraction-workflow/scripts/lib/skill-metadata.sh"
  for f in "$doc" "$exe"; do
    if [ ! -f "$f" ]; then
      echo "FAIL: $label target file missing ($f)" >&2; fail=1; return
    fi
  done
  local doc_hdr doc_max doc_warn exe_max exe_warn
  # Each number is parsed via ITS OWN marker. A bare `above [0-9]+` is wrong:
  # the doc states both thresholds in one sentence ("... above 800 chars and
  # warns ... above 600"), so a first-match parse silently reads the block
  # number as the warn number. (`description_long_for_opencode` cannot match
  # inside `description_too_long_for_opencode` — that one reads "too_long".)
  # `.` stands in for the doc's backtick to avoid shell command substitution.
  doc_hdr=$(grep -oE '[0-9]+-character maximum' "$doc" | grep -oE '[0-9]+' | head -1)
  doc_max=$(grep -oE 'description_too_long_for_opencode. above [0-9]+' "$doc" | grep -oE '[0-9]+$' | head -1)
  doc_warn=$(grep -oE 'description_long_for_opencode. above [0-9]+' "$doc" | grep -oE '[0-9]+$' | head -1)
  # Each executor threshold is read from the LINE carrying its own diagnostic
  # name, not inferred as the max/min of every `desc.length >` in the file.
  # Inferring by extreme is wrong in both directions: an unrelated comparison
  # with a bigger/smaller bound false-reds a valid change, and an unrelated
  # occurrence of the old value masks real drift in the one that matters.
  # (`description_long_for_opencode` cannot match the block line, which reads
  # `description_too_long_for_opencode`.)
  # Collect EVERY threshold carrying each diagnostic name and require exactly one
  # distinct value. `head -1` was wrong: a dead/older line for the same diagnostic
  # sitting above the active one would be picked, so changing the ACTIVE threshold
  # left this equal to the doc and false-greened real drift.
  local exe_max_all exe_warn_all exe_max_n exe_warn_n
  exe_max_all=$(grep 'description_too_long_for_opencode' "$exe" | grep -oE 'desc\.length > [0-9]+' | grep -oE '[0-9]+' | sort -u)
  exe_warn_all=$(grep 'description_long_for_opencode' "$exe" | grep -oE 'desc\.length > [0-9]+' | grep -oE '[0-9]+' | sort -u)
  exe_max_n=$(printf '%s\n' "$exe_max_all" | grep -c '[0-9]')
  exe_warn_n=$(printf '%s\n' "$exe_warn_all" | grep -c '[0-9]')
  if [ "$exe_max_n" -gt 1 ] || [ "$exe_warn_n" -gt 1 ]; then
    echo "FAIL: $label executor declares conflicting thresholds for one diagnostic (max: $(echo $exe_max_all), warn: $(echo $exe_warn_all)) — a stale duplicate line would mask real drift" >&2
    fail=1; return
  fi
  exe_max="$exe_max_all"
  exe_warn="$exe_warn_all"
  # An unparsed side must fail: an empty capture comparing equal to another
  # empty capture is the silent-pass this whole check exists to prevent.
  if [ -z "$doc_hdr" ] || [ -z "$doc_max" ] || [ -z "$doc_warn" ] || [ -z "$exe_max" ] || [ -z "$exe_warn" ]; then
    echo "FAIL: $label could not parse thresholds (doc_hdr='$doc_hdr' doc_max='$doc_max' doc_warn='$doc_warn' exe_max='$exe_max' exe_warn='$exe_warn')" >&2
    fail=1; return
  fi
  # The doc's own section heading must agree with its body sentence, or a reader
  # who stops at the heading gets the stale number — the exact shape of the
  # 1024-vs-800 drift this replaced.
  if [ "$doc_hdr" != "$doc_max" ]; then
    echo "FAIL: $label doc heading says $doc_hdr but its body says $doc_max" >&2; fail=1
  fi
  if [ "$doc_max" != "$exe_max" ]; then
    echo "FAIL: $label doc states max=$doc_max but executor enforces max=$exe_max" >&2; fail=1
  fi
  if [ "$doc_warn" != "$exe_warn" ]; then
    echo "FAIL: $label doc states warn=$doc_warn but executor warns at $exe_warn" >&2; fail=1
  fi
}

check_absent() { # <file> <token> <label> — file must exist AND token absent;
  # a missing/renamed target is a failure, never a pass.
  if [ ! -f "$1" ]; then
    echo "FAIL: $3 target file missing ($1)" >&2
    fail=1
    return
  fi
  if grep -qF "$2" "$1"; then
    echo "FAIL: $3 must not be present ($1 :: $2)" >&2
    fail=1
  fi
}

check_line_all() { # <file> <selector> <label> <req...> — EVERY <req> must sit on
  # ONE line that matches <selector>. Filtering the matched lines through each req in
  # turn is what binds them to the same line: asserting each req against the whole set
  # of matched lines lets two reqs pass on two different lines, so a contract that says
  # "both owners on that line" would be satisfied while no line carries both.
  # -e is required: a selector starting with "-" is otherwise parsed as an option.
  local file="$1" sel="$2" label="$3"; shift 3
  local out req
  out=$(grep -F -e "$sel" "$file" 2>/dev/null)
  if [ -z "$out" ]; then
    echo "FAIL: $label missing ($file :: no line matches '$sel')" >&2; fail=1; return
  fi
  for req in "$@"; do
    out=$(printf '%s\n' "$out" | grep -F -e "$req")
    if [ -z "$out" ]; then
      echo "FAIL: $label missing ($file :: one line matching '$sel' must also contain '$req')" >&2; fail=1; return
    fi
  done
}

# Self-pin: an emptied or truncated suite must fail, not pass. Update EXPECTED
# when adding/removing checks deliberately (same diff). Runs FIRST: a truncated
# tail removes real checks and the count goes red.
EXPECTED_CHECKS=40
actual_checks=$(grep -cE '^check([_a-z]+)? ' "$0")
if [ "$actual_checks" -ne "$EXPECTED_CHECKS" ]; then
  echo "FAIL: suite self-pin: expected $EXPECTED_CHECKS checks, found $actual_checks" >&2
  exit 1
fi

# Rollout routing pointers: the landed bullets, not the skill names alone.
check "$ROOT/skills/platform-release-engineering/SKILL.md" "must not own that coordination lifecycle" "rollout -> release-coordination boundary rule"
check "$ROOT/skills/platform-release-engineering/SKILL.md" "release document's substance and evidence discipline" "rollout -> release-doc-writer routing pointer"
# product-rd callback rule: the landed rule opening, not the skill name alone.
check "$ROOT/skills/product-rd-workflow/SKILL.md" "For research groundwork behind a selection or assessment decision" "product-rd -> multi-perspective-research callback rule"
# Doc-vs-executor consistency: the doc claims 800/600 and the executor enforces
# exactly those numbers — pin BOTH sides so a threshold change on either side
# turns the lane red instead of re-opening the doc-vs-script drift.
check_threshold_consistency "$ROOT" "doc-vs-executor description thresholds"
check "$ROOT/skills/skill-extraction-workflow/SKILL.md" "within the 800-char cap" "skill-extraction utterance-variant 800-cap rule (firing-path of the register row)"

# Routing-surface landings from the same round (description edits): pin the key
# trigger/skip tokens so a revert of any of them turns the lane red. Behavior
# oracle for these is the eval bank replay; these anchors are the cheap always-on guard.
check_frontmatter_present "$ROOT/skills/python-service-dev/SKILL.md" "Python 文件/类/函数内部重构" "python-service-dev localized-refactor trigger"
# This wording reads like "refactor this Python service" and drew that request here.
check_frontmatter_absent "$ROOT/skills/python-service-dev/SKILL.md" "重构某个 Python" "python-service-dev trigger that claims a whole-service refactor"
check_frontmatter_present "$ROOT/skills/python-service-dev/SKILL.md" "用 Python 写个命令行工具" "python-service-dev CLI trigger"
# description-scoped: the bare trigger must be gone from the frontmatter
# description line (body may legitimately discuss the boundary).
check_frontmatter_absent "$ROOT/skills/python-service-dev/SKILL.md" "Python 服务重构" "python-service-dev unqualified refactor trigger"
# One phrase carries the service-refactor trigger for every stack; the whole phrase is
# pinned, so dropping one language from it reds.
check_frontmatter_present "$ROOT/skills/software-architecture/SKILL.md" "Go/Python/Node.js/TypeScript 服务重构" "software-architecture unqualified service-refactor trigger for every stack"
check_frontmatter_present "$ROOT/skills/miniapp-product-dev/SKILL.md" "重构这个小程序页面/组件" "miniapp localized-refactor trigger"
check_frontmatter_present "$ROOT/skills/terminal-cli-dev/SKILL.md" "Coding the tool → its language's dev skill" "terminal-cli-dev language-stack CLI skip"
# The description names the rule; the body names each language and its owner.
check "$ROOT/skills/terminal-cli-dev/SKILL.md" "用 Python 写个命令行工具\" → python-service-dev" "terminal-cli-dev Python skip leg"
# Both legs of that skip clause must be reciprocated by the named stack owner,
# or the pointer sends the request to a skill that never advertises the work.
check_frontmatter_present "$ROOT/skills/go-microservice-dev/SKILL.md" "用 Go 写个命令行工具" "go-microservice-dev CLI trigger (reciprocal of terminal-cli-dev skip)"
check_frontmatter_present "$ROOT/skills/nodejs-service-dev/SKILL.md" "Node.js code: APIs, workers, CLIs" "nodejs-service-dev claims CLIs (reciprocal of terminal-cli-dev skip)"
# Without a word for requirements, "a new requirement came in, how do we do it" went to
# requirement-intent, which only clarifies.
check_frontmatter_present "$ROOT/skills/product-rd-workflow/SKILL.md" "新功能/需求" "product-rd-workflow trigger for new features and new requirements"
# The coordinator surface must carry the same carve-out, or product-rd keeps
# advertising terminal-cli-dev for language-stack CLI implementation.
check "$ROOT/skills/product-rd-workflow/SKILL.md" "must go to the service skill for its language (Go, Python, Node.js)" "product-rd coordinator CLI carve-out (owner branch)"
# Both branches are pinned separately: anchoring only the owner branch lets the
# no-owner fallback be deleted while the suite stays green, which is exactly the
# routing hole (a CLI in a language with no dev owner) this rule closes.
check "$ROOT/skills/product-rd-workflow/SKILL.md" "to \`terminal-cli-dev\` when there is none" "product-rd coordinator CLI carve-out (no-owner fallback branch, incl. destination)"
# A routing-bank case cannot guard this: a multi-stage Node request selects
# product-rd-workflow from its own wording and stays green even when the
# coordinator omits the Node owner from its dispatch map. The entry carries one
# stack list and the CLI clause names the languages whose service skill takes CLI
# work, so pin both on one line: dropping Node from either one reds. TypeScript
# stays out of the CLI clause, because typescript-dev owns only the language layer.
check_line_all "$ROOT/skills/product-rd-workflow/SKILL.md" "- Development routing:" "product-rd Development-routing line carries the Node owner in the stack list and Node.js in the CLI clause" "\`go-microservice-dev\`, \`python-service-dev\`, \`nodejs-service-dev\`, plus" "service skill for its language (Go, Python, Node.js)"
# Node.js/TypeScript architecture is owned by software-architecture, read with its
# Node.js/TypeScript part. The design gate must say so on the Node line itself and
# keep both downstream owners there: naming only the architecture owner drops the
# implementation contract, and dropping the "do not substitute" clause re-opens the
# failure the earlier no-sibling rule closed — a Node service designed from the Go
# or Python stack defaults because they were the nearest-looking ones.
check_line_all "$ROOT/skills/product-rd-workflow/references/delivery-lifecycle.md" "For Node.js backend, worker, or CLI/tooling architecture" "product-rd design gate sends Node architecture to software-architecture and names both downstream owners on that line" "use \`software-architecture\` for this gate" "its Node.js/TypeScript part" "\`platform-*\` owners" "\`nodejs-service-dev\` for the Node-side implementation contract" "do not substitute the Go or Python stack defaults" "runs this gate here"
# The owner side of the same route: the entrypoint must actually carry the part the
# gate points at, the guard against borrowing a sibling stack's defaults, and the
# trigger that makes a Node/TypeScript architecture request reach it at all.
check "$ROOT/skills/software-architecture/SKILL.md" "### Node.js / TypeScript" "software-architecture carries a Node.js/TypeScript stack part"
check "$ROOT/skills/software-architecture/SKILL.md" "The Go and Python defaults above do not transfer" "software-architecture forbids borrowing sibling stack defaults for Node"
# Two anchors, because the description names the kinds of program first and the
# question of how services are divided only among its triggers.
check_frontmatter_present "$ROOT/skills/software-architecture/SKILL.md" "Design service, CLI and desktop-host architecture" "software-architecture claims the architecture of services, command-line tools and desktop hosts"
check_frontmatter_present "$ROOT/skills/software-architecture/SKILL.md" "微服务怎么拆" "software-architecture claims how services are divided"
check_frontmatter_present "$ROOT/skills/nodejs-service-dev/SKILL.md" "Service design or refactor → software-architecture" "nodejs-service-dev routes architecture to software-architecture"
check "$ROOT/skills/defect-diagnosis/SKILL.md" "A Node.js architecture or service-boundary issue -> \`software-architecture\`" "defect-diagnosis routes Node architecture defects to software-architecture"
check "$ROOT/skills/llm-inference-integration/SKILL.md" "its architecture decisions go to \`software-architecture\`" "llm-inference-integration routes Node host architecture to software-architecture"
# Both legs of the skip clause are pinned: an unanchored leg can be deleted while
# the reciprocal trigger anchor above stays green, and the eval fixtures assert
# terminal-cli-dev must NOT receive either request.
check "$ROOT/skills/terminal-cli-dev/SKILL.md" "Go CLI → go-microservice-dev" "terminal-cli-dev Go skip leg"
check "$ROOT/skills/terminal-cli-dev/SKILL.md" "Node.js CLI → nodejs-service-dev" "terminal-cli-dev Node.js skip leg"
# CLI interface design ownership: both surfaces must say terminal-cli-dev owns the
# command/flag/help contract even with nothing rendered, or non-rendered CLI design
# goes back to having no owner (terminal skipped it, the stack skills scope to
# implementation) — the gap two independent reviewer lanes hit.
check_frontmatter_present "$ROOT/skills/terminal-cli-dev/SKILL.md" "Design terminal UIs and CLI commands, flags and help" "terminal-cli-dev claims the CLI contract"
check "$ROOT/skills/terminal-cli-dev/SKILL.md" "is a terminal surface even when it emits only plain text" "terminal-cli-dev owns the non-rendered CLI contract"
check "$ROOT/skills/product-rd-workflow/SKILL.md" "command/subcommand/flag/help contract, even when nothing is rendered" "product-rd mirrors CLI-contract ownership"
# testing-strategy must not re-claim language-stack CLI test IMPLEMENTATION: that
# claim collided with the CLI carve-out every stack dev owner and the coordinator
# carry, so the line is scoped to the interface contract it actually owns.
check_line_all "$ROOT/skills/testing-strategy/SKILL.md" "- Use \`terminal-cli-dev\` for" "testing-strategy scopes terminal-cli-dev to the interface contract, not language-stack CLI implementation" "terminal interface contract"
check_frontmatter_present "$ROOT/skills/platform-release-engineering/SKILL.md" "Release scope, merge or tag → release-coordination" "rollout description prod-release skip"
check "$ROOT/skills/app-cross-platform-dev/agents/openai.yaml" "React Native" "app-cross-platform-dev openai overlay RN parity"
# The Go playbook's Dependency Direction diagram must show import direction: read
# as imports, the arrow it used to draw told the domain to import a database
# adapter, against the rule text of the same section. The three import lines are
# pinned as WHOLE lines: a substring pin passes when a further arrow is appended
# to a line (`... -> domain -> infrastructure adapter`), which restores the
# contradiction. The absent pin covers singular and plural, and the run-time
# `calls` line does not contain it because an interface sits between.
check_exact_line() { # <file> <whole line> <label>
  if ! grep -qxF -e "$2" "$1" 2>/dev/null; then
    echo "FAIL: $3 missing as a whole line ($1 :: $2)" >&2
    fail=1
  fi
}
check_absent "$ROOT/skills/software-architecture/references/go-architecture-playbook.md" "domain -> infrastructure" "Go playbook diagram does not draw the domain importing adapters"
check_exact_line "$ROOT/skills/software-architecture/references/go-architecture-playbook.md" "imports:  transport -> application/service -> domain" "Go playbook import line ends at the domain"
check_exact_line "$ROOT/skills/software-architecture/references/go-architecture-playbook.md" "          infrastructure adapters -> domain" "Go playbook diagram shows adapters importing the domain"
check_exact_line "$ROOT/skills/software-architecture/references/go-architecture-playbook.md" "          application/service -> generated clients/contracts" "Go playbook generated-code import line ends at the generated code"
check "$ROOT/skills/software-architecture/references/go-architecture-playbook.md" "The domain never imports an adapter package." "Go playbook states the domain import rule beside the diagram"

if [ "$fail" -eq 0 ]; then
  echo "routing_pointer_integrity_ok"
fi
exit "$fail"
