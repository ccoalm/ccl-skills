#!/usr/bin/env bash
# Differential self-test, predicate by predicate: each fixture must trigger only its own finding, and the control group must be clean.
#
# This makes items 1 and 2 of references/figure-and-table-craft.md §8 mechanical:
#   1) prove that the checker can report a failure before you trust its green;
#   2) a changed criterion needs its fixture changed too; this test guards against "the fixture no longer tests anything but still passes".
#
# Traps already fallen into; read them before you change this file:
#   - bash swallows CJK punctuation right after $var into the variable name (happened twice): always interpolate with ${var}.
#   - When you change a function signature, change its call sites too: the parameter ext was once added to the signature and a call site forgotten;
#     the first expectation (the control group) was swallowed as ext, and everything stayed green although control.svg was no longer clean.
#     Too few arguments now fail directly, and the table of expectations **must match in full**: one file too many or too few in the report fails,
#     so an unexpected file (say, a wildcard that matches figure-contract.json) can no longer be ignored silently.
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
fail=0

note() { printf '%s\n' "$*"; }
bad()  { printf 'FAIL %s\n' "$*"; fail=1; }

# run_expect <linter> <fixture-dir> <ext> <expectation>...
#   an expectation has the form "file=CODE[,CODE]"; nothing after the equals sign means the fixture must be clean.
run_expect() {
  if [ "$#" -lt 4 ]; then
    bad "run_expect: too few arguments (needs linter dir ext expectation...), got $#"; return
  fi
  local linter="$1" dir="$2" ext="$3"; shift 3
  local json
  # Both linters return non-zero when they have findings (in json mode too), so the exit code cannot show that a run failed;
  # the test is "does the output parse as JSON".
  json="$(python3 "${here}/${linter}" "${dir}"/*."${ext}" --json 2>/dev/null)"
  printf '%s' "${json}" | python3 -c 'import json,sys; json.load(sys.stdin)' 2>/dev/null || {
    bad "${linter} produced no parseable JSON (${dir})"; return; }

  local result
  result="$(printf '%s' "${json}" | LINT_EXPECT="$*" python3 -c '
import json, sys, os
d = json.load(sys.stdin)
files = d.get("files", d)
actual = {os.path.basename(k): sorted({x["code"] for x in v["findings"]}) for k, v in files.items()}
want = {}
for spec in os.environ["LINT_EXPECT"].split():
    name, _, codes = spec.partition("=")
    want[name] = sorted(c for c in codes.split(",") if c)
problems = []
for name in sorted(set(want) - set(actual)):
    problems.append("listed in the expectations but missing from the report: " + name)
for name in sorted(set(actual) - set(want)):
    problems.append("in the report but not listed in the expectations (findings=%s): %s" % (actual[name] or [], name))
for name in sorted(set(want) & set(actual)):
    if want[name] != actual[name]:
        problems.append("%s expected %s got %s" % (name, want[name] or [], actual[name] or []))
print("\n".join(problems))
')" || { bad "${linter}: comparing the results failed"; return; }
  if [ -n "${result}" ]; then
    while IFS= read -r line; do
      [ -n "${line}" ] && bad "${linter}: ${line}"
    done <<<"${result}"
  fi
}

note "== figure-lint differential, per predicate =="
run_expect figure-lint.py "${here}/tests/svg" svg \
  'control.svg=' \
  'no-title.svg=C4-TITLE' \
  'no-legend.svg=C4-LEGEND' \
  'low-contrast.svg=WCAG-143' \
  'overflow.svg=SVG-OVERFLOW' \
  'no-group.svg=GROUPING' \
  'ungrouped-card.svg=GROUPING' \
  'unlabeled-edge.svg=C4-EDGE-LABEL' \
  'offcontract-shape.svg=CONTRACT-COLOR-TOKEN' \
  'malformed.svg=PARSE' \
  'bad-viewbox.svg=GEOMETRY' \
  'no-viewbox.svg=C4-VIEWBOX' \
  'edge-no-arrow.svg=C4-EDGE-DIRECTION' \
  'edge-vague.svg=C4-EDGE-VAGUE' \
  'transformed.svg=CONTRAST-UNSUPPORTED' \
  'crossings.svg=GRAPH-CROSSINGS' \
  'figure-is-a-list.svg=FIGURE-IS-A-LIST,GROUPING' \
  'flow-mixed.svg=FLOW-DIRECTION-MIXED' \
  'no-aria.svg=FIGURE-A11Y-STRUCTURE' \
  'cvd-confusable.svg=' \
  'decorative-line.svg=' \
  'blackmarker.svg=CONTRACT-COLOR-TOKEN' \
  'unsafe-script.svg=SVG-NOT-SELF-CONTAINED' \
  'unsafe-external-ref.svg=SVG-NOT-SELF-CONTAINED' \
  'unsafe-noxmlns.svg=SVG-NOT-SELF-CONTAINED' \
  'unsafe-css-url.svg=SVG-NOT-SELF-CONTAINED' \
  'unsafe-css-import.svg=SVG-NOT-SELF-CONTAINED' \
  'unsafe-event-handler.svg=SVG-NOT-SELF-CONTAINED' \
  'foreign-ns-title.svg=C4-TITLE' \
  'self-contained-ok.svg='

note "== doc-lint differential, per predicate =="
run_expect doc-lint.py "${here}/tests/doc" md \
  'control.md=' \
  'tables-only-clean.md=' \
  'fake-header.md=WCAG-131-FAKE-HEADING' \
  'no-unit.md=TABLE-NO-UNIT' \
  'should-be-chart.md=ICD203-9-SHOULD-BE-CHART' \
  'imbalance.md=CARRIER-IMBALANCE,ICD203-9-SHOULD-BE-CHART' \
  'fig-dangling.md=FIG-REF-DANGLING' \
  'fig-orphan.md=FIG-ORPHAN' \
  'fig-orphan-captioned.md=FIG-ORPHAN' \
  'empty-header.md=WCAG-131-TABLE' \
  'wide-table.md=TABLE-WIDE' \
  'unfilled.md=TABLE-UNFILLED' \
  'fenced-noise.md='

# Without a contract, hint that "a repeated value should become a token"; uses its own directory so it does not pollute the contract tests
t3="$(mktemp -d)"
# Only a figure with several colors, each repeated several times, triggers this; build it on the spot, do not commit it
python3 - "${t3}/multi.svg" <<'SVGEOF'
import sys
cols = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00"]
parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" role="img" aria-label="many repeated colours"><title>many repeated colours</title><g>']
y = 5
for c in cols:
    for _ in range(3):
        parts.append(f'<rect x="10" y="{y}" width="12" height="8" fill="{c}"/>')
        y += 10
parts.append("</g></svg>")
open(sys.argv[1], "w").write("".join(parts))
SVGEOF
out2="$(python3 "${here}/figure-lint.py" "${t3}"/*.svg 2>/dev/null)"; rc2=$?
case "${out2}" in *VALUE-SHOULD-BE-TOKEN*) ;; *) bad "no contract and several repeated colors, but VALUE-SHOULD-BE-TOKEN was not reported";; esac
[ "${rc2}" = 1 ] || bad "exit code for several repeated colors should be 1 (CONTRACT-MISSING is an ERROR), got ${rc2}"
# The rule says ">2 times should become a token": a single color repeated 3 times must be reported too, or the rule and the implementation disagree
python3 - "${t3}/one.svg" <<'SVGEOF2'
import sys
parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" role="img" aria-label="one repeated colour"><title>one repeated colour</title><g>']
y = 5
for _ in range(3):
    parts.append(f'<rect x="10" y="{y}" width="12" height="8" fill="#0072B2"/>')
    y += 10
parts.append("</g></svg>")
open(sys.argv[1], "w").write("".join(parts))
SVGEOF2
out2b="$(python3 "${here}/figure-lint.py" "${t3}/one.svg" 2>/dev/null)"; rc2b=$?
case "${out2b}" in *VALUE-SHOULD-BE-TOKEN*) ;; *) bad "one color repeated 3 times did not report VALUE-SHOULD-BE-TOKEN (rule and implementation disagree)";; esac
[ "${rc2b}" = 1 ] || bad "exit code for one repeated color should be 1 (CONTRACT-MISSING is an ERROR), got ${rc2b}"
rm -rf "${t3}"

# Measure the CVD distance only when the contract **explicitly declares semantic colors**, and only report the number, never a verdict
t3b="$(mktemp -d)"
cp "${here}/tests/svg/cvd-confusable.svg" "${t3b}/"
cat >"${t3b}/figure-contract.json" <<'JSON'
{ "canvas_ratios": [2.0], "font_scale": [14],
  "color_tokens": {"ink":"#111827","warn":"#B54708","crit":"#B42318","ok":"#009E73","surface":"#FFFFFF"},
  "semantic_colors": {"warning":"#B54708","critical":"#B42318","ok":"#009E73"} }
JSON
out3b="$(python3 "${here}/figure-lint.py" "${t3b}/cvd-confusable.svg" 2>/dev/null)"; rc3b=$?
case "${out3b}" in *CVD-DISTANCE*) ;; *) bad "the contract declares semantic colors but CVD-DISTANCE was not measured";; esac
case "${out3b}" in *"This is a measurement, not a verdict"*) ;; *) bad "the CVD-DISTANCE text does not say that this is a measurement";; esac
# If "report the number, set no threshold" made the exit code non-zero, the exit code would contradict the claim: it must be INFO with exit code 0
[ "${rc3b}" = 0 ] || bad "with only a CVD-DISTANCE measurement the exit code should be 0 (INFO does not block), got ${rc3b}"
case "${out3b}" in *INFO*) ;; *) bad "CVD-DISTANCE is not marked INFO";; esac
# An invalid semantic_colors must report CONTRACT-INVALID; it must neither crash nor be dropped silently to an empty set
for bad_sc in '["#B54708","#B42318"]' '"#B54708"' '{"a":"red","b":"#B42318"}' '{"a":"#123456","b":"#B42318"}'; do
  cat >"${t3b}/figure-contract.json" <<JSON
{ "canvas_ratios": [2.0], "font_scale": [14],
  "color_tokens": {"ink":"#111827","warn":"#B54708","crit":"#B42318","ok":"#009E73","surface":"#FFFFFF"},
  "semantic_colors": ${bad_sc} }
JSON
  o="$(python3 "${here}/figure-lint.py" "${t3b}/cvd-confusable.svg" 2>&1)"; r=$?
  case "${o}" in *CONTRACT-INVALID*) ;; *) bad "invalid semantic_colors ${bad_sc} did not report CONTRACT-INVALID";; esac
  case "${o}" in *Traceback*) bad "invalid semantic_colors ${bad_sc} crashed the checker";; esac
  [ "${r}" = 1 ] || bad "invalid semantic_colors ${bad_sc} should be an ERROR (exit code 1), got ${r}"
done
# Without declared semantic colors, never guess meaning from the rendered colors
out3c="$(python3 "${here}/figure-lint.py" "${here}/tests/svg/cvd-confusable.svg" 2>/dev/null || true)"
case "${out3c}" in *CVD-*) bad "the contract declares no semantic colors but CVD-* was reported (decorative colors taken for semantic ones)";; esac
rm -rf "${t3b}"

# Theme dimension: the same hard-coded colors fail on another theme's background; a pure black background has its own hint.
t4="$(mktemp -d)"
cp "${here}/tests/svg/control.svg" "${t4}/"
cat >"${t4}/figure-contract.json" <<'JSON'
{ "canvas_ratios": [2.0], "font_scale": [13,14],
  "color_tokens": {"ink":"#111827","primary":"#0072B2","critical":"#D55E00","ok":"#009E73","surface":"#FFFFFF"},
  "themes": { "light": {"surface":"#FFFFFF"}, "dark": {"surface":"#000000"} } }
JSON
out4="$(python3 "${here}/figure-lint.py" "${t4}"/control.svg 2>/dev/null)"; rc4=$?
[ "${rc4}" = 2 ] || bad "exit code for the theme case should be 2 (WARN only), got ${rc4}"
case "${out4}" in *THEME-CONTRAST*) ;; *) bad "THEME-CONTRAST not reported under the dark theme";; esac
case "${out4}" in *THEME-PURE-BLACK*) ;; *) bad "THEME-PURE-BLACK not reported for a pure black theme background";; esac
# A theme background that is not a valid #RRGGBB must be reported as an invalid contract; otherwise the theme is skipped silently = a false pass
cat >"${t4}/figure-contract.json" <<'JSON'
{ "canvas_ratios": [2.0], "font_scale": [13,14],
  "color_tokens": {"ink":"#111827","primary":"#0072B2","critical":"#D55E00","ok":"#009E73","surface":"#FFFFFF"},
  "themes": { "light": {"surface":"#FFFFFF"}, "dark": {"surface":"black"} } }
JSON
out4b="$(python3 "${here}/figure-lint.py" "${t4}"/control.svg 2>/dev/null)"; rc4b=$?
case "${out4b}" in *CONTRACT-INVALID*) ;; *) bad "themes.dark.surface is not hex but CONTRACT-INVALID was not reported (skipped silently = a false pass)";; esac
[ "${rc4b}" = 1 ] || bad "an invalid contract should be an ERROR (exit code 1), got ${rc4b}"
cat >"${t4}/figure-contract.json" <<'JSON'
{ "canvas_ratios": [2.0], "font_scale": [13,14],
  "color_tokens": {"ink":"#111827","primary":"#0072B2","critical":"#D55E00","ok":"#009E73","surface":"#FFFFFF"},
  "themes": { "light": {"surface":"#FFFFFF"}, "dark": {"surface":[255]} } }
JSON
out4c="$(python3 "${here}/figure-lint.py" "${t4}"/control.svg 2>/dev/null || true)"
case "${out4c}" in *CONTRACT-INVALID*) ;; *) bad "themes.dark.surface is not a string but CONTRACT-INVALID was not reported";; esac

# When the background cannot be resolved reliably, never judge theme contrast from the global background: report openly that it was not judged
t4u="$(mktemp -d)"
cp "${here}/tests/svg/transformed.svg" "${t4u}/"
cat >"${t4u}/figure-contract.json" <<'JSON'
{ "canvas_ratios": [2.0], "font_scale": [13,14],
  "color_tokens": {"ink":"#111827","primary":"#0072B2","surface":"#FFFFFF"},
  "themes": { "light": {"surface":"#FFFFFF"}, "dark": {"surface":"#0B0F19"} } }
JSON
out4u="$(python3 "${here}/figure-lint.py" "${t4u}/transformed.svg" 2>/dev/null || true)"
case "${out4u}" in *THEME-UNASSESSED*) ;; *) bad "geometry is unreliable but THEME-UNASSESSED was not reported";; esac
case "${out4u}" in *THEME-CONTRAST*) bad "geometry is unreliable but THEME-CONTRAST was still judged (a false failure from an unreliable background)";; esac
rm -rf "${t4u}"

# An outline with fill="none" is not a panel: an outline around low-contrast text must not exempt it from THEME-CONTRAST
t4s="$(mktemp -d)"
cat >"${t4s}/stroked.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" role="img" aria-label="stroked box"><title>stroked box</title><g>
<rect x="0" y="0" width="400" height="200" fill="#FFFFFF"/>
<rect x="20" y="20" width="200" height="60" fill="none" stroke="#0072B2"/>
<text x="30" y="55" font-size="14" fill="#111827">深色小字</text>
</g></svg>
SVG
cat >"${t4s}/figure-contract.json" <<'JSON'
{ "canvas_ratios": [2.0], "font_scale": [14],
  "color_tokens": {"ink":"#111827","primary":"#0072B2","surface":"#FFFFFF"},
  "themes": { "light": {"surface":"#FFFFFF"}, "dark": {"surface":"#0B0F19"} } }
JSON
out4s="$(python3 "${here}/figure-lint.py" "${t4s}/stroked.svg" 2>/dev/null || true)"
case "${out4s}" in *THEME-CONTRAST*) ;; *) bad "an outline with fill=none was taken for a panel and exempted from THEME-CONTRAST";; esac
rm -rf "${t4s}"

# An undirected connection without an arrow at either end must not be given a direction from the writing order of d
t5="$(mktemp -d)"
cat >"${t5}/undirected.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" role="img" aria-label="undirected"><title>undirected</title>
<defs><marker id="a" refX="10" refY="6"><path d="M1 1L11 6L1 11Z" fill="#0072B2"/></marker></defs><g>
<rect x="0" y="0" width="400" height="200" fill="#FFFFFF"/>
<path d="M10 20L200 20" fill="none" stroke="#0072B2"/>
<path d="M200 60L10 60" fill="none" stroke="#0072B2"/>
<path d="M10 100L200 100" fill="none" stroke="#0072B2"/>
<path d="M200 140L10 140" fill="none" stroke="#0072B2"/>
</g></svg>
SVG
out5="$(python3 "${here}/figure-lint.py" "${t5}/undirected.svg" 2>/dev/null || true)"
case "${out5}" in *FLOW-DIRECTION-MIXED*) bad "connections without arrows were judged as mixed flow from the writing order of d";; esac
rm -rf "${t5}"

# No false report when the theme matches
cat >"${t4}/figure-contract.json" <<'JSON'
{ "canvas_ratios": [2.0], "font_scale": [13,14],
  "color_tokens": {"ink":"#111827","primary":"#0072B2","critical":"#D55E00","ok":"#009E73","surface":"#FFFFFF"},
  "themes": { "light": {"surface":"#FFFFFF"} } }
JSON
out5="$(python3 "${here}/figure-lint.py" "${t4}"/control.svg 2>/dev/null || true)"
case "${out5}" in *THEME-CONTRAST*) bad "THEME-CONTRAST reported falsely with a single light theme";; esac
rm -rf "${t4}"

# ---- Contract conformance: missing / matching / not matching / corrupt / several directories ----
note "== figure-lint contract conformance =="
tmp="$(mktemp -d)"; t2="$(mktemp -d)"
trap 'rm -rf "${tmp}" "${t2}"' EXIT
cp "${here}/tests/svg/control.svg" "${tmp}/"

out="$(python3 "${here}/figure-lint.py" "${tmp}" 2>/dev/null || true)"
case "${out}" in *CONTRACT-MISSING*) ;; *) bad "the contract is missing but CONTRACT-MISSING was not reported";; esac


# Matching: uses the real values of control.svg and must be clean (check the fixture's true values before you write a negative case,
# or you write a contract that "in fact matches" and the assertion stays green forever; this really happened).
cat >"${tmp}/figure-contract.json" <<'JSON'
{ "canvas_ratios": [2.0], "font_scale": [13, 14],
  "color_tokens": { "ink": "#111827", "primary": "#0072B2", "critical": "#D55E00",
                    "ok": "#009E73", "surface": "#FFFFFF" } }
JSON
out="$(python3 "${here}/figure-lint.py" "${tmp}" 2>/dev/null || true)"
case "${out}" in *CONTRACT-MISSING*) bad "the contract exists but CONTRACT-MISSING is still reported";; esac
case "${out}" in
  *CONTRACT-RATIO*|*CONTRACT-FONT-SCALE*|*CONTRACT-COLOR-TOKEN*)
    bad "the contract matches the fixture but a deviation was reported (false positive)";;
esac

# Not matching: assert each of the three dimensions on its own. An OR (any one of three passes) would lose coverage of the other two for good;
# a mutation showed it: with CONTRACT-RATIO deleted the suite stayed green because FONT-SCALE covered for it.
cat >"${tmp}/figure-contract.json" <<'JSON'
{ "canvas_ratios": [1.778], "font_scale": [99], "color_tokens": { "ink": "#000000" } }
JSON
out="$(python3 "${here}/figure-lint.py" "${tmp}" 2>/dev/null || true)"
for want in CONTRACT-RATIO CONTRACT-FONT-SCALE CONTRACT-COLOR-TOKEN; do
  case "${out}" in
    *"${want}"*) ;;
    *) bad "the contract does not match but ${want} was not reported: the contract check of that dimension does nothing";;
  esac
done

# Corrupt: a syntax error and an invalid type must both report CONTRACT-INVALID and must not crash.
printf '{ "canvas_ratios": [1.778,, }' >"${tmp}/figure-contract.json"
out="$(python3 "${here}/figure-lint.py" "${tmp}" 2>/dev/null || true)"
case "${out}" in *CONTRACT-INVALID*) ;; *) bad "the contract has a syntax error but CONTRACT-INVALID was not reported";; esac

cat >"${tmp}/figure-contract.json" <<'JSON'
{ "canvas_ratios": "not-a-list", "font_scale": [ {"x": 1} ], "color_tokens": 42 }
JSON
out="$(python3 "${here}/figure-lint.py" "${tmp}" 2>/dev/null || true)"
case "${out}" in *CONTRACT-INVALID*) ;; *) bad "the contract has invalid types but CONTRACT-INVALID was not reported (or the checker crashed)";; esac

# Several directories: two trees with their own contracts must each be judged by the nearest one; the first tree's contract must not be applied to the second.
mkdir -p "${t2}/a" "${t2}/b"
cp "${here}/tests/svg/control.svg" "${t2}/a/"
cp "${here}/tests/svg/control.svg" "${t2}/b/"
cat >"${t2}/a/figure-contract.json" <<'JSON'
{ "canvas_ratios": [2.0], "font_scale": [13, 14],
  "color_tokens": { "ink": "#111827", "primary": "#0072B2", "critical": "#D55E00",
                    "ok": "#009E73", "surface": "#FFFFFF" } }
JSON
cat >"${t2}/b/figure-contract.json" <<'JSON'
{ "canvas_ratios": [1.5], "font_scale": [13, 14],
  "color_tokens": { "ink": "#111827", "primary": "#0072B2", "critical": "#D55E00",
                    "ok": "#009E73", "surface": "#FFFFFF" } }
JSON
out="$(python3 "${here}/figure-lint.py" "${t2}/a/control.svg" "${t2}/b/control.svg" --json 2>/dev/null || true)"
printf '%s' "${out}" | python3 -c '
import json, sys, os
d = json.load(sys.stdin)
per = {os.path.basename(os.path.dirname(k)): sorted({x["code"] for x in v["findings"]})
       for k, v in d["files"].items()}
sys.exit(0 if per.get("a") == [] and "CONTRACT-RATIO" in per.get("b", []) else 1)
' 2>/dev/null || bad "several directories were not judged by their own nearest contract (a should be clean, b should report CONTRACT-RATIO)"

# ---- Regression of the exit code contract ----
# Both CLIs declare "ERROR=1 / WARN only=2 / clean=0", the same in plain and --json mode.
# The suite used to ignore exit codes throughout (|| true), so changing 1 to 0 did not turn it red: the contract was unprotected.
note "== exit code contract (0 clean / 2 WARN only / 1 any ERROR) =="
assert_rc() {  # <expected code> <description> <command...>
  "${@:3}" >/dev/null 2>&1
  local rc=$?
  [ "${rc}" -eq "$1" ] || bad "exit code contract: $2 expected $1 got ${rc}"
}
for mode in "" "--json"; do
  label="${mode:-plain}"
  assert_rc 0 "figure-lint clean (${label})" python3 "${here}/figure-lint.py" "${here}/tests/svg/control.svg" ${mode}
  assert_rc 1 "figure-lint with an ERROR (${label})" python3 "${here}/figure-lint.py" "${here}/tests/svg/no-title.svg" ${mode}
  assert_rc 2 "figure-lint WARN only (${label})" python3 "${here}/figure-lint.py" "${here}/tests/svg/transformed.svg" ${mode}
  assert_rc 0 "doc-lint clean (${label})" python3 "${here}/doc-lint.py" "${here}/tests/doc/control.md" ${mode}
  assert_rc 1 "doc-lint with an ERROR (${label})" python3 "${here}/doc-lint.py" "${here}/tests/doc/fig-dangling.md" ${mode}
  assert_rc 2 "doc-lint WARN only (${label})" python3 "${here}/doc-lint.py" "${here}/tests/doc/no-unit.md" ${mode}
done

# ---- A file that cannot be read must not stop the batch ----
# **Do not commit** a fixture that is not UTF-8: it breaks repository-wide scanners (the leakage audit's sed reported
# illegal byte sequence). Generating it on the spot is enough.
note "== isolation of read failures =="
python3 -c "open('${tmp}/non-utf8.svg','wb').write(b'<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 10 10\"><title>\xff\xfe</title></svg>')"
cp "${here}/tests/svg/control.svg" "${tmp}/ok.svg"
cp "${here}/tests/svg/figure-contract.json" "${tmp}/"
mixed="$(python3 "${here}/figure-lint.py" "${tmp}/non-utf8.svg" "${tmp}/ok.svg" --json 2>/dev/null)"
printf '%s' "${mixed}" | python3 -c '
import json, sys, os
d = json.load(sys.stdin)
per = {os.path.basename(k): sorted({x["code"] for x in v["findings"]}) for k, v in d["files"].items()}
ok = per.get("non-utf8.svg") == ["READ"] and per.get("ok.svg") == []
sys.exit(0 if ok else 1)
' 2>/dev/null || bad "the bad file was not isolated: expected non-utf8.svg=[READ] and ok.svg clean, got ${mixed}"

# doc-lint likewise: a bad .md reports READ and the run goes on; it must not silently count as clean.
python3 -c "open('${tmp}/bad.md','wb').write(b'# t\n\xff\xfe\n')"
cp "${here}/tests/doc/control.md" "${tmp}/good.md"
dmixed="$(python3 "${here}/doc-lint.py" "${tmp}/bad.md" "${tmp}/good.md" --json 2>/dev/null)"
printf '%s' "${dmixed}" | python3 -c '
import json, sys, os
d = json.load(sys.stdin)
per = {os.path.basename(k): sorted({x["code"] for x in v["findings"]}) for k, v in d.get("files", d).items()}
sys.exit(0 if per.get("bad.md") == ["READ"] and per.get("good.md") == [] else 1)
' 2>/dev/null || bad "doc-lint did not isolate the bad file: expected bad.md=[READ] and good.md clean, got ${dmixed}"

# ---- CommonMark §4.5 fence state machine, counting outer mermaid fences, and the -- argument terminator ----
note "== doc-lint CommonMark fences and the -- argument boundary =="
tfence="$(mktemp -d)"
cat >"${tfence}/four-tick.md" <<'MDEOF'
# 四反引号外层示例块

````markdown
示例：
```mermaid
graph LR
  A --> B
```
```mermaid
graph LR
  B --> C
```
```mermaid
graph LR
  C --> D
```
```
内层普通围栏
```
````

|  |  |
|---|---|
| a | 1 |
MDEOF
out_ft="$(python3 "${here}/doc-lint.py" "${tfence}/four-tick.md" --json 2>/dev/null)"; rc_ft=$?
[ "${rc_ft}" -eq 1 ] || bad "a table without a header right after an outer four-backtick block should report ERROR (rc=1), got rc=${rc_ft}"
printf '%s' "${out_ft}" | python3 -c '
import json, sys
d = json.load(sys.stdin)
v = next(iter(d.values()))
codes = sorted({x["code"] for x in v["findings"]})
sys.exit(0 if codes == ["WCAG-131-TABLE"] and v["stats"]["figures"] == 0 else 1)
' 2>/dev/null || bad "lost track in the four-backtick sample block, or counted the sample mermaid: got ${out_ft}"

cat >"${tfence}/tilde-inside-bt.md" <<'MDEOF'
# 反引号围栏内含波浪线

```text
~~~
still inside fence
```

|  |  |
|---|---|
| a | 1 |
MDEOF
assert_rc 1 "a table without a header must still be found after a backtick fence that contains ~~~" python3 "${here}/doc-lint.py" "${tfence}/tilde-inside-bt.md"

cat >"${tfence}/inline-bt.md" <<'MDEOF'
# 行首行内三反引号代码段

```foo``` 是行内代码段，不是未闭合围栏。

|  |  |
|---|---|
| a | 1 |
MDEOF
assert_rc 1 "an inline triple-backtick span at the start of a line must not swallow the ERROR of a later table" python3 "${here}/doc-lint.py" "${tfence}/inline-bt.md"

cat >"${tfence}/root-indented-code.md" <<'MDEOF'
# 根级 4 空格缩进代码行不是围栏起点

    ```not-a-fence

|  |  |
|---|---|
| a | 1 |
MDEOF
assert_rc 1 "backticks indented by 4 spaces at root level must not open an unclosed fence" python3 "${here}/doc-lint.py" "${tfence}/root-indented-code.md"

cat >"${tfence}/list-nested-fence.md" <<'MDEOF'
# 列表项内缩进围栏代码块应正常剥离

- 外层步骤
  - 内层子步骤：
    ```markdown
    |  |  |
    |---|---|
    | a | 1 |
    ```
MDEOF
assert_rc 0 "a sample bad table in a validly indented fence inside a list item should be stripped" python3 "${here}/doc-lint.py" "${tfence}/list-nested-fence.md"

cat >"${tfence}/lazy-continuation-fence.md" <<'MDEOF'
# 惰性续行不结束列表项

- 外层步骤的第一行
顶格惰性续行仍属上面的列表项

    ```markdown
    |  |  |
    |---|---|
    | a | 1 |
    ```

列表之后的正文。
MDEOF
assert_rc 0 "a sample bad table in a fence inside a list, after a lazy continuation line, should be stripped" python3 "${here}/doc-lint.py" "${tfence}/lazy-continuation-fence.md"

cat >"${tfence}/heading-ends-list.md" <<'MDEOF'
# 标题打断列表

- 列表项
## 紧跟的标题结束列表
    ```not-a-fence

|  |  |
|---|---|
| a | 1 |
MDEOF
assert_rc 1 "after a heading, backticks indented by 4 spaces at root level must not open a fence through leftover list indentation" python3 "${here}/doc-lint.py" "${tfence}/heading-ends-list.md"

cp "${here}/tests/doc/empty-header.md" "${tfence}/--dash-bad.md"
(
  cd "${tfence}" && python3 "${here}/doc-lint.py" --json -- --dash-bad.md >/dev/null 2>&1
)
rc_dash=$?
[ "${rc_dash}" -eq 1 ] || bad "exit code contract: doc-lint should scan the relative path --dash-bad.md after -- normally, expected 1 got ${rc_dash}"
assert_rc 2 "doc-lint should report an unknown -- option as a usage error (rc=2)" python3 "${here}/doc-lint.py" --unknown-flag "${here}/tests/doc/control.md"
rm -rf "${tfence}"

if [ "${fail}" -eq 0 ]; then
  note "OK: the per-predicate differential of figure-lint / doc-lint and the five contract states all behave as expected"
fi
exit "${fail}"
