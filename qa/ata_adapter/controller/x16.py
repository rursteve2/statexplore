"""ATA-CONTRACT-1.6.0 (adapter 0.6.0): the Alpha.6 additions.

Additive: ATA-CONTRACT-1.5.0 (ATA-001 ... ATA-008, ATA-R01, ATA-101 ... ATA-114, ATA-R02, ATA-201 ... ATA-206; contract.py,
x14.py, x15.py and every 1.3 / 1.4.x / 1.5.0 file) is unchanged and scored as before. This module adds three cases on the
SAME pinned synthetic fixtures (reference/x15/fixtures; SHA-256 pinned in reference/x16/X16_Case_Map.csv and the worker):

  ATA-207  flexplot 0.27.0 raw routes (REQ-07 / D-02): histogram, means and box of the Studio fixture (codes 1 and 2 share
           a label) drawn by the BUNDLED flexplot. Its own summaries are checked against independent values: right-closed
           bin counts on its own edges, every raw point, median and quartiles (type 7, exact rational arithmetic)
  ATA-208  flexplot scatter with its lm line and 95% band vs exact OLS of the fixture (frozen t quantile X15:lm.qt), plus
           the class-specific REFUSAL of flexplot for every fitted payload of a stored lm and the refusal of a flexplot
           version other than the pinned 0.27.0 (engines.resolve: the Studio's own gate)
  ATA-209  core.binding under the corrected EXT-A4-07 rule: a missing / empty / absent script fingerprint is unverifiable
           (never verified), a changed script or fingerprint is a mismatch, an incomplete binding record is unverifiable,
           the Studio refuses such a result, and the result itself still loads unchanged

flexplot routes need the bundled flexplot: they run only under the candidate runtime rule (runtime.RULE_CANDIDATE;
`adapter.py --candidate-runtime`). Under the accepted Alpha.2 runtime (no flexplot) ATA-207 / -208 report the missing
package as FAIL (never a pass, never skipped).

Every check id is predeclared in reference/contracts/ATA_Contract_v1_6_0.csv (built by build_contract_x16.py). Expected
values: literal declarations (EXACT), the frozen 1.5.0 dual-leg reference X15:lm.qt, or SELF recomputations from the
pinned fixture in exact rational arithmetic (ATA-ARITH-1 as in x15). Nothing expected is taken from the application.
Verdicts: PASS | FAIL | MISSING (absent evidence: coverage gap, never a pass).
"""
import csv
import hashlib
import io
import json
import math
from fractions import Fraction
from pathlib import Path

from controller import contract, x15

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'ATA-CONTRACT-1.6.0'
IDS = ['ATA-207', 'ATA-208', 'ATA-209']
CONTRACT = ROOT / 'reference/contracts/ATA_Contract_v1_6_0.csv'
CONTRACT_GUI = ROOT / 'reference/contracts/ATA_Contract_v1_6_0_gui.csv'   # A3 checks of the 2xx cases (controller/x16gui.py)
CASE_MAP = ROOT / 'reference/x16/X16_Case_Map.csv'
FIXTURES = x15.FIXTURES
FILES = {'contract_x16_sha256': CONTRACT, 'contract_x16_gui_sha256': CONTRACT_GUI, 'x16_case_map_sha256': CASE_MAP}
FLEXPLOT_VERSION = '0.27.0'
TOL_DRAWN = x15.TOL_DRAWN
FIGURE_PX = [288, 216]   # 4 x 3 in at 72 dpi (the declared style)
# declared reason (start) per fitted payload class: REQ-07 refusal of flexplot for stored results (approved scope)
FITTED_REFUSAL = {
    'fitted_line_band': 'flexplot would refit the model',
    'fitted_scatter': 'the stored diagnostic coordinates (fitted values, residuals) are not raw variables',
    'fitted_forest': 'flexplot has no route for a stored coefficient table',
    'fitted_estimate_ci': 'flexplot has no route for a stored estimate',
    'fitted_points_ci': 'flexplot would draw medians / quartiles, not the stored group means',
    'fitted_interaction': 'flexplot would compute raw cell summaries',
    'fitted_trajectories': 'flexplot::visualize() needs the fitted mixed / GEE model object',
    'fitted_strip': 'flexplot has no route for stored values with a reference line',
    'fitted_pairs': 'flexplot has no route for stored paired trajectories'}
REFUSED_PREFIX = 'flexplot cannot draw this plot: flexplot is not offered for fitted results ({}): '
OTHER_VERSION = '0.26.0'
OTHER_VERSION_PREFIX = f'flexplot cannot draw this plot: flexplot {OTHER_VERSION} is installed, but only the bundled, verified flexplot {FLEXPLOT_VERSION}'


def _csv(p):
    with open(p, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def case_map():
    out = []
    for r in _csv(CASE_MAP):
        r = dict(r); r['configuration'] = json.loads(r['configuration_json']); out.append(r)
    if [r['case_id'] for r in out] != IDS:
        raise contract.ContractError('X16 case map inventory differs from the declared case list')
    for r in out:
        if hashlib.sha256((FIXTURES / r['fixture']).read_bytes()).hexdigest() != r['dataset_sha256']:
            raise contract.ContractError('X16 fixture differs from its pinned SHA-256: ' + r['fixture'])
    return out


def load_contract():
    rows = _csv(CONTRACT)
    ids = [(r['case_id'], r['check_id']) for r in rows]
    if len(ids) != len(set(ids)) or {r['case_id'] for r in rows} != set(IDS):
        raise contract.ContractError('duplicate, undeclared or uncovered 1.6.0 contract check')
    return rows


class _Checks(x15._Checks):
    def records(self):
        rows = [r for r in load_contract() if r['case_id'] == self.case]
        declared = {r['check_id'] for r in rows}
        extra = sorted(set(self.got) - declared)
        if extra:
            raise contract.ContractError(f'{self.case}: undeclared checks evaluated: {extra}')
        return [{'case_id': self.case, 'check_id': r['check_id'], 'oracle': r['oracle'], 'policy': r['policy'], 'contract': VERSION,
                 **(self.got.get(r['check_id']) or {'verdict': 'MISSING', 'detail': 'no evidence for this check'})} for r in rows]


def _all_missing(ck, case, why):
    for cid in [r['check_id'] for r in load_contract() if r['case_id'] == case]:
        if cid not in ck.got:
            ck.missing(cid, why)


def _num(v):
    return type(v) in (int, float) and math.isfinite(v)


def _close(a, b, rel=TOL_DRAWN):
    return _num(a) and abs(a - b) <= rel * max(1.0, abs(b))


def _q7(vals, p):
    """R quantile(type = 7) in exact rational arithmetic."""
    v = sorted(vals); h = (len(v) - 1) * Fraction(p); lo = math.floor(h)
    return v[lo] if lo + 1 >= len(v) else v[lo] + (h - lo) * (v[lo + 1] - v[lo])


def _flex_rows(path):
    """The rows of the data file flexplot read: [{column: text}]."""
    return list(csv.DictReader(io.StringIO(Path(path).read_bytes().decode('utf-8'))))


def _layer(drawn, stat, geom=None):
    out = [L.get('data') or {} for L in drawn.get('flex_layers') or [] if isinstance(L, dict) and L.get('stat') == stat
           and (geom is None or L.get('geom') == geom)]
    return out


def _runtime(A, d, ck, cid, ren, names, extra=()):
    lock = []
    for n in names:
        v = (ren.get(n) or {}).get('versions') or {}
        lock += x15._lock_problems(A, v.get('packages'), v.get('r_version'), d)
        if v.get('flexplot') != FLEXPLOT_VERSION or (v.get('packages') or {}).get('flexplot') != FLEXPLOT_VERSION:
            lock.append(f'{n}: drawn with flexplot {v.get("flexplot")!r}, not the bundled {FLEXPLOT_VERSION}')
    for pk, rv in extra:
        lock += x15._lock_problems(A, pk, rv, d)
    ck.put(cid, not lock and bool(names), lock or f'R and packages of the verified runtime; flexplot {FLEXPLOT_VERSION}',
           'run runtime pins (candidate inventory: historical lock + approved additions)')


def _common(A, d, ck, c, ren, names, raw=None, figure=FIGURE_PX):
    """available / choice / identity / figure / app_verify checks of the flexplot drawings of one case."""
    av = ren.get('available') or {}
    ck.put(f'{c}.available', av.get('flexplot') == FLEXPLOT_VERSION and bool(av.get('ggplot2')), av,
           f'the Studio query of the bundled library reports flexplot {FLEXPLOT_VERSION} and ggplot2')
    for n in names:
        ch = (ren.get(n) or {}).get('choice') or {}
        ck.put(f'{c}.choice.{n}', ch.get('engine') == 'flexplot' and str(ch.get('reason', '')).startswith('Manual choice: flexplot draws'),
               ch, 'engines.resolve(payload, "flexplot") accepts the raw route with its labelled reason')
    bad = []
    for n in names:
        raw = raw or d / 'raw'
        f = raw / f'drawn_flexplot_{n}.json'; data = raw / f'flex_data_{n}.csv'; pay = raw / f'payload_{n}.json'
        if not (f.is_file() and data.is_file() and pay.is_file()):
            bad.append(f'{n}: drawing, data file or payload not returned'); continue
        dr = A.load(f); pid = A.load(pay).get('payload_id')
        if dr.get('engine') != 'flexplot':
            bad.append(f'{n}: record of engine {dr.get("engine")!r}')
        if dr.get('payload') != pid or (ren.get(n) or {}).get('payload_id') != pid:
            bad.append(f'{n}: drawn payload id differs from the payload')
        if dr.get('data_sha256') != x15._sha_file(data):
            bad.append(f'{n}: flexplot did not read the returned data file (SHA-256)')
    ck.put(f'{c}.identity', not bad, bad or 'payload ids and data SHA-256 of every drawing equal the returned payload / file', 'equal')
    sizes = {}
    for n in names:
        rel = (ren.get(n) or {}).get('file')
        p = (raw or d / 'raw') / str(rel)
        sizes[n] = x15.png_size(p) if rel and p.is_file() and str(rel).startswith(f'render_flexplot_{n}/') else None
    ck.put(f'{c}.figure', all(v == figure for v in sizes.values()) and bool(sizes), sizes, f'{figure[0]} x {figure[1]} px PNG per drawing')
    av = {n: (ren.get(n) or {}).get('app_verify_flexplot') for n in names}
    ck.put(f'{c}.app_verify', all(v == [] for v in av.values()), av, 'render.verify_flexplot == [] for every drawing')


def _code_groups(d):
    rows = x15._fixture_rows(d); g = {}
    for r in rows:
        g.setdefault(r['code'], []).append(Fraction(r['y']))
    return g


def _flex207(A, d, refs, ck, view=None):
    """view = (folder, render record, figure size) of the A3 route (x16gui); default: the A1 evidence in raw/."""
    c = 'ATA-207'; names = ('hist', 'means', 'box')
    if view is None:
        raw = d / 'raw'
        if not (raw / 'render.json').is_file():
            return _all_missing(ck, c, 'render.json not returned')
        ren, fig = A.load(raw / 'render.json'), FIGURE_PX
    else:
        raw, ren, fig = view
    _runtime(A, d, ck, f'{c}.runtime', ren, names)
    _common(A, d, ck, c, ren, names, raw, fig)
    rows = x15._fixture_rows(d); groups = _code_groups(d)
    vs = sorted(Fraction(r['v']) for r in rows)
    # --- histogram: data file, bins on flexplot's own edges (right-closed, first bin closed: R / ggplot2 closed = "right")
    try:
        fr = _flex_rows(raw / 'flex_data_hist.csv')
        ok = [list(r) for r in fr[:1]] == [['sx_x']] and sorted(Fraction(r['sx_x']) for r in fr) == vs
    except (OSError, ValueError, ZeroDivisionError):
        ok = False
    ck.put(f'{c}.data.hist', ok, 'flexplot_data.csv sx_x', 'exactly the fixture values of v (all 15 rows, no cap)')
    try:
        bins = _layer(A.load(raw / 'drawn_flexplot_hist.json'), 'StatBin')
        b = bins[0] if len(bins) == 1 else {}
        lo, hi, cnt = b.get('xmin') or [], b.get('xmax') or [], b.get('count') or []
        probs = []
        if not (lo and len(lo) == len(hi) == len(cnt) and all(_num(x) for x in lo + hi + cnt)):
            probs.append('no complete bin record')
        else:
            if any(hi[i] != lo[i + 1] for i in range(len(lo) - 1)):
                probs.append('bins are not contiguous')
            e = [Fraction(x) for x in lo] + [Fraction(hi[-1])]
            if vs[0] < e[0] or vs[-1] > e[-1]:
                probs.append('bins do not cover every value')
            want = [sum(1 for v in vs if (e[i] <= v if i == 0 else e[i] < v) and v <= e[i + 1]) for i in range(len(lo))]
            if [int(x) for x in cnt] != want or any(int(x) != x for x in cnt):
                probs.append(f'counts {cnt} differ from the right-closed counts {want} on the drawn edges')
        ck.put(f'{c}.hist.bins', not probs, probs or {'edges': lo + hi[-1:], 'counts': cnt}, 'right-closed counts of the fixture on flexplot\'s own edges; total 15')
    except (OSError, ValueError) as e:
        ck.put(f'{c}.hist.bins', False, detail=f'{type(e).__name__}: {e}')
    # --- categorical routes: labels <-> codes, raw points, median / quartiles
    for n in ('means', 'box'):
        try:
            fr = _flex_rows(raw / f'flex_data_{n}.csv')
            lab = {}
            for r in fr:
                lab.setdefault(r['sx_x'], []).append(Fraction(r['sx_y']))
            code_of = {}
            for L, ys in lab.items():
                hit = [k for k, v in groups.items() if sorted(v) == sorted(ys)]
                if len(hit) == 1:
                    code_of[L] = hit[0]
            ok = sorted(list(fr[0])) == ['sx_x', 'sx_y'] and len(lab) == 3 and len(code_of) == 3 and len(set(code_of.values())) == 3
        except (OSError, ValueError, KeyError, IndexError, ZeroDivisionError):
            ok, code_of = False, {}
        ck.put(f'{c}.data.{n}', ok, {L: k for L, k in code_of.items()}, 'three distinct labels, each exactly the y values of one code (codes 1 and 2 never pooled)')
        if not ok:
            ck.put(f'{c}.{n}.points', False, detail='data file not verified'); ck.put(f'{c}.{n}.summary', False, detail='data file not verified')
            continue
        dr = A.load(raw / f'drawn_flexplot_{n}.json'); xl = dr.get('x_levels') or []
        probs = []
        if not (isinstance(xl, list) and sorted(xl) == sorted(code_of)):
            probs.append(f'the category axis {xl} does not hold exactly the three labels')
            pos = {}
        else:
            pos = {i + 1: code_of[L] for i, L in enumerate(xl)}
        pts = _layer(dr, 'StatIdentity', 'GeomPoint')
        if len(pts) != 1:
            probs.append(f'{len(pts)} raw point layers')
        elif pos:
            gx, gy = pts[0].get('x') or [], pts[0].get('y') or []
            if len(gx) != len(gy) or not all(_num(v) for v in gx + gy) or any(abs(x - round(x)) >= 0.5 for x in gx):
                probs.append('a raw point is missing, not finite or outside its category column')
            else:
                got = sorted((round(x), y) for x, y in zip(gx, gy))
                want = sorted((k, float(y)) for k, code in pos.items() for y in groups[code])
                if len(got) != len(want) or any(a[0] != b[0] or not _close(a[1], b[1], 1e-12) for a, b in zip(got, want)):
                    probs.append('the raw points are not exactly the fixture rows of each category')
        ck.put(f'{c}.{n}.points', not probs, probs or 'every raw point at its category column equals a fixture row', 'fixture rows per code')
        probs = []
        lays = _layer(dr, 'StatSummary')
        if len(lays) < 1 or not pos:
            probs.append('no summary layer' if pos else 'category axis not verified')
        for L in (lays if pos else []):
            xs, ys, lo, hi = (L.get(k) or [] for k in ('x', 'y', 'ymin', 'ymax'))
            if sorted(xs) != [1, 2, 3] or not (len(xs) == len(ys) == len(lo) == len(hi)):
                probs.append(f'summary at positions {xs}'); continue
            for x, y, a, b in zip(xs, ys, lo, hi):
                v = groups[pos[int(x)]]
                want = (float(_q7(v, Fraction(1, 2))), float(_q7(v, Fraction(1, 4))), float(_q7(v, Fraction(3, 4))))
                if not (_close(y, want[0]) and _close(a, want[1]) and _close(b, want[2])):
                    probs.append(f'position {x} (code {pos[int(x)]}): drawn {y}, {a}, {b} vs median / quartiles {want}')
        ck.put(f'{c}.{n}.summary', not probs and len(lays) >= 1, probs or f'{len(lays)} summary layers: median, first and third quartile (type 7) of each code',
               'exact type-7 quantiles of the fixture per code')


def _ols(d):
    return x15._ols(d)


def _flex208(A, d, refs, ck, view=None):
    """view = (folder, render record, figure size, stored result) of the A3 route (x16gui; no other-version request
    there); default: the A1 evidence in raw/."""
    c = 'ATA-208'
    if view is None:
        raw = d / 'raw'
        if not ((raw / 'render.json').is_file() and (raw / 'result.json').is_file()):
            return _all_missing(ck, c, 'render.json / result.json not returned')
        ren = A.load(raw / 'render.json'); r = A.load(raw / 'result.json'); fig = FIGURE_PX
    else:
        raw, ren, fig, r = view
    _runtime(A, d, ck, f'{c}.runtime', ren, ('scatter',), extra=[((r.get('engine') or {}).get('packages'), (r.get('engine') or {}).get('version'))])
    _common(A, d, ck, c, ren, ('scatter',), raw, fig)
    rows = x15._fixture_rows(d); want_pts = sorted((Fraction(q['x']), Fraction(q['y'])) for q in rows)
    try:
        fr = _flex_rows(raw / 'flex_data_scatter.csv')
        ok = sorted(list(fr[0])) == ['sx_x', 'sx_y'] and sorted((Fraction(q['sx_x']), Fraction(q['sx_y'])) for q in fr) == want_pts
    except (OSError, ValueError, KeyError, IndexError, ZeroDivisionError):
        ok = False
    ck.put(f'{c}.data.scatter', ok, 'flexplot_data.csv (sx_x, sx_y)', 'exactly the 40 fixture rows (x, y)')
    dr = A.load(raw / 'drawn_flexplot_scatter.json') if (raw / 'drawn_flexplot_scatter.json').is_file() else {}
    pts = _layer(dr, 'StatIdentity', 'GeomPoint'); probs = []
    if len(pts) != 1:
        probs.append(f'{len(pts)} raw point layers')
    else:
        got = sorted(zip(pts[0].get('x') or [], pts[0].get('y') or []))
        if len(got) != len(want_pts) or not all(_close(a[0], float(b[0]), 1e-12) and _close(a[1], float(b[1]), 1e-12) for a, b in zip(got, want_pts)):
            probs.append('the drawn points are not exactly the fixture rows')
    ck.put(f'{c}.scatter.points', not probs, probs or '40 drawn points = fixture rows', 'fixture rows')
    o = _ols(d); qt = float(x15._ref(refs, 'ATA-204', 'lm.qt')[0]); probs = []
    sm = _layer(dr, 'StatSmooth')
    if len(sm) != 1:
        probs.append(f'{len(sm)} smooth layers')
    else:
        xs, ys, lo, hi = (sm[0].get(k) or [] for k in ('x', 'y', 'ymin', 'ymax'))
        if not (len(xs) == len(ys) == len(lo) == len(hi) >= 20) or not all(_num(v) for v in xs + ys + lo + hi):
            probs.append('the line / band record is incomplete')
        else:
            if not (abs(min(xs) - float(o['xmin'])) <= 1e-12 and abs(max(xs) - float(o['xmax'])) <= 1e-12):
                probs.append(f'the line spans {min(xs)} .. {max(xs)}, not the observed x range')
            for x, y, a, b in zip(xs, ys, lo, hi):
                f, l, h = x15._band(o, qt, x)
                if not (_close(y, f) and _close(a, l) and _close(b, h)):
                    probs.append(f'x = {x!r}: drawn {y!r} [{a!r}, {b!r}] vs exact OLS {f!r} [{l!r}, {h!r}]'); break
    ck.put(f'{c}.scatter.line', not probs, probs or 'flexplot\'s lm line and 95% band equal exact OLS of the fixture',
           f'exact OLS, qt(0.975, 38) = X15:lm.qt')
    fit = ren.get('fitted')
    if not isinstance(fit, dict):
        for k in ('fitted.line_band', 'fitted.every_class', 'fitted.ggplot2_control'):
            ck.missing(f'{c}.{k}', 'fitted-route refusals not returned')
    else:
        def refused(t, x):
            return isinstance(x, dict) and x.get('refused') is True and t in FITTED_REFUSAL and \
                str(x.get('message', '')).startswith(REFUSED_PREFIX.format(t) + FITTED_REFUSAL[t])
        lb = fit.get('fitted_line_band') or []
        ck.put(f'{c}.fitted.line_band', len(lb) == 1 and refused('fitted_line_band', lb[0]), lb,
               REFUSED_PREFIX.format('fitted_line_band') + FITTED_REFUSAL['fitted_line_band'])
        allr = [(t, x) for t, v in fit.items() for x in (v if isinstance(v, list) else [v])]
        ck.put(f'{c}.fitted.every_class', bool(allr) and all(refused(t, x) for t, x in allr),
               {t: [str(x.get('message'))[:120] if isinstance(x, dict) else x for x in (v if isinstance(v, list) else [v])] for t, v in fit.items()},
               'every fitted payload of the stored lm: flexplot refused with the declared reason of its class')
        ck.put(f'{c}.fitted.ggplot2_control', bool(allr) and all(isinstance(x, dict) and x.get('ggplot2') == 'ggplot2' for _, x in allr),
               {t: [x.get('ggplot2') if isinstance(x, dict) else x for x in (v if isinstance(v, list) else [v])] for t, v in fit.items()},
               'control: the same fitted payloads are drawable by ggplot2 (the refusal is flexplot-specific)')
    if view is not None:
        return
    ov = ren.get('other_version') or {}
    ck.put(f'{c}.other_version', ov.get('refused') is True and str(ov.get('message', '')).startswith(OTHER_VERSION_PREFIX), ov, OTHER_VERSION_PREFIX)


def _status(v, st, word=None):
    v = v if isinstance(v, dict) else {}
    ok = v.get('status') == st and v.get('ok') is (st == 'verified')
    if st == 'verified':
        return ok and v.get('problems') == [] and len(v.get('checked') or []) == 5
    return ok and bool(v.get('problems')) and (word is None or any(word in str(p) for p in v.get('problems')))


def _binding209(A, d, refs, ck):
    c = 'ATA-209'; raw = d / 'raw'
    if not ((raw / 'binding.json').is_file() and (raw / 'result.json').is_file()):
        return _all_missing(ck, c, 'binding evidence incomplete')
    b = A.load(raw / 'binding.json'); r = A.load(raw / 'result.json')
    lock = x15._lock_problems(A, (r.get('engine') or {}).get('packages'), (r.get('engine') or {}).get('version'), d)
    ck.put(f'{c}.runtime', not lock, lock or 'run runtime pins', 'run runtime pins')
    rule = {'verified': ('verified', None), 'missing_script_hash': ('unverifiable', 'script'),
            'missing_script_hash_with_binding': ('unverifiable', 'script'), 'absent_script_hash': ('unverifiable', 'script'),
            'empty_script_hash': ('unverifiable', 'script'), 'changed_script': ('mismatch', 'script'),
            'changed_script_hash': ('mismatch', 'script'), 'incomplete_binding': ('unverifiable', 'binding')}
    for k, (st, word) in rule.items():
        v = b.get(k) or {}
        ck.put(f'{c}.{k}', _status(v, st, word), {kk: v.get(kk) for kk in ('status', 'problems')},
               {'status': st, **({'problem_mentions': word} if word else {'checked': 5})})
    s = b.get('studio_missing_script') or {}
    ck.put(f'{c}.studio_refuses', s.get('refused') is True and s.get('type') == 'PayloadError' and 'failed verification and is not drawn'
           in str(s.get('message')), s, 'PayloadError: ... failed verification and is not drawn')
    h = b.get('missing_script_loads') or {}
    ck.put(f'{c}.result_still_loads', h.get('loaded') is True and h.get('status') == 'unverifiable', h,
           'the result without a script fingerprint loads and round-trips unchanged, and stays unverifiable')
    bd = b.get('binding') or {}; v = r.get('values') or {}; prov = v.get('analysis_provenance') or {}
    rows_fp = (v.get('sample_flow') or {}).get('row_positions_sha256') or (v.get('identity') or {}).get('rows')
    want = {'binding_schema': 1, 'result_id': r.get('id'), 'result_kind': 'lm', 'rows': rows_fp,
            'content_id': prov.get('content_id'), 'view_id': prov.get('view_id'), 'identity_schema': 4,
            'script_sha256': hashlib.sha256((r.get('script') or '').encode('utf-8')).hexdigest(), 'n_used': 40}
    ok = all(bd.get(k) == w for k, w in want.items()) and bool(rows_fp) and prov.get('script_sha256') == want['script_sha256'] and \
        (bd.get('fit_identity') or {}).get('n') == 40 and x15._sha_file(raw / 'executed.R') == want['script_sha256'] and \
        set(bd) == set(want) | {'fit_identity'}
    ck.put(f'{c}.binding_record', ok, bd, {**want, 'script_sha256': 'SHA-256 of the returned script'})


EVALUATORS = {'ATA-207': _flex207, 'ATA-208': _flex208, 'ATA-209': _binding209}
R_CASES = tuple(IDS)


def evaluate(c, d, case, refs, worker_sha=None, module_root=None, process_required=True):
    """A1 evaluation of one ATA-CONTRACT-1.6.0 case from its returned raw evidence."""
    from controller import adapter as A
    from controller import x14
    d = Path(d)
    f = A.process_failure(d, 'worker', process_required); A.require(f is None, f)
    A.require(A.load(d / 'raw/worker_status.json')['status'] == 'COMPLETED', 'worker incomplete')
    cfg = A.load(d / 'raw/configuration.json'); env = A.load(d / 'raw/environment.json'); dec = case['configuration']
    A.require(cfg['case'] == c and cfg['dataset_sha256'] == case['dataset_sha256'] == A.sha(d / 'input.csv'), 'fixture identity mismatch')
    A.require(cfg.get('kind') == dec['kind'] and cfg.get('measures') == dec['measures'], 'case configuration is not the declared request')
    for k, v in dec.get('fields', {}).items():
        A.require(cfg.get(k) == v, f'case configuration field {k} is not the declared request')
    x14._env_checks(A, d, env, worker_sha, module_root)
    A.require(env['worker_script_sha256'] == A.WORKER_R_PIN, 'R worker script differs from the pinned source')
    ck = _Checks(c)
    EVALUATORS[c](A, d, refs, ck)
    recs = ck.records(); A.dump(d / 'contract_checks.json', recs)
    n = {v: sum(r['verdict'] == v for r in recs) for v in ('PASS', 'FAIL', 'MISSING')}
    cs = {'contract': VERSION, 'checks': len(recs), 'pass': n['PASS'], 'fail': n['FAIL'], 'missing': n['MISSING'], 'decision_pending': 0}
    status = 'FAIL' if n['FAIL'] else 'INCOMPLETE' if n['MISSING'] else 'CONTRACT_PASS'
    return {'case_id': c, 'status': status, 'n_used': None, 'anchors': 0, 'passed': 0, 'messages': [], 'unexpected_r_output': [],
            'contract': cs, 'decisions_pending': []}, []
