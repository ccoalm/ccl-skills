#!/usr/bin/env python3
"""doc-lint — deterministic checks on the tables and structure of deliverable documents, run while drafting (Markdown).

Where the criteria come from:
  [外] external: WCAG 2.2 SC 1.3.1 (Level A) — information and relationships conveyed by visual presentation must be programmatically determinable.
       For a table this means a real header row; a bold row must not pose as the header.
  [外] external: ICD 203 §9 — tables are visual information, and a figure belongs where graphic form conveys
       a spatial or temporal relationship better than text. This decides "should be a figure but was squeezed into a table".
  [外] external: ICD 203 §1/§3 — content that carries a judgment must be traceable to its source, and information must be told apart from assumption.
  [工] engineering: everything else is engineering judgment (too many columns, unfilled placeholders, numeric columns without a unit, figure references that match the figures).

  Removed predicates (do not add them back): title too long, whole paragraph in one cell, parallel enumeration inside a paragraph, several sentences in one list item.
  All of them used a width or a count as a proxy for "is this well expressed", and no reliable source for such thresholds was found;
  in a trial over the repository's 392 documents they produced 318 ERRORs, and not one in the sample was the defect it claimed to be.

Usage: doc-lint.py <file.md>... [--json]
"""
import sys, re, os, json, collections

CJK = re.compile(r'[\u4e00-\u9fff]')

def width(s):
    """Approximate display width: 2 for a Chinese character, 1 for anything else."""
    return sum(2 if CJK.match(c) else 1 for c in s)

def parse_tables(lines):
    """Return [(start_line, header_cells, sep_ok, rows)]"""
    tables = []
    i = 0
    while i < len(lines):
        if lines[i].lstrip().startswith('|') and i + 1 < len(lines):
            sep = lines[i + 1].strip()
            sep_ok = bool(re.match(r'^\|?[\s:\-\|]+\|[\s:\-\|]*$', sep)) and '-' in sep
            if sep_ok:
                header = [c.strip() for c in lines[i].strip().strip('|').split('|')]
                rows = []
                j = i + 2
                while j < len(lines) and lines[j].lstrip().startswith('|'):
                    rows.append([c.strip() for c in lines[j].strip().strip('|').split('|')])
                    j += 1
                tables.append((i + 1, header, sep_ok, rows))
                i = j
                continue
        i += 1
    return tables

PLACEHOLDER = {'-', '—', '–', 'N/A', 'n/a', 'TBD', 'TODO', '待定', '待补', '?', '待填'}
NUMRE = re.compile(r'^[¥$€]?\s*-?[\d,]+(\.\d+)?\s*[%‰]?$')
UNIT_HINT = re.compile(r'[%‰]|元|美元|万|亿|GB|TB|MB|ms|s\b|次|人|天|月|年|条|个|倍|Ki?B|/')

_HEADING = re.compile(r'^(#{1,6})\s+\S')
_THEMATIC_BREAK = re.compile(r'^([ \t]*)(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,})\r?$')
_LIST_ITEM = re.compile(r'^([ \t]*)(?:[-*+]|\d+[.)])(?:[ \t]+(.*\S))?[ \t]*\r?$')
_FENCE_OPEN = re.compile(r'^([ \t]*)(`{3,}|~{3,})([^\r\n]*)$')
_MERMAID_INFO = re.compile(r'^[ \t]*mermaid(?:\s|$)', re.I)


def _is_blank(raw):
    return not raw.strip(' \t\r')


def strip_fences_and_count_mermaid(lines):
    """Strip fenced code blocks per CommonMark §4.5/§5.2 (keeping line numbers) and count only real outer mermaid fences.

    What a code block contains is not document structure: ASCII rules, indented sample headings, sample tables
    and ```mermaid snippets inside an outer four-backtick example take no part in the structure or the figure count.
    """
    out = []
    n_mermaid = 0
    list_stack = []  # [(marker_indent, content_indent)]
    fence_closer = None
    fence_container_indent = 0
    fence_max_indent = 3

    for raw in lines:
        if fence_closer is not None:
            if not _is_blank(raw):
                raw_lead = len(raw[:len(raw) - len(raw.lstrip(' \t'))].expandtabs(4))
                if raw_lead < fence_container_indent:
                    fence_closer = None
            if fence_closer is not None:
                m_close = fence_closer.match(raw)
                if m_close and len(m_close.group(1).expandtabs(4)) <= fence_max_indent:
                    fence_closer = None
                out.append('')
                continue

        fence_open = _FENCE_OPEN.match(raw)
        if fence_open and not (fence_open.group(2)[0] == '`' and '`' in fence_open.group(3)):
            lead_cols = len(fence_open.group(1).expandtabs(4))
            container_indent = 0
            for _m_ind, c_ind in reversed(list_stack):
                if lead_cols >= c_ind:
                    container_indent = c_ind
                    break
            if lead_cols <= container_indent + 3:
                while list_stack and lead_cols < list_stack[-1][1]:
                    list_stack.pop()
                ch = fence_open.group(2)[0]
                min_len = len(fence_open.group(2))
                if _MERMAID_INFO.match(fence_open.group(3)):
                    n_mermaid += 1
                fence_container_indent = container_indent
                fence_max_indent = container_indent + 3
                fence_closer = re.compile(rf'^([ \t]*){re.escape(ch)}{{{min_len},}}[ \t]*\r?$')
                out.append('')
                continue

        if _is_blank(raw):
            out.append(raw)
            continue

        if _HEADING.match(raw):
            list_stack.clear()
            out.append(raw)
            continue

        tbreak = _THEMATIC_BREAK.match(raw)
        if tbreak:
            lead_cols = len(tbreak.group(1).expandtabs(4))
            container_indent = 0
            for _m_ind, c_ind in reversed(list_stack):
                if lead_cols >= c_ind:
                    container_indent = c_ind
                    break
            if lead_cols <= container_indent + 3:
                while list_stack and lead_cols < list_stack[-1][1]:
                    list_stack.pop()
                out.append(raw)
                continue

        item = _LIST_ITEM.match(raw)
        if item:
            indent = len(item.group(1).expandtabs(4))
            body = item.group(2)
            marker_prefix = raw.rstrip(' \t\r') if body is None else raw[:item.start(2)].rstrip(' \t')
            marker_base = len(marker_prefix.expandtabs(4)) + 1
            while list_stack and list_stack[-1][0] >= indent:
                list_stack.pop()
            if body is None:
                list_stack.append((indent, marker_base))
                out.append(raw)
                continue
            first_col = len(raw[:item.start(2)].expandtabs(4))
            content_indent = marker_base if (first_col - marker_base > 3) else first_col
            inline_fence = _FENCE_OPEN.match(body)
            if first_col - marker_base <= 3 and inline_fence and not (
                inline_fence.group(2)[0] == '`' and '`' in inline_fence.group(3)
            ):
                list_stack.append((indent, content_indent))
                ch = inline_fence.group(2)[0]
                min_len = len(inline_fence.group(2))
                if _MERMAID_INFO.match(inline_fence.group(3)):
                    n_mermaid += 1
                fence_container_indent = content_indent
                fence_max_indent = content_indent + 3
                fence_closer = re.compile(rf'^([ \t]*){re.escape(ch)}{{{min_len},}}[ \t]*\r?$')
                out.append('')
                continue
            list_stack.append((indent, content_indent))
            out.append(raw)
            continue

        # A line at column 0 ends the list only after a blank line; right after a text line it is a lazy paragraph
        # continuation (CommonMark §5.2) and still belongs to the current item. Clearing the stack here would misread a later fence inside the list as root-level indented code.
        if not raw[:len(raw) - len(raw.lstrip(' \t'))] and (not out or _is_blank(out[-1])):
            list_stack.clear()
        out.append(raw)

    return out, n_mermaid


def strip_fences(lines):
    return strip_fences_and_count_mermaid(lines)[0]


def lint(path):
    # Text that is not UTF-8 (an image, say) is not something this checker handles: skip it, do not crash.
    # A caller that passes a directory wildcard normally has images in that directory.
    # Same as figure-lint: a bad file is reported as READ and the batch goes on; it must not silently count as clean.
    # Returning an empty set of findings with skipped=true once let a corrupt .md "pass clean".
    try:
        src = open(path, encoding='utf8').read()
    except (UnicodeDecodeError, OSError) as e:
        return ([{'level': 'ERROR', 'code': 'READ',
                  'msg': f'cannot read: {type(e).__name__}: {e}', 'line': None}],
                {'tables': 0, 'figures': 0, 'lines': 0})
    raw_lines = src.split('\n')
    # A mermaid diagram is a **figure**, not code: count it only when a real outer fence opens; ```mermaid inside an outer four-backtick example does not count.
    lines, n_mermaid = strip_fences_and_count_mermaid(raw_lines)
    src = '\n'.join(lines)   # everything below analyses the text with fences stripped
    F = []
    def add(level, code, msg, line=None):
        F.append({'level': level, 'code': code, 'msg': msg, 'line': line})

    # ---- Tables ----
    tables = parse_tables(lines)
    fake_header_rows = 0
    for (ln, header, sep_ok, rows) in tables:
        ncol = len(header)

        # [外] WCAG 1.3.1: the header must be a real header
        if all((not h) or h in PLACEHOLDER for h in header):
            add('ERROR', 'WCAG-131-TABLE', f'the table header is empty: a header must be programmatically determinable, not hinted at visually', ln)

        # [工] too many columns
        if ncol > 8:
            add('WARN', 'TABLE-WIDE', f'{ncol} columns: more than one screen can show readably; consider splitting or transposing the table', ln)

        # [工] placeholders left unfilled
        cells = [c for row in rows for c in row]
        if cells:
            ph = sum(1 for c in cells if c in PLACEHOLDER or not c)
            if ph / len(cells) > 0.25:
                add('WARN', 'TABLE-UNFILLED',
                    f'{ph}/{len(cells)} cells are empty or placeholders ({ph/len(cells)*100:.0f}%): the table is not filled in', ln)

        # [工] numeric column without a unit or definition
        for c_i in range(ncol):
            col = [row[c_i] for row in rows if c_i < len(row)]
            nums = [c for c in col if NUMRE.match(c)]
            if len(nums) >= 3 and len(nums) / max(len(col), 1) > 0.6:
                head = header[c_i] if c_i < len(header) else ''
                if not UNIT_HINT.search(head) and not any(UNIT_HINT.search(c) for c in nums):
                    add('WARN', 'TABLE-NO-UNIT',
                        f'numeric column "{head or f"column {c_i+1}"}": neither the header nor the cells give a unit or definition', ln)

        # The principle for choosing the carrier is [外] (ICD 203 §9: use a figure where graphic form conveys a spatial
        # or temporal relationship better), but the three detection thresholds "≥6 rows, numeric share >0.8, ≤3 columns"
        # are [工]: conservative lower bounds this checker set itself, with no external basis. The grades differ, so do not file them all under [外].
        if len(rows) >= 6:
            numcols = 0
            for c_i in range(ncol):
                col = [row[c_i] for row in rows if c_i < len(row)]
                if col and sum(1 for c in col if NUMRE.match(c)) / len(col) > 0.8:
                    numcols += 1
            if numcols == 1 and ncol <= 3:
                add('WARN', 'ICD203-9-SHOULD-BE-CHART',
                    f'{len(rows)} rows × {ncol} columns with only one numeric column: a figure conveys a comparison of magnitudes better. '
                    f'[外] the principle for choosing the carrier comes from ICD 203 §9; [工] the trigger thresholds (≥6 rows / numeric share >0.8 / ≤3 columns) '
                    f'are conservative lower bounds this checker set itself, with no external basis', ln)

    # ---- Whole document: balance of tables and figures ----
    n_fig = len(re.findall(r'!\[', src)) + n_mermaid + len(re.findall(r'<img', src))
    n_tab = len(tables)
    # [工] The count thresholds are engineering heuristics, not part of ICD 203. The test in ICD 203 §9 is
    # "does graphic form convey this better than text", which depends on the content, not on the number of tables.
    # Eight lookup, schema or evidence tables need no figure at all, so this only warns and never blocks,
    # and it speaks up only when there is a table that compares magnitudes (as ICD203-9-SHOULD-BE-CHART found).
    chart_worthy = any(x['code'] == 'ICD203-9-SHOULD-BE-CHART' for x in F)
    if n_tab >= 8 and n_fig == 0 and chart_worthy:
        add('WARN', 'CARRIER-IMBALANCE',
            f'{n_tab} tables, 0 figures, and at least one table compares magnitudes and suits a figure: '
            f'tables may be carrying all the information (the count threshold is an engineering heuristic, not an external standard)')
    elif n_tab >= 10 and n_fig and n_tab / n_fig > 8 and chart_worthy:
        add('WARN', 'CARRIER-IMBALANCE',
            f'{n_tab} tables / {n_fig} figures, ratio {n_tab/n_fig:.1f}: weighted towards tables (engineering heuristic)')


    # ---- Text and figures agree ----
    # Figure numbers cited in the text vs figures that exist, and figures the text never cites (orphans).
    # When collecting citations, leave out the caption lines themselves, or a caption counts as its own citation (a false negative).
    CAPTION_LINE = re.compile(r'^\s*[*_]*图\s*\d{1,2}\s*[：:]')
    fig_refs = set()
    for _ln in lines:
        if CAPTION_LINE.match(_ln):
            continue
        for m in re.finditer(r'图\s*(\d{1,2})', _ln):
            fig_refs.add(int(m.group(1)))
    # Caption anchors (the alt of ![...], or a line of the form "图 N：")
    caption_nums = set()
    for m in re.finditer(r'^\s*\*?图\s*(\d{1,2})\s*[：:]', src, re.M):
        caption_nums.add(int(m.group(1)))
    n_fig_local = n_fig
    # With numbered captions, compare the **actual numbers**. Comparing counts (n > max(figures, captions)) failed
    # in both directions: citing figure 2 when only 1 and 3 had captions went unreported, and a sole caption numbered 10 was reported falsely.
    if fig_refs and caption_nums and not n_fig_local:
        # Numbered captions but no real figure at all: the captions describe figures that do not exist.
        add('ERROR', 'FIG-REF-DANGLING',
            f'the document has numbered captions {sorted(caption_nums)} but no image or mermaid diagram: the captions point to figures that do not exist')
    elif fig_refs and caption_nums:
        missing = sorted(fig_refs - caption_nums)
        if missing:
            add('ERROR', 'FIG-REF-DANGLING',
                f'the text cites figure {missing}, but no caption carries that number '
                f'(existing caption numbers {sorted(caption_nums)}): dangling reference')
    elif fig_refs and not caption_nums and n_fig_local:
        # A reference can dangle only if the document really uses figures. "图 N" in a document without any figure
        # **talks about** figures (an example, a quoted clause of a standard) and does not cite one of its own.
        # The document that defines these criteria was once misjudged for exactly this.
        missing = sorted(n for n in fig_refs if n > n_fig_local)
        if missing:
            add('ERROR', 'FIG-REF-DANGLING',
                f'the text cites figure {missing}, but the document has only {n_fig_local} figure(s) and no numbered captions: dangling reference')
    # Require citations in the text only if the document already numbers its captions or has enough figures to need an index (>=3).
    # A single inline illustration needs no number; otherwise the control group is reported falsely.
    if n_fig_local and not fig_refs and (caption_nums or n_fig_local >= 3):
        add('WARN', 'FIG-ORPHAN',
            f'{n_fig_local} figures and the text never cites one as "图 N": text and figures each tell their own story, and the reader does not know when to look at which figure')
    if caption_nums and fig_refs:
        never_ref = sorted(caption_nums - fig_refs)
        if never_ref:
            add('WARN', 'FIG-ORPHAN', f'captioned but never cited in the text: figure {never_ref}')

    # ---- Bold lines posing as section headings ----
    for idx, ln in enumerate(lines, 1):
        s = ln.strip()
        if re.match(r'^\*\*[^*]{2,40}\*\*[:：]?$', s):
            fake_header_rows += 1
    if fake_header_rows >= 5:
        add('WARN', 'WCAG-131-FAKE-HEADING',
            f'{fake_header_rows} bold phrases stand alone on a line: if they serve as section headings, the structure is not programmatically determinable (WCAG 1.3.1) and no table of contents can be built')

    return F, {'tables': n_tab, 'figures': n_fig, 'lines': len(lines)}


def main(argv):
    as_json = False
    files = []
    end_of_opts = False
    for a in argv[1:]:
        if end_of_opts:
            files.append(a)
        elif a == '--':
            end_of_opts = True
        elif a == '--json':
            as_json = True
        elif a.startswith('--'):
            print(f'unknown option: {a}\nUsage: doc-lint.py [--json] [--] <file.md>...', file=sys.stderr)
            return 2
        else:
            files.append(a)
    if not files:
        print('Usage: doc-lint.py [--json] [--] <file.md>...', file=sys.stderr)
        return 2
    out = {}
    n_err = n_warn = 0
    for f in files:
        F, st = lint(f)
        out[f] = {'findings': F, 'stats': st}
        n_err += sum(1 for x in F if x['level'] == 'ERROR')
        n_warn += sum(1 for x in F if x['level'] == 'WARN')
    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        for f, r in out.items():
            st = r['stats']
            print(f"\n{os.path.basename(f)}  [{st['lines']} lines / {st['tables']} tables / {st['figures']} figures]")
            seen = collections.Counter()
            for x in r['findings']:
                seen[x['code']] += 1
                if seen[x['code']] <= 3:
                    loc = f"L{x['line']}" if x['line'] else '--'
                    print(f"  {x['level']:5} {x['code']:26} {loc:>6}  {x['msg']}")
            for c, n in seen.items():
                if n > 3:
                    print(f"  ...   {c:26}         {n-3} more")
            if not r['findings']:
                print('  ✓ no findings')
        print(f'\nTotal: {n_err} ERROR, {n_warn} WARN')
    return 1 if n_err else (2 if n_warn else 0)

if __name__ == '__main__':
    sys.exit(main(sys.argv))
