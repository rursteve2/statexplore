"""ATA-CONTRACT-1.9.0 (adapter 0.10.0): the v1.5.0 additions (candidate 1.5.0).

Additive: ATA-CONTRACT-1.8.0 (every 1.3 / 1.4.x / 1.5.0 / 1.6.0 / 1.7.0 / 1.8.0 case, file, row, tolerance and case map) is
unchanged and scored as before. This module adds four A1 cases on pinned synthetic inputs (SHA-256 pinned in
reference/x19/X19_Case_Map.csv and in the worker). The REFERENCES (expected values, predeclared statuses) are byte copies of
the v1.5.0 permanent-fixture extensions (tests/fixtures/v150/V15-PF06, V15-PF07, V15-PF15), pinned below by SHA-256; they
never cross the worker boundary (the worker receives only inputs derived from them by declared, re-verified rules).

  ATA-216  M08 / M10 Rubin pooling algebra (V15-PF06): statexplore.mi.pooling on the 24 scalar, 14 vector and 6 D2 input
           cases (no R): pooled qbar / ubar / b / t / riv / lambda / Barnard-Rubin df / FMI / SE / statistic / CI / p /
           log p, full T, contrasts, D1 (Li et al. / Reiter) and D2 against the archived two-oracle reference (native
           mice 3.20.0 / mitml and exact rational arithmetic, 60-digit tails) under its predeclared tolerance classes;
           every adverse input refused with its predeclared status / reason and no finite number.
  ATA-217  MI-R01 ... MI-R05 (V15-PF07): the application's own pooled-analysis route (statexplore.mi.routes.run, the
           production analysis body fitted in each FIXED completed dataset by the R worker, then Rubin pooling) for the
           mean (t_one_sample), the paired difference (t_paired), OLS (lm with a contrast and D1 tests), logistic and
           Poisson with exposure (offset): per-imputation estimates / SEs / n / complete-data df, pooled values, ratios
           (= exp of the pooled bounds), contrast and D1 against the archived native plain-R + mice 3.20.0 / mitml
           reference (expected.csv tolerance classes); four predeclared adverse controls (failed fit, invalid category,
           observed value changed, m = 1) withheld / refused with their predeclared reasons.
  ATA-218  R01 / R04 educational R code (V15-PF15): six production routes (one-sample and paired t, one-way ANOVA, OLS,
           logistic, Poisson with exposure) on the PF15 'basic' data (non-syntactic and Unicode names): 'Your analysis in
           R' (export.edu_code.for_result) exported with consent (export.edu_data.export) and run in a FRESH ordinary
           Rscript (--vanilla, only the runtime library) by the worker; every probed value agrees with the application's
           typed result within the case's declared tolerance (cases.json of V15-PF15); exported bytes = shown code.
  ATA-219  A11 adaptive display precision: the result-page cell text of the production formatter (gui.result_view.
           fmt_cell over core.numfmt, default policy) for a declared grid of values, checked by the accepted A3 display
           contract (controller/display.py: half a unit of the last shown digit, the precision floor of FABLE-W0-05-02),
           p never shown as 0 or across an alpha level, bounded quantities kept inside their bounds, distinct values
           kept distinct, specials, the exact-value view (repr round trip), and the stored / exported v1.4 text profile =
           the v1.4.0 build tree's own fmt_cell output (golden reference/x19/fixtures/x19_prec_v14_golden.json).

Every check id is predeclared in reference/contracts/ATA_Contract_v1_9_0.csv (build_contract_x19.py). Oracle notation as
in 1.5.0 - 1.8.0: EXACT:<json> = declared literal; REF:<file> = the pinned archived reference; SELF:<rule> = recomputed here.
Nothing expected is taken from the application. Verdicts PASS | FAIL | MISSING (absent evidence: never a pass).
Arithmetic: no float accumulation is needed (every comparison is elementwise); counts use len() (ATA-ARITH-1).
"""
import csv
import hashlib
import html
import io
import json
import math
import re
from fractions import Fraction
from pathlib import Path

from controller import contract, display, x15, x17

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'ATA-CONTRACT-1.9.0'
IDS = ['ATA-216', 'ATA-217', 'ATA-218', 'ATA-219']
CONTRACT = ROOT / 'reference/contracts/ATA_Contract_v1_9_0.csv'
CASE_MAP = ROOT / 'reference/x19/X19_Case_Map.csv'
REF = ROOT / 'reference'
FX = 'x19/fixtures/'
FILES = {'contract_x19_sha256': CONTRACT, 'x19_case_map_sha256': CASE_MAP}
# Archived references (byte copies of tests/fixtures/v150/...; their SHA-256 equal the fixtures' own SHA256SUMS) and the
# v1.4 display golden (written by reference/x19/make_v14_golden.py from the v1.4.0 build tree's own code).
REFERENCES = {
    'pf06_cases.json': '2491651e7dbef3841e1b2225ceee074f29d77d8a0f33d3bfa4e0243663325c2e',        # V15-PF06 cases.json
    'pf06_expected.csv': '9547d2607f91d6d2e43d3f1e098d77197d515fef12d800c88f704cecf8315de5',      # V15-PF06 expected.csv
    'pf06_pf043_fits.json': 'da3ee5238ae0f30f28707e8268409df5804f610abbcb229a8b5d455b868924e3',   # V15-PF06 pf043_fits.json
    'pf07_data.csv': '7f1c65daa213e3ad11ebf483e1ccb8d02d1a88e0da4c2e3dab98d6c7aa405a7f',          # V15-PF07 PF07_data.csv
    'pf07_completions.csv': '1aa4004f2ccb188382d0e5fc9e25b195cb771f175ecd6ff9f60ec2d9f887dad8',   # V15-PF07 PF07_completions.csv
    'pf07_expected.csv': '969222379e673958477af8650d86a8ef4e0aa7cbe62b662aadbcb382c100949b',      # V15-PF07 expected.csv
    'pf07_adverse.json': '6810a30f8c7c6bba04e40a61c06aeb4f4c7b69ead25cd26b95bcc99d220e07bd',      # V15-PF07 adverse.json
    'pf15_cases.json': '072eaa87dbace93301d683b34d1dcef8c5c9cc0b83eaa7f8bf1a81f3ce440caf',        # V15-PF15 cases.json
    'x19_prec_v14_golden.json': '8ea934081ba2617e1f8759d947a4efafba0a678078e4e519295bf7f8472b285e',  # make_v14_golden.py
}

# ---- ATA-216: PF06 tolerance classes (README of V15-PF06, predeclared) ---------------------------------------------------------
PF06_TOL = {'alg': (1e-12, 0.0), 'cond': (1e-6, 0.0), 'tail': (1e-10, 1e-14), 'tailp': (1e-10, 1e-300)}
SCALAR_KEYS = {'m': 'm', 'qbar': 'qbar', 'ubar': 'ubar', 'b': 'b', 't': 't', 'riv': 'riv', 'lambda': 'lambda_', 'df': 'df',
               'fmi': 'fmi', 'se': 'se', 'stat': 'stat', 'ci_low': 'ci_low', 'ci_high': 'ci_high', 'logp': 'log_p', 'p': 'p'}
WALD_KEYS = {'F': 'F', 'F_untruncated': 'F_untruncated', 'df1': 'df1', 'df2': 'df2', 'riv': 'riv', 'logp': 'log_p', 'p': 'p'}
POOLING_VERSION = 'sx-mi-pooling/1.0'
# number of reference values each family compares (a smaller number = a term, case or key not returned: never a pass)
N_SCALAR, N_VECTOR, N_CONTRAST, N_D1, N_D2 = 210, 264, 75, 62, 28
N_PER_IMP, N_POOLED = 165, 168
STRIP = ('status', 'reason', 'd1_status', 'd1_reason', 'what')   # predeclared outcomes / prose: never sent to the worker

# ---- ATA-217: PF07 configurations (V15-PF07 README; the route test's declarations) --------------------------------------------
MI_LABELS = {'grp': {'1': 'A', '2': 'B'}, 'arm3': {'1': 'Control', '2': 'Low', '3': 'High'}, 'ybin': {'0': 'No', '1': 'Yes'}}
MI_CONFIGS = {
    'C01': {'key': 't_one_sample', 'variables': {'dependent': ['y']}, 'options': {'mu': 0.0}},
    'C04': {'key': 't_paired', 'variables': {'first': ['post'], 'second': ['pre']}, 'options': {}},
    'C05': {'key': 'lm', 'variables': {'dependent': ['y'], 'predictors': ['x1', 'x2', 'grp', 'arm3']}, 'options': {},
            'contrasts': {'arm3High-arm3Low': {'arm3=High': 1, 'arm3=Low': -1}},
            'joint_tests': {'arm3': ['arm3=Low', 'arm3=High'], 'all': ['x1', 'x2', 'grp=B', 'arm3=Low', 'arm3=High']}},
    'C07': {'key': 'logistic', 'variables': {'dependent': ['ybin'], 'predictors': ['x1', 'grp']}, 'options': {},
            'joint_tests': {'all': ['x1', 'grp=B']}},
    'C08': {'key': 'glm_poisson', 'variables': {'dependent': ['count'], 'predictors': ['x1', 'grp'], 'exposure': ['time']},
            'options': {}},
}
MI_ROUTE = {'C01': 'MI-R01', 'C04': 'MI-R02', 'C05': 'MI-R03', 'C07': 'MI-R04', 'C08': 'MI-R05'}
MI_RATIO = {'C07': 'odds_ratio', 'C08': 'rate_ratio'}
MI_D1 = {'C05': ['arm3', 'all'], 'C07': ['all']}
TERM_NAMES = {'grp=B': 'grpB', 'arm3=Low': 'arm3Low', 'arm3=High': 'arm3High'}   # display term -> the oracle's plain-R name
# adverse controls: declared edits of the fixed completions (the rules of V15-PF07 gen_adverse.py); the expected outcomes are
# the predeclared ones of pf07_adverse.json (never sent to the worker)
MI_ADVERSE = {'AD1': {'config': 'C08', 'edit': {'imputation': 3, 'first_imputed': 'count', 'value': -1}},
              'AD3': {'config': 'C07', 'edit': {'imputation': 4, 'first_imputed': 'ybin', 'value': 2}},
              'AD6': {'config': 'C05', 'edit': {'imputation': 1, 'first_observed': 'y', 'add': 1e-9}},
              'AD8': {'config': 'C05', 'edit': {'keep_imputations': [1]}}}

# ---- ATA-218: PF15 cases (definitions = byte-exact entries of pf15_cases.json) -----------------------------------------------
EDU_CASES = ['V15-PF15-C01', 'V15-PF15-C04', 'V15-PF15-C05', 'V15-PF15-C11', 'V15-PF15-C40', 'V15-PF15-C43']
EDU_ROUTES = {'V15-PF15-C01': 'edu.t_one_sample', 'V15-PF15-C04': 'edu.t_paired', 'V15-PF15-C05': 'edu.anova_oneway',
              'V15-PF15-C11': 'edu.lm', 'V15-PF15-C40': 'edu.logistic', 'V15-PF15-C43': 'edu.glm_poisson'}
EDU_STATUS = 'EXACT_EQUIVALENT'
EDU_ABS = 1e-12    # V15-PF15 README: absolute floor
EDU_UNSAFE = ('install.packages(', 'system(', 'system2(', 'shell(', 'download.file(', 'source(', 'Sys.setenv(', 'unlink(',
              'file.remove(', 'setwd(')

# ---- ATA-219: the declared value grid (input x19_prec_values.csv) -----------------------------------------------------------
PREC_VALUES = (
    [('c%02d' % i, 'cell', v) for i, v in enumerate(
        [0.000123456, 1.23456789, -7.0001, 189.78, 12345.6789, 12345678.9, 0.5, 2 / 3, -0.00045678, 3.3e-12, 1e15, 0.0, -0.0,
         42.0, 1234567.0, 0.99996, 1e-300, 1.0000004, 123.4567891, -1e-07, 999.9996, 0.0012345], 1)]
    + [('p%02d' % i, 'p', v) for i, v in enumerate(
        [0.5, 0.049996, 0.05, 0.0500004, 0.0001, 9.99e-05, 1.234e-10, 2e-300, 5e-324, 0.0, 1.0, 0.99999, 0.010004, 0.0009996,
         0.1000004, 0.0999996, 0.00099999], 1)]
    + [('q%02d' % i, 'prob', v) for i, v in enumerate([0.99996, 4e-05, 0.5, 0.999999999, 1e-09], 1)]
    + [('g1_%d' % i, 'group:g1', v) for i, v in enumerate([1.00001, 1.00002, 1.00003], 1)]
    + [('g2_%d' % i, 'group:g2', v) for i, v in enumerate([10.0001, 10.0002, 10.00025], 1)]
    + [('l01', 'plog', 5e-324), ('l02', 'plog', 0.0)])
PREC_LOG10 = {'l01': -323.30627, 'l02': -400.5}
PREC_SPECIALS = {'none': '—', 'nan': 'n/e', 'inf': '∞', 'minus_inf': '−∞', 'true': 'yes', 'false': 'no'}
PREC_POLICY = {'mode': 'adaptive', 'sig': 4, 'max_sig': 8, 'decimals': 3, 'floor_decimals': 3, 'p_floor': 1e-300,
               'apply_to_exports': False}
ALPHA = (0.1, 0.05, 0.01, 0.001)


def _csv(p):
    with open(p, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def fixture_path(rel):
    return x17.fixture_path(rel)


def reference(name):
    """Bytes of a pinned archived reference (fail closed on any other bytes)."""
    b = (REF / FX / name).read_bytes()
    if hashlib.sha256(b).hexdigest() != REFERENCES[name]:
        raise contract.ContractError('X19 reference differs from its pinned SHA-256: ' + name)
    return b


# ---- derived worker inputs (declared rules; re-derived and compared by case_map()) -----------------------------------------
def derive_pool_inputs(cases: bytes, fits: bytes) -> bytes:
    """ATA-216 input: the PF06 inputs without the predeclared outcomes / prose (STRIP); the PF043 cases (source PF043) get the
    terms / Q / U of pf043_fits.json inline. Canonical JSON (sort_keys, indent 1, LF)."""
    c = json.loads(cases.decode('utf-8')); f = json.loads(fits.decode('utf-8'))
    out = {}
    for part in ('scalar', 'vector', 'd2'):
        rows = []
        for r in c[part]:
            r = {k: v for k, v in r.items() if k not in STRIP}
            if r.pop('source', None) == 'PF043':
                r.update(terms=f['terms'], Q=f['Q'], U=f['U'])
            rows.append(r)
        out[part] = rows
    return (json.dumps(out, indent=1, sort_keys=True) + '\n').encode('utf-8')


def derive_pf07_long(data: bytes, completions: bytes) -> bytes:
    """ATA-217 input: mice's long format with the original data as imputation 0: the completions' header, then every data
    row prefixed '0,<id>,' (empty cells = missing), then the completion rows; line ends kept as they are."""
    D = data.splitlines(keepends=True); C = completions.splitlines(keepends=True)
    hdr = C[0]
    if D[0] != b','.join(hdr.split(b',')[2:]):
        raise contract.ContractError('PF07 data / completions headers differ')
    return hdr + b''.join(b'0,' + ln.split(b',', 1)[0] + b',' + ln for ln in D[1:]) + b''.join(C[1:])


def prec_values_csv() -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['id', 'kind', 'value', 'log10_p'])
    for i, k, v in PREC_VALUES:
        w.writerow([i, k, repr(float(v)), repr(PREC_LOG10[i]) if i in PREC_LOG10 else ''])
    return buf.getvalue().encode('utf-8')


def edu_definitions():
    cases = {c['case_id']: c for c in json.loads(reference('pf15_cases.json').decode('utf-8'))['cases']}
    return [cases[c] for c in EDU_CASES]


DERIVED = {'ATA-216': lambda: derive_pool_inputs(reference('pf06_cases.json'), reference('pf06_pf043_fits.json')),
           'ATA-217': lambda: derive_pf07_long(reference('pf07_data.csv'), reference('pf07_completions.csv')),
           'ATA-219': prec_values_csv}


def case_map():
    out = []
    for r in _csv(CASE_MAP):
        r = dict(r); r['configuration'] = json.loads(r['configuration_json']); out.append(r)
    if [r['case_id'] for r in out] != IDS:
        raise contract.ContractError('X19 case map inventory differs from the declared case list')
    for r in out:
        b = fixture_path(r['fixture']).read_bytes()
        if hashlib.sha256(b).hexdigest() != r['dataset_sha256']:
            raise contract.ContractError('X19 fixture differs from its pinned SHA-256: ' + r['fixture'])
        if r['case_id'] in DERIVED and DERIVED[r['case_id']]() != b:
            raise contract.ContractError('X19 input is not the declared derivation of its references: ' + r['fixture'])
    if next(r for r in out if r['case_id'] == 'ATA-218')['configuration']['fields']['cases'] != edu_definitions():
        raise contract.ContractError('X19 ATA-218 definitions differ from the pinned V15-PF15 cases.json')
    return out


def load_contract(path=CONTRACT, ids=IDS):
    rows = _csv(path)
    keys = [(r['case_id'], r['check_id']) for r in rows]
    if len(keys) != len(set(keys)) or {r['case_id'] for r in rows} != set(ids):
        raise contract.ContractError('duplicate, undeclared or uncovered 1.9.0 contract check')
    return rows


class _Checks(x15._Checks):
    def records(self):
        rows = [r for r in load_contract() if r['case_id'] == self.case]
        extra = sorted(set(self.got) - {r['check_id'] for r in rows})
        if extra:
            raise contract.ContractError(f'{self.case}: undeclared checks evaluated: {extra}')
        return [{'case_id': self.case, 'check_id': r['check_id'], 'oracle': r['oracle'], 'policy': r['policy'], 'contract': VERSION,
                 **(self.got.get(r['check_id']) or {'verdict': 'MISSING', 'detail': 'no evidence for this check'})} for r in rows]


def _all_missing(ck, case, why):
    x17._all_missing(ck, case, why, load_contract())


# ---- number handling ------------------------------------------------------------------------------------------------------
def _num(v):
    return type(v) in (int, float) and math.isfinite(v)


def _val(v):
    """A worker-recorded number (the worker writes a non-finite double as {'exceptional_number': ...}); None stays None."""
    if isinstance(v, dict) and set(v) == {'exceptional_number'}:
        return {'nan': math.nan, 'positive_infinity': math.inf, 'negative_infinity': -math.inf}.get(v['exceptional_number'])
    if v == 'Inf':
        return math.inf
    if v == '-Inf':
        return -math.inf
    return float(v) if type(v) in (int, float) else None


def _ref_value(text):
    if text in ('Inf', '-Inf', 'NaN'):
        return float(text)
    return float(Fraction(text)) if '/' in text else float(text)


def _close(actual, expected, rel, abs_=0.0):
    a = _val(actual)
    if a is None or math.isnan(a):
        return False
    if math.isinf(expected) or math.isinf(a):
        return a == expected
    return abs(a - expected) <= max(abs_, rel * max(abs(a), abs(expected)))


# ---- ATA-216 ------------------------------------------------------------------------------------------------------------------
def _pf06_expected():
    out = {}
    for r in csv.DictReader(reference('pf06_expected.csv').decode('utf-8').splitlines()):
        out.setdefault(r['case'], {})[r['key']] = (r['expected'], r['tolerance_class'])
    return out


def _cmp_block(got, exp, keymap, bad, label):
    """Compare one recorded result block with its expected rows (status rows excluded); returns the number compared."""
    n = 0
    for key, (text, cls) in sorted(exp.items()):
        if cls == 'status':
            continue
        want = _ref_value(text)
        attr = keymap.get(key)
        if attr is None:
            bad.append(f'{label}.{key}: no mapping'); continue
        if key == 'p' and want == 0.0:            # p underflows in double precision: only log p carries the value
            if _val(got.get('p')) != 0.0:
                bad.append(f'{label}.p: {got.get("p")!r}, expected 0 (underflow)')
            n += 1; continue
        rel, ab = PF06_TOL[cls]
        if not _close(got.get(attr), want, rel, ab):
            bad.append(f'{label}.{key}: {got.get(attr)!r} vs {text} ({cls})')
        n += 1
    return n


def _pool216(A, d, refs, ck):
    c = 'ATA-216'; raw = d / 'raw'
    if not (raw / 'pooling.json').is_file():
        return _all_missing(ck, c, 'pooling.json not returned')
    g = A.load(raw / 'pooling.json')
    cases = json.loads(reference('pf06_cases.json').decode('utf-8'))
    exp = _pf06_expected()
    ck.put(f'{c}.version', g.get('pooling_version') == POOLING_VERSION, g.get('pooling_version'), POOLING_VERSION)
    sc, va, ve = g.get('scalar') or {}, g.get('vector') or {}, g.get('d2') or {}
    # scalar: every ok case against the reference, every adverse case its predeclared status and no number
    bad = []; n = 0
    for cs in cases['scalar']:
        r = sc.get(cs['id']) or {}
        if cs['status'] == 'ok':
            if r.get('status') != 'ok':
                bad.append(f'{cs["id"]}: status {r.get("status")!r}'); continue
            n += _cmp_block(r, exp.get(cs['id'], {}), SCALAR_KEYS, bad, cs['id'])
    ck.put(f'{c}.scalar', not bad and n == N_SCALAR, {'compared': n, 'problems': bad[:10]},
           'REF:pf06_expected.csv (classes alg / cond / tail / tailp), every ok scalar case')
    bad = []
    for cs in cases['scalar']:
        if cs['status'] == 'ok':
            continue
        r = sc.get(cs['id']) or {}
        if (r.get('status'), r.get('reason')) != (cs['status'], cs['reason']) or any(r.get(k) is not None for k in ('t', 'df', 'p', 'log_p', 'ci_low', 'ci_high')):
            bad.append({cs['id']: {k: r.get(k) for k in ('status', 'reason', 't', 'df', 'p', 'log_p')}})
    ck.put(f'{c}.scalar_adverse', not bad and len([x for x in cases['scalar'] if x['status'] != 'ok']) == 10, bad[:10],
           'REF:pf06_cases.json predeclared status / reason; t, df, p, log p, CI None')
    # S12 / S13: p underflows to 0, log p exact (60-digit reference)
    under = {k: (sc.get(k) or {}) for k in ('S12', 'S13')}
    ck.put(f'{c}.underflow', all(_val(r.get('p')) == 0.0 and _close(r.get('log_p'), _ref_value(exp[k]['logp'][0]), *PF06_TOL['tail'])
                                  and (_val(r.get('log_p')) or 0) < -1e6 for k, r in under.items()),
           {k: (r.get('p'), r.get('log_p')) for k, r in under.items()}, {k: ('0', exp[k]['logp'][0]) for k in under})
    # vector: pooled terms, full T, contrasts (and L'TL), D1, adverse
    bad = []; n = 0; bad_c = []; n_c = 0; bad_id = []; bad_d1 = []; n_d1 = 0
    for cs in cases['vector']:
        r = va.get(cs['id']) or {}
        if cs['status'] != 'ok':
            continue
        if r.get('status') != 'ok':
            bad.append(f'{cs["id"]}: status {r.get("status")!r}'); continue
        terms = r.get('terms') or []
        T = r.get('T') or []
        if not cs.get('d1_only'):
            for j, name in enumerate(terms):
                n += _cmp_block((r.get('scalars') or {}).get(name) or {}, exp.get(f'{cs["id"]}.{name}', {}), SCALAR_KEYS, bad, f'{cs["id"]}.{name}')
                for k, name2 in enumerate(terms):
                    text, cls = exp[cs['id']][f'T[{name},{name2}]']
                    rel, ab = PF06_TOL[cls]
                    if not (len(T) > j and len(T[j]) > k and _close(T[j][k], _ref_value(text), rel, ab)):
                        bad.append(f'{cs["id"]}.T[{name},{name2}]')
                    n += 1
            for ct in cs.get('contrasts', []):
                got = (r.get('contrasts') or {}).get(ct['id']) or {}
                n_c += _cmp_block(got, exp.get(f'{cs["id"]}.{ct["id"]}', {}), SCALAR_KEYS, bad_c, f'{cs["id"]}.{ct["id"]}')
                # SELF: the contrast's total variance is L'TL of the same pooled T (rel 1e-12)
                L = [float(x) for x in ct['L']]
                ltl = Fraction(0)
                for a in range(len(L)):
                    for b in range(len(L)):
                        ltl += Fraction(L[a]) * Fraction(_val(T[a][b])) * Fraction(L[b])
                if not _close(got.get('t'), float(ltl), 1e-12):
                    bad_id.append({f'{cs["id"]}.{ct["id"]}': (got.get('t'), float(ltl))})
        for sub in [terms] + cs.get('d1_subsets', []):
            lab = f'{cs["id"]}.D1[{",".join(sub)}]'
            got = (r.get('d1') or {}).get(lab) or {}
            e = exp.get(lab, {})
            if 'status' in e:
                if (got.get('status'), got.get('reason')) != (e['status'][0], e['reason'][0]) or got.get('F') is not None or got.get('p') is not None:
                    bad_d1.append(f'{lab}: {got.get("status")!r} / {got.get("reason")!r}')
                n_d1 += 1; continue
            if got.get('status') != 'ok':
                bad_d1.append(f'{lab}: status {got.get("status")!r}'); continue
            n_d1 += _cmp_block(got, e, WALD_KEYS, bad_d1, lab)
    ck.put(f'{c}.vector', not bad and n == N_VECTOR, {'compared': n, 'problems': bad[:10]},
           'REF:pf06_expected.csv: pooled terms and the full T of every ok vector case')
    ck.put(f'{c}.contrasts', not bad_c and n_c == N_CONTRAST, {'compared': n_c, 'problems': bad_c[:10]}, 'REF:pf06_expected.csv contrasts')
    ck.put(f'{c}.contrast_identity', not bad_id and n_c > 0, bad_id[:10], "SELF: contrast total variance = L'TL of the pooled T (rel 1e-12)")
    ck.put(f'{c}.d1', not bad_d1 and n_d1 == N_D1, {'compared': n_d1, 'problems': bad_d1[:10]},
           'REF:pf06_expected.csv D1 (Li et al. / Reiter), incl. the predeclared nonestimable VA7 / VA8')
    bad = []
    for cs in cases['vector']:
        if cs['status'] == 'ok':
            continue
        r = va.get(cs['id']) or {}
        if (r.get('status'), r.get('reason')) != (cs['status'], cs['reason']) or r.get('T') is not None or r.get('scalars'):
            bad.append({cs['id']: {k: r.get(k) for k in ('status', 'reason')}})
    ck.put(f'{c}.vector_adverse', not bad and len([x for x in cases['vector'] if x['status'] != 'ok']) == 5, bad,
           'REF:pf06_cases.json predeclared status / reason; no T, no pooled term')
    bad = []; n = 0
    for cs in cases['d2']:
        r = ve.get(cs['id']) or {}
        if cs['status'] != 'ok':
            if (r.get('status'), r.get('reason')) != (cs['status'], cs['reason']) or r.get('F') is not None:
                bad.append(f'{cs["id"]}: {r.get("status")!r} / {r.get("reason")!r}')
            continue
        if r.get('status') != 'ok':
            bad.append(f'{cs["id"]}: status {r.get("status")!r}'); continue
        n += _cmp_block(r, exp.get(cs['id'], {}), WALD_KEYS, bad, cs['id'])
    d203 = ve.get('D203') or {}
    trunc = _val(d203.get('F')) == 0.0 and (_val(d203.get('F_untruncated')) or 0) < 0 and _val(d203.get('p')) == 1.0
    ck.put(f'{c}.d2', not bad and n == N_D2 and trunc, {'compared': n, 'problems': bad[:10], 'D203': {k: d203.get(k) for k in ('F', 'F_untruncated', 'p')}},
           'REF:pf06_expected.csv D2 (mice D2.chisq); D203 truncated at 0 (F 0, untruncated < 0, p 1); adverse statuses')


# ---- ATA-217 ------------------------------------------------------------------------------------------------------------------
def _pf07_expected():
    out = {}
    for r in csv.DictReader(reference('pf07_expected.csv').decode('utf-8-sig').splitlines()):
        out.setdefault(r['config'], {})[r['key']] = float(r['expected'])
    return out


def _name(term, cid):
    return term if cid in ('C01', 'C04') else TERM_NAMES.get(term, term)


def _mi217(A, d, refs, ck):
    c = 'ATA-217'; raw = d / 'raw'
    if not (raw / 'mi_routes.json').is_file():
        return _all_missing(ck, c, 'mi_routes.json not returned')
    g = A.load(raw / 'mi_routes.json')
    recs = g.get('configs') or {}
    E = _pf07_expected()
    lock = []
    for cid, r in recs.items():
        v = (r.get('engine') or {}).get('versions') or {}
        lock += [f'{cid}: {p}' for p in x15._lock_problems(A, v.get('packages'), v.get('r_version'), d)]
    ck.put(f'{c}.runtime', bool(recs) and not lock and all(((r.get('engine') or {}).get('versions') or {}).get('packages', {}).get('mice') for r in recs.values()),
           lock or 'R and packages (mice included) of the run runtime pins', 'run runtime pins')
    st = {cid: {'status': (recs.get(cid) or {}).get('status'), 'schema': (recs.get(cid) or {}).get('schema'),
                'route': (recs.get(cid) or {}).get('route_id'), 'm': (recs.get(cid) or {}).get('m'),
                'crosscheck': str((recs.get(cid) or {}).get('native_crosscheck', ''))[:40]} for cid in MI_CONFIGS}
    ck.put(f'{c}.routes', all(s['status'] == 'ok' and s['schema'] == 'sx-mi-pooled-result/1.0' and s['route'] == MI_ROUTE[cid] and s['m'] == 5
                              and s['crosscheck'].startswith('mice::pool.scalar agrees') for cid, s in st.items()),
           st, {cid: {'status': 'ok', 'schema': 'sx-mi-pooled-result/1.0', 'route': MI_ROUTE[cid], 'm': 5} for cid in MI_CONFIGS})
    if not all(s['status'] == 'ok' for s in st.values()):
        return _all_missing(ck, c, 'a pooled route returned no result')
    bad_i = []; n_i = 0; bad_p = []; n_p = 0; bad_r = []; n_r = 0; bad_x = []
    for cid in MI_CONFIGS:
        rec = recs[cid]; exp = E[cid]
        for p in rec.get('per_imputation') or []:
            i = p.get('imputation')
            dfc = _val(p.get('df_com'))
            if not (p.get('status') == 'ok' and p.get('n') == exp[f'imp{i}.n'] and dfc is not None and _close(dfc, exp[f'imp{i}.dfcom'], 1e-12)):
                bad_i.append(f'{cid} imp{i}: status / n / df_com')
            n_i += 1
        if len(rec.get('per_imputation') or []) != 5:
            bad_i.append(f'{cid}: {len(rec.get("per_imputation") or [])} imputations')
        for t in rec.get('terms') or []:
            name = _name(t.get('term'), cid)
            for p in rec.get('per_imputation') or []:
                i = p.get('imputation')
                se = math.sqrt(exp[f'imp{i}.cov[{name},{name}]'])
                e = (p.get('estimates') or {}).get(t.get('term')); s = (p.get('se') or {}).get(t.get('term'))
                if not (_num(e) and abs(e - exp[f'imp{i}.{name}.est']) <= 1e-9 * se and _num(s) and abs(s - se) <= 1e-9 * se):
                    bad_i.append(f'{cid} imp{i} {name}: est {e!r} se {s!r}')
                n_i += 2
            pse = exp[f'pooled.{name}.se']
            for k in ('qbar', 'ubar', 'b', 't', 'df', 'riv', 'lambda', 'fmi', 'se', 'ci_low', 'ci_high'):
                want = exp[f'pooled.{name}.{k}']; got = _val(t.get(k))
                ok = got is not None and (abs(got - want) <= 1e-9 * pse if k in ('qbar', 'ci_low', 'ci_high') else
                                          (got == want if math.isinf(want) else abs(got - want) <= 1e-9 * abs(want)))
                if not ok:
                    bad_p.append(f'{cid} {name}.{k}: {t.get(k)!r} vs {want!r}')
                n_p += 1
            lp = exp[f'pooled.{name}.logp']
            if not (_num(t.get('log_p')) and abs(t['log_p'] - lp) <= max(1e-9 * abs(lp), 1e-12)):
                bad_p.append(f'{cid} {name}.logp: {t.get("log_p")!r} vs {lp!r}')
            n_p += 1
            if cid in MI_RATIO:
                ra = t.get('ratio') or {}
                for k, kk in (('estimate', 'ratio'), ('ci_low', 'ratio_low'), ('ci_high', 'ratio_high')):
                    want = exp[f'pooled.{name}.{kk}']
                    if not (_num(ra.get(k)) and ra[k] > 0 and abs(math.log(ra[k]) - math.log(want)) <= 1e-9 * max(1.0, pse)):
                        bad_r.append(f'{cid} {name}.{kk}: {ra.get(k)!r} vs {want!r}')
                    n_r += 1
                # SELF: the ratio scale is the inverse link of the pooled estimate and the pooled bounds (never a mean of
                # exponentiated per-imputation estimates)
                if not (_close(ra.get('estimate'), math.exp(_val(t.get('qbar'))), 1e-15) and _close(ra.get('ci_low'), math.exp(_val(t.get('ci_low'))), 1e-15)
                        and _close(ra.get('ci_high'), math.exp(_val(t.get('ci_high'))), 1e-15)):
                    bad_x.append(f'{cid} {name}: ratio is not exp(pooled qbar / bounds)')
        if cid in MI_RATIO and rec.get('ratio_name') != MI_RATIO[cid]:
            bad_x.append(f'{cid}: ratio_name {rec.get("ratio_name")!r}')
        if 'dfcom_declared' in exp and not _close(rec.get('df_com'), exp['dfcom_declared'], 1e-12):
            bad_x.append(f'{cid}: declared df_com {rec.get("df_com")!r} vs {exp["dfcom_declared"]!r}')
    ck.put(f'{c}.per_imputation', not bad_i and n_i == N_PER_IMP, {'compared': n_i, 'problems': bad_i[:10]},
           'REF:pf07_expected.csv class fit (estimate within 1e-9 SE, SE rel 1e-9, n, complete-data df)')
    ck.put(f'{c}.pooled', not bad_p and n_p == N_POOLED, {'compared': n_p, 'problems': bad_p[:10]},
           'REF:pf07_expected.csv class pool (qbar / CI within 1e-9 SE, other rel 1e-9, log p max(1e-9 |log p|, 1e-12))')
    ck.put(f'{c}.ratios', not bad_r and n_r == 18, {'compared': n_r, 'problems': bad_r[:10]},
           'REF:pf07_expected.csv odds / rate ratios and bounds (log scale within 1e-9 max(1, SE))')
    ck.put(f'{c}.ratio_rule', not bad_x, bad_x[:10], 'SELF: ratio = exp(pooled qbar), bounds = exp(pooled bounds) (rel 1e-15); declared complete-data df')
    bad = []; n = 0
    con = next((x for x in recs['C05'].get('contrasts') or [] if x.get('name') == 'arm3High-arm3Low'), {})
    e5 = E['C05']; se = e5['pooled.arm3High-arm3Low.se']
    if not (_num(con.get('qbar')) and abs(con['qbar'] - e5['pooled.arm3High-arm3Low.qbar']) <= 1e-9 * se):
        bad.append('C05 contrast qbar')
    for k in ('t', 'df', 'fmi', 'riv', 'lambda', 'ubar', 'b', 'se'):
        if not _close(con.get(k), e5[f'pooled.arm3High-arm3Low.{k}'], 1e-9):
            bad.append(f'C05 contrast {k}: {con.get(k)!r}')
    for cid, names in MI_D1.items():
        for nm in names:
            j = next((x for x in recs[cid].get('joint_tests') or [] if x.get('name') == nm), {})
            for k in ('F', 'df1', 'df2', 'riv'):
                if not _close(j.get(k), E[cid][f'D1[{nm}].{k}'], 1e-9):
                    bad.append(f'{cid} D1[{nm}].{k}: {j.get(k)!r}')
                n += 1
            if not _close(j.get('log_p'), E[cid][f'D1[{nm}].logp'], 1e-9):
                bad.append(f'{cid} D1[{nm}].logp: {j.get("log_p")!r}')
            n += 1
    ck.put(f'{c}.contrast_d1', not bad and n == 15, {'compared': n + 9, 'problems': bad[:10]},
           'REF:pf07_expected.csv: C05 contrast arm3 High - Low, D1 (mitml .D1, Reiter df) of C05 arm3 / all and C07 all (rel 1e-9)')
    adv = {a['id']: a for a in json.loads(reference('pf07_adverse.json').decode('utf-8'))}
    got = g.get('adverse') or {}
    bad = []
    for aid in MI_ADVERSE:
        r = got.get(aid) or {}
        want = (adv[aid]['status'], adv[aid]['reason'])
        if (r.get('status'), r.get('reason')) != want or r.get('terms') or (aid == 'AD1' and r.get('failed_imputations') != adv[aid]['failed_imputations']):
            bad.append({aid: {k: r.get(k) for k in ('status', 'reason', 'failed_imputations')}})
    ck.put(f'{c}.adverse', not bad and len(got) == len(MI_ADVERSE), bad,
           {aid: [adv[aid]['status'], adv[aid]['reason']] for aid in MI_ADVERSE})
    sf = recs['C05'].get('sample_flow') or {}
    ck.put(f'{c}.sample', sf.get('rows_in_view') == 160 and sf.get('analysed_per_imputation') == [160] * 5 and 0 < (sf.get('complete_cases_original') or 0) < 160
           and all(len(recs[cid].get('data_hashes') or []) == 5 for cid in MI_CONFIGS),
           {k: sf.get(k) for k in ('rows_in_view', 'complete_cases_original', 'analysed_per_imputation')},
           'every completed dataset analyses all 160 rows of the view; 5 data hashes per record')


# ---- ATA-218 ------------------------------------------------------------------------------------------------------------------
def table_value(res, table, column, row):
    """The cell of a stored typed result (to_dict form) selected as V15-PF15's harness does: the first table whose name is
    or starts with `table`; `row` an index (negative from the end) or a row label (row name or a string cell)."""
    for t in res.get('tables') or []:
        if t.get('name') == table or str(t.get('name')).startswith(table):
            rows = t.get('rows') or []; cols = t.get('columns') or []
            if isinstance(row, str):
                names = t.get('row_names') or []
                idx = names.index(row) if row in names else next((i for i, r in enumerate(rows) if any(isinstance(x, str) and x == row for x in r)), None)
                if idx is None:
                    return None
            else:
                idx = int(row)
            if column not in cols or not -len(rows) <= idx < len(rows):
                return None
            return rows[idx][cols.index(column)]
    return None


def _close_edu(a, b, rel):
    if not (_num(a) and _num(b)):
        return False
    return abs(a - b) <= max(EDU_ABS, rel * max(abs(a), abs(b)))


_STR = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|`(?:[^`\\]|\\.)*`')


def _unsafe_lines(code):
    """Executable lines calling an unsafe function (string literals, quoted names and comments removed first)."""
    out = []
    for ln in str(code).splitlines():
        s = _STR.sub('""', ln).split('#', 1)[0].strip()
        if not s:
            continue
        if any(u in s.replace(' ', '') for u in EDU_UNSAFE):
            out.append(ln[:120])
    return out


def _edu218(A, d, refs, ck):
    c = 'ATA-218'; raw = d / 'raw'
    if not (raw / 'edu_code.json').is_file():
        return _all_missing(ck, c, 'edu_code.json not returned')
    g = A.load(raw / 'edu_code.json')
    defs = {x['case_id']: x for x in edu_definitions()}
    recs = g.get('cases') or {}
    if sorted(recs) != sorted(EDU_CASES):
        ck.put(f'{c}.routes', False, sorted(recs), EDU_CASES)
        return _all_missing(ck, c, 'not every declared PF15 case returned')
    lock = []
    results = {}
    for cid in EDU_CASES:
        f = raw / recs[cid].get('result_file', '')
        r = A.load(f) if recs[cid].get('result_file') and f.is_file() else {}
        results[cid] = r
        lock += [f'{cid}: {p}' for p in x15._lock_problems(A, (r.get('engine') or {}).get('packages'), (r.get('engine') or {}).get('version'), d)]
    ck.put(f'{c}.runtime', all(results.values()) and not lock, lock or 'R and packages of the run runtime pins', 'run runtime pins')
    got = {cid: [results[cid].get('status'), recs[cid].get('edu_status'), recs[cid].get('route_id')] for cid in EDU_CASES}
    ck.put(f'{c}.routes', all(v[0] in ('ok', 'warning') and v[1] == EDU_STATUS and v[2] == EDU_ROUTES[cid] for cid, v in got.items()),
           got, {cid: ['ok', EDU_STATUS, EDU_ROUTES[cid]] for cid in EDU_CASES})
    bad = []
    for cid in EDU_CASES:
        r = recs[cid]; man = r.get('manifest') or {}
        text = json.dumps(man)
        if not (r.get('code_sha256') and r.get('code_sha256') == r.get('exported_sha256') and man.get('data_included') is True
                and man.get('data_file') == 'analysis_data.csv' and not any(p in text for p in (':\\\\', ':/', '/Users/', '\\\\Users\\\\'))):
            bad.append({cid: {'code': r.get('code_sha256'), 'exported': r.get('exported_sha256'), 'data_included': man.get('data_included'),
                              'data_file': man.get('data_file')}})
    ck.put(f'{c}.exported', not bad, bad, 'exported analysis.R = the shown code (SHA-256); consented data file analysis_data.csv; no absolute path in the manifest')
    unsafe = {cid: _unsafe_lines((raw / recs[cid]['code_file']).read_text(encoding='utf-8')) if recs[cid].get('code_file') and (raw / recs[cid]['code_file']).is_file() else ['code not returned']
              for cid in EDU_CASES}
    ck.put(f'{c}.safe_code', not any(unsafe.values()), {k: v for k, v in unsafe.items() if v},
           'no executable install / system / shell / download / source / setwd / file-removal line (R05; install lines are comments)')
    fr = {cid: {'returncode': recs[cid].get('returncode'), 'probe_written': recs[cid].get('probe_written'),
                'errors': [k for k, v in (recs[cid].get('values') or {}).items() if not isinstance(v, list)]} for cid in EDU_CASES}
    ck.put(f'{c}.fresh_r', all(v['returncode'] == 0 and v['probe_written'] is True and not v['errors'] for v in fr.values()), fr,
           'every exported script runs in a fresh Rscript --vanilla (exit 0) and every probe evaluates')
    bad = []; n = 0
    for cid in EDU_CASES:
        df_ = defs[cid]; vals = recs[cid].get('values') or {}
        for name, table, column, row, _expr in df_['compare']:
            v = vals.get(name)
            got_ = v[0] if isinstance(v, list) and len(v) == 1 else None
            want = table_value(results[cid], table, column, row)
            if not _close_edu(got_, want, df_['rel']):
                bad.append(f'{cid} {name}: R {v!r} vs app {want!r} ({table}/{column}/{row}, rel {df_["rel"]})')
            n += 1
    ck.put(f'{c}.agreement', not bad and n == 20, {'compared': n, 'problems': bad[:10]},
           'REF:pf15_cases.json compare lists: fresh-R value = the application\'s typed result cell within the declared rel (abs floor 1e-12)')


# ---- ATA-219 ------------------------------------------------------------------------------------------------------------------
def _shown(text):
    return html.unescape(str(text))


def _within(text, v):
    """display.parse of the shown text: within half a unit of the last shown digit of v (exact rational comparison)."""
    p = display.parse(_shown(text))
    if p[0] != 'num':
        return False, p
    return abs(Fraction(p[1]) - Fraction(v)) <= Fraction(p[2]) * (1 + Fraction(1, 10 ** 9)), p


def _prec219(A, d, refs, ck):
    c = 'ATA-219'; raw = d / 'raw'
    if not (raw / 'precision.json').is_file():
        return _all_missing(ck, c, 'precision.json not returned')
    g = A.load(raw / 'precision.json')
    pol = g.get('policy') or {}
    ck.put(f'{c}.policy', {k: pol.get(k) for k in PREC_POLICY} == PREC_POLICY and g.get('exact_view_before') is False,
           {'policy': {k: pol.get(k) for k in PREC_POLICY}, 'exact_view_before': g.get('exact_view_before')},
           {'policy': PREC_POLICY, 'exact_view_before': False})
    shown = g.get('shown') or {}; exact = g.get('exact') or {}; v14 = g.get('v14') or {}
    val = {i: float(v) for i, _k, v in PREC_VALUES}
    kind = {i: k for i, k, _v in PREC_VALUES}
    cells = [i for i in val if kind[i] == 'cell']; ps = [i for i in val if kind[i] == 'p']
    probs = [i for i in val if kind[i] == 'prob']; groups = [i for i in val if kind[i].startswith('group:')]
    half = {}; floor = {}
    for i in cells + groups:
        ok, p = _within(shown.get(i), val[i])
        half[i] = ok
        floor[i] = ok and display.precise_enough(p, val[i], False)
    ck.put(f'{c}.cells_half_unit', all(half.values()), {i: shown.get(i) for i, ok in half.items() if not ok} or len(half),
           'SELF: display.parse of each result cell lies within half a unit of its last shown digit (A3 display rule)')
    ck.put(f'{c}.cells_floor', all(floor.values()), {i: shown.get(i) for i, ok in floor.items() if not ok} or len(floor),
           'display.precise_enough (FABLE-W0-05-02): >= 3 decimals / 3-digit mantissa, integers exact')
    ph = {}; pf = {}
    for i in ps:
        s = display.parse(_shown(shown.get(i)))
        if s[0] == 'lt':
            ph[i] = val[i] < s[1]; pf[i] = ph[i]
        else:
            ok, p = _within(shown.get(i), val[i]); ph[i] = ok; pf[i] = ok and display.precise_enough(p, val[i], True)
    ck.put(f'{c}.p_half_unit', all(ph.values()), {i: shown.get(i) for i, ok in ph.items() if not ok} or len(ph),
           'SELF: each p cell within half a unit, or "< 1e-300" only for p below 1e-300')
    ck.put(f'{c}.p_floor', all(pf.values()), {i: shown.get(i) for i, ok in pf.items() if not ok} or len(pf),
           'display.precise_enough for p: >= 4 decimals / 2-digit mantissa')
    zero = [i for i in cells + ps + probs + groups if val[i] != 0 and display.parse(_shown(shown.get(i)))[:2] in (('num', 0.0),)]
    one = [i for i in ps + probs if val[i] < 1 and display.parse(_shown(shown.get(i)))[:2] == ('num', 1.0)]
    ck.put(f'{c}.never_zero', not zero and not one, {'zero': {i: shown.get(i) for i in zero}, 'one': {i: shown.get(i) for i in one}},
           'a nonzero value (p included) is never shown as 0; a p / probability below 1 never as 1')
    bad = {}
    for i in ps:
        s = display.parse(_shown(shown.get(i)))
        if s[0] != 'num':
            continue
        for a in ALPHA:
            if val[i] != a and abs(val[i] - a) <= 1e-3 * a and (s[1] == a or (s[1] < a) != (val[i] < a)):
                bad[i] = shown.get(i)
    ck.put(f'{c}.alpha_refs', not bad, bad, 'a p near an alpha level (0.1, 0.05, 0.01, 0.001) is never shown at or across it')
    bad = {}
    for i in probs:
        t = _shown(shown.get(i)); s = display.parse(t)
        # inside (0, 1) and within half a unit, or (A11: not representable inside the bounds within 8 significant digits)
        # the honest bound text '< 1' / '> 0'
        ok = (s[0] == 'num' and 0 < s[1] < 1 and _within(t, val[i])[0]) or (t == '< 1' and val[i] < 1) or (t == '> 0' and val[i] > 0)
        if not ok:
            bad[i] = shown.get(i)
    ck.put(f'{c}.bounds', not bad, bad, 'a probability strictly inside (0, 1) is shown strictly inside (0, 1) within half a unit, or as the bound "< 1" / "> 0"')
    bad = {}
    for gname in sorted({kind[i] for i in groups}):
        mem = [i for i in groups if kind[i] == gname]
        texts = [_shown(shown.get(i)) for i in mem]
        if len(set(texts)) != len(texts):
            bad[gname] = texts
    ck.put(f'{c}.distinct', not bad, bad, 'distinct values of one column are shown distinct (column expansion)')
    sp = {k: _shown(v) for k, v in (g.get('specials') or {}).items()}
    ck.put(f'{c}.specials', sp == PREC_SPECIALS, sp, PREC_SPECIALS)
    bad = {}
    for i in cells + ps:
        t = _shown(exact.get(i))
        try:
            ok = float(t) == val[i] and math.copysign(1, float(t)) == math.copysign(1, val[i])
        except ValueError:
            ok = False
        if not ok:
            bad[i] = exact.get(i)
    ck.put(f'{c}.exact_view', not bad and g.get('exact_view_after') is False, {'bad': bad, 'exact_view_after': g.get('exact_view_after')},
           'View > Exact values: every cell text parses back to the identical double (sign of zero included); the view is reset')
    golden = json.loads(reference('x19_prec_v14_golden.json').decode('utf-8'))
    want = golden.get('cells') or {}
    bad = {i: [v14.get(i), want.get(i)] for i in cells + ps if v14.get(i) != want.get(i)}
    ck.put(f'{c}.v14_profile', bool(want) and not bad, bad or len(want),
           'REF:x19_prec_v14_golden.json: inside numfmt.v14_profile() (stored / exported text) the cell text = the v1.4.0 fmt_cell output')
    pl = {i: _shown(shown.get(i)) for i in val if kind[i] == 'plog'}
    wl = {i: '< 1e-300 (log10 p = %.2f)' % PREC_LOG10[i] for i in pl}
    ck.put(f'{c}.log_tail', pl == wl, pl, wl)


EVALUATORS = {'ATA-216': _pool216, 'ATA-217': _mi217, 'ATA-218': _edu218, 'ATA-219': _prec219}


def evaluate(c, d, case, refs, worker_sha=None, module_root=None, process_required=True):
    """A1 evaluation of one ATA-CONTRACT-1.9.0 case from its returned raw evidence."""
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
    n = {v: len([r for r in recs if r['verdict'] == v]) for v in ('PASS', 'FAIL', 'MISSING')}
    cs = {'contract': VERSION, 'checks': len(recs), 'pass': n['PASS'], 'fail': n['FAIL'], 'missing': n['MISSING'], 'decision_pending': 0}
    status = 'FAIL' if n['FAIL'] else 'INCOMPLETE' if n['MISSING'] else 'CONTRACT_PASS'
    return {'case_id': c, 'status': status, 'n_used': None, 'anchors': 0, 'passed': 0, 'messages': [], 'unexpected_r_output': [],
            'contract': cs, 'decisions_pending': []}, []
