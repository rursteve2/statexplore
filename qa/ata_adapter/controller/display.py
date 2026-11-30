"""A3 display contract: every stored-surface check of ATA-CONTRACT-1.1 scored against the cell the user SEES, read from
the rendered page document by the GUI seam (gui_display.json), plus GUI-path parity with A1 and Copy-tables fidelity.

The display rule is independent of the application's formatting code: a displayed number must lie within half a unit
of its last displayed digit (plus the reference tolerance) of the frozen reference value; "< 1e-300" is accepted only
where the reference p is below 1e-300; yes/no, "—" and labels must match exactly. Rows beyond the application's
documented 30-row display limit are NOT_DISPLAYED_BY_DESIGN (reported, never a pass) when the limit note is shown.
"""
import json, math, re

from controller import contract

MAX_ROWS = 30
NUM = re.compile(r'^-?(\d+)(\.(\d+))?(e([+-]?\d+))?$')


def parse(text):
    """('num', value, half_unit) | ('lt', bound) | ('bool', b) | ('none',) | ('text', s)"""
    s = text.replace('−', '-').strip()
    if s == '—':
        return ('none',)
    if s in ('yes', 'no'):
        return ('bool', s == 'yes')
    if s == '< 1e-300':
        return ('lt', 1e-300)
    t = s.replace(',', '') if re.fullmatch(r'-?\d{1,3}(,\d{3})+(\.\d+)?', s) else s
    m = NUM.match(t)
    if not m:
        return ('text', s)
    v = float(t)
    dec = len(m.group(3) or '')
    if m.group(4):
        half = 0.5 * 10.0 ** (-dec) * 10.0 ** int(m.group(5))
    else:
        half = 0.5 * 10.0 ** (-dec)
    return ('num', v, half, 'sci' if m.group(4) else 'fixed', dec)


# Minimum displayed precision (FABLE-W0-05-02): the documented display policy (3 decimals or a 3-decimal mantissa;
# p-values 4 decimals or a 2-decimal mantissa; integer-valued quantities as integers). A coarser display ("0", "-7",
# "190" for 189.78, "0.000") is a display defect even when it rounds correctly.
def precise_enough(p, expected, is_p):
    form, dec = p[3], p[4]
    if form == 'sci':
        return dec >= (2 if is_p else 3)
    if float(expected).is_integer() and dec == 0:
        return True
    return dec >= (4 if is_p else 3)


def _tables(display):
    out = {}
    for t in display['tables']:
        if t['title'] is None or not t['rows']:
            continue
        if t['title'] in out:
            raise contract.ContractError('duplicate displayed table ' + t['title'])
        out[t['title']] = {'columns': t['rows'][0], 'rows': t['rows'][1:]}
    return out


def _note_shown(display, table, n):
    return f'Showing {MAX_ROWS} of {n:,} rows' in display.get('text', '')


def _display_value(c, sel):
    """Selector values as the user sees them (labels are shown verbatim)."""
    return {k: (v if isinstance(v, str) else json.dumps(v)) for k, v in sel.items()}


def evaluate_display(case, display, stored_result, ref):
    tabs = _tables(display)
    out = []
    for c in (r for r in contract.load_contract() if r['case_id'] == case and r['surface'] == 'stored' and r['policy'] != 'values_exact'):
        rec = {'case_id': case, 'check_id': c['check_id'], 'oracle': c['oracle'], 'surface': 'displayed', 'table': c['table'],
               'column': c['column'], 'policy': c['policy'], 'estimand_status': c['estimand_status']}
        if c['policy'] == 'table_inventory':   # every stored table is displayed, in order, and nothing else
            got = [t['title'] for t in display['tables'] if t['title'] is not None]
            rec.update(observed=got, expected=json.loads(c['oracle'][6:]))
            rec['verdict'] = 'PASS' if got == rec['expected'] else 'FAIL'
            out.append(rec); continue
        sel = json.loads(c['selector'])
        t = tabs.get(c['table'])
        n_stored = next((len(x['rows']) for x in stored_result['tables'] if x['name'] == c['table']), None)
        if t is None:
            rec.update(verdict='MISSING', detail='table not displayed'); out.append(rec); continue
        cols = t['columns']
        if c['policy'] in ('row_count', 'exact_list') or c['oracle'].startswith('EXACT:'):
            expected = json.loads(c['oracle'][6:])
            if c['policy'] == 'row_count':
                want = min(expected, MAX_ROWS)
                ok = len(t['rows']) == want and (expected <= MAX_ROWS or _note_shown(display, c['table'], expected))
                rec.update(observed=len(t['rows']), expected=want, verdict='PASS' if ok else 'FAIL')
            else:
                if c['column'] not in cols:
                    rec.update(verdict='MISSING', detail='column not displayed'); out.append(rec); continue
                shown = [r[cols.index(c['column'])] for r in t['rows']]
                exp_list = expected if c['policy'] == 'exact_list' else [expected]
                want = [_render_expected(v) for v in exp_list[:MAX_ROWS]]
                ok = [_matches(s, v) for s, v in zip(shown, exp_list[:MAX_ROWS])]
                rec.update(observed=shown, expected=want, verdict='PASS' if len(shown) == len(want) and all(ok) else 'FAIL')
            out.append(rec); continue
        exp_s, at, rt, klass = ref[c['oracle'], case]
        rec.update(expected=exp_s, tolerance_class=klass)
        if c['column'] not in cols:
            rec.update(verdict='MISSING', detail='column not displayed'); out.append(rec); continue
        if '_row' in sel:
            i = sel['_row']
            if i > MAX_ROWS and n_stored and n_stored > MAX_ROWS:
                rec.update(verdict='NOT_DISPLAYED_BY_DESIGN' if _note_shown(display, c['table'], n_stored) else 'FAIL',
                           detail=f'row {i} beyond the {MAX_ROWS}-row display limit'); out.append(rec); continue
            hit = [t['rows'][i - 1]] if 1 <= i <= len(t['rows']) else []
        else:
            dv = _display_value(c, sel)
            if any(k not in cols for k in dv):
                rec.update(verdict='MISSING', detail='selector column not displayed'); out.append(rec); continue
            hit = [r for r in t['rows'] if all(r[cols.index(k)] == v for k, v in dv.items())]
        if len(hit) != 1:
            rec.update(verdict='MISSING' if not hit else 'FAIL', detail=f'{len(hit)} displayed rows match'); out.append(rec); continue
        shown = hit[0][cols.index(c['column'])]
        rec['observed'] = shown
        rec['verdict'], rec['detail'] = _judge(c['policy'], parse(shown), exp_s, at, rt)
        out.append(rec)
    return out


def _render_expected(v):
    return '—' if v is None else ('yes' if v is True else 'no' if v is False else str(v))


def _matches(shown, v):
    p = parse(shown)
    if v is None:
        return p == ('none',)
    if isinstance(v, bool):
        return p == ('bool', v)
    if isinstance(v, (int, float)):
        return p[0] == 'num' and abs(p[1] - v) <= p[2] and precise_enough(p, v, False)
    return shown == v


def _judge(policy, p, exp_s, at, rt):
    if policy == 'boolean':
        return ('PASS' if p == ('bool', exp_s == 'TRUE') else 'FAIL'), ''
    e = float(exp_s)
    if policy == 'probability_log10':
        if e < -300:
            return ('PASS' if p[0] == 'lt' else 'FAIL'), 'reference p < 1e-300: display must say "< 1e-300"'
        e = 10.0 ** e
        policy = 'probability'
    if policy == 'probability' and p[0] == 'lt':
        return ('PASS' if e < 1e-300 else 'FAIL'), '"< 1e-300" shown; reference p = %r' % e
    if p[0] != 'num':
        return 'FAIL', 'displayed text is not a number'
    if not precise_enough(p, e, policy == 'probability'):
        return 'FAIL', 'displayed with less precision than the display contract'
    if policy == 'exact':
        return ('PASS' if p[1] == e else 'FAIL'), ''
    allowed = p[2] + at + rt * abs(e) + 1e-15 * abs(e)
    ok = abs(p[1] - e) <= allowed
    if policy == 'decision':
        return 'DECISION_PENDING', 'display agrees with this convention' if ok else 'display differs from this convention'
    return ('PASS' if ok else 'FAIL'), ''


def parity(a1_result, gui_result):
    """The GUI path must compute exactly what A1 computed (same data, same R): every table and cell identical."""
    def tabs(r):
        return [(t['name'], t['columns'], t['rows']) for t in r['tables']]
    return tabs(a1_result) == tabs(gui_result)


def clipboard_fidelity(tsv, gui_result):
    """Copy tables: every stored table appears as one block - name, header, then every row in order with labels and
    numbers at full precision (repr) - so a dropped value, a changed label or a reordered row is detected."""
    lines = tsv.replace('\r\n', '\n').split('\n')
    missing = []
    for t in gui_result['tables']:
        block = [t['name'], '\t'.join(t['columns'])] + ['\t'.join('' if v is None else (repr(v) if isinstance(v, float) else str(v)) for v in row) for row in t['rows']]
        if not any(lines[i:i + len(block)] == block for i in range(len(lines) - len(block) + 1)):
            missing.append(t['name'])
    return missing


def summarize(records):
    count = lambda v: sum(r['verdict'] == v for r in records)
    return {'checks': len(records), 'pass': count('PASS'), 'fail': count('FAIL'), 'missing': count('MISSING'),
            'decision_pending': count('DECISION_PENDING'), 'not_displayed_by_design': count('NOT_DISPLAYED_BY_DESIGN')}
