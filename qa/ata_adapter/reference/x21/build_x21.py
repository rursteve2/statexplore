"""Build the ATA-CONTRACT-1.11.0 reference data (adapter 0.12.0) from the v1.7.0 synthetic inputs and the frozen,
independent oracle references (workstream oracle, tests/fixtures/v170/oracle; pure NumPy/SciPy, lavaan never imported).

    python reference/x21/build_x21.py            (repository root = two levels above qa/)

Single source of every 1.11.0 case, sub-configuration and check (CASES / _checks below). It writes, deterministically:
  reference/x21/fixtures/x21_<case>.json   the case input bundle {"datasets": {name: CSV text}} = byte copies of the
                                           v1.7.0 synthetic inputs (tests/fixtures/v170/inputs, inputs_oracle)
  reference/x21/refs/<name>                byte copies of the frozen oracle references (tests/fixtures/v170/oracle)
  reference/x21/X21_Case_Map.csv           case_id, fixture, dataset_sha256, configuration_json
  reference/x21/X21_Checks.csv             every check row (data-driven evaluation, controller/x21.py)
  reference/x21/X21_References.csv         reference file -> SHA-256 (pinned again in controller/x21.py)
  reference/contracts/ATA_Contract_v1_11_0.csv   case_id, check_id, oracle, policy, description (one row per check id)

Tolerance tiers = docs/v1.7.0/PLAN.md "Test coverage" (predeclared 2026-12-23, never widened), applied exactly as the
v1.7.0 workstream tests apply them (tests/test_v170_cfa_oracle.py, test_v170_path_models.py):
  abs:1e-10   algebra (implied covariance entries of a fully fixed model vs the hand-exact fractions)
  abs:1e-6    ML / MLR point estimates, SE and the Wald CI built from them, defined effects (est, delta SE)
  fit:1e-6    fit statistics: |a - o| / |o| <= 1e-6 (|a - o| when o = 0), or |a - o| <= 1e-10
  abs:1e-5    WLSMV vs the independent DWLS reference ('outer' NACOV variant, WS_CFA_NOTES.md 0.1)
  exact       equality (counts, ids, option literals)
Predeclared variants (PLAN.md): ML SE = se_observed; MLR SE = se_robust_huber_white_observed_bread; MLR scaled test =
the corrected oracle variant lavaan_yb_mplus (DEV-170-03; the old predeclared variant is NOT lavaan's statistic and is not
used here); WLSMV = 'outer'. R-REPLAY VERIFIED ONLY (no independent reference, never compared here): WLSMV robust SE and
test statistics (DEV-170-B02), MLR scaled test with FIML, ordinal multigroup threshold tests.
"""
import csv, hashlib, io, json, sys
from pathlib import Path

QA = Path(__file__).resolve().parents[2]          # qa/ata_adapter
REPO = QA.parents[1]
FX = REPO / 'tests/fixtures/v170'
OUT = QA / 'reference/x21'
CONTRACT = QA / 'reference/contracts/ATA_Contract_v1_11_0.csv'

REFS = {  # reference name -> frozen oracle file (byte copy)
    'b01_d01_population.json': 'oracle/b01_d01_population.json',
    'b02_continuous.json': 'oracle/b02_continuous.json',
    'b04_ordinal.json': 'oracle/b04_ordinal.json',
    'c06_latent_mediation.json': 'oracle/c06_latent_mediation.json',
}
DATA = {'continuous.csv': 'inputs/continuous.csv', 'ordinal.csv': 'inputs/ordinal.csv',
        'c06_parallel.csv': 'inputs_oracle/c06_parallel.csv', 'c06_serial.csv': 'inputs_oracle/c06_serial.csv'}
CFA = 'A =~ a1 + a2 + a3\nB =~ b1 + b2 + b3\n'
ITEMS = ('a1', 'a2', 'a3', 'b1', 'b2', 'b3')
LOADS = (0.8, 0.7, 0.6, 0.85, 0.75, 0.65)
B01_MODEL = ('A =~ 0.8*a1 + 0.7*a2 + 0.6*a3\nB =~ 0.85*b1 + 0.75*b2 + 0.65*b3\nA ~~ 1*A\nB ~~ 1*B\nA ~~ 0.4*B\n'
             + ''.join(f'{v} ~~ {1 - l * l!r}*{v}\n' for v, l in zip(ITEMS, LOADS)))
LAT4 = {'X': ['x1', 'x2', 'x3'], 'M1': ['m1', 'm2', 'm3'], 'M2': ['w1', 'w2', 'w3'], 'Y': ['y1', 'y2', 'y3']}
CONT = {v: 'continuous' for v in ITEMS}
ORD = {v: 'ordinal' for v in ITEMS}


def _imported_interaction():
    """The stored-model form of a latent interaction (a project file / import; never validated before the engine)."""
    return {'schema': 'sx-sem-model/1', 'params': [
        *[{'op': '=~', 'lhs': f, 'rhs': i, 'value': None, 'label': None, 'start': None}
          for f, ii in (('A', ('a1', 'a2', 'a3')), ('B', ('b1', 'b2'))) for i in ii],
        {'op': '~', 'lhs': 'b3', 'rhs': 'A', 'value': None, 'label': None, 'start': None},
        {'op': '~', 'lhs': 'b3', 'rhs': 'B', 'value': None, 'label': None, 'start': None},
        {'op': '~', 'lhs': 'b3', 'rhs': 'A:B', 'value': None, 'label': None, 'start': None}],
        'defined': [], 'constraints': [], 'options': {}, 'meta': {}}


CASES = {   # case -> (family, datasets, subs); every sub names its dataset, entry and measures (declared, never inferred)
    'ATA-228': ('CFA ML (continuous indicators)', ['continuous.csv'], [
        {'sub': 'b01_fixed_population', 'dataset': 'continuous.csv', 'entry': 'sem_fit', 'measures': CONT,
         'syntax': B01_MODEL, 'options': {}},
        {'sub': 'ml_marker', 'dataset': 'continuous.csv', 'entry': 'sem_fit', 'measures': CONT, 'syntax': CFA,
         'options': {}}]),
    'ATA-229': ('CFA MLR (robust SE, Yuan-Bentler scaled test)', ['continuous.csv'], [
        {'sub': 'mlr_marker', 'dataset': 'continuous.csv', 'entry': 'sem_fit', 'measures': CONT, 'syntax': CFA,
         'options': {'estimator': 'MLR'}}]),
    'ATA-230': ('ordinal CFA WLSMV (thresholds, DWLS)', ['ordinal.csv'], [
        {'sub': 'wlsmv_stdlv', 'dataset': 'ordinal.csv', 'entry': 'sem_fit', 'measures': ORD, 'syntax': CFA,
         'options': {'estimator': 'WLSMV', 'ordered': list(ITEMS), 'scaling': 'unit_variance'}},
        {'sub': 'ordinal_fiml_refused', 'dataset': 'ordinal.csv', 'entry': 'sem_fit', 'measures': ORD, 'syntax': CFA,
         'options': {'estimator': 'WLSMV', 'ordered': list(ITEMS), 'missing': 'fiml'}}]),
    'ATA-231': ('latent mediation (defined indirect / total effects)', ['c06_parallel.csv', 'c06_serial.csv'], [
        {'sub': 'parallel', 'dataset': 'c06_parallel.csv', 'entry': 'sem_mediation', 'measures': {},
         'spec': {'x': 'X', 'mediators': ['M1', 'M2'], 'y': 'Y', 'measurement': LAT4}},
        {'sub': 'serial', 'dataset': 'c06_serial.csv', 'entry': 'sem_mediation', 'measures': {},
         'spec': {'x': 'X', 'mediators': ['M1', 'M2'], 'y': 'Y', 'serial': True, 'measurement': LAT4}}]),
    'ATA-232': ('multigroup invariance step (configural -> metric)', ['continuous.csv'], [
        {'sub': 'configural', 'dataset': 'continuous.csv', 'entry': 'sem_fit', 'measures': {**CONT, 'group': 'nominal'},
         'syntax': CFA, 'options': {'group': 'group'}},
        {'sub': 'metric', 'dataset': 'continuous.csv', 'entry': 'sem_fit', 'measures': {**CONT, 'group': 'nominal'},
         'syntax': CFA, 'options': {'group': 'group', 'group_equal': ['loadings']}}]),
    'ATA-233': ('latent interaction refused (deferred; no reduced model fitted)', ['continuous.csv'], [
        {'sub': 'syntax_interaction', 'dataset': 'continuous.csv', 'entry': 'sem_fit', 'measures': CONT,
         'syntax': 'A =~ a1 + a2 + a3\nB =~ b1 + b2\nb3 ~ A + B + A:B\n', 'options': {}},
        {'sub': 'imported_interaction', 'dataset': 'continuous.csv', 'entry': 'sem_import', 'measures': CONT,
         'model': _imported_interaction()}]),
}
IDS = list(CASES)
COLS = ['case_id', 'check_id', 'sub', 'kind', 'path', 'ref', 'tol', 'description']


def _ref(name):
    return json.loads((FX / REFS[name]).read_bytes().decode('utf-8'))


def _lavkey(lav, group):
    """oracle 'lavaan' text + oracle group -> the worker's parameter key (lhs op rhs @ group index, 1-based)."""
    for op in ('=~', '~~', '~1', '~'):
        if op in lav:
            lhs, rhs = (x.strip() for x in lav.split(op, 1))
            if op == '~~':
                lhs, rhs = sorted((lhs, rhs))     # symmetric: the worker keys a covariance by its sorted names
            return f'{lhs}{op}{rhs}@{group}'
    raise ValueError(lav)


def _gi(g, groups):
    return 1 if g == 'all' else groups.index(g) + 1


def _params(rows, case, sub, ref, var, se_key, ci_key, tol, cid, what, skip_means=False):
    o = _ref(ref)
    for k in var.split('|'):
        o = o[k]
    groups = o['groups']
    for i, q in enumerate(o['parameters']):
        for cell in q['cells']:
            lav = cell['lavaan']
            if skip_means and '~1' in lav:
                continue
            key = _lavkey(lav, _gi(cell['group'], groups))
            path = f'record|parameters|key={key}'
            rp = f'{ref}#{var}|parameters|{i}'
            rows.append((case, f'{case}.{cid}_est', sub, 'value', path + '|est', rp + '|est', tol, f'{what}: estimates vs oracle'))
            if se_key:
                rows.append((case, f'{case}.{cid}_se', sub, 'value', path + '|se', rp + '|' + se_key, tol, f'{what}: SE ({se_key})'))
            if ci_key:
                rows.append((case, f'{case}.{cid}_ci', sub, 'value', path + '|ci_lower', rp + f'|{ci_key}|0', tol, f'{what}: Wald CI ({ci_key})'))
                rows.append((case, f'{case}.{cid}_ci', sub, 'value', path + '|ci_upper', rp + f'|{ci_key}|1', tol, f'{what}: Wald CI ({ci_key})'))


ML_FIT = {'chisq': 'chisq', 'df': 'df', 'pvalue': 'pvalue', 'baseline.chisq': 'baseline_chisq', 'baseline.df': 'baseline_df',
          'cfi': 'cfi', 'tli': 'tli', 'rmsea': 'rmsea_N', 'rmsea.ci.lower': 'rmsea_N_ci90|lower', 'rmsea.ci.upper': 'rmsea_N_ci90|upper',
          'npar': 'npar', 'logl': 'loglik', 'unrestricted.logl': 'loglik_saturated'}


def _fit(rows, case, sub, ref, var, cid, what, mapping=ML_FIT):
    for app, ora in mapping.items():
        rows.append((case, f'{case}.{cid}', sub, 'value', f'record|fit|{app}', f'{ref}#{var}|{ora}', 'fit:1e-6', f'{what}: {app} vs oracle'))


def _checks():
    rows = []
    E = lambda case, cid, sub, path, lit, desc: rows.append((case, f'{case}.{cid}', sub, 'value', path, 'EXACT:' + json.dumps(lit), 'exact', desc))
    # ---- ATA-228 ML
    c = 'ATA-228'
    rows.append((c, f'{c}.fitted', 'b01_fixed_population', 'fitted', '', 'EXACT:fitted', 'exact', 'fully fixed B01 model fitted (state fitted, OK / WARNING)'))
    b1 = _ref('b01_d01_population.json')
    for i, e in enumerate(b1['entries_lower_triangle']):
        rows.append((c, f'{c}.implied', 'b01_fixed_population', 'value', f"record|implied|0|{e['row']},{e['col']}",
                     f'b01_d01_population.json#entries_lower_triangle|{i}|hand_exact', 'abs:1e-10',
                     'B01: all 21 implied entries (incl. a1,a2 = .56 and a1,b1 = .272) vs the hand-exact fractions'))
    rows.append((c, f'{c}.fitted', 'ml_marker', 'fitted', '', 'EXACT:fitted', 'exact', 'ML marker CFA fitted'))
    E(c, 'n', 'ml_marker', 'record|analysis_n', 1200, 'analysis N = 1200 (complete continuous.csv)')
    E(c, 'options', 'ml_marker', 'record|lavaan_options|information', ['observed', 'observed'], 'predeclared variant: observed information')
    _params(rows, c, 'ml_marker', 'b02_continuous.json', 'single_marker', 'se_observed', 'ci95_observed', 'abs:1e-6', 'ml', 'B02 ML marker')
    _fit(rows, c, 'ml_marker', 'b02_continuous.json', 'single_marker', 'fit', 'B02 ML')
    # ---- ATA-229 MLR
    c = 'ATA-229'
    rows.append((c, f'{c}.fitted', 'mlr_marker', 'fitted', '', 'EXACT:fitted', 'exact', 'MLR marker CFA fitted'))
    E(c, 'options', 'mlr_marker', 'record|lavaan_options|se', 'robust.huber.white', 'robust Huber-White SE requested')
    _params(rows, c, 'mlr_marker', 'b02_continuous.json', 'single_marker', 'se_robust_huber_white_observed_bread',
            'ci95_robust_observed_bread', 'abs:1e-6', 'mlr', 'B02 MLR (observed bread)')
    _fit(rows, c, 'mlr_marker', 'b02_continuous.json', 'single_marker', 'fit_standard', 'B02 MLR standard test',
         {k: v for k, v in ML_FIT.items() if k in ('chisq', 'df', 'logl', 'cfi', 'tli', 'rmsea')})
    _fit(rows, c, 'mlr_marker', 'b02_continuous.json', 'single_marker|mlr|scaling_variants|lavaan_yb_mplus', 'fit_scaled',
         'B02 MLR Yuan-Bentler (corrected oracle variant lavaan_yb_mplus, DEV-170-03)',
         {'chisq.scaling.factor': 'scaling_factor', 'chisq.scaled': 'chisq_scaled', 'pvalue.scaled': 'pvalue_scaled',
          'baseline.chisq.scaled': 'baseline_chisq_scaled', 'cfi.scaled': 'cfi_scaled', 'tli.scaled': 'tli_scaled',
          'rmsea.scaled': 'rmsea_scaled_N'})
    # ---- ATA-230 WLSMV
    c = 'ATA-230'
    rows.append((c, f'{c}.fitted', 'wlsmv_stdlv', 'fitted', '', 'EXACT:fitted', 'exact', 'WLSMV ordinal CFA fitted'))
    E(c, 'ordinal', 'wlsmv_stdlv', 'record|ordinal|link', 'probit', 'probit link')
    E(c, 'ordinal', 'wlsmv_stdlv', 'record|ordinal|parameterization', 'delta', 'delta parameterization')
    E(c, 'ordinal', 'wlsmv_stdlv', 'record|ordinal|thresholds_increasing', True, 'thresholds increasing')
    E(c, 'options', 'wlsmv_stdlv', 'record|lavaan_options|estimator', 'DWLS', 'DWLS estimator (WLSMV)')
    b4 = _ref('b04_ordinal.json')
    for v in ITEMS:
        E(c, 'levels', 'wlsmv_stdlv', f'record|ordinal|items|variable={v}|levels', [str(x) for x in b4['levels_present'][v]],
          'five ordered levels present per item (oracle levels_present)')
    out = b4['wlsmv_variants']['outer']
    for ti, t in enumerate(out['thresholds']):
        for k in range(len(t['thresholds'])):
            rows.append((c, f'{c}.thresholds', 'wlsmv_stdlv', 'value', f"record|parameters|key={t['variable']}/t{k + 1}@1|est",
                         f'b04_ordinal.json#wlsmv_variants|outer|thresholds|{ti}|thresholds|{k}', 'abs:1e-5',
                         'thresholds vs the independent DWLS reference (outer)'))
    for qi, q in enumerate(out['parameters_stdlv']):
        lab = q['label']
        key = (f"{'A' if lab[-2] == 'a' else 'B'}=~{lab[-2:]}@1") if lab.startswith('lambda') else 'A~~B@1'
        rows.append((c, f'{c}.dwls_est', 'wlsmv_stdlv', 'value', f'record|parameters|key={key}|est',
                     f'b04_ordinal.json#wlsmv_variants|outer|parameters_stdlv|{qi}|est', 'abs:1e-5',
                     'standardized-latent loadings / factor correlation vs DWLS reference'))
        if q.get('residual_variance_implied') is not None:
            rows.append((c, f'{c}.dwls_est', 'wlsmv_stdlv', 'value', f'record|parameters|key={lab[-2:]}~~{lab[-2:]}@1|est',
                         f'b04_ordinal.json#wlsmv_variants|outer|parameters_stdlv|{qi}|residual_variance_implied', 'abs:1e-5',
                         'implied residual variances (delta) vs DWLS reference'))
    for app, ora in (('scaling_factor', 'scaled_shifted|scaling_factor_1_over_a'), ('shift', 'scaled_shifted|shift'), ('trace_UGamma', 'trace_UGamma')):
        rows.append((c, f'{c}.scaled_shifted', 'wlsmv_stdlv', 'value', f'record|tests|test=scaled.shifted|{app}',
                     f'b04_ordinal.json#wlsmv_variants|outer|{ora}', 'abs:1e-5', 'scaled-shifted a, shift and tr(U Gamma) vs outer'))
    rows.append((c, f'{c}.fiml_refused', 'ordinal_fiml_refused', 'refusal', '', 'EXACT:sem.options.ordinal_fiml', 'exact',
                 'ordinal FIML refused before R (typed id, alternative, no estimates, no R request)'))
    # ---- ATA-231 latent mediation
    c = 'ATA-231'
    for sub, var, names in (('parallel', 'parallel_lavaan_default', {'ind_1': 'ind_M1', 'ind_2': 'ind_M2', 'ind_total': 'indirect_total', 'total': 'total'}),
                            ('serial', 'serial_lavaan_default', {'ind_1': 'ind_M1', 'ind_2': 'ind_M2', 'ind_1_2': 'ind_serial', 'ind_total': 'indirect_total', 'total': 'total'})):
        rows.append((c, f'{c}.fitted', sub, 'fitted', '', 'EXACT:fitted', 'exact', f'{sub} latent mediation fitted'))
        _params(rows, c, sub, 'c06_latent_mediation.json', var, 'se_observed', None, 'abs:1e-6', 'params', f'C06 {sub}', skip_means=True)
        E(c, 'effects_verified', sub, 'record|defined_effects|verified', True, 'defined effects = products / sums of the path estimates (1e-10)')
        for app, orc in names.items():
            for f, k in (('est', 'est'), ('se', 'se_observed')):
                rows.append((c, f'{c}.effects', sub, 'value', f'record|defined_effects|effects|name={app}|{f}',
                             f'c06_latent_mediation.json#{var}|defined|{orc}|{k}', 'abs:1e-6', f'C06 {sub}: defined effect {app} ({f}) vs oracle'))
    # ---- ATA-232 invariance step
    c = 'ATA-232'
    for sub, var in (('configural', 'mg_configural'), ('metric', 'mg_metric')):
        rows.append((c, f'{c}.fitted', sub, 'fitted', '', 'EXACT:fitted', 'exact', f'{sub} two-group fit'))
        _params(rows, c, sub, 'b02_continuous.json', var, 'se_observed', None, 'abs:1e-6', sub, f'B02 {var}')
        _fit(rows, c, sub, 'b02_continuous.json', var, f'{sub}_fit', f'B02 {var}',
             {k: v for k, v in ML_FIT.items() if k in ('chisq', 'df', 'pvalue', 'npar', 'logl', 'cfi', 'tli', 'rmsea')})
    E(c, 'groups', 'metric', 'record|nobs', _ref('b02_continuous.json')['mg_metric']['n_per_group'], 'per-group N')
    # ---- ATA-233 latent interaction refused
    c = 'ATA-233'
    for sub in ('syntax_interaction', 'imported_interaction'):
        rows.append((c, f'{c}.refused', sub, 'refusal', '', 'EXACT:sem.model.latent_interaction', 'exact',
                     f'{sub}: latent interaction refused with the typed id (deferred), no estimates, no R request (no reduced model)'))
    return rows


def _write(p, b):
    p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b)


def _csv(rows, cols):
    s = io.StringIO(); w = csv.writer(s, lineterminator='\n'); w.writerow(cols); w.writerows(rows); return s.getvalue().encode('utf-8')


def outputs():
    out = {}
    for name, src in REFS.items():
        out[f'refs/{name}'] = (FX / src).read_bytes()
    cmap = []
    for case, (family, datasets, subs) in CASES.items():
        bundle = {'datasets': {d: (FX / DATA[d]).read_bytes().decode('utf-8') for d in datasets}}
        b = (json.dumps(bundle, indent=1, sort_keys=True) + '\n').encode('utf-8')
        out[f'fixtures/x21_{case}.json'] = b
        cfg = {'family': family, 'kind': 'sem_capture', 'measures': {}, 'fields': {'subs': subs}}
        cmap.append((case, f'x21/fixtures/x21_{case}.json', hashlib.sha256(b).hexdigest(), json.dumps(cfg, sort_keys=True)))
    out['X21_Case_Map.csv'] = _csv(cmap, ['case_id', 'fixture', 'dataset_sha256', 'configuration_json'])
    rows = _checks()
    out['X21_Checks.csv'] = _csv(rows, COLS)
    out['X21_References.csv'] = _csv([(n, 'tests/fixtures/v170/' + s, hashlib.sha256(out[f'refs/{n}']).hexdigest()) for n, s in REFS.items()],
                                     ['reference', 'source', 'sha256'])
    seen, con = set(), []
    for r in rows:
        if r[1] not in seen:
            seen.add(r[1])
            oracle = r[5] if r[5].startswith('EXACT:') else 'REF:' + r[5].split('#')[0]
            con.append((r[0], r[1], oracle, r[6], r[7]))
    out['../contracts/ATA_Contract_v1_11_0.csv'] = _csv(con, ['case_id', 'check_id', 'oracle', 'policy', 'description'])
    return out


def check():
    return sorted(k for k, b in outputs().items() if not (OUT / k).is_file() or (OUT / k).read_bytes() != b)


if __name__ == '__main__':
    if sys.argv[1:] == ['--check']:
        bad = check(); print('stale:', bad) if bad else print('X21 reference data reproduced'); sys.exit(1 if bad else 0)
    for k, b in outputs().items():
        _write((OUT / k).resolve(), b)
    print('written', len(outputs()), 'files; checks', len(_checks()))
