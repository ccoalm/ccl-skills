#!/usr/bin/env bash
# Regression test: extract the runnable snippets of references/public-data-acquisition.md **as they are** and run them.
#
# Why extract instead of rewriting them here: readers copy from that page. If the test ran an
# equivalent implementation of its own, the page could degrade and the test would stay green.
#
# No network: a local stub replaces curl, so this can run in CI.
set -uo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
DOC="$HERE/../references/public-data-acquisition.md"
[ -r "$DOC" ] || { echo "cannot find $DOC" >&2; exit 1; }

WORK=$(mktemp -d) || { echo "cannot create the test's temporary directory" >&2; exit 1; }
trap 'rm -rf -- "$WORK"' EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
pass=0; fail=0
ok()   { pass=$((pass+1)); printf '  ok   %s\n' "$1"; }
bad()  { fail=$((fail+1)); printf '  FAIL %s — %s\n' "$1" "${2:-}"; }
check(){ if [ "$2" = "$3" ]; then ok "$1"; else bad "$1" "expected $3, got $2"; fi; }

# ---- Block manifest: every runnable snippet must **explicitly** be marked executed or exempt ----
# Hard-coding sh[0]/py[0] would let a newly added runnable block go uncovered without notice.
# Blocks are recognized by content here. An unregistered block fails the check, so the author must
# either cover it or say why it cannot be executed.
EXPECTED_MANIFEST_IDS="fetch/accept,curl-size-log,curl-fail-log,cdx,catalog,paging,pdf-probe,pdf-render,alias-parse,col-attrib,ocr,tag-fallback"
cat > "$WORK/check-block-manifest.py" <<'PY'
import os,re,sys
doc,work=sys.argv[1],sys.argv[2]
expected_ids=[s for s in os.environ.get("EXPECTED_MANIFEST_IDS","").split(",") if s]
# utf-8-sig: a CommonMark renderer skips a leading BOM; keeping it would hide a fence on the first line.
t=open(doc,encoding='utf-8-sig').read()
# Restrict the format of the page instead of parsing CommonMark containers: a runnable block must be a
# root-level fence that starts in column 0. A fence-like line anywhere else (block quote, list,
# indentation, an opener nested inside a fence) or an unclosed fence fails the check. Every real fence
# has an opening line, which either enters the manifest or triggers a failure, so nothing is missed
# silently. The cost is that this page cannot nest or indent fences (it has none today).
blocks=[]
layout_errors=[]
_prefix=re.compile(r'^(?:[ \t]*(?:>|[-*+](?=[ \t]|$)|\d{1,9}[.)](?=[ \t]|$)))*[ \t]*')
_run=re.compile(r'(`{3,}|~{3,})(.*)$')
def _opener(s):
    m=_run.match(s)
    # The info string of a backtick fence cannot contain a backtick; that would be inline code (CommonMark §4.5).
    if m and not (m.group(1)[0]=='`' and '`' in m.group(2)):
        return m
    return None
def _fence_like(s):
    return _opener(s[_prefix.match(s).end():]) is not None
_open=None
# Split on LF only. open() has already turned CR/CRLF into LF, while str.splitlines() also breaks at
# U+2028 and similar characters. CommonMark does not treat those as line endings, so the scanner and the
# renderer would disagree about where lines end.
for _no,_ln in enumerate(t.split('\n'),1):
    if _open is not None:
        _ch,_n,_lang,_buf,_start=_open
        if re.fullmatch(' {0,3}'+re.escape(_ch)+'{'+str(_n)+',}[ \\t]*',_ln):
            blocks.append((_lang,''.join(_buf))); _open=None
        elif _fence_like(_ln):
            layout_errors.append(f"line {_no} (fence opened at line {_start}, this line is inside it): {_ln[:70]}")
        else:
            _buf.append(_ln+'\n')
        continue
    _m=_opener(_ln)
    if _m:
        _open=(_m.group(1)[0],len(_m.group(1)),_m.group(2).strip(),[],_no)
    elif _fence_like(_ln):
        layout_errors.append(f"line {_no}: {_ln[:70]}")
if _open is not None:
    layout_errors.append(f"the fence opened at line {_open[4]} is not closed")
if layout_errors:
    print("invalid page format: a runnable block must be a root-level fence in column 0, not indented, nested, or inside a block quote or list:")
    for e in layout_errors: print(f"   {e}")
    sys.exit(1)

# Each entry: (id, predicate, handling). exec = this test really runs it; exempt = says why it does not.
MANIFEST=[
 ("fetch/accept",  lambda l,b: l=='bash'   and 'fetch()' in b,                 "exec"),
 ("curl-size-log", lambda l,b: l=='' and 'Exceeded the maximum allowed file size' in b, "exempt: recorded command output, not a runnable snippet"),
 ("curl-fail-log", lambda l,b: l=='' and '<endpoint returning 504 at the time>' in b, "exempt: recorded command output, not a runnable snippet"),
 ("cdx",           lambda l,b: l=='bash'   and 'cdx/search/cdx' in b,          "exempt: needs a real web archive (network integration)"),
 ("catalog",       lambda l,b: l=='bash'   and 'api/catalog/v1' in b and 'while' not in b, "exempt: needs a real catalog interface (network integration)"),
 ("paging",        lambda l,b: l=='bash'   and 'OFF=' in b and 'while' in b,   "exec"),
 ("pdf-probe",     lambda l,b: l=='bash'   and 'pdftotext' in b,               "exempt: needs poppler, which the machine may not have"),
 ("pdf-render",    lambda l,b: l=='bash'   and 'pdftoppm' in b,                "exempt: needs poppler, which the machine may not have"),
 ("alias-parse",   lambda l,b: l=='python' and 'ALIAS' in b,                   "exec"),
 ("col-attrib",    lambda l,b: l=='python' and 'totA' in b,                    "exempt: a three-line illustration of an identity, without control flow"),
 ("ocr",           lambda l,b: l=='swift' and 'VNRecognizeTextRequest' in b,    "exempt: needs macOS Vision + swiftc; tested by hand"),
 ("tag-fallback",  lambda l,b: l=='javascript' and 'concept(t)' in b,           "exempt: needs a real structured interface"),
]
manifest_ids=[name for name,_,_ in MANIFEST]
if not expected_ids or manifest_ids != expected_ids:
    print(f"the MANIFEST ids are missing or differ from the independent baseline: {manifest_ids} != {expected_ids}"); sys.exit(1)
unmatched=[]
for lang,body in blocks:
    if not any(pred(lang,body) for _,pred,_ in MANIFEST):
        unmatched.append((lang,body.strip().split('\n')[0][:70]))
if unmatched:
    print("unregistered runnable block (cover it, or give the reason for the exemption in MANIFEST):")
    for lang,head in unmatched: print(f"   [{lang}] {head}")
    sys.exit(1)
# Every registered block, exempt ones included, must match exactly one code block of the page. This catches
# a block and its entry deleted together, and one entry that matches several blocks.
claimed={}
for name,pred,how in MANIFEST:
    hit_idxs=[idx for idx,(l,b) in enumerate(blocks) if pred(l,b)]
    if len(hit_idxs)!=1:
        print(f"block {name} matched {len(hit_idxs)} time(s); update its predicate"); sys.exit(1)
    b_idx=hit_idxs[0]
    if b_idx in claimed:
        print(f"block #{b_idx} is claimed by both {claimed[b_idx]} and {name}"); sys.exit(1)
    claimed[b_idx]=name
    if how!="exec": continue
    ext="py" if name=="alias-parse" else "sh"
    open(f"{work}/{name.replace('/','_')}.{ext}","w").write(blocks[b_idx][1])
if len(claimed)!=len(blocks):
    print(f"block counts differ: claimed={len(claimed)} blocks={len(blocks)}"); sys.exit(1)
print(f"block manifest: {len(blocks)} blocks, {sum(1 for _,_,h in MANIFEST if h=='exec')} kinds executed, the rest registered as exempt")
PY
EXPECTED_MANIFEST_IDS="$EXPECTED_MANIFEST_IDS" python3 "$WORK/check-block-manifest.py" "$DOC" "$WORK"
[ $? -eq 0 ] || { echo "block manifest check failed" >&2; exit 1; }
mkdir -p "$WORK/negative-extract"
cp "$DOC" "$WORK/unregistered-block.md"
cat >> "$WORK/unregistered-block.md" <<'BAD'

~~~bash
echo "unregistered tilde block"
~~~
BAD
unreg_out=$(EXPECTED_MANIFEST_IDS="$EXPECTED_MANIFEST_IDS" python3 "$WORK/check-block-manifest.py" "$WORK/unregistered-block.md" "$WORK/negative-extract" 2>&1)
unreg_rc=$?
if [ "$unreg_rc" -eq 1 ] && grep -qF "unregistered runnable block" <<<"$unreg_out"; then
  ok "the manifest reports an unregistered code block"
else
  bad "the manifest reports an unregistered code block" "rc=$unreg_rc out=$unreg_out"
fi
cp "$DOC" "$WORK/unknown-fence.md"
cat >> "$WORK/unknown-fence.md" <<'BAD'

```sh
echo "root unknown language tag"
```
BAD
unk_out=$(EXPECTED_MANIFEST_IDS="$EXPECTED_MANIFEST_IDS" python3 "$WORK/check-block-manifest.py" "$WORK/unknown-fence.md" "$WORK/negative-extract" 2>&1)
unk_rc=$?
if [ "$unk_rc" -eq 1 ] && grep -qF '[sh] echo "root unknown language tag"' <<<"$unk_out"; then
  ok "the manifest reports an unknown fence tag"
else
  bad "the manifest reports an unknown fence tag" "rc=$unk_rc out=$unk_out"
fi
# Negative cases for the restricted format: a fence-like line that is not at the root, is nested or is
# unclosed must fail with the format diagnostic and name the line. It is rejected whether or not
# CommonMark would really treat it as a fence (indented code, a line after an HTML comment and so on).
layout_case(){ # $1=fixture name $2=assertion name $3=text the diagnostic must contain; the appended body comes from stdin
  cp "$DOC" "$WORK/$1.md"; cat >> "$WORK/$1.md"
  local out rc
  out=$(EXPECTED_MANIFEST_IDS="$EXPECTED_MANIFEST_IDS" python3 "$WORK/check-block-manifest.py" "$WORK/$1.md" "$WORK/negative-extract" 2>&1); rc=$?
  if [ "$rc" -eq 1 ] && grep -qF "invalid page format" <<<"$out" && grep -qF -- "$3" <<<"$out"; then
    ok "$2"
  else
    bad "$2" "rc=$rc out=$out"
  fi
}
layout_case indented-fence "the manifest rejects a fence indented by 1-3 spaces" ':   ```sh' <<'BAD'

  ```sh
  echo "indented unknown language tag"
  ```
BAD
layout_case quoted-fence "the manifest rejects a fence in a block quote" ': > ```bash' <<'BAD'

> ```bash
> echo "unregistered quoted fence"
> ```
BAD
layout_case list-marker-fence "the manifest rejects a fence on a list marker line" ': - ```bash' <<'BAD'

- ```bash
  echo "unregistered marker-line fence"
  ```
BAD
layout_case ordered-marker-fence "the manifest rejects a fence on an ordered list marker line" ': 100. ```bash' <<'BAD'

100. ```bash
     echo "unregistered ordered-marker-line fence"
     ```
BAD
layout_case list-continuation-fence "the manifest rejects a fence on an ordered list continuation line" ':      ```bash' <<'BAD'

100. Instructions

     ```bash
     echo "unregistered ordered-list continuation fence"
     ```
BAD
layout_case list-dedent-fence "the manifest rejects a list fence closed only by a dedent" ':      ```bash' <<'BAD'

100. Instructions

     ```bash
     echo "unclosed continuation fence closed by dedent"
Outside paragraph closes the list-nested fence.
BAD
layout_case root-indented-fence "the manifest rejects a fence-like line indented by 4 spaces at the root" ':     ```bash' <<'BAD'

    ```bash
    echo "4-space root indented fence lookalike"
    ```
BAD
layout_case html-comment-list-fence "the manifest rejects a list continuation fence after an HTML comment" ':      ```bash' <<'BAD'

<!-- note -->
100. Instructions

     ```bash
     echo "fence after html comment"
     ```
BAD
# Feed the input by process substitution, not a pipe: a pipe would run layout_case in a subshell and lose the ok/bad counts.
layout_case tab-heading-fence "the manifest rejects an indented fence after a tab-indented heading lookalike" ':      ```bash' \
  < <(printf '\nOrdinary text\n\t# heading-like text\n100.\n\n     ```bash\n     echo "tab heading near miss"\n     ```\n')
# U+2028 is not a CommonMark line ending: the whole line is a paragraph, the ``` below it is the real opener,
# and the ```bash inside must be reported as nested.
layout_case u2028-line-separator "the manifest does not break lines at U+2028" 'this line is inside it): ```bash' \
  < <(printf '\nOrdinary prose\342\200\250```bash\necho phantom\n```\n```bash\necho "real fence after u2028 phantom"\n```\n')
# A renderer treats a fence right after a leading BOM as a real opener that swallows everything to EOF, so it
# must be an error. The fixture is self-contained and does not depend on a longer ~ closing line in the real page.
printf '\357\273\277~~~bash\necho "bom unclosed fence"\n' > "$WORK/bom-fence.md"
bom_out=$(EXPECTED_MANIFEST_IDS="$EXPECTED_MANIFEST_IDS" python3 "$WORK/check-block-manifest.py" "$WORK/bom-fence.md" "$WORK/negative-extract" 2>&1)
bom_rc=$?
if [ "$bom_rc" -eq 1 ] && grep -qF "invalid page format" <<<"$bom_out" && grep -qF "the fence opened at line 1 is not closed" <<<"$bom_out"; then
  ok "the manifest recognizes a first-line fence after a BOM"
else
  bad "the manifest recognizes a first-line fence after a BOM" "rc=$bom_rc out=$bom_out"
fi
# A closed but unregistered first-line fence after a BOM must fail as an unregistered block.
{ printf '\357\273\277~~~bash\necho "bom closed unregistered fence"\n~~~\n'; cat "$DOC"; } > "$WORK/bom-closed-fence.md"
bomc_out=$(EXPECTED_MANIFEST_IDS="$EXPECTED_MANIFEST_IDS" python3 "$WORK/check-block-manifest.py" "$WORK/bom-closed-fence.md" "$WORK/negative-extract" 2>&1)
bomc_rc=$?
if [ "$bomc_rc" -eq 1 ] && grep -qF '[bash] echo "bom closed unregistered fence"' <<<"$bomc_out"; then
  ok "the manifest reports a closed, unregistered fence after a BOM"
else
  bad "the manifest reports a closed, unregistered fence after a BOM" "rc=$bomc_rc out=$bomc_out"
fi
layout_case comment-swallow-fence "the manifest rejects a nested opener inside a root-level fence" 'this line is inside it): ```bash' <<'BAD'

<!--
```
-->
```bash
echo "fence hidden behind a comment-swallowed phantom block"
```
BAD
layout_case tilde-in-backtick-fence "the manifest rejects a tilde fence inside a backtick fence" 'this line is inside it): ~~~' <<'BAD'

```bash
~~~
echo "nested tilde fence"
~~~
```
BAD
layout_case unclosed-root-fence "the manifest rejects an unclosed root-level fence" 'is not closed' <<'BAD'

```bash
echo "unclosed root fence reaches EOF"
BAD
cp "$DOC" "$WORK/inline-span-control.md"
cat >> "$WORK/inline-span-control.md" <<'GOOD'

```inline``` at line start is a code span, not a fence.
- ```list item``` inline span stays prose.
> ```quoted``` inline span stays prose.
GOOD
mkdir -p "$WORK/inline-extract"
is_out=$(EXPECTED_MANIFEST_IDS="$EXPECTED_MANIFEST_IDS" python3 "$WORK/check-block-manifest.py" "$WORK/inline-span-control.md" "$WORK/inline-extract" 2>&1)
is_rc=$?
if [ "$is_rc" -eq 0 ] && grep -qF "block manifest: 12 blocks" <<<"$is_out"; then
  ok "the manifest does not take inline code at the start of a line for a fence"
else
  bad "the manifest does not take inline code at the start of a line for a fence" "rc=$is_rc out=$is_out"
fi
empty_inv_out=$(EXPECTED_MANIFEST_IDS="" python3 "$WORK/check-block-manifest.py" "$DOC" "$WORK/negative-extract" 2>&1)
empty_inv_rc=$?
if [ "$empty_inv_rc" -eq 1 ] && grep -qF "the MANIFEST ids are missing or differ from the independent baseline" <<<"$empty_inv_out"; then
  ok "the manifest fails when the independent baseline is missing"
else
  bad "the manifest fails when the independent baseline is missing" "rc=$empty_inv_rc out=$empty_inv_out"
fi
python3 - "$DOC" "$WORK/missing-exempt.md" <<'PY'
import re, sys
src, dst = sys.argv[1], sys.argv[2]
text = open(src, encoding="utf-8").read()
stripped, n = re.subn(r'^```python\n[^\n]*totA.*?^```[ \t]*\n', '', text, count=1, flags=re.S | re.M)
assert n == 1, f"expected 1 totA block, got {n}"
open(dst, "w", encoding="utf-8").write(stripped)
PY
mkdir -p "$WORK/positive-extract"
if EXPECTED_MANIFEST_IDS="$EXPECTED_MANIFEST_IDS" python3 "$WORK/check-block-manifest.py" "$DOC" "$WORK/positive-extract" >/dev/null 2>&1; then
  ok "positive control: the manifest passes on the real page"
else
  bad "positive control: the manifest passes on the real page" "the positive control failed"
fi
miss_out=$(EXPECTED_MANIFEST_IDS="$EXPECTED_MANIFEST_IDS" python3 "$WORK/check-block-manifest.py" "$WORK/missing-exempt.md" "$WORK/negative-extract" 2>&1)
miss_rc=$?
if [ "$miss_rc" -eq 1 ] && grep -qF "block col-attrib matched 0 time(s)" <<<"$miss_out"; then
  ok "the manifest reports a missing registered exempt block"
else
  bad "the manifest reports a missing registered exempt block" "rc=$miss_rc out=$miss_out"
fi
python3 - "$DOC" "$WORK/check-block-manifest.py" "$WORK/codeleted-doc.md" "$WORK/codeleted-checker.py" <<'PY'
import re, sys
doc_src, chk_src, doc_dst, chk_dst = sys.argv[1:5]
doc_text = open(doc_src, encoding="utf-8").read()
n1 = 0
def _drop_pdf_probe(m):
    global n1
    if m.group(1).strip() == "bash" and "pdftotext" in m.group(2):
        n1 += 1
        return ""
    return m.group(0)
stripped_doc = re.sub(r'^```([^\n]*)\n(.*?)^```[ \t]*\n', _drop_pdf_probe, doc_text, flags=re.S | re.M)
assert n1 == 1, f"expected 1 pdf-probe block, got {n1}"
open(doc_dst, "w", encoding="utf-8").write(stripped_doc)
chk_text = open(chk_src, encoding="utf-8").read()
stripped_chk, n2 = re.subn(r'^\s*\("pdf-probe",.*?\),\n', '', chk_text, count=1, flags=re.M)
assert n2 == 1, f"expected 1 pdf-probe manifest row, got {n2}"
open(chk_dst, "w", encoding="utf-8").write(stripped_chk)
PY
codel_out=$(EXPECTED_MANIFEST_IDS="$EXPECTED_MANIFEST_IDS" python3 "$WORK/codeleted-checker.py" "$WORK/codeleted-doc.md" "$WORK/negative-extract" 2>&1)
codel_rc=$?
if [ "$codel_rc" -eq 1 ] && grep -qF "the MANIFEST ids are missing or differ from the independent baseline" <<<"$codel_out"; then
  ok "the manifest reports a code block deleted together with its entry"
else
  bad "the manifest reports a code block deleted together with its entry" "rc=$codel_rc out=$codel_out"
fi
cp "$WORK/fetch_accept.sh" "$WORK/fetch.sh" 2>/dev/null || { echo "could not extract the fetch block" >&2; exit 1; }
cp "$WORK/alias-parse.py" "$WORK/parse.py" 2>/dev/null || { echo "could not extract the ALIAS block" >&2; exit 1; }
cp "$WORK/paging.sh" "$WORK/page.sh" 2>/dev/null || { echo "could not extract the paging block" >&2; exit 1; }

echo "== syntax =="
if bash -n "$WORK/fetch.sh"; then ok "bash -n"; else bad "bash -n"; fi

# Full-width punctuation right after a variable name is read by the shell as part of the name (an unbound
# variable under set -u). This happens almost only in the messages of error branches, which testing by hand
# rarely reaches, so scan the whole page statically.
cat > "$WORK/check-fullwidth-var.py" <<'PY'
import re,sys
t=open(sys.argv[1],encoding='utf-8').read()
hits=[]
for blk in re.findall(r'```bash\n(.*?)```',t,re.S):
    for line in blk.split('\n'):
        # Bash's ${v#prefix} contains a #, so splitting at '#' would drop a real problem later on the same
        # line. Skip only whole-line comments; for an inline false positive, require an explicit ${var}.
        if line.lstrip().startswith('#'):
            continue
        if re.search(r'\$[A-Za-z_][A-Za-z0-9_]*(?![A-Za-z0-9_])[^\x00-\x7f]',line):
            hits.append(f"bash: {line.strip()}")
for h in hits: print("   "+h)
sys.exit(1 if hits else 0)
PY
if python3 "$WORK/check-fullwidth-var.py" "$DOC"
then ok "no \$var in the code blocks is followed directly by full-width punctuation"; else bad "a \$var in the code blocks is followed directly by full-width punctuation (write \${var})"; fi
cat > "$WORK/fullwidth-var-bad.md" <<'BAD'
```bash
echo "${name#prefix}" "$mime，"
```
BAD
if python3 "$WORK/check-fullwidth-var.py" "$WORK/fullwidth-var-bad.md" >/dev/null 2>&1; then
  bad "the full-width punctuation checker reports bad input" "bad input was let through"
else
  ok "the full-width punctuation checker reports bad input"
fi

# ---- curl stub: the URL decides the behavior; no network access ----
mkdir -p "$WORK/bin"
cat > "$WORK/bin/curl" <<'STUB'
#!/usr/bin/env bash
# Implements only what the tests need: --version, -o <file>, and a keyword in the URL that decides the output
if [ "${1:-}" = "--version" ]; then
  echo "curl ${CURL_STUB_VERSION:-8.7.1} (test-stub)"
  exit 0
fi
out=""; url=""; max_bytes=""
while [ $# -gt 0 ]; do
  case "$1" in
    -o) out=$2; shift 2 ;;
    --max-filesize) max_bytes=$2; shift 2 ;;
    http*|https*) url=$1; shift ;;
    *) shift ;;
  esac
done
[ -z "${CURL_ARGS_LOG:-}" ] || printf '%s\n' "$max_bytes" > "$CURL_ARGS_LOG"
case "$url" in
  *slowA*|*slowB*)
    if [ -n "${CURL_BARRIER_DIR:-}" ]; then
      : > "$CURL_BARRIER_DIR/ready.$$"
      tries=0
      while [ "$(find "$CURL_BARRIER_DIR" -name 'ready.*' -type f | wc -l | tr -d ' ')" -lt 2 ]; do
        tries=$((tries+1))
        [ "$tries" -lt 1000 ] || exit 70
        sleep 0.01
      done
    fi
    ;;
esac
case "$url" in
  *fail500*)  echo 'curl: (22) HTTP response code said error' >&2; exit 22 ;;
  *html*)     printf '<html><body>blocked</body></html>' > "$out" ;;
  *empty*)    : > "$out" ;;
  *oversize*) printf '%s\n' '[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]' > "$out" ;;
  *slowA*)    sleep 1; printf '{"who":"A"}' > "$out" ;;
  *slowB*)    sleep 1; printf '{"who":"B"}' > "$out" ;;
  *mkdirduring*) [ -z "${CURL_MKDIR_TARGET:-}" ] || mkdir -p "$CURL_MKDIR_TARGET"; printf '{"ok":true}' > "$out" ;;
  *)          printf '{"ok":true}' > "$out" ;;
esac
exit 0
STUB
chmod +x "$WORK/bin/curl"

run_fetch() {  # source the snippet from the page under a controlled PATH and call fetch
  local log=${FETCH_LOG:-/dev/null}
  ( export PATH="$WORK/bin:$PATH" UA="regression-test test@example.invalid"
    [ -z "${CURL_BARRIER_DIR:-}" ] || export CURL_BARRIER_DIR
    cd "$WORK/run" || exit 9
    # shellcheck disable=SC1090
    . "$WORK/fetch.sh"
    OUT=$PWD; export OUT
    fetch "$@"
  ) >"$log" 2>&1
  rc=$?
  echo "$rc"
}

echo "== fetch behavior =="
rm -rf "$WORK/run"; mkdir -p "$WORK/run"
check "a normal download returns 0" "$(run_fetch "$WORK/run/a.json" 'https://x/data')"     0
check "an existing file is SKIPped and returns 0" "$(run_fetch "$WORK/run/a.json" 'https://x/data')"     0
check "a curl failure returns 1" "$(FETCH_LOG="$WORK/curl-fail.log" run_fetch "$WORK/run/b.json" 'https://x/fail500')" 1
check "the curl failure reason matches" "$(grep -Fq 'curl: (22)' "$WORK/curl-fail.log" && echo matched || echo missing)" matched
check "a curl failure leaves no output file" "$([ -e "$WORK/run/b.json" ] && echo present || echo absent)" absent
check "curl < 8.4.0 is refused" "$(FETCH_LOG="$WORK/oldcurl.log" CURL_STUB_VERSION=8.3.0 run_fetch "$WORK/run/oldcurl.json" 'https://x/data')" 1
check "the old curl failure reason matches" "$(grep -Fq '< 8.4.0' "$WORK/oldcurl.log" && echo matched || echo missing)" matched
check "an old curl leaves no output file" "$([ -e "$WORK/run/oldcurl.json" ] && echo present || echo absent)" absent
check "a wrong type returns 1" "$(FETCH_LOG="$WORK/type.log" run_fetch "$WORK/run/c.json" 'https://x/html')" 1
check "the wrong type reason matches" "$(grep -Fq 'wrong type' "$WORK/type.log" && echo matched || echo missing)" matched
check "a wrong type leaves no output file" "$([ -e "$WORK/run/c.json" ] && echo present || echo absent)" absent
check "an empty response returns 1" "$(FETCH_LOG="$WORK/empty.log" run_fetch "$WORK/run/d.json" 'https://x/empty')" 1
check "the empty response reason matches" "$(grep -Fq 'empty response' "$WORK/empty.log" && echo matched || echo missing)" matched
mkdir -p "$WORK/run/adir" && : > "$WORK/run/adir/keep"
check "a directory as target returns 2" "$(run_fetch "$WORK/run/adir" 'https://x/data')"       2
check "the directory content is untouched" "$([ -e "$WORK/run/adir/keep" ] && echo kept || echo GONE)" kept
printf '{"external":true}' > "$WORK/ext-target.json"
ln -s "$WORK/ext-target.json" "$WORK/run/live-link.json"
check "a live symlink as target returns 2" "$(FETCH_LOG="$WORK/live-link.log" run_fetch "$WORK/run/live-link.json" 'https://x/data')" 2
check "the target of the live symlink is untouched" "$(cat "$WORK/ext-target.json")" '{"external":true}'
ln -s "$WORK/no-such-target.json" "$WORK/run/dangling-link.json"
check "a dangling symlink as target returns 2" "$(FETCH_LOG="$WORK/dangling-link.log" run_fetch "$WORK/run/dangling-link.json" 'https://x/data')" 2
check "the dangling symlink did not create its target" "$([ -e "$WORK/no-such-target.json" ] && echo created || echo absent)" absent
mkdir -p "$WORK/ext-parent-dir"
printf '{"cached_outside":true}\n' > "$WORK/ext-parent-dir/cached.json"
ln -s "$WORK/ext-parent-dir" "$WORK/run/parent-link"
check "a symlinked parent directory (existing file) returns 2" "$(FETCH_LOG="$WORK/parent-link-cached.log" run_fetch "$WORK/run/parent-link/cached.json" 'https://x/data')" 2
check "a symlinked parent directory (new file) returns 2" "$(FETCH_LOG="$WORK/parent-link-new.log" run_fetch "$WORK/run/parent-link/new.json" 'https://x/data')" 2
check "a symlinked parent directory wrote nothing outside" "$([ -e "$WORK/ext-parent-dir/new.json" ] && echo created || echo untouched)" untouched
mkdir -p "$WORK/run/a" "$WORK/run/real_sub/sub"
ln -s "$WORK/run/real_sub" "$WORK/run/a/in_link"
check "a deep directory symlink inside OUT returns 2" "$(FETCH_LOG="$WORK/in-link.log" run_fetch "$WORK/run/a/in_link/sub/f.json" 'https://x/data')" 2
check "a deep directory symlink inside OUT wrote no file" "$([ -e "$WORK/run/real_sub/sub/f.json" ] && echo created || echo untouched)" untouched
mkdir -p "$WORK/ext-outer/nested"
ln -s "$WORK/ext-outer/nested" "$WORK/run/deep-link"
check "link/.. across a symlink returns 2" "$(FETCH_LOG="$WORK/link-dotdot.log" run_fetch "$WORK/run/deep-link/../escape.json" 'https://x/data')" 2
check "link/.. wrote nothing to the outside parent" "$([ -e "$WORK/ext-outer/escape.json" ] && echo created || echo untouched)" untouched
nl_sib="$WORK/run"$'\n'
mkdir -p "$nl_sib"
check "a target path with a newline returns 2" "$(FETCH_LOG="$WORK/nl-path.log" run_fetch "$nl_sib/evil.json" 'https://x/data')" 2
check "nothing was written to the sibling directory with a newline" "$([ -e "$nl_sib/evil.json" ] && echo created || echo untouched)" untouched
check "a path outside OUT returns 2" "$(FETCH_LOG="$WORK/outside-out.log" run_fetch "$WORK/outside.json" 'https://x/data')" 2
check "nothing was written to a path outside OUT" "$([ -e "$WORK/outside.json" ] && echo created || echo absent)" absent
mkdir -p "$WORK/cdpath-decoy/data/sub" "$WORK/cdpath-work/data/sub"
rc_cdpath=$( export PATH="$WORK/bin:$PATH" UA="t t@example.invalid" CDPATH="$WORK/cdpath-decoy"
             cd "$WORK/cdpath-work" || exit 9
             # shellcheck disable=SC1090
             . "$WORK/fetch.sh" >/dev/null 2>&1
             OUT=data; export OUT
             fetch "data/sub/bare.json" 'https://x/data' >/dev/null 2>&1 || exit 81
             OUT=./data; export OUT
             fetch "data/sub/rel.json" 'https://x/data' >/dev/null 2>&1 &&
             fetch "./data/sub/rel2.json" 'https://x/data' >/dev/null 2>&1
             echo $? )
check "OUT=data and OUT=./data both return 0 with CDPATH set" "$rc_cdpath" 0
check "bare.json is written in the working directory with CDPATH set" "$([ -f "$WORK/cdpath-work/data/sub/bare.json" ] && echo present || echo missing)" present
check "the CDPATH decoy directory was not written to" "$([ -e "$WORK/cdpath-decoy/data/sub/bare.json" ] || [ -e "$WORK/cdpath-decoy/data/sub/rel.json" ] && echo leaked || echo clean)" clean
rc_unset=$( set -u
            export PATH="$WORK/bin:$PATH" UA="t t@example.invalid"
            cd "$WORK/cdpath-work/data" || exit 9
            # shellcheck disable=SC1090
            . "$WORK/fetch.sh" >/dev/null 2>&1
            unset OUT
            fetch "unset-ok.json" 'https://x/data' >/dev/null 2>&1 || exit 91
            fetch "$WORK/outside-unset.json" 'https://x/data' >/dev/null 2>&1 && exit 92
            OUT="" fetch "$WORK/outside-empty.json" 'https://x/data' >/dev/null 2>&1 && exit 93
            echo 0 )
check "under set -u, an unset or empty OUT means the current directory and outside paths are refused" "$rc_unset" 0
REAL_PY_BIN=$(command -v python3)
REAL_LN_BIN=$(command -v ln)
mkdir -p "$WORK/race-bin"
cat > "$WORK/race-bin/python3" <<'SHIM'
#!/usr/bin/env bash
if [ -n "${RACE_TARGET:-}" ] && [ "${1:-}" = "-c" ] && [ "${4:-}" = "$RACE_TARGET" ]; then
  if [ "${RACE_KIND:-}" = "dir" ]; then
    mkdir -p -- "$RACE_TARGET" && : > "$RACE_MARKER"
  elif [ "${RACE_KIND:-}" = "dirlink" ]; then
    "$REAL_LN_BIN" -s -- "$RACE_LINK_DST" "$RACE_TARGET" && : > "$RACE_MARKER"
  fi
fi
exec "$REAL_PY_BIN" "$@"
SHIM
cat > "$WORK/race-bin/ln" <<'SHIM'
#!/usr/bin/env bash
last_arg=""
for arg in "$@"; do last_arg=$arg; done
if [ -n "${RACE_TARGET:-}" ] && [ "$last_arg" = "$RACE_TARGET" ]; then
  if [ "${RACE_KIND:-}" = "dir" ]; then
    mkdir -p -- "$RACE_TARGET" && : > "$RACE_MARKER"
  elif [ "${RACE_KIND:-}" = "dirlink" ]; then
    "$REAL_LN_BIN" -s -- "$RACE_LINK_DST" "$RACE_TARGET" && : > "$RACE_MARKER"
  fi
fi
exec "$REAL_LN_BIN" "$@"
SHIM
chmod +x "$WORK/race-bin/python3" "$WORK/race-bin/ln"
rc_dirrace=$( export PATH="$WORK/race-bin:$WORK/bin:$PATH" UA="t t@example.invalid"
              export REAL_PY_BIN REAL_LN_BIN RACE_KIND="dir" RACE_TARGET="$WORK/run/became-dir" RACE_MARKER="$WORK/race-dir.injected"
              cd "$WORK/run" || exit 9
              # shellcheck disable=SC1090
              . "$WORK/fetch.sh" >/dev/null 2>&1
              OUT=$PWD; export OUT
              fetch "$WORK/run/became-dir" 'https://x/data' >/dev/null 2>&1
              rc=$?
              printf '%s:%s\n' "$rc" "$FETCHED" )
check "the directory race at the publishing step was injected" "$([ -e "$WORK/race-dir.injected" ] && echo injected || echo missed)" injected
check "a target that becomes a directory at the link step returns 2 with FETCHED=0" "$rc_dirrace" "2:0"
check "no .part was linked into the directory created at the link step" "$(find "$WORK/run/became-dir" -mindepth 1 | wc -l | tr -d ' ')" 0
mkdir -p "$WORK/ext-linkdir"
rc_dirlink=$( export PATH="$WORK/race-bin:$WORK/bin:$PATH" UA="t t@example.invalid"
              export REAL_PY_BIN REAL_LN_BIN RACE_KIND="dirlink" RACE_TARGET="$WORK/run/became-dirlink" RACE_LINK_DST="$WORK/ext-linkdir" RACE_MARKER="$WORK/race-link.injected"
              cd "$WORK/run" || exit 9
              # shellcheck disable=SC1090
              . "$WORK/fetch.sh" >/dev/null 2>&1
              OUT=$PWD; export OUT
              fetch "$WORK/run/became-dirlink" 'https://x/data' >/dev/null 2>&1
              rc=$?
              printf '%s:%s\n' "$rc" "$FETCHED" )
check "the directory symlink race at the publishing step was injected" "$([ -e "$WORK/race-link.injected" ] && echo injected || echo missed)" injected
check "a target that becomes a directory symlink at the link step returns 2 with FETCHED=0" "$rc_dirlink" "2:0"
check "no .part was linked into the target of the directory symlink" "$(find "$WORK/ext-linkdir" -mindepth 1 | wc -l | tr -d ' ')" 0
check "no .part is left behind" "$(find "$WORK/run" "$WORK/ext-parent-dir" -name '*.part.*' | wc -l | tr -d ' ')" 0

run_fetch_smallcap() {  # set MAX_BYTES very low to trigger the size limit branch
  local log=${FETCH_LOG:-/dev/null}
  ( export PATH="$WORK/bin:$PATH" UA="regression-test test@example.invalid"
    [ -z "${CURL_ARGS_LOG:-}" ] || export CURL_ARGS_LOG
    cd "$WORK/run" || exit 9
    # shellcheck disable=SC1090
    . "$WORK/fetch.sh" >/dev/null 2>&1
    # accept() from the page reads MAX_BYTES; shellcheck cannot see the use across source
    # shellcheck disable=SC2034
    MAX_BYTES=${MAXOVERRIDE:-32}; OUT=$PWD; export OUT
    fetch "$@"
  ) >"$log" 2>&1
  rc=$?
  echo "$rc"
}

echo "== an existing file must pass acceptance too; SKIP must not bypass it =="
rm -rf "$WORK/run"; mkdir -p "$WORK/run"
printf '<html>non-empty junk left by an earlier run or another tool</html>' > "$WORK/run/stale.json"
check "leftover HTML is refused (1)" "$(run_fetch "$WORK/run/stale.json" 'https://x/data')" 1
printf '{"ok":true}' > "$WORK/run/good.json"
check "leftover valid JSON is SKIPped (0)" "$(run_fetch "$WORK/run/good.json" 'https://x/data')" 0
# An existing file never went through curl --max-filesize, so accept must check the size itself
python3 -c "open('$WORK/run/huge.json','w').write('['+'0,'*60+'0]')"
check "an oversized leftover file is refused (1)" "$(FETCH_LOG="$WORK/stale-size.log" MAXOVERRIDE=32 run_fetch_smallcap "$WORK/run/huge.json" 'https://x/data')" 1
check "the oversized leftover reason matches" "$(grep -Fq 'over the size limit' "$WORK/stale-size.log" && echo matched || echo missing)" matched
check "an oversized new download is refused (1)" "$(FETCH_LOG="$WORK/new-size.log" MAXOVERRIDE=32 run_fetch_smallcap "$WORK/run/oversize.json" 'https://x/oversize')" 1
check "the oversized new download reason matches" "$(grep -Fq 'over the size limit' "$WORK/new-size.log" && echo matched || echo missing)" matched
check "a download within a small limit returns 0" "$(CURL_ARGS_LOG="$WORK/max-bytes.log" MAXOVERRIDE=32 run_fetch_smallcap "$WORK/run/capped.json" 'https://x/data')" 0
check "curl and accept use the same limit" "$(cat "$WORK/max-bytes.log")" 32

cat > "$WORK/bin/ln" <<'S'
#!/usr/bin/env bash
exit 1
S
chmod +x "$WORK/bin/ln"
check "without hard link support it fails before the download" "$(FETCH_LOG="$WORK/no-hardlink.log" run_fetch "$WORK/run/no-hardlink.json" 'https://x/data')" 1
check "the hard-link probe failure reason matches" "$(grep -Fq 'the output directory does not support hard links' "$WORK/no-hardlink.log" && echo matched || echo missing)" matched
rm -f "$WORK/bin/ln"

echo "== accept must fail closed when an external command fails =="
rm -rf "$WORK/run"; mkdir -p "$WORK/run" "$WORK/nofile"
cat > "$WORK/nofile/file" <<'S'
#!/usr/bin/env bash
exit 127          # pose as a `file` that is unavailable or fails
S
chmod +x "$WORK/nofile/file"; cp "$WORK/bin/curl" "$WORK/nofile/curl"
rc=$( export PATH="$WORK/nofile:/usr/bin:/bin" UA="t t@example.invalid"
      cd "$WORK/run" || exit 9; . "$WORK/fetch.sh" >/dev/null 2>&1; OUT=$PWD; export OUT
      fetch "$WORK/run/e.json" 'https://x/data' >/dev/null 2>&1; echo $? )
check "a failing file returns non-zero" "$([ "$rc" != 0 ] && echo nonzero || echo zero)" nonzero
check "a failing file publishes nothing" "$([ -e "$WORK/run/e.json" ] && echo present || echo absent)" absent

echo "== concurrent writes to one target with different content must not overwrite silently =="
rm -rf "$WORK/run" "$WORK/barrier"; mkdir -p "$WORK/run" "$WORK/barrier"
( CURL_BARRIER_DIR="$WORK/barrier" run_fetch "$WORK/run/race.json" 'https://x/slowA' > "$WORK/rcA" ) &
( CURL_BARRIER_DIR="$WORK/barrier" run_fetch "$WORK/run/race.json" 'https://x/slowB' > "$WORK/rcB" ) &
wait
rcA=$(cat "$WORK/rcA"); rcB=$(cat "$WORK/rcB")
winners=0; [ "$rcA" = 0 ] && winners=$((winners+1)); [ "$rcB" = 0 ] && winners=$((winners+1))
check "exactly one call publishes" "$winners" 1
losers=0; for r in "$rcA" "$rcB"; do [ "$r" = 3 ] && losers=$((losers+1)); done
check "the other reports a concurrent conflict (3)" "$losers" 1
check "the output is the complete content of one side" "$(python3 -c "
import json,sys
d=json.load(open('$WORK/run/race.json'))
print('single' if d.get('who') in ('A','B') and len(d)==1 else 'MIXED')" 2>/dev/null || echo BROKEN)" single
check "no .part is left after the concurrent run" "$(find "$WORK/run" -name '*.part.*' | wc -l | tr -d ' ')" 0

echo "== paging loop: a parse failure must end with non-zero, never spin =="
# In the paging block, when N=$(...) fails OFF does not advance, and the loop would read the same page forever.
cat > "$WORK/pagerun.sh" <<'SH'
set -euo pipefail
export PATH="$WORKDIR/bin:$PATH"
UA="t t@example.invalid"; OUT=$PWD; export UA OUT
DOMAIN=example.invalid; ID=ds; PAGE=2
# shellcheck disable=SC1090
. "$WORKDIR/fetch.sh" >/dev/null 2>&1
fetch() {
  case "$1" in
    *-p0.json) printf '%s' "$BADBODY" > "$1" ;;
    *) printf '%s' "${NEXTBODY:-$BADBODY}" > "$1" ;;
  esac
  FETCHED=1
  if [ "${CONFLICT_ONCE:-0}" = 1 ] && [ ! -e "$WORKDIR/conflict-returned" ]; then
    : > "$WORKDIR/conflict-returned"
    return 3
  fi
  return 0
}   # skip the network and supply controlled page content
# shellcheck disable=SC1090
. "$WORKDIR/page.sh"
SH
run_pager() {
  python3 - "$WORK/pagerun.sh" <<'PY'
import subprocess,sys
try:
    p=subprocess.run(["bash",sys.argv[1]],stdout=subprocess.DEVNULL,
                     stderr=subprocess.STDOUT,timeout=20)
    print(p.returncode)
except subprocess.TimeoutExpired:
    print(124)
PY
}
rm -rf "$WORK/pg"; mkdir -p "$WORK/pg"
rc=$( cd "$WORK/pg" || exit 9
      export WORKDIR="$WORK" BADBODY='{ this is not json'
      run_pager )
check "broken JSON ends with non-zero" "$([ "$rc" != 0 ] && [ "$rc" != 124 ] && echo nonzero || echo "bad:$rc")" nonzero
rm -rf "$WORK/pg2"; mkdir -p "$WORK/pg2"
rc2=$( cd "$WORK/pg2" || exit 9
       export WORKDIR="$WORK" BADBODY='[]'
       run_pager )
check "an empty page ends normally (0)" "$rc2" 0
rm -rf "$WORK/pg-full"; mkdir -p "$WORK/pg-full"
rc_full=$( cd "$WORK/pg-full" || exit 9
           export WORKDIR="$WORK" BADBODY='[1,2]' NEXTBODY='[]'
           run_pager )
check "under set -e a full page continues to the empty page" "$rc_full" 0
rm -f "$WORK/conflict-returned"
rm -rf "$WORK/pg-conflict"; mkdir -p "$WORK/pg-conflict"
rc_conflict=$( cd "$WORK/pg-conflict" || exit 9
               export WORKDIR="$WORK" BADBODY='[]' CONFLICT_ONCE=1
               run_pager )
check "a page already published concurrently (3) is still processed" "$rc_conflict" 0
rm -rf "$WORK/pg3"; mkdir -p "$WORK/pg3"
rc3=$( cd "$WORK/pg3" || exit 9
       export WORKDIR="$WORK" BADBODY='{"error":"not an array page"}'
       run_pager )
check "a JSON object cannot pass as an array page" "$([ "$rc3" != 0 ] && [ "$rc3" != 124 ] && echo nonzero || echo "bad:$rc3")" nonzero

echo "== ALIAS parsing must fail closed =="
# Test the command directly instead of $?: reading an exit code indirectly is a trap that
# evidence-controls-and-program-mode.md §2 names ("Your checker can lie to you")
if python3 - "$WORK/parse.py" "$WORK" <<'PY'
import re,sys,openpyxl,os
code=open(sys.argv[1],encoding='utf-8').read()
def variant(alias_literal):
    c=re.sub(r'ALIAS = \{.*?\n\}', alias_literal, code, count=1, flags=re.S)
    assert c!=code, "could not replace the ALIAS literal: the page structure changed, update this test"
    return c.replace('SHEET_NAME','"DATA"').replace('...','pass')
two   = variant('ALIAS = {"A":["New Name","Old Name"],"B":["BEE","B_OLD"]}')
share = variant('ALIAS = {"person":["NAME"],"organization":["NAME"]}')
tmp=os.path.join(sys.argv[2],"alias-fixtures")
os.mkdir(tmp)
def wb(name,hdr,rows=((1,2),)):
    w=openpyxl.Workbook(); s=w.active; s.title="DATA"
    if hdr is not None: s.append(hdr)
    for r in rows: s.append(list(r))
    p=os.path.join(tmp,name+".xlsx"); w.save(p); return p
cases=[
 ("new name (different case/spacing) matches", two, wb("c1",["New   name","BEE"]),      "ok"),
 ("old name matches through the alias", two, wb("c2",["Old Name","B_OLD"]),      "ok"),
 ("old and new candidates both match", two, wb("c3",["New Name","Old Name","BEE"]), "closed"),
 ("no candidate is in the header", two, wb("c4",["ZZZ","BEE"]),             "closed"),
 ("duplicate headers", two, wb("c5",["New Name","New Name","BEE"]), "closed"),
 ("empty table without a header row", two, wb("c6",None,rows=()),              "closed"),
 ("two meanings bound to one physical column", share, wb("c7",["NAME","OTHER"]),          "closed"),
]
bad=0
for tag,src,path,want in cases:
    ns={'openpyxl':openpyxl,'path':path}
    try:
        exec(compile(src,'<doc>','exec'),ns); got="ok"
    except SystemExit: got="closed"
    except Exception as e: got=f"UNEXPECTED {type(e).__name__}: {e}"
    if got==want: print(f"  ok   {tag}")
    else: print(f"  FAIL {tag} — expected {want}, got {got}"); bad+=1
sys.exit(1 if bad else 0)
PY
then ok "ALIAS with seven inputs"; else bad "ALIAS with seven inputs"; fi

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ] || exit 1
echo "public_data_acquisition_recipes_ok"
