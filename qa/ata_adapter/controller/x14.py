"""ATA-CONTRACT-1.4 / 1.4.1 / 1.4.2 / 1.4.3: evaluation of the NEW cases (ATA-101 ... ATA-114, ATA-R02) added for the Alpha.3 W1 methods.

Revision 1.4.1 (adapter 0.4.1) = 1.4 unchanged + reference/contracts/ATA_Contract_v1_4_1.csv (additive: typed records of
ATA-108 / ATA-109, the ATA-102 emmeans note stored with and shown under its table). An adapter-0.4.0 archive is replayed
under 1.4 (x14.revision, review.py --legacy). Revision 1.4.2 (adapter 0.4.2) = 1.4.1 + ATA_Contract_v1_4_2.csv (additive:
every dual-leg GLM reference key of ATA-110 / ATA-111, oracle X142:, p tails under the log-p rule; ALPHA3-AUD21-05).
Revision 1.4.3 (adapter 0.4.3) = 1.4.1 + ATA_Contract_v1_4_3.csv in place of the 1.4.2 file: the same GLM keys, oracle X143:,
with the tolerance of the declared convergence criterion where it moves a key (integrator decision on ATA-X14-F04).

Revision 1.4 = ATA-CONTRACT-1.3 (reference/contracts/ATA_Contract_v1.csv, cases ATA-001 ... ATA-008, ATA-R01; evaluated
by controller/contract.py, unchanged) + reference/contracts/ATA_Contract_v1_4.csv (this module). Expected values come
only from the frozen 1.4 references (reference/x14: dual-leg R + NumPy/SciPy/statsmodels values, rosters, bootstrap
draws) and archived PF keys read from the pinned fixture archive; nothing is computed from the application output.

Verdicts per check as in 1.3: PASS | FAIL | MISSING (surface or value absent: coverage gap, never a pass) | plus
NOT_DISPLAYED_BY_DESIGN for the A3 display of a value the page does not show (reported, never a pass).
"""
import csv, json, math, re, sys
from pathlib import Path

from controller import contract, display

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'ATA-CONTRACT-1.4.3'   # 1.4.1 + ATA_Contract_v1_4_3.csv (the GLM keys of 1.4.2 with the declared-control tolerance)
VERSION_14 = 'ATA-CONTRACT-1.4'
VERSION_141 = 'ATA-CONTRACT-1.4.1'
VERSION_142 = 'ATA-CONTRACT-1.4.2'
REVISIONS = (VERSION_14, VERSION_141, VERSION_142, VERSION)
CONTRACT = ROOT / 'reference/contracts/ATA_Contract_v1_4.csv'
CONTRACT_141 = ROOT / 'reference/contracts/ATA_Contract_v1_4_1.csv'
CONTRACT_142 = ROOT / 'reference/contracts/ATA_Contract_v1_4_2.csv'
CONTRACT_143 = ROOT / 'reference/contracts/ATA_Contract_v1_4_3.csv'
EXPECTED = ROOT / 'reference/x14/ATA_X14_expected.csv'
EXPECTED_142 = ROOT / 'reference/x14/ATA_X142_glm_expected.csv'
EXPECTED_143 = ROOT / 'reference/x14/ATA_X143_glm_expected.csv'
ROSTERS = ROOT / 'reference/x14/ATA_X14_rosters.csv'
DRAWS = ROOT / 'reference/x14/ATA_X14_boot_draws.csv'
CASE_MAP = ROOT / 'reference/x14/X14_Case_Map.csv'
FILES_14 = {'contract_x14_sha256': CONTRACT, 'x14_expected_sha256': EXPECTED, 'x14_rosters_sha256': ROSTERS,
            'x14_draws_sha256': DRAWS, 'x14_case_map_sha256': CASE_MAP}          # what a 1.4 (adapter 0.4.0) run recorded
FILES_141 = {**FILES_14, 'contract_x141_sha256': CONTRACT_141}                 # 1.4.1 (adapter 0.4.1)
FILES_142 = {**FILES_141, 'contract_x142_sha256': CONTRACT_142, 'x142_expected_sha256': EXPECTED_142}   # 1.4.2 (0.4.2)
FILES = {**FILES_141, 'contract_x143_sha256': CONTRACT_143, 'x143_expected_sha256': EXPECTED_143}       # 1.4.3 (0.4.3)
REVISION_FILES = {VERSION_14: FILES_14, VERSION_141: FILES_141, VERSION_142: FILES_142, VERSION: FILES}
REVISION_CONTRACTS = {VERSION_14: (CONTRACT,), VERSION_141: (CONTRACT, CONTRACT_141),
                      VERSION_142: (CONTRACT, CONTRACT_141, CONTRACT_142), VERSION: (CONTRACT, CONTRACT_141, CONTRACT_143)}
# The revision the scoring functions apply: the current one, or an earlier one while the reviewer replays a legacy archive
# (review.py --legacy, `revision()`): its records are then exactly what that adapter wrote (its rows, its label).
ACTIVE = VERSION


class revision:
    """with x14.revision(VERSION_14): ... -- score under an earlier revision (historical replay only)."""

    def __init__(self, version):
        if version not in REVISIONS:
            raise contract.ContractError('unknown ATA-CONTRACT revision ' + str(version))
        self.version = version

    def __enter__(self):
        global ACTIVE
        self.previous, ACTIVE = ACTIVE, self.version
        return self

    def __exit__(self, *exc):
        global ACTIVE
        ACTIVE = self.previous
        return False
IDS = [f'ATA-{i}' for i in range(101, 115)] + ['ATA-R02']
DESIGN = ('ATA-114',)
REFUSAL = {'ATA-R02': 'Invalid margin (invalid_margin)'}   # case -> required start of the production refusal message
# Informational R start-up lines observed and reviewed for the afex-based ANOVA builders (same lines as ATA-003; the
# alias of the factor differs by dataset). Anything else on R's stderr makes the case REVIEW.
_AFEX = ("Registered S3 method overwritten by 'lme4':", '  method           from', '  na.action.merMod car')
STDERR_ALLOW = {'ATA-102': _AFEX + ('Contrasts set to contr.sum for the following variables: v003, v004',),
                'ATA-113': _AFEX + ('Contrasts set to contr.sum for the following variables: v002',)}
# Research Design page (A3): the displayed row label of each design-report path (the page's declared labels)
DESIGN_LABELS = {('power_at_n', 'power'): 'Power at planned n = {n}', ('sample_size', 'min_n'): 'Minimal analysable n (first group)',
                 ('sample_size', 'power_at_min'): 'Power at that n', ('sample_size', 'power_previous'): 'Power at the previous feasible n = {prev}',
                 ('sample_size', 'counts', 'n2'): 'Second group n2', ('sample_size', 'counts', 'total_analyzable'): 'Total analysable',
                 ('sample_size', 'counts', 'recruited'): 'Recruit (attrition, rounded up per arm)',
                 ('mde', 'effect'): "Minimum detectable Cohen's d at n = {n}"}


def _csv(p):
    with open(p, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def case_map():
    out = []
    for r in _csv(CASE_MAP):
        r = dict(r); r['configuration'] = json.loads(r['configuration_json']); out.append(r)
    if [r['case_id'] for r in out] != IDS:
        raise contract.ContractError('X14 case map inventory differs from the declared case list')
    return out


def load_contract():
    rows = [r for f in REVISION_CONTRACTS[ACTIVE] for r in _csv(f)]
    ids = [(r['case_id'], r['check_id']) for r in rows]
    if len(ids) != len(set(ids)) or not {r['case_id'] for r in rows} <= set(IDS):
        raise contract.ContractError('duplicate or undeclared 1.4 contract check')
    return rows


def rosters():
    return [r for r in _csv(ROSTERS)]


def load_references(fixtures_zip):
    """{(oracle, case): (expected string | list, abs_tol, rel_tol, class)}; archived PFX keys read from the pinned archive."""
    import zipfile
    sys.path.insert(0, str(ROOT / 'reference/contracts'))
    import build_contract_x14 as bc
    ref = {}
    for r in _csv(EXPECTED):
        ref['X14:' + r['key'], r['case_id']] = (r['expected'], float(r['abs_tol']), float(r['rel_tol']), r['class'])
    for prefix, f in (('X142:', EXPECTED_142), ('X143:', EXPECTED_143)):   # GLM keys (values verbatim from EXPECTED)
        for r in _csv(f):
            ref[prefix + r['key'], r['case_id']] = (r['expected'], float(r['abs_tol']), float(r['rel_tol']), r['class'])
    dr = [float(r['value']) for r in _csv(DRAWS) if r['case_id'] == 'ATA-109']
    ref['X14V:ATA-109:draws', 'ATA-109'] = (dr, 1e-12, 1e-9, 'CLOSED')
    with zipfile.ZipFile(fixtures_zip) as z:
        for c in load_contract():
            if c['oracle'].startswith('PFX:'):
                e, at, rt = bc.pf_value(z, c['oracle'])
                ref[c['oracle'], c['case_id']] = (e, at, rt, 'PF_ARCHIVED')
    for c in load_contract():
        o = c['oracle']
        if not o.startswith('EXACT:') and (o, c['case_id']) not in ref:
            raise contract.ContractError('unbound 1.4 reference ' + o)
    return ref


def _path(root, path):
    v = root
    for k in path:
        if isinstance(v, dict) and isinstance(k, str) and k in v:
            v = v[k]
        elif isinstance(v, list) and isinstance(k, int) and 0 <= k < len(v):
            v = v[k]
        else:
            return '<absent>'
    return v


def _dotted(rec, col):
    return _path(rec, col.split('.'))


def _locate(c, result, extra):
    """The observed value of one check (or '<absent>' / a MISSING detail)."""
    sel = json.loads(c['selector']); s = c['surface']
    if s == 'stored':
        rows = contract._rows(result, c['table'])
        if rows is None:
            return '<absent>', 'table absent'
        hit = contract._select(rows, sel)
        if len(hit) != 1:
            return ('<absent>' if not hit else '<ambiguous>'), f'{len(hit)} rows match selector'
        return hit[0].get(c['column'], '<absent>'), 'column absent'
    if s == 'values':
        v = _path(result.get('values') or {}, sel['path'])
        if c['column'] == 'length':
            return (len(v) if isinstance(v, list) else '<absent>'), 'value absent'
        return v, 'value absent'
    if s == 'design':
        return _path(extra.get('design') or {}, sel['path']), 'value absent'
    if s == 'typed':
        t = extra.get('typed')
        if c['policy'] == 'typed_record' and isinstance(t, dict) and t.get('record') is None and t.get('error'):
            return 'error', 'the application failed to derive the typed record: ' + str(t['error'])
        if not isinstance(t, dict) or not isinstance(t.get('record'), dict):
            return '<absent>', 'no typed record' + (f" ({t.get('error')})" if isinstance(t, dict) and t.get('error') else '')
        if c['policy'] == 'typed_record':
            return 'ok', ''
        box = _dotted(t['record'], c['table'])   # 1.4: a top-level list; 1.4.1 also a dotted path and a dict (empty selector)
        if isinstance(box, dict) or not sel:   # an empty selector addresses a dict, a selector the entries of a list
            box = [box] if isinstance(box, dict) and not sel else []
        hit = [e for e in (box if isinstance(box, list) else []) if isinstance(e, dict) and all(e.get(k) == v for k, v in sel.items())]
        if len(hit) != 1:
            return ('<absent>' if not hit else '<ambiguous>'), f'{len(hit)} typed entries match'
        return _dotted(hit[0], c['column']), 'field absent'
    if s == 'table_notes':   # 1.4.1: the notes of one stored table (shown under it on the page)
        hit = [t for t in result.get('tables') or [] if t.get('name') == c['table']]
        if len(hit) != 1:
            return ('<absent>' if not hit else '<ambiguous>'), f'{len(hit)} tables named {c["table"]!r}'
        return hit[0].get('notes', '<absent>'), 'notes absent'
    if s == 'keyfacts':
        lines = extra.get('keyfacts')
        if not isinstance(lines, list):
            return '<absent>', 'no key facts'
        rx = re.compile(sel['regex']); hit = [m for m in (rx.match(x) for x in lines if isinstance(x, str)) if m]
        if len(hit) != 1:
            return ('<absent>' if not hit else '<ambiguous>'), f'{len(hit)} key-fact lines match'
        return hit[0].group(sel['group']), ''
    raise contract.ContractError('unknown 1.4 surface ' + s)


def evaluate_checks(case, result, extra, ref, surfaces=None):
    """Check records of one case (every 1.4 contract row of the case, in contract order, optionally only `surfaces`)."""
    out = []
    for c in (r for r in load_contract() if r['case_id'] == case and (surfaces is None or r['surface'] in surfaces)):
        rec = {'case_id': case, 'check_id': c['check_id'], 'oracle': c['oracle'], 'surface': c['surface'], 'table': c['table'],
               'selector': c['selector'], 'column': c['column'], 'policy': c['policy'], 'contract': ACTIVE,
               'estimand_status': c['estimand_status']}
        pol = c['policy']
        try:
            if pol == 'table_inventory':
                got = [t['name'] for t in result['tables']]; exp = json.loads(c['oracle'][6:])
                rec.update(observed=got, expected=exp, verdict='PASS' if got == exp else 'FAIL'); out.append(rec); continue
            a, why = _locate(c, result, extra)
            if a == '<ambiguous>':
                rec.update(verdict='FAIL', detail=why); out.append(rec); continue
            if a == '<absent>' or (a is None and pol not in ('exact_cell',)):
                rec.update(verdict='MISSING', detail=why if a == '<absent>' else 'value absent'); out.append(rec); continue
            rec['observed'] = a
            if c['oracle'].startswith('EXACT:'):
                exp = json.loads(c['oracle'][6:]); rec['expected'] = exp
                if pol == 'exact_cell' or pol == 'exact_length':
                    ok = type(a) is type(exp) and a == exp
                elif pol == 'text_prefix':
                    ok = isinstance(a, str) and a.startswith(exp)
                elif pol == 'nonempty_text':
                    ok = isinstance(a, str) and bool(a.strip())
                elif pol == 'contains_text':   # 1.4.1
                    ok = isinstance(a, str) and exp in a
                elif pol == 'typed_record':
                    ok = a == 'ok'
                    if not ok:
                        rec['detail'] = why
                else:
                    raise contract.ContractError('unknown EXACT policy ' + pol)
                rec['verdict'] = 'PASS' if ok else 'FAIL'; out.append(rec); continue
            exp_s, at, rt, klass = ref[c['oracle'], case]
            rec.update(abs_tol=at, rel_tol=rt, tolerance_class=klass)
            if pol == 'vector_numeric':
                rec['expected'] = f'{len(exp_s)} values'; rec['observed'] = f'{len(a) if isinstance(a, list) else type(a).__name__}'
                if not isinstance(a, list) or len(a) != len(exp_s) or not all(type(v) in (int, float) and math.isfinite(v) for v in a):
                    rec.update(verdict='FAIL', detail='not a list of the expected length of finite numbers'); out.append(rec); continue
                errs = [abs(v - e) - (at + rt * abs(e)) for v, e in zip(a, exp_s)]; worst = max(range(len(errs)), key=errs.__getitem__)
                rec.update(verdict='PASS' if errs[worst] <= 0 else 'FAIL', detail=f'worst element {worst + 1}: observed {a[worst]!r}, expected {exp_s[worst]!r}')
                out.append(rec); continue
            rec['expected'] = exp_s
            if pol in ('displayed', 'displayed_probability'):
                v, note = display._judge('probability' if pol == 'displayed_probability' else 'numeric', display.parse(a), exp_s, at, rt)
                rec.update(verdict=v, detail=note or 'displayed text judged by the display rule'); out.append(rec); continue
            if pol == 'boolean':
                rec['verdict'] = 'PASS' if (type(a) is bool and a == (exp_s == 'TRUE')) else 'FAIL'
            elif type(a) not in (int, float) or not math.isfinite(a):
                rec.update(verdict='FAIL', detail='observed value is not a finite JSON number')
            elif pol == 'probability':
                if not 0 < a <= 1:
                    rec.update(verdict='FAIL', detail='p outside (0, 1]')
                else:
                    ok, err, allowed = contract._numeric(a, float(exp_s), at, rt)
                    rec.update(verdict='PASS' if ok else 'FAIL', abs_error=err, allowed_error=allowed)
            elif pol == 'exact':
                rec['verdict'] = 'PASS' if float(a) == float(exp_s) else 'FAIL'
            elif pol == 'numeric':
                ok, err, allowed = contract._numeric(float(a), float(exp_s), at, rt)
                rec.update(verdict='PASS' if ok else 'FAIL', abs_error=err, allowed_error=allowed)
            else:
                raise contract.ContractError('unknown 1.4 policy ' + pol)
        except contract.ContractError:
            raise
        except (KeyError, IndexError, TypeError, ValueError, re.error) as e:
            rec.update(verdict='FAIL', detail=f'{type(e).__name__}: {e}')
        out.append(rec)
    return out


def summarize(records):
    count = lambda v: sum(r['verdict'] == v for r in records)
    return {'contract': ACTIVE, 'checks': len(records), 'pass': count('PASS'), 'fail': count('FAIL'), 'missing': count('MISSING'),
            'decision_pending': 0, 'archived_pf': sum(r['oracle'].startswith('PFX:') for r in records),
            'archived_pf_pass': sum(r['oracle'].startswith('PFX:') and r['verdict'] == 'PASS' for r in records)}


# ---- A1: one case from its returned raw evidence ----------------------------------------------------------------------
def _env_checks(A, d, env, worker_sha, module_root):
    A.require(env['app_version'] == A.expected_app_version(d), 'application version mismatch')
    A.require((env['frozen'] is False and worker_sha is None) or (env['frozen'] is True and env['executable_sha256'] == worker_sha), 'worker mode/executable mismatch')
    if module_root is not None:
        A.require(env['source_module'].replace('\\', '/').casefold().startswith(module_root.replace('\\', '/').rstrip('/').casefold() + '/'),
                  'application module not loaded from the pinned source / verified QA tree')


def evaluate_refusal(c, d, case, worker_sha=None, module_root=None, process_required=True):
    """The unsupported request must be refused by the production validation boundary (framework.validate) with zero side
    effects: no R process, no result, no session folder, no artifacts, no capture."""
    from controller import adapter as A
    f = A.process_failure(d, 'worker', process_required); A.require(f is None, f)
    st = A.load(d / 'raw/worker_status.json'); env = A.load(d / 'raw/environment.json'); cfg = A.load(d / 'raw/configuration.json')
    A.require(cfg['case'] == c and cfg['dataset_sha256'] == case['dataset_sha256'] == A.sha(d / 'input.csv'), 'fixture identity mismatch')
    dec = case['configuration']
    A.require(cfg['kind'] == dec['kind'] and cfg['roles'] == dec['roles'] and cfg['options'] == dec['request_options'],
              'refusal case configuration is not the declared request')
    _env_checks(A, d, env, worker_sha, module_root)
    side = sorted(p.relative_to(d / 'raw').as_posix() for p in (d / 'raw').rglob('*') if p.name not in ('worker_status.json', 'environment.json', 'configuration.json', 'refusal.json'))
    if st.get('status') != 'REFUSED':
        return {'case_id': c, 'status': 'FAIL', 'detail': 'unsupported request was not refused (worker status %s)' % st.get('status'), 'side_effects': side[:20]}
    ref = A.load(d / 'raw/refusal.json')
    ok = ref.get('refused') is True and ref.get('r_started') is False and str(ref.get('message', '')).startswith(REFUSAL[c]) and not side
    return {'case_id': c, 'status': 'REFUSAL_PASS' if ok else 'FAIL', 'message': ref.get('message'), 'side_effects': side}


def _verify_sample(A, cap, roster, dataset, ids):
    ix = A.listify(cap['row_index'])
    A.require(all(type(x) == int for x in ix), 'noninteger R row index'); A.require(len(ix) == len(set(ix)), 'duplicate R rows')
    expected = {int(x['csv_data_row_1based']): json.loads(x['identity_json']) for x in roster}
    A.require(expected and set(ix) == set(expected), 'wrong analysis membership')
    A.require(set(cap['identities']) == set(ids), 'wrong identity columns')
    for k, values in cap['identities'].items():
        A.require(A.listify(values) == [expected[i][k] for i in ix], f'wrong raw identity {k}')
        A.require(A.listify(values) == [dataset[i - 1][k] for i in ix], f'identity {k} differs from the input file')
    return len(ix)


def evaluate(c, d, case, roster, refs, worker_sha=None, module_root=None, process_required=True):
    from controller import adapter as A
    if c in REFUSAL:
        return evaluate_refusal(c, d, case, worker_sha, module_root, process_required), []
    f = A.process_failure(d, 'worker', process_required); A.require(f is None, f)
    cfg = A.load(d / 'raw/configuration.json'); env = A.load(d / 'raw/environment.json'); dec = case['configuration']
    A.require(A.load(d / 'raw/worker_status.json')['status'] == 'COMPLETED', 'worker incomplete')
    A.require(cfg['case'] == c and cfg['dataset_sha256'] == case['dataset_sha256'] == A.sha(d / 'input.csv'), 'fixture identity mismatch')
    _env_checks(A, d, env, worker_sha, module_root)
    if c in DESIGN:   # Research Design: the engine report, no R; the request must be the pinned PF007 row
        row = [r for r in A.readcsv(d / 'input.csv') if r['case'] == dec['pf007_case']]
        A.require(len(row) == 1, 'design row not unique'); r = row[0]
        A.require(cfg['kind'] == 'design' and cfg['spec'] == dec['spec'] and cfg['planned_n'] == dec['planned_n'], 'design configuration mismatch')
        A.require(r['method'] == dec['spec']['design'] and all(float(r[k]) == dec['spec'][k] for k in ('effect', 'alpha', 'target', 'ratio', 'attrition'))
                  and int(r['sides']) == dec['spec']['sides'], 'declared design differs from the pinned PF007 row')
        rep = A.load(d / 'raw/design_report.json')
        A.require(rep.get('spec') == dec['spec'], 'design report is not for the declared specification')
        recs = evaluate_checks(c, None, {'design': rep}, refs); A.dump(d / 'contract_checks.json', recs); cs = summarize(recs)
        status = 'FAIL' if cs['fail'] else 'INCOMPLETE' if cs['missing'] else 'CONTRACT_PASS'
        return {'case_id': c, 'status': status, 'n_used': None, 'anchors': 0, 'passed': 0, 'messages': [], 'unexpected_r_output': [],
                'contract': cs, 'decisions_pending': []}, []
    r = A.load(d / 'raw/result.json'); cap = A.load(d / 'raw/capture.json'); prov = r['values']['analysis_provenance']; bound = A.load(d / 'raw/bound.json')
    A.require(r['status'] in ('ok', 'warning'), 'bad analysis status')
    A.require(cfg['kind'] == r['kind'] == dec['kind'] and cfg['roles'] == dec['roles'] and cfg['options'] == dec['options'], 'analysis configuration mismatch')
    A.require({k: [x['name'] for x in v] for k, v in r['inputs']['variables'].items() if v} == dec['roles'] and r['inputs']['options'] == dec['options'], 'native inputs mismatch')
    A.require(cfg['filters'] == dec['filters'], 'filter mismatch')
    meas = {v['name']: v['measure'] for v in cfg['metadata']}
    A.require(all(meas.get(k) == m for k, m in dec['measures'].items()), 'measurement levels differ from the declared request')
    A.require(prov['input_sha256'] == bound['input_sha256'] == A.sha(d / 'raw/session/data.csv'), 'fit input CSV mismatch')
    A.require(prov['script_sha256'] == A.sha(d / 'raw/executed.R'), 'script hash mismatch')
    A.require(prov['content_id'] == bound['content_id'] and prov['view_id'] == bound['view_id'], 'view identity mismatch')
    A.require(r['script'].encode() == (d / 'raw/executed.R').read_bytes(), 'serialized script mismatch')
    A.require(r['engine']['engine'] == 'R' and r['engine']['version'].startswith('R version 4.6.2'), 'unexpected R runtime')
    A.require(env['worker_script_sha256'] == A.WORKER_R_PIN, 'R worker script differs from the pinned source')
    pins = A.run_pins(d); A.require(r['engine']['version'] == pins['R'], 'R version differs from the accepted lock')   # 0.6.0: the run's runtime rule (historical lock before 0.6.0)
    for pkg, ver in {**r['engine']['packages'], **A.load(d / 'raw/capture_versions.json')['packages']}.items():
        A.require(type(ver) is str and str(pins['packages'].get(pkg)).replace('-', '.') == ver.replace('-', '.'), f'R package {pkg} {ver} differs from the accepted lock')
    n = _verify_sample(A, cap, roster, A.readcsv(d / 'input.csv'), json.loads(case['identity_columns'])); A.require(r['n_used'] == n, 'result n mismatch')
    extra = {'typed': A.load(d / 'raw/typed.json'), 'keyfacts': A.load(d / 'raw/key_facts.json')}
    recs = evaluate_checks(c, r, extra, refs); A.dump(d / 'contract_checks.json', recs); cs = summarize(recs)
    log = A.load(d / 'raw/r_log.json')
    unexpected = [x for x in A.listify(log['stderr_tail']) if x not in STDERR_ALLOW.get(c, ())] + A.listify(log['capture_warnings'])
    if cs['fail']:
        status = 'FAIL'
    elif cs['missing']:
        status = 'INCOMPLETE'
    elif r['status'] != 'ok' or r['messages'] or unexpected:
        status = 'REVIEW'
    else:
        status = 'CONTRACT_PASS'
    return {'case_id': c, 'status': status, 'n_used': n, 'anchors': 0, 'passed': 0, 'messages': r['messages'], 'unexpected_r_output': unexpected,
            'contract': cs, 'decisions_pending': []}, []


# ---- A3: the real Qt page -----------------------------------------------------------------------------------------------
def _display_records(c, disp, ref):
    """Stored-surface checks of the case scored against the cell the user SEES (display.py rules)."""
    tabs = display._tables(disp); out = []
    for row in (r for r in load_contract() if r['case_id'] == c and r['surface'] == 'stored'):
        rec = {'case_id': c, 'check_id': row['check_id'], 'oracle': row['oracle'], 'surface': 'displayed', 'table': row['table'],
               'column': row['column'], 'policy': row['policy'], 'estimand_status': row['estimand_status']}
        if row['policy'] == 'table_inventory':
            got = [t['title'] for t in disp['tables'] if t['title'] is not None]; exp = json.loads(row['oracle'][6:])
            rec.update(observed=got, expected=exp, verdict='PASS' if got == exp else 'FAIL'); out.append(rec); continue
        t = tabs.get(row['table'])
        if t is None:
            rec.update(verdict='MISSING', detail='table not displayed'); out.append(rec); continue
        cols = t['columns']; sel = display._display_value(row, json.loads(row['selector']))
        if row['column'] not in cols or any(k not in cols for k in sel):
            rec.update(verdict='MISSING', detail='column not displayed'); out.append(rec); continue
        hit = [x for x in t['rows'] if all(x[cols.index(k)] == v for k, v in sel.items())]
        if len(hit) != 1:
            rec.update(verdict='MISSING' if not hit else 'FAIL', detail=f'{len(hit)} displayed rows match'); out.append(rec); continue
        shown = hit[0][cols.index(row['column'])]; rec['observed'] = shown
        if row['oracle'].startswith('EXACT:'):
            exp = json.loads(row['oracle'][6:]); rec['expected'] = display._render_expected(exp)
            ok = shown.startswith(exp) if row['policy'] == 'text_prefix' else display._matches(shown, exp)
            rec['verdict'] = 'PASS' if ok else 'FAIL'; out.append(rec); continue
        exp_s, at, rt, klass = ref[row['oracle'], c]
        rec.update(expected=exp_s, tolerance_class=klass)
        rec['verdict'], rec['detail'] = display._judge(row['policy'], display.parse(shown), exp_s, at, rt)
        out.append(rec)
    return out + _display_notes(c, disp)


def _display_notes(c, disp):
    """1.4.1 table_notes rows: the note must be on the page under its table (the displayed text between the table's
    title line and the next displayed table's title line)."""
    out = []
    titles = [t['title'] for t in disp['tables'] if t['title'] is not None]
    lines = (disp.get('text') or '').split('\n')
    for row in (r for r in load_contract() if r['case_id'] == c and r['surface'] == 'table_notes'):
        exp = json.loads(row['oracle'][6:])
        rec = {'case_id': c, 'check_id': row['check_id'], 'oracle': row['oracle'], 'surface': 'displayed', 'table': row['table'],
               'column': row['column'], 'policy': row['policy'], 'estimand_status': row['estimand_status'], 'expected': exp}
        starts = [i for i, ln in enumerate(lines) if ln.strip() == row['table']]
        if len(starts) != 1:
            rec.update(verdict='MISSING' if not starts else 'FAIL', detail=f'{len(starts)} displayed titles {row["table"]!r}'); out.append(rec); continue
        end = next((j for j in range(starts[0] + 1, len(lines)) if lines[j].strip() in titles), len(lines))
        shown = '\n'.join(lines[starts[0] + 1:end])
        rec['verdict'] = 'PASS' if exp in shown else 'FAIL'
        if rec['verdict'] == 'FAIL':
            rec['detail'] = 'the note is not displayed with its table'
        out.append(rec)
    return out


def _design_display(c, disp, rep, ref):
    """Research Design page: each design-report value with a declared row label, read from the displayed table."""
    rows = [r for t in disp['tables'] for r in t['rows'] if len(r) == 2]; out = []
    labels = {k: v.format(n=rep.get('power_at_n', {}).get('n'), prev=rep.get('sample_size', {}).get('previous_n')) for k, v in DESIGN_LABELS.items()}
    for row in (r for r in load_contract() if r['case_id'] == c and r['surface'] == 'design' and r['oracle'].startswith('PFX:')):
        path = tuple(json.loads(row['selector'])['path'])
        rec = {'case_id': c, 'check_id': row['check_id'], 'oracle': row['oracle'], 'surface': 'displayed', 'table': 'Research Design',
               'column': labels.get(path, '/'.join(path)), 'policy': row['policy'], 'estimand_status': row['estimand_status']}
        if path not in labels:
            rec.update(verdict='NOT_DISPLAYED_BY_DESIGN', detail='the page does not show this value'); out.append(rec); continue
        hit = [r[1] for r in rows if r[0] == labels[path]]
        if len(hit) != 1:
            rec.update(verdict='MISSING', detail=f'{len(hit)} displayed rows labelled {labels[path]!r}'); out.append(rec); continue
        exp_s, at, rt, klass = ref[row['oracle'], c]
        rec.update(observed=hit[0], expected=exp_s, tolerance_class=klass)
        rec['verdict'], rec['detail'] = display._judge(row['policy'], display.parse(hit[0]), exp_s, at, rt)
        out.append(rec)
    return out


def _same_plot_data(a1, gr):
    """The stored plot data of the GUI result equals A1's; its binding names its own result (ids differ by design) and
    the same analysed rows."""
    pa, pg = (a1.get('values') or {}).get('plot_data'), (gr.get('values') or {}).get('plot_data')
    if pa is None or pg is None:
        return pa is None and pg is None
    strip = lambda p, r: {**p, 'binding': {**p['binding'], 'result_id': None}} if isinstance(p.get('binding'), dict) and p['binding'].get('result_id') == r.get('id') else p
    return strip(pa, a1) == strip(pg, gr) and isinstance(pa.get('binding'), dict) and pa['binding'].get('result_id') is not None


def evaluate_gui(c, d, refs, worker_sha=None, module_root=None, process_required=True):
    from controller import adapter as A
    f = A.process_failure(d, 'gui', process_required); A.require(f is None, f)
    g = d / 'gui'; A.require(A.load(g / 'gui_status.json')['status'] == 'COMPLETED', 'GUI worker incomplete')
    env = A.load(g / 'gui_environment.json'); A.require(env['dataset_sha256'] == A.sha(d / 'input.csv'), 'GUI run used another dataset')
    A.require(env['app_version'] == A.expected_app_version(d), 'application version mismatch (GUI)')
    A.require((env['frozen'] is False and worker_sha is None) or (env['frozen'] is True and env['executable_sha256'] == worker_sha), 'GUI worker mode/executable mismatch')
    if module_root is not None:
        A.require(env['source_module'].replace('\\', '/').casefold().startswith(module_root.replace('\\', '/').rstrip('/').casefold() + '/'), 'GUI run did not load the verified application module')
    run = A.load(d.parent.parent / 'run_manifest.json'); A.require(env.get('settings_file') == 'settings.ini', 'GUI session did not use the isolated settings file')
    disp = A.load(g / 'gui_display.json'); gr = A.load(g / 'gui_result.json')
    if c in DESIGN:
        a1 = A.load(d / 'raw/design_report.json')
        recs = _design_display(c, disp, gr, refs); A.dump(d / 'gui_checks.json', recs)
        gp = evaluate_checks(c, None, {'design': gr}, refs); A.dump(d / 'gui_path_checks.json', gp); gs = summarize(gp)
        # parity: the same calculation (every reported number); the spec fields the design uses must match (the page keeps
        # its own defaults in widgets the design hides, e.g. k / u for a two-group t)
        used = ('design', 'effect', 'alpha', 'target', 'sides', 'ratio', 'attrition', 'cluster_size', 'icc')
        par = {k: v for k, v in gr.items() if k != 'spec'} == {k: v for k, v in a1.items() if k != 'spec'} and \
            all(gr['spec'].get(k) == a1['spec'].get(k) for k in used); ds = display.summarize(recs)
        clip = (g / 'gui_clipboard.tsv').read_text(encoding='utf-8')
        clip_missing = [] if f"Minimal analysable n = {a1['sample_size']['min_n']}" in clip else ['summary: minimal n']
        status = 'FAIL' if ds['fail'] or gs['fail'] or not par or clip_missing else 'INCOMPLETE' if ds['missing'] or gs['missing'] else 'GUI_PASS'
        return {'status': status, 'platform': env['platform'], 'page': disp['page'], 'display': ds,
                'gui_path': {k: gs[k] for k in ('checks', 'pass', 'fail', 'missing', 'decision_pending')}, 'parity_with_A1': par, 'clipboard_missing': clip_missing}
    A.require(env.get('gui_rscript_sha256') == run['rscript_sha256'], 'GUI session used another Rscript than the controller verified')
    a1 = A.load(d / 'raw/result.json')
    A.require(re.search(r'\bn used = ' + re.escape(f"{a1['n_used']:,}") + r'(?![\d,])', disp.get('text', '')) is not None, 'displayed n used differs from the analysed n')
    recs = _display_records(c, disp, refs); A.dump(d / 'gui_checks.json', recs); ds = display.summarize(recs)
    gp = evaluate_checks(c, gr, {}, refs, surfaces=('stored', 'values', 'table_notes')); A.dump(d / 'gui_path_checks.json', gp); gs = summarize(gp)
    par = display.parity(a1, gr) and _same_plot_data(a1, gr) \
        and (gr.get('values') or {}).get('bootstrap_draws') == (a1.get('values') or {}).get('bootstrap_draws')
    clip = display.clipboard_fidelity((g / 'gui_clipboard.tsv').read_text(encoding='utf-8'), gr)
    if ds['fail'] or gs['fail'] or not par or clip:
        status = 'FAIL'
    elif ds['missing'] or gs['missing']:
        status = 'INCOMPLETE'
    else:
        status = 'GUI_PASS'
    return {'status': status, 'platform': env['platform'], 'page': disp['page'], 'display': ds,
            'gui_path': {k: gs[k] for k in ('checks', 'pass', 'fail', 'missing', 'decision_pending')}, 'parity_with_A1': par, 'clipboard_missing': clip[:20]}
