"""W0.02 contract evaluation (contract version ATA-CONTRACT-1): every mandatory check of reference/contracts/
ATA_Contract_v1.csv against the returned raw evidence of one case. Expected values come only from the frozen
reference files (SUP-1, PF034C-R1, archived PF keys); nothing is computed from the application output.

Verdicts per check: PASS | FAIL | MISSING (surface or value absent: coverage gap, never a pass) | DECISION_PENDING
(policy 'decision': numerically scored but an owner decision is pending) | UNDERFLOW_CONSISTENT (p shown as 0 and the
reference log10 p is below the smallest double, i.e. a genuine underflow; counted as a pass).
"""
import csv, io, json, math, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / 'reference/contracts/ATA_Contract_v1.csv'
SUP1 = ROOT / 'reference/sup1/ATA_SUP1_expected.csv'
VERSION = 'ATA-CONTRACT-1.3'   # 1.3: owner decisions W0-Q01 (d_z nct), W0-Q03 (deff replace), W0-Q04 (PF034C original)
LOG10_MIN_DOUBLE = math.log10(5e-324)          # below this a double probability can only be 0
PF_MEMBER_PREFIX = 'StatExplore_Permanent_Fixtures_v0.16.0/'


class ContractError(ValueError):
    pass


def _csv(p):
    with open(p, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def load_contract():
    rows = _csv(CONTRACT)
    ids = [(r['case_id'], r['check_id']) for r in rows]
    if len(ids) != len(set(ids)):
        raise ContractError('duplicate contract check id')
    return rows


def load_references(fixtures_zip):
    """{oracle id: (expected string, abs_tol, rel_tol, class)}. PF keys are read from the pinned fixture archive itself."""
    ref = {}
    for r in _csv(SUP1):
        ref['SUP1:' + r['key'], r['case_id']] = (r['expected'], float(r['abs_tol']), float(r['rel_tol']), r['class'])
        if r['case_id'] == 'ATA-008' and r['key'].startswith(('r1.', 'coef.', 'fit.')):
            ref['R1:' + r['key'], r['case_id']] = ref['SUP1:' + r['key'], r['case_id']]
    with zipfile.ZipFile(fixtures_zip) as z:
        pf = {}
        member = 'PF019_031/evidence/expected.csv'
        for r in csv.DictReader(io.TextIOWrapper(z.open(PF_MEMBER_PREFIX + member), encoding='utf-8')):
            k = (r['campaign'], r['key'])
            if k in pf:
                raise ContractError('duplicate PF key ' + repr(k))
            pf[k] = r
    for c in load_contract():
        if c['oracle'].startswith('PF:'):
            _, mem, ck = c['oracle'].split(':', 2)
            camp, key = ck.split(',', 1)
            r = pf.get((camp, key))
            if r is None or mem != member:
                raise ContractError('unbound PF reference ' + c['oracle'])
            ref[c['oracle'], c['case_id']] = (r['expected'], float(r['atol']), float(r['rtol']), 'PF_ARCHIVED')
    from controller import pf034c
    ref['PF034C', 'ATA-008'] = pf034c.original_tolerances(fixtures_zip)     # W0-Q04: original reference, own tolerances
    return ref


def _rows(result, table):
    ts = [t for t in result['tables'] if t['name'] == table]
    if len(ts) != 1:
        return None
    t = ts[0]
    if len(t['columns']) != len(set(t['columns'])) or any(len(x) != len(t['columns']) for x in t['rows']):
        raise ContractError('malformed table ' + table)
    return [dict(zip(t['columns'], x)) for x in t['rows']]


def _select(rows, sel):
    if '_row' in sel:
        i = sel['_row']
        return [rows[i - 1]] if 1 <= i <= len(rows) else []
    return [x for x in rows if all(x.get(k) == v for k, v in sel.items())]


def _is_num(v):
    return type(v) in (int, float) and math.isfinite(v)


def _native_names(cap, cfg, key):
    names = cap['native'].get(key)
    if names is None:
        return None
    alias_to_name = {a: n for n, a in cfg['aliases'].items()}
    spec = cfg.get('spec') or {}
    if spec.get('time'):
        alias_to_name['sx_time'] = spec['time']
    names = names if isinstance(names, list) else [names]
    return [alias_to_name.get(n, n) for n in names]


def _native_value(cap, cfg, c):
    nat = cap.get('native') or {}
    sel = json.loads(c['selector'])
    what = c['table']
    if what == 'vcov':
        m, names = nat.get('vcov'), _native_names(cap, cfg, 'vcov_names')
    elif what in ('covariance', 'naive', 'coef'):
        m, names = nat.get(what), _native_names(cap, cfg, 'coef_names')
    elif what == 'scale':
        return nat.get('scale')
    elif what == 'qic':
        q = nat.get('qic')
        return None if not isinstance(q, dict) else q.get(sel['key'])
    else:
        raise ContractError('unknown native surface ' + what)
    if m is None or names is None:
        return None
    if what == 'coef':
        m = m if isinstance(m, list) else [m]
        return m[names.index(sel['row'])] if sel['row'] in names and len(m) == len(names) else None
    if not (isinstance(m, list) and len(m) == len(names) and all(isinstance(r, list) and len(r) == len(names) for r in m)):
        raise ContractError('malformed native matrix ' + what)
    if sel['row'] not in names or sel['col'] not in names or len(set(names)) != len(names):
        return None
    return m[names.index(sel['row'])][names.index(sel['col'])]


def _numeric(a, e, at, rt):
    err = abs(a - e)
    return err <= at + rt * abs(e), err, at + rt * abs(e)


def evaluate_case(case, result, cap, cfg, ref):
    """List of check records for one case (every contract row of the case, in contract order)."""
    out = []
    for c in (r for r in load_contract() if r['case_id'] == case):
        rec = {'case_id': case, 'check_id': c['check_id'], 'oracle': c['oracle'], 'surface': c['surface'], 'table': c['table'],
               'selector': c['selector'], 'column': c['column'], 'policy': c['policy'], 'contract': VERSION,
               'estimand_status': c['estimand_status']}
        pol = c['policy']
        try:
            if c['oracle'].startswith('EXACT:'):
                expected = json.loads(c['oracle'][6:])
                rows = _rows(result, c['table'])
                if pol == 'table_inventory':
                    got = [t['name'] for t in result['tables']]
                    rec.update(observed=got, expected=expected, verdict='PASS' if got == expected else 'FAIL')
                    out.append(rec)
                    continue
                if pol == 'values_exact':
                    vals = result.get('values') or {}
                    got = vals.get(c['column'], '<absent>')
                    ok = got != '<absent>' and type(got) is type(expected) and got == expected
                    rec.update(observed=got, expected=expected, verdict='PASS' if ok else ('MISSING' if got == '<absent>' else 'FAIL'))
                    out.append(rec)
                    continue
                if rows is None:
                    rec.update(verdict='MISSING', detail='table absent')
                elif pol == 'row_count':
                    rec.update(observed=len(rows), expected=expected, verdict='PASS' if len(rows) == expected else 'FAIL')
                elif pol == 'exact_list':
                    got = [x.get(c['column']) for x in rows]
                    rec.update(observed=got, expected=expected, verdict='PASS' if got == expected else 'FAIL')
                elif pol == 'exact_value':
                    got = [x.get(c['column'], '<absent>') for x in rows]
                    ok = len(got) == 1 and type(got[0]) is type(expected) and got[0] == expected
                    rec.update(observed=got, expected=expected, verdict='PASS' if ok else 'FAIL')
                out.append(rec)
                continue
            exp_s, at, rt, klass = ref[c['oracle'], case]
            rec.update(expected=exp_s, abs_tol=at, rel_tol=rt, tolerance_class=klass)
            if c['surface'] == 'native':
                a = _native_value(cap, cfg, c)
            else:
                rows = _rows(result, c['table'])
                if pol == 'table_inventory':
                    got = [t['name'] for t in result['tables']]
                    rec.update(observed=got, expected=expected, verdict='PASS' if got == expected else 'FAIL')
                    out.append(rec)
                    continue
                if pol == 'values_exact':
                    vals = result.get('values') or {}
                    got = vals.get(c['column'], '<absent>')
                    ok = got != '<absent>' and type(got) is type(expected) and got == expected
                    rec.update(observed=got, expected=expected, verdict='PASS' if ok else ('MISSING' if got == '<absent>' else 'FAIL'))
                    out.append(rec)
                    continue
                if rows is None:
                    rec.update(verdict='MISSING', detail='table absent'); out.append(rec); continue
                hit = _select(rows, json.loads(c['selector']))
                if len(hit) != 1:
                    rec.update(verdict='MISSING' if not hit else 'FAIL', detail=f'{len(hit)} rows match selector'); out.append(rec); continue
                if c['column'] not in hit[0]:
                    rec.update(verdict='MISSING', detail='column absent'); out.append(rec); continue
                a = hit[0][c['column']]
            if a is None:
                rec.update(verdict='MISSING', detail='value absent'); out.append(rec); continue
            rec['observed'] = a
            if pol == 'boolean':
                rec['verdict'] = 'PASS' if (type(a) is bool and a == (exp_s == 'TRUE')) else 'FAIL'
            elif type(a) not in (int, float) or isinstance(a, bool) or not math.isfinite(a):
                rec.update(verdict='FAIL', detail='observed value is not a finite JSON number')
            elif pol == 'probability_log10':
                L = float(exp_s)
                if a == 0:
                    rec.update(verdict='UNDERFLOW_CONSISTENT' if L < LOG10_MIN_DOUBLE else 'FAIL',
                               detail=f'p shown as 0; reference log10 p = {L!r}')
                elif not 0 < a <= 1:
                    rec.update(verdict='FAIL', detail='p outside (0, 1]')
                else:
                    ok, err, allowed = _numeric(math.log10(a), L, at, rt)
                    rec.update(verdict='PASS' if ok else 'FAIL', abs_error=err, allowed_error=allowed, detail='compared on the log10 scale')
            elif pol == 'probability':
                e = float(exp_s)
                if not 0 < a <= 1:
                    rec.update(verdict='FAIL', detail='p outside (0, 1] (literal 0 without underflow evidence)')
                else:
                    ok, err, allowed = _numeric(a, e, at, rt)
                    rec.update(verdict='PASS' if ok else 'FAIL', abs_error=err, allowed_error=allowed)
            elif pol == 'exact':
                rec['verdict'] = 'PASS' if float(a) == float(exp_s) else 'FAIL'
            elif pol in ('numeric', 'decision'):
                ok, err, allowed = _numeric(float(a), float(exp_s), at, rt)
                rec.update(abs_error=err, allowed_error=allowed)
                rec['verdict'] = ('DECISION_PENDING' if pol == 'decision' else 'PASS') if ok or pol == 'decision' else 'FAIL'
                if pol == 'decision':
                    rec['numeric_agreement'] = bool(ok)
            else:
                raise ContractError('unknown policy ' + pol)
        except ContractError:
            raise
        except (KeyError, IndexError, TypeError, ValueError) as e:
            rec.update(verdict='FAIL', detail=f'{type(e).__name__}: {e}')
        out.append(rec)
    return out


def summarize(records):
    n = len(records)
    count = lambda v: sum(r['verdict'] == v for r in records)
    return {'contract': VERSION, 'checks': n, 'pass': count('PASS') + count('UNDERFLOW_CONSISTENT'), 'fail': count('FAIL'),
            'missing': count('MISSING'), 'decision_pending': count('DECISION_PENDING'),
            'underflow_consistent': count('UNDERFLOW_CONSISTENT'),
            'pass_native_convention': sum(r['verdict'] in ('PASS', 'UNDERFLOW_CONSISTENT') and r.get('estimand_status') == 'NATIVE_CONVENTION' for r in records),
            'r1_checks': sum(r['oracle'].startswith('R1:') for r in records),
            'r1_pass': sum(r['oracle'].startswith('R1:') and r['verdict'] == 'PASS' for r in records)}
