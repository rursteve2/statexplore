"""ATA-CONTRACT-1.7.0 (adapter 0.7.0): the Alpha.7 additions.

Additive: ATA-CONTRACT-1.6.0 (every 1.3 / 1.4.x / 1.5.0 / 1.6.0 case and file) is unchanged and scored as before. This
module adds four cases on pinned inputs (SHA-256 pinned in reference/x17/X17_Case_Map.csv and in the worker):

  ATA-210  EXT-A6-01 / decision 8, the Visualization Studio's saved plots. A1: the persistence layer: a project holding
           saved / favourite plot records and an lm result is saved and reopened; the records, the result and the payload
           ids rebuilt from the stored raw specification / stored result are unchanged and nothing is refitted (one fit
           in the whole case); the plot-metadata-only dirty state and prompt text. A3 (controller/x17gui.py): the real
           Save button click, Ctrl+Shift+S, Cancel, a blank name, the Favourite button, Ctrl+D, the prompt, and reopen in a
           NEW main window without refit.
  ATA-211  EXT-A3-03: the GENUINE alpha.3 ATA-108 robust result (archived by the accepted alpha.3 pilot bdf75a9c; no stored
           covariance) stays readable with its band WITHHELD (BAND-UNVERIFIED-NO-COVARIANCE), the line drawn from the
           stored values, its tables unchanged; the reviewer's edited bound 1048.38621272 and four other impossible edits
           are refused (verification problem + PayloadError); a fully consistent forgery is not refused but never drawn.
  ATA-212  EXT-A4-21: a rows plan (holdout, 4-fold CV, 3 bootstrap draws) over the 40 rows of the 1.5.0 lm fixture: the
           returned manifest is structurally verified here (complete roster, legal folds, exact integers); the
           application's own helper and verifiers accept it; the 8 adverse controls of the directive (inherited helper:
           extra / missing / empty / illegal partitions; new verifier: fold 0.9, fold False, row id 1.9, missing row id)
           are refused with their check ids, and each adverse input is checked to be the valid manifest with exactly
           the declared edit.
  ATA-213  EXT-A3-03 positive: a fresh lm_robust HC3 fit of the 1.5.0 lm fixture stores its covariance; its band is
           verified and drawn and equals the band computed here in exact rational arithmetic (HC3 sandwich of the
           fixture, X15:lm.qt quantile); an edit of the band is refused.

Every check id is predeclared in reference/contracts/ATA_Contract_v1_7_0.csv / _gui.csv (build_contract_x17.py).
Expected values: literal declarations (EXACT / INCLUDES), the frozen 1.5.0 reference X15:lm.qt, or SELF recomputations
from the pinned input (exact rational arithmetic). Nothing expected is taken from the application. Verdicts: PASS | FAIL |
MISSING (absent evidence: coverage gap, never a pass).
"""
import copy
import csv
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

from controller import contract, x15

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'ATA-CONTRACT-1.7.0'
IDS = ['ATA-210', 'ATA-211', 'ATA-212', 'ATA-213']
CONTRACT = ROOT / 'reference/contracts/ATA_Contract_v1_7_0.csv'
CONTRACT_GUI = ROOT / 'reference/contracts/ATA_Contract_v1_7_0_gui.csv'   # A3 checks of ATA-210 (controller/x17gui.py)
CASE_MAP = ROOT / 'reference/x17/X17_Case_Map.csv'
REF = ROOT / 'reference'
FILES = {'contract_x17_sha256': CONTRACT, 'contract_x17_gui_sha256': CONTRACT_GUI, 'x17_case_map_sha256': CASE_MAP}
BAND_UNVERIFIED = 'BAND-UNVERIFIED-NO-COVARIANCE'
BAND_EDITS = ('reviewer_lo_1048', 'hi_below_fit', 'one_bound_missing', 'nan_bound', 'widened_band')
SAVED = [('ata raw', 'raw', True), ('ata fit', 'result', False)]
RAW = {'plot_type': 'scatter', 'x': 'x', 'y': 'y'}
SPLIT = {'target': 'rows', 'modes': ['holdout', 'cv', 'bootstrap'], 'k': 4, 'repeats': 1, 'B': 3, 'seed': 20261208}
D8_SENTENCES = ("Only the Visualization Studio's plot list of this project changed (recent, favourite or saved plots).",
                'No data, model fit, sample or result changed.')
# declared refusals of the adverse partition controls: (policy, check ids); 'exact' = exactly these ids, 'includes' = at
# least these, and only ids from the allowed set (moving one row may also empty its old fold)
ADVERSE = {'helper.extra_rows': ('exact', ['id.unexpected'], None),
           'helper.missing_rows': ('exact', ['id.missing'], None),
           'helper.empty_train': ('exact', ['fold.empty_train'], None),
           'helper.empty_test': ('exact', ['fold.empty_test'], None),
           'helper.illegal_fold': ('includes', ['fold.illegal'], ['fold.illegal', 'fold.empty_test']),
           'verifier.fold_0.9': ('includes', ['fold.malformed'], ['fold.malformed', 'id.missing', 'fold.empty_test']),
           'verifier.fold_False': ('includes', ['fold.malformed'], ['fold.malformed', 'id.missing', 'fold.empty_test']),
           'verifier.row_id_1.9': ('includes', ['id.malformed', 'id.missing'], None),
           'verifier.row_id_missing': ('includes', ['id.malformed', 'id.missing'], None)}


def _csv(p):
    with open(p, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def fixture_path(rel):
    """Case inputs are named relative to reference/ (x15/fixtures/..., x17/fixtures/...)."""
    p = (REF / rel).resolve()
    if REF.resolve() not in p.parents:
        raise contract.ContractError('X17 fixture outside reference/: ' + rel)
    return p


def case_map():
    out = []
    for r in _csv(CASE_MAP):
        r = dict(r); r['configuration'] = json.loads(r['configuration_json']); out.append(r)
    if [r['case_id'] for r in out] != IDS:
        raise contract.ContractError('X17 case map inventory differs from the declared case list')
    for r in out:
        if hashlib.sha256(fixture_path(r['fixture']).read_bytes()).hexdigest() != r['dataset_sha256']:
            raise contract.ContractError('X17 fixture differs from its pinned SHA-256: ' + r['fixture'])
    return out


def load_contract(path=CONTRACT, ids=IDS):
    rows = _csv(path)
    keys = [(r['case_id'], r['check_id']) for r in rows]
    if len(keys) != len(set(keys)) or {r['case_id'] for r in rows} != set(ids):
        raise contract.ContractError('duplicate, undeclared or uncovered 1.7.0 contract check')
    return rows


class _Checks(x15._Checks):
    def records(self):
        rows = [r for r in load_contract() if r['case_id'] == self.case]
        extra = sorted(set(self.got) - {r['check_id'] for r in rows})
        if extra:
            raise contract.ContractError(f'{self.case}: undeclared checks evaluated: {extra}')
        return [{'case_id': self.case, 'check_id': r['check_id'], 'oracle': r['oracle'], 'policy': r['policy'], 'contract': VERSION,
                 **(self.got.get(r['check_id']) or {'verdict': 'MISSING', 'detail': 'no evidence for this check'})} for r in rows]


def _all_missing(ck, case, why, rows=None):
    for cid in [r['check_id'] for r in (rows or load_contract()) if r['case_id'] == case]:
        if cid not in ck.got:
            ck.missing(cid, why)


def _num(v):
    return type(v) in (int, float) and math.isfinite(v)


def _close(a, b, rel):
    return _num(a) and abs(a - b) <= rel * max(1.0, abs(b))


def _runtime(A, d, ck, cid, r):
    lock = x15._lock_problems(A, (r.get('engine') or {}).get('packages'), (r.get('engine') or {}).get('version'), d)
    ck.put(cid, not lock, lock or 'R and packages of the run runtime pins', 'run runtime pins')


# ---- ATA-210 (A1) ---------------------------------------------------------------------------------------------------------
def _saved210(A, d, refs, ck):
    c = 'ATA-210'; raw = d / 'raw'
    if not ((raw / 'studio_saved.json').is_file() and (raw / 'result.json').is_file()):
        return _all_missing(ck, c, 'studio_saved.json / result.json not returned')
    s = A.load(raw / 'studio_saved.json'); r = A.load(raw / 'result.json')
    _runtime(A, d, ck, f'{c}.runtime', r)
    ck.put(f'{c}.fits', s.get('fits') == 1, s.get('fits'), 1)
    ck.put(f'{c}.result_reopened', s.get('result_equal') is True and r.get('kind') == 'lm' and r.get('n_used') == 40,
           {'equal': s.get('result_equal'), 'kind': r.get('kind'), 'n_used': r.get('n_used')}, 'the reopened lm result equals the saved one (40 rows)')
    pid = s.get('raw_payload_id')
    ck.put(f'{c}.raw_rebuilt', isinstance(pid, str) and len(pid) >= 12 and s.get('raw_rebuilt') == pid,
           {'saved': pid, 'rebuilt': s.get('raw_rebuilt')}, 'payload id rebuilt from the reopened raw_spec = the saved one')
    fi, fr = s.get('fitted_ids') or [], s.get('fitted_reopened')
    ck.put(f'{c}.fitted_rebuilt', bool(fi) and fi == fr, {'saved': fi, 'reopened': fr}, 'fitted payload ids of the reopened result = the saved ones')
    written, back = s.get('saved_written') or [], s.get('saved_reopened')
    shape = [(x.get('name'), x.get('mode'), x.get('favourite')) for x in written]
    ck.put(f'{c}.saved_roundtrip', bool(written) and back == written and shape == [tuple(t) for t in SAVED]
           and written[0].get('payload_id') == pid and written[1].get('payload_id') == (fi or [None])[0]
           and written[1].get('result_id') == r.get('id'), {'records': shape, 'equal': back == written},
           {'records': SAVED, 'payload ids': 'the raw / first fitted payload of this run'})
    ck.put(f'{c}.d8_flags', s.get('d8_flags') == [[False, False], [True, True], [True, False], [False, False]], s.get('d8_flags'),
           [[False, False], [True, True], [True, False], [False, False]])
    p = s.get('d8_prompt')
    ck.put(f'{c}.d8_prompt', isinstance(p, str) and all(x in p for x in D8_SENTENCES), p, list(D8_SENTENCES))


# ---- ATA-211 --------------------------------------------------------------------------------------------------------------
def _edit(g, k):
    if k == 'reviewer_lo_1048':
        g['lo'][0] = 1048.38621272
    elif k == 'hi_below_fit':
        g['hi'][5] = g['fit'][5] - 0.1
    elif k == 'one_bound_missing':
        g['lo'][2] = None
    elif k == 'nan_bound':
        g['hi'][2] = float('nan')
    elif k == 'widened_band':
        g['lo'][3] = g['lo'][3] - 0.5; g['hi'][3] = g['hi'][3] + 0.5


def _nan(v):
    return (isinstance(v, float) and math.isnan(v)) or v == {'exceptional_number': 'nan'}   # the worker's JSON form of NaN


def _same(a, b):
    """JSON equality where NaN equals NaN (an edited bound may be NaN; the worker writes it as an exceptional number)."""
    if _nan(a) and _nan(b):
        return True
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(_same(a[k], b[k]) for k in a)
    return a == b and type(a) is type(b)


def _band211(A, d, refs, ck):
    c = 'ATA-211'; raw = d / 'raw'
    if not (raw / 'band.json').is_file():
        return _all_missing(ck, c, 'band.json not returned')
    b = A.load(raw / 'band.json')
    src = json.loads((d / 'input.csv').read_bytes())
    g0 = src['values']['plot_data']['grid']
    ck.put(f'{c}.input_genuine', src.get('kind') == 'lm_robust' and 'vcov' not in src['values']['plot_data']
           and abs(g0['lo'][0] - 46.20064856) <= 1e-8 and abs(g0['fit'][0] - 48.38621272) <= 1e-8,
           {'kind': src.get('kind'), 'vcov': 'vcov' in src['values']['plot_data'], 'lo0': g0['lo'][0], 'fit0': g0['fit'][0]},
           'the archived alpha.3 ATA-108 result: lm_robust, no stored covariance, lo[0] 46.20064856, fit[0] 48.38621272')
    gen = b.get('genuine') or {}
    ck.put(f'{c}.readable', gen.get('problems') == [] and any('WITHHELD' in str(x) and str(x).startswith('NOT verified') for x in gen.get('checked') or []),
           {'problems': gen.get('problems'), 'withheld_lines': [x for x in gen.get('checked') or [] if 'WITHHELD' in str(x)]},
           'no verification problem; the band declared "NOT verified ... WITHHELD"')
    ck.put(f'{c}.withheld', BAND_UNVERIFIED in str(gen.get('band_withheld')), gen.get('band_withheld'), BAND_UNVERIFIED)
    lb = gen.get('line_band') or []
    ok = len(lb) == 1 and lb[0].get('layers') == ['fit'] and lb[0].get('check') == [] and \
        _same((lb[0].get('rows') or {}).get('fit', {}).get('y'), g0['fit']) and _same((lb[0].get('rows') or {}).get('fit', {}).get('x'), g0['x']) and \
        any(str(n).startswith('Interval band withheld') and BAND_UNVERIFIED in str(n) for n in lb[0].get('notes') or [])
    ck.put(f'{c}.line_only', ok, [{k: x.get(k) for k in ('layers', 'check', 'notes')} for x in lb],
           'the line / band payload holds the stored fitted line only (x, fit of the input), no band layer, a withheld note')
    ck.put(f'{c}.tables_unchanged', b.get('tables_unchanged') is True, b.get('tables_unchanged'), True)
    bad_inputs = []
    for k in BAND_EDITS:
        e = (b.get('edits') or {}).get(k) or {}
        refused = bool(e.get('problems')) and (e.get('studio') or {}).get('type') == 'PayloadError' and 'line_band' not in e
        ck.put(f'{c}.edited.{k}', refused, {'problems': (e.get('problems') or [])[:2], 'studio': e.get('studio')},
               'a verification problem and the Studio refuses (PayloadError); nothing drawn')
        want = copy.deepcopy(g0); _edit(want, k)
        if not _same((b.get('inputs') or {}).get(k), want):
            bad_inputs.append(k)
    ck.put(f'{c}.edited_inputs', not bad_inputs and set(b.get('inputs') or {}) == set(BAND_EDITS), bad_inputs or 'each edited grid = the input with exactly the declared edit',
           'SELF: the input grid with exactly the declared edit')
    f = b.get('forged') or {}
    fl = f.get('line_band') or []
    ck.put(f'{c}.forged_not_drawn', f.get('problems') == [] and len(fl) == 1 and fl[0].get('layers') == ['fit'],
           {'problems': f.get('problems'), 'layers': [x.get('layers') for x in fl]},
           'a consistent forgery (bounds and standard error) is not detectable without covariance: never drawn (line only)')


# ---- ATA-212 --------------------------------------------------------------------------------------------------------------
def _int(v):
    return type(v) is int


def _manifest_problems(man, n, k):
    """Independent structural verification of a rows manifest (exact integer identities, complete roster per split,
    legal folds, non-empty parts)."""
    probs = []; by = {}
    for r in man:
        if not isinstance(r, dict) or set(r) != {'split', 'mode', 'repeat', 'row_id', 'participant', 'cluster', 'fold'}:
            probs.append(f'record fields {sorted(r) if isinstance(r, dict) else type(r).__name__}'); continue
        if not (_int(r['row_id']) and _int(r['fold']) and _int(r['repeat'])):
            probs.append(f'non-integer identity {r}'); continue
        by.setdefault((r['split'], r['mode']), []).append(r)
    if sorted(m for _, m in by) != ['cv', 'holdout']:
        probs.append(f'splits {sorted(by)}')
    for (sp, mode), rs in by.items():
        ids = sorted(r['row_id'] for r in rs)
        if ids != list(range(1, n + 1)):
            probs.append(f'{sp}: roster is not rows 1..{n} once each')
        if any(r['participant'] != str(r['row_id']) or r['cluster'] != '' for r in rs):
            probs.append(f'{sp}: participant / cluster identities')
        folds = {r['fold'] for r in rs}
        legal = {0, 1} if mode == 'holdout' else set(range(1, k + 1))
        if folds != legal:
            probs.append(f'{sp}: folds {sorted(folds)} (legal and all non-empty: {sorted(legal)})')
    return probs


def _part212(A, d, refs, ck):
    c = 'ATA-212'; raw = d / 'raw'
    if not (raw / 'partition.json').is_file():
        return _all_missing(ck, c, 'partition.json not returned')
    p = A.load(raw / 'partition.json')
    n = len(x15._fixture_rows(d)); man = p.get('manifest') or []
    probs = _manifest_problems(man, n, SPLIT['k'])
    ck.put(f'{c}.manifest_structure', p.get('n') == n == 40 and not probs, probs or f'{len(man)} records: rows 1..{n} once per split, legal non-empty folds',
           'SELF: complete roster of the 40 fixture rows per split, exact integer identities, holdout folds {0, 1}, CV folds 1..4')
    v = p.get('valid') or {}
    h = v.get('helper') or {}
    ck.put(f'{c}.valid.helper', bool(h) and all(x == [] for x in h.values()), h, {'every split': []})
    ck.put(f'{c}.valid.manifest', v.get('manifest') == [], v.get('manifest'), [])
    ck.put(f'{c}.valid.draws', v.get('draws') == [], v.get('draws'), [])
    adv = p.get('adverse') or {}
    for name, (pol, need, allowed) in ADVERSE.items():
        got = adv.get(name)
        if pol == 'exact':
            ok = got == need
        else:
            ok = isinstance(got, list) and set(need) <= set(got) and (allowed is None or set(got) <= set(allowed))
        ck.put(f'{c}.adverse.{name}', ok, got, {'policy': pol, 'ids': need, **({'allowed': allowed} if allowed else {})})
    # each adverse input = the valid manifest / split with exactly the declared edit
    inp = p.get('inputs') or {}; bad = []
    splits = {s['id']: {int(k): v for k, v in s['folds'].items()} for s in p.get('splits') or []}
    ho, cv = splits.get('holdout') or {}, splits.get('cv1') or {}
    want_folds = {'helper.extra_rows': ('holdout', {**ho, n + 9999: 1}), 'helper.empty_train': ('holdout', {r: 1 for r in ho}),
                  'helper.empty_test': ('holdout', {r: 0 for r in ho}), 'helper.illegal_fold': ('cv1', {**cv, 1: 99}),
                  'helper.missing_rows': ('holdout', {r: f for r, f in ho.items() if r != 6})}
    # the split folds themselves must agree with the manifest
    for sid, fo in splits.items():
        if sid in ('holdout', 'cv1') and fo != {r['row_id']: r['fold'] for r in man if r['split'] == sid}:
            bad.append(f'{sid}: returned folds differ from the manifest')
    for name, (sid, want) in want_folds.items():
        got = inp.get(name) or {}
        if got.get('split') != sid or {int(k): v for k, v in (got.get('folds') or {}).items()} != want:
            bad.append(name)
    ho_rows = [i for i, r in enumerate(man) if r.get('split') == 'holdout']
    i_test = next((i for i in ho_rows if man[i].get('fold') == 0), None); i_first = ho_rows[0] if ho_rows else None
    for name, i, field, value in (('verifier.fold_0.9', i_test, 'fold', 0.9), ('verifier.fold_False', i_test, 'fold', False),
                                  ('verifier.row_id_1.9', i_first, 'row_id', None), ('verifier.row_id_missing', i_first, 'row_id', ...)):
        got = inp.get(name) or {}
        if i is None or got.get('index') != i:
            bad.append(name); continue
        want = dict(man[i])
        if value is ...:
            want.pop(field)
        elif value is None:
            want[field] = man[i]['row_id'] + 0.9
        else:
            want[field] = value
        rec = got.get('record')
        if not (isinstance(rec, dict) and set(rec) == set(want) and all(rec[k] == want[k] and type(rec[k]) is type(want[k]) for k in want)):
            bad.append(name)
    ck.put(f'{c}.adverse_inputs', not bad and set(inp) == set(ADVERSE), bad or 'every adverse input = the valid plan with exactly the declared edit',
           'SELF: the returned valid manifest / split with exactly the declared edit (type included: 0.9, False, 1.9, absent)')


# ---- ATA-213 --------------------------------------------------------------------------------------------------------------
def _hc3(d):
    """Exact OLS of the fixture and its HC3 covariance (rational arithmetic)."""
    rows = x15._fixture_rows(d); xs = [Fraction(r['x']) for r in rows]; ys = [Fraction(r['y']) for r in rows]; n = len(xs)
    s0, s1, s2 = Fraction(n), sum(xs, Fraction(0)), sum((x * x for x in xs), Fraction(0))
    det = s0 * s2 - s1 * s1
    B = [[s2 / det, -s1 / det], [-s1 / det, s0 / det]]                       # (X'X)^-1
    sy, sxy = sum(ys, Fraction(0)), sum((x * y for x, y in zip(xs, ys)), Fraction(0))
    b0, b1 = B[0][0] * sy + B[0][1] * sxy, B[1][0] * sy + B[1][1] * sxy
    M = [[Fraction(0)] * 2 for _ in range(2)]
    for x, y in zip(xs, ys):
        e = y - b0 - b1 * x
        h = B[0][0] + 2 * B[0][1] * x + B[1][1] * x * x
        w = e * e / ((1 - h) * (1 - h))
        v = (Fraction(1), x)
        for i in range(2):
            for j in range(2):
                M[i][j] += w * v[i] * v[j]
    BM = [[sum(B[i][k] * M[k][j] for k in range(2)) for j in range(2)] for i in range(2)]
    V = [[sum(BM[i][k] * B[k][j] for k in range(2)) for j in range(2)] for i in range(2)]
    return b0, b1, V


def _band213(A, d, refs, ck):
    c = 'ATA-213'; raw = d / 'raw'
    if not ((raw / 'band.json').is_file() and (raw / 'result.json').is_file()):
        return _all_missing(ck, c, 'band.json / result.json not returned')
    b = A.load(raw / 'band.json'); r = A.load(raw / 'result.json')
    _runtime(A, d, ck, f'{c}.runtime', r)
    pd_ = (r.get('values') or {}).get('plot_data') or {}
    V = pd_.get('vcov')
    b0, b1, Vx = _hc3(d)
    okv = isinstance(V, list) and len(V) == 2 and all(isinstance(row, list) and len(row) == 2 for row in V) and \
        all(_close(V[i][j], float(Vx[i][j]), 1e-9) for i in range(2) for j in range(2))
    ck.put(f'{c}.vcov', okv, V, 'SELF: exact HC3 covariance of the fixture (rel 1e-9)')
    f = b.get('fresh') or {}
    ck.put(f'{c}.verified', f.get('problems') == [] and f.get('band_withheld') == '', {'problems': f.get('problems'), 'band_withheld': f.get('band_withheld')},
           {'problems': [], 'band_withheld': ''})
    lb = f.get('line_band') or []
    ck.put(f'{c}.band_drawn', len(lb) == 1 and 'band' in (lb[0].get('layers') or []) and 'fit' in (lb[0].get('layers') or []) and lb[0].get('check') == [],
           [x.get('layers') for x in lb], 'layers band and fit, payload check []')
    qt = float(x15._ref(refs, 'ATA-204', 'lm.qt')[0])
    g = pd_.get('grid') or {}
    ck.put(f'{c}.quantile', _close(g.get('quantile'), qt, 1e-12), g.get('quantile'), 'X15:lm.qt = qt(0.975, 38)')
    probs = []
    rows = (lb[0].get('rows') or {}) if lb else {}
    band, fit = rows.get('band') or {}, rows.get('fit') or {}
    xs = band.get('x') or []
    if not (xs and len(xs) == len(band.get('lo') or []) == len(band.get('hi') or []) == len(fit.get('y') or [])) or xs != fit.get('x'):
        probs.append('band / line rows incomplete')
    else:
        for x, lo, hi, y in zip(xs, band['lo'], band['hi'], fit['y']):
            X = Fraction(x); e = b0 + b1 * X
            se = math.sqrt(float(Vx[0][0] + 2 * Vx[0][1] * X + Vx[1][1] * X * X))
            want = (float(e), float(e) - qt * se, float(e) + qt * se)
            if not (_close(y, want[0], 1e-9) and _close(lo, want[1], 1e-9) and _close(hi, want[2], 1e-9)):
                probs.append(f'x = {x!r}: drawn {y!r} [{lo!r}, {hi!r}] vs exact HC3 {want}'); break
    ck.put(f'{c}.band_hc3', not probs and len(xs) >= 20, probs or f'{len(xs)} grid points = exact OLS line and HC3 band',
           'SELF: exact OLS + exact HC3 sandwich of the fixture, X15:lm.qt (rel 1e-9)')
    e = b.get('edited') or {}
    ck.put(f'{c}.edited_refused', bool(e.get('problems')) and (e.get('studio') or {}).get('type') == 'PayloadError'
           and _num(b.get('edited_input_lo0')) and g.get('lo') and b.get('edited_input_lo0') != g['lo'][0],
           {'problems': (e.get('problems') or [])[:2], 'studio': e.get('studio')}, 'a verification problem and PayloadError')


EVALUATORS = {'ATA-210': _saved210, 'ATA-211': _band211, 'ATA-212': _part212, 'ATA-213': _band213}
R_CASES = ('ATA-210', 'ATA-213')   # the cases that start R (their packages are checked against the run pins)


def evaluate(c, d, case, refs, worker_sha=None, module_root=None, process_required=True):
    """A1 evaluation of one ATA-CONTRACT-1.7.0 case from its returned raw evidence."""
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
