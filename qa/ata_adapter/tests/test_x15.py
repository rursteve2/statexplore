"""Adapter 0.5.0 / ATA-CONTRACT-1.5.0: the C + D cases ATA-201 ... ATA-206 (controller/x15.py).

Pure part (always): fixture and contract reproducibility, inventory, reference binding, exact arithmetic of the
controller against the R leg, the documented identity rules, the application-version table, the legacy 0.4.5 pin.
Evidence part (needs R; skipped without ATA_PORTABLE_DIR = an extracted accepted alpha.2 portable whose R / rlib is used):
the worker runs the six cases against the candidate source (ATA_CANDIDATE_SRC, default: this checkout's src/), every
case must score CONTRACT_PASS, and every NEGATIVE CONTROL - one tampered value or record - must fail its own check (or
the environment requirement it targets). A developer tree that still reports the previous application version is
scored with that version substituted (stated in the skip / test output); the version check itself is tested on its own.
"""
import copy, hashlib, json, math, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'reference/x15')); sys.path.insert(0, str(ROOT / 'reference/contracts'))
from controller import adapter as A, review, x14, x15  # noqa: E402

PORTABLE = os.environ.get('ATA_PORTABLE_DIR')
FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG45 = [p for p in os.environ.get('ATA_LEGACY45_ZIPS', '').split(os.pathsep) if p]
# frozen 0.4.5 archives ran the Alpha.3 QA program: its pins come from outside the archives (Alpha.3 RELEASE_HASHES)
LEG45_PINS = (os.environ.get('ATA_LEGACY45_QA_SHA256'), os.environ.get('ATA_LEGACY45_TREE_SHA256'))
CAND = Path(os.environ.get('ATA_CANDIDATE_SRC') or ROOT.parents[1] / 'src')


class Pure15(unittest.TestCase):
    def test_versions(self):
        # adapters 0.6.0 / 0.7.0 / 0.8.0 keep ATA-CONTRACT-1.5.0 unchanged (test_x18 pins the current versions)
        self.assertEqual((x15.VERSION, x14.VERSION), ('ATA-CONTRACT-1.5.0', 'ATA-CONTRACT-1.4.3'))
        self.assertEqual({k: v for k, v in A.CANDIDATE_RULE.items() if k not in (A.ADAPTER_VERSION, '0.6.0', '0.7.0', '0.8.0', '0.9.0', '0.10.0', '0.10.1', '0.11.0', '0.11.1', '0.11.2', '0.11.3', '0.12.0', '0.12.1', '0.13.0', '0.13.1')},
                         {'0.4.4': '1.4.0-alpha.3', '0.4.5': '1.4.0-alpha.3', '0.5.0': '1.4.0-alpha.5'})
        self.assertEqual(A.IDS_15, A.IDS_13 + x14.IDS + x15.IDS)

    def test_expected_version_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ver, mode, want in (('0.5.0', 'SOURCE_CANDIDATE_UNACCEPTED', '1.4.0-alpha.5'), ('0.5.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.4.0-alpha.5'),
                                    ('0.5.0', 'SOURCE_REAL_R_PILOT_NOT_PORTABLE', '1.4.0-alpha.2'), ('0.4.5', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.4.0-alpha.3'),
                                    ('0.4.4', 'SOURCE_CANDIDATE_UNACCEPTED', '1.4.0-alpha.3'), ('0.4.3', 'SOURCE_CANDIDATE_UNACCEPTED', '1.4.0-alpha.2')):
                run = Path(tmp) / ver / mode; d = run / 'cases' / 'ATA-201'; d.mkdir(parents=True)
                (run / 'run_manifest.json').write_text(json.dumps({'adapter': ver, 'mode': mode}), encoding='utf-8')
                self.assertEqual(A.expected_app_version(d), want, (ver, mode))
                for wrong in {'1.4.0-alpha.2', '1.4.0-alpha.3', '1.4.0-alpha.4', '1.4.0-alpha.5'} - {want}:
                    with self.assertRaisesRegex(ValueError, 'application version mismatch'):
                        x14._env_checks(A, d, {'app_version': wrong, 'frozen': False}, None, None)

    def test_fixtures_are_reproduced_byte_for_byte(self):
        import make_fixtures
        with tempfile.TemporaryDirectory() as tmp:
            for p in make_fixtures.build(tmp):
                self.assertEqual(p.read_bytes(), (x15.FIXTURES / p.name).read_bytes(), p.name)

    def test_contract_and_case_map_are_reproduced(self):
        import build_contract_x15 as b
        with tempfile.TemporaryDirectory() as tmp:
            n = b.build(Path(tmp) / 'c.csv', Path(tmp) / 'm.csv')
            self.assertEqual((Path(tmp) / 'c.csv').read_bytes(), x15.CONTRACT.read_bytes())
            self.assertEqual((Path(tmp) / 'm.csv').read_bytes(), x15.CASE_MAP.read_bytes())
        self.assertEqual(n, 95)

    def test_inventory_and_binding(self):
        rows = x15.load_contract()
        per = {c: sum(r['case_id'] == c for r in rows) for c in x15.IDS}
        self.assertEqual(per, {'ATA-201': 33, 'ATA-202': 12, 'ATA-203': 18, 'ATA-204': 9, 'ATA-205': 8, 'ATA-206': 15})
        self.assertTrue(all(r['check_id'].startswith(r['case_id'] + '.') for r in rows))
        refs = x15.load_references()
        self.assertEqual(len(refs), 66)
        self.assertEqual({r['case_id']: r['dataset_sha256'] for r in x15.case_map()},
                         {c: WORKER.DATASET_HASHES[c] for c in x15.IDS})

    def test_worker_declares_what_the_case_map_declares(self):
        for r in x15.case_map():
            conf = r['configuration']
            self.assertEqual(conf['measures'], WORKER.X15_MEASURES.get(r['case_id'], {}), r['case_id'])
        conf = {r['case_id']: r['configuration'] for r in x15.case_map()}
        self.assertEqual(conf['ATA-201']['fields']['spec'], WORKER.X15_SCREEN)
        self.assertEqual(conf['ATA-206']['fields']['settings'], WORKER.X15_AMD)
        self.assertEqual(conf['ATA-203']['fields']['style'], WORKER.X15_STYLE)

    def test_exact_padjust_equals_the_r_leg(self):
        """The controller's exact p.adjust of the R p-values reproduces R's p.adjust (frozen R leg) for all 4 methods."""
        refs = x15.load_references(); keys = list(x15.PRED)
        p = [float(refs['X15:scr.p.' + k, 'ATA-201'][0]) for k in keys]
        for m in x15.METHODS:
            got = [float(v) for v in x15.padj_exact(p, 4, m, keys)]
            want = [float(refs[f'X15:scr.padj.{m}.{k}', 'ATA-201'][0]) for k in keys]
            for g, w in zip(got, want):
                self.assertLessEqual(abs(g - w), 1e-15 * w, m)

    def test_exact_padjust_negative_controls(self):
        p = [0.01, 0.02, 0.03, 0.5]
        self.assertEqual([float(x) for x in x15.padj_exact(p, 4, 'bonferroni', 'abcd')], [0.04, 0.08, 0.12, 1.0])
        self.assertEqual([float(x) for x in x15.padj_exact(p, 4, 'holm', 'abcd')], [0.04, 0.06, 0.06, 0.5])
        self.assertEqual([float(x) for x in x15.padj_exact(p, 4, 'BH', 'abcd')], [0.04, 0.04, 0.04, 0.5])
        by = [float(x) for x in x15.padj_exact(p, 4, 'BY', 'abcd')]
        self.assertAlmostEqual(by[0], 0.04 * (1 + 1 / 2 + 1 / 3 + 1 / 4), places=15)

    def test_identity_rules(self):
        import build_x15
        ids, fam = build_x15.identity_keys(); refs = x15.load_references()
        for k, v in ids.items():
            self.assertEqual(refs['X15:scr.hid.' + k, 'ATA-201'][0], v)
        changed = copy.deepcopy(build_x15.declared_identities()['g']); changed['reference'] = 'trt'   # another reference category
        self.assertNotEqual('h2-' + build_x15._digest(changed)[:20], ids['g'])
        self.assertEqual(len(set(fam.values())), 4)
        a = x15.amd_family_id('run1', 'overall', 'BY', ['0.1', '1.1'])
        self.assertTrue(a.startswith('amdfam-') and len(a) == 23)
        self.assertNotEqual(a, x15.amd_family_id('run1', 'overall', 'BH', ['0.1', '1.1']))
        self.assertNotEqual(a, x15.amd_family_id('run1', 'overall', 'BY', ['0.1']))

    def test_same_multiset_detects_swaps_and_duplicates(self):
        want = [(1.0, 2.0), (2.0, 3.0)]
        self.assertEqual(x15.same_multiset([(2.0, 3.0), (1.0, 2.0)], want, rel=1e-9), '')
        self.assertTrue(x15.same_multiset([(1.0, 3.0), (2.0, 2.0)], want, rel=1e-9))   # swapped y
        self.assertTrue(x15.same_multiset([(1.0, 2.0), (1.0, 2.0)], want, rel=1e-9))   # duplicated
        self.assertTrue(x15.same_multiset([(1.0, 2.0)], want, rel=1e-9))               # missing
        self.assertTrue(x15.same_multiset([(1.0, None), (2.0, 3.0)], want, rel=1e-9))  # not finite
        self.assertTrue(x15.same_multiset(None, want, rel=1e-9))

    def test_legacy_045_is_declared(self):
        L = review.LEGACY['0.4.5']
        self.assertEqual((L['contract'], L['controller_digest'], L['manifest_keys']),
                         (x14.VERSION, '10a85915529f104ba1b05b134cbcd60b087c57d5fe924540c83ab435382c69ff', review.LEGACY['0.4.3']['manifest_keys']))
        self.assertEqual(sum(v.endswith('(0.4.5)') for v in review.LEGACY_ARCHIVES.values()), 3)

    def test_x15_cases_have_no_planned_gui(self):
        self.assertFalse(any(A.gui_planned(c, '0.5.0') for c in x15.IDS))   # adapter 0.5.0 planned no A3 for them (0.6.0: test_x16)
        self.assertTrue(all(A.gui_planned(c, '0.5.0') and A.gui_planned(c) for c in A.IDS_13[:8] + x14.IDS[:14]))

    def test_frozen_controller_bundles_the_15_files(self):
        spec = (ROOT / 'launcher/ata_controller.spec').read_text(encoding='utf-8')
        for f in [x15.CONTRACT, x15.EXPECTED, x15.CASE_MAP] + sorted(x15.FIXTURES.glob('*.csv')):
            self.assertIn('"%s"' % f.name, spec, f.name)
        self.assertIn('"controller.x15"', spec)

    def test_worker_copy_in_the_application(self):
        self.assertEqual((ROOT.parents[1] / 'src/statexplore/ata_pilot.py').read_bytes(), (ROOT / 'worker/pilot_worker.py').read_bytes())


def setUpModule():
    """The worker module (no statexplore import at module level) for its declared constants."""
    global WORKER
    import importlib.util
    spec = importlib.util.spec_from_file_location('pilot_worker_x15', ROOT / 'worker/pilot_worker.py')
    WORKER = importlib.util.module_from_spec(spec); spec.loader.exec_module(WORKER)


# ---- evidence: run the six cases once, then tamper copies ------------------------------------------------------------------
def _run_cases(out):
    rs = Path(PORTABLE) / 'R/bin/x64/Rscript.exe'; rl = Path(PORTABLE) / 'rlib'
    env = {k: v for k, v in os.environ.items() if k.upper() in A.ENV_KEEP}
    env.update(PYTHONPATH=str(CAND), PYTHONNOUSERSITE='1', STATEXPLORE_R_LIB=str(rl), R_LIBS=str(rl), R_LIBS_USER=str(rl), R_LIBS_SITE=str(rl))
    for case in x15.case_map():
        c = case['case_id']; d = out / 'cases' / c; d.mkdir(parents=True)
        shutil.copy(x15.FIXTURES / case['fixture'], d / 'input.csv')
        with (d / 'worker.log').open('wb') as log:
            rc = subprocess.call([sys.executable, str(ROOT / 'worker/pilot_worker.py'), '--case', c, '--dataset', str(d / 'input.csv'),
                                  '--out', str(d / 'raw'), '--rscript', str(rs), '--rlib', str(rl)], env=env, stdout=log, stderr=subprocess.STDOUT)
        A.record_process(d, {}, 'worker', rc, False)
    (out / 'run_manifest.json').write_text(json.dumps({'adapter': A.ADAPTER_VERSION, 'mode': 'SOURCE_CANDIDATE_UNACCEPTED'}), encoding='utf-8')


@unittest.skipUnless(PORTABLE, 'ATA_PORTABLE_DIR not set (needs the accepted R runtime)')
class Evidence15(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='ata_x15_')); cls.base = cls.tmp / 'base'
        _run_cases(cls.base)
        cls.reported = json.loads((cls.base / 'cases/ATA-202/raw/environment.json').read_text(encoding='utf-8'))['app_version']
        cls.saved = dict(A.CANDIDATE_RULE)
        if cls.reported != A.CANDIDATE_APP_VERSION:   # developer tree before the integrator's version bump
            A.CANDIDATE_RULE[A.ADAPTER_VERSION] = cls.reported
        cls.refs = x15.load_references(); cls.cases = {c['case_id']: c for c in x15.case_map()}; cls.n = 0

    @classmethod
    def tearDownClass(cls):
        A.CANDIDATE_RULE.clear(); A.CANDIDATE_RULE.update(cls.saved)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def score(self, c, mutate=None):
        """(summary, {check id: verdict}) of case c after `mutate(raw folder)` on a fresh copy."""
        type(self).n += 1
        run = self.tmp / f't{self.n}'; d = run / 'cases' / c
        shutil.copytree(self.base / 'cases' / c, d); shutil.copy(self.base / 'run_manifest.json', run / 'run_manifest.json')
        (d / 'contract_checks.json').unlink(missing_ok=True)
        if mutate:
            mutate(d / 'raw')
        s, _ = x15.evaluate(c, d, self.cases[c], self.refs, None, str(CAND))
        return s, {r['check_id']: r['verdict'] for r in json.loads((d / 'contract_checks.json').read_text(encoding='utf-8'))}

    def red(self, c, mutate, *checks):
        s, v = self.score(c, mutate)
        self.assertEqual(s['status'], 'FAIL', (c, checks))
        for k in checks:
            self.assertEqual(v[f'{c}.{k}'], 'FAIL', (c, k, {x: y for x, y in v.items() if y != 'PASS'}))

    @staticmethod
    def jedit(f, fn):
        d = json.loads(f.read_text(encoding='utf-8')); fn(d); f.write_text(json.dumps(d), encoding='utf-8')

    def test_00_every_case_passes(self):
        for c in x15.IDS:
            s, v = self.score(c)
            self.assertEqual(s['status'], 'CONTRACT_PASS', (c, {k: x for k, x in v.items() if x != 'PASS'}))
            self.assertEqual(s['contract']['checks'], {'ATA-201': 33, 'ATA-202': 12, 'ATA-203': 18, 'ATA-204': 9, 'ATA-205': 8, 'ATA-206': 15}[c])

    # ---- ATA-201 ----
    def _hyp(self, m, pred, fn):
        def mut(raw):
            def f(r):
                fn(next(h for h in r['values']['screening']['hypotheses'] if h['predictor'] == pred))
            self.jedit(raw / f'screening_{m}.json', f)
        return mut

    def test_201_negative_controls(self):
        def fam(m, k, v):
            return lambda raw: self.jedit(raw / f'screening_{m}.json', lambda r: r['values']['screening']['family'].__setitem__(k, v))
        self.red('ATA-201', fam('BY', 'id', 'fam-v2-' + '0' * 20), 'family_id.BY')
        self.red('ATA-201', fam('holm', 'm', 5), 'family_size')
        self.red('ATA-201', self._hyp('BH', 'x2', lambda h: h.__setitem__('hypothesis_id', 'h2-' + '1' * 20)), 'hypothesis_id.x2')
        self.red('ATA-201', self._hyp('bonferroni', 'x2', lambda h: h.__setitem__('n', 55.0)), 'n.x2')
        self.red('ATA-201', self._hyp('BH', 'x3', lambda h: h.__setitem__('p', h['p'] * (1 + 1e-8))), 'p.x3')
        self.red('ATA-201', self._hyp('holm', 'g', lambda h: h.__setitem__('p_adj', h['p_adj'] * (1 + 1e-8))), 'p_adj.holm', 'arith.holm')
        # arithmetic alone: an adjusted p off by 1e-11 is inside the reference class (1e-9) but not the exact rule (1e-12)
        self.red('ATA-201', self._hyp('BY', 'x1', lambda h: h.__setitem__('p_adj', h['p_adj'] * (1 + 1e-11))), 'arith.BY')
        self.red('ATA-201', self._hyp('BH', 'const', lambda h: h.update(p_adj=1.0)), 'refused.const')
        self.red('ATA-201', lambda raw: self.jedit(raw / 'screening_refusals.json', lambda r: r.__setitem__('duplicate_row', {'refused': False})), 'duplicate_row')
        self.red('ATA-201', lambda raw: self.jedit(raw / 'screening_refusals.json', lambda r: r.__setitem__('duplicate_record_problems', [])), 'duplicate_record')
        self.red('ATA-201', lambda raw: self.jedit(raw / 'screening_refusals.json', lambda r: r['duplicate_record_transfer'].__setitem__('refused', False)), 'duplicate_transfer')
        self.red('ATA-201', lambda raw: self.jedit(raw / 'screening_holm.json', lambda r: r['engine']['packages'].__setitem__('stats', '4.6.1')), 'runtime')
        s, v = self.score('ATA-201', lambda raw: (raw / 'screening_refusals.json').unlink())
        self.assertEqual((s['status'], v['ATA-201.duplicate_row']), ('INCOMPLETE', 'MISSING'))

    # ---- ATA-202 ----
    def test_202_negative_controls(self):
        def path(pid, fn):
            return lambda raw: self.jedit(raw / 'assistant.json', lambda a: fn(next(p for p in a['paths'] if p['path_id'] == pid)))
        self.red('ATA-202', path('P03_ordinal_paired_two', lambda p: p['recommended'][0].__setitem__('key', 'wilcoxon_paired')),
                 'path.P03_ordinal_paired_two', 'ordinal_no_signed_rank')
        self.red('ATA-202', path('P01_survey_paired', lambda p: p.update(status='recommend')), 'path.P01_survey_paired')
        self.red('ATA-202', path('P08_ordinal_paired_three', lambda p: p.__setitem__('eligibility_problems', ['x'])), 'paths_eligible')
        self.red('ATA-202', lambda raw: self.jedit(raw / 'assistant.json', lambda a: a.__setitem__('ruleset_version', 'c07-1')), 'ruleset')
        self.red('ATA-202', lambda raw: self.jedit(raw / 'assistant.json', lambda a: a.__setitem__('leaves', 613)), 'tree')

    # ---- ATA-203 ----
    def test_203_negative_controls(self):
        def drawn(eng, name, fn):
            return lambda raw: self.jedit(raw / f'drawn_{eng}_{name}.json', fn)

        def gg(layer, part):
            return lambda d: next(g for g in d['geoms'] if g['layer'] == layer and g['part'] == part)['data']

        def base(layer, part):
            return lambda d: next(r for r in d['recorded'] if r['layer'] == layer and r['part'] == part)
        self.red('ATA-203', drawn('ggplot2', 'means', lambda d: gg('means', 'main')(d)['y'].__setitem__(1, gg('means', 'main')(d)['y'][1] + 1e-6)), 'drawn.ggplot2.means')
        self.red('ATA-203', drawn('base', 'means', lambda d: base('means', 'interval')(d)['ymax'].__setitem__(0, 99.0)), 'drawn.base.means')

        def swap(d):   # two raw points of different codes exchange their y: column multisets unchanged
            p = gg('points', 'main')(d); i, j = 0, p['x'].index(next(x for x in p['x'] if round(x) == 2)); p['y'][i], p['y'][j] = p['y'][j], p['y'][i]
        self.red('ATA-203', drawn('ggplot2', 'means', swap), 'drawn.ggplot2.means')
        self.red('ATA-203', drawn('base', 'hist', lambda d: base('bins', 'main')(d)['y'].__setitem__(0, 4)), 'drawn.base.hist')
        self.red('ATA-203', drawn('ggplot2', 'hist', lambda d: gg('bins', 'main')(d)['xmax'].__setitem__(0, 1.0001)), 'drawn.ggplot2.hist')
        pooled = (5 * 9.5388 + 6 * 20.304166666666667) / 11
        self.red('ATA-203', lambda raw: self.jedit(raw / 'payload_means.json', lambda p: p['layer_rows']['means']['y'].__setitem__(1, pooled)), 'mean.2')
        self.red('ATA-203', lambda raw: self.jedit(raw / 'payload_means.json', lambda p: p.__setitem__('x_categories', ['Same', 'Same', 'Other'])), 'categories')
        self.red('ATA-203', lambda raw: self.jedit(raw / 'payload_hist.json', lambda p: p['layer_rows']['bins']['y'].__setitem__(1, 4)), 'bins')
        self.red('ATA-203', lambda raw: (raw / 'plot_data_means.csv').write_bytes((raw / 'plot_data_means.csv').read_bytes() + b'\n'),
                 'identity.ggplot2', 'identity.base')
        self.red('ATA-203', drawn('base', 'hist', lambda d: d.__setitem__('payload', '0' * 64)), 'identity.base')
        self.red('ATA-203', lambda raw: self.jedit(raw / 'render.json', lambda r: r['ggplot2/hist'].__setitem__('app_verify_layers', ['x'])), 'app_verify')
        self.red('ATA-203', lambda raw: self.jedit(raw / 'render.json', lambda r: r['identity'].__setitem__('means_one_value_changed', r['identity']['means'])), 'payload_identity')

        def bundle(raw):
            ex = json.loads((raw / 'export.json').read_text(encoding='utf-8')); return raw / ex['folder']
        self.red('ATA-203', lambda raw: (bundle(raw) / 'figure.png').write_bytes((bundle(raw) / 'figure.png').read_bytes() + b'x'), 'export.files')
        self.red('ATA-203', lambda raw: (bundle(raw) / 'extra.csv').write_bytes(b'a\n'), 'export.files')
        self.red('ATA-203', lambda raw: self.jedit(raw / 'export.json', lambda e: e['manifest']['verification'].__setitem__('status', 'failed')), 'export.verification')
        self.red('ATA-203', lambda raw: self.jedit(raw / 'export.json', lambda e: e['manifest']['figure'].__setitem__('pixels', [289, 216])), 'export.figure')
        self.red('ATA-203', lambda raw: self.jedit(raw / 'consent.json', lambda e: e.__setitem__('written', ['plot_data.csv'])), 'consent_refused')
        self.red('ATA-203', lambda raw: (raw / 'export_refused/plot_data.csv').write_bytes(b'x'), 'consent_refused')

    # ---- ATA-204 ----
    def test_204_negative_controls(self):
        def band_payload(fn):
            return lambda raw: self.jedit(raw / 'payloads.json', lambda ps: fn(next(p for p in ps if p['plot_type'] == 'fitted_line_band')))
        self.red('ATA-204', lambda raw: self.jedit(raw / 'drawn_base_band.json', lambda d: next(r for r in d['recorded'] if r['layer'] == 'band')['ymin'].__setitem__(5, 0.0)), 'drawn.base')
        self.red('ATA-204', lambda raw: self.jedit(raw / 'drawn_ggplot2_band.json', lambda d: next(g for g in d['geoms'] if g['layer'] == 'fit')['data']['y'].__setitem__(0, 1.0)), 'drawn.ggplot2')
        self.red('ATA-204', band_payload(lambda p: p['layer_rows']['fit']['y'].__setitem__(3, p['layer_rows']['fit']['y'][3] * (1 + 1e-7))), 'band')
        self.red('ATA-204', band_payload(lambda p: p['source']['binding'].__setitem__('rows', '0' * 64)), 'sample')
        self.red('ATA-204', lambda raw: self.jedit(raw / 'result.json', lambda r: next(t for t in r['tables'] if t['name'] == 'Coefficients')['rows'][1].__setitem__(1, 0.70)), 'coefficients')
        self.red('ATA-204', lambda raw: self.jedit(raw / 'drawn_ggplot2_band.json', lambda d: d.__setitem__('data_sha256', '0' * 64)), 'identity.ggplot2')

    # ---- ATA-205 ----
    def test_205_negative_controls(self):
        def b(k, fn):
            return lambda raw: self.jedit(raw / 'binding.json', lambda x: fn(x[k]))
        self.red('ATA-205', b('verified', lambda v: v.update(status='mismatch', ok=False)), 'verified')
        self.red('ATA-205', b('historical_identity_schema', lambda v: v.update(status='verified', ok=True)), 'historical_identity_schema')
        self.red('ATA-205', b('changed_data', lambda v: v.update(problems=['something else'])), 'changed_data')
        self.red('ATA-205', b('tampered_plot_rows', lambda v: v.update(status='unverifiable')), 'tampered_plot_rows')
        self.red('ATA-205', b('studio_tampered', lambda v: v.update(refused=False)), 'studio_refuses')
        self.red('ATA-205', b('binding', lambda v: v.update(script_sha256='0' * 64)), 'binding_record')

    # ---- ATA-206 ----
    def test_206_negative_controls(self):
        def t(tid, fn):
            return lambda raw: self.jedit(raw / 'amd.json', lambda a: fn(next(x for x in a['tests'] if x['test_id'] == tid)))
        self.red('ATA-206', t('9.2', lambda x: x.__setitem__('statistic', x['statistic'] * (1 + 1e-6))), 'lr.9.2')
        self.red('ATA-206', t('0.1', lambda x: x.__setitem__('log_p_adj', x['log_p_adj'] + 1e-9)), 'by_arith')
        self.red('ATA-206', t('1.0', lambda x: x.__setitem__('family_id', 'amdfam-' + '0' * 16)), 'family_ids')
        self.red('ATA-206', t('6.0', lambda x: x.__setitem__('family_size', 5)), 'family_sizes')
        self.red('ATA-206', t('2.1', lambda x: x.__setitem__('adj_method', 'Benjamini-Hochberg within Whole-model test')), 'methods')
        self.red('ATA-206', lambda raw: self.jedit(raw / 'amd.json', lambda a: a['engine']['packages'].__setitem__('MASS', '7.3-65')), 'runtime')

    # ---- environment requirements (fail the case before any check) ----
    def test_environment_requirements(self):
        for c, mutate, msg in (
                ('ATA-203', lambda raw: self.jedit(raw / 'environment.json', lambda e: e.__setitem__('app_version', '1.3.6')), 'application version mismatch'),
                ('ATA-201', lambda raw: (raw.parent / 'input.csv').write_bytes(b'x'), 'fixture identity mismatch'),
                ('ATA-206', lambda raw: self.jedit(raw / 'configuration.json', lambda e: e['settings'].__setitem__('correction', 'BH')), 'configuration field settings'),
                ('ATA-205', lambda raw: self.jedit(raw / 'environment.json', lambda e: e.__setitem__('worker_script_sha256', '0' * 64)), 'R worker script'),
                ('ATA-202', lambda raw: self.jedit(raw / 'worker_status.json', lambda e: e.__setitem__('status', 'ERROR')), 'worker incomplete')):
            with self.assertRaisesRegex(ValueError, msg):
                self.score(c, mutate)


@unittest.skipUnless(LEG45 and FIXT, 'ATA_LEGACY45_ZIPS / ATA_FIXTURES_ZIP not set')
class Legacy045Replay(unittest.TestCase):
    """The Alpha.3 release evidence (adapter 0.4.5, ATA-CONTRACT-1.4.3) still replays: --legacy CONSISTENT with its own
    outcome; a strict (current) replay rejects it as written by another adapter."""
    def test_legacy_replay(self):
        import zipfile
        for z in LEG45:
            run = json.loads(zipfile.ZipFile(z).read('run_manifest.json'))
            frozen = run['mode'] == 'FROZEN_QA_PILOT_UNACCEPTED_HOST'
            if frozen and not all(LEG45_PINS):
                continue
            out = review.audit(Path(z), Path(FIXT), *(LEG45_PINS if frozen else (None, None)), legacy=True)
            self.assertEqual((out['mode'], out['archive_adapter'], out['consistent_with_claimed_summary']), ('LEGACY_STRICT_REPLAY', '0.4.5', True), z)
            with self.assertRaisesRegex(ValueError, 'archive written by adapter 0.4.5'):
                review.audit(Path(z), Path(FIXT), *(LEG45_PINS if frozen else (None, None)))


if __name__ == '__main__':
    unittest.main()
