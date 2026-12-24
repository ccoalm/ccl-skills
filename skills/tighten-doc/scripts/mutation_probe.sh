#!/usr/bin/env bash
# Measured differential sensitivity: for each predicate, replace its code literal so that it disappears from the results
# and confirm that the self-test suite turns red. A predicate that stays green has no coverage.
#
# Why the mutation must be **applied**, not asserted: this directory really fell for two mutations that prove nothing:
#   ① the severity argument of add() was changed while the assertion compares the set of codes;
#      a change in a dimension the oracle does not observe passes falsely, all green;
#   ② a crashed script has no FAIL line either, so looking only for FAIL lines reads a crash as green.
# So the test looks at both the exit code and the FAIL lines.
set -uo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
work="$(mktemp -d)"; trap 'rm -rf "${work}"' EXIT
cp -R "${here}" "${work}/scripts"
cd "${work}/scripts" || exit 1

bash test_figure_and_doc_lint.sh >/dev/null 2>&1 || {
  echo "BASELINE-RED: the suite is red before any mutation, the experiment is void"; exit 1; }
echo "baseline: GREEN"

# The list of predicates is **derived from the source**, not written by hand: a hand-written list misses new predicates,
# and one it misses has no coverage at all. An independent review really caught this: the hand-written 24
# lacked PARSE / C4-VIEWBOX / C4-EDGE-VAGUE.
extract_codes() {  # <linter-file>
  # Must cover **every way of emitting a finding and every level**. The denominator was too small twice:
  #   ① only add(...) and the error tuples were recognized, which missed CONTRACT-MISSING / CONTRACT-INVALID
  #      because they go through findings.append({'code': ...});
  #   ② the level was written as ERROR|WARN, so changing a predicate to INFO made it **leave the denominator silently**:
  #      the total looked unchanged while one fewer was covered. Always match the level with [A-Z]+; do not enumerate.
  python3 - "$1" <<'PYEOF'
import re, sys
src = open(sys.argv[1], encoding="utf8").read()
pats = [
    r"""add\(\s*['"][A-Z]+['"]\s*,\s*['"]([A-Z0-9][A-Z0-9-]*)['"]""",   # add('<level>', 'CODE'
    r"""\(\s*['"][A-Z]+['"]\s*,\s*['"]([A-Z0-9][A-Z0-9-]*)['"]""",      # ('<level>', 'CODE'
    r"""['"]code['"]\s*:\s*['"]([A-Z0-9][A-Z0-9-]*)['"]""",                    # {'code': 'CODE'
]
codes = set()
for pat in pats:
    codes |= set(re.findall(pat, src))
codes.discard("MUTANT-GONE")
for c in sorted(codes):
    print(c)
PYEOF
}
codes_fig="$(extract_codes figure-lint.py)"
codes_doc="$(extract_codes doc-lint.py)"
echo "codes_from_source: figure=$(echo "${codes_fig}" | wc -w | tr -d ' ') doc=$(echo "${codes_doc}" | wc -w | tr -d ' ')"

pass=0; total=0; missed=""
probe() {
  local file="$1" code="$2"
  total=$((total + 1))
  cp "${file}" "${file}.bak"
  MUT_FILE="${file}" MUT_CODE="${code}" python3 -c '
import os
p = os.environ["MUT_FILE"]
s = open(p, encoding="utf8").read()
open(p, "w").write(s.replace("'"'"'" + os.environ["MUT_CODE"] + "'"'"'", "'"'"'MUTANT-GONE'"'"'"))
'
  local out rc
  out="$(bash test_figure_and_doc_lint.sh 2>&1)"; rc=$?
  mv "${file}.bak" "${file}"
  # Use a here-string, not a pipe: under pipefail, grep -q exits on the first match, the writer may get SIGPIPE,
  # the pipe's status becomes non-zero, and a mutation that did turn red is recorded as "no coverage".
  if [ "${rc}" -ne 0 ] && grep -q FAIL <<<"${out}"; then
    pass=$((pass + 1)); printf '  %-28s RED  ok\n' "${code}"
  else
    missed="${missed} ${code}"; printf '  %-28s GREEN  NO-COVERAGE\n' "${code}"
  fi
}
for c in ${codes_fig}; do probe figure-lint.py "${c}"; done
for c in ${codes_doc}; do probe doc-lint.py "${c}"; done
# The derived set must cover every code the linters really emitted on the self-test corpus.
# Without this assertion, a new predicate that emits in a way the derivation regexes do not recognize would silently have no coverage.
emitted="$(
  { python3 figure-lint.py tests/svg/*.svg --json 2>/dev/null || true
    python3 doc-lint.py tests/doc/*.md --json 2>/dev/null || true
  } | python3 -c '
import json, sys
codes = set()
for chunk in sys.stdin.read().split("\n{"):
    text = chunk if chunk.startswith("{") else "{" + chunk
    try:
        d = json.loads(text)
    except Exception:
        continue
    for v in d.get("files", d).values():   # the top level of the doc-lint JSON is the file map itself, there is no files key
        codes |= {x["code"] for x in v["findings"]}
print(" ".join(sorted(codes)))
')"
# codes_* are separated by newlines; normalize them to single spaces before the containment match,
# or the case pattern never matches and every code is falsely reported as a gap (this script really hit that).
derived=" $(printf '%s %s' "${codes_fig}" "${codes_doc}" | tr '\n' ' ' | tr -s ' ') "
for c in ${emitted}; do
  case "${derived}" in
    *" ${c} "*) ;;
    *) echo "DERIVATION-GAP: ${c} is really emitted but is not in the derived list, so that predicate has no mutation coverage"; missed="${missed} ${c}";;
  esac
done
echo "differential_sensitivity=${pass}/${total}"
[ -n "${missed}" ] && { echo "uncovered:${missed}"; exit 1; }
echo "mutation_probe_ok"
