"""Adapter 0.10.0 / ATA-CONTRACT-1.9.0 (v1.5.0, kit workstream): ATA-216 ... ATA-219 (controller/x19.py, worker/pilot_worker_x19.py).

Pure part (always): contract / case map / derived inputs reproduced by build_contract_x19.py and pinned; the references are
byte copies of the v1.5.0 fixtures (tests/fixtures/v150, when present) and their derivations are re-verified; a tampered
reference or input is refused; the worker holds the declared requests (no expected value, no predeclared outcome); the
controller's own scorers (table cell selection, unsafe-code scan, half-unit rule) on synthetic inputs.
Evidence part (ATA_CANDIDATE_PORTABLE_DIR = a folder holding the candidate's R/ and rlib/ (v1.5.0: mice 3.20.0 bundled);
ATA_CANDIDATE_SRC = the candidate src/ reporting 1.5.0, default this checkout's src/): the four cases run against the
candidate source; every case CONTRACT_PASS and a negative control per check family (each mutation fails its own check).
A tree that still reports 1.4.0 fails closed with 'application version mismatch' (test_unmodified_version_is_refused).
"""
import hashlib, json, math, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'reference/contracts'))
from controller import adapter as A, contract, runtime, x15, x19  # noqa: E402

CAND_PORTABLE = os.environ.get('ATA_CANDIDATE_PORTABLE_DIR')
CAND = Path(os.environ.get('ATA_CANDIDATE_SRC') or ROOT.parents[1] / 'src')
FIXTURES_V150 = ROOT.parents[1] / 'tests/fixtures/v150'


def setUpModule():
    global WORKER
    import importlib.util
    sys.path.insert(0, str(ROOT / 'worker'))
    try:
        spec = importlib.util.spec_from_file_location('pilot_worker_x19_t', ROOT / 'worker/pilot_worker_x19.py')
        WORKER = importlib.util.module_from_spec(spec); spec.loader.exec_module(WORKER)
    finally:
        sys.path.remove(str(ROOT / 'worker'))


class Pure19(unittest.TestCase):
    def test_contract_and_case_map_reproducible_and_pinned(self):
        import build_contract_x19 as b
        with tempfile.TemporaryDirectory() as tmp:
            fx = Path(tmp) / 'fx'; fx.mkdir()
            n = b.build(Path(tmp) / 'c.csv', Path(tmp) / 'm.csv', fx)
            self.assertEqual(n, 38)
            self.assertEqual((Path(tmp) / 'c.csv').read_bytes(), x19.CONTRACT.read_bytes())
            self.assertEqual((Path(tmp) / 'm.csv').read_bytes(), x19.CASE_MAP.read_bytes())
            for f in fx.iterdir():
                self.assertEqual(f.read_bytes(), (x19.REF / x19.FX / f.name).read_bytes(), f.name)
        self.assertEqual({k: A.sha(f) for k, f in x19.FILES.items()},
                         {'contract_x19_sha256': 'd203037548d6ab0133068558540609bd32ad0909b94cd3df78b84e1e04f520ab',
                          'x19_case_map_sha256': 'f8a37ef659eaad95ba44cd0a98f9f4379062b4a615069313ab015d24b1ed894f'})
        rows = x19.load_contract()
        self.assertEqual({c: len([r for r in rows if r['case_id'] == c]) for c in x19.IDS},
                         {'ATA-216': 10, 'ATA-217': 9, 'ATA-218': 6, 'ATA-219': 13})

    def test_references_are_the_v150_fixtures(self):
        for name in x19.REFERENCES:
            x19.reference(name)                                                      # pinned (fail closed otherwise)
        src = {'pf06_cases.json': 'V15-PF06/cases.json', 'pf06_expected.csv': 'V15-PF06/expected.csv',
               'pf06_pf043_fits.json': 'V15-PF06/pf043_fits.json', 'pf07_data.csv': 'V15-PF07/PF07_data.csv',
               'pf07_completions.csv': 'V15-PF07/PF07_completions.csv', 'pf07_expected.csv': 'V15-PF07/expected.csv',
               'pf07_adverse.json': 'V15-PF07/adverse.json', 'pf15_cases.json': 'V15-PF15/cases.json'}
        for name, rel in src.items():
            f = FIXTURES_V150 / rel
            if f.is_file():                                                          # the developer tree (not shipped in the kit)
                self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest(), x19.REFERENCES[name], rel)
                sums = (f.parent / 'SHA256SUMS')
                if sums.is_file():
                    self.assertIn(f'{x19.REFERENCES[name]}  {f.name}', sums.read_text(encoding='utf-8'))

    def test_inputs_are_the_declared_derivations(self):
        cm = {r['case_id']: r for r in x19.case_map()}                               # re-derives and compares (fail closed)
        self.assertEqual({c: r['dataset_sha256'] for c, r in cm.items()}, WORKER.X19_HASHES)
        pool = json.loads(x19.fixture_path(cm['ATA-216']['fixture']).read_text(encoding='utf-8'))
        text = json.dumps(pool)
        for k in ('"status"', '"reason"', '"d1_status"', '"d1_reason"', '"what"', '"source"'):
            self.assertNotIn(k, text)                                                # no predeclared outcome reaches the worker
        self.assertEqual((len(pool['scalar']), len(pool['vector']), len(pool['d2'])), (24, 14, 6))
        orig, comp = WORKER.x19_split_pf07(x19.fixture_path(cm['ATA-217']['fixture']).read_bytes())
        self.assertEqual((orig, comp), (x19.reference('pf07_data.csv'), x19.reference('pf07_completions.csv')))
        self.assertEqual(x19.fixture_path(cm['ATA-219']['fixture']).read_bytes(), x19.prec_values_csv())
        # a tampered reference / input is refused
        saved = dict(x19.REFERENCES)
        try:
            x19.REFERENCES['pf06_expected.csv'] = '0' * 64
            with self.assertRaisesRegex(contract.ContractError, 'pinned SHA-256'):
                x19.reference('pf06_expected.csv')
        finally:
            x19.REFERENCES.clear(); x19.REFERENCES.update(saved)
        with self.assertRaisesRegex(contract.ContractError, 'headers differ'):
            x19.derive_pf07_long(b'"x","y"\n1,2\n', x19.reference('pf07_completions.csv'))

    def test_edu_fixture_is_the_pf15_basic_data(self):
        gen = ROOT.parents[1] / 'tests/v150_rcode_data.py'
        if not gen.is_file():
            self.skipTest('the V15-PF15 generator is not part of this tree (kit copy)')
        code = ('import sys,io;sys.path.insert(0,%r);import v150_rcode_data as D;b=io.StringIO();D.basic().to_csv(b,index=False,lineterminator="\\n");'
                'sys.stdout.buffer.write(b.getvalue().encode("utf-8"))') % str(gen.parent)
        p = subprocess.run([sys.executable, '-c', code], capture_output=True, timeout=120)
        if p.returncode != 0 and b'No module named' in p.stderr:
            self.skipTest('numpy / pandas not available to regenerate the data')
        self.assertEqual(p.returncode, 0, p.stderr[-500:])
        self.assertEqual(p.stdout, (x19.REF / x19.FX / 'x19_edu_basic.csv').read_bytes())

    def test_worker_declarations(self):
        cm = {r['case_id']: r['configuration'] for r in x19.case_map()}
        self.assertEqual(WORKER.X19, tuple(x19.IDS))
        self.assertEqual((WORKER.X19_MI_LABELS, WORKER.X19_MI_CONFIGS, WORKER.X19_MI_ADVERSE), (x19.MI_LABELS, x19.MI_CONFIGS, x19.MI_ADVERSE))
        self.assertEqual(cm['ATA-217']['fields'], {'labels': x19.MI_LABELS, 'configs': x19.MI_CONFIGS, 'adverse': x19.MI_ADVERSE})
        self.assertEqual(WORKER.X19_EDU_CASES, x19.edu_definitions()); self.assertEqual(cm['ATA-218']['fields']['cases'], x19.edu_definitions())
        self.assertEqual(WORKER.X19_EDU_MEASURES, cm['ATA-218']['measures'])
        self.assertEqual(len([x for c in x19.edu_definitions() for x in c['compare']]), 20)
        src = (ROOT / 'worker/pilot_worker_x19.py').read_text(encoding='utf-8')
        for ref in ('pf06_expected', 'pf07_expected', 'adverse.json', 'x19_prec_v14_golden', 'import controller', 'from controller'):
            self.assertNotIn(ref, src)                                               # the worker reads no reference

    def test_scorer_table_value_and_unsafe_scan(self):
        res = {'tables': [{'name': 'Coefficients (log scale)', 'columns': ['term', 'B'], 'rows': [['(Intercept)', 1.0], ['x', 2.0], ['g', 3.0]],
                           'row_names': []}]}
        self.assertEqual(x19.table_value(res, 'Coefficients', 'B', 1), 2.0)
        self.assertEqual(x19.table_value(res, 'Coefficients', 'B', -1), 3.0)
        self.assertEqual(x19.table_value(res, 'Coefficients', 'B', 'x'), 2.0)
        self.assertIsNone(x19.table_value(res, 'Coefficients', 'se', 0)); self.assertIsNone(x19.table_value(res, 'Other', 'B', 0))
        code = '# install.packages("x")\nmessage("run install.packages(\\"emmeans\\") first")\nfit <- lm(y ~ x, data = your_data)\n`system(x)` <- 1\n'
        self.assertEqual(x19._unsafe_lines(code), [])
        self.assertEqual(len(x19._unsafe_lines(code + 'system("calc")\n  install.packages ("x")\nsetwd("C:/")\n')), 3)

    def test_scorer_half_unit_rule(self):
        self.assertTrue(x19._within('1.235', 1.23456789)[0]); self.assertFalse(x19._within('1.236', 1.23456789)[0])
        self.assertTrue(x19._within('1,234,567', 1234567.0)[0]); self.assertTrue(x19._within('&lt; 1e-300', 0.0)[1][0] == 'lt')
        self.assertTrue(x19._within('9.99e-05', 9.99e-05)[0]); self.assertFalse(x19._within('0.000', 0.0006)[0])   # '0' for 1e-7 is within half a unit: never_zero catches it


def _env():
    rl = Path(CAND_PORTABLE) / 'rlib'
    env = {k: v for k, v in os.environ.items() if k.upper() in A.ENV_KEEP}
    env.update(PYTHONPATH=str(CAND), PYTHONNOUSERSITE='1', STATEXPLORE_R_LIB=str(rl), R_LIBS=str(rl), R_LIBS_USER=str(rl), R_LIBS_SITE=str(rl),
               QT_QPA_PLATFORM='offscreen')
    return env


def _run_cases(out):
    rs = Path(CAND_PORTABLE) / 'R/bin/x64/Rscript.exe'; rl = Path(CAND_PORTABLE) / 'rlib'
    for case in x19.case_map():
        c = case['case_id']; d = out / 'cases' / c; d.mkdir(parents=True); proc = {}
        shutil.copy(x19.fixture_path(case['fixture']), d / 'input.csv')
        with (d / 'worker.log').open('wb') as log:
            rc = subprocess.call([sys.executable, str(ROOT / 'worker/pilot_worker_x19.py'), '--case', c, '--dataset', str(d / 'input.csv'),
                                  '--out', str(d / 'raw'), '--rscript', str(rs), '--rlib', str(rl)], env=_env(), stdout=log, stderr=subprocess.STDOUT)
        A.record_process(d, proc, 'worker', rc, False)
    (out / 'run_manifest.json').write_text(json.dumps({'adapter': A.ADAPTER_VERSION, 'mode': 'SOURCE_CANDIDATE_UNACCEPTED',
                                                       'runtime_rule': runtime.RULE_CURRENT, 'rscript_sha256': A.sha(rs)}), encoding='utf-8')


@unittest.skipUnless(CAND_PORTABLE, 'ATA_CANDIDATE_PORTABLE_DIR not set (needs the candidate R runtime with mice 3.20.0)')
class Evidence19(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='ata_x19_')); cls.base = cls.tmp / 'base'
        _run_cases(cls.base)
        cls.refs = x15.load_references(); cls.cases = {c['case_id']: c for c in x19.case_map()}; cls.n = 0
        cls.reported = json.loads((cls.base / 'cases/ATA-219/raw/environment.json').read_text(encoding='utf-8')).get('app_version')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def copy(self, c):
        type(self).n += 1
        run = self.tmp / f't{self.n}'; d = run / 'cases' / c
        shutil.copytree(self.base / 'cases' / c, d)
        shutil.copy(self.base / 'run_manifest.json', run / 'run_manifest.json')
        (d / 'contract_checks.json').unlink(missing_ok=True)
        return d

    def score(self, c, mutate=None):
        d = self.copy(c)
        if mutate:
            mutate(d / 'raw')
        s, _ = x19.evaluate(c, d, self.cases[c], self.refs, None, str(CAND))
        return s, {r['check_id']: r['verdict'] for r in json.loads((d / 'contract_checks.json').read_text(encoding='utf-8'))}

    def red(self, c, mutate, *checks):
        s, v = self.score(c, mutate)
        self.assertEqual(s['status'], 'FAIL', (c, checks))
        for k in checks:
            self.assertEqual(v[f'{c}.{k}'], 'FAIL', (c, k, {x: y for x, y in v.items() if y != 'PASS'}))

    @staticmethod
    def jedit(f, fn):
        d = json.loads(f.read_text(encoding='utf-8')); fn(d); f.write_text(json.dumps(d), encoding='utf-8')

    def setUp(self):
        if self.reported != A.CANDIDATE_APP_VERSION:
            self.skipTest(f'the candidate source reports {self.reported}, not {A.CANDIDATE_APP_VERSION} (before the integrator\'s version bump; '
                          'test_unmodified_version_is_refused covers it)')

    def test_00_every_case_passes(self):
        for c in x19.IDS:
            s, v = self.score(c)
            self.assertEqual(s['status'], 'CONTRACT_PASS', (c, {k: x for k, x in v.items() if x != 'PASS'},
                                                            (self.base / 'cases' / c / 'worker.log').read_text(errors='replace')[-3000:]))
            self.assertEqual(s['contract']['checks'], {'ATA-216': 10, 'ATA-217': 9, 'ATA-218': 6, 'ATA-219': 13}[c])

    def test_216_negative_controls(self):
        p = lambda fn: (lambda raw: self.jedit(raw / 'pooling.json', fn))   # noqa: E731
        self.red('ATA-216', p(lambda r: r['scalar']['S01'].__setitem__('qbar', 2.0 * (1 + 1e-9))), 'scalar')
        self.red('ATA-216', p(lambda r: r['scalar']['S08'].__setitem__('df', (r['scalar']['S08']['m'] - 1) / 1e-8)), 'scalar')   # a lambda floor
        self.red('ATA-216', p(lambda r: r['scalar']['A03'].update(status='ok', reason='')), 'scalar_adverse')
        self.red('ATA-216', p(lambda r: r['scalar']['A06'].__setitem__('df', 1.0)), 'scalar_adverse')
        self.red('ATA-216', p(lambda r: r['scalar']['S12'].__setitem__('p', 1e-300)), 'underflow')
        self.red('ATA-216', p(lambda r: r['vector']['V01']['T'][0].__setitem__(1, r['vector']['V01']['T'][0][1] * (1 + 1e-6))), 'vector')
        self.red('ATA-216', p(lambda r: r['vector']['V01']['contrasts']['a_minus_b'].__setitem__('t', 1.0)), 'contrasts', 'contrast_identity')
        self.red('ATA-216', p(lambda r: r['vector']['VA7']['d1']['VA7.D1[a,b]'].update(status='ok', reason='', F=1.0)), 'd1')
        self.red('ATA-216', p(lambda r: r['vector']['VA1'].update(status='ok', reason='')), 'vector_adverse')
        self.red('ATA-216', p(lambda r: r['d2']['D203'].__setitem__('F', r['d2']['D203']['F_untruncated'])), 'd2')
        self.red('ATA-216', p(lambda r: r.__setitem__('pooling_version', 'other')), 'version')
        self.red('ATA-216', p(lambda r: r['scalar'].pop('S14')), 'scalar')                  # a missing case is never a pass

    def test_217_negative_controls(self):
        p = lambda fn: (lambda raw: self.jedit(raw / 'mi_routes.json', fn))   # noqa: E731
        def term(r, cid, name):
            return next(t for t in r['configs'][cid]['terms'] if t['term'] == name)
        self.red('ATA-217', p(lambda r: r['configs']['C05']['per_imputation'][0]['estimates'].__setitem__('x1', r['configs']['C05']['per_imputation'][0]['estimates']['x1'] + 1e-6)), 'per_imputation')
        self.red('ATA-217', p(lambda r: term(r, 'C07', 'x1').__setitem__('qbar', term(r, 'C07', 'x1')['qbar'] + 1e-6)), 'pooled', 'ratio_rule')
        self.red('ATA-217', p(lambda r: term(r, 'C05', 'x2').__setitem__('fmi', term(r, 'C05', 'x2')['fmi'] * 1.001)), 'pooled')
        # never the mean of exponentiated per-imputation estimates
        self.red('ATA-217', p(lambda r: term(r, 'C08', 'x1')['ratio'].__setitem__('estimate', sum(math.exp(q['estimates']['x1']) for q in r['configs']['C08']['per_imputation']) / 5)),
                 'ratios', 'ratio_rule')
        self.red('ATA-217', p(lambda r: r['configs']['C05']['joint_tests'][0].__setitem__('df2', 1e9)), 'contrast_d1')
        self.red('ATA-217', p(lambda r: r['adverse']['AD1'].update(status='ok', reason='')), 'adverse')
        self.red('ATA-217', p(lambda r: r['adverse'].pop('AD8')), 'adverse')
        self.red('ATA-217', p(lambda r: r['configs']['C01'].__setitem__('route_id', 'MI-R03')), 'routes')
        self.red('ATA-217', p(lambda r: r['configs']['C04']['engine']['versions']['packages'].__setitem__('mice', '3.19.0')), 'runtime')
        self.red('ATA-217', p(lambda r: r['configs']['C05']['sample_flow'].__setitem__('analysed_per_imputation', [74] * 5)), 'sample')

    def test_218_negative_controls(self):
        e = lambda fn: (lambda raw: self.jedit(raw / 'edu_code.json', fn))   # noqa: E731
        self.red('ATA-218', e(lambda r: r['cases']['V15-PF15-C11']['values'].__setitem__('b1', [r['cases']['V15-PF15-C11']['values']['b1'][0] * (1 + 1e-6)])), 'agreement')
        self.red('ATA-218', e(lambda r: r['cases']['V15-PF15-C40'].__setitem__('returncode', 1)), 'fresh_r')
        self.red('ATA-218', e(lambda r: r['cases']['V15-PF15-C43']['values'].__setitem__('se', 'ERROR object not found')), 'fresh_r', 'agreement')
        self.red('ATA-218', e(lambda r: r['cases']['V15-PF15-C01'].__setitem__('exported_sha256', '0' * 64)), 'exported')
        self.red('ATA-218', e(lambda r: r['cases']['V15-PF15-C04']['manifest'].__setitem__('note', 'C:/Users/someone/x')), 'exported')
        self.red('ATA-218', e(lambda r: r['cases']['V15-PF15-C05'].__setitem__('edu_status', 'ILLUSTRATIVE_TEMPLATE')), 'routes')
        self.red('ATA-218', lambda raw: (raw / 'edu_code_2.R').write_bytes((raw / 'edu_code_2.R').read_bytes() + b'system("calc")\n'), 'safe_code')

    def test_219_negative_controls(self):
        q = lambda fn: (lambda raw: self.jedit(raw / 'precision.json', fn))   # noqa: E731
        self.red('ATA-219', q(lambda r: r['shown'].__setitem__('c02', '1.236')), 'cells_half_unit')
        self.red('ATA-219', q(lambda r: r['shown'].__setitem__('c02', '1.23')), 'cells_floor')              # v1.4-like coarse display
        self.red('ATA-219', q(lambda r: r['shown'].__setitem__('c09', '-0.000')), 'never_zero')    # within half a unit, but a nonzero shown as 0
        self.red('ATA-219', q(lambda r: r['shown'].__setitem__('p07', '0.0000')), 'never_zero')       # the v1.4 '0.0000' for 1.2e-10
        self.red('ATA-219', q(lambda r: r['shown'].__setitem__('p08', '&lt; 1e-300')), 'p_half_unit')        # 2e-300 is not below the floor
        self.red('ATA-219', q(lambda r: r['shown'].__setitem__('p02', '0.0500')), 'alpha_refs')               # the v1.4 text of 0.049996
        self.red('ATA-219', q(lambda r: r['shown'].__setitem__('p12', '1.0000')), 'never_zero')
        self.red('ATA-219', q(lambda r: r['shown'].__setitem__('q01', '1.0000')), 'bounds')
        self.red('ATA-219', q(lambda r: r['shown'].__setitem__('g1_2', r['shown']['g1_1'])), 'distinct')
        self.red('ATA-219', q(lambda r: r['specials'].__setitem__('nan', '—')), 'specials')
        self.red('ATA-219', q(lambda r: r['exact'].__setitem__('c08', '0.6667')), 'exact_view')
        self.red('ATA-219', q(lambda r: r['exact'].__setitem__('c13', '0.0')), 'exact_view')                  # -0.0 keeps its sign
        self.red('ATA-219', q(lambda r: r.__setitem__('exact_view_after', True)), 'exact_view')
        self.red('ATA-219', q(lambda r: r['v14'].__setitem__('c08', '0.6667')), 'v14_profile')
        self.red('ATA-219', q(lambda r: r['shown'].__setitem__('l02', '< 1e-300')), 'log_tail')
        self.red('ATA-219', q(lambda r: r['policy'].__setitem__('decimals', 2)), 'policy')


@unittest.skipUnless(CAND_PORTABLE, 'ATA_CANDIDATE_PORTABLE_DIR not set')
class VersionGate19(unittest.TestCase):
    def test_unmodified_version_is_refused(self):
        """A4-L01: a case of a current run (0.11.1) must report its candidate (1.6.1); a 1.4.0 report (or any other) is refused before scoring."""
        tmp = Path(tempfile.mkdtemp(prefix='ata_x19v_'))
        try:
            out = tmp / 'run'; d = out / 'cases/ATA-219'; d.mkdir(parents=True)
            shutil.copy(x19.fixture_path(next(c for c in x19.case_map() if c['case_id'] == 'ATA-219')['fixture']), d / 'input.csv')
            rs = Path(CAND_PORTABLE) / 'R/bin/x64/Rscript.exe'; rl = Path(CAND_PORTABLE) / 'rlib'
            rc = subprocess.call([sys.executable, str(ROOT / 'worker/pilot_worker_x19.py'), '--case', 'ATA-219', '--dataset', str(d / 'input.csv'),
                                  '--out', str(d / 'raw'), '--rscript', str(rs), '--rlib', str(rl)], env=_env())
            A.record_process(d, {}, 'worker', rc, False)
            (out / 'run_manifest.json').write_text(json.dumps({'adapter': A.ADAPTER_VERSION, 'mode': 'SOURCE_CANDIDATE_UNACCEPTED'}), encoding='utf-8')
            env = json.loads((d / 'raw/environment.json').read_text(encoding='utf-8'))
            case = next(c for c in x19.case_map() if c['case_id'] == 'ATA-219')
            if env['app_version'] == A.CANDIDATE_APP_VERSION:
                env['app_version'] = '1.4.0'; (d / 'raw/environment.json').write_text(json.dumps(env), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'application version mismatch'):
                x19.evaluate('ATA-219', d, case, x15.load_references(), None, str(CAND))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
