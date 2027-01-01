"""Adapter 0.7.0 / ATA-CONTRACT-1.7.0 (Alpha.7 WS-K): ATA-210 ... ATA-213, the alpha.7 runtime rule, 0.6.0 as legacy.

Pure part (always): versions and the application-version table, contract / case-map reproducibility and inventory, the
inputs (the archived alpha.3 ATA-108 result is a byte copy of the accepted alpha.3 archive member), the worker / GUI
worker declarations, the A3 plan, the frozen-controller bundle, the legacy 0.6.0 declaration (archives, digest, manifest
fields), the alpha.7 runtime rule (inventory = the alpha.6 inventory except its candidate; the alpha.6 inventory and pin
unchanged), the independent partition-structure verifier and the exact HC3 arithmetic on synthetic inputs.
Evidence part (ATA_CANDIDATE_PORTABLE_DIR = an extracted candidate portable): the worker runs ATA-210 ... ATA-213 against
the candidate source (ATA_CANDIDATE_SRC, default this checkout's src/; its version must be the candidate's) under the
candidate runtime rule; every case CONTRACT_PASS and a negative control per check family. ATA_X17_GUI=1 also runs the A3
route of ATA-210 offscreen (GUI_PASS + negative controls). ATA_LEGACY60_ZIPS: the alpha.6 0.6.0 archives replay with
--legacy (LEGACY_STRICT_REPLAY CONSISTENT).
"""
import copy, hashlib, json, os, shutil, subprocess, sys, tempfile, unittest, zipfile
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'reference/contracts'))
from controller import adapter as A, review, runtime, x14, x15, x16, x16gui, x17, x17gui  # noqa: E402

CAND_PORTABLE = os.environ.get('ATA_CANDIDATE_PORTABLE_DIR')
GUI = os.environ.get('ATA_X17_GUI') == '1'
FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG60 = [p for p in os.environ.get('ATA_LEGACY60_ZIPS', '').split(os.pathsep) if p]
CAND = Path(os.environ.get('ATA_CANDIDATE_SRC') or ROOT.parents[1] / 'src')
A3_ARCHIVE = ROOT.parents[1] / 'docs/v1.4.0-alpha.3/evidence/ata/ATA_Pilot_20261202_191209_bdf75a9c.zip'


def setUpModule():
    global WORKER, GWORKER
    import importlib.util
    spec = importlib.util.spec_from_file_location('pilot_worker_x17', ROOT / 'worker/pilot_worker.py')
    WORKER = importlib.util.module_from_spec(spec); spec.loader.exec_module(WORKER)
    sys.path.insert(0, str(ROOT / 'worker'))
    try:
        spec = importlib.util.spec_from_file_location('gui_worker_x17', ROOT / 'worker/gui_worker.py')
        GWORKER = importlib.util.module_from_spec(spec); spec.loader.exec_module(GWORKER)
    finally:
        sys.path.remove(str(ROOT / 'worker'))


class Pure17(unittest.TestCase):
    def test_versions(self):
        # pre-beta (WS-KIT, intended): adapter 0.8.0 / ATA-CONTRACT-1.8.0 = 1.7.0 unchanged + ATA-214, ATA-215 (test_x18);
        # 0.7.0 archives keep their own candidate version (1.4.0-alpha.7) and replay with --legacy
        self.assertEqual((x17.VERSION, x16.VERSION, x15.VERSION, x14.VERSION),
                         ('ATA-CONTRACT-1.7.0', 'ATA-CONTRACT-1.6.0', 'ATA-CONTRACT-1.5.0', 'ATA-CONTRACT-1.4.3'))
        self.assertEqual({k: v for k, v in A.CANDIDATE_RULE.items() if k not in (A.ADAPTER_VERSION, '0.8.0', '0.9.0', '0.10.0', '0.10.1', '0.11.0', '0.11.1', '0.11.2', '0.11.3', '0.12.0', '0.12.1', '0.13.0', '0.13.1')},   # 0.8.0 / 0.9.0 / 0.10.0 / 0.10.1 / 0.11.0 / 0.11.1 / 0.11.2: test_x18 / test_v090 / test_v0100 / test_v0101 / test_v0110 / test_v0111 / test_v0112
                         {'0.4.4': '1.4.0-alpha.3', '0.4.5': '1.4.0-alpha.3', '0.5.0': '1.4.0-alpha.5',
                          '0.6.0': '1.4.0-alpha.6', '0.7.0': '1.4.0-alpha.7'})
        self.assertEqual(A.IDS_17, A.IDS_16 + x17.IDS)
        self.assertEqual(len(A.IDS_17), 37)
        self.assertEqual(runtime.CANDIDATE, '1.4.0-alpha.7')
        self.assertEqual(runtime.RULE_CANDIDATE, 'CANDIDATE_INVENTORY_1.4.0-alpha.7')

    def test_expected_version_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ver, mode, want in (('0.7.0', 'SOURCE_CANDIDATE_UNACCEPTED', '1.4.0-alpha.7'), ('0.7.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.4.0-alpha.7'),   # legacy since 0.8.0
                                    ('0.7.0', 'SOURCE_REAL_R_PILOT_NOT_PORTABLE', '1.4.0-alpha.2'), ('0.6.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.4.0-alpha.6')):
                run = Path(tmp) / ver / mode; d = run / 'cases' / 'ATA-210'; d.mkdir(parents=True)
                (run / 'run_manifest.json').write_text(json.dumps({'adapter': ver, 'mode': mode}), encoding='utf-8')
                self.assertEqual(A.expected_app_version(d), want, (ver, mode))
                for wrong in {'1.4.0-alpha.2', '1.4.0-alpha.6', '1.4.0-alpha.7', '1.4.0-beta.1'} - {want}:
                    with self.assertRaisesRegex(ValueError, 'application version mismatch'):
                        x14._env_checks(A, d, {'app_version': wrong, 'frozen': False}, None, None)

    def test_contract_and_case_map_are_reproduced(self):
        import build_contract_x17 as b
        with tempfile.TemporaryDirectory() as tmp:
            n = b.build(Path(tmp) / 'c.csv', Path(tmp) / 'g.csv', Path(tmp) / 'm.csv')
            self.assertEqual((Path(tmp) / 'c.csv').read_bytes(), x17.CONTRACT.read_bytes())
            self.assertEqual((Path(tmp) / 'g.csv').read_bytes(), x17.CONTRACT_GUI.read_bytes())
            self.assertEqual((Path(tmp) / 'm.csv').read_bytes(), x17.CASE_MAP.read_bytes())
        self.assertEqual(n, (41, 19))
        # pinned bytes of the 1.7.0 files (a change needs a NEW contract identity)
        self.assertEqual({k: A.sha(f) for k, f in x17.FILES.items()},
                         {'contract_x17_sha256': '537d34f0851e55724a9a5ca8c29a96fd94ec92890eecd5d75eeebb7bb570b6d3',
                          'contract_x17_gui_sha256': '5c90071923e5e40380700c7cd32f6cca30559727aeba4837700d5c9677d45f84',
                          'x17_case_map_sha256': 'af2f60652fd6fcbb723747a30659e4ee9453ec755729a82c957cf14d5e0350e6'})

    def test_inventory(self):
        rows = x17.load_contract()
        self.assertEqual({c: sum(r['case_id'] == c for r in rows) for c in x17.IDS}, {'ATA-210': 8, 'ATA-211': 12, 'ATA-212': 14, 'ATA-213': 7})
        g = x17gui.load_contract()
        self.assertEqual(len(g), 19); self.assertTrue(all(r['check_id'].startswith('ATA-210.gui.') for r in g))
        self.assertTrue(all(r['check_id'].startswith(r['case_id'] + '.') and '.gui.' not in r['check_id'] for r in rows))
        # the 8 adverse controls of the directive (the empty-partition control has a training and a test variant)
        self.assertEqual(sorted(k for k in (r['check_id'] for r in rows) if '.adverse.' in k),
                         sorted(f'ATA-212.adverse.{k}' for k in x17.ADVERSE))
        self.assertEqual(len(x17.ADVERSE), 9)
        # 1.6.0 is unchanged: its contracts still bind (41 A1, 69 A3 checks), the 1.5.0 references too
        self.assertEqual((len(x16.load_contract()), len(x16gui.load_contract())), (41, 69))
        self.assertEqual(len(x15.load_contract()), 95); self.assertEqual(len(x15.load_references()), 66)

    def test_inputs(self):
        cm = {r['case_id']: r for r in x17.case_map()}
        self.assertEqual({c: r['dataset_sha256'] for c, r in cm.items()}, {c: WORKER.DATASET_HASHES[c] for c in x17.IDS})
        self.assertEqual(cm['ATA-210']['dataset_sha256'], A.sha(x15.FIXTURES / 'x15_lm.csv'))
        hist = x17.fixture_path(cm['ATA-211']['fixture'])
        self.assertEqual(A.sha(hist), 'fbe1aeca4294e154333770fed30e6678fadf82e0a061f31f9b0a3e421aa4f957')
        if A3_ARCHIVE.is_file():   # byte copy of the accepted alpha.3 archive member
            self.assertEqual(zipfile.ZipFile(A3_ARCHIVE).read('cases/ATA-108/raw/result.json'), hist.read_bytes())
        with self.assertRaises(Exception):
            x17.fixture_path('../../worker/pilot_worker.py')

    def test_worker_declares_what_the_case_map_declares(self):
        conf = {r['case_id']: r['configuration'] for r in x17.case_map()}
        for c in x17.IDS:
            self.assertEqual(conf[c]['measures'], WORKER.X15_MEASURES.get(c, {}), c)
        self.assertEqual(conf['ATA-210']['fields']['raw'], WORKER.X17_RAW); self.assertEqual(x17.RAW, WORKER.X17_RAW)
        self.assertEqual([tuple(t) for t in conf['ATA-210']['fields']['saved']], WORKER.X17_SAVED)
        self.assertEqual(conf['ATA-211']['fields']['edits'], list(WORKER.X17_BAND_EDITS)); self.assertEqual(x17.BAND_EDITS, WORKER.X17_BAND_EDITS)
        self.assertEqual(conf['ATA-212']['fields']['split'], WORKER.X17_SPLIT); self.assertEqual(x17.SPLIT, WORKER.X17_SPLIT)
        self.assertEqual(WORKER.X17, tuple(x17.IDS))
        self.assertTrue(set(x17.IDS) <= set(WORKER.CASES))
        # the GUI seam: the 1.6.0 routes unchanged, ATA-210 added; its answers name the plots the scorer expects
        self.assertEqual(GWORKER.GUI_2XX, x16gui.IDS); self.assertEqual(GWORKER.GUI_X17, x17gui.IDS)
        self.assertEqual([n for n, ok in GWORKER.X17_NAMES if ok and n.strip()], x17gui.NAMES)

    def test_legacy_060_is_declared(self):
        L = review.LEGACY['0.6.0']
        self.assertEqual((L['contract'], L['controller_digest']), (x16.VERSION, '875d93c6f051865aa7cea913f00bdaf12ac3f27c593e20dbdff6219879a70579'))
        self.assertEqual(L['manifest_keys'], review._M060)
        self.assertEqual(set(review._M070) - set(review._M060), set(x17.FILES))
        self.assertEqual(sorted(v for v in review.LEGACY_ARCHIVES.values() if v.endswith('(0.6.0)')),
                         ['Alpha.6 a6/ata db03617 candidate-source pilot ATA_Pilot_20261207_071816_64c6782c (0.6.0)',
                          'Alpha.6 release 80ff1bf frozen pilot, real display ATA_Pilot_20261207_100405_aab0aa7b (0.6.0)',
                          # Beta.2: the genuine 0.6.0 interruption archive (ATA_KILLED_SOURCE_ZIP, test_x16.InterruptedRun16)
                          'Beta.2 b2/ata interruption run of the 0.6.0 controller at db03617, candidate-source pilot, workers killed at --timeout 4 ATA_Pilot_20261209_021920_c7d24f2a (0.6.0)'])
        self.assertNotEqual(A.controller_digest(), L['controller_digest'])   # 0.7.0 / 0.8.0 are other scoring code

    def test_gui_plan(self):
        for c in x15.IDS + x16.IDS + x17.IDS:
            self.assertFalse(A.gui_planned(c, '0.5.0'), c)
            self.assertEqual(A.gui_planned(c), c in A.GUI_2XX, c)
            self.assertEqual(A.gui_planned(c, '0.6.0'), c in A.GUI_2XX_16, c)
            self.assertEqual(A.gui_planned(c, '0.7.0'), c in A.GUI_2XX_17, c)
        self.assertEqual(A.GUI_2XX_17, A.GUI_2XX_16 + ('ATA-210',))   # ATA-206, ATA-211..213: A1 only (pre-beta: GUI_2XX_17)

    def test_frozen_controller_bundles_the_17_files(self):
        spec = (ROOT / 'launcher/ata_controller.spec').read_text(encoding='utf-8')
        for f in (x17.CONTRACT, x17.CONTRACT_GUI, x17.CASE_MAP, runtime.INVENTORY, runtime.INVENTORY_A6, runtime.ADDITIONS,
                  x17.REF / 'x17/fixtures/ATA-108_alpha3_result.json'):
            self.assertIn('"%s"' % f.name, spec, f.name)
        self.assertIn('"controller.x17"', spec); self.assertIn('"controller.x17gui"', spec)
        ps1 = (ROOT / 'launcher/Run_ATA_Pilot.ps1').read_text(encoding='utf-8')
        self.assertIn("'--candidate-runtime'", ps1)
        # pre-beta (WS-KIT, intended): the kit texts / names are those of adapter 0.8.0 (pinned in test_x18)

    def test_worker_copy_in_the_application(self):
        self.assertEqual((ROOT.parents[1] / 'src/statexplore/ata_pilot.py').read_bytes(), (ROOT / 'worker/pilot_worker.py').read_bytes())
        self.assertEqual((ROOT.parents[1] / 'src/statexplore/ata_gui.py').read_bytes(), (ROOT / 'worker/gui_worker.py').read_bytes())


class Runtime17(unittest.TestCase):
    """The alpha.7 rule: no R package added; the alpha.6 rule unchanged (legacy replay)."""
    def test_alpha7_inventory_is_the_alpha6_runtime(self):
        a7, a6 = runtime.inventory(runtime.RULE_CANDIDATE), runtime.inventory(runtime.RULE_CANDIDATE_A6)
        self.assertEqual((a7['candidate'], a6['candidate']), ('1.4.0-alpha.7', '1.4.0-alpha.6'))
        self.assertEqual({k: v for k, v in a7.items() if k != 'candidate'}, {k: v for k, v in a6.items() if k != 'candidate'})
        self.assertEqual(runtime.sha_file(runtime.INVENTORY), runtime.INVENTORY_PIN)
        self.assertEqual(runtime.sha_file(runtime.INVENTORY_A6), runtime.INVENTORY_PIN_A6)
        self.assertEqual(runtime.INVENTORY_PIN_A6, '778cc861ad537edbff57e1b945c32725fb5045a0ad2fb9bfaa71cde2810fbadc')
        self.assertEqual(runtime.pins_for(runtime.RULE_CANDIDATE), runtime.pins_for(runtime.RULE_CANDIDATE_A6))
        self.assertEqual(len(runtime.expected_packages()['packages']), 157)

    def test_rules_are_distinct_and_fail_closed(self):
        self.assertEqual(runtime.RULES[:3], (runtime.RULE_ACCEPTED, runtime.RULE_CANDIDATE, runtime.RULE_CANDIDATE_A6))   # 0.10.0 appends the 1.5.0 rule
        with self.assertRaises(ValueError):
            runtime.inventory('CANDIDATE_INVENTORY_1.4.0-alpha.8')
        saved = runtime.INVENTORY_PIN
        try:
            runtime.INVENTORY_PIN = '0' * 64                        # an altered alpha.7 inventory is refused ...
            with self.assertRaisesRegex(ValueError, 'differs from its pin'):
                runtime.inventory()
            self.assertEqual(runtime.inventory(runtime.RULE_CANDIDATE_A6)['candidate'], '1.4.0-alpha.6')   # ... the alpha.6 one is not
        finally:
            runtime.INVENTORY_PIN = saved

    def test_reviewer_accepts_only_the_current_rules_for_current_archives(self):
        # adapter 0.10.0: the current rule is runtime.RULE_CURRENT (1.5.0); the alpha.7 rule is legacy only, like alpha.6
        inv = runtime.inventory(runtime.RULE_CURRENT)
        _c, _i, inv_pin, _a, add_pin = runtime.rule_files(runtime.RULE_CURRENT)
        ok = {'runtime_rule': runtime.RULE_CURRENT, 'runtime_files_verified': len(inv['files']), 'runtime_inventory_sha256': inv_pin,
              'approved_additions_sha256': add_pin, 'rscript_sha256': inv['rscript_sha256']}
        review._check_runtime_fields(ok)
        for bad in ({'runtime_rule': runtime.RULE_CANDIDATE_A6, 'runtime_inventory_sha256': runtime.INVENTORY_PIN_A6},   # the alpha.6 rule: legacy only
                    {'runtime_rule': runtime.RULE_CANDIDATE, 'runtime_inventory_sha256': runtime.INVENTORY_PIN, 'approved_additions_sha256': runtime.ADDITIONS_PIN},
                    {'runtime_inventory_sha256': runtime.INVENTORY_PIN_A6}, {'runtime_files_verified': 0}):
            with self.assertRaises(ValueError, msg=bad):
                review._check_runtime_fields({**ok, **bad})

    def test_builder_writes_the_alpha7_candidate(self):
        src = (ROOT / 'reference/runtime/build_inventory.py').read_text(encoding='utf-8')
        # adapter 0.10.0: --out defaults to the inventory file of the chosen rule (default the current 1.5.0 rule), so an
        # older pinned file is only rewritten when its rule is named explicitly
        self.assertIn('a.out = a.out or runtime.rule_files(a.rule)[1]', src)
        self.assertEqual(runtime.INVENTORY.name, 'Candidate_Runtime_Inventory_1.4.0-alpha.7.json')


class Scorers17(unittest.TestCase):
    """The controller's own independent recomputations on synthetic inputs (no application involved)."""
    def test_manifest_structure_verifier(self):
        man = [{'split': s, 'mode': m, 'repeat': 1, 'row_id': i, 'participant': str(i), 'cluster': '', 'fold': f(i)}
               for s, m, f in (('holdout', 'holdout', lambda i: int(i % 5 == 0)), ('cv1', 'cv', lambda i: 1 + i % 4)) for i in range(1, 41)]
        self.assertEqual(x17._manifest_problems(man, 40, 4), [])
        for edit in (lambda m: m[0].__setitem__('fold', 0.9), lambda m: m[0].__setitem__('fold', False), lambda m: m[0].__setitem__('row_id', 1.9),
                     lambda m: m[0].pop('row_id'), lambda m: m.pop(3), lambda m: m.append(dict(m[0])), lambda m: m[45].__setitem__('fold', 9),
                     lambda m: [r.__setitem__('fold', 1) for r in m if r['split'] == 'holdout'], lambda m: m[0].__setitem__('extra', 1)):
            m = copy.deepcopy(man); edit(m)
            self.assertTrue(x17._manifest_problems(m, 40, 4))

    def test_hc3_arithmetic(self):
        import math
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp); (d / 'input.csv').write_bytes((x15.FIXTURES / 'x15_lm.csv').read_bytes())
            b0, b1, V = x17._hc3(d)
            o = x15._ols(d)
            self.assertEqual((b0, b1), (o['b0'], o['b1']))                           # the same exact OLS
            # HC3 >= HC0 elementwise on the diagonal, symmetric; numerically equal to a float sandwich
            rows = x15._fixture_rows(d); xs = [float(r['x']) for r in rows]; ys = [float(r['y']) for r in rows]; n = len(xs)
            sx, sxx = sum(xs), sum(x * x for x in xs); det = n * sxx - sx * sx
            B = [[sxx / det, -sx / det], [-sx / det, n / det]]
            M = [[0.0, 0.0], [0.0, 0.0]]
            for x, y in zip(xs, ys):
                e = y - float(b0) - float(b1) * x; h = B[0][0] + 2 * B[0][1] * x + B[1][1] * x * x; w = e * e / (1 - h) ** 2
                for i, a in enumerate((1.0, x)):
                    for j, c in enumerate((1.0, x)):
                        M[i][j] += w * a * c
            Vf = [[sum(B[i][k] * M[k][l] * B[l][j] for k in range(2) for l in range(2)) for j in range(2)] for i in range(2)]
            for i in range(2):
                for j in range(2):
                    self.assertTrue(math.isclose(float(V[i][j]), Vf[i][j], rel_tol=1e-10))
            self.assertEqual(V[0][1], V[1][0])

    def test_adverse_policy(self):
        pol, need, allowed = x17.ADVERSE['helper.illegal_fold']
        self.assertEqual((pol, need, allowed), ('includes', ['fold.illegal'], ['fold.illegal', 'fold.empty_test']))
        self.assertEqual(x17.ADVERSE['helper.extra_rows'], ('exact', ['id.unexpected'], None))
        self.assertTrue(x17._same([1.0, {'exceptional_number': 'nan'}], [1.0, float('nan')]))
        self.assertFalse(x17._same([1.0, 2], [1.0, 2.0]))   # types matter (an integer identity is not a float)


# ---- evidence: run the four cases once under the candidate runtime, then tamper copies --------------------------------------
def _env():
    rl = Path(CAND_PORTABLE) / 'rlib'
    env = {k: v for k, v in os.environ.items() if k.upper() in A.ENV_KEEP}
    env.update(PYTHONPATH=str(CAND), PYTHONNOUSERSITE='1', STATEXPLORE_R_LIB=str(rl), R_LIBS=str(rl), R_LIBS_USER=str(rl), R_LIBS_SITE=str(rl))
    return env


def _run_cases(out, gui=False):
    rs = Path(CAND_PORTABLE) / 'R/bin/x64/Rscript.exe'; rl = Path(CAND_PORTABLE) / 'rlib'
    for case in x17.case_map():
        c = case['case_id']; d = out / 'cases' / c; d.mkdir(parents=True); proc = {}
        shutil.copy(x17.fixture_path(case['fixture']), d / 'input.csv')
        with (d / 'worker.log').open('wb') as log:
            rc = subprocess.call([sys.executable, str(ROOT / 'worker/pilot_worker.py'), '--case', c, '--dataset', str(d / 'input.csv'),
                                  '--out', str(d / 'raw'), '--rscript', str(rs), '--rlib', str(rl)], env=_env(), stdout=log, stderr=subprocess.STDOUT)
        A.record_process(d, proc, 'worker', rc, False)
        if gui and c in x17gui.IDS:
            with (d / 'gui.log').open('wb') as log:
                rc = subprocess.call([sys.executable, str(ROOT / 'worker/gui_worker.py'), '--case', c, '--dataset', str(d / 'input.csv'),
                                      '--out', str(d / 'gui'), '--rscript', str(rs), '--rlib', str(rl), '--offscreen'], env=_env(), stdout=log, stderr=subprocess.STDOUT)
            A.record_process(d, proc, 'gui', rc, False)
    (out / 'run_manifest.json').write_text(json.dumps({'adapter': A.ADAPTER_VERSION, 'mode': 'SOURCE_CANDIDATE_UNACCEPTED',
                                                       'runtime_rule': runtime.RULE_CANDIDATE, 'rscript_sha256': A.sha(rs)}), encoding='utf-8')


@unittest.skipUnless(CAND_PORTABLE, 'ATA_CANDIDATE_PORTABLE_DIR not set (needs the candidate R runtime)')
class Evidence17(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='ata_x17_')); cls.base = cls.tmp / 'base'
        _run_cases(cls.base, GUI)
        cls.refs = x15.load_references(); cls.cases = {c['case_id']: c for c in x17.case_map()}; cls.n = 0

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
        s, _ = x17.evaluate(c, d, self.cases[c], self.refs, None, str(CAND))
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
        for c, n in (('ATA-210', 8), ('ATA-211', 12), ('ATA-212', 14), ('ATA-213', 7)):
            s, v = self.score(c)
            self.assertEqual(s['status'], 'CONTRACT_PASS', (c, {k: x for k, x in v.items() if x != 'PASS'}))
            self.assertEqual(s['contract']['checks'], n)

    def test_210_negative_controls(self):
        f = lambda fn: (lambda raw: self.jedit(raw / 'studio_saved.json', fn))   # noqa: E731
        self.red('ATA-210', f(lambda s: s.__setitem__('fits', 2)), 'fits')                                     # a refit
        self.red('ATA-210', f(lambda s: s.__setitem__('raw_rebuilt', '0' * 64)), 'raw_rebuilt')
        self.red('ATA-210', f(lambda s: s['fitted_reopened'].reverse() if len(s['fitted_reopened']) > 1 else s['fitted_reopened'].clear()), 'fitted_rebuilt')
        self.red('ATA-210', f(lambda s: s['saved_reopened'][1].__setitem__('favourite', True)), 'saved_roundtrip')
        self.red('ATA-210', f(lambda s: s.__setitem__('d8_flags', [[False, False], [True, False], [True, False], [False, False]])), 'd8_flags')
        self.red('ATA-210', f(lambda s: s.__setitem__('d8_prompt', 'Save the current project first?')), 'd8_prompt')
        self.red('ATA-210', f(lambda s: s.__setitem__('result_equal', False)), 'result_reopened')

    def test_211_negative_controls(self):
        f = lambda fn: (lambda raw: self.jedit(raw / 'band.json', fn))   # noqa: E731
        # the alpha.6 behaviour: the reviewer's 1048 bound passed verification and was drawn
        self.red('ATA-211', f(lambda b: b['edits'].__setitem__('reviewer_lo_1048', {'problems': [], 'checked': [], 'band_withheld': '',
                                                                                     'line_band': [{'layers': ['band', 'fit']}]})), 'edited.reviewer_lo_1048')
        # the alpha.6 behaviour: the historical band drawn unverified
        self.red('ATA-211', f(lambda b: b['genuine']['line_band'][0].__setitem__('layers', ['band', 'fit'])), 'line_only')
        self.red('ATA-211', f(lambda b: b['genuine'].__setitem__('band_withheld', '')), 'withheld')
        self.red('ATA-211', f(lambda b: b['genuine'].__setitem__('problems', ['x'])), 'readable')
        self.red('ATA-211', f(lambda b: b['inputs']['nan_bound'].__setitem__('hi', b['inputs']['widened_band']['hi'])), 'edited_inputs')
        self.red('ATA-211', f(lambda b: b['forged']['line_band'][0].__setitem__('layers', ['band', 'fit'])), 'forged_not_drawn')
        # an input that is not the genuine record
        def other_input(raw):
            p = raw.parent / 'input.csv'; d = json.loads(p.read_bytes()); d['values']['plot_data']['vcov'] = [[1, 0], [0, 1]]
            p.write_text(json.dumps(d), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'fixture identity'):
            self.score('ATA-211', other_input)

    def test_212_negative_controls(self):
        f = lambda fn: (lambda raw: self.jedit(raw / 'partition.json', fn))   # noqa: E731
        # the alpha.6 behaviour of the inherited helper and the verifier: the adverse inputs were accepted
        for name in x17.ADVERSE:
            self.red('ATA-212', f(lambda p, name=name: p['adverse'].__setitem__(name, [])), f'adverse.{name}')
        self.red('ATA-212', f(lambda p: p['adverse'].__setitem__('helper.illegal_fold', ['fold.illegal', 'id.missing'])), 'adverse.helper.illegal_fold')
        self.red('ATA-212', f(lambda p: p['manifest'][0].__setitem__('fold', 0.9)), 'manifest_structure')
        self.red('ATA-212', f(lambda p: p['manifest'].pop()), 'manifest_structure')
        self.red('ATA-212', f(lambda p: p['inputs']['verifier.fold_0.9']['record'].__setitem__('fold', 0)), 'adverse_inputs')   # not the declared edit
        self.red('ATA-212', f(lambda p: p['inputs']['verifier.fold_False']['record'].__setitem__('fold', 0)), 'adverse_inputs')
        self.red('ATA-212', f(lambda p: p['valid']['helper'].__setitem__('holdout', ['[id.missing] holdout: x'])), 'valid.helper')
        self.red('ATA-212', f(lambda p: p['valid'].__setitem__('draws', ['draw.multiplicity'])), 'valid.draws')

    def test_213_negative_controls(self):
        f = lambda fn: (lambda raw: self.jedit(raw / 'band.json', fn))   # noqa: E731

        def widen(b):
            rows = b['fresh']['line_band'][0]['rows']['band']; rows['hi'][3] = rows['hi'][3] * (1 + 1e-6)
        self.red('ATA-213', f(widen), 'band_hc3')
        self.red('ATA-213', f(lambda b: b['fresh'].__setitem__('band_withheld', 'BAND-UNVERIFIED-NO-COVARIANCE')), 'verified')
        self.red('ATA-213', f(lambda b: b['fresh']['line_band'][0].__setitem__('layers', ['fit'])), 'band_drawn')
        self.red('ATA-213', f(lambda b: b.__setitem__('edited', {'problems': [], 'line_band': [{'layers': ['band', 'fit']}]})), 'edited_refused')
        self.red('ATA-213', lambda raw: self.jedit(raw / 'result.json', lambda r: r['values']['plot_data']['vcov'][0].__setitem__(0, r['values']['plot_data']['vcov'][0][0] * 1.001)), 'vcov')

    @unittest.skipUnless(GUI, 'ATA_X17_GUI=1 not set (runs the A3 route offscreen)')
    def test_gui_210_passes_and_negative_controls(self):
        def g(mutate=None):
            d = self.copy('ATA-210')
            if mutate:
                self.jedit(d / 'gui/gui_2xx.json', mutate)
            out = x17gui.evaluate_gui('ATA-210', d, self.refs, None, str(CAND))
            return out, {r['check_id']: r['verdict'] for r in json.loads((d / 'gui_checks.json').read_text(encoding='utf-8'))}
        out, v = g()
        self.assertEqual(out['status'], 'GUI_PASS', {k: x for k, x in v.items() if x != 'PASS'})
        self.assertEqual(out['contract']['checks'], 19)
        for mutate, check in (
                (lambda r: r['steps']['click'].update(asked=[], saved=[]), 'click'),               # alpha.6: the click did nothing
                (lambda r: r['steps']['shortcut'].update(asked=[], saved=['ata raw']), 'shortcut'),  # an ambiguous Ctrl+Shift+S
                (lambda r: r['steps']['cancel'].update(saved=['ata raw', 'ata second', 'ignored']), 'cancel'),
                (lambda r: r['steps']['blank'].update(boxes=[]), 'blank'),
                (lambda r: r['reopen']['calls_after'].update(fit=2), 'no_refit'),
                (lambda r: r['reopen']['saved'][2].__setitem__(1, False), 'reopen_saved'),
                (lambda r: r['reopen']['plots']['ata fit'].__setitem__('payload_id', '0' * 64), 'reopen_plots'),
                (lambda r: r['saved_records'][0].__setitem__('path', 'C:\\\\Users\\\\x\\\\a.sxp'), 'privacy'),
                (lambda r: r.__setitem__('prompt', [{'kind': 'question', 'text': 'Save the current project first?'}]), 'd8_prompt'),
                (lambda r: r['steps'].__setitem__('ctrl_d_twice', {'ata raw': True, 'ata second': True, 'ata fit': True}), 'ctrl_d')):
            out, v = g(mutate)
            self.assertEqual((out['status'], v[f'ATA-210.gui.{check}']), ('FAIL', 'FAIL'), check)


@unittest.skipUnless(LEG60 and FIXT, 'ATA_LEGACY60_ZIPS / ATA_FIXTURES_ZIP not set')
class Legacy060(unittest.TestCase):
    def test_060_archives_replay_with_legacy(self):
        for z in LEG60:
            frozen = 'aab0aa7b' in Path(z).name
            ws = wt = None
            if frozen:
                m = json.loads(zipfile.ZipFile(z).read('run_manifest.json'))
                ws, wt = m['worker_sha256'], m['worker_tree_sha256']
            out = review.audit(Path(z), Path(FIXT), ws, wt, legacy=True)
            self.assertEqual((out['mode'], out['consistent_with_claimed_summary'], out['all_cases_pass']), ('LEGACY_STRICT_REPLAY', True, True), z)
            with self.assertRaisesRegex(ValueError, 'not ' + A.ADAPTER_VERSION.replace('.', r'\.')):
                review.audit(Path(z), Path(FIXT), ws, wt)                   # never current evidence
