"""ATA-CONTRACT-1.8.0 (adapter 0.8.0; unchanged in 0.9.0): the pre-beta additions (candidate 1.4.0-beta.1).

Additive: ATA-CONTRACT-1.7.0 (every 1.3 / 1.4.x / 1.5.0 / 1.6.0 / 1.7.0 case and file) is unchanged and scored as before.
This module adds two cases on pinned synthetic inputs (SHA-256 pinned in reference/x18/X18_Case_Map.csv and in the worker;
byte copies of the acceptance kit's generated fixtures b1_d10.csv / b1_teach_a.csv, SX-ACC-1.4.0b1-1):

  ATA-214  42A-03 (D-10) on the stored-prediction-basis route of an ordinal clm fit o ~ x + g (240 rows): the
           standardized (row-averaged) class probabilities at x = -1 and 0.5, their class contrast and the standardized
           class slopes, all formerly refused / missing on this route in alpha.7. The controller verifies the stored
           coefficients as the maximum-likelihood fit of THIS input (score = 0), recomputes every probability, contrast
           and slope from the input rows and those coefficients, and the contrast SEs by the delta method with the
           observed information computed here; a prediction interval stays refused (PRED-PI-UNSUPPORTED).
  ATA-215  EXT-A7-03 / EXT-A7-01 / EXT-A7-02, Teaching Studio. A1: project B is derived from the input (outcome + 100,
           exact decimals); the production drawing of y ~ x1 * x2 for A and for B: plotted predictions = exact OLS of
           each file (rational arithmetic), B - A = 100, same interaction; B's script names B's file only; the adverse
           inputs of the directive refused with TeachingInputError, valid settings accepted; the Example Finder's
           message classification (neutral / negated / missing / unknown are never 'positive'). A3
           (controller/x18gui.py): a real MainWindow, real set_project A -> B, cleared output, guarded actions, a held A
           completion dropped, an explicit B drawing = exact OLS of B.

Every check id is predeclared in reference/contracts/ATA_Contract_v1_8_0.csv / _gui.csv (build_contract_x18.py).
Expected values: literal declarations (EXACT) or SELF recomputations from the pinned input (exact rational arithmetic for
OLS; double precision with stated tolerances for the logistic link). Nothing expected is taken from the application.
Verdicts: PASS | FAIL | MISSING (absent evidence: coverage gap, never a pass).
"""
import csv
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

from controller import contract, x15, x17
from controller.pf034c import _seqsum   # ATA-ARITH-1 (adapter 0.9.0, BETA1-ATA-01)

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'ATA-CONTRACT-1.8.0'
IDS = ['ATA-214', 'ATA-215']
CONTRACT = ROOT / 'reference/contracts/ATA_Contract_v1_8_0.csv'
CONTRACT_GUI = ROOT / 'reference/contracts/ATA_Contract_v1_8_0_gui.csv'   # A3 checks of ATA-215 (controller/x18gui.py)
CASE_MAP = ROOT / 'reference/x18/X18_Case_Map.csv'
REF = ROOT / 'reference'
FILES = {'contract_x18_sha256': CONTRACT, 'contract_x18_gui_sha256': CONTRACT_GUI, 'x18_case_map_sha256': CASE_MAP}
CLM_GRID = [-1.0, 0.5]
CLASSES = ['1', '2', '3']
SHIFT = 1_000_000                       # + 100 in ten-thousandths (the outcome of project B)
TEACH_MODEL = {'outcome': 'y', 'terms': [['x1', 'x2']], 'family': 'gaussian'}
# EXT-A7-01: adverse Teaching Studio settings (each must be a TeachingInputError) and valid ones (accepted)
ADVERSE = {'held_c_nan': {'held': {'c': 'nan'}}, 'held_c_inf': {'held': {'c': 'inf'}}, 'held_c_minus_inf': {'held': {'c': '-inf'}},
           'held_c_true': {'held': {'c': True}}, 'held_c_none': {'held': {'c': None}}, 'held_c_text': {'held': {'c': '1.5'}},
           'held_h_unknown': {'held': {'h': 'zz'}}, 'conf_0': {'conf': 0.0}, 'conf_1': {'conf': 1.0}, 'conf_1.5': {'conf': 1.5},
           'conf_nan': {'conf': 'nan'}, 'conf_true': {'conf': True}, 'mode_unknown': {'moderator_values': 'bogus'},
           'backend_unknown': {'backend': 'bogus'}, 'format_unknown': {'fmt': 'bogus'}, 'x_unknown': {'x': 'nope'},
           'x_equals_group': {'group': 'x1'}}
VALID = {'defaults': {}, 'held_numeric_and_category': {'held': {'c': 1.5, 'h': 'q'}}, 'conf_0.9': {'conf': 0.9},
         'quantiles': {'moderator_values': 'quantiles'}, 'base_svg': {'backend': 'base', 'fmt': 'svg'}}
# EXT-A7-02: messages and the declared verdict of the Example Finder's classification
MESSAGES = [("Levene's test found no unequal variance", 'assumption', 'neutral'), ('No convergence problems', 'unstable', 'neutral'),
            ('no evidence of heteroscedasticity (Breusch-Pagan p = 0.6)', 'assumption', 'neutral'),
            ('Complete separation was not detected', 'unstable', 'neutral'), ('The fit is not singular', 'unstable', 'neutral'),
            ("Levene's test: p = 0.43", 'assumption', 'neutral'),
            ('Sphericity (Mauchly) could not be computed for: w', 'assumption', 'missing'),
            ("Levene's test", 'assumption', 'unknown'),
            ('The model did not converge.', 'unstable', 'positive'),
            ('Separation detected (infinite estimates for: x)', 'unstable', 'positive'),
            ('Residuals are not normally distributed', 'assumption', 'positive'),
            ("Levene's test p = 0.012", 'assumption', 'positive'),
            ('No convergence problems; boundary (singular) fit', 'unstable', 'positive')]


def _csv(p):
    with open(p, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def fixture_path(rel):
    return x17.fixture_path(rel)


def case_map():
    out = []
    for r in _csv(CASE_MAP):
        r = dict(r); r['configuration'] = json.loads(r['configuration_json']); out.append(r)
    if [r['case_id'] for r in out] != IDS:
        raise contract.ContractError('X18 case map inventory differs from the declared case list')
    for r in out:
        if hashlib.sha256(fixture_path(r['fixture']).read_bytes()).hexdigest() != r['dataset_sha256']:
            raise contract.ContractError('X18 fixture differs from its pinned SHA-256: ' + r['fixture'])
    return out


def load_contract(path=CONTRACT, ids=IDS):
    rows = _csv(path)
    keys = [(r['case_id'], r['check_id']) for r in rows]
    if len(keys) != len(set(keys)) or {r['case_id'] for r in rows} != set(ids):
        raise contract.ContractError('duplicate, undeclared or uncovered 1.8.0 contract check')
    return rows


class _Checks(x15._Checks):
    def records(self):
        rows = [r for r in load_contract() if r['case_id'] == self.case]
        extra = sorted(set(self.got) - {r['check_id'] for r in rows})
        if extra:
            raise contract.ContractError(f'{self.case}: undeclared checks evaluated: {extra}')
        return [{'case_id': self.case, 'check_id': r['check_id'], 'oracle': r['oracle'], 'policy': r['policy'], 'contract': VERSION,
                 **(self.got.get(r['check_id']) or {'verdict': 'MISSING', 'detail': 'no evidence for this check'})} for r in rows]


def _num(v):
    return type(v) in (int, float) and math.isfinite(v)


def _close(a, b, rel, abs_=0.0):
    return _num(a) and abs(a - b) <= max(rel * abs(b), abs_)


# ---- shared: derived project B and exact OLS --------------------------------------------------------------------------------
def derive_b(data: bytes) -> bytes:
    """Project B of ATA-215: the input with every outcome (last column, 4 decimals) + 100 exactly (integer arithmetic)."""
    lines = data.decode('ascii').split('\n')
    out = [lines[0]]
    for ln in lines[1:]:
        if not ln:
            out.append(ln); continue
        *head, y = ln.split(',')
        neg = y.startswith('-'); w, f = y.lstrip('-').split('.')
        k = (-1 if neg else 1) * (int(w) * 10000 + int(f)) + SHIFT
        out.append(','.join(head + [('-' if k < 0 else '') + f'{abs(k) // 10000}.{abs(k) % 10000:04d}']))
    return '\n'.join(out).encode('ascii')


def ols_inter(data: bytes):
    """Exact OLS of y on 1, x1, x2, x1*x2 of a teaching file (rational arithmetic): the coefficient vector."""
    rows = list(csv.DictReader(data.decode('ascii').splitlines()))
    X = [[Fraction(1), Fraction(r['x1']), Fraction(r['x2']), Fraction(r['x1']) * Fraction(r['x2'])] for r in rows]
    y = [Fraction(r['y']) for r in rows]
    p = 4
    A = [[sum(x[i] * x[j] for x in X) for j in range(p)] + [sum(x[i] * v for x, v in zip(X, y))] for i in range(p)]
    for c in range(p):                       # Gauss-Jordan in exact arithmetic
        piv = next(r for r in range(c, p) if A[r][c] != 0)
        A[c], A[piv] = A[piv], A[c]
        A[c] = [v / A[c][c] for v in A[c]]
        for r in range(p):
            if r != c and A[r][c] != 0:
                A[r] = [a - A[r][c] * b for a, b in zip(A[r], A[c])]
    return [A[i][p] for i in range(p)]


def predict_inter(beta, x1, x2):
    X1, X2 = Fraction(x1), Fraction(x2)
    return float(beta[0] + beta[1] * X1 + beta[2] * X2 + beta[3] * X1 * X2)


# ---- clm: log-likelihood pieces in double precision -------------------------------------------------------------------------
def _F(t):
    return 1.0 / (1.0 + math.exp(-t)) if t >= 0 else math.exp(t) / (1.0 + math.exp(t))


def _f(t):
    p = _F(t)
    return p * (1.0 - p)


def _clm_rows(data: bytes):
    rows = list(csv.DictReader(data.decode('ascii').splitlines()))
    return [(float(r['x']), r['g'], int(r['o'])) for r in rows]


def _eta(par, x, g):
    return par[2] * x + (par[3] if g == 'b' else 0.0) + (par[4] if g == 'c' else 0.0)


def _probs(par, x, g):
    e = _eta(par, x, g)
    c1, c2 = _F(par[0] - e), _F(par[1] - e)
    return [c1, c2 - c1, 1.0 - c2]


def _dprobs_dx(par, x, g):
    e = _eta(par, x, g)
    d1, d2 = -_f(par[0] - e) * par[2], -_f(par[1] - e) * par[2]
    return [d1, d2 - d1, -d2]


def clm_score(par, rows):
    """Gradient of the clm log-likelihood (logit P(Y <= k) = theta_k - eta) at par = (theta1, theta2, bx, bgb, bgc)."""
    s = [0.0] * 5
    for x, g, k in rows:
        e = _eta(par, x, g)
        hi = par[k - 1] - e if k < 3 else math.inf
        lo = par[k - 2] - e if k > 1 else -math.inf
        p = (_F(hi) if hi != math.inf else 1.0) - (_F(lo) if lo != -math.inf else 0.0)
        fh = _f(hi) if hi != math.inf else 0.0
        fl = _f(lo) if lo != -math.inf else 0.0
        if k < 3:
            s[k - 1] += fh / p
        if k > 1:
            s[k - 2] -= fl / p
        common = -(fh - fl) / p
        s[2] += common * x; s[3] += common * (g == 'b'); s[4] += common * (g == 'c')
    return s


def _inv(M):
    n = len(M)
    A = [list(r) + [1.0 if i == j else 0.0 for j in range(n)] for i, r in enumerate(M)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(A[r][c]))
        A[c], A[piv] = A[piv], A[c]
        A[c] = [v / A[c][c] for v in A[c]]
        for r in range(n):
            if r != c:
                A[r] = [a - A[r][c] * b for a, b in zip(A[r], A[c])]
    return [r[n:] for r in A]


def clm_vcov(par, rows, h=1e-5):
    """Inverse observed information: minus the central-difference Jacobian of the analytic score."""
    H = []
    for j in range(5):
        up = list(par); dn = list(par); up[j] += h; dn[j] -= h
        su, sd = clm_score(up, rows), clm_score(dn, rows)
        H.append([-(a - b) / (2 * h) for a, b in zip(su, sd)])
    H = [[(H[i][j] + H[j][i]) / 2 for j in range(5)] for i in range(5)]
    return _inv(H)


def std_probs(par, rows, v):
    out = [0.0, 0.0, 0.0]
    for _, g, _k in rows:
        for i, p in enumerate(_probs(par, v, g)):
            out[i] += p
    return [p / len(rows) for p in out]


def std_slopes(par, rows, v):
    out = [0.0, 0.0, 0.0]
    for _, g, _k in rows:
        for i, p in enumerate(_dprobs_dx(par, v, g)):
            out[i] += p
    return [p / len(rows) for p in out]


def _contrast_se(par, rows, V, a, b, h=1e-6):
    def con(q):
        pa, pb = std_probs(q, rows, a), std_probs(q, rows, b)
        return [y - x for x, y in zip(pa, pb)]
    J = []
    for j in range(5):
        up = list(par); dn = list(par); up[j] += h; dn[j] -= h
        J.append([(u - d) / (2 * h) for u, d in zip(con(up), con(dn))])
    # ATA-ARITH-1 (adapter 0.9.0, BETA1-ATA-01): the quadratic form J' V J is an explicit left-to-right double summation in
    # the order i, j (= CPython <= 3.11 sum(), which wrote every 0.8.0 archive); the built-in sum() is compensated on
    # CPython >= 3.12 and made the replay of the same archive INCONSISTENT there.
    return [math.sqrt(max(0.0, _seqsum(J[i][k] * V[i][j] * J[j][k] for i in range(5) for j in range(5)))) for k in range(3)]


def _clm_par(basis):
    """(theta1, theta2, bx, bgb, bgc) from the stored basis: thresholds `theta`, slopes `coef` named by the dataset aliases,
    mapped to the input's column names through the basis `labels` (alias -> name); None when not as declared."""
    lab = basis.get('labels') or {}
    names = [str(n) for n in basis.get('coef_names') or []]
    coef, th = basis.get('coef') or [], basis.get('theta') or []
    inv = {v: k for k, v in lab.items()}
    want = [inv.get('x', '?'), inv.get('g', '?') + 'b', inv.get('g', '?') + 'c']
    if len(th) != 2 or sorted(names) != sorted(want) or len(coef) != len(names):
        return None
    m = dict(zip(names, coef))
    par = list(th) + [m[k] for k in want]
    return par if all(_num(v) for v in par) else None


# ---- ATA-214 (A1) -----------------------------------------------------------------------------------------------------------
def _d10_214(A, d, refs, ck):
    c = 'ATA-214'; raw = d / 'raw'
    if not ((raw / 'result.json').is_file() and (raw / 'predictions.json').is_file()):
        return x17._all_missing(ck, c, 'result.json / predictions.json not returned', load_contract())
    r = A.load(raw / 'result.json'); p = A.load(raw / 'predictions.json')
    x17._runtime(A, d, ck, f'{c}.runtime', r)
    basis = (r.get('values') or {}).get('pred_basis') or {}
    ck.put(f'{c}.basis', basis.get('status') == 'ok' and basis.get('class') == 'clm' and [str(x) for x in basis.get('classes') or []] == CLASSES,
           {'status': basis.get('status'), 'class': basis.get('class'), 'classes': basis.get('classes')}, {'status': 'ok', 'class': 'clm', 'classes': CLASSES})
    rows = _clm_rows((d / 'input.csv').read_bytes())
    par = _clm_par(basis)
    sc = clm_score(par, rows) if par else None
    ck.put(f'{c}.mle', bool(sc) and max(abs(v) for v in sc) <= 1e-4, {'stored': par, 'score': sc},
           'SELF: the score of the clm log-likelihood of the input at the stored coefficients is 0 (max |score| <= 1e-4)')
    if not par:
        return x17._all_missing(ck, c, 'stored coefficients not as declared', load_contract())
    av = p.get('average') or {}
    tab = av.get('table') or []
    want = {(v, k): q for v in CLM_GRID for k, q in zip(CLASSES, std_probs(par, rows, v))}
    got = {(t.get('x'), str(t.get('class'))): t.get('estimate') for t in tab}
    ck.put(f'{c}.standardized', set(got) == set(want) and all(_close(got[k], want[k], 1e-9, 1e-12) for k in want),
           {f'{k[0]}|{k[1]}': got.get(k) for k in want}, {f'{k[0]}|{k[1]}': v for k, v in want.items()})
    sums = [math.fsum(got.get((v, k)) or 0.0 for k in CLASSES) for v in CLM_GRID]
    ck.put(f'{c}.sum_one', all(abs(s - 1) <= 1e-12 for s in sums), sums, 'each x: class probabilities sum to 1 (1e-12)')
    con = av.get('contrast') or {}
    ks = con.get('classes') or []
    wc = [b - a for a, b in zip(std_probs(par, rows, CLM_GRID[0]), std_probs(par, rows, CLM_GRID[1]))]
    ck.put(f'{c}.contrast', [str(k.get('class')) for k in ks] == CLASSES and all(_close(k.get('estimate'), w, 1e-9, 1e-12) for k, w in zip(ks, wc))
           and abs(math.fsum(k.get('estimate') or 0.0 for k in ks)) <= 1e-12, [k.get('estimate') for k in ks], wc)
    V = clm_vcov(par, rows)
    wse = _contrast_se(par, rows, V, CLM_GRID[0], CLM_GRID[1])
    ck.put(f'{c}.contrast_se', len(ks) == 3 and all(_close(k.get('se'), w, 2e-3, 1e-7) for k, w in zip(ks, wse)),
           [k.get('se') for k in ks], wse)
    me = av.get('marginal') or {}
    eff = me.get('effect') or []
    wsl = [s for v in CLM_GRID for s in std_slopes(par, rows, v)]
    ck.put(f'{c}.slopes', [str(k) for k in me.get('class') or []] == CLASSES * 2 and me.get('x') == [v for v in CLM_GRID for _ in CLASSES]
           and len(eff) == 6 and all(_close(a, b, 1e-5, 1e-8) for a, b in zip(eff, wsl)) and 'central difference' in str(me.get('method')),
           {'x': me.get('x'), 'class': me.get('class'), 'effect': eff, 'method': me.get('method')}, {'effect': wsl, 'method': 'central difference'})
    ck.put(f'{c}.checks', av.get('payload_check') == [] and av.get('effect_problems') == [] and 'standardized' in str(av.get('title')).lower(),
           {k: av.get(k) for k in ('payload_check', 'effect_problems', 'title')}, 'payload and effect checks [], labelled standardized')
    pi = p.get('pi_refusal') or {}
    ck.put(f'{c}.pi_refused', pi.get('type') == 'PredictionError' and 'PRED-PI-UNSUPPORTED' in str(pi.get('message')), pi,
           'PredictionError PRED-PI-UNSUPPORTED')


# ---- ATA-215 (A1) -----------------------------------------------------------------------------------------------------------
def _pred_rows(tab):
    return [(t.get('x1'), t.get('x2'), t.get('predicted')) for t in tab or []]


def _teach_215(A, d, refs, ck):
    c = 'ATA-215'; raw = d / 'raw'
    if not (raw / 'teaching.json').is_file():
        return x17._all_missing(ck, c, 'teaching.json not returned', load_contract())
    t = A.load(raw / 'teaching.json')
    data_a = (d / 'input.csv').read_bytes(); data_b = derive_b(data_a)
    ck.put(f'{c}.b_derived', (raw / 'Synthetic_B.csv').is_file() and (raw / 'Synthetic_B.csv').read_bytes() == data_b,
           hashlib.sha256((raw / 'Synthetic_B.csv').read_bytes()).hexdigest() if (raw / 'Synthetic_B.csv').is_file() else None,
           {'SELF: the input with y + 100': hashlib.sha256(data_b).hexdigest()})
    ra, rb = t.get('a') or {}, t.get('b') or {}
    if 'engine' in ra:
        x17._runtime(A, d, ck, f'{c}.runtime', ra)
    else:
        ck.missing(f'{c}.runtime', 'no engine record')
    ba, bb = ols_inter(data_a), ols_inter(data_b)
    for side, rr, beta in (('a', ra, ba), ('b', rb, bb)):
        pr = _pred_rows(rr.get('predictions'))
        ok = len(pr) >= 9 and all(_close(p, predict_inter(beta, x1, x2), 1e-9, 1e-9) for x1, x2, p in pr)
        ck.put(f'{c}.predictions_{side}', ok, pr[:3], 'SELF: exact OLS of y ~ x1 * x2 of the ' + ('input' if side == 'a' else 'derived B file') + ' (rel 1e-9)')
    pa, pb = _pred_rows(ra.get('predictions')), _pred_rows(rb.get('predictions'))
    ck.put(f'{c}.shift', len(pa) == len(pb) and bool(pa) and all(a[:2] == b[:2] and _close(b[2] - a[2], 100.0, 0, 1e-8) for a, b in zip(pa, pb))
           and _close(float(bb[0] - ba[0]), 100.0, 0, 1e-12), [b[2] - a[2] for a, b in zip(pa, pb)][:3], 'B - A = 100 at every plotted point')
    ia, ib = ra.get('interaction'), rb.get('interaction')
    ck.put(f'{c}.interaction', _close(ia, float(ba[3]), 1e-9, 1e-12) and _close(ib, float(bb[3]), 1e-9, 1e-12) and _close(ib, ia, 1e-9, 1e-12),
           {'a': ia, 'b': ib}, {'SELF exact OLS': float(ba[3])})
    ck.put(f'{c}.script_identity', rb.get('names_b') is True and rb.get('names_a') is False and ra.get('names_a') is True,
           {k: (ra if k.startswith('a') else rb).get(k[2:]) for k in ('a.names_a', 'b.names_a', 'b.names_b')}, 'B script names Synthetic_B.csv only')
    ck.put(f'{c}.input_refused', t.get('adverse') == {k: 'TeachingInputError' for k in ADVERSE}, t.get('adverse'),
           {k: 'TeachingInputError' for k in ADVERSE})
    ck.put(f'{c}.input_valid', t.get('valid') == {k: 'accepted' for k in VALID}, t.get('valid'), {k: 'accepted' for k in VALID})
    want = {m: v for m, _, v in MESSAGES}
    ck.put(f'{c}.finder_classify', t.get('classify') == want, t.get('classify'), want)


EVALUATORS = {'ATA-214': _d10_214, 'ATA-215': _teach_215}
R_CASES = ('ATA-214', 'ATA-215')


def evaluate(c, d, case, refs, worker_sha=None, module_root=None, process_required=True):
    """A1 evaluation of one ATA-CONTRACT-1.8.0 case from its returned raw evidence."""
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
