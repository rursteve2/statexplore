"""Owner decision W0-Q04 (2026-11-30): ATA-008 is scored against the ORIGINAL accepted PF034C reference.

PF034C's 30 keys for gaussian_independence are dynamic native-contract relationships (reference/calculate_R.R in the
PF034C archive), re-applied here to the application's native GEE fit, each with its ORIGINAL tolerance read from the
archived PF034C comparisons (pinned fixture archive, nested PF034C_R_Results_20261127_211703.zip):

  initialized_scale.1/.2   native scale (fit / independence comparator) = mean squared Pearson residual of the initial
                           GLM (Gaussian: OLS residuals, sum(e^2) / N)
  score_zero.1-3           phi * U = 0, U = sum_i D_i' W_i (y_i - mu_i), W_i = (phi R v)^-1 (unit-scale score)
  robust_covariance.1-9    native vbeta = B^-1 (sum_i U_i U_i') B^-1, B = sum_i D_i' W_i D_i   (R column-major order)
  coef.1-3                 native coefficients = accepted PF025 gee.independence.coef (frozen values)
  independence_naive_covariance.1-9  native vbeta.naiv of the independence fit = (X' diag(mu.eta^2 / (phi_ind v)) X)^-1
  QIC.1-4                  native QIC, QICu, Quasi Lik, CIC = -2 QL + 2 CIC, -2 QL + 2p, QL = -sum(e^2) / 2,
                           CIC = trace(BI V)

For the application's configuration (independence working correlation) the PF034C independence comparator is the
fit itself (phi_ind = phi). Numerical equivalence of PF034C's configuration (scale.fix = TRUE holding the initialised
Pearson scale) and the application's default estimated scale is established for THIS pilot only (Gaussian identity,
independence): it does not establish equivalence for other GEE configurations.

Arithmetic (ATA-ARITH-1, AUD-ATA3-01): every reduction below is an explicit left-to-right IEEE-754 double summation
(_seqsum), never the built-in sum(). CPython 3.12 changed sum() of floats to compensated (Neumaier) summation, so the
same evidence scored on 3.11 and 3.13 gave different last digits and strict replay of checks.json failed. Left-to-right
summation is exactly what CPython <= 3.11 sum() computed, so archives written by adapter 0.3.1 (frozen controller on
CPython 3.11) replay byte-identically on any interpreter. The remaining operations are single correctly rounded IEEE
operations (+ - * / abs) and repr() (shortest round trip), which do not depend on the interpreter version.
"""
import csv, io, zipfile

import math

PF_ROOT = 'StatExplore_Permanent_Fixtures_v0.16.0/'
PF034C_RESULTS = PF_ROOT + 'PF034C/evidence/archives/PF034C_R_Results_20261127_211703.zip'
PF_EXPECTED = PF_ROOT + 'PF019_031/evidence/expected.csv'
CASE = 'gaussian_independence'
T = ['(Intercept)', 'Time', 'Stress']


def original_tolerances(fixtures_zip):
    """{key: (atol, rtol, archived PF034C native value)} for the 30 gaussian_independence keys."""
    with zipfile.ZipFile(fixtures_zip) as z:
        inner = zipfile.ZipFile(io.BytesIO(z.read(PF034C_RESULTS)))
        name = [n for n in inner.namelist() if n.replace('\\', '/').endswith('PF034/comparisons.csv')]
        if len(name) != 1:
            raise ValueError('PF034C comparisons not found in the pinned archive')
        rows = [r for r in csv.DictReader(io.TextIOWrapper(inner.open(name[0]), encoding='utf-8')) if r['case'] == CASE]
        pf025 = {r['key']: float(r['expected']) for r in csv.DictReader(io.TextIOWrapper(z.open(PF_EXPECTED), encoding='utf-8'))
                 if r['campaign'] == 'PF025' and r['key'].startswith('gee.independence.coef.')}
    out = {r['key']: (float(r['atol']), float(r['rtol']), float(r['actual'])) for r in rows}
    if len(out) != 30 or len(rows) != 30:
        raise ValueError('PF034C gaussian_independence must have exactly 30 keys')
    return out, pf025


def _seqsum(values):
    """ATA-ARITH-1: left-to-right IEEE-754 double summation (= CPython <= 3.11 sum() of floats); version independent."""
    s = 0.0
    for v in values:
        s += v
    return s


def _solve(A, b):
    """Gaussian elimination with partial pivoting (small dense systems; no NumPy needed in the frozen controller)."""
    n = len(A)
    M = [list(map(float, A[i])) + [float(b[i])] for i in range(n)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-300:
            raise ValueError('singular system')
        M[c], M[p] = M[p], M[c]
        for r in range(n):
            if r != c:
                f = M[r][c] / M[c][c]
                M[r] = [a - f * bb for a, bb in zip(M[r], M[c])]
    return [M[i][n] / M[i][i] for i in range(n)]


def _inv(A):
    n = len(A)
    cols = [_solve(A, [1.0 if i == j else 0.0 for i in range(n)]) for j in range(n)]
    return [[cols[j][i] for j in range(n)] for i in range(n)]


def _mm(A, B):
    return [[_seqsum(A[i][k] * B[k][j] for k in range(len(B))) for j in range(len(B[0]))] for i in range(len(A))]


def _num(v, what):
    """A native value must be a JSON number (not a string, boolean or null): no silent coercion of returned evidence."""
    if type(v) not in (int, float):
        raise ValueError('PF034C: native %s is not a JSON number (%s)' % (what, type(v).__name__))
    return float(v)


def evaluate(data_rows, native, names, original):
    """30 check records. data_rows: canonical CSV rows; native: capture.json native dict; names: coefficient names
    already mapped to (Intercept) / Time / Stress; original: original_tolerances(pinned fixture archive)."""
    tol, pf025 = original
    d = sorted(data_rows, key=lambda r: (int(r['ParticipantID']), float(r['Time'])))
    X = [[1.0, float(r['Time']), float(r['Stress'])] for r in d]
    y = [float(r['Outcome']) for r in d]
    ids = [r['ParticipantID'] for r in d]
    N, p = len(y), 3
    if sorted(names) != sorted(T):
        raise ValueError('native coefficient names not captured or not (Intercept) / Time / Stress: PF034C cannot be scored')
    idx = [names.index(t) for t in T]
    b = [_num(native['coef'][i], 'coef') for i in idx]
    V_nat = [[_num(native['covariance'][i][j], 'covariance') for j in idx] for i in idx]
    N_nat = [[_num(native['naive'][i][j], 'naive covariance') for j in idx] for i in idx]
    phi = _num(native['scale'], 'scale')
    phi_ind = phi                                   # independence comparator = the application's independence fit
    q = native['qic']
    XtX = [[_seqsum(X[k][i] * X[k][j] for k in range(N)) for j in range(p)] for i in range(p)]
    b_ols = _solve(XtX, [_seqsum(X[k][i] * y[k] for k in range(N)) for i in range(p)])
    r0 = [y[k] - _seqsum(X[k][j] * b_ols[j] for j in range(p)) for k in range(N)]
    phi0 = _seqsum(v * v for v in r0) / N
    e = [y[k] - _seqsum(X[k][j] * b[j] for j in range(p)) for k in range(N)]
    score = [_seqsum(X[k][i] * e[k] for k in range(N)) for i in range(p)]           # phi * U, Gaussian identity, R = I
    B = [[v / phi for v in row] for row in XtX]
    Binv = _inv(B)
    Ui = {}
    for k in range(N):
        u = Ui.setdefault(ids[k], [0.0] * p)
        for i in range(p):
            u[i] += X[k][i] * e[k] / phi
    M = [[_seqsum(u[i] * u[j] for u in Ui.values()) for j in range(p)] for i in range(p)]
    V = _mm(_mm(Binv, M), Binv)
    BI = [[v / phi_ind for v in row] for row in XtX]
    naive_ref = _inv(BI)
    ql = -_seqsum(v * v for v in e) / 2
    cic = _seqsum(_mm(BI, V)[i][i] for i in range(p))
    qref = [-2 * ql + 2 * cic, -2 * ql + 2 * p, ql, cic]
    pairs = [('initialized_scale.1', phi, phi0), ('initialized_scale.2', phi_ind, phi0)]
    pairs += [(f'score_zero.{i + 1}', score[i], 0.0) for i in range(p)]
    pairs += [(f'robust_covariance.{k + 1}', V_nat[k % 3][k // 3], V[k % 3][k // 3]) for k in range(9)]     # column-major
    pairs += [(f'coef.{i + 1}', b[i], pf025[f'gee.independence.coef.{i + 1}']) for i in range(p)]
    pairs += [(f'independence_naive_covariance.{k + 1}', N_nat[k % 3][k // 3], naive_ref[k % 3][k // 3]) for k in range(9)]
    pairs += [(f'QIC.{i + 1}', _num(q[name], name), qref[i]) for i, name in enumerate(('QIC', 'QICu', 'Quasi Lik', 'CIC'))]
    if sorted(k for k, _, _ in pairs) != sorted(tol):
        raise ValueError('PF034C key mapping incomplete')
    out = []
    for key, actual, expected in pairs:
        at, rt, archived = tol[key]
        err = abs(actual - expected)
        ok = math.isfinite(actual) and math.isfinite(expected) and err <= at + rt * abs(expected)
        out.append({'case_id': 'ATA-008', 'reference_key': key, 'reference': 'PF034C (original, dynamic)',
                    'observed': repr(actual), 'expected': repr(expected), 'abs_error': repr(err), 'atol': at, 'rtol': rt,
                    'allowed_error': repr(at + rt * abs(expected)), 'pf034c_archived_native_value': repr(archived),
                    'anchor_verdict': 'PASS' if ok else 'FAIL'})
    return out
