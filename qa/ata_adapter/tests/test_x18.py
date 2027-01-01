"""Adapter 0.8.0 / ATA-CONTRACT-1.8.0 (pre-beta WS-KIT): ATA-214, ATA-215, the unchanged runtime rule, 0.7.0 as legacy.
Beta.2: adapter 0.9.0 keeps ATA-CONTRACT-1.8.0 unchanged; its own pins (versions, candidate 1.4.0, 0.8.0 legacy, kit
texts, ATA-ARITH-1 in x18) are in test_v090.py. This file keeps asserting every 1.8.0 part.

Pure part (always): versions and the application-version table, contract / case-map reproducibility, pins and inventory,
the inputs (byte copies of the acceptance kit's generated fixtures), the worker / GUI-worker declarations, the A3 plan,
the frozen-controller bundle and kit texts, the legacy 0.7.0 declaration (archives, digest, manifest fields), the runtime
rule (beta.1 = the alpha.7 inventory, pin unchanged), and the controller's own arithmetic (derived project B, exact OLS,
clm score / information) on synthetic inputs.
Evidence part (ATA_CANDIDATE_PORTABLE_DIR = an extracted candidate portable, for its R runtime): the worker runs ATA-214 /
ATA-215 against the candidate source (ATA_CANDIDATE_SRC, default this checkout's src/; version 1.4.0-beta.1) under the
candidate runtime rule; every case CONTRACT_PASS and negative controls per check family. ATA_X18_GUI=1 also runs the A3
route of ATA-215 offscreen (GUI_PASS + negative controls). ATA_LEGACY70_ZIPS + ATA_FIXTURES_ZIP: the alpha.7 0.7.0
archives replay with --legacy (LEGACY_STRICT_REPLAY CONSISTENT) and are refused as current evidence.
"""
import hashlib, json, math, os, shutil, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'reference/contracts'))
from controller import adapter as A, review, runtime, x15, x16gui, x17, x17gui, x18, x18gui  # noqa: E402

CAND_PORTABLE = os.environ.get('ATA_CANDIDATE_PORTABLE_DIR')
GUI = os.environ.get('ATA_X18_GUI') == '1'
FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG70 = [p for p in os.environ.get('ATA_LEGACY70_ZIPS', '').split(os.pathsep) if p]
CAND = Path(os.environ.get('ATA_CANDIDATE_SRC') or ROOT.parents[1] / 'src')


def setUpModule():
    global WORKER, GWORKER
    import importlib.util
    spec = importlib.util.spec_from_file_location('pilot_worker_x18', ROOT / 'worker/pilot_worker.py')
    WORKER = importlib.util.module_from_spec(spec); spec.loader.exec_module(WORKER)
    sys.path.insert(0, str(ROOT / 'worker'))
    try:
        spec = importlib.util.spec_from_file_location('gui_worker_x18', ROOT / 'worker/gui_worker.py')
        GWORKER = importlib.util.module_from_spec(spec); spec.loader.exec_module(GWORKER)
    finally:
        sys.path.remove(str(ROOT / 'worker'))


class Pure18(unittest.TestCase):
    def test_versions(self):
        # Beta.2: adapter 0.9.0 (test_v090) keeps ATA-CONTRACT-1.8.0; 0.8.0 archives keep 1.4.0-beta.1 and replay with --legacy
        self.assertEqual((x18.VERSION, x17.VERSION), ('ATA-CONTRACT-1.8.0', 'ATA-CONTRACT-1.7.0'))
        self.assertEqual({k: v for k, v in A.CANDIDATE_RULE.items() if k not in (A.ADAPTER_VERSION, '0.9.0', '0.10.0', '0.10.1', '0.11.0', '0.11.1', '0.11.2', '0.11.3', '0.12.0', '0.12.1', '0.13.0', '0.13.1')},   # 0.9.0 / 0.10.0 / 0.10.1 / 0.11.0 / 0.11.1 / 0.11.2: test_v090 / test_v0100 / test_v0101 / test_v0110 / test_v0111 / test_v0112
                         {'0.4.4': '1.4.0-alpha.3', '0.4.5': '1.4.0-alpha.3', '0.5.0': '1.4.0-alpha.5',
                          '0.6.0': '1.4.0-alpha.6', '0.7.0': '1.4.0-alpha.7', '0.8.0': '1.4.0-beta.1'})
        self.assertEqual(A.IDS_18, A.IDS_17 + x18.IDS)
        self.assertEqual(A.IDS, A.IDS_18)
        self.assertEqual((len(A.IDS_17), len(A.IDS)), (37, 39))          # the 37 cases of 1.7.0 preserved, 2 added
        self.assertEqual(x18.IDS, ['ATA-214', 'ATA-215'])

    def test_expected_version_table(self):
        from controller import x14
        with tempfile.TemporaryDirectory() as tmp:
            for ver, mode, want in (('0.8.0', 'SOURCE_CANDIDATE_UNACCEPTED', '1.4.0-beta.1'), ('0.8.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.4.0-beta.1'),
                                    ('0.8.0', 'SOURCE_REAL_R_PILOT_NOT_PORTABLE', '1.4.0-alpha.2'), ('0.7.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.4.0-alpha.7')):
                run = Path(tmp) / ver / mode; d = run / 'cases' / 'ATA-214'; d.mkdir(parents=True)
                (run / 'run_manifest.json').write_text(json.dumps({'adapter': ver, 'mode': mode}), encoding='utf-8')
                self.assertEqual(A.expected_app_version(d), want, (ver, mode))
                for wrong in {'1.4.0-alpha.2', '1.4.0-alpha.7', '1.4.0-beta.1', '1.4.0'} - {want}:
                    with self.assertRaisesRegex(ValueError, 'application version mismatch'):
                        x14._env_checks(A, d, {'app_version': wrong, 'frozen': False}, None, None)

    def test_contract_and_case_map_are_reproduced_and_pinned(self):
        import build_contract_x18 as b
        with tempfile.TemporaryDirectory() as tmp:
            n = b.build(Path(tmp) / 'c.csv', Path(tmp) / 'g.csv', Path(tmp) / 'm.csv')
            self.assertEqual((Path(tmp) / 'c.csv').read_bytes(), x18.CONTRACT.read_bytes())
            self.assertEqual((Path(tmp) / 'g.csv').read_bytes(), x18.CONTRACT_GUI.read_bytes())
            self.assertEqual((Path(tmp) / 'm.csv').read_bytes(), x18.CASE_MAP.read_bytes())
        self.assertEqual(n, (20, 9))
        self.assertEqual({k: A.sha(f) for k, f in x18.FILES.items()},
                         {'contract_x18_sha256': '185d59a370ffe6a10276ca58f75a80ab55fe98f8472f2c392efc9ad8aeddbeac',
                          'contract_x18_gui_sha256': 'd5857c0a65810e6a4bf3170b17b46b5c6f404d1900bfda514e88583bb3d28c4c',
                          'x18_case_map_sha256': 'b7af63e4698fa44025c4dfe1546dbaec60591ac4d54edd796a585cd89428a232'})
        # every earlier contract file unchanged (1.7.0 pins as in test_x17)
        self.assertEqual({k: A.sha(f) for k, f in x17.FILES.items()},
                         {'contract_x17_sha256': '537d34f0851e55724a9a5ca8c29a96fd94ec92890eecd5d75eeebb7bb570b6d3',
                          'contract_x17_gui_sha256': '5c90071923e5e40380700c7cd32f6cca30559727aeba4837700d5c9677d45f84',
                          'x17_case_map_sha256': 'af2f60652fd6fcbb723747a30659e4ee9453ec755729a82c957cf14d5e0350e6'})

    def test_inventory(self):
        rows = x18.load_contract()
        self.assertEqual({c: sum(r['case_id'] == c for r in rows) for c in x18.IDS}, {'ATA-214': 10, 'ATA-215': 10})
        g = x18gui.load_contract()
        self.assertEqual(len(g), 9); self.assertTrue(all(r['check_id'].startswith('ATA-215.gui.') for r in g))
        # the 1.7.0 contracts still bind unchanged (41 A1, 19 A3)
        self.assertEqual((len(x17.load_contract()), len(x17gui.load_contract())), (41, 19))

    def test_inputs_are_the_kit_fixtures(self):
        cm = {r['case_id']: r for r in x18.case_map()}
        self.assertEqual({c: r['dataset_sha256'] for c, r in cm.items()}, {c: WORKER.DATASET_HASHES[c] for c in x18.IDS})
        import importlib.util     # the acceptance contract of this checkout (a standalone module): the kit's pins
        spec = importlib.util.spec_from_file_location('sx_acceptance_contract', ROOT.parents[1] / 'src/statexplore/acceptance/contract.py')
        K = importlib.util.module_from_spec(spec); spec.loader.exec_module(K)
        pins = K.GENERATED_FIXTURES
        self.assertEqual(A.sha(x18.fixture_path(cm['ATA-214']['fixture'])), pins['b1_d10.csv'])
        self.assertEqual(A.sha(x18.fixture_path(cm['ATA-215']['fixture'])), pins['b1_teach_a.csv'])
        # the controller's derived project B = the kit's project B (outcome + 100)
        self.assertEqual(hashlib.sha256(x18.derive_b(x18.fixture_path(cm['ATA-215']['fixture']).read_bytes())).hexdigest(), pins['b1_teach_b.csv'])

    def test_worker_declares_what_the_case_map_declares(self):
        conf = {r['case_id']: r['configuration'] for r in x18.case_map()}
        for c in x18.IDS:
            self.assertEqual(conf[c]['measures'], WORKER.X15_MEASURES[c], c)
        self.assertEqual(conf['ATA-214']['fields']['grid'], WORKER.X18_CLM_GRID); self.assertEqual(x18.CLM_GRID, WORKER.X18_CLM_GRID)
        self.assertEqual(conf['ATA-215']['fields']['model'], WORKER.X18_TEACH_MODEL)
        self.assertEqual((x18.ADVERSE, x18.VALID), (WORKER.X18_ADVERSE, WORKER.X18_VALID))
        self.assertEqual([[m, t] for m, t, _ in x18.MESSAGES], WORKER.X18_MESSAGES)   # the worker holds no verdict
        self.assertEqual(WORKER.X18, tuple(x18.IDS)); self.assertTrue(set(x18.IDS) <= set(WORKER.CASES))
        self.assertEqual(WORKER.x18_derive_b(b'y\n1.0000\n-0.5000\n'), x18.derive_b(b'y\n1.0000\n-0.5000\n'))
        self.assertEqual((GWORKER.GUI_2XX, GWORKER.GUI_X17, GWORKER.GUI_X18), (x16gui.IDS, x17gui.IDS, x18gui.IDS))

    def test_legacy_070_is_declared(self):
        L = review.LEGACY['0.7.0']
        self.assertEqual((L['contract'], L['controller_digest']), (x17.VERSION, 'e9413b2c2dded9f2a362fa4203bce5ec3e4c8d924b591152c9ca00031e840760'))
        self.assertEqual(L['manifest_keys'], review._M070)
        self.assertEqual(set(review._M080) - set(review._M070), set(x18.FILES))
        self.assertEqual(sorted(v for v in review.LEGACY_ARCHIVES.values() if v.endswith('(0.7.0)')),
                         ['Alpha.7 a7/kit candidate-source pilot ATA_Pilot_20261208_021041_de1e7c91 (0.7.0)',
                          'Alpha.7 release 5d36ac7 frozen pilot, real display ATA_Pilot_20261208_041044_37b6b86a (0.7.0)'])
        self.assertNotEqual(A.controller_digest(), L['controller_digest'])

    def test_gui_plan(self):
        self.assertEqual(A.GUI_2XX_18, A.GUI_2XX_17 + ('ATA-215',))        # ATA-214: A1 only (an API-level correction)
        self.assertEqual(A.GUI_2XX, A.GUI_2XX_18)                          # adapter 0.9.0: unchanged
        self.assertTrue(A.gui_planned('ATA-215')); self.assertFalse(A.gui_planned('ATA-214'))
        self.assertTrue(A.gui_planned('ATA-215', '0.8.0')); self.assertFalse(A.gui_planned('ATA-214', '0.8.0'))
        self.assertFalse(A.gui_planned('ATA-215', '0.7.0')); self.assertTrue(A.gui_planned('ATA-210', '0.7.0'))

    def test_frozen_controller_bundle_and_kit_texts(self):
        spec = (ROOT / 'launcher/ata_controller.spec').read_text(encoding='utf-8')
        for f in (x18.CONTRACT, x18.CONTRACT_GUI, x18.CASE_MAP, x18.REF / 'x18/fixtures/x18_clm.csv', x18.REF / 'x18/fixtures/x18_teach_a.csv',
                  x17.CONTRACT, x17.CONTRACT_GUI, x17.CASE_MAP, runtime.INVENTORY, runtime.INVENTORY_A6, runtime.ADDITIONS):
            self.assertIn('"%s"' % f.name, spec, f.name)
        self.assertIn('"controller.x18"', spec); self.assertIn('"controller.x18gui"', spec)
        ps1 = (ROOT / 'launcher/Run_ATA_Pilot.ps1').read_text(encoding='utf-8')
        self.assertIn("'--candidate-runtime'", ps1)
        kit = (ROOT / 'launcher/README_KIT.txt').read_text(encoding='utf-8')
        self.assertIn('ATA-CONTRACT-1.8.0', kit); self.assertIn('39 cases', kit)
        # Beta.2: the kit texts / names are those of adapter 0.9.0 (pinned in test_v090)

    def test_worker_copy_in_the_application(self):
        self.assertEqual((ROOT.parents[1] / 'src/statexplore/ata_pilot.py').read_bytes(), (ROOT / 'worker/pilot_worker.py').read_bytes())
        self.assertEqual((ROOT.parents[1] / 'src/statexplore/ata_gui.py').read_bytes(), (ROOT / 'worker/gui_worker.py').read_bytes())


class Runtime18(unittest.TestCase):
    """No R package changed for beta.1: the current rule is the alpha.7 rule, its inventory and pin unchanged."""
    def test_beta1_runtime_is_the_alpha7_inventory(self):
        self.assertEqual((runtime.CANDIDATE, runtime.RULE_CANDIDATE), ('1.4.0-alpha.7', 'CANDIDATE_INVENTORY_1.4.0-alpha.7'))
        self.assertEqual(runtime.INVENTORY_PIN, '622b2490f1cda22cce9602183562986c0405d0686ba298c1468ebe3fc5cf7720')
        self.assertEqual(runtime.sha_file(runtime.INVENTORY), runtime.INVENTORY_PIN)
        self.assertEqual(runtime.RULES[:3], (runtime.RULE_ACCEPTED, runtime.RULE_CANDIDATE, runtime.RULE_CANDIDATE_A6))   # 0.10.0 appends the 1.5.0 rule
        # the build source R lock r/packages.lock.json is byte-identical to v1.4.0-alpha.7's (no workstream changed it;
        # its bytes are those of the historical lock pinned since Alpha.2)
        lock = ROOT.parents[1] / 'r/packages.lock.json'
        if lock.is_file():
            self.assertEqual(hashlib.sha256(lock.read_bytes()).hexdigest(), runtime.BASELINE_LOCK_PIN)


class Scorers18(unittest.TestCase):
    """The controller's own independent recomputations on synthetic inputs (no application involved)."""
    def test_derive_b_is_exact(self):
        data = b'x1,x2,c,h,y\n0.1000,1.0000,0.0000,p,-0.0001\n0.2000,1.0000,0.0000,q,-100.5000\n1.0,2.0,3.0,r,12.3456\n'
        self.assertEqual(x18.derive_b(data), b'x1,x2,c,h,y\n0.1000,1.0000,0.0000,p,99.9999\n0.2000,1.0000,0.0000,q,-0.5000\n1.0,2.0,3.0,r,112.3456\n')

    def test_exact_ols(self):
        import numpy as np
        data = (ROOT / 'reference/x18/fixtures/x18_teach_a.csv').read_bytes()
        rows = [ln.split(',') for ln in data.decode().splitlines()[1:]]
        X = np.array([[1.0, float(r[0]), float(r[1]), float(r[0]) * float(r[1])] for r in rows]); y = np.array([float(r[4]) for r in rows])
        np.testing.assert_allclose([float(b) for b in x18.ols_inter(data)], np.linalg.lstsq(X, y, rcond=None)[0], rtol=1e-10)
        ba, bb = x18.ols_inter(data), x18.ols_inter(x18.derive_b(data))
        self.assertEqual(bb[0] - ba[0], 100); self.assertEqual(bb[1:], ba[1:])        # exactly, in rational arithmetic

    def test_clm_score_information_and_probabilities(self):
        rows = x18._clm_rows((ROOT / 'reference/x18/fixtures/x18_clm.csv').read_bytes())
        par = [-0.5, 1.0, 0.8, 0.1, 0.6]
        for _ in range(25):                                   # Newton on the controller's own score / information
            s = x18.clm_score(par, rows); V = x18.clm_vcov(par, rows)
            par = [p + sum(V[i][j] * s[j] for j in range(5)) for i, p in enumerate(par)]
        self.assertLess(max(abs(v) for v in x18.clm_score(par, rows)), 1e-9)
        bumped = list(par); bumped[2] += 0.01
        self.assertGreater(max(abs(v) for v in x18.clm_score(bumped, rows)), 1e-2)   # the MLE check discriminates
        for v in x18.CLM_GRID:
            self.assertAlmostEqual(math.fsum(x18.std_probs(par, rows, v)), 1.0, places=14)
            h = 1e-6                                          # analytic slope = numerical derivative of the averages
            num = [(a - b) / (2 * h) for a, b in zip(x18.std_probs(par, rows, v + h), x18.std_probs(par, rows, v - h))]
            for a, b in zip(x18.std_slopes(par, rows, v), num):
                self.assertAlmostEqual(a, b, places=7)
        se = x18._contrast_se(par, rows, x18.clm_vcov(par, rows), -1.0, 0.5)
        self.assertTrue(all(s > 0 for s in se))


# ---- evidence: run the two cases once under the candidate runtime, then tamper copies --------------------------------------
def _env():
    rl = Path(CAND_PORTABLE) / 'rlib'
    env = {k: v for k, v in os.environ.items() if k.upper() in A.ENV_KEEP}
    env.update(PYTHONPATH=str(CAND), PYTHONNOUSERSITE='1', STATEXPLORE_R_LIB=str(rl), R_LIBS=str(rl), R_LIBS_USER=str(rl), R_LIBS_SITE=str(rl))
    return env


def _run_cases(out, gui=False):
    rs = Path(CAND_PORTABLE) / 'R/bin/x64/Rscript.exe'; rl = Path(CAND_PORTABLE) / 'rlib'
    for case in x18.case_map():
        c = case['case_id']; d = out / 'cases' / c; d.mkdir(parents=True); proc = {}
        shutil.copy(x18.fixture_path(case['fixture']), d / 'input.csv')
        with (d / 'worker.log').open('wb') as log:
            rc = subprocess.call([sys.executable, str(ROOT / 'worker/pilot_worker.py'), '--case', c, '--dataset', str(d / 'input.csv'),
                                  '--out', str(d / 'raw'), '--rscript', str(rs), '--rlib', str(rl)], env=_env(), stdout=log, stderr=subprocess.STDOUT)
        A.record_process(d, proc, 'worker', rc, False)
        if gui and c in x18gui.IDS:
            with (d / 'gui.log').open('wb') as log:
                rc = subprocess.call([sys.executable, str(ROOT / 'worker/gui_worker.py'), '--case', c, '--dataset', str(d / 'input.csv'),
                                      '--out', str(d / 'gui'), '--rscript', str(rs), '--rlib', str(rl), '--offscreen'], env=_env(), stdout=log, stderr=subprocess.STDOUT)
            A.record_process(d, proc, 'gui', rc, False)
    (out / 'run_manifest.json').write_text(json.dumps({'adapter': A.ADAPTER_VERSION, 'mode': 'SOURCE_CANDIDATE_UNACCEPTED',
                                                       'runtime_rule': runtime.RULE_CANDIDATE, 'rscript_sha256': A.sha(rs)}), encoding='utf-8')


@unittest.skipUnless(CAND_PORTABLE, 'ATA_CANDIDATE_PORTABLE_DIR not set (needs the candidate R runtime)')
class Evidence18(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='ata_x18_')); cls.base = cls.tmp / 'base'
        _run_cases(cls.base, GUI)
        cls.refs = x15.load_references(); cls.cases = {c['case_id']: c for c in x18.case_map()}; cls.n = 0

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def copy(self, c):
        type(self).n += 1
        run = self.tmp / f't{self.n}'; d = run / 'cases' / c
        shutil.copytree(self.base / 'cases' / c, d)
        shutil.copy(self.base / 'run_manifest.json', run / 'run_manifest.json')
        for f in ('contract_checks.json', 'gui_checks.json'):
            (d / f).unlink(missing_ok=True)
        return d

    def score(self, c, mutate=None):
        d = self.copy(c)
        if mutate:
            mutate(d / 'raw')
        s, _ = x18.evaluate(c, d, self.cases[c], self.refs, None, str(CAND))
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
        for c in x18.IDS:
            s, v = self.score(c)
            self.assertEqual(s['status'], 'CONTRACT_PASS', (c, {k: x for k, x in v.items() if x != 'PASS'},
                                                            (self.base / 'cases' / c / 'worker.log').read_text(errors='replace')[-3000:]))

    def test_214_negative_controls(self):
        p = lambda fn: (lambda raw: self.jedit(raw / 'predictions.json', fn))   # noqa: E731
        # alpha.7: the standardized target / class contrast refused, no slopes on this route
        self.red('ATA-214', p(lambda r: r.__setitem__('average', {})), 'standardized', 'contrast', 'slopes')
        self.red('ATA-214', p(lambda r: r['average']['table'][0].__setitem__('estimate', r['average']['table'][0]['estimate'] + 1e-6)), 'standardized')
        self.red('ATA-214', p(lambda r: r['average']['contrast']['classes'].reverse()), 'contrast')
        self.red('ATA-214', p(lambda r: r['average']['contrast']['classes'][0].__setitem__('se', r['average']['contrast']['classes'][0]['se'] * 1.01)), 'contrast_se')
        self.red('ATA-214', p(lambda r: r['average']['marginal'].__setitem__('effect', [e * 1.001 for e in r['average']['marginal']['effect']])), 'slopes')
        self.red('ATA-214', p(lambda r: r.__setitem__('pi_refusal', None)), 'pi_refused')
        # a fit that is not the MLE of the input (one stored coefficient moved)
        self.red('ATA-214', lambda raw: self.jedit(raw / 'result.json', lambda r: r['values']['pred_basis']['coef'].__setitem__(2, r['values']['pred_basis']['coef'][2] + 0.01)),
                 'mle')

    def test_215_negative_controls(self):
        t = lambda fn: (lambda raw: self.jedit(raw / 'teaching.json', fn))   # noqa: E731
        # alpha.7 / the owner's finding: B's drawing computed on A's data
        self.red('ATA-215', t(lambda r: r.__setitem__('b', dict(r['a']))), 'predictions_b', 'shift', 'script_identity')
        self.red('ATA-215', t(lambda r: r['adverse'].__setitem__('held_c_nan', 'accepted')), 'input_refused')     # alpha.7 EXT-A7-01
        self.red('ATA-215', t(lambda r: r['classify'].__setitem__('No convergence problems', 'positive')), 'finder_classify')   # EXT-A7-02
        self.red('ATA-215', t(lambda r: r['valid'].__setitem__('conf_0.9', 'TeachingInputError')), 'input_valid')
        self.red('ATA-215', lambda raw: (raw / 'Synthetic_B.csv').write_bytes((raw / 'Synthetic_A.csv').read_bytes()), 'b_derived')

    @unittest.skipUnless(GUI, 'ATA_X18_GUI=1 not set (runs the A3 route offscreen)')
    def test_gui_215_passes_and_negative_controls(self):
        def g(mutate=None):
            d = self.copy('ATA-215')
            if mutate:
                self.jedit(d / 'gui/gui_2xx.json', mutate)
            out = x18gui.evaluate_gui('ATA-215', d, self.refs, None, str(CAND))
            return out, {r['check_id']: r['verdict'] for r in json.loads((d / 'gui_checks.json').read_text(encoding='utf-8'))}
        out, v = g()
        self.assertEqual(out['status'], 'GUI_PASS', ({k: x for k, x in v.items() if x != 'PASS'},
                                                     (self.base / 'cases/ATA-215/gui.log').read_text(errors='replace')[-3000:]))
        self.assertEqual(out['contract']['checks'], 9)
        allx = {k: True for k in x18gui.ALL}
        for mutate, check in (   # the alpha.7 behaviour (owner's GUI finding): A's output stays after the switch, ...
                (lambda r: r['switch'].__setitem__('shown', allx), 'switch_clears'),
                (lambda r: r['switch'].update(code_windows=1, stale_file=True), 'actions_guarded'),
                (lambda r: r['delayed'].update(shown=allx, b_results=[r['delayed']['late_result_id']]), 'delayed_dropped'),
                (lambda r: r['switch'].__setitem__('draws', 1), 'no_hidden_fit'),
                (lambda r: r['b']['code'].update(names_a=True, names_b=False), 'b_recorded'),
                (lambda r: [p.__setitem__('predicted', p['predicted'] - 100) for p in r['b']['predictions']], 'b_numbers'),
                (lambda r: r['b']['predictions'][0].__setitem__('predicted', r['b']['predictions'][0]['predicted'] + 1e-6), 'parity'),
                (lambda r: r['a'].__setitem__('draws', 0), 'same_project')):
            out, v = g(mutate)
            self.assertEqual((out['status'], v[f'ATA-215.gui.{check}']), ('FAIL', 'FAIL'), check)


@unittest.skipUnless(LEG70 and FIXT, 'ATA_LEGACY70_ZIPS / ATA_FIXTURES_ZIP not set')
class Legacy070(unittest.TestCase):
    def test_070_archives_replay_with_legacy(self):
        for z in LEG70:
            frozen = '37b6b86a' in Path(z).name
            ws = wt = None
            if frozen:
                m = json.loads(zipfile.ZipFile(z).read('run_manifest.json'))
                ws, wt = m['worker_sha256'], m['worker_tree_sha256']
            out = review.audit(Path(z), Path(FIXT), ws, wt, legacy=True)
            self.assertEqual((out['mode'], out['consistent_with_claimed_summary'], out['all_cases_pass']), ('LEGACY_STRICT_REPLAY', True, True), z)
            with self.assertRaisesRegex(ValueError, 'not ' + A.ADAPTER_VERSION.replace('.', r'\.')):
                review.audit(Path(z), Path(FIXT), ws, wt)                   # never current evidence
