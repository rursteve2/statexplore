"""ATA-CONTRACT-1.4 (cases ATA-101 ... ATA-114, ATA-R02): contract integrity and negative controls of the new scoring.

Unit part (no archive): the frozen 1.3 files are byte-identical to the accepted ones; the 1.4 contract binds every
oracle; a synthetic result carrying exactly the frozen expected values passes every check, and each NC-style tamper
fails closed (tampered value FAIL, wrong key / selector / column MISSING, ambiguous FAIL, displayed number, key-fact
number, bootstrap draw, typed status, missing typed record).

Archive part (skipped without):
  ATA_FIXTURES_ZIP   StatExplore_Permanent_Fixtures_v0.16.0.zip
  ATA_EVIDENCE_ZIP   a source-mode ATA_Pilot_*.zip written by THIS adapter (0.4.1) with the new cases (A1 + A3)
  ATA_LEGACY33_ZIPS  os.pathsep-separated adapter-0.3.3 archives pinned in review.LEGACY_ARCHIVES
"""
import copy, hashlib, json, os, re, shutil, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from controller import adapter, contract, display, review, x14  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
EVID = os.environ.get('ATA_EVIDENCE_ZIP')
LEG33 = [p for p in os.environ.get('ATA_LEGACY33_ZIPS', '').split(os.pathsep) if p]
# identities of the accepted ATA-CONTRACT-1.3 files (run manifests of the accepted 0.3.3 evidence)
NUM = r'(-?[0-9][0-9.,]*(?:e-?[0-9]+)?)'   # the number token of the 1.4 key-fact patterns (build_contract_x14.py)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def expected_refs():
    """The 1.4 references without the archive: X14 / X14V from the frozen files; archived PFX keys stand in with the
    leg-1 value of the key they cover (build_x14.py verified both agree within the archive tolerance)."""
    import csv
    sys.path.insert(0, str(ROOT / 'reference/contracts'))
    import build_contract_x14 as bc
    ref = {}
    with open(x14.EXPECTED, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            ref['X14:' + r['key'], r['case_id']] = (r['expected'], float(r['abs_tol']), float(r['rel_tol']), r['class'])
    for prefix, path in (('X142:', x14.EXPECTED_142), ('X143:', x14.EXPECTED_143)):   # 1.4.2 / 1.4.3 GLM keys
        with open(path, newline='', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                ref[prefix + r['key'], r['case_id']] = (r['expected'], float(r['abs_tol']), float(r['rel_tol']), r['class'])
    with open(x14.DRAWS, newline='', encoding='utf-8') as f:
        ref['X14V:ATA-109:draws', 'ATA-109'] = ([float(r['value']) for r in csv.DictReader(f)], 1e-12, 1e-9, 'CLOSED')
    for o, (case, key) in bc.pf_bindings():
        e, at, rt, k = ref['X14:' + key, case]
        ref[o, case] = (e, at + 1e-12, max(rt, 1e-7), 'PF_ARCHIVED')
    return ref


def _num(s):
    v = float(s)
    return int(v) if v.is_integer() and 'e' not in s.lower() and '.' not in s else v


def synthetic(case, ref):
    """A result / extra-surface set holding exactly the expected value of every check of `case`."""
    rows = [r for r in x14.load_contract() if r['case_id'] == case]
    inv = next((json.loads(r['oracle'][6:]) for r in rows if r['policy'] == 'table_inventory'), [])
    tables = {n: {'name': n, 'columns': [], 'rows': []} for n in inv}
    values, design, effects, lines, typed_root = {}, {}, {}, {}, {}

    def val(r):
        if r['oracle'].startswith('EXACT:'):
            v = json.loads(r['oracle'][6:])
            return {'nonempty': 'a reason', 'ok': 'ok'}.get(v, v) if isinstance(v, str) else v
        e = ref[r['oracle'], case][0]
        if isinstance(e, list):
            return list(e)
        return True if e == 'TRUE' else False if e == 'FALSE' else _num(e)

    for r in rows:
        sel = json.loads(r['selector']); v = val(r)
        if r['surface'] == 'stored' and r['policy'] != 'table_inventory':
            t = tables.setdefault(r['table'], {'name': r['table'], 'columns': [], 'rows': []})
            for k in list(sel) + [r['column']]:
                if k not in t['columns']:
                    t['columns'].append(k); [x.append(None) for x in t['rows']]
            hit = [x for x in t['rows'] if all(x[t['columns'].index(k)] == w for k, w in sel.items())]
            if not hit:
                x = [None] * len(t['columns'])
                for k, w in sel.items():
                    x[t['columns'].index(k)] = w
                t['rows'].append(x); hit = [x]
            hit[0][t['columns'].index(r['column'])] = v
        elif r['surface'] in ('values', 'design'):
            root = values if r['surface'] == 'values' else design; p = sel['path']
            if r['column'] == 'length':
                continue
            node = root
            for k, nxt in zip(p[:-1], p[1:]):
                node = node.setdefault(k, [] if isinstance(nxt, int) else {})
            if isinstance(p[-1], int):
                while len(node) <= p[-1]:
                    node.append(None)
            node[p[-1]] = v
        elif r['surface'] == 'typed' and r['policy'] != 'typed_record':
            if r['table'] == 'effects':
                e = effects.setdefault(sel['effect_id'], dict(sel))
            else:   # 1.4.1: a dotted path to a list (selector) or a dict (empty selector)
                node, path = typed_root, r['table'].split('.')
                for k in path[:-1]:
                    node = node.setdefault(k, {})
                if sel:
                    lst = node.setdefault(path[-1], [])
                    e = next((x for x in lst if all(x.get(k) == w for k, w in sel.items())), None)
                    if e is None:
                        e = dict(sel); lst.append(e)
                else:
                    e = node.setdefault(path[-1], {})
            node = e; parts = r['column'].split('.')
            for k in parts[:-1]:
                node = node.setdefault(k, {})
            node[parts[-1]] = v
        elif r['surface'] == 'table_notes':   # 1.4.1
            tables.setdefault(r['table'], {'name': r['table'], 'columns': [], 'rows': []})
            tables[r['table']]['notes'] = (tables[r['table']].get('notes', '') + ' ' + v).strip()
        elif r['surface'] == 'keyfacts':
            lines.setdefault(sel['regex'], {})[sel['group']] = ref[r['oracle'], case][0]
    if case == 'ATA-108':   # the band grid has 60 points
        g = values['plot_data']['grid']
        for k in ('x', 'fit', 'lo', 'hi'):
            g[k] = [0.0 if v is None else v for v in g[k]] + [0.0] * (60 - len(g[k]))
    text = []
    for rx, groups in lines.items():   # render each displayed sentence from the expected numbers at display precision
        parts = rx[1:-1].split(NUM); res = parts[0]
        for i in range(1, len(parts)):
            e = float(groups[i])
            res += (f'{e:.4f}' if parts[i - 1].endswith('p = ') else str(int(e)) if e.is_integer() else f'{e:.3f}') + parts[i]
        text.append(re.sub(r'\\(.)', r'\1', res))
    result = {'tables': [tables[n] for n in inv] + [t for n, t in tables.items() if n not in inv], 'values': values}
    return result, {'design': design, 'typed': {'typeable': True, 'record': {**typed_root, 'effects': list(effects.values())}, 'error': None},
                    'keyfacts': text}


class Integrity(unittest.TestCase):
    def test_frozen_13_files_unchanged(self):
        """ATA-CONTRACT-1.3 (contract, SUP-1, anchors, rosters, case maps) is byte-identical to the accepted 0.3.3 adapter."""
        if LEG33:
            m = json.loads(zipfile.ZipFile(LEG33[0]).read('run_manifest.json'))
            self.assertEqual(sha(contract.CONTRACT), m['contract_sha256'])
            self.assertEqual(sha(contract.SUP1), m['sup1_sha256'])
        self.assertEqual(contract.VERSION, 'ATA-CONTRACT-1.3')
        self.assertEqual(len(contract.load_contract()), 634)
        self.assertEqual(adapter.IDS_13, [f'ATA-{i:03}' for i in range(1, 9)] + ['ATA-R01'])
        self.assertEqual(adapter.IDS_14, adapter.IDS_13 + x14.IDS)   # adapter 0.5.0: IDS = IDS_14 + x15.IDS (test_x15)
        self.assertFalse(set(adapter.IDS_13) & set(x14.IDS))

    def test_contract_14_rows_and_bindings(self):
        rows = x14.load_contract(); ref = expected_refs()
        self.assertEqual({r['case_id'] for r in rows}, set(x14.IDS) - set(x14.REFUSAL))
        for r in rows:
            if not r['oracle'].startswith('EXACT:'):
                self.assertIn((r['oracle'], r['case_id']), ref, r['check_id'])
        self.assertTrue(all(r['policy'] != 'decision' for r in rows))
        # AUD10-06: no eta-squared interval expectation anywhere in 1.4
        for r in rows:
            self.assertFalse('eta2' in r['check_id'] and ('ci' in r['column'] or '.ci_' in r['check_id']), r['check_id'])

    def test_case_map_matches_worker_requests(self):
        from worker import pilot_worker as w
        for case in x14.case_map():
            c = case['case_id']; self.assertEqual(w.DATASET_HASHES[c], case['dataset_sha256'])
            if c in w.X14 and c not in x14.REFUSAL:
                kind, roles, _, meas, filt, ids = w.X14[c]; dec = case['configuration']
                self.assertEqual((kind, roles, meas, ids), (dec['kind'], dec['roles'], dec['measures'], json.loads(case['identity_columns'])))
                self.assertEqual([{'variable': filt[0], 'op': 'in', 'value': filt[1]}] if filt else [], dec['filters'])

    @unittest.skipUnless(FIXT, 'ATA_FIXTURES_ZIP not set')
    def test_references_load_from_the_pinned_archive(self):
        ref = x14.load_references(FIXT); n = sum(1 for k in ref if k[0].startswith('PFX:'))
        self.assertGreater(n, 150)


class Scoring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = expected_refs()

    def score(self, case, result, extra):
        return {r['check_id']: r for r in x14.evaluate_checks(case, result, extra, self.ref)}

    def test_synthetic_expected_values_pass_every_check(self):
        for case in sorted({r['case_id'] for r in x14.load_contract()}):
            res, extra = synthetic(case, self.ref)
            bad = {k: (r['verdict'], r.get('detail'), r.get('observed')) for k, r in self.score(case, res, extra).items() if r['verdict'] != 'PASS'}
            self.assertEqual(bad, {}, case)

    def test_tampered_value_fails(self):
        res, extra = synthetic('ATA-101', self.ref)
        t = next(t for t in res['tables'] if t['name'] == 'Welch one-way ANOVA'); i = t['columns'].index('F'); t['rows'][0][i] *= 1 + 1e-6
        self.assertEqual(self.score('ATA-101', res, extra)['welch.F']['verdict'], 'FAIL')

    def test_sign_flip_of_an_archived_pf_value_fails(self):
        res, extra = synthetic('ATA-110', self.ref)
        t = next(t for t in res['tables'] if t['name'] == 'Coefficients'); i = t['columns'].index('B')
        t['rows'][1][i] = -t['rows'][1][i]
        self.assertEqual(self.score('ATA-110', res, extra)['pf.poisson.Intervention/beta']['verdict'], 'FAIL')

    def test_wrong_key_selector_or_column_is_missing_never_pass(self):
        res, extra = synthetic('ATA-112', self.ref)
        t = next(t for t in res['tables'] if t['name'] == 'Group descriptives'); gi = t['columns'].index('group')
        for row in t['rows']:
            row[gi] = row[gi].lower()                      # relabelled group: the selector finds no row
        t2 = next(t for t in res['tables'] if t['name'] == 'Effect size'); t2['columns'][t2['columns'].index('ci_low')] = 'lower'
        s = self.score('ATA-112', res, extra)
        self.assertEqual(s['desc.Control.mean']['verdict'], 'MISSING')
        self.assertEqual(s['effect.d.ci_low']['verdict'], 'MISSING')
        res['tables'] = [t for t in res['tables'] if t['name'] != 'Effect size']
        s = self.score('ATA-112', res, extra)
        self.assertEqual(s['effect.g.estimate']['verdict'], 'MISSING'); self.assertEqual(s['inventory.tables']['verdict'], 'FAIL')

    def test_duplicate_row_is_ambiguous_fail(self):
        res, extra = synthetic('ATA-106', self.ref)
        t = next(t for t in res['tables'] if t['name'] == 'Group rank summary'); t['rows'].append(list(t['rows'][0]))
        self.assertEqual(self.score('ATA-106', res, extra)['grp.Control.mean_rank']['verdict'], 'FAIL')

    def test_type_confusions_fail(self):
        res, extra = synthetic('ATA-107', self.ref)
        t = res['tables'][0]
        t['rows'][0][t['columns'].index('equivalent')] = 1          # boolean expected, 1 is not True
        t['rows'][0][t['columns'].index('lower_margin')] = -2.0     # exact int -2 declared; a float is another value type
        t['rows'][0][t['columns'].index('p_tost')] = 0.0            # p = 0 is never a pass
        s = self.score('ATA-107', res, extra)
        for k in ('tost.equivalent', 'tost.lower_margin', 'pf.welch_equiv.primary_p'):
            self.assertEqual(s[k]['verdict'], 'FAIL', k)

    def test_one_tampered_bootstrap_draw_fails(self):
        res, extra = synthetic('ATA-109', self.ref)
        res['values']['bootstrap_draws'][1234] += 1e-7   # > 1e-12 + 1e-9 |e| (draws ~3.3)
        r = self.score('ATA-109', res, extra)['draws']; self.assertEqual(r['verdict'], 'FAIL'); self.assertIn('element 1235', r['detail'])
        res['values']['bootstrap_draws'] = res['values']['bootstrap_draws'][:-1]
        self.assertEqual(self.score('ATA-109', res, extra)['draws']['verdict'], 'FAIL')

    def test_two_bootstrap_draws_swapped_fails(self):
        """AUD21-04 / A04: the draws are compared in draw order (a permutation is not the recorded sequence)."""
        res, extra = synthetic('ATA-109', self.ref); d = res['values']['bootstrap_draws']
        i = next(i for i in range(len(d) - 1) if d[i] != d[i + 1]); d[i], d[i + 1] = d[i + 1], d[i]
        self.assertEqual(self.score('ATA-109', res, extra)['draws']['verdict'], 'FAIL')

    def test_plot_band_point_moved_fails(self):
        res, extra = synthetic('ATA-108', self.ref)
        res['values']['plot_data']['grid']['hi'][29] += 1e-6
        self.assertEqual(self.score('ATA-108', res, extra)['band.30.hi']['verdict'], 'FAIL')
        del res['values']['plot_data']['grid']
        self.assertEqual(self.score('ATA-108', res, extra)['band.quantile']['verdict'], 'MISSING')

    def test_declared_unavailable_interval_must_stay_unavailable(self):
        res, extra = synthetic('ATA-105', self.ref)
        t = next(t for t in res['tables'] if t['name'] == 'Effect size'); ci = t['columns'].index('ci')
        t['rows'][0][ci] = '[0.1, 0.7]'
        extra['typed']['record']['effects'][0]['ci']['status'] = 'ok'
        s = self.score('ATA-105', res, extra)
        self.assertEqual(s['effect.ps.ci_displayed']['verdict'], 'FAIL'); self.assertEqual(s['effect.ps.typed_ci_status']['verdict'], 'FAIL')
        extra['typed']['record']['effects'][1]['ci']['reason'] = '  '
        self.assertEqual(self.score('ATA-105', res, extra)['effect.rb.typed_ci_reason']['verdict'], 'FAIL')

    def test_typed_record_error_is_not_a_pass(self):
        res, extra = synthetic('ATA-113', self.ref)
        extra['typed'] = {'typeable': True, 'record': None, 'error': "KeyError: 'transformed'"}
        s = self.score('ATA-113', res, extra)
        self.assertEqual(s['typed.record']['verdict'], 'FAIL'); self.assertIn('transformed', s['typed.record']['detail'])
        self.assertEqual(s['typed.omega2.estimate']['verdict'], 'MISSING')
        extra['typed'] = None                                   # no typed.json at all: a coverage gap, never a pass
        self.assertEqual(self.score('ATA-113', res, extra)['typed.record']['verdict'], 'MISSING')

    def test_key_fact_number_tampered_fails(self):
        res, extra = synthetic('ATA-112', self.ref)
        i = next(i for i, x in enumerate(extra['keyfacts']) if x.startswith("Effect size: Cohen's d"))
        extra['keyfacts'][i] = extra['keyfacts'][i].replace(' = -', ' = -1', 1)
        s = self.score('ATA-112', res, extra); self.assertEqual(s['keyfacts.effect.d.estimate']['verdict'], 'FAIL')
        extra['keyfacts'] = [x for x in extra['keyfacts'] if not x.startswith('First test')]
        self.assertEqual(self.score('ATA-112', res, extra)['keyfacts.t.t']['verdict'], 'MISSING')

    def test_design_value_tampered_and_missing(self):
        res, extra = synthetic('ATA-114', self.ref)
        extra['design']['sample_size']['min_n'] = 63
        s = self.score('ATA-114', None, extra); self.assertEqual(s['pf.two_t.min_n']['verdict'], 'FAIL')
        del extra['design']['mde']
        self.assertEqual(self.score('ATA-114', None, extra)['pf.two_t.mde']['verdict'], 'MISSING')

    def test_displayed_cell_judged_by_the_display_rule(self):
        case = 'ATA-104'; res, _ = synthetic(case, self.ref); t = res['tables'][0]
        shown = [list(t['columns']), [('yes' if v is True else str(v) if not isinstance(v, float) else f'{v:.4f}') for v in t['rows'][0]]]
        disp = {'tables': [{'title': t['name'], 'rows': shown}], 'text': ''}
        recs = {r['check_id']: r for r in x14._display_records(case, disp, self.ref)}
        self.assertEqual(recs['binom.ci_low']['verdict'], 'PASS'); self.assertEqual(recs['binom.p']['verdict'], 'PASS')
        shown[1][t['columns'].index('ci_low')] = f"{float(shown[1][t['columns'].index('ci_low')]) + 0.001:.4f}"
        shown[1][t['columns'].index('p')] = '0.00'
        recs = {r['check_id']: r for r in x14._display_records(case, disp, self.ref)}
        self.assertEqual(recs['binom.ci_low']['verdict'], 'FAIL'); self.assertEqual(recs['binom.p']['verdict'], 'FAIL')


def rezip(src_dir, dest):
    src_dir = Path(src_dir); fs = sorted(p for p in src_dir.rglob('*') if p.is_file() and p.name != 'RESULT_SHA256SUMS.txt')
    (src_dir / 'RESULT_SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.relative_to(src_dir).as_posix()}\n' for p in fs), encoding='utf-8')
    with zipfile.ZipFile(dest, 'w') as z:
        for p in sorted(src_dir.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(src_dir).as_posix())
    return dest


def jedit(path, fn):
    d = json.loads(path.read_text(encoding='utf-8')); r = fn(d); path.write_text(json.dumps(d if r is None else r, indent=2), encoding='utf-8')


@unittest.skipUnless(EVID and FIXT, 'ATA_EVIDENCE_ZIP / ATA_FIXTURES_ZIP not set')
class ArchiveControls(unittest.TestCase):
    """NC-style controls on a real 0.4.0 archive: each edit, re-packed with a recomputed manifest, must not replay as
    consistent / passing."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='x14nc-')); self.root = self.tmp / 'e'
        with zipfile.ZipFile(EVID) as z:
            z.extractall(self.root)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def audit(self):
        return review.audit(rezip(self.root, self.tmp / 'a.zip'), Path(FIXT))

    def test_unmodified_archive_replays_consistent(self):
        out = review.audit(Path(EVID), Path(FIXT))
        self.assertEqual(out['mode'], 'STRICT_REPLAY'); self.assertTrue(out['consistent_with_claimed_summary'])
        self.assertEqual([c['case_id'] for c in out['cases']], adapter.PLANNED)   # adapter 0.10.0: the current plan

    def test_tampered_new_case_value_is_inconsistent(self):
        p = self.root / 'cases/ATA-104/raw/result.json'
        def f(d):
            t = d['tables'][0]; t['rows'][0][t['columns'].index('p')] *= 1.001
        jedit(p, f)
        out = self.audit(); c = next(x for x in out['cases'] if x['case_id'] == 'ATA-104')
        self.assertFalse(out['consistent_with_claimed_summary']); self.assertEqual(c['status'], 'FAIL'); self.assertFalse(out['all_cases_pass'])

    def test_claimed_check_files_are_compared(self):
        """AUD21-03 / T24: a forged per-case claim file (observed values x 1.5; summary untouched) is INCONSISTENT; so is
        a deleted one and a gui_checks / gui_path_checks edit."""
        def scale(recs):   # every observed number x 1.5, every observed displayed text with a digit appended
            n = 0
            for r in recs:
                if isinstance(r.get('observed'), float):
                    r['observed'] *= 1.5; n += 1
                elif isinstance(r.get('observed'), str):
                    r['observed'] += '9'; n += 1
            assert n, 'nothing tampered'
        for case, f, edit in (('ATA-110', 'contract_checks.json', scale), ('ATA-102', 'gui_checks.json', scale),
                              ('ATA-108', 'gui_path_checks.json', scale), ('ATA-104', 'contract_checks.json', None)):
            with self.subTest(case=case, file=f):
                shutil.rmtree(self.root); zipfile.ZipFile(EVID).extractall(self.root)
                p = self.root / 'cases' / case / f
                if edit is None:
                    p.unlink()
                else:
                    jedit(p, edit)
                out = self.audit(); c = next(x for x in out['cases'] if x['case_id'] == case)
                self.assertFalse(out['consistent_with_claimed_summary']); self.assertFalse(out['all_cases_pass'])
                self.assertIn(f, c['detail']); self.assertIn('INCONSISTENT', review.verdict_line(out))

    def test_missing_process_record_is_evidence_invalid(self):
        (self.root / 'cases/ATA-110/process.json').unlink()
        out = self.audit(); c = next(x for x in out['cases'] if x['case_id'] == 'ATA-110')
        self.assertEqual(c['status'], 'EVIDENCE_INVALID'); self.assertFalse(out['consistent_with_claimed_summary'])

    def test_relabelled_roster_identity_fails(self):
        def f(d):
            d['identities']['ID'][0] = 'X'
        jedit(self.root / 'cases/ATA-112/raw/capture.json', f)
        out = self.audit(); c = next(x for x in out['cases'] if x['case_id'] == 'ATA-112')
        # A1 no longer completes, so the existing GUI record is itself inconsistent evidence (AUD-ATA4-01 rule)
        self.assertIn(c['status'], ('FAIL', 'BLOCKED', 'EVIDENCE_INVALID')); self.assertIn('wrong raw identity', c['detail'])
        self.assertFalse(out['consistent_with_claimed_summary'])

    def test_unrefused_bad_margin_fails(self):
        jedit(self.root / 'cases/ATA-R02/raw/worker_status.json', lambda d: d.update(status='COMPLETED'))
        out = self.audit(); c = next(x for x in out['cases'] if x['case_id'] == 'ATA-R02')
        self.assertEqual(c['status'], 'FAIL'); self.assertFalse(out['all_cases_pass'])

    def test_wrong_configuration_fails(self):
        jedit(self.root / 'cases/ATA-108/raw/configuration.json', lambda d: d['options'].update(hc_type='HC0'))
        out = self.audit(); c = next(x for x in out['cases'] if x['case_id'] == 'ATA-108')
        self.assertIn('configuration mismatch', c['detail'])

    def test_oracle_file_change_rejects_the_archive(self):
        bad = self.tmp / 'expected.csv'; bad.write_bytes(x14.EXPECTED.read_bytes() + b'ATA-101,welch.F,0,0,0,EXACT,x\n')
        old = dict(x14.FILES)
        try:
            x14.FILES['x14_expected_sha256'] = bad
            with self.assertRaises(ValueError):
                review.audit(Path(EVID), Path(FIXT))
        finally:
            x14.FILES.clear(); x14.FILES.update(old)


@unittest.skipUnless(LEG33 and FIXT, 'ATA_LEGACY33_ZIPS / ATA_FIXTURES_ZIP not set')
class Legacy033(unittest.TestCase):
    """The accepted adapter-0.3.3 archives: STRICT replay by 0.4.0 refuses them (other controller code); --legacy replays
    them with exactly the outcome their own summary claims; --rescore still scores them diagnostically."""

    def test_strict_refused_legacy_identical(self):
        for z in LEG33:
            with self.assertRaises(ValueError):
                review.audit(Path(z), Path(FIXT))
            m = json.loads(zipfile.ZipFile(z).read('run_manifest.json'))
            ws = m['worker_sha256']; wt = m['worker_tree_sha256']
            out = review.audit(Path(z), Path(FIXT), ws, wt, legacy=True)
            self.assertEqual(out['mode'], 'LEGACY_STRICT_REPLAY'); self.assertTrue(out['consistent_with_claimed_summary'], z)
            claimed = json.loads(zipfile.ZipFile(z).read('summary.json'))
            self.assertEqual([{k: v for k, v in c.items()} for c in out['cases']], claimed)
            r = review.audit(Path(z), Path(FIXT), ws, wt, rescore=True)
            self.assertEqual(r['mode'], 'DIAGNOSTIC_RESCORE')


if __name__ == '__main__':
    unittest.main(verbosity=2)
