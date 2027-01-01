"""Adapter 0.6.0 / ATA-CONTRACT-1.6.0 (EXT-A5-07): candidate runtime inventory, ATA-207 ... ATA-209.

Pure part (always): versions and the application-version table, contract / case-map reproducibility and inventory, the
legacy 0.5.0 pin, the A3 plan, the frozen-controller bundle, the runtime trust files (historical lock unchanged and
pinned, approved additions, the pinned candidate inventory) and runtime.verify_candidate on SYNTHETIC runtimes: every
negative control (unapproved extra package or file, missing / altered file, wrong version, altered candidate lock,
changed baseline file, other inventory or additions list, addition that is a baseline package) must be refused.
Real runtime (ATA_CANDIDATE_PORTABLE_DIR = an extracted candidate portable with the 157-package runtime, ATA_PORTABLE_ZIP,
ATA_PORTABLE_DIR = the extracted accepted Alpha.2 portable): the candidate verifies under the candidate rule, the 0.5.0
blocker is reproduced under the accepted rule, and the Alpha.2 runtime is refused by the candidate rule.
Evidence part (needs ATA_CANDIDATE_PORTABLE_DIR): the worker runs ATA-207 ... ATA-209 against the candidate source
(ATA_CANDIDATE_SRC, default this checkout's src/) under the candidate runtime rule; negative controls per check family;
an interrupted (killed) worker is never a pass.
"""
import csv, hashlib, io, json, os, shutil, subprocess, sys, tempfile, unittest, zipfile
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'reference/contracts'))
from controller import adapter as A, review, runtime, x14, x15, x16, x16gui  # noqa: E402

CAND_PORTABLE = os.environ.get('ATA_CANDIDATE_PORTABLE_DIR')
A2_ZIP = os.environ.get('ATA_PORTABLE_ZIP')
A2_DIR = os.environ.get('ATA_PORTABLE_DIR')
FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG50 = [p for p in os.environ.get('ATA_LEGACY50_ZIPS', '').split(os.pathsep) if p]
CAND = Path(os.environ.get('ATA_CANDIDATE_SRC') or ROOT.parents[1] / 'src')


def setUpModule():
    global WORKER
    import importlib.util
    spec = importlib.util.spec_from_file_location('pilot_worker_x16', ROOT / 'worker/pilot_worker.py')
    WORKER = importlib.util.module_from_spec(spec); spec.loader.exec_module(WORKER)


class Pure16(unittest.TestCase):
    def test_versions(self):
        # adapters 0.7.0 / 0.8.0 (test_x18 pins the current versions) keep ATA-CONTRACT-1.6.0 unchanged; 0.6.0 archives
        # keep their own candidate version (1.4.0-alpha.6) and replay with --legacy
        self.assertEqual((x16.VERSION, x15.VERSION, x14.VERSION), ('ATA-CONTRACT-1.6.0', 'ATA-CONTRACT-1.5.0', 'ATA-CONTRACT-1.4.3'))
        self.assertEqual({k: v for k, v in A.CANDIDATE_RULE.items() if k not in (A.ADAPTER_VERSION, '0.7.0', '0.8.0', '0.9.0', '0.10.0', '0.10.1', '0.11.0', '0.11.1', '0.11.2', '0.11.3', '0.12.0', '0.12.1', '0.13.0', '0.13.1')},
                         {'0.4.4': '1.4.0-alpha.3', '0.4.5': '1.4.0-alpha.3', '0.5.0': '1.4.0-alpha.5', '0.6.0': '1.4.0-alpha.6'})
        self.assertEqual(A.IDS_16, A.IDS_15 + x16.IDS)
        self.assertEqual(len(A.IDS_16), 33)

    def test_expected_version_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ver, mode, want in (('0.6.0', 'SOURCE_CANDIDATE_UNACCEPTED', '1.4.0-alpha.6'), ('0.6.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.4.0-alpha.6'),
                                    ('0.6.0', 'SOURCE_REAL_R_PILOT_NOT_PORTABLE', '1.4.0-alpha.2'), ('0.5.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.4.0-alpha.5')):
                run = Path(tmp) / ver / mode; d = run / 'cases' / 'ATA-207'; d.mkdir(parents=True)
                (run / 'run_manifest.json').write_text(json.dumps({'adapter': ver, 'mode': mode}), encoding='utf-8')
                self.assertEqual(A.expected_app_version(d), want, (ver, mode))
                for wrong in {'1.4.0-alpha.2', '1.4.0-alpha.5', '1.4.0-alpha.6'} - {want}:
                    with self.assertRaisesRegex(ValueError, 'application version mismatch'):
                        x14._env_checks(A, d, {'app_version': wrong, 'frozen': False}, None, None)

    def test_contract_and_case_map_are_reproduced(self):
        import build_contract_x16 as b
        with tempfile.TemporaryDirectory() as tmp:
            n = b.build(Path(tmp) / 'c.csv', Path(tmp) / 'm.csv', Path(tmp) / 'g.csv')
            self.assertEqual((Path(tmp) / 'c.csv').read_bytes(), x16.CONTRACT.read_bytes())
            self.assertEqual((Path(tmp) / 'g.csv').read_bytes(), x16.CONTRACT_GUI.read_bytes())
            self.assertEqual((Path(tmp) / 'm.csv').read_bytes(), x16.CASE_MAP.read_bytes())
        self.assertEqual(n, 41)

    def test_inventory(self):
        rows = x16.load_contract()
        self.assertEqual({c: sum(r['case_id'] == c for r in rows) for c in x16.IDS}, {'ATA-207': 16, 'ATA-208': 13, 'ATA-209': 12})
        g = x16gui.load_contract()
        self.assertEqual({c: sum(r['case_id'] == c for r in g) for c in x16gui.IDS},
                         {'ATA-201': 10, 'ATA-202': 10, 'ATA-203': 8, 'ATA-204': 5, 'ATA-205': 2, 'ATA-207': 18, 'ATA-208': 14, 'ATA-209': 2})
        self.assertTrue(all(r['check_id'].startswith(r['case_id'] + '.gui.') for r in g))
        # every A1 check of ATA-207 has its A3 twin; ATA-208's except the other-version request (no page route)
        for c in ('ATA-207', 'ATA-208'):
            a1 = {r['check_id'].split('.', 1)[1] for r in rows if r['case_id'] == c}
            a3 = {r['check_id'].split('.gui.', 1)[1] for r in g if r['case_id'] == c}
            self.assertEqual(a1 - a3, set() if c == 'ATA-207' else {'other_version'}, c)
        self.assertTrue(all(r['check_id'].startswith(r['case_id'] + '.') for r in rows))
        self.assertEqual({r['case_id']: r['dataset_sha256'] for r in x16.case_map()}, {c: WORKER.DATASET_HASHES[c] for c in x16.IDS})
        # 1.5.0 is unchanged: its contract and references still bind (95 checks, 66 references)
        self.assertEqual(len(x15.load_contract()), 95); self.assertEqual(len(x15.load_references()), 66)

    def test_worker_declares_what_the_case_map_declares(self):
        conf = {r['case_id']: r['configuration'] for r in x16.case_map()}
        for c in x16.IDS:
            self.assertEqual(conf[c]['measures'], WORKER.X15_MEASURES[c], c)
        self.assertEqual(conf['ATA-207']['fields']['payloads'], WORKER.X16_FLEX_RAW['ATA-207'])
        self.assertEqual(conf['ATA-208']['fields']['payloads'], WORKER.X16_FLEX_RAW['ATA-208'])
        self.assertEqual(conf['ATA-208']['fields']['other_flexplot'], WORKER.X16_OTHER_FLEXPLOT)
        self.assertEqual(conf['ATA-207']['fields']['style'], WORKER.X15_STYLE)
        self.assertEqual(x16.OTHER_VERSION, WORKER.X16_OTHER_FLEXPLOT)

    def test_legacy_050_is_declared(self):
        L = review.LEGACY['0.5.0']
        self.assertEqual((L['contract'], L['controller_digest']), (x15.VERSION, 'defb444dd2fd630618e72f01a946463f1519a48664d6fd7a5b68cdc439f6a496'))
        self.assertEqual(set(L['manifest_keys']), set(review.LEGACY['0.4.3']['manifest_keys']) | set(x15.FILES))
        self.assertEqual([v for v in review.LEGACY_ARCHIVES.values() if v.endswith('(0.5.0)')],
                         ['Alpha.5 a5/ata 07b977e candidate-source pilot ATA_Pilot_20261203_222021_eddbae60 (0.5.0)'])
        self.assertEqual(set(review._M060) - set(L['manifest_keys']), set(x16.FILES) | set(review.RUNTIME_KEYS))

    def test_gui_plan(self):
        for c in x15.IDS + x16.IDS:
            self.assertFalse(A.gui_planned(c, '0.5.0'), c)
            self.assertEqual(A.gui_planned(c), c in A.GUI_2XX, c)
            self.assertEqual(A.gui_planned(c, '0.6.0'), c in A.GUI_2XX_16, c)       # what a 0.6.0 archive planned
        self.assertEqual(A.GUI_2XX_16, ('ATA-201', 'ATA-202', 'ATA-203', 'ATA-204', 'ATA-205', 'ATA-207', 'ATA-208', 'ATA-209'))   # ATA-206: A1 only
        self.assertTrue(all(A.gui_planned(c) for c in A.IDS_13[:8] + x14.IDS[:14]))
        self.assertFalse(any(A.gui_planned(c) for c in ('ATA-R01', 'ATA-R02')))

    def test_frozen_controller_bundles_the_16_files(self):
        spec = (ROOT / 'launcher/ata_controller.spec').read_text(encoding='utf-8')
        for f in (x16.CONTRACT, x16.CONTRACT_GUI, x16.CASE_MAP, runtime.INVENTORY_A6, runtime.ADDITIONS):
            self.assertIn('"%s"' % f.name, spec, f.name)
        self.assertIn('"controller.x16"', spec); self.assertIn('"controller.runtime"', spec); self.assertIn('"controller.x16gui"', spec)
        ps1 = (ROOT / 'launcher/Run_ATA_Pilot.ps1').read_text(encoding='utf-8')
        self.assertIn("'--candidate-runtime'", ps1)   # the portable name is the current candidate's (test_x17)

    def test_worker_copy_in_the_application(self):
        self.assertEqual((ROOT.parents[1] / 'src/statexplore/ata_pilot.py').read_bytes(), (ROOT / 'worker/pilot_worker.py').read_bytes())
        self.assertEqual((ROOT.parents[1] / 'src/statexplore/ata_gui.py').read_bytes(), (ROOT / 'worker/gui_worker.py').read_bytes())

    def test_gui_worker_declares_the_same_routes(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('gui_worker_x16', ROOT / 'worker/gui_worker.py')
        sys.path.insert(0, str(ROOT / 'worker'))
        try:
            m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        finally:
            sys.path.remove(str(ROOT / 'worker'))
        self.assertEqual(m.GUI_2XX, x16gui.IDS)

    def test_half_unit_display_rule(self):
        self.assertTrue(x16gui._half_unit('0.0247', 0.024713)); self.assertTrue(x16gui._half_unit('0.0247', 0.02465))
        self.assertFalse(x16gui._half_unit('0.0247', 0.02476)); self.assertFalse(x16gui._half_unit('0.0247', None))
        self.assertTrue(x16gui._half_unit('3.21e-05', 3.214e-05)); self.assertFalse(x16gui._half_unit('3.21e-05', 3.216e-05))
        self.assertFalse(x16gui._half_unit('—', 0.5)); self.assertFalse(x16gui._half_unit('< 1e-300 (log10 p = -400.00)', 0.0))


class RuntimeTrustFiles(unittest.TestCase):
    """The historical trust anchors are unchanged; the candidate files are pinned and consistent with them."""
    def test_historical_lock_unchanged(self):
        self.assertEqual(runtime.sha_file(runtime.BASELINE_LOCK), runtime.BASELINE_LOCK_PIN)
        self.assertEqual(runtime.BASELINE_LOCK_PIN, '812edbf6d075e952196c798ed40a95b10b3d622c147d68f8493621bee0c84823')
        base = runtime.baseline_lock()
        self.assertEqual(len(base['packages']), 144)
        self.assertEqual(A.lock(), base)   # what every archive before 0.6.0 is scored against

    def test_additions_and_expected_set(self):
        add = runtime.approved_additions()
        self.assertEqual(add, {'coin': '1.4-6', 'flexplot': '0.27.0', 'forcats': '1.0.1', 'ggsci': '5.2.0', 'libcoin': '1.0-13',
                               'matrixStats': '1.5.0', 'modeltools': '0.2-25', 'multcomp': '1.4-32', 'party': '1.3-23',
                               'patchwork': '1.3.2', 'sandwich': '3.1-3', 'strucchange': '1.6-0', 'TH.data': '1.1-5'})
        exp = runtime.expected_packages(); base = runtime.baseline_lock()
        self.assertEqual(len(exp['packages']), 157)
        self.assertEqual({k: exp['packages'][k] for k in base['packages']}, base['packages'])   # no baseline version changed
        self.assertEqual(runtime.pins_for(None), base); self.assertEqual(runtime.pins_for(runtime.RULE_ACCEPTED), base)
        self.assertEqual(runtime.pins_for(runtime.RULE_CANDIDATE), exp)
        with self.assertRaises(ValueError):
            runtime.pins_for('SOMETHING_ELSE')

    def test_inventory_is_pinned_and_consistent(self):
        # the alpha.6 inventory and pin are unchanged under adapter 0.7.0 (its rule replays 0.6.0 archives)
        inv = runtime.inventory(runtime.RULE_CANDIDATE_A6)
        self.assertEqual(runtime.sha_file(runtime.INVENTORY_A6), runtime.INVENTORY_PIN_A6)
        self.assertEqual(runtime.INVENTORY_PIN_A6, '778cc861ad537edbff57e1b945c32725fb5045a0ad2fb9bfaa71cde2810fbadc')
        self.assertEqual((inv['candidate'], len(inv['packages']), inv['R']), ('1.4.0-alpha.6', 157, 'R version 4.6.2 (2026-10-29 ucrt)'))
        self.assertEqual(inv['packages']['flexplot']['location'], 'rlib/flexplot')
        self.assertEqual(sum(1 for k in inv['files'] if k.startswith('rlib/flexplot/')), inv['packages']['flexplot']['files'])
        self.assertNotIn('R/unins000.dat', inv['files'])
        for name, prefix in runtime.package_folders(inv['files']).items():   # folder fingerprints recomputable from the file list
            self.assertEqual(runtime.tree_sha(inv['files'], prefix)[0], inv['packages'][name]['tree_sha256'], name)


# ---- synthetic runtimes: every integrity gate, fail closed -------------------------------------------------------------------
BASE_LOCK = {'R': 'R version 9.9.9 (synthetic)', 'packages': {'stats': '9.9.9', 'abind': '1.4-8'}}


def _desc(pkg, ver):
    return f'Package: {pkg}\nType: Package\nVersion: {ver}\nTitle: synthetic\n'.encode()


@contextmanager
def synthetic():
    """A tiny runtime (R/ with one base package, rlib/ with one baseline and one approved package), the matching Alpha.2-
    style portable ZIP and the runtime module's trust files / pins pointed at temporary copies (restored afterwards)."""
    tmp = Path(tempfile.mkdtemp(prefix='ata_rt_'))
    saved = {k: getattr(runtime, k) for k in ('BASELINE_LOCK', 'ADDITIONS', 'INVENTORY', 'BASELINE_LOCK_PIN', 'ADDITIONS_PIN', 'INVENTORY_PIN')}
    try:
        base = tmp / 'StatExplore'
        lock_b = json.dumps(BASE_LOCK, indent=2).encode()
        anchor = {'R/bin/x64/Rscript.exe': b'MZ rscript', 'R/bin/x64/R.dll': b'MZ r dll', 'R/library/stats/DESCRIPTION': _desc('stats', '9.9.9'),
                  'R/library/stats/R/stats': b'stats code', 'rlib/abind/DESCRIPTION': _desc('abind', '1.4-8'), 'rlib/abind/R/abind': b'abind code'}
        added = {'rlib/flexplot/DESCRIPTION': _desc('flexplot', '0.27.0'), 'rlib/flexplot/R/flexplot': b'flexplot code'}
        cand_lock = {'R': BASE_LOCK['R'], 'packages': {**BASE_LOCK['packages'], 'flexplot': '0.27.0'}}
        for rel, b in {**anchor, **added, 'rlib/packages.lock.json': json.dumps(cand_lock, indent=2).encode()}.items():
            (base / rel).parent.mkdir(parents=True, exist_ok=True); (base / rel).write_bytes(b)
        zp = tmp / 'alpha2.zip'
        with zipfile.ZipFile(zp, 'w') as z:
            for rel, b in anchor.items():
                z.writestr('StatExplore/' + rel, b)
            z.writestr('StatExplore/R/unins000.dat', b'uninstall log')   # optional: may be absent on disk
            z.writestr('StatExplore/rlib/packages.lock.json', lock_b)
        (tmp / 'lock.json').write_bytes(lock_b)
        (tmp / 'add.csv').write_bytes(b'package,version,approval\nflexplot,0.27.0,synthetic approval\n')
        runtime.BASELINE_LOCK, runtime.ADDITIONS, runtime.INVENTORY = tmp / 'lock.json', tmp / 'add.csv', tmp / 'inv.json'
        runtime.BASELINE_LOCK_PIN, runtime.ADDITIONS_PIN = runtime.sha_file(tmp / 'lock.json'), runtime.sha_file(tmp / 'add.csv')
        repin(base)
        yield tmp, base, zp
    finally:
        for k, v in saved.items():
            setattr(runtime, k, v)
        shutil.rmtree(tmp, ignore_errors=True)


def repin(base):
    """Rebuild the inventory from the runtime on disk and pin it (what an attacker who could also edit the pin would do)."""
    data = (json.dumps(runtime.build(base), indent=1, sort_keys=True) + '\n').encode()
    runtime.INVENTORY.write_bytes(data); runtime.INVENTORY_PIN = runtime.sha_bytes(data)


def verify(base, zp):
    return runtime.verify_candidate(zp, base / 'R/bin/x64/Rscript.exe', base / 'rlib')


class SyntheticRuntime(unittest.TestCase):
    def refused(self, mutate, msg, rebuild=False):
        with synthetic() as (tmp, base, zp):
            mutate(tmp, base, zp)
            if rebuild:
                try:
                    repin(base)
                except ValueError as e:   # the builder itself may already refuse (e.g. DESCRIPTION / folder conflicts)
                    self.assertRegex(str(e), msg); return
            with self.assertRaisesRegex(ValueError, msg):
                verify(base, zp)

    def test_valid_runtime_verifies(self):
        with synthetic() as (tmp, base, zp):
            self.assertEqual(verify(base, zp), 9)
            self.assertEqual(runtime.inventory()['packages']['flexplot']['version'], '0.27.0')

    def test_unapproved_extra_package(self):
        def m(tmp, base, zp):
            (base / 'rlib/evil').mkdir(); (base / 'rlib/evil/DESCRIPTION').write_bytes(_desc('evil', '1.0'))
        self.refused(m, 'unexpected runtime files')
        self.refused(m, 'not historical lock \\+ approved additions|outside the Alpha.2 baseline', rebuild=True)

    def test_extra_unapproved_files(self):
        for rel in ('rlib/flexplot/R/extra.R', 'rlib/abind/extra', 'R/bin/x64/extra.dll', 'rlib/loose.txt'):
            self.refused(lambda tmp, base, zp: (base / rel).write_bytes(b'x'), 'unexpected runtime files')
        # even with an inventory rebuilt around it: a file outside the baseline and the approved folders is refused
        self.refused(lambda tmp, base, zp: (base / 'rlib/loose.txt').write_bytes(b'x'), 'outside the Alpha.2 baseline', rebuild=True)
        self.refused(lambda tmp, base, zp: (base / 'R/bin/x64/extra.dll').write_bytes(b'x'), 'outside the Alpha.2 baseline', rebuild=True)

    def test_optional_uninstall_log(self):
        # absent: fine (valid test above); present: not in the candidate inventory -> refused
        self.refused(lambda tmp, base, zp: (base / 'R/unins000.dat').write_bytes(b'uninstall log'), 'unexpected runtime files')

    def test_missing_files(self):
        self.refused(lambda tmp, base, zp: (base / 'rlib/flexplot/R/flexplot').unlink(), 'runtime files missing')
        self.refused(lambda tmp, base, zp: (base / 'rlib/abind/R/abind').unlink(), 'runtime files missing')
        self.refused(lambda tmp, base, zp: (base / 'rlib/abind/R/abind').unlink(), 'baseline runtime file missing', rebuild=True)
        self.refused(lambda tmp, base, zp: shutil.rmtree(base / 'rlib/flexplot'), 'runtime files missing')

    def test_altered_files(self):
        self.refused(lambda tmp, base, zp: (base / 'rlib/flexplot/R/flexplot').write_bytes(b'flexplot code!'), 'differs from the candidate inventory')
        self.refused(lambda tmp, base, zp: (base / 'R/bin/x64/R.dll').write_bytes(b'MZ other'), 'differs from the candidate inventory')
        # a changed baseline byte is refused against the Alpha.2 anchor even when the inventory is rebuilt around it
        self.refused(lambda tmp, base, zp: (base / 'rlib/abind/R/abind').write_bytes(b'abind code v2'), 'differs from the accepted Alpha.2 portable', rebuild=True)
        self.refused(lambda tmp, base, zp: (base / 'R/bin/x64/Rscript.exe').write_bytes(b'MZ other'), 'Rscript differs', rebuild=True)

    def test_wrong_versions(self):
        def flex(tmp, base, zp):   # another flexplot version, lock and DESCRIPTION consistent with it
            (base / 'rlib/flexplot/DESCRIPTION').write_bytes(_desc('flexplot', '0.26.0'))
            lk = json.loads((base / 'rlib/packages.lock.json').read_bytes()); lk['packages']['flexplot'] = '0.26.0'
            (base / 'rlib/packages.lock.json').write_bytes(json.dumps(lk, indent=2).encode())
        self.refused(flex, 'differs from the candidate inventory')
        self.refused(flex, 'not historical lock \\+ approved additions', rebuild=True)

        def basever(tmp, base, zp):   # a changed baseline version
            (base / 'rlib/abind/DESCRIPTION').write_bytes(_desc('abind', '1.4-9'))
        self.refused(basever, 'not historical lock \\+ approved additions', rebuild=True)

    def test_altered_candidate_lock(self):
        def m(tmp, base, zp):
            lk = json.loads((base / 'rlib/packages.lock.json').read_bytes()); lk['packages']['evil'] = '1.0'
            (base / 'rlib/packages.lock.json').write_bytes(json.dumps(lk, indent=2).encode())
        self.refused(m, 'differs from the candidate inventory')
        self.refused(m, 'candidate R package lock is not historical lock', rebuild=True)
        self.refused(lambda tmp, base, zp: (base / 'rlib/packages.lock.json').unlink(), 'runtime files missing')

    def test_trust_files_and_pins(self):
        def inv(tmp, base, zp):
            d = json.loads(runtime.INVENTORY.read_bytes()); d['files']['rlib/flexplot/R/flexplot'] = '0' * 64
            runtime.INVENTORY.write_bytes(json.dumps(d).encode())
        self.refused(inv, 'inventory differs from its pin')
        self.refused(lambda tmp, base, zp: runtime.ADDITIONS.write_bytes(runtime.ADDITIONS.read_bytes() + b'evil,1.0,none\n'), 'additions list differs from its pin')
        self.refused(lambda tmp, base, zp: runtime.BASELINE_LOCK.write_bytes(runtime.BASELINE_LOCK.read_bytes() + b' '), 'historical R package lock differs from its pin')

        def clash(tmp, base, zp):   # an "addition" that is really a changed baseline package
            runtime.ADDITIONS.write_bytes(b'package,version,approval\nflexplot,0.27.0,x\nabind,1.4-9,x\n'); runtime.ADDITIONS_PIN = runtime.sha_file(runtime.ADDITIONS)
        self.refused(clash, 'is a baseline package', rebuild=True)

        def anchor(tmp, base, zp):   # another historical lock in the portable
            with zipfile.ZipFile(zp, 'a') as z:
                z.writestr('StatExplore/rlib/abind/NEWS', b'x')
        self.refused(anchor, 'baseline runtime file missing')

    def test_siblings(self):
        with synthetic() as (tmp, base, zp):
            with self.assertRaisesRegex(ValueError, 'siblings'):
                runtime.verify_candidate(zp, base / 'R/bin/x64/Rscript.exe', tmp / 'rlib')


@unittest.skipUnless(CAND_PORTABLE and A2_ZIP and A2_DIR, 'ATA_CANDIDATE_PORTABLE_DIR / ATA_PORTABLE_ZIP / ATA_PORTABLE_DIR not set')
class RealRuntime(unittest.TestCase):
    def test_candidate_runtime(self):
        # adapter 0.10.0: the candidate portable is v1.5.0 (+ mice), verified under the current rule runtime.RULE_CURRENT
        c = Path(CAND_PORTABLE)
        self.assertEqual(A.verify_runtime(Path(A2_ZIP), c / 'R/bin/x64/Rscript.exe', c / 'rlib', runtime.RULE_CURRENT),
                         len(runtime.inventory(runtime.RULE_CURRENT)['files']))
        # the 0.5.0 blocker, reproduced: the accepted Alpha.2 rule refuses the candidate runtime
        with self.assertRaisesRegex(ValueError, 'runtime payload mismatch rlib/packages.lock.json|unexpected or missing runtime files'):
            A.verify_runtime(Path(A2_ZIP), c / 'R/bin/x64/Rscript.exe', c / 'rlib')
        a2 = Path(A2_DIR)   # and the candidate rules (current and alpha.7) refuse the Alpha.2 runtime (no flexplot; uninstall log present)
        for rule in (runtime.RULE_CURRENT, runtime.RULE_CANDIDATE):
            with self.assertRaisesRegex(ValueError, 'unexpected runtime files|runtime files missing'):
                A.verify_runtime(Path(A2_ZIP), a2 / 'R/bin/x64/Rscript.exe', a2 / 'rlib', rule)


# ---- evidence: run the three cases once under the candidate runtime, then tamper copies ------------------------------------
def _run_cases(out):
    rs = Path(CAND_PORTABLE) / 'R/bin/x64/Rscript.exe'; rl = Path(CAND_PORTABLE) / 'rlib'
    env = {k: v for k, v in os.environ.items() if k.upper() in A.ENV_KEEP}
    env.update(PYTHONPATH=str(CAND), PYTHONNOUSERSITE='1', STATEXPLORE_R_LIB=str(rl), R_LIBS=str(rl), R_LIBS_USER=str(rl), R_LIBS_SITE=str(rl))
    for case in x16.case_map():
        c = case['case_id']; d = out / 'cases' / c; d.mkdir(parents=True)
        shutil.copy(x15.FIXTURES / case['fixture'], d / 'input.csv')
        with (d / 'worker.log').open('wb') as log:
            rc = subprocess.call([sys.executable, str(ROOT / 'worker/pilot_worker.py'), '--case', c, '--dataset', str(d / 'input.csv'),
                                  '--out', str(d / 'raw'), '--rscript', str(rs), '--rlib', str(rl)], env=env, stdout=log, stderr=subprocess.STDOUT)
        A.record_process(d, {}, 'worker', rc, False)
    (out / 'run_manifest.json').write_text(json.dumps({'adapter': A.ADAPTER_VERSION, 'mode': 'SOURCE_CANDIDATE_UNACCEPTED',
                                                       'runtime_rule': runtime.RULE_CANDIDATE}), encoding='utf-8')


@unittest.skipUnless(CAND_PORTABLE, 'ATA_CANDIDATE_PORTABLE_DIR not set (needs the candidate R runtime with flexplot)')
class Evidence16(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='ata_x16_')); cls.base = cls.tmp / 'base'
        _run_cases(cls.base)
        cls.refs = x15.load_references(); cls.cases = {c['case_id']: c for c in x16.case_map()}; cls.n = 0

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def score(self, c, mutate=None, rule=runtime.RULE_CANDIDATE):
        type(self).n += 1
        run = self.tmp / f't{self.n}'; d = run / 'cases' / c
        shutil.copytree(self.base / 'cases' / c, d)
        m = json.loads((self.base / 'run_manifest.json').read_text(encoding='utf-8')); m['runtime_rule'] = rule
        (run / 'run_manifest.json').write_text(json.dumps(m), encoding='utf-8')
        (d / 'contract_checks.json').unlink(missing_ok=True)
        if mutate:
            mutate(d / 'raw')
        s, _ = x16.evaluate(c, d, self.cases[c], self.refs, None, str(CAND))
        return s, {r['check_id']: r['verdict'] for r in json.loads((d / 'contract_checks.json').read_text(encoding='utf-8'))}

    def red(self, c, mutate, *checks, rule=runtime.RULE_CANDIDATE):
        s, v = self.score(c, mutate, rule)
        self.assertEqual(s['status'], 'FAIL', (c, checks))
        for k in checks:
            self.assertEqual(v[f'{c}.{k}'], 'FAIL', (c, k, {x: y for x, y in v.items() if y != 'PASS'}))

    @staticmethod
    def jedit(f, fn):
        d = json.loads(f.read_text(encoding='utf-8')); fn(d); f.write_text(json.dumps(d), encoding='utf-8')

    def test_00_flexplot_cases_pass(self):
        for c in ('ATA-207', 'ATA-208'):
            s, v = self.score(c)
            self.assertEqual(s['status'], 'CONTRACT_PASS', (c, {k: x for k, x in v.items() if x != 'PASS'}))
            self.assertEqual(s['contract']['checks'], {'ATA-207': 16, 'ATA-208': 13}[c])

    def test_01_strict_binding_passes(self):
        """EXT-A4-07 (reopened): needs the corrected core.binding (workstream A). On a tree without it the missing-script
        checks FAIL - that is the defect, not a test problem."""
        s, v = self.score('ATA-209')
        self.assertEqual(s['status'], 'CONTRACT_PASS', {k: x for k, x in v.items() if x != 'PASS'})
        self.assertEqual(s['contract']['checks'], 12)

    def test_207_negative_controls(self):
        def drawn(name, fn):
            return lambda raw: self.jedit(raw / f'drawn_flexplot_{name}.json', fn)

        def lay(stat, geom=None, i=0):
            return lambda d: [L for L in d['flex_layers'] if L['stat'] == stat and (geom is None or L['geom'] == geom)][i]['data']
        self.red('ATA-207', drawn('hist', lambda d: lay('StatBin')(d)['count'].__setitem__(0, lay('StatBin')(d)['count'][0] + 1)), 'hist.bins')
        self.red('ATA-207', drawn('hist', lambda d: lay('StatBin')(d)['xmax'].__setitem__(0, 0.4)), 'hist.bins')
        self.red('ATA-207', drawn('means', lambda d: lay('StatSummary', 'GeomErrorbar')(d)['ymax'].__setitem__(0, lay('StatSummary', 'GeomErrorbar')(d)['ymax'][0] * (1 + 1e-6))), 'means.summary')
        self.red('ATA-207', drawn('box', lambda d: lay('StatSummary', 'GeomPoint')(d)['y'].__setitem__(1, 0.0)), 'box.summary')

        def swap(d):   # two raw points of different categories exchange their y
            p = lay('StatIdentity', 'GeomPoint')(d); i = 0; j = next(k for k, x in enumerate(p['x']) if round(x) != round(p['x'][0]))
            p['y'][i], p['y'][j] = p['y'][j], p['y'][i]
        self.red('ATA-207', drawn('means', swap), 'means.points')
        self.red('ATA-207', drawn('box', lambda d: d.__setitem__('x_levels', ['Same', 'Same', 'Other'])), 'box.points', 'box.summary')

        def pooled(raw):   # the data file flexplot read with codes 1 and 2 under ONE label
            rows = list(csv.DictReader(io.StringIO((raw / 'flex_data_means.csv').read_text(encoding='utf-8'))))
            labels = sorted({r['sx_x'] for r in rows}); a, b = [x for x in labels if x.startswith('Same')][:2]
            buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=['sx_y', 'sx_x'], lineterminator='\n'); w.writeheader()
            w.writerows({**r, 'sx_x': a if r['sx_x'] == b else r['sx_x']} for r in rows)
            (raw / 'flex_data_means.csv').write_bytes(buf.getvalue().encode())
        self.red('ATA-207', pooled, 'data.means', 'identity')
        self.red('ATA-207', lambda raw: (raw / 'flex_data_hist.csv').write_bytes((raw / 'flex_data_hist.csv').read_bytes() + b'4.0\n'), 'data.hist', 'identity')
        self.red('ATA-207', drawn('hist', lambda d: d.__setitem__('payload', '0' * 64)), 'identity')
        self.red('ATA-207', lambda raw: self.jedit(raw / 'render.json', lambda r: r['means'].__setitem__('app_verify_flexplot', ['x'])), 'app_verify')
        self.red('ATA-207', lambda raw: self.jedit(raw / 'render.json', lambda r: r['box'].__setitem__('choice', {'refused': True, 'message': 'x'})), 'choice.box')
        self.red('ATA-207', lambda raw: self.jedit(raw / 'render.json', lambda r: r['available'].__setitem__('flexplot', '0.26.0')), 'available')
        self.red('ATA-207', lambda raw: self.jedit(raw / 'render.json', lambda r: r['hist']['versions'].__setitem__('flexplot', '0.26.0')), 'runtime')
        self.red('ATA-207', lambda raw: self.jedit(raw / 'render.json', lambda r: r['hist']['versions']['packages'].__setitem__('ggplot2', '4.0.3')), 'runtime')
        self.red('ATA-207', lambda raw: (raw / 'render_flexplot_box/figure.png').write_bytes(b'not a png'), 'figure')
        # the accepted Alpha.2 lock has no flexplot: under that rule the drawings cannot pass (the reason for the new rule)
        self.red('ATA-207', None, 'runtime', rule=runtime.RULE_ACCEPTED)
        self.red('ATA-207', None, 'runtime', rule=None)

    def test_208_negative_controls(self):
        def sm(fn):
            return lambda raw: self.jedit(raw / 'drawn_flexplot_scatter.json', lambda d: fn(next(L for L in d['flex_layers'] if L['stat'] == 'StatSmooth')['data']))
        self.red('ATA-208', sm(lambda s: s['y'].__setitem__(5, s['y'][5] * (1 + 1e-6))), 'scatter.line')
        self.red('ATA-208', sm(lambda s: s['ymin'].__setitem__(0, s['ymin'][0] - 1e-6)), 'scatter.line')
        self.red('ATA-208', lambda raw: self.jedit(raw / 'drawn_flexplot_scatter.json', lambda d: next(L for L in d['flex_layers'] if L['stat'] == 'StatIdentity')['data']['y'].__setitem__(0, 0.0)), 'scatter.points')
        self.red('ATA-208', lambda raw: (raw / 'flex_data_scatter.csv').write_bytes((raw / 'flex_data_scatter.csv').read_bytes().replace(b'9.169', b'9.170', 1)), 'data.scatter', 'identity')

        def fit(t, fn):
            return lambda raw: self.jedit(raw / 'render.json', lambda r: fn(r['fitted'][t][0]))
        self.red('ATA-208', fit('fitted_line_band', lambda x: x.update(refused=False)), 'fitted.line_band', 'fitted.every_class')
        self.red('ATA-208', fit('fitted_forest', lambda x: x.update(message='flexplot cannot draw this plot: flexplot is not offered for fitted results (fitted_forest): other reason')), 'fitted.every_class')
        self.red('ATA-208', fit('fitted_scatter', lambda x: x.update(ggplot2='refused: x')), 'fitted.ggplot2_control')
        self.red('ATA-208', lambda raw: self.jedit(raw / 'render.json', lambda r: r['fitted'].__setitem__('fitted_unknown', [{'refused': True, 'message': 'x', 'ggplot2': 'ggplot2'}])), 'fitted.every_class')
        self.red('ATA-208', lambda raw: self.jedit(raw / 'render.json', lambda r: r['other_version'].update(refused=False)), 'other_version')
        self.red('ATA-208', lambda raw: self.jedit(raw / 'result.json', lambda r: r['engine']['packages'].__setitem__('stats', '4.6.1')), 'runtime')
        s, v = self.score('ATA-208', lambda raw: self.jedit(raw / 'render.json', lambda r: r.pop('fitted')))
        self.assertEqual((s['status'], v['ATA-208.fitted.line_band']), ('INCOMPLETE', 'MISSING'))

    def test_209_negative_controls(self):
        def b(k, fn):
            return lambda raw: self.jedit(raw / 'binding.json', lambda x: fn(x[k]))
        verified = {'status': 'verified', 'ok': True, 'problems': [], 'checked': ['a', 'b', 'c', 'd', 'e']}
        for k in ('missing_script_hash', 'missing_script_hash_with_binding', 'absent_script_hash', 'empty_script_hash',
                  'changed_script', 'changed_script_hash', 'incomplete_binding'):
            self.red('ATA-209', b(k, lambda v: (v.clear(), v.update(verified))), k)   # the old, wrong verdict
        self.red('ATA-209', b('missing_script_hash', lambda v: v.update(status='unverifiable', ok=False, problems=['something unrelated'])), 'missing_script_hash')
        self.red('ATA-209', b('changed_script', lambda v: v.update(status='unverifiable', ok=False)), 'changed_script')
        self.red('ATA-209', b('verified', lambda v: v.update(checked=v['checked'][:4])), 'verified')
        self.red('ATA-209', b('studio_missing_script', lambda v: v.update(refused=False)), 'studio_refuses')
        self.red('ATA-209', b('missing_script_loads', lambda v: v.update(status='verified')), 'result_still_loads')
        self.red('ATA-209', b('binding', lambda v: v.update(n_used=39)), 'binding_record')
        s, v = self.score('ATA-209', lambda raw: (raw / 'binding.json').unlink())
        self.assertEqual((s['status'], v['ATA-209.verified']), ('INCOMPLETE', 'MISSING'))

    def test_interrupted_worker_is_never_a_pass(self):
        """A worker killed at the time limit (even after writing COMPLETED and its evidence) fails the case; a process
        record that disagrees with the status file, or none at all, is invalid evidence."""
        for c in x16.IDS:
            type(self).n += 1
            run = self.tmp / f'k{self.n}'; d = run / 'cases' / c
            shutil.copytree(self.base / 'cases' / c, d); shutil.copy(self.base / 'run_manifest.json', run / 'run_manifest.json')
            (d / 'process.json').unlink()
            A.mark_killed(d / 'raw/worker_status.json', 'timeout after 5 s'); A.record_process(d, {}, 'worker', None, True, 'timeout after 5 s')
            with self.assertRaisesRegex(ValueError, 'worker timeout') as e:
                x16.evaluate(c, d, self.cases[c], self.refs, None, str(CAND))
            self.assertEqual(A.failed_status(e.exception, d, 'raw/result.json'), 'FAIL' if c != 'ATA-207' else 'BLOCKED')
            (d / 'process.json').write_text(json.dumps({'worker': {'exit_code': 0, 'killed': False, 'reason': None}}), encoding='utf-8')
            with self.assertRaises(A.ProcessEvidenceError):
                x16.evaluate(c, d, self.cases[c], self.refs, None, str(CAND))
            (d / 'process.json').unlink()
            with self.assertRaises(A.ProcessEvidenceError):
                x16.evaluate(c, d, self.cases[c], self.refs, None, str(CAND))

    def test_environment_requirements(self):
        for c, mutate, msg in (
                ('ATA-207', lambda raw: self.jedit(raw / 'environment.json', lambda e: e.__setitem__('app_version', '1.4.0-alpha.5')), 'application version mismatch'),
                ('ATA-208', lambda raw: (raw.parent / 'input.csv').write_bytes(b'x'), 'fixture identity mismatch'),
                ('ATA-207', lambda raw: self.jedit(raw / 'configuration.json', lambda e: e['payloads']['hist'].__setitem__('bins', 5)), 'configuration field payloads'),
                ('ATA-208', lambda raw: self.jedit(raw / 'configuration.json', lambda e: e.__setitem__('other_flexplot', '0.27.0')), 'configuration field other_flexplot'),
                ('ATA-209', lambda raw: self.jedit(raw / 'environment.json', lambda e: e.__setitem__('worker_script_sha256', '0' * 64)), 'R worker script'),
                ('ATA-209', lambda raw: self.jedit(raw / 'worker_status.json', lambda e: e.__setitem__('status', 'ERROR')), 'worker incomplete')):
            with self.assertRaisesRegex(ValueError, msg):
                self.score(c, mutate)


EVID = os.environ.get('ATA_EVIDENCE_ZIP')


def _current(z):
    try:
        return json.loads(zipfile.ZipFile(z).read('run_manifest.json')).get('adapter') == A.ADAPTER_VERSION
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        return False


def _rezip(folder, dest):
    """Re-pack an extracted archive with a recomputed RESULT_SHA256SUMS.txt (what someone editing the evidence would do)."""
    (folder / 'RESULT_SHA256SUMS.txt').unlink(missing_ok=True)
    A.manifest(folder)
    with zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(p for p in folder.rglob('*') if p.is_file()):
            z.write(f, f.relative_to(folder).as_posix())
    return dest


@unittest.skipUnless(EVID and FIXT and _current(EVID), 'ATA_EVIDENCE_ZIP (a 0.6.0 source pilot with --gui) / ATA_FIXTURES_ZIP not set')
class CurrentArchive16(unittest.TestCase):
    """A fresh adapter-0.6.0 pilot archive (candidate runtime, A1 + A3): strict replay, runtime-rule fields, A3 negative controls."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='ata_x16a_'))
        with zipfile.ZipFile(EVID) as z:
            z.extractall(cls.tmp / 'run')
        cls.refs = {**__import__('controller.contract', fromlist=['x']).load_references(Path(FIXT)), **x14.load_references(Path(FIXT)), **x15.load_references()}
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_strict_replay(self):
        out = review.audit(Path(EVID), Path(FIXT))
        self.assertEqual((out['mode'], out['consistent_with_claimed_summary'], out['runtime_rule']), ('STRICT_REPLAY', True, runtime.RULE_CURRENT))   # adapter 0.10.0: the current rule
        self.assertEqual([c['case_id'] for c in out['cases']], A.PLANNED)   # adapter 0.10.0: the current plan
        self.assertEqual(sum('gui' in c for c in out['cases']), 22 + len(A.GUI_2XX))
        st = {c['case_id']: (c['status'], (c.get('gui') or {}).get('status')) for c in out['cases']}
        self.assertTrue(all(v[0] in ('CONTRACT_PASS', 'REFUSAL_PASS') for k, v in st.items() if k != 'ATA-209'), st)
        self.assertTrue(all(v[1] in (None, 'GUI_PASS') for k, v in st.items() if k != 'ATA-209'), st)

    def test_runtime_rule_fields(self):
        _c, _i, inv_pin, _a, add_pin = runtime.rule_files(runtime.RULE_CURRENT)
        m = json.loads((self.tmp / 'run/run_manifest.json').read_text(encoding='utf-8'))
        self.assertEqual((m['runtime_rule'], m['runtime_inventory_sha256'], m['approved_additions_sha256'], m['runtime_files_verified']),
                         (runtime.RULE_CURRENT, inv_pin, add_pin, len(runtime.inventory(runtime.RULE_CURRENT)['files'])))   # adapter 0.10.0: the current rule and its pins
        for k, v, msg in (('runtime_inventory_sha256', '0' * 64, 'another candidate inventory'), ('runtime_rule', 'NO_CHECK', 'unknown runtime rule'),
                          ('runtime_files_verified', 0, 'no verified runtime files'), ('approved_additions_sha256', None, 'another candidate inventory')):
            type(self).n += 1
            run = self.tmp / f'm{self.n}'; shutil.copytree(self.tmp / 'run', run)
            m2 = dict(m); m2[k] = v; (run / 'run_manifest.json').write_text(json.dumps(m2), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, msg):
                review.audit(_rezip(run, self.tmp / f'm{self.n}.zip'), Path(FIXT))
        run = self.tmp / 'mdel'; shutil.copytree(self.tmp / 'run', run)
        m2 = dict(m); m2.pop('runtime_rule'); (run / 'run_manifest.json').write_text(json.dumps(m2), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'run manifest fields differ'):
            review.audit(_rezip(run, self.tmp / 'mdel.zip'), Path(FIXT))

    def gui(self, c, mutate=None):
        type(self).n += 1
        run = self.tmp / f'g{self.n}'; d = run / 'cases' / c
        shutil.copytree(self.tmp / 'run/cases' / c, d); shutil.copy(self.tmp / 'run/run_manifest.json', run / 'run_manifest.json')
        (d / 'gui_checks.json').unlink(missing_ok=True)
        if mutate:
            mutate(d / 'gui')
        s = A.evaluate_gui(c, d, self.refs, None, None)   # the adapter's dispatcher: x16gui, x17gui (ATA-210), x18gui (ATA-215)
        return s, {r['check_id']: r['verdict'] for r in json.loads((d / 'gui_checks.json').read_text(encoding='utf-8'))}

    def red(self, c, mutate, *checks):
        s, v = self.gui(c, mutate)
        self.assertEqual(s['status'], 'FAIL', (c, checks))
        for k in checks:
            self.assertEqual(v[f'{c}.gui.{k}'], 'FAIL', (c, k, {x: y for x, y in v.items() if y != 'PASS'}))

    @staticmethod
    def jedit(f, fn):
        d = json.loads(f.read_text(encoding='utf-8')); fn(d); f.write_text(json.dumps(d), encoding='utf-8')

    def rec(self, fn):
        return lambda g: self.jedit(g / 'gui_2xx.json', fn)

    def test_gui_negative_controls(self):
        def cell(m, row, col, val):
            def f(r):
                run = r['screening'][m]; run['table'][row][run['table_header'].index(col)] = val
            return f
        self.red('ATA-201', self.rec(cell('BH', 0, 'p', '0.0125')), 'display')
        self.red('ATA-201', self.rec(cell('holm', 3, 'Adjusted p', '0.0300')), 'display')
        self.red('ATA-201', self.rec(lambda r: r['screening']['BY']['result']['values']['screening']['family'].__setitem__('id', 'fam-v2-' + '0' * 20)), 'family_id', 'parity')
        self.red('ATA-201', self.rec(lambda r: r['screening']['BH']['result']['values']['screening']['hypotheses'][0].__setitem__(
            'p_adj', r['screening']['BH']['result']['values']['screening']['hypotheses'][0]['p_adj'] * (1 + 1e-11))), 'arith', 'parity')
        self.red('ATA-201', self.rec(lambda r: r['screening']['bonferroni']['form'].__setitem__('references', {})), 'form')
        self.red('ATA-202', self.rec(lambda r: r['assistant'][2]['open_buttons'][0].__setitem__('key', 'wilcoxon_paired')), 'path.P03_ordinal_paired_two', 'no_signed_rank', 'parity')
        self.red('ATA-202', self.rec(lambda r: r['assistant'][0].__setitem__('status_heading', '<b>Recommendation</b>')), 'path.P01_survey_paired')

        def drawn_means(g):
            self.jedit(g / 'drawn_ggplot2_means.json', lambda d: next(x for x in d['geoms'] if x['layer'] == 'means' and x['part'] == 'main')['data']['y'].__setitem__(0, 0.0))
        self.red('ATA-203', drawn_means, 'drawn.ggplot2.means')
        self.red('ATA-203', self.rec(lambda r: r['draws'][1].__setitem__('caption', r['draws'][1]['caption'] + '  ⚠ CHECK FAILED: x')), 'display')
        self.red('ATA-204', lambda g: self.jedit(g / 'drawn_base_band.json', lambda d: next(x for x in d['recorded'] if x['layer'] == 'band')['ymin'].__setitem__(3, 0.0)), 'drawn.base')
        self.red('ATA-205', self.rec(lambda r: r['draws'][1].update(drawn=True, status='Drawn. Payload x')), 'studio_refuses')
        self.red('ATA-207', lambda g: self.jedit(g / 'drawn_flexplot_hist.json', lambda d: next(L for L in d['flex_layers'] if L['stat'] == 'StatBin')['data']['count'].__setitem__(0, 9)), 'hist.bins')
        self.red('ATA-207', lambda g: (g / 'flex_data_box.csv').write_bytes(b'sx_y,sx_x\n1,Same\n'), 'data.box', 'identity')

        def enable(r):
            r['fitted_panels']['fitted_line_band'][0]['flexplot']['enabled'] = True
        self.red('ATA-208', self.rec(enable), 'fitted.line_band', 'fitted.every_class')
        self.red('ATA-208', self.rec(lambda r: r['fitted_panels']['fitted_forest'][0]['ggplot2'].__setitem__('enabled', False)), 'fitted.ggplot2_control')
        for c, mutate, msg in (('ATA-203', lambda g: self.jedit(g / 'gui_environment.json', lambda e: e.__setitem__('app_version', '1.4.0-alpha.5')), 'application version mismatch'),
                               ('ATA-207', lambda g: self.jedit(g / 'gui_environment.json', lambda e: e.__setitem__('settings_file', 'HKCU')), 'isolated settings'),
                               ('ATA-202', lambda g: self.jedit(g / 'gui_2xx.json', lambda e: e.__setitem__('case', 'ATA-201')), 'another case'),
                               ('ATA-201', lambda g: self.jedit(g / 'gui_status.json', lambda e: e.__setitem__('status', 'ERROR')), 'GUI worker incomplete')):
            with self.assertRaisesRegex(ValueError, msg):
                self.gui(c, mutate)

    def test_gui_cases_pass(self):
        # BETA1-ATA-02: every A3 route of the current plan (adapter.GUI_2XX: the 1.6.0 routes, ATA-210 (x17gui), ATA-215
        # (x18gui)) is scored by its own evaluator through the adapter's dispatcher (x16gui.EVALUATORS ends at ATA-209)
        self.assertEqual(set(A.GUI_2XX) - set(x16gui.IDS), {'ATA-210', 'ATA-215'})
        for c in A.GUI_2XX:
            s, v = self.gui(c)
            self.assertEqual(s['status'], 'GUI_PASS', (c, {k: x for k, x in v.items() if x != 'PASS'}))
            self.assertEqual(s['contract']['checks'], len(v), c)
            self.assertTrue(v and all(x == 'PASS' for x in v.values()), c)


KILLED = os.environ.get('ATA_KILLED_SOURCE_ZIP')


def _adapter_of(z):
    try:
        return json.loads(zipfile.ZipFile(z).read('run_manifest.json')).get('adapter')
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        return None


@unittest.skipUnless(KILLED and FIXT, 'ATA_KILLED_SOURCE_ZIP (a genuine adapter-0.6.0 candidate-source pilot with killed workers, pinned in review.LEGACY_ARCHIVES) / ATA_FIXTURES_ZIP not set')
class InterruptedRun16(unittest.TestCase):
    """The historical 0.6.0 source-pilot interruption contract (Beta.2, directive section 5): a GENUINE adapter-0.6.0
    candidate-source run whose workers the 0.6.0 controller (pinned commit, controller digest 875d93c6) killed at a short
    --timeout, pinned by SHA-256 in review.LEGACY_ARCHIVES. Its --legacy replay is CONSISTENT and never all-pass; every
    killed case is FAIL / BLOCKED with 'worker timeout' and its GUI never started; erasing the kill from the evidence
    cannot make a pass (checked behind the pin, so the semantic safeguard is reached, not the pin check). The current
    adapter's interruption contract is test_process_records.CurrentInterrupted / test_xver.KilledCurrent."""
    def test_killed_run_replays_and_never_passes(self):
        self.assertEqual(_adapter_of(KILLED), '0.6.0')
        self.assertIn(A.sha(Path(KILLED)), review.LEGACY_ARCHIVES)
        out = review.audit(Path(KILLED), Path(FIXT), legacy=True)
        self.assertEqual((out['mode'], out['archive_adapter'], out['archive_contract']), ('LEGACY_STRICT_REPLAY', '0.6.0', x16.VERSION))
        self.assertEqual((out['consistent_with_claimed_summary'], out['all_cases_pass']), (True, False))
        killed = 0
        with zipfile.ZipFile(KILLED) as z:
            self.assertLessEqual(json.loads(z.read('run_manifest.json'))['timeout_seconds'], 30)
            for x in out['cases']:
                pr = json.loads(z.read(f"cases/{x['case_id']}/process.json"))
                if pr['worker']['killed']:
                    killed += 1
                    self.assertIn(x['status'], ('FAIL', 'BLOCKED'), x)
                    self.assertEqual(x['detail'], 'worker timeout')
                    self.assertEqual(json.loads(z.read(f"cases/{x['case_id']}/raw/worker_status.json"))['status'], 'KILLED_BY_CONTROLLER')
                    self.assertNotIn('gui', pr); self.assertNotIn('gui', x)
        self.assertGreaterEqual(killed, len(x16.IDS))
        with self.assertRaisesRegex(ValueError, 'use --legacy'):       # never current evidence
            review.audit(Path(KILLED), Path(FIXT))

    def test_erasing_the_kill_is_not_a_pass(self):
        from unittest import mock
        tmp = Path(tempfile.mkdtemp(prefix='ata_x16k_'))
        try:
            with zipfile.ZipFile(KILLED) as z:
                z.extractall(tmp / 'run')
            erased = []
            for c in json.loads((tmp / 'run/run_manifest.json').read_text(encoding='utf-8'))['planned']:
                d = tmp / 'run/cases' / c
                pr = json.loads((d / 'process.json').read_text(encoding='utf-8'))
                if pr['worker']['killed']:
                    pr['worker'] = {'exit_code': 0, 'killed': False, 'reason': None}
                    (d / 'process.json').write_text(json.dumps(pr), encoding='utf-8')
                    st = json.loads((d / 'raw/worker_status.json').read_text(encoding='utf-8'))
                    (d / 'raw/worker_status.json').write_text(json.dumps(st['worker_reported'] or {'status': 'COMPLETED'}), encoding='utf-8')
                    erased.append(c)
            self.assertTrue(erased)
            z = _rezip(tmp / 'run', tmp / 'e.zip')
            with self.assertRaisesRegex(ValueError, 'only the pinned historical archives'):   # the pin refuses the copy first
                review.audit(z, Path(FIXT), legacy=True)
            with mock.patch.dict(review.LEGACY_ARCHIVES, {A.sha(z): 'test copy'}):           # behind the pin: the semantic safeguard
                out = review.audit(z, Path(FIXT), legacy=True)
            self.assertIs(out['all_cases_pass'], False)
            self.assertIs(out['consistent_with_claimed_summary'], False)
            for x in out['cases']:
                if x['case_id'] in erased:   # the recomputed outcome is kept and flagged; the claim never verifies
                    self.assertIn('claimed result not verified', x.get('detail', ''), x)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipUnless(LEG50 and FIXT, 'ATA_LEGACY50_ZIPS / ATA_FIXTURES_ZIP not set')
class Legacy050Replay(unittest.TestCase):
    """The Alpha.5 adapter 0.5.0 evidence still replays under its own rules (--legacy, CONSISTENT, its own outcome); a strict
    (current) replay rejects it as written by another adapter."""
    def test_legacy_replay(self):
        for z in LEG50:
            out = review.audit(Path(z), Path(FIXT), legacy=True)
            self.assertEqual((out['mode'], out['archive_adapter'], out['archive_contract'], out['consistent_with_claimed_summary'], out['all_cases_pass']),
                             ('LEGACY_STRICT_REPLAY', '0.5.0', 'ATA-CONTRACT-1.5.0', True, True), z)
            self.assertEqual(len(out['cases']), 30)
            with self.assertRaisesRegex(ValueError, 'archive written by adapter 0.5.0'):
                review.audit(Path(z), Path(FIXT))


if __name__ == '__main__':
    unittest.main()
