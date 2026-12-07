"""ATA-CONTRACT-1.6.0 A3: the C + D cases through their real pages (adapter 0.6.0, --ata-gui seam, worker/gui_worker.py).

Adapter 0.5.0 scored ATA-201 ... ATA-206 on A1 only. 0.6.0 adds an A3 route for every case whose page can be driven
unattended (IDS below); Automated Model Discovery (ATA-206) stays A1 only (its page runs a background search with its own
queue / resume machinery that the seam does not drive yet; documented coverage gap).

  ATA-201  Statistical Screening page: the four adjustment runs entered into the page's own form (outcome, ordered
           predictors, reference category in the plan table, adjustment), Preview, Confirm, Run. Scored: the declared
           form, family / hypothesis ids, n, p, adjusted p (X15 references), exact p.adjust of the page's own p, the
           refused constant, what the results table DISPLAYS (each shown p within half a unit of its last digit), and
           parity with the A1 records of the same run.
  ATA-202  Guided Assistant page: the eight declared paths clicked into the question boxes as the page shows them;
           displayed heading, recommendation cards / Open buttons (targets) vs the declared c07-2 outcomes; parity with A1.
  ATA-203  Visualization Studio raw mode: means and histogram, ggplot2 and base R, through the page's controls and
           Generate; the page's own drawings checked tuple-wise against the same independent values as A1.
  ATA-204  lm fitted through the Analysis Builder page, opened in the Studio result mode: band drawn by ggplot2 and
           base R vs exact OLS.
  ATA-205  a stored result whose plot data are bound to other rows: the Studio refuses it (nothing drawn); an untampered
           control is drawn.
  ATA-207  flexplot raw routes drawn by the Studio page (same checks as A1 on the page's own drawings and data files).
  ATA-208  flexplot scatter drawn by the page; for every fitted panel of the stored lm the page offers flexplot DISABLED
           with the class reason and ggplot2 enabled.
  ATA-209  a stored result without a script fingerprint: the Studio refuses it (EXT-A4-07 reopened); control drawn.

Checks are predeclared in reference/contracts/ATA_Contract_v1_6_0_gui.csv. Verdicts PASS | FAIL | MISSING; status
GUI_PASS | FAIL | INCOMPLETE. GUI drawings are made at the Studio preview resolution (110 dpi): 4 x 3 in -> 440 x 330 px.
"""
import csv
import math
from fractions import Fraction
from pathlib import Path

from controller import contract, x15, x16

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = x16.CONTRACT_GUI
IDS = ('ATA-201', 'ATA-202', 'ATA-203', 'ATA-204', 'ATA-205', 'ATA-207', 'ATA-208', 'ATA-209')
GUI_FIGURE_PX = [440, 330]
ENGINE_LABEL = {'ggplot2': 'ggplot2', 'base': 'Base R graphics', 'flexplot': 'flexplot'}
HEADING = {'unsupported': 'Not supported by the guided rules', 'clarify': 'Clarification needed'}


def load_contract():
    with open(CONTRACT, newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    ids = [(r['case_id'], r['check_id']) for r in rows]
    if len(ids) != len(set(ids)) or {r['case_id'] for r in rows} != set(IDS):
        raise contract.ContractError('duplicate, undeclared or uncovered 1.6.0 GUI contract check')
    return rows


class _GuiChecks(x15._Checks):
    """Check ids of the shared A1 evaluators ('ATA-207.hist.bins') are recorded as their A3 ids ('ATA-207.gui.hist.bins')."""
    def _id(self, cid):
        return cid if '.gui.' in cid else cid.replace(self.case + '.', self.case + '.gui.', 1)

    def put(self, cid, ok, observed=None, expected=None, *, detail=''):
        super().put(self._id(cid), ok, observed, expected, detail=detail)

    def missing(self, cid, why):
        super().missing(self._id(cid), why)

    def records(self):
        rows = [r for r in load_contract() if r['case_id'] == self.case]
        extra = sorted(set(self.got) - {r['check_id'] for r in rows})
        if extra:
            raise contract.ContractError(f'{self.case}: undeclared GUI checks evaluated: {extra}')
        return [{'case_id': self.case, 'check_id': r['check_id'], 'oracle': r['oracle'], 'policy': r['policy'], 'contract': x16.VERSION,
                 **(self.got.get(r['check_id']) or {'verdict': 'MISSING', 'detail': 'no evidence for this check'})} for r in rows]


def _half_unit(shown, value):
    """True when the displayed text is `value` rounded to the shown digits (within half a unit of the last digit)."""
    try:
        t = shown.strip(); v = float(t)
    except (AttributeError, ValueError):
        return False
    if 'e' in t.lower():
        mant, ex = t.lower().split('e'); dec = len(mant.split('.')[1]) if '.' in mant else 0
        unit = 10.0 ** (int(ex) - dec)
    else:
        dec = len(t.split('.')[1]) if '.' in t else 0
        unit = 10.0 ** (-dec)
    return type(value) in (int, float) and abs(v - value) <= unit / 2 * (1 + 1e-9)


def _studio_display(ck, c, draws, names):
    bad = []
    for r in draws:
        if r.get('name') not in names:
            continue
        ch = (r.get('choice') or {}).get('engine')
        if not r.get('drawn') or ch != r.get('requested'):
            bad.append(f'{r.get("name")}: not drawn with the requested renderer ({ch!r} vs {r.get("requested")!r})'); continue
        if not str(r.get('status', '')).startswith('Drawn. Payload ' + str(r.get('payload_id'))[:12]):
            bad.append(f'{r.get("name")}: status {str(r.get("status"))[:80]!r}')
        if not str(r.get('caption', '')).startswith(ENGINE_LABEL.get(ch, '?') + ' — ') or 'CHECK FAILED' in str(r.get('caption')):
            bad.append(f'{r.get("name")}: caption {str(r.get("caption"))[:80]!r}')
        if r.get('problems') != []:
            bad.append(f'{r.get("name")}: the page\'s own layer check reports {r.get("problems")}')
    ck.put(f'{c}.gui.display', not bad and any(r.get('name') in names for r in draws), bad or 'every drawing: requested renderer, '
           '"Drawn. Payload <id>" status, caption without CHECK FAILED, page layer check []', 'displayed as drawn and verified')


def _draw(draws, name, engine=None):
    hit = [r for r in draws if r.get('name') == name and (engine is None or r.get('requested') == engine)]
    return hit[0] if len(hit) == 1 else None


# ---- per case ---------------------------------------------------------------------------------------------------------------
def _g201(A, d, g, rec, refs, ck):
    c = 'ATA-201'; runs = rec.get('screening') or {}
    if set(runs) != set(x15.METHODS):
        for r in load_contract():
            if r['case_id'] == c:
                ck.missing(r['check_id'], 'the four screening runs were not returned')
        return
    decl = {'outcome': 'y', 'predictors': ['x1', 'x2', 'x3', 'g', 'const'], 'references': {'g': 'ctl'}}
    ck.put(f'{c}.gui.form', all(runs[m].get('form') == {**decl, 'adjust': m} for m in x15.METHODS),
           {m: runs[m].get('form') for m in x15.METHODS}, 'declared outcome, ordered predictors, reference ctl, the run\'s adjustment')
    sc = {m: ((runs[m].get('result') or {}).get('values') or {}).get('screening') or {} for m in x15.METHODS}
    hyp = {m: {h.get('predictor'): h for h in sc[m].get('hypotheses') or []} for m in x15.METHODS}
    fid = {m: (sc[m].get('family') or {}).get('id') for m in x15.METHODS}
    ck.put(f'{c}.gui.family_id', all(fid[m] == x15._ref(refs, c, f'scr.fid.{m}')[0] for m in x15.METHODS), fid, 'X15:scr.fid.<method>')
    want = [x15._ref(refs, c, f'scr.hid.{p}')[0] for p in x15.PRED + ('const',)]
    got = {m: [h.get('hypothesis_id') for h in sc[m].get('hypotheses') or []] for m in x15.METHODS}
    ck.put(f'{c}.gui.hypothesis_ids', all(v == want for v in got.values()), got, want)
    res = [x15._close((hyp[m].get(p) or {}).get('n'), refs, c, f'scr.n.{p}') for m in x15.METHODS for p in x15.PRED]
    ck.put(f'{c}.gui.n', *x15._all(res)[:1], detail=x15._all(res)[1])
    res = [x15._close((hyp[m].get(p) or {}).get('p'), refs, c, f'scr.p.{p}') for m in x15.METHODS for p in x15.PRED]
    ck.put(f'{c}.gui.p', *x15._all(res)[:1], detail=x15._all(res)[1])
    res = [x15._close((hyp[m].get(p) or {}).get('p_adj'), refs, c, f'scr.padj.{m}.{p}') for m in x15.METHODS for p in x15.PRED]
    ck.put(f'{c}.gui.p_adj', *x15._all(res)[:1], detail=x15._all(res)[1])
    errs = []
    for m in x15.METHODS:
        hs = [hyp[m].get(p) or {} for p in x15.PRED]
        try:
            ex = x15.padj_exact([h['p'] for h in hs], 4, m, [h['key'] for h in hs])
            errs += [abs(h['p_adj'] - float(e)) / max(float(e), 1e-300) for h, e in zip(hs, ex)]
        except (KeyError, TypeError, ZeroDivisionError):
            errs.append(math.inf)
    ck.put(f'{c}.gui.arith', bool(errs) and max(errs) <= x15.TOL_ADJ, f'max relative error {max(errs or [math.inf]):.3g}', f'<= {x15.TOL_ADJ:g}')
    cs = [hyp[m].get('const') or {} for m in x15.METHODS]
    ck.put(f'{c}.gui.refused_const', all(h.get('status') == 'refused' and h.get('p') is None and h.get('p_adj') is None for h in cs),
           [(h.get('status'), h.get('failure')) for h in cs], 'refused, no p, no adjusted p')
    bad = []
    for m in x15.METHODS:
        head = runs[m].get('table_header') or []; rows = runs[m].get('table') or []
        try:
            col = {k: head.index(k) for k in ('Predictor', 'Status', 'n', 'p', 'Adjusted p')}
        except ValueError:
            bad.append(f'{m}: results table header {head}'); continue
        if [r[col['Predictor']] for r in rows] != list(x15.PRED) + ['const']:
            bad.append(f'{m}: predictor rows {[r[col["Predictor"]] for r in rows]}'); continue
        for r in rows:
            p = r[col['Predictor']]; h = hyp[m].get(p) or {}
            if p == 'const':
                if not (r[col['Status']].startswith('refused') and r[col['p']] == '—' and r[col['Adjusted p']] == '—'):
                    bad.append(f'{m} const: {r}')
                continue
            if r[col['Status']] != 'valid' or r[col['n']] != str(int(float(x15._ref(refs, c, f'scr.n.{p}')[0]))):
                bad.append(f'{m} {p}: status / n shown {r[col["Status"]]!r} {r[col["n"]]!r}')
            for k, ref in (('p', f'scr.p.{p}'), ('Adjusted p', f'scr.padj.{m}.{p}')):
                if not (_half_unit(r[col[k]], float(x15._ref(refs, c, ref)[0])) and _half_unit(r[col[k]], h.get('p' if k == 'p' else 'p_adj'))):
                    bad.append(f'{m} {p}: {k} shown {r[col[k]]!r}')
        if not runs[m].get('send_enabled'):
            bad.append(f'{m}: the consistent record cannot be sent to Discovery')
    ck.put(f'{c}.gui.display', not bad, bad[:6] or 'rows x1, x2, x3, g, const; status, n, p and adjusted p as shown agree with the references',
           'displayed values within half a unit of the last shown digit')
    par = []
    for m in x15.METHODS:
        f = d / f'raw/screening_{m}.json'
        if not f.is_file():
            par.append(f'{m}: no A1 record'); continue
        a1 = ((A.load(f).get('values') or {}).get('screening') or {})
        keys = ('predictor', 'hypothesis_id', 'status', 'n', 'n_missing', 'effect', 'statistic', 'df1', 'df2', 'p', 'log_p', 'p_adj', 'log_p_adj')
        if [{k: h.get(k) for k in keys} for h in a1.get('hypotheses') or []] != [{k: h.get(k) for k in keys} for h in sc[m].get('hypotheses') or []] \
                or (a1.get('family') or {}).get('id') != fid[m]:
            par.append(f'{m}: the page result differs from the A1 result')
    ck.put(f'{c}.gui.parity', not par, par or 'identical hypotheses (ids, n, statistics, p, adjusted p) and family ids', 'A1 records of this run')


def _g202(A, d, g, rec, refs, ck):
    c = 'ATA-202'; paths = {p.get('path_id'): p for p in rec.get('assistant') or []}
    for pid, (st, keys, reason) in x15.ASSISTANT_PATHS.items():
        p = paths.get(pid)
        if p is None:
            ck.missing(f'{c}.gui.path.{pid}', 'path not returned'); continue
        got = [[b.get('page'), b.get('key'), b.get('estimator')] for b in p.get('open_buttons') or []]
        head = str(p.get('status_heading', ''))
        ok = (p.get('advice') or {}).get('status') == st and got == keys and len(p.get('cards') or []) == len(keys) and \
            str((p.get('advice') or {}).get('reason', '')).startswith(reason) and p.get('status_visible') is True and \
            (head == f'<b>{HEADING[st]}</b>' if st in HEADING else head.startswith('<b>') and len(head) > 7)
        ck.put(f'{c}.gui.path.{pid}', ok, {'status': (p.get('advice') or {}).get('status'), 'buttons': got, 'heading': head, 'cards': p.get('cards')},
               {'status': st, 'buttons': keys, 'reason_prefix': reason})
    p3 = paths.get('P03_ordinal_paired_two') or {}
    ck.put(f'{c}.gui.no_signed_rank', bool(p3) and not any('Wilcoxon' in t for t in p3.get('cards') or []) and
           'wilcoxon_paired' not in [b.get('key') for b in p3.get('open_buttons') or []], p3.get('cards'), 'no Wilcoxon signed-rank card for an ordinal paired outcome')
    f = d / 'raw/assistant.json'; par = []
    a1 = {x.get('path_id'): x for x in (A.load(f).get('paths') or [])} if f.is_file() else {}
    for pid, p in paths.items():
        x = a1.get(pid) or {}
        if (x.get('status'), [[t.get('page'), t.get('key'), t.get('estimator')] for t in x.get('recommended') or []], x.get('reason')) != \
                ((p.get('advice') or {}).get('status'), [[b.get('page'), b.get('key'), b.get('estimator')] for b in p.get('open_buttons') or []], (p.get('advice') or {}).get('reason')):
            par.append(pid)
    ck.put(f'{c}.gui.parity', bool(a1) and len(paths) == 8 and not par, par or 'every path: the page advice equals the A1 record', 'A1 assistant.json')


def _g203(A, d, g, rec, refs, ck):
    c = 'ATA-203'; draws = rec.get('draws') or []
    rows = x15._fixture_rows(d); want_means, want_int, want_pts = [], [], []
    for code in (1, 2, 3):
        m, lo, hi = (float(x15._ref(refs, c, f'studio.{k}.{code}')[0]) for k in ('mean', 'lo', 'hi'))
        want_means.append((float(code), m)); want_int.append((float(code), lo, hi))
        want_pts += [(float(code), float(r['y'])) for r in rows if r['code'] == str(code)]
    want_bins = [(float(i - 1), float(i), float(int(x15._ref(refs, c, f'studio.bin.{i}')[0]))) for i in range(1, 5)]
    for eng in ('ggplot2', 'base'):
        f = g / f'drawn_{eng}_means.json'
        if not f.is_file():
            ck.missing(f'{c}.gui.drawn.{eng}.means', 'not drawn')
        else:
            dm = A.load(f); probs = []
            for lay, part, cols, want in (('means', 'main', ('x', 'y'), want_means), ('means', 'interval', ('x', 'ymin', 'ymax'), want_int)):
                p = x15.same_multiset(x15.drawn_tuples(dm, lay, part, cols), want, rel=x15.TOL_DRAWN)
                probs += [f'{lay}/{part}: {p}'] if p else []
            pts = x15.drawn_tuples(dm, 'points', 'main', ('x', 'y'))
            p = 'not drawn' if pts is None else x15.same_multiset([(float(round(x)), y) for x, y in pts if type(x) in (int, float)], want_pts, rel=x15.TOL_DRAWN)
            probs += [f'points: {p}'] if p else []
            ck.put(f'{c}.gui.drawn.{eng}.means', not probs, probs or 'means, intervals, raw points as drawn by the page', 'independent values (X15 + fixture)')
        f = g / f'drawn_{eng}_hist.json'
        if not f.is_file():
            ck.missing(f'{c}.gui.drawn.{eng}.hist', 'not drawn')
        else:
            p = x15.same_multiset(x15.drawn_tuples(A.load(f), 'bins', 'main', ('xmin', 'xmax', 'ymax' if eng == 'ggplot2' else 'y')), want_bins, rel=0.0)
            ck.put(f'{c}.gui.drawn.{eng}.hist', not p, p or 'bins as drawn by the page', want_bins)
    a1 = {n: A.load(d / f'raw/payload_{n}.json').get('payload_id') if (d / f'raw/payload_{n}.json').is_file() else None for n in ('means', 'hist')}
    got = {n: sorted({r.get('payload_id') for r in draws if r.get('name') == n}, key=str) for n in ('means', 'hist')}
    ck.put(f'{c}.gui.payload_identity', all(got[n] == [a1[n]] and a1[n] for n in a1), got, a1)
    _studio_display(ck, c, draws, ('means', 'hist'))
    sizes = [x15.png_size(g / str(r.get('file'))) if r.get('file') and (g / str(r.get('file'))).is_file() else None for r in draws]
    ck.put(f'{c}.gui.figure', len(sizes) == 4 and all(s == GUI_FIGURE_PX for s in sizes), sizes, GUI_FIGURE_PX)
    ck.put(f'{c}.gui.app_verify', len(draws) == 4 and all(r.get('problems') == [] for r in draws), [r.get('problems') for r in draws], 'render.verify_layers == []')


def _band_checks(A, d, g, refs, ck, c, eng, name='band'):
    f = g / f'drawn_{eng}_{name}.json'; pf = g / f'payload_{name}.json'
    if not (f.is_file() and pf.is_file()):
        ck.missing(f'{c}.gui.drawn.{eng}', 'not drawn'); return
    o = x15._ols(d); qt = float(x15._ref(refs, 'ATA-204', 'lm.qt')[0])
    lr = A.load(pf).get('layer_rows') or {}; bx = (lr.get('band') or {}).get('x') or []
    dr = A.load(f); probs = []
    if len(bx) < 20 or not (abs(min(bx) - float(o['xmin'])) <= 1e-12 and abs(max(bx) - float(o['xmax'])) <= 1e-12):
        probs.append('the drawn grid does not span the observed x range with >= 20 points')
    want_line = [(x, x15._band(o, qt, x)[0]) for x in bx]; want_rib = [(x, *x15._band(o, qt, x)[1:]) for x in bx]
    p = x15.same_multiset(x15.drawn_tuples(dr, 'fit', 'main', ('x', 'y')), want_line, rel=x15.TOL_DRAWN); probs += [f'fit: {p}'] if p else []
    p = x15.same_multiset(x15.drawn_tuples(dr, 'band', 'main', ('x', 'ymin', 'ymax')), want_rib, rel=x15.TOL_DRAWN); probs += [f'band: {p}'] if p else []
    ck.put(f'{c}.gui.drawn.{eng}', not probs, probs or 'the page\'s drawing of the stored band equals exact OLS', 'exact OLS, X15:lm.qt')


def _lm_fit(A, g, refs, ck, c):
    f = g / 'gui_result.json'
    if not f.is_file():
        ck.missing(f'{c}.gui.fit', 'the page result was not returned'); return None
    r = A.load(f)
    try:
        b = {x['term']: x['estimate'] for x in A.rows(r, 'Coefficients')}
        ok, why = x15._all([x15._close(b.get('(Intercept)'), refs, 'ATA-204', 'lm.b0'), x15._close(b.get('x'), refs, 'ATA-204', 'lm.b1')])
    except ValueError as e:
        ok, why, b = False, str(e), None
    ck.put(f'{c}.gui.fit', ok and r.get('kind') == 'lm' and r.get('n_used') == 40, b, 'X15:lm.b0 / lm.b1, n 40', detail=why)
    return r


def _g204(A, d, g, rec, refs, ck):
    c = 'ATA-204'; draws = rec.get('draws') or []
    _lm_fit(A, g, refs, ck, c)
    for eng in ('ggplot2', 'base'):
        _band_checks(A, d, g, refs, ck, c, eng)
    _studio_display(ck, c, draws, ('band',))
    ck.put(f'{c}.gui.app_verify', len(draws) == 2 and all(r.get('problems') == [] for r in draws), [r.get('problems') for r in draws], 'render.verify_layers == []')


def _refusal(ck, c, rec, word):
    draws = rec.get('draws') or []
    ctl = _draw(draws, 'control'); t = _draw(draws, 'tampered')
    ok = bool(ctl) and ctl.get('drawn') is True and ctl.get('problems') == [] and str(ctl.get('status', '')).startswith('Drawn. Payload')
    ck.put(f'{c}.gui.control', ok, ctl and {k: ctl.get(k) for k in ('status', 'problems')}, 'the untampered stored result is drawn and verified')
    ok = bool(t) and t.get('drawn') is False and str(t.get('status', '')).startswith('Not drawn:') and \
        'failed verification' in str(t.get('res_note', '')) and word in str(t.get('res_note', ''))
    ck.put(f'{c}.gui.studio_refuses', ok, t and {k: t.get(k) for k in ('drawn', 'status', 'res_note')},
           f'Not drawn; the result note states that its stored plot data failed verification ({word})')


def _g205(A, d, g, rec, refs, ck):
    _refusal(ck, 'ATA-205', rec, 'analysed rows')


def _g209(A, d, g, rec, refs, ck):
    _refusal(ck, 'ATA-209', rec, 'script')


def _view(A, g, rec, names):
    """The page's drawings in the shape of the A1 render record (x16 evaluators)."""
    ren = {'available': None}
    for n in names:
        r = _draw(rec.get('draws') or [], n, 'flexplot') or {}
        ren['available'] = ren['available'] or r.get('available')
        ren[n] = {'choice': r.get('choice'), 'payload_id': r.get('payload_id'), 'file': r.get('file'), 'versions': r.get('versions'),
                  'app_verify_flexplot': r.get('problems')}
    return ren


def _g207(A, d, g, rec, refs, ck):
    c = 'ATA-207'; names = ('hist', 'means', 'box')
    x16._flex207(A, d, refs, ck, view=(g, _view(A, g, rec, names), GUI_FIGURE_PX))
    _studio_display(ck, c, rec.get('draws') or [], names)
    ctl = _draw(rec.get('draws') or [], 'control')
    ck.put(f'{c}.gui.control', bool(ctl) and ctl.get('drawn') is True and ctl.get('problems') == [] and
           ((ctl.get('engine_items') or {}).get('ggplot2') or {}).get('enabled') is True, ctl and ctl.get('status'), 'ggplot2 control drawn')


def _g208(A, d, g, rec, refs, ck):
    c = 'ATA-208'; ren = _view(A, g, rec, ('scatter',))
    fit = {}
    for t, panels in (rec.get('fitted_panels') or {}).items():
        for items in panels:
            fx = items.get('flexplot') or {}; gg = items.get('ggplot2') or {}
            # the page's disabled flexplot item and its tooltip = engines.resolve's refusal without its first clause
            fit.setdefault(t, []).append({'refused': fx.get('enabled') is False, 'message': 'flexplot cannot draw this plot: ' + str(fx.get('tooltip')),
                                          'ggplot2': 'ggplot2' if gg.get('enabled') is True else 'refused'})
    ren['fitted'] = fit if rec.get('fitted_panels') is not None else None
    r = A.load(g / 'gui_result.json') if (g / 'gui_result.json').is_file() else {}
    x16._flex208(A, d, refs, ck, view=(g, ren, GUI_FIGURE_PX, r))
    _studio_display(ck, c, rec.get('draws') or [], ('scatter',))
    ctl = _draw(rec.get('draws') or [], 'control')
    ck.put(f'{c}.gui.control', bool(ctl) and ctl.get('drawn') is True and ctl.get('problems') == [], ctl and ctl.get('status'), 'ggplot2 control drawn')


EVALUATORS = {'ATA-201': _g201, 'ATA-202': _g202, 'ATA-203': _g203, 'ATA-204': _g204, 'ATA-205': _g205, 'ATA-207': _g207,
              'ATA-208': _g208, 'ATA-209': _g209}


def evaluate_gui(c, d, refs, worker_sha=None, module_root=None, process_required=True):
    """A3 evaluation of one ATA-2xx case from the --ata-gui evidence (gui/)."""
    from controller import adapter as A
    d = Path(d); g = d / 'gui'
    f = A.process_failure(d, 'gui', process_required); A.require(f is None, f)
    A.require(A.load(g / 'gui_status.json')['status'] == 'COMPLETED', 'GUI worker incomplete')
    env = A.load(g / 'gui_environment.json')
    A.require(env['dataset_sha256'] == A.sha(d / 'input.csv'), 'GUI run used another dataset')
    A.require(env['app_version'] == A.expected_app_version(d), 'application version mismatch (GUI)')
    A.require((env['frozen'] is False and worker_sha is None) or (env['frozen'] is True and env['executable_sha256'] == worker_sha), 'GUI worker mode/executable mismatch')
    if module_root is not None:
        A.require(env['source_module'].replace('\\', '/').casefold().startswith(module_root.replace('\\', '/').rstrip('/').casefold() + '/'),
                  'GUI run did not load the verified application module')
    run = A.load(d.parent.parent / 'run_manifest.json')
    A.require(env.get('gui_rscript_sha256') == run['rscript_sha256'], 'GUI session used another Rscript than the controller verified')
    A.require(env.get('settings_file') == 'settings.ini', 'GUI session did not use the isolated settings file')
    rec = A.load(g / 'gui_2xx.json'); A.require(rec.get('case') == c, 'GUI record is for another case')
    ck = _GuiChecks(c)
    EVALUATORS[c](A, d, g, rec, refs, ck)
    recs = ck.records(); A.dump(d / 'gui_checks.json', recs)
    n = {v: sum(r['verdict'] == v for r in recs) for v in ('PASS', 'FAIL', 'MISSING')}
    status = 'FAIL' if n['FAIL'] else 'INCOMPLETE' if n['MISSING'] else 'GUI_PASS'
    return {'status': status, 'platform': env['platform'], 'contract': {'contract': x16.VERSION, 'checks': len(recs), 'pass': n['PASS'],
                                                                         'fail': n['FAIL'], 'missing': n['MISSING']}}
