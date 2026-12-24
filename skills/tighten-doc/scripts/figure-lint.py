#!/usr/bin/env python3
"""figure-lint — deterministic checks on SVG figures, run while drafting.

Only two kinds of criteria are used:
  1) those with an external authority (WCAG contrast, C4 notation, the geometric consequence of SVG text not wrapping)
  2) consistency checks of pure fact (whether aspect ratio and font scale agree across figures)

No made-up number of the "readability threshold" kind is used.

Usage:  figure-lint.py <dir-or-file>...  [--json]
Exit codes: 0 all clean / 1 any ERROR / 2 WARN only
"""
import sys, re, os, glob, json, math, collections
import xml.etree.ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
SVG = "{" + SVG_NS + "}"


def lname(tag):
    """Local name of an SVG element or one without a namespace; None for a foreign namespace.

    Inline SVG without a default xmlns is perfectly legal in HTML: the HTML parser adds the namespace,
    ElementTree does not and so yields **bare tags**. Comparing only against `{ns}tag` would misjudge that whole
    class of figures for good. Dropping the namespace unconditionally is just as wrong, in both directions:
    `<dc:title>` (RDF metadata), very common in Inkscape/Illustrator exports, would count as the SVG
    `<title>` and make a figure without a title pass falsely, and `<ext:script>` would be misjudged as an executable script and block wrongly.
    Supporting SVG without xmlns does **not require** accepting arbitrary foreign namespaces.
    """
    if not isinstance(tag, str):
        return None
    if tag.startswith('{'):
        ns, _, local = tag[1:].partition('}')
        return local if ns == SVG_NS else None
    return tag


def iter_local(root, *names):
    """Iterate by local name; replaces root.iter(f'{SVG}tag')."""
    want = set(names)
    for el in root.iter():
        if lname(el.tag) in want:
            yield el


# ---------- Color and contrast (WCAG 2.2 SC 1.4.3) ----------

def _lum(hexcolor):
    h = hexcolor.lstrip('#')
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    r, g, b = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return .2126 * f(r) + .7152 * f(g) + .0722 * f(b)

def contrast(fg, bg):
    l1, l2 = sorted([_lum(fg), _lum(bg)], reverse=True)
    return (l1 + .05) / (l2 + .05)

# ---------- Text width estimate ----------
# Full-width CJK ≈ 1.0em, Latin letters and digits ≈ 0.55em, space ≈ 0.28em.
# A conservative estimate, not exact typesetting: it decides "clearly does not fit", never "just fits".

def est_width(text, font_size):
    w = 0.0
    for ch in text:
        o = ord(ch)
        if 0x4E00 <= o <= 0x9FFF or 0x3000 <= o <= 0x303F or 0xFF00 <= o <= 0xFFEF:
            w += 1.0
        elif ch == ' ':
            w += 0.28
        else:
            w += 0.55
    return w * font_size

# ---------- CSS parsing ----------

def parse_css(svg_text):
    """Return {class_name: {prop: value}}"""
    out = {}
    for block in re.findall(r'<style[^>]*>(.*?)</style>', svg_text, re.S):
        # Strip at-rules first: the selector regex below would take `@import "…";` for part of a selector
        # and spoil the class name of the real rule after it; the text would then get no style, fall back to the defaults
        # and raise contract errors that have nothing to do with this defect. Same for `@media{…}` (strip only the outer layer, keep the rules inside).
        block = re.sub(r'@[a-zA-Z-]+[^;{]*;', ' ', block)
        block = re.sub(r'@[a-zA-Z-]+[^{]*\{', ' ', block)
        for m in re.finditer(r'([^{}]+)\{([^}]*)\}', block):
            sels, body = m.group(1), m.group(2)
            props = {}
            for decl in body.split(';'):
                if ':' in decl:
                    k, v = decl.split(':', 1)
                    props[k.strip()] = v.strip()
            for sel in sels.split(','):
                sel = sel.strip()
                if sel.startswith('.'):
                    out.setdefault(sel[1:], {}).update(props)
                elif sel:
                    out.setdefault('%' + sel, {}).update(props)  # element selector
    return out

def resolve(el, css, inherited=None):
    """Merge element selectors, classes, inline style and presentation attributes."""
    props = dict(inherited or {})
    tag = el.tag.replace(SVG, '')
    props.update(css.get('%' + tag, {}))
    for c in (el.get('class') or '').split():
        props.update(css.get(c, {}))
    for k in ('fill', 'font-size', 'font-weight', 'stroke'):
        if el.get(k):
            props[k] = el.get(k)
    if el.get('style'):
        for decl in el.get('style').split(';'):
            if ':' in decl:
                k, v = decl.split(':', 1)
                props[k.strip()] = v.strip()
    return props

UNIT_TO_PX = {'px': 1.0, 'pt': 96.0 / 72.0, 'pc': 16.0, 'in': 96.0,
              'cm': 96.0 / 2.54, 'mm': 9.6 / 2.54, '': 1.0}

def px(v, default=None, base=16.0, unsupported=None):
    """Convert a length to user units.

    Taking only the leading number once read `1em` as 1px and `12pt` as 12px,
    which suppressed SVG-OVERFLOW and picked the wrong WCAG large-text threshold.
    """
    if not v:
        return default
    m = re.match(r'^\s*(-?[\d.]+)\s*([a-z%]*)\s*$', str(v).strip(), re.I)
    if not m:
        if unsupported is not None:
            unsupported.add(str(v))
        return default
    num, unit = float(m.group(1)), m.group(2).lower()
    if unit in ('em', 'rem'):
        return num * base
    if unit in UNIT_TO_PX:
        return num * UNIT_TO_PX[unit]
    if unsupported is not None:
        unsupported.add(str(v))
    return default

# ---------- Geometry: find the background under the text ----------

def rects_of(root, css):
    """Collect rectangular background shapes in document order (later ones are painted on top)."""
    out = []
    def walk(node, inh):
        for el in node:
            p = resolve(el, css, inh)
            tag = el.tag.replace(SVG, '')
            if tag == 'rect':
                try:
                    x = float(el.get('x', 0)); y = float(el.get('y', 0))
                    w = float(el.get('width', 0)); h = float(el.get('height', 0))
                except ValueError:
                    x = y = w = h = 0
                fill = p.get('fill')
                if w > 0 and h > 0 and fill and fill.startswith('#'):
                    out.append((x, y, w, h, fill.upper()))
            walk(el, p)
    walk(root, {})
    return out

def referenced_defs_colors(root, css):
    """Definitions in defs that marker-*/use/fill=url() reference do render, so the contract covers their colors.

    Skipping defs altogether over-corrects: an arrow marker with a color outside the contract would go unnoticed,
    which contradicts the statement that connectors and arrows are bound by the color contract too.
    """
    used = set()
    for el in root.iter():
        p = resolve(el, css, {})
        for key in ('marker-start', 'marker-end', 'marker-mid', 'fill', 'stroke'):
            v = (p.get(key) or el.get(key) or '').strip()
            m = re.match(r'url\(#([^)]+)\)', v)
            if m:
                used.add(m.group(1))
        if lname(el.tag) == 'use':
            href = el.get('href') or el.get('{http://www.w3.org/1999/xlink}href') or ''
            if href.startswith('#'):
                used.add(href[1:])
    seen = set()
    for defs in iter_local(root, 'defs'):
        for node in defs:
            if node.get('id') not in used:
                continue
            for el in [node] + list(node.iter()):
                p = resolve(el, css, {})
                for key in ('fill', 'stroke'):
                    v = (p.get(key) or '').strip()
                    if v.startswith('#'):
                        seen.add(v.upper())
                tag = el.tag.replace(SVG, '')
                # As in all_paint_colors: the initial value of fill is black. A referenced marker
                # that omits fill renders black; if that did not count, omitting fill would bypass the contract.
                if tag in ('path', 'rect', 'circle', 'ellipse', 'polygon', 'polyline'):
                    if not (p.get('fill') or '').strip():
                        seen.add('#000000')
    return seen

def all_paint_colors(root, css):
    """Resolved fill and stroke colors of every rendered element.

    Collecting only text colors would let shape backgrounds, connectors and arrows through,
    and the consistent coloring C4 asks for is exactly about these elements, which carry meaning.
    """
    seen = set()
    def walk(node, inh):
        for el in node:
            p = resolve(el, css, inh)
            tag = el.tag.replace(SVG, '')
            if tag not in ('defs', 'style', 'title', 'desc'):
                for key in ('fill', 'stroke'):
                    v = (p.get(key) or '').strip()
                    if v.startswith('#'):
                        seen.add(v.upper())
                # The initial value of SVG fill is black: a shape that declares no fill really renders black.
                # If that did not count, "omit fill" would be a way around the color contract.
                if tag in ('path', 'rect', 'circle', 'ellipse', 'polygon', 'polyline', 'text'):
                    if not (p.get('fill') or '').strip():
                        seen.add('#000000')
            if tag != 'defs':
                walk(el, p)
    walk(root, {})
    return seen

def group_path_map(root):
    """Element -> its chain of ancestor <g> (identified by id()), used to decide whether a card is in one group."""
    m = {}
    def walk(node, chain):
        for el in node:
            c = chain + [id(el)] if lname(el.tag) == 'g' else chain
            m[id(el)] = c
            walk(el, c)
    walk(root, [])
    return m

def local_card_under(x, y, rects, canvas_area):
    """Whether point (x,y) lies on a **local** background panel (a card).

    A full-size panel (covering ≥95% of the canvas) is the page background, not a card: it changes with the theme,
    so text on it is "text on the theme background". Only a rectangle clearly smaller than the canvas is a card;
    its background does not change with the theme, and judging its text against the global theme background would report falsely.
    """
    best = None; best_area = None
    for (rx, ry, rw, rh, fill) in rects:
        # A rectangle with fill="none"/transparent is only an outline, not a background.
        # Treating it as a card would exempt low-contrast text inside an outline from THEME-CONTRAST.
        if not (isinstance(fill, str) and fill.startswith('#')):
            continue
        if rx <= x <= rx + rw and ry <= y <= ry + rh:
            area = rw * rh
            if best is None or area <= best_area:
                best, best_area = fill, area
    if best is None or best_area is None:
        return None
    if canvas_area and best_area >= canvas_area * 0.95:
        return None
    return best

def bg_under(x, y, rects, page_bg='#FFFFFF'):
    """Return the fill of the innermost rectangle (the smallest, painted last) that contains point (x,y).

    Returning page_bg when no rectangle contains the point is right only if there really is no panel.
    The caller must first use unresolvable_paint() to find out whether the figure contains paint that cannot be resolved
    (transform, circle/polygon/path backgrounds, gradients, rgb()/CSS variables);
    otherwise unresolvable paint is taken for a white background and gives a false pass or a false failure.
    """
    best = None; best_area = None
    for (rx, ry, rw, rh, fill) in rects:
        if rx <= x <= rx + rw and ry <= y <= ry + rh:
            area = rw * rh
            # Later paint wins; among rectangles that contain the point take the smaller (inner) one
            if best is None or area <= best_area:
                best, best_area = fill, area
    return best or page_bg

def unresolvable_paint(root, css):
    """Whether the figure contains background paint this checker cannot resolve. Returns the list of reasons."""
    reasons = set()
    def _walk(node):
        for el in node:
            tag = el.tag.replace(SVG, '')
            # Nothing under defs renders by itself (marker/gradient definitions live there);
            # a flat traversal would take an arrow marker's fill for a "non-rectangular background".
            if tag in ('defs', 'style', 'title', 'desc'):
                continue
            _inspect(el)
            _walk(el)
    def _inspect(el):
        tag = el.tag.replace(SVG, '')
        if el.get('transform'):
            reasons.add('transform')
        p = resolve(el, css, {})
        for key in ('fill', 'stroke'):
            v = (p.get(key) or '').strip().lower()
            if not v or v in ('none', 'inherit'):
                continue
            if v.startswith('url('):
                reasons.add('gradient/pattern')
            elif v.startswith('var('):
                reasons.add('css-variable')
            elif v.startswith('rgb') or v.startswith('hsl'):
                reasons.add('rgb()/hsl()')
            elif not v.startswith('#'):
                reasons.add('named-colour')
        if tag in ('circle', 'ellipse', 'polygon') and (p.get('fill') or '').startswith('#'):
            reasons.add('non-rect background')
        if tag == 'path':
            fillv = (p.get('fill') or '').strip().lower()
            if fillv and fillv != 'none':
                reasons.add('non-rect background')
    _walk(root)
    return sorted(reasons)

def container_width(x, y, rects, page_w):
    """Width of the smallest container around the text anchor; the canvas width if there is none."""
    best = None
    for (rx, ry, rw, rh, _f) in rects:
        if rx <= x <= rx + rw and ry <= y <= ry + rh:
            if best is None or rw < best[0]:
                best = (rw, rx)
    return best if best else (page_w, 0.0)

# ---------- Path midpoint (for detecting connector labels) ----------

def path_points(d):
    """Coarse sampling: take every coordinate pair in d."""
    nums = [float(n) for n in re.findall(r'-?\d+\.?\d*', d)]
    return [(nums[i], nums[i+1]) for i in range(0, len(nums) - 1, 2)]

def path_mid(d):
    """The true midpoint by arc length.

    Taking pts[len//2] once meant the end point for a single-segment path such as "M x1 y1 L x2 y2",
    so the end node's own text counted as the connector label and unlabeled connectors mostly passed by mistake.
    """
    pts = path_points(d)
    if len(pts) < 2:
        return pts[0] if pts else None
    seg = []
    total = 0.0
    for a, b in zip(pts, pts[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        seg.append((a, b, L))
        total += L
    if total <= 0:
        return pts[0]
    half = total / 2
    run = 0.0
    for a, b, L in seg:
        if run + L >= half:
            t = (half - run) / L if L else 0.0
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        run += L
    return pts[-1]


# ---------- Edge crossings and crossing angle (Purchase 1997 / Huang-Eades-Hong 2014) ----------
# Report the number, set no threshold: the evidence gives a **ranking** (crossings > bends > symmetry), not a measurable limit.
# Deriving a concrete number from it would be the same kind of thing as the four predicates removed in references/figure-and-table-craft.md §9.

def _segments(d):
    pts = path_points(d)
    return list(zip(pts, pts[1:]))

def _seg_cross(a, b):
    (x1, y1), (x2, y2) = a
    (x3, y3), (x4, y4) = b
    den = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
    if abs(den) < 1e-9:
        return None                      # parallel or collinear: not a crossing
    t = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / den
    u = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / den
    if not (0.0 < t < 1.0 and 0.0 < u < 1.0):
        return None                      # touching end points is not a crossing
    v1 = (x2 - x1, y2 - y1)
    v2 = (x4 - x3, y4 - y3)
    dot = v1[0] * v2[0] + v1[1] * v2[1]
    n1 = math.hypot(*v1); n2 = math.hypot(*v2)
    if n1 == 0 or n2 == 0:
        return None
    ang = math.degrees(math.acos(max(-1.0, min(1.0, dot / (n1 * n2)))))
    return min(ang, 180.0 - ang)         # take the acute angle

def crossing_stats(flows):
    """Return (number of crossings, smallest crossing angle): states facts only."""
    segs = []
    for fl in flows:
        segs.append(_segments(fl['d']))
    count = 0
    min_ang = None
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            for sa in segs[i]:
                for sb in segs[j]:
                    ang = _seg_cross(sa, sb)
                    if ang is None:
                        continue
                    count += 1
                    if min_ang is None or ang < min_ang:
                        min_ang = ang
    return count, min_ang


# ---------- Color vision deficiency: dichromat simulation (Viénot 1999) ----------
# [外] The chain comes from Brettel/Viénot/Mollon 1997 and Viénot/Brettel/Mollon 1999:
#   sRGB → remove gamma → linearRGB → LMS (Smith&Pokorny/Judd-Vos) → project along the missing axis onto the invariant plane → back to sRGB.
# The representative colors of the projection lie on the invariant axis on which **the two eyes of a unilateral dichromat agree** (protan/deutan: 475nm and 575nm;
# tritan: 485nm and 660nm), so a change of luminance in the output is correct behavior of the algorithm.
# It does **not** mean "red should get darker": that phrase is about red being hard to tell from black, which is another quantity.
# This directory once checked the implementation against the wrong anchor (expecting red to darken) and nearly declared a correct algorithm buggy.
#
# [工] The criterion itself: the smallest pairwise distance between semantic tokens under the three kinds of dichromacy. **Report the number, set no threshold**:
# measured reference points are given (38 for the eight Okabe-Ito colors, 10 for eight random colors), and a person decides whether the value is acceptable.

_LMS_FROM_RGB = ((0.17886, 0.43997, 0.03597),
                 (0.03380, 0.27515, 0.03621),
                 (0.00031, 0.00195, 0.01528))

def _inv3(m):
    a, b, c = m[0]; d, e, f = m[1]; g, h, i = m[2]
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    return ((( e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det),
            (( f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det),
            (( d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det))

_RGB_FROM_LMS = _inv3(_LMS_FROM_RGB)

def _srgb_to_lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def _lin_to_srgb(c):
    c = max(0.0, min(1.0, c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055

def _mat3(m, v):
    return [sum(m[r][k] * v[k] for k in range(3)) for r in range(3)]

def simulate_cvd(hexcol, kind):
    """Project an sRGB hex color to the color a given dichromat sees."""
    h = hexcol.lstrip('#')
    if len(h) == 3:
        h = ''.join(ch * 2 for ch in h)
    lin = [_srgb_to_lin(int(h[i:i + 2], 16)) for i in (0, 2, 4)]
    l, m_, s = _mat3(_LMS_FROM_RGB, lin)
    if kind == 'protan':
        l = 2.02344 * m_ - 2.52581 * s
    elif kind == 'deutan':
        m_ = 0.49421 * l + 1.24827 * s
    elif kind == 'tritan':
        s = -0.012491 * l + 0.072154 * m_
    out = _mat3(_RGB_FROM_LMS, [l, m_, s])
    return tuple(round(_lin_to_srgb(c) * 255) for c in out)

def cvd_min_distance(colors):
    """Return (smallest distance, color pair, kind of deficiency); colors is a sequence of hex strings."""
    cols = [c for c in colors if isinstance(c, str) and c.startswith('#') and len(c) in (4, 7)]
    worst = None
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            for kind in ('protan', 'deutan', 'tritan'):
                a = simulate_cvd(cols[i], kind)
                b = simulate_cvd(cols[j], kind)
                dist = math.dist(a, b)
                if worst is None or dist < worst[0]:
                    worst = (dist, (cols[i], cols[j]), kind)
    return worst

# ---------- Layout contract ----------

CONTRACT_NAME = 'figure-contract.json'

_CONTRACT_CACHE: dict = {}

def load_contract(start_dir):
    """Look upward for figure-contract.json. Returns (contract|None, path|None).

    Cached per directory: with input from several directories each file resolves its own nearest contract;
    the contract of the first file's tree must never be applied to a second tree.
    """
    key = os.path.abspath(start_dir)
    if key in _CONTRACT_CACHE:
        return _CONTRACT_CACHE[key]
    d = key
    result = (None, None)
    for _ in range(6):
        p = os.path.join(d, CONTRACT_NAME)
        if os.path.isfile(p):
            try:
                result = (validate_contract(json.load(open(p, encoding='utf8'))), p)
            except Exception as e:
                result = ({'__error__': str(e)}, p)
            break
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    _CONTRACT_CACHE[key] = result
    return result

REQUIRED_CONTRACT_FIELDS = ('canvas_ratios', 'font_scale', 'color_tokens')

def validate_contract(c):
    """Check types and completeness.

    Making every field optional is a way around the check: an empty figure-contract.json would skip the ratio, font size
    and color checks while the gate still reports "contract present". So the three checked fields must exist and be non-empty.
    """
    if not isinstance(c, dict):
        return {'__error__': 'contract root must be an object'}
    errs = []
    missing = [k for k in REQUIRED_CONTRACT_FIELDS if not c.get(k)]
    if missing:
        errs.append('missing or empty required field(s): ' + ', '.join(missing))
    r = c.get('canvas_ratios')
    if r is not None:
        if not isinstance(r, list) or not r or not all(isinstance(x, (int, float)) for x in r):
            errs.append('canvas_ratios must be a non-empty list of numbers')
    f = c.get('font_scale')
    if f is not None:
        if not isinstance(f, list) or not f or not all(isinstance(x, (int, float)) for x in f):
            errs.append('font_scale must be a non-empty list of numbers')
    t = c.get('color_tokens')
    if t is not None:
        vals = t.values() if isinstance(t, dict) else (t if isinstance(t, list) else None)
        if vals is None or not all(isinstance(x, str) for x in vals):
            errs.append('color_tokens must be an object or list of colour strings')
    sc = c.get('semantic_colors')
    if sc is not None:
        # Without a type check an array or string crashes later at .values(), and an invalid color is silently dropped to an empty set.
        # "No CVD report" could then mean either "the distance is fine" or "it was never measured"; the two must be distinguishable.
        if not isinstance(sc, dict) or not sc:
            errs.append('semantic_colors must be a non-empty object mapping semantic name to colour')
        else:
            bad = [f'{k}={v!r}' for k, v in sc.items()
                   if not (isinstance(v, str) and re.fullmatch(r'#[0-9A-Fa-f]{6}', v))]
            if bad:
                errs.append('semantic_colors values must be #RRGGBB: ' + ', '.join(sorted(bad)))
            else:
                known = set()
                if isinstance(t, dict):
                    known = {str(v).upper() for v in t.values() if isinstance(v, str)}
                elif isinstance(t, list):
                    known = {str(v).upper() for v in t if isinstance(v, str)}
                stray = sorted({v.upper() for v in sc.values()} - known)
                if known and stray:
                    errs.append('semantic_colors must be a subset of color_tokens; not a token: '
                                + ', '.join(stray))
    tol = c.get('ratio_tolerance')
    if tol is not None and not isinstance(tol, (int, float)):
        errs.append('ratio_tolerance must be a number')
    th = c.get('themes')
    if th is not None:
        if not isinstance(th, dict) or not th:
            errs.append('themes must be a non-empty object keyed by theme name')
        else:
            for name, vals in th.items():
                if not isinstance(vals, dict):
                    errs.append(f'themes.{name} must be an object carrying a surface colour')
                    continue
                sv = vals.get('surface')
                # Testing only truthiness would let {"surface":"black"} pass here and then be skipped silently because it does not start with #: a false pass.
                if not (isinstance(sv, str) and re.fullmatch(r'#[0-9A-Fa-f]{6}', sv)):
                    errs.append(f'themes.{name}.surface must be a #RRGGBB colour, got {sv!r}')
    if errs:
        return {'__error__': '; '.join(errs)}
    return c

def check_contract(stats, contract):
    """Compare one figure's measured statistics with the contract. Returns the list of findings.

    The contract does not say "how many steps", only "which steps": consistency is an external requirement (C4:
    colour coding consistent within and across diagrams),
    and the concrete values are the team's choice. Only a deviation from the contract is a defect.
    """
    out = []
    if not contract:
        return out
    ratios = contract.get('canvas_ratios')
    if ratios and stats.get('ratio') is not None:
        # The contract declares the tolerance; the checker has none built in. A built-in 0.02 is a magic number and would
        # let ratios pass that are not in the contract, which contradicts "consistency means conformance to the contract".
        tol = float(contract.get('ratio_tolerance', 0.0))
        if not any(abs(stats['ratio'] - float(r)) <= tol for r in ratios):
            suffix = '' if tol else ' (the contract declares no ratio_tolerance, so the match is exact)'
            out.append(('ERROR', 'CONTRACT-RATIO',
                        f"canvas ratio {stats['ratio']:.6g} is not in the contract's allowed set {ratios}{suffix}"))
    scale = contract.get('font_scale')
    if scale:
        allowed = {float(x) for x in scale}
        stray = sorted(set(stats.get('sizes', [])) - allowed)
        if stray:
            out.append(('ERROR', 'CONTRACT-FONT-SCALE',
                        f"font sizes {[f'{s:g}' for s in stray]} are not on the contract scale {sorted(allowed)}"))
    tokens = contract.get('color_tokens')
    if tokens:
        allowed = {str(v).upper() for v in (tokens.values() if isinstance(tokens, dict) else tokens)}
        # Take fill and stroke of every rendered element, not only text colors: shape backgrounds, connectors and arrows
        # carry meaning too, and checking text alone would miss most color inconsistencies across figures.
        stray = sorted(set(stats.get('tokens', [])) - allowed)
        if stray:
            out.append(('ERROR', 'CONTRACT-COLOR-TOKEN',
                        f"colors {stray} are not in the contract's token table"))
    return out

# ---------- Main check ----------

def lint(path, contract_hint=None):
    contract_hint = contract_hint or {}
    findings = []
    # Catch errors per file: one file that is not UTF-8, has vanished or cannot be read must not stop the batch,
    # or the --json output is broken and the results for all other files are lost with it.
    try:
        src = open(path, encoding='utf8').read()
    except (UnicodeDecodeError, OSError) as e:
        return ([{'level': 'ERROR', 'code': 'READ',
                  'msg': f'cannot read: {type(e).__name__}: {e}'}], {})
    def add(level, code, msg):
        findings.append({'level': level, 'code': code, 'msg': msg})

    try:
        root = ET.fromstring(src)
    except ET.ParseError as e:
        add('ERROR', 'PARSE', f'SVG does not parse: {e}')
        return findings, {}

    css = parse_css(src)
    vb = root.get('viewBox')
    if vb:
        try:
            p = [float(v) for v in vb.split()]
        except ValueError:
            p = []
        if len(p) != 4 or not all(math.isfinite(v) for v in p) or p[2] <= 0 or p[3] <= 0:
            add('ERROR', 'GEOMETRY', f'invalid viewBox (needs four finite numbers with positive width and height): "{vb}"')
            p = [0.0, 0.0, 0.0, 0.0]
        page_w, page_h = p[2], p[3]
    else:
        page_w = px(root.get('width'), 0) or 0
        page_h = px(root.get('height'), 0) or 0
        add('WARN', 'C4-VIEWBOX', 'no viewBox: scaling behavior is undefined')
    # Do not round first: rounding before an "exact" comparison adds an undeclared tolerance (1.7777… for 16:9 would pass [1.778])
    ratio = (page_w / page_h) if page_h else None

    rects = rects_of(root, css)
    # When the figure has paint that cannot be resolved, such as a transform, no criterion that depends on geometry can be trusted,
    # so this must be computed before the first geometric criterion.
    stats_tokens_for_cvd = sorted(all_paint_colors(root, css) | referenced_defs_colors(root, css))
    paint_gaps = unresolvable_paint(root, css)
    # Any unresolvable paint makes the geometry and background criteria untrustworthy, not only transform:
    # gradients, circle/polygon backgrounds and rgb()/CSS variables also turn "assume white" into a false failure or a false pass.
    geometry_unsafe = bool(paint_gaps)

    # --- Self-contained: a figure must carry no script, no external resource and no way out into HTML ---
    # Inline SVG differs from an image file: it enters the host document's DOM, so <script> is an **injection surface**,
    # not just a matter of tidiness. <foreignObject> brings in arbitrary HTML and also leaves SVG semantics.
    # References to external resources (image/use/feImage pointing to http(s) or a relative file) turn into broken links
    # when the figure is rendered elsewhere: the figure travels with the document, the referenced thing does not.
    #
    # <style> is deliberately **not banned**: the neighboring artifact-diagramming skill bans it, but as a self-containment
    # constraint of its own lane (its page already has a CSS layer), not as a general criterion; this repository's own figures
    # legitimately define font sizes and semantic colors in an inline <style>. Repository rule: take theory from outside, not implementation.
    # <a> is not banned either: a hyperlink fetches nothing at render time and has nothing to do with being self-contained.
    # Judge tags by local name throughout: SVG without a default xmlns makes ElementTree yield bare tags, and
    # matching only namespaced QNames would **pass that class falsely for good**. (Fixtures that all carry
    # xmlns cannot show this hole, so one fixture has none.)
    RESOURCE_TAGS = ('image', 'use', 'feImage', 'pattern')
    # External resources do not come in through href alone: `fill="url(https://…)"`, `filter=`, and @font-face src / background
    # inside <style> are fetched at render time too. Checking only the href of four tags would miss that whole surface.
    EXTERNAL_URL_RE = re.compile(r'url\(\s*[\'"]?\s*(?!#|data:)([^)\'"\s]+)', re.I)
    # `@import "https://…"` is legal CSS and does **not use url() syntax**; recognizing only url() would leave a way around the check.
    CSS_IMPORT_RE = re.compile(r'@import\s+(?:url\(\s*)?[\'"]?\s*(?!#|data:)([^;)\'"\s]+)', re.I)

    def _flag_external(where, value, css=False):
        pats = (EXTERNAL_URL_RE, CSS_IMPORT_RE) if css else (EXTERNAL_URL_RE,)
        for m in [m for pat in pats for m in pat.finditer(value or '')]:
            add('ERROR', 'SVG-NOT-SELF-CONTAINED',
                f'{where} references the external resource {m.group(1)[:60]} through url(): '
                f'it is fetched at render time and breaks once the figure moves. Only a fragment of the same document (url(#id)) or data: is allowed')

    for el in root.iter():
        name = lname(el.tag)
        if name == 'script':
            add('ERROR', 'SVG-NOT-SELF-CONTAINED',
                '<script> inside inline SVG: it enters the host document\'s DOM and is an injection surface, not a matter of tidiness. '
                'A figure should be pure markup; interaction belongs to the page')
            continue
        if name == 'foreignObject':
            add('ERROR', 'SVG-NOT-SELF-CONTAINED',
                '<foreignObject> brings arbitrary HTML into the figure: it leaves SVG semantics and does not render on most export and '
                'print paths. Use <text> for text')
            continue
        if name == 'style':
            _flag_external('<style>', el.text or '', css=True)
            continue
        if name in RESOURCE_TAGS:
            href = (el.get('href') or el.get('{http://www.w3.org/1999/xlink}href') or '').strip()
            if href and not href.startswith('#') and not href.startswith('data:'):
                add('ERROR', 'SVG-NOT-SELF-CONTAINED',
                    f'{name} references the external resource {href[:60]}: '
                    f'the figure travels with the document, the referenced thing does not, so it breaks when rendered elsewhere. '
                    f'Use a fragment reference (href="#id") or embed with data:')
        # url() in any attribute of any element: fill/stroke/filter/mask/clip-path/style all count
        for attr, val in el.attrib.items():
            a = attr.split('}')[-1]
            # Event handlers and javascript: URLs are the same injection surface as <script>. The predicate claims to cover
            # the injection surface; checking only <script> would make **the implementation contradict the claim**.
            if a.lower().startswith('on'):
                add('ERROR', 'SVG-NOT-SELF-CONTAINED',
                    f'{name} carries the event handler {a}: inline SVG enters the host document\'s DOM, '
                    f'so this is the same injection surface as <script>. Interaction belongs to the page; a figure is pure markup')
                continue
            v = (val or '').strip()
            if a in ('href', 'xlink:href') and v.lower().replace(' ', '').startswith('javascript:'):
                add('ERROR', 'SVG-NOT-SELF-CONTAINED',
                    f'{a} of {name} is a javascript: URL: an injection surface, as above')
                continue
            if 'url(' in (val or ''):
                _flag_external(f'{a} of {name}', val)

    # --- C4: title ---
    # Only a direct child is the title of the whole figure; a <title> nested in a <g> is the tooltip of that element.
    title_el = next((c for c in root if lname(c.tag) == 'title'), None)
    title = (title_el.text or '').strip() if title_el is not None else ''
    if not title:
        add('ERROR', 'C4-TITLE', 'no <title>: C4 requires every diagram to have a title that states its type and scope')

    # --- Collect text ---
    texts = []
    def walk_text(node, inh):
        for el in node:
            p = resolve(el, css, inh)
            if lname(el.tag) == 'text':
                content = ''.join(el.itertext()).strip()
                content = ' '.join(content.split())
                tspans = [c for c in el if lname(c.tag) == 'tspan']
                try:
                    tx = float(el.get('x', 0)); ty = float(el.get('y', 0))
                except ValueError:
                    tx = ty = 0.0
                texts.append({
                    'el': el,
                    'text': content, 'x': tx, 'y': ty,
                    'size': px(p.get('font-size'), 16.0),
                    'fill': (p.get('fill') or '#000000').upper(),
                    'bold': str(p.get('font-weight', '')).strip() in ('bold', '700', '800', '900'),
                    'tspans': len(tspans),
                    'anchor': el.get('text-anchor') or p.get('text-anchor') or 'start',
                    'class': el.get('class') or '',
                })
            walk_text(el, p)
    walk_text(root, {})

    # --- C4: legend ---
    # Criterion one: an explicit keyword. Criterion two: ≥3 small swatches, each with a short text next to it.
    has_kw = bool(re.search(r'图例|legend|Legend|图示说明', src))
    swatches = [r for r in rects if 8 <= r[2] <= 40 and 8 <= r[3] <= 40]
    paired = 0
    for (rx, ry, rw, rh, _f) in swatches:
        for t in texts:
            if abs(t['y'] - (ry + rh / 2)) < rh and 0 < (t['x'] - (rx + rw)) < 160 and len(t['text']) <= 24:
                paired += 1
                break
    if not has_kw and paired < 3:
        add('WARN', 'C4-LEGEND',
            f'no legend detected (no keyword found; paired swatches={paired}, ≥3 needed). '
            f'"Every diagram needs a legend" (C4) is [外], but this detection is a [工] proxy and **errs in both directions**: '
            f'a valid legend with two entries is rejected, while the word legend in a comment, desc or class lets a figure through. So it does not block; a person must confirm')

    # --- C4: connector labels ---
    # First recognize every connector, then check direction and label separately.
    # Collecting only those "that already carry marker-end" once left connectors without an arrow entirely unchecked,
    # although "every line is unidirectional" is exactly what requires one and only one arrow; bidirectional lines were missed too.
    flows = []
    def _markers(el, p):
        return (
            bool(p.get('marker-start') or el.get('marker-start')),
            bool(p.get('marker-end') or el.get('marker-end')),
        )
    # A connector must be **declared explicitly**: its class matches a connector class the contract declares (default flow/edge/link/connector/arrow),
    # or it carries a direction marker itself. Taking "every stroked path / every line" for a connector would wrongly block dividers,
    # grid lines and linear icons: a criterion that produces false reports, the same kind as the four that were removed.
    conn_classes = set(contract_hint.get('connector_classes') or
                       ('flow', 'edge', 'link', 'connector', 'arrow'))
    def _declared_connector(el, p):
        if set((el.get('class') or '').split()) & conn_classes:
            return True
        return any(_markers(el, p))
    # Styles inherit along ancestors: a real connector whose stroke sits on the parent <g> would be missed when resolved with empty inheritance.
    def _walk_conn(node, inh):
        for el in node:
            p = resolve(el, css, inh)
            tag = el.tag.replace(SVG, '')
            if tag == 'path' and el.get('d') and _declared_connector(el, p):
                flows.append({'d': el.get('d'), 'markers': _markers(el, p)})
            elif tag == 'line' and _declared_connector(el, p):
                flows.append({'d': f"M{el.get('x1',0)} {el.get('y1',0)} L{el.get('x2',0)} {el.get('y2',0)}",
                              'markers': _markers(el, p)})
            if tag != 'defs':
                _walk_conn(el, p)
    _walk_conn(root, {})
    for fl in flows:
        ms, me = fl['markers']
        if ms and me:
            add('ERROR', 'C4-EDGE-DIRECTION',
                'connector carries both marker-start and marker-end (bidirectional): C4 requires every line to be unidirectional')
        elif not ms and not me:
            add('ERROR', 'C4-EDGE-DIRECTION',
                'connector has no arrowhead: C4 requires every line to be unidirectional with a readable direction')

    # Purchase 1997: removing edge crossings pays far more than fewer bends or more symmetry; orthogonal alignment and the angle between outgoing edges were not statistically significant.
    # Huang/Eades/Hong 2014: for unavoidable crossings a larger angle is better, and a right angle is not needed.
    # Both give a ranking, not a threshold, so only report the number here and leave the judgment to a person.
    if len(flows) > 1 and not geometry_unsafe:
        xn, xang = crossing_stats(flows)
        if xn:
            ang_txt = f', smallest crossing angle {xang:.0f}°' if xang is not None else ''
            add('WARN', 'GRAPH-CROSSINGS',
                f'connectors cross each other in {xn} place(s){ang_txt}. '
                f'[外] evidence (Purchase 1997): removing edge crossings pays far more than fewer bends or more symmetry, '
                f'and it is not worth giving that up to align to an orthogonal grid or to widen the angle between outgoing edges; '
                f'a larger crossing angle is better but need not be a right angle (Huang/Eades/Hong 2014). '
                f'**This reports a number and sets no threshold**: the evidence gives a ranking, not a limit, and a person decides whether it is acceptable')
    unlabeled = 0
    RADIUS = 90.0
    for fl in flows:
        d = fl['d']
        mid = path_mid(d)
        if not mid:
            continue
        found = False
        for t in texts:
            if not t['text'] or len(t['text']) > 30:
                continue
            # Text inside a node box is the node's name, not a connector label. Without this exclusion
            # the name of the end node once counted as the label.
            in_node = any(rx <= t['x'] <= rx + rw and ry <= t['y'] <= ry + rh
                          and rw < page_w * 0.95
                          for (rx, ry, rw, rh, _f) in rects)
            if in_node:
                continue
            if math.hypot(t['x'] - mid[0], t['y'] - mid[1]) <= RADIUS:
                found = True
                break
        if not found:
            unlabeled += 1
    if flows and unlabeled and not geometry_unsafe:
        add('WARN', 'C4-EDGE-LABEL',
            f'{unlabeled}/{len(flows)} connectors have no label text within {RADIUS:.0f}px of their midpoint. '
            f'"Every line has a specific label" (C4) is [外], but this detection is a [工] proximity proxy and errs in both directions: '
            f'a section heading near the midpoint hides an unlabeled connector, and a valid label placed elsewhere is rejected. So it does not block; the number is a lower bound')

    # Generic connector labels
    for t in texts:
        if t['text'] in ('Uses', 'uses', '调用', '依赖', '使用', '关联'):
            add('WARN', 'C4-EDGE-VAGUE', f'connector label is too vague: "{t["text"]}"')

    # --- WCAG 1.4.3 contrast (background resolved from the geometry) ---
    # When the background cannot be resolved, report UNSUPPORTED openly and do not assume white: that would give
    # a false pass (dark text on a dark panel judged fine) or a false failure (light text on a dark panel judged against white).
    if paint_gaps:
        add('WARN', 'CONTRAST-UNSUPPORTED',
            f'the figure contains backgrounds or coordinates this checker cannot resolve ({", ".join(paint_gaps)}): '
            f'{"every ERROR criterion that depends on geometry (contrast/overflow/grouping/connector labels) was skipped; " if geometry_unsafe else ""}'
            f'the result cannot be trusted and a person must check it')
    for t in texts:
        if not t['text'] or not t['fill'].startswith('#'):
            continue
        bg = bg_under(t['x'], t['y'] - t['size'] * 0.35, rects)
        large = t['size'] >= 24 or (t['size'] >= 18.66 and t['bold'])
        need = 3.0 if large else 4.5
        try:
            c = contrast(t['fill'], bg)
        except Exception:
            continue
        if c < need and not geometry_unsafe:
            add('ERROR', 'WCAG-143',
                f'contrast {c:.2f} < {need} ({t["size"]:g}px {t["fill"]} on {bg}): "{t["text"][:24]}"')

    # --- SVG text does not wrap → geometric overflow ---
    for t in texts:
        if not t['text'] or t['tspans'] > 0:
            continue
        w = est_width(t['text'], t['size'])
        cw, cx = container_width(t['x'], t['y'] - t['size'] * 0.35, rects, page_w)
        if t['anchor'] == 'middle':
            avail = min(t['x'] - cx, cx + cw - t['x']) * 2
        elif t['anchor'] == 'end':
            avail = t['x'] - cx
        else:
            avail = cx + cw - t['x']
        avail = max(avail, 0)
        if avail > 0 and w > avail * 1.02 and not geometry_unsafe:
            add('ERROR', 'SVG-OVERFLOW',
                f'estimated text width {w:.0f}px > available {avail:.0f}px and not split into tspans (SVG <text> does not wrap by default): "{t["text"][:28]}"')

    # --- Grouping (protection against the target reordering z-order) ---
    # Checking only "does the figure contain any <g>" once let one unrelated group pass the whole figure,
    # while the contract requires every card (a shape plus its text) to be a group of its own.
    gmap = group_path_map(root)
    el_by_id = {}
    def _index(node):
        for el in node:
            el_by_id[id(el)] = el
            _index(el)
    _index(root)
    ungrouped_cards = 0
    card_total = 0
    def _is_card_rect(e):
        try:
            w = float(e.get('width', 0)); h = float(e.get('height', 0))
            x = float(e.get('x', 0)); y = float(e.get('y', 0))
        except ValueError:
            return False
        if w <= 0 or h <= 0 or w >= page_w * 0.95:
            return False
        return any(x <= t['x'] <= x + w and y <= t['y'] <= y + h for t in texts)
    card_rects = [e for e in iter_local(root, 'rect') if _is_card_rect(e)]
    for el in iter_local(root, 'rect'):
        try:
            rx = float(el.get('x', 0)); ry = float(el.get('y', 0))
            rw = float(el.get('width', 0)); rh = float(el.get('height', 0))
        except ValueError:
            continue
        if rw <= 0 or rh <= 0 or rw >= page_w * 0.95:
            continue          # skip the full-page panel
        inside = [t for t in texts
                  if rx <= t['x'] <= rx + rw and ry <= t['y'] <= ry + rh]
        if not inside:
            continue
        card_total += 1
        rect_chain = gmap.get(id(el), [])
        if not rect_chain:
            ungrouped_cards += 1
            continue
        # "The ancestor sets intersect" is not enough: wrapping the whole figure in one top-level <g> would pass
        # even with every card ungrouped. The test is that this card has a nearest common group **of its own**:
        # that group must not contain the shape of any other card.
        bad_card = False
        for t in inside:
            tel = t.get('el')
            text_chain = gmap.get(id(tel), [])
            common = [g for g in rect_chain if g in text_chain]
            if not common:
                bad_card = True
                break
            nearest = common[-1]          # end of the chain = nearest common group
            members = [r for r in card_rects
                       if nearest in gmap.get(id(r), [])]
            if len(members) > 1:
                bad_card = True           # the group does not belong to this card alone
                break
        if bad_card:
            ungrouped_cards += 1
    if card_total and ungrouped_cards and not geometry_unsafe:
        add('ERROR', 'GROUPING',
            f'{ungrouped_cards}/{card_total} cards do not have their shape and text in one <g>: '
            f'when the figure is pushed to a target that reorders z-order, a rectangle may cover the text')
    elif card_total == 0 and len(list(iter_local(root, 'g'))) == 0:
        add('ERROR', 'GROUPING', 'the figure has no <g> group at all: when the target reorders z-order, a rectangle may cover the text')

    # --- Themes: a semantic color must pass on every declared background ---
    # [工] derived from [外] WCAG 1.4.3: when the contract declares several theme backgrounds, compute each semantic color against each of them.
    # A token table with hard-coded hex values and no theme dimension fails as a whole on a dark theme.
    # Design-system practice calls that a broken token system: a dark theme should swap token values, not write a second set of hard-coded colors.
    themes = (contract_hint or {}).get('themes') or {}
    if themes and geometry_unsafe:
        # When the background cannot be resolved reliably (gradients, non-rectangular panels, transform, CSS variables),
        # local_card_under returns None for every circle or path card, so text on such a card would be
        # judged against the global theme background: a false failure. Say that it was skipped; do not stay silent.
        add('WARN', 'THEME-UNASSESSED',
            f'the figure contains backgrounds or coordinates that cannot be resolved, so contrast was not judged for any of the {len(themes)} declared theme(s). '
            f'This does not mean "judged and fine". A person must check it, or the panels must become resolvable rectangles')
    elif themes:
        for tname, tvals in themes.items():
            bg = tvals.get('surface')
            if not (isinstance(bg, str) and bg.startswith('#')):
                continue
            if bg.upper() == '#000000':
                add('WARN', 'THEME-PURE-BLACK',
                    f'theme {tname} uses pure black #000000 as its background: the range #0F0F0F–#1E1E1E is suggested, pure black lacks depth')
            for t in texts:
                if not t['text'] or not t['fill'].startswith('#'):
                    continue
                # Judge only text that lies directly on the theme background. The real background of text on a local card
                # is set by the card and swapped separately with the theme; judging it against the global background would report falsely
                # (a white card on a dark background with dark text is in fact readable).
                card = local_card_under(t['x'], t['y'] - t['size'] * 0.35, rects,
                                        (page_w * page_h) if (page_w and page_h) else 0)
                if card is not None:
                    continue
                large = t['size'] >= 24 or (t['size'] >= 18.66 and t['bold'])
                need = 3.0 if large else 4.5
                try:
                    c_ = contrast(t['fill'], bg)
                except Exception:
                    continue
                if c_ < need:
                    add('WARN', 'THEME-CONTRAST',
                        f'theme {tname}: {t["size"]:g}px {t["fill"]} on {bg} reaches only {c_:.2f} < {need}. '
                        f'The same hard-coded colors fail in another theme; swap token values per theme')
                    break

    # --- Color vision deficiency: are pairs of semantic colors still distinguishable ([外] the Viénot 1999 chain; [工] report the number, set no threshold) ---
    # Compare only colors **the contract explicitly declares as semantic states**. Comparing every rendered color (decoration, borders, backgrounds included)
    # would assume that any two colors encode different meanings, which is not true. Without declared semantic colors, report nothing.
    sem_map = (contract_hint or {}).get('semantic_colors') or {}
    sem = sorted({v.upper() for v in sem_map.values()
                  if isinstance(v, str) and re.fullmatch(r'#[0-9A-Fa-f]{6}', v)})
    if len(sem) >= 2:
        worst = cvd_min_distance(sem)
        # Report the **measurement and reference points**, never a verdict of "indistinguishable": this checker has no basis for a threshold.
        if worst:
            add('INFO', 'CVD-DISTANCE',
                f'of the semantic colors the contract declares, the closest pair is {worst[1][0]}/{worst[1][1]}, '
                f'at distance {worst[0]:.0f} under {worst[2]}. **This is a measurement, not a verdict**. '
                f'Reference points: at least 38 among the eight Okabe-Ito colors, 10 among eight random colors. '
                f'[外] the simulation chain comes from Brettel/Viénot/Mollon; this checker has no basis for a threshold, so a person decides whether the value is acceptable '
                f'(meaning should not be encoded by color alone; add a shape, an icon or text)')

    # --- A value that repeats should become a token ([工], from design-system practice: a value that occurs >2 times should be a token) ---
    # This acts one step earlier than "deviates from the contract": it finds tokens the contract **should have and lacks**,
    # without waiting for someone to complete the contract first.
    if not contract_hint.get('color_tokens'):
        import collections as _c2
        freq = _c2.Counter()
        for m_ in re.finditer(r'(?:fill|stroke)\s*[:=]\s*"?(#[0-9A-Fa-f]{6})', src):
            freq[m_.group(1).upper()] += 1
        untokened = [c for c, n in freq.items() if n > 2]
        if untokened:
            add('WARN', 'VALUE-SHOULD-BE-TOKEN',
                f'{len(untokened)} color(s) occur >2 times each and there is no contract token table: '
                f'a repeated value should become a named token, or every figure has to decide its colors again')

    # --- Caption structure: figure/figcaption and the accessibility label carry the same claim ---
    has_aria = bool(root.get('aria-label') or root.get('aria-labelledby'))
    has_role = (root.get('role') == 'img')
    if title and not (has_aria or has_role):
        add('WARN', 'FIGURE-A11Y-STRUCTURE',
            'has a <title> but no role="img" and no aria-label/aria-labelledby: '
            'a reader who cannot see the figure does not get its claim. Both should carry the same sentence')

    # --- A figure reduced to parallel boxes: boxes without lines = a list drawn as a figure ---
    if card_total >= 3 and not flows:
        add('WARN', 'FIGURE-IS-A-LIST',
            f'{card_total} cards, 0 connectors: a set of labeled boxes that are not connected is **a list drawn as a figure**, not a figure. '
            f'A figure is worth drawing when it lets the reader see a mechanism; without a relationship to draw, a list or table is faster')

    # --- Consistent flow: mixing main directions costs reading effort ---
    if len(flows) >= 3 and not geometry_unsafe:
        import collections as _c
        dirs = _c.Counter()
        for fl in flows:
            ms, me = fl['markers']
            if ms and me:
                continue          # a bidirectional edge has no single direction and does not count
            if not ms and not me:
                continue          # no arrow at either end = undirected; taking the writing order of d as its direction would invent one
            pts = path_points(fl['d'])
            if len(pts) < 2:
                continue
            if ms and not me:
                pts = pts[::-1]   # marker-start means the opposite direction
            dx = pts[-1][0] - pts[0][0]
            dy = pts[-1][1] - pts[0][1]
            if abs(dx) >= abs(dy):
                dirs['L2R' if dx >= 0 else 'R2L'] += 1
            else:
                dirs['T2B' if dy >= 0 else 'B2T'] += 1
        if dirs:
            main, n = dirs.most_common(1)[0]
            total = sum(dirs.values())
            if n / total < 0.7:
                add('WARN', 'FLOW-DIRECTION-MIXED',
                    f'main directions of the connectors: {dict(dirs)}; the main one has only {n}/{total}. '
                    f'Mixed flow costs reading effort; [工] 0.7 is this checker\'s own hint line, with no external basis for the threshold')


    stats = {
        'ratio': ratio,
        'sizes': sorted({t['size'] for t in texts}),
        'tokens': sorted(all_paint_colors(root, css) | referenced_defs_colors(root, css)),
        'texts': len(texts),
        'flows': len(flows),
    }
    return findings, stats


def main(argv):
    as_json = '--json' in argv
    args = [a for a in argv[1:] if not a.startswith('--')]
    files = []
    for a in args:
        if os.path.isdir(a):
            files += sorted(glob.glob(os.path.join(a, '*.svg')))
        else:
            files.append(a)
    if not files:
        print('Usage: figure-lint.py <dir-or-file>... [--json]', file=sys.stderr)
        return 2

    report = {}
    all_ratios = collections.Counter()
    all_sizes = set()
    for f in files:
        findings, stats = lint(f, (load_contract(os.path.dirname(os.path.abspath(f)))[0] or {}))
        report[f] = {'findings': findings, 'stats': stats}
        if stats.get('ratio'):
            all_ratios[stats['ratio']] += 1
        all_sizes |= set(stats.get('sizes', []))

    # Consistency = conformance to the contract (C4: consistent within and across diagrams)
    # Resolve the nearest contract per file: when a run covers two trees, the first tree's contract must not be applied to the second.
    cross = []
    per_file_contract = {f: load_contract(os.path.dirname(os.path.abspath(f))) for f in files}
    distinct = {cp for _c, cp in per_file_contract.values()}
    if len(distinct) > 1:
        for f, (c, cp) in per_file_contract.items():
            r = report[f]
            if c is None:
                r['findings'].append({'level': 'ERROR', 'code': 'CONTRACT-MISSING',
                                      'msg': f'no {CONTRACT_NAME}: consistency cannot be judged', 'line': None})
            elif '__error__' in c:
                r['findings'].append({'level': 'ERROR', 'code': 'CONTRACT-INVALID',
                                      'msg': f'{CONTRACT_NAME} is unusable: {c["__error__"]}', 'line': None})
            else:
                for lvl, code, msg in check_contract(r['stats'], c):
                    r['findings'].append({'level': lvl, 'code': code, 'msg': msg, 'line': None})
        cross.append(f'contracts per file: {sorted(str(x) for x in distinct)}')
        contract, cpath = None, None
        _skip_uniform = True
    else:
        _skip_uniform = False
        contract, cpath = per_file_contract[files[0]]
    if _skip_uniform:
        pass
    elif contract is None:
        cross.append(f'no {CONTRACT_NAME} found: consistency cannot be judged. '
                     f'A missing contract is itself a defect: without a frozen layout, every change of content means adjusting the geometry again')
        for r in report.values():
            r['findings'].append({'level': 'ERROR', 'code': 'CONTRACT-MISSING',
                                  'msg': f'no {CONTRACT_NAME}: consistency cannot be judged', 'line': None})
    elif '__error__' in contract:
        cross.append(f'{cpath} does not parse: {contract["__error__"]}')
        for r in report.values():
            r['findings'].append({'level': 'ERROR', 'code': 'CONTRACT-INVALID',
                                  'msg': f'{CONTRACT_NAME} is unusable: {contract["__error__"]}',
                                  'line': None})
    else:
        cross.append(f'contract: {cpath}')
        for f, r in report.items():
            for lvl, code, msg in check_contract(r['stats'], contract):
                r['findings'].append({'level': lvl, 'code': code, 'msg': msg, 'line': None})

    n_err_all = sum(1 for r in report.values() for x in r['findings'] if x['level'] == 'ERROR')
    n_warn_all = sum(1 for r in report.values() for x in r['findings'] if x['level'] == 'WARN')
    if as_json:
        print(json.dumps({'files': report, 'cross': cross}, ensure_ascii=False, indent=1))
        return 1 if n_err_all else (2 if n_warn_all else 0)   # INFO does not count: it is a measurement, not a verdict
    else:
        n_err = n_warn = 0
        for f, r in report.items():
            errs = [x for x in r['findings'] if x['level'] == 'ERROR']
            warns = [x for x in r['findings'] if x['level'] == 'WARN']
            infos = [x for x in r['findings'] if x['level'] == 'INFO']
            # INFO is a measured number; without a basis for a threshold it must not make the CLI unclean,
            # or the exit code would contradict the claim "report the number, set no threshold".
            n_err += len(errs); n_warn += len(warns)
            if not errs and not warns and not any(x['level'] == 'INFO' for x in r['findings']):
                print(f'✓ {os.path.basename(f)}')
                continue
            print(f'\n{os.path.basename(f)}  [{len(errs)} ERROR / {len(warns)} WARN'
                  + (f' / {len(infos)} INFO' if infos else '') + ']')
            seen = collections.Counter()
            for x in r['findings']:
                seen[x['code']] += 1
                if seen[x['code']] <= 3:
                    print(f"  {x['level']:5} {x['code']:16} {x['msg']}")
            for code, n in seen.items():
                if n > 3:
                    print(f"  ...   {code:16} {n-3} more")
        for c in cross:
            print(f'\nWARN  CONSISTENCY-SIZES  {c}')
        print(f'\nTotal: {n_err} ERROR, {n_warn} WARN, {len(files)} file(s)')
        return 1 if n_err else (2 if n_warn else 0)
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv))
