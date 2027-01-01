"""Adapter 0.9.0 (Beta.2, directive 45C.2 section 5): ATA-CONTRACT-1.8.0 unchanged; BETA1-ATA-01 (the ATA-214 contrast-SE
quadratic form follows ATA-ARITH-1); candidate-source / frozen QA runs expect the Beta.2 candidate, which reports 1.4.0;
adapter 0.8.0 (Beta.1) archives replay with --legacy under their historical rule (1.4.0-beta.1).

Pure part (always): versions and the application-version table, contract files unchanged, the 0.8.0 legacy declaration,
the A3 plan, kit texts, the unchanged runtime rule, and ATA-ARITH-1 in the controller: every built-in sum() is a reviewed
integer count or exact rational sum, the contrast SE is an explicit left-to-right summation (bitwise = CPython 3.11
sum()), identical under every interpreter in ATA_XVER_PYTHONS (spawned), and within 1e-14 of the exact rational
quadratic form (the contract tolerance is rel 2e-3).
Evidence part (ATA_LEGACY80_ZIPS = the two pinned Beta.1 archives, ATA_FIXTURES_ZIP): LEGACY_STRICT_REPLAY CONSISTENT
all-pass under every interpreter (the 0.8.0 reviewer was INCONSISTENT on 3.13); never current evidence; the strict
comparison detects a one-ulp change of the claimed SE and of the reviewer's summation (the BETA1-ATA-01 symptom);
a mutated application SE fails its own check; identity and manifest controls.
"""
import ast, hashlib, json, math, os, re, shutil, subprocess, sys, tempfile, unittest, zipfile
from fractions import Fraction
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller import adapter as A, review, runtime, x14, x15, x16, x17, x18, x18gui, x19, x20, x21, pf034c  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG80 = [p for p in os.environ.get('ATA_LEGACY80_ZIPS', '').split(os.pathsep) if p]
PYTHONS = [p for p in os.environ.get('ATA_XVER_PYTHONS', '').split(os.pathsep) if p] or [sys.executable]
DIGEST_080 = '15df60b225e971cace0395783a2dd4132ecf6b839a7617d7a8d92b3d731e4825'
ARCHIVES_080 = {'af64af2613d05912b32b39267776ca2fd9c5ce11943c0ff20d673461341db74c': 'ATA_Pilot_20261208_174415_62e3453d.zip',
                '733162f58fd0d11085a97b488537bd30a8d81d6cca3a4dacfb324cad1d14613a': 'ATA_Pilot_20261208_181545_f7421e21.zip'}


class Pure090(unittest.TestCase):
    def test_versions(self):
        # adapter 0.10.0 (v1.5.0, test_v0100) moved 0.9.0 to --legacy: its candidate rule (1.4.0), contract (1.8.0) and its 39
        # cases are kept; the current versions are pinned in test_v0100
        self.assertEqual(x18.VERSION, 'ATA-CONTRACT-1.8.0'); self.assertEqual(review.LEGACY['0.9.0']['contract'], x18.VERSION)
        self.assertEqual({k: v for k, v in A.CANDIDATE_RULE.items() if k not in (A.ADAPTER_VERSION, '0.10.0', '0.10.1', '0.11.0', '0.11.1', '0.11.2', '0.11.3', '0.12.0', '0.12.1', '0.13.0', '0.13.1')},   # 0.10.0 / 0.10.1 / 0.11.0 / 0.11.1 / 0.11.2: test_v0100 / test_v0101 / test_v0110 / test_v0111 / test_v0112
                         {'0.4.4': '1.4.0-alpha.3', '0.4.5': '1.4.0-alpha.3', '0.5.0': '1.4.0-alpha.5',
                          '0.6.0': '1.4.0-alpha.6', '0.7.0': '1.4.0-alpha.7', '0.8.0': '1.4.0-beta.1', '0.9.0': '1.4.0'})
        self.assertEqual(A.IDS, A.IDS_18); self.assertEqual(len(A.IDS), 39)              # the 39 contract / refusal cases preserved
        self.assertEqual(sum(c in A.REFUSAL or c in x14.REFUSAL for c in A.IDS), 2)
        self.assertEqual(review._M090, review._M080)                                      # same run-manifest fields

    def test_contract_files_unchanged(self):
        # 0.9.0 changes no contract file: the 1.8.0 / 1.7.0 pins of test_x18 and the 1.3 contract / SUP-1 of the W0 adapter
        self.assertEqual({k: A.sha(f) for k, f in x18.FILES.items()},
                         {'contract_x18_sha256': '185d59a370ffe6a10276ca58f75a80ab55fe98f8472f2c392efc9ad8aeddbeac',
                          'contract_x18_gui_sha256': 'd5857c0a65810e6a4bf3170b17b46b5c6f404d1900bfda514e88583bb3d28c4c',
                          'x18_case_map_sha256': 'b7af63e4698fa44025c4dfe1546dbaec60591ac4d54edd796a585cd89428a232'})
        self.assertEqual({k: A.sha(f) for k, f in x17.FILES.items()},
                         {'contract_x17_sha256': '537d34f0851e55724a9a5ca8c29a96fd94ec92890eecd5d75eeebb7bb570b6d3',
                          'contract_x17_gui_sha256': '5c90071923e5e40380700c7cd32f6cca30559727aeba4837700d5c9677d45f84',
                          'x17_case_map_sha256': 'af2f60652fd6fcbb723747a30659e4ee9453ec755729a82c957cf14d5e0350e6'})
        self.assertEqual(len(x18.load_contract()), 20)

    def test_legacy_080_declared(self):
        L = review.LEGACY['0.8.0']
        self.assertEqual((L['contract'], L['controller_digest'], L['manifest_keys'], L['process_records']),
                         (x18.VERSION, DIGEST_080, review._M080, True))
        self.assertEqual({h: v for h, v in review.LEGACY_ARCHIVES.items() if v.endswith('(0.8.0)')}.keys(), ARCHIVES_080.keys())
        for h, name in ARCHIVES_080.items():
            self.assertIn(name[:-4], review.LEGACY_ARCHIVES[h])
        self.assertNotEqual(A.controller_digest(), DIGEST_080)       # 0.9.0 is other scoring code (x18 summation)
        self.assertNotIn(A.ADAPTER_VERSION, review.LEGACY)

    def test_expected_version_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ver, mode, want in (('0.9.0', 'SOURCE_CANDIDATE_UNACCEPTED', '1.4.0'), ('0.9.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.4.0'),
                                    ('0.9.0', 'SOURCE_REAL_R_PILOT_NOT_PORTABLE', '1.4.0-alpha.2'),
                                    ('0.8.0', 'SOURCE_CANDIDATE_UNACCEPTED', '1.4.0-beta.1'), ('0.8.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.4.0-beta.1')):
                run = Path(tmp) / ver / mode; d = run / 'cases' / 'ATA-214'; d.mkdir(parents=True)
                (run / 'run_manifest.json').write_text(json.dumps({'adapter': ver, 'mode': mode}), encoding='utf-8')
                self.assertEqual(A.expected_app_version(d), want, (ver, mode))
                for wrong in {'1.4.0-alpha.2', '1.4.0-alpha.7', '1.4.0-beta.1', '1.4.0-beta.2', '1.4.0', '1.4.0 '} - {want}:
                    with self.assertRaisesRegex(ValueError, 'application version mismatch'):
                        x14._env_checks(A, d, {'app_version': wrong, 'frozen': False}, None, None)

    def test_gui_plan(self):
        self.assertEqual(A.GUI_2XX, A.GUI_2XX_18)
        for c in A.IDS:
            self.assertEqual(A.gui_planned(c), A.gui_planned(c, '0.8.0'), c)       # 0.9.0 plans what 0.8.0 planned
        self.assertEqual(sum(A.gui_planned(c) for c in A.IDS), 22 + len(A.GUI_2XX))  # the 32 A3 routes
        self.assertEqual(len(A.GUI_2XX), 10)

    def test_kit_texts(self):
        # adapter 0.10.0: the kit texts / names are those of v1.5.0 (pinned in test_v0100); none names a beta any more
        ps1 = (ROOT / 'launcher/Run_ATA_Pilot.ps1').read_text(encoding='utf-8')
        self.assertIn("'--candidate-runtime'", ps1); self.assertNotIn('beta.1', ps1)
        kit = (ROOT / 'launcher/README_KIT.txt').read_text(encoding='utf-8')
        self.assertNotIn('1.4.0-beta.1', kit)
        self.assertIn('# StatExplore Application Testing Adapter v0.9.0', (ROOT / 'README.md').read_text(encoding='utf-8'))   # its section is kept

    def test_runtime_rule_unchanged(self):
        # no R package changed for Beta.2: the rule, inventory and pin of alpha.7 / beta.1 (not relabelled)
        self.assertEqual((runtime.CANDIDATE, runtime.RULE_CANDIDATE), ('1.4.0-alpha.7', 'CANDIDATE_INVENTORY_1.4.0-alpha.7'))
        self.assertEqual(runtime.INVENTORY_PIN, '622b2490f1cda22cce9602183562986c0405d0686ba298c1468ebe3fc5cf7720')
        self.assertEqual(runtime.sha_file(runtime.INVENTORY), runtime.INVENTORY_PIN)
        inv = runtime.inventory()
        self.assertEqual((len(inv['files']), len(inv['packages']), inv['candidate']), (8844, 157, '1.4.0-alpha.7'))
        lock = ROOT.parents[1] / 'r/packages.lock.json'
        if lock.is_file():
            self.assertEqual(hashlib.sha256(lock.read_bytes()).hexdigest(), runtime.BASELINE_LOCK_PIN)


# ---- BETA1-ATA-01: ATA-ARITH-1 in the controller -----------------------------------------------------------------------------
# Every call of the built-in sum() in the controller, by (module, function), with the reason it is version independent.
# A new sum() fails test_every_builtin_sum_is_reviewed until it is reviewed here (floats must use pf034c._seqsum).
REVIEWED_SUM = {
    ('adapter.py', 'evaluate'): 'integer count', ('contract.py', 'summarize'): 'integer count', ('display.py', 'summarize'): 'integer count',
    ('review.py', 'audit'): 'integer count', ('x14.py', 'summarize'): 'integer count', ('x15.py', 'evaluate'): 'integer count',
    ('x16.py', 'evaluate'): 'integer count', ('x16.py', '_flex207'): 'integer count', ('x16gui.py', 'evaluate_gui'): 'integer count',
    ('x17.py', 'evaluate'): 'integer count', ('x17gui.py', 'evaluate_gui'): 'integer count', ('x18.py', 'evaluate'): 'integer count',
    ('x18gui.py', 'evaluate_gui'): 'integer count',
    ('x15.py', '_ols'): 'exact Fraction', ('x17.py', '_hc3'): 'exact Fraction', ('x18.py', 'ols_inter'): 'exact Fraction'}


def _sum_sites():
    sites = set()
    for f in sorted((ROOT / 'controller').glob('*.py')):
        tree = ast.parse(f.read_text(encoding='utf-8'))
        for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
            for n in ast.walk(fn):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'sum':
                    sites.add((f.name, fn.name))
        top = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'sum']
        inner = {id(n) for fn in ast.walk(tree) if isinstance(fn, ast.FunctionDef) for n in ast.walk(fn)}
        for n in top:
            if id(n) not in inner:
                sites.add((f.name, '<module>'))
    return sites


class Arith090(unittest.TestCase):
    """BETA1-ATA-01 red / green: the Beta.1 x18 summed the quadratic form with the built-in sum() (compensated on
    CPython >= 3.12); 0.9.0 uses the ATA-ARITH-1 left-to-right summation."""

    def test_every_builtin_sum_is_reviewed(self):
        sites = _sum_sites()
        self.assertTrue(sites, 'no sum() found: the scan is broken')
        self.assertEqual(sites - set(REVIEWED_SUM), set(), 'built-in sum() outside the reviewed integer / exact-rational sites')
        self.assertNotIn(('x18.py', '_contrast_se'), sites)

    def test_contrast_se_uses_seqsum(self):
        fn = next(n for n in ast.walk(ast.parse((ROOT / 'controller/x18.py').read_text(encoding='utf-8')))
                  if isinstance(n, ast.FunctionDef) and n.name == '_contrast_se')
        calls = {n.func.id for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        self.assertIn('_seqsum', calls); self.assertNotIn('sum', calls); self.assertNotIn('fsum', ast.dump(fn))
        self.assertIs(x18._seqsum, pf034c._seqsum)

    def _setup(self):
        rows = x18._clm_rows((ROOT / 'reference/x18/fixtures/x18_clm.csv').read_bytes())
        par = [-0.5, 1.0, 0.8, 0.1, 0.6]
        return rows, par, x18.clm_vcov(par, rows)

    def test_contrast_se_is_left_to_right_and_accurate(self):
        rows, par, V = self._setup()
        se = x18._contrast_se(par, rows, V, -1.0, 0.5)
        h = 1e-6

        def con(q):
            pa, pb = x18.std_probs(q, rows, -1.0), x18.std_probs(q, rows, 0.5)
            return [y - x for x, y in zip(pa, pb)]
        J = []
        for j in range(5):
            up = list(par); dn = list(par); up[j] += h; dn[j] -= h
            J.append([(u - d) / (2 * h) for u, d in zip(con(up), con(dn))])
        for k in range(3):
            acc = 0.0
            for i in range(5):
                for j in range(5):
                    acc += J[i][k] * V[i][j] * J[j][k]
            self.assertEqual(se[k], math.sqrt(acc), k)                                # bitwise: the explicit loop
            exact = sum((Fraction(J[i][k]) * Fraction(V[i][j]) * Fraction(J[j][k]) for i in range(5) for j in range(5)), Fraction(0))
            self.assertLess(abs(Fraction(acc) - exact) / exact, Fraction(1, 10 ** 14))  # quadratic form vs exact rational
            self.assertLess(abs(se[k] - math.sqrt(float(exact))) / se[k], 1e-14)    # far inside the contract's rel 2e-3

    def test_seqsum_differs_from_compensated_sum(self):
        # positive control of the convention: a compensated summation (CPython >= 3.12 sum()) gives another double
        self.assertEqual(pf034c._seqsum([1e16, 1.0, -1e16]), 0.0)
        self.assertEqual(math.fsum([1e16, 1.0, -1e16]), 1.0)

    PROBE = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from controller import x18
rows = x18._clm_rows(open(sys.argv[2], 'rb').read())
out = []
for par in ([-0.5, 1.0, 0.8, 0.1, 0.6], [-0.3, 1.4, 0.55, -0.2, 0.9], [0.1, 2.0, 1.1, 0.7, -0.4]):
    V = x18.clm_vcov(par, rows)
    out.append([repr(v) for v in x18._contrast_se(par, rows, V, -1.0, 0.5)])
print(json.dumps({'python': sys.version.split()[0], 'se': out}))
'''

    def test_identical_on_every_interpreter(self):
        res = []
        for py in PYTHONS:
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith('PYTHON')}
            p = subprocess.run([py, '-X', 'utf8', '-c', self.PROBE, str(ROOT), str(ROOT / 'reference/x18/fixtures/x18_clm.csv')],
                               capture_output=True, text=True, env=env, timeout=300)
            self.assertEqual(p.returncode, 0, p.stderr)
            res.append(json.loads(p.stdout))
        for r in res[1:]:
            self.assertEqual(r['se'], res[0]['se'], (r['python'], res[0]['python']))
        rows = x18._clm_rows((ROOT / 'reference/x18/fixtures/x18_clm.csv').read_bytes())
        par = [-0.5, 1.0, 0.8, 0.1, 0.6]
        self.assertEqual(res[0]['se'][0], [repr(v) for v in x18._contrast_se(par, rows, x18.clm_vcov(par, rows), -1.0, 0.5)])


# ---- evidence: the Beta.1 (0.8.0) archives ------------------------------------------------------------------------------------
def _pins(z):
    m = json.loads(zipfile.ZipFile(z).read('run_manifest.json'))
    return [] if m['mode'].startswith('SOURCE_') else ['--worker-sha', m['worker_sha256'], '--worker-tree-sha', m['worker_tree_sha256']]


def _neumaier(values):
    """CPython >= 3.12 sum() of floats (compensated): what the Beta.1 reviewer effectively computed on 3.13."""
    s = c = 0.0
    for v in values:
        t = s + v
        c += (s - t) + v if abs(s) >= abs(v) else (v - t) + s
        s = t
    return s + c


@unittest.skipUnless(LEG80 and FIXT, 'ATA_LEGACY80_ZIPS (the pinned Beta.1 0.8.0 archives) / ATA_FIXTURES_ZIP not set')
class Legacy080(unittest.TestCase):
    def test_080_archives_replay_with_legacy_on_every_interpreter(self):
        from test_xver import review as spawn
        for z in LEG80:
            self.assertIn(A.sha(Path(z)), ARCHIVES_080)
            outs = []
            for py in PYTHONS:
                rc, out, text, ver = spawn(z, '--legacy', python=py, pins=_pins(z))
                self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
                self.assertEqual((out['mode'], out['archive_adapter'], out['archive_contract']), ('LEGACY_STRICT_REPLAY', '0.8.0', x18.VERSION))
                self.assertIs(out['consistent_with_claimed_summary'], True)
                self.assertIs(out['all_cases_pass'], True)
                self.assertEqual((out['anchor_checks'], out['anchor_passes']), (55, 55))
                self.assertEqual(out['a1_status_counts'], {'CONTRACT_PASS': 37, 'REFUSAL_PASS': 2})
                self.assertEqual(out['a3_status_counts'], {'GUI_PASS': 32})
                outs.append(out)
            for o in outs[1:]:
                self.assertEqual(o['cases'], outs[0]['cases'])
            rc, out, text, ver = spawn(z, python=PYTHONS[-1], pins=_pins(z))      # never current evidence
            self.assertEqual(rc, 1, text[-400:]); self.assertIn('use --legacy', text)

    def _copy(self, z, tmp):
        with zipfile.ZipFile(z) as f:
            f.extractall(tmp / 'run')
        return tmp / 'run'

    def _pinned_audit(self, z, src, legacy=True):
        from test_x16 import _rezip
        out_zip = _rezip(src, src.parent / ('m%d.zip' % len(list(src.parent.glob('m*.zip')))))
        m = json.loads((src / 'run_manifest.json').read_text(encoding='utf-8'))
        ws, wt = (None, None) if m['mode'].startswith('SOURCE_') else (m['worker_sha256'], m['worker_tree_sha256'])
        with mock.patch.dict(review.LEGACY_ARCHIVES, {A.sha(out_zip): 'test copy'}):
            return review.audit(out_zip, Path(FIXT), ws, wt, legacy=legacy)

    def test_080_strict_comparison_detects_the_beta1_symptom(self):
        """Red control: the reviewer summing the quadratic form with a compensated sum (the 0.8.0 reviewer on CPython
        3.13) recomputes ATA-214.contrast_se one ulp away and the replay is INCONSISTENT for exactly that file."""
        z = LEG80[0]
        m = json.loads(zipfile.ZipFile(z).read('run_manifest.json'))
        ws, wt = (None, None) if m['mode'].startswith('SOURCE_') else (m['worker_sha256'], m['worker_tree_sha256'])
        with mock.patch.object(x18, '_seqsum', _neumaier):
            out = review.audit(Path(z), Path(FIXT), ws, wt, legacy=True)
        self.assertIs(out['consistent_with_claimed_summary'], False)
        bad = [x for x in out['cases'] if 'not verified' in x.get('detail', '')]
        self.assertEqual([x['case_id'] for x in bad], ['ATA-214'], bad)
        self.assertIn('claimed check file(s) contract_checks.json differ from the recomputation of ATA-214', bad[0]['detail'])
        out = review.audit(Path(z), Path(FIXT), ws, wt, legacy=True)                 # green: the ATA-ARITH-1 summation
        self.assertIs(out['consistent_with_claimed_summary'], True)

    def test_080_mutated_se_controls(self):
        z = LEG80[0]
        tmp = Path(tempfile.mkdtemp(prefix='ata_v090_'))
        try:
            # (a) the claimed expected SE one ulp off (what a 3.13 controller would have written): INCONSISTENT
            src = self._copy(z, tmp)
            f = src / 'cases/ATA-214/contract_checks.json'
            recs = json.loads(f.read_text(encoding='utf-8'))
            r = next(x for x in recs if x['check_id'] == 'ATA-214.contrast_se')
            r['expected'][0] = math.nextafter(r['expected'][0], math.inf)
            f.write_text(json.dumps(recs, indent=2), encoding='utf-8')
            out = self._pinned_audit(z, src)
            self.assertIs(out['consistent_with_claimed_summary'], False)
            a = next(x for x in out['cases'] if x['case_id'] == 'ATA-214')
            self.assertEqual(a['status'], 'CONTRACT_PASS')                            # the recomputed verdict is kept ...
            self.assertIn('contract_checks.json differ from the recomputation of ATA-214', a['detail'])   # ... and flagged
            self.assertIs(out['all_cases_pass'], False)
            # (b) the application's SE 1 % off: the contrast_se check itself fails (rel 2e-3), never a pass
            shutil.rmtree(src); src = self._copy(z, tmp)
            p = src / 'cases/ATA-214/raw/predictions.json'
            d = json.loads(p.read_text(encoding='utf-8'))
            d['average']['contrast']['classes'][1]['se'] *= 1.01
            p.write_text(json.dumps(d), encoding='utf-8')
            out = self._pinned_audit(z, src)
            a = next(x for x in out['cases'] if x['case_id'] == 'ATA-214')
            self.assertEqual(a['status'], 'FAIL'); self.assertIs(out['all_cases_pass'], False)
            self.assertIs(out['consistent_with_claimed_summary'], False)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_080_identity_and_manifest_controls(self):
        z = next((p for p in LEG80 if json.loads(zipfile.ZipFile(p).read('run_manifest.json'))['mode'].startswith('SOURCE_')), LEG80[0])
        tmp = Path(tempfile.mkdtemp(prefix='ata_v090_'))
        try:
            from test_x16 import _rezip
            src = self._copy(z, tmp)
            m = json.loads((src / 'run_manifest.json').read_text(encoding='utf-8'))
            ws, wt = (None, None) if m['mode'].startswith('SOURCE_') else (m['worker_sha256'], m['worker_tree_sha256'])
            # an unmodified re-pack is not the pinned archive
            with self.assertRaisesRegex(ValueError, 'only the pinned historical archives'):
                review.audit(_rezip(src, tmp / 'u.zip'), Path(FIXT), ws, wt, legacy=True)
            # a broken manifest digest is tampering
            t = tmp / 't.zip'
            with zipfile.ZipFile(z) as s_, zipfile.ZipFile(t, 'w') as d_:
                for i in s_.infolist():
                    b = s_.read(i.filename)
                    d_.writestr(i, b.replace(b[:64], b'0' * 64, 1) if i.filename == 'RESULT_SHA256SUMS.txt' else b)
            with self.assertRaisesRegex(ValueError, 'only the pinned historical archives'):   # the pin refuses it first ...
                review.audit(t, Path(FIXT), ws, wt, legacy=True)
            with mock.patch.dict(review.LEGACY_ARCHIVES, {A.sha(t): 'test copy'}), \
                    self.assertRaisesRegex(ValueError, 'tampered artifact'):                   # ... and behind the pin the digest check
                review.audit(t, Path(FIXT), ws, wt, legacy=True)
            # relabelled as current evidence (the current adapter and its controller digest). Under adapter 0.9.0 (same
            # contract 1.8.0) the reported version 1.4.0-beta.1 failed every case (ATA-001: application version mismatch);
            # adapter 0.10.0 writes ATA-CONTRACT-1.9.0, so the safeguards in front of the scoring refuse it first:
            # (1) only the labels: the contract-identity check (the archive still says ATA-CONTRACT-1.8.0)
            mm = dict(m, adapter=A.ADAPTER_VERSION, controller_digest=A.controller_digest())
            (src / 'run_manifest.json').write_text(json.dumps(mm), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, re.escape(f'archive written by adapter {A.ADAPTER_VERSION} / {x18.VERSION}, '
                                                              f'not {A.ADAPTER_VERSION} / {review.CONTRACT_VERSION}')):
                review.audit(_rezip(src, tmp / 'r.zip'), Path(FIXT), ws, wt)
            # (2) + the current contract label and every current contract-file digest (the current manifest fields): the
            #     runtime-rule check (a 0.8.0 run used the 1.4.0-alpha.7 rule, not runtime.RULE_CURRENT)
            mm.update({'contract': review.CONTRACT_VERSION,
                       **{k: A.sha(f) for k, f in {**x14.FILES, **x15.FILES, **x16.FILES, **x17.FILES, **x18.FILES, **x19.FILES,
                                                   **x20.FILES, **x21.FILES}.items()}})   # adapter 0.11.0: + the 1.10.0 digests; 0.12.0: + the 1.11.0 digests
            self.assertEqual(tuple(sorted(mm)), review._M0121)   # adapter 0.12.1: the current manifest fields (= 0.12.0's)
            self.assertEqual(mm['runtime_rule'], runtime.RULE_CANDIDATE)
            (src / 'run_manifest.json').write_text(json.dumps(mm), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'unknown runtime rule'):
                review.audit(_rezip(src, tmp / 'r2.zip'), Path(FIXT), ws, wt)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
