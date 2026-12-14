"""Adapter 0.10.1 (v1.5.1, corrective release): ATA-CONTRACT-1.9.0 unchanged (every contract file, row, tolerance, case map,
reference and scorer of adapter 0.10.0 byte-identical); candidate-source / frozen QA runs expect the v1.5.1 candidate
(1.5.1); adapter 0.10.0 archives (v1.5.0 release 241076d) replay with --legacy under their historical rule (1.5.0, runtime
CANDIDATE_INVENTORY_1.5.0, which stays current: v1.5.1 changes no R package).

Pure part (always): versions and the application-version table, the 1.9.0 contract files and the inherited scorers
unchanged, the 0.10.0 legacy declaration (archives, digest, manifest fields), the A3 plan, run-manifest fields, kit texts.
Evidence part (ATA_LEGACY100_ZIPS = the pinned v1.5.0 0.10.0 archives, ATA_FIXTURES_ZIP): LEGACY_STRICT_REPLAY CONSISTENT
(source / frozen: all pass; killed: its recorded failures), refused as current evidence.
"""
import hashlib, json, os, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller import adapter as A, review, runtime, x14, x19  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG100 = [p for p in os.environ.get('ATA_LEGACY100_ZIPS', '').split(os.pathsep) if p]
PYTHONS = [p for p in os.environ.get('ATA_XVER_PYTHONS', '').split(os.pathsep) if p] or [sys.executable]
DIGEST_0100 = '0e5d134ca7e2e08d307a077cb5aca6c9fc28019219c3ab0bfa18904a9a9d4851'     # the v1.5.0 ATA Pilot Kit controller
ARCHIVES_0100 = {'bb7cd42b6e519b798326fe746df96044b51acfe8147fcfa6fab02e3e15cc5cc4': ('ATA_Pilot_20261213_135828_b406ebb0.zip', 'source'),
                 '8931e665d4cfc508387afddc4ef9fade2b390bc6a6469934f73205a63a2a2949': ('ATA_Pilot_20261213_140409_8fbc0cae.zip', 'frozen'),
                 '9c82a5a36aec5cf3b4eb91f8e1e3b4e3e56bc7a83a11f32d3ce408591b0e9b24': ('ATA_Pilot_20261213_141027_42fa3c2b.zip', 'killed')}
# LF-normalised SHA-256 (first 16 hex) of every scorer / contract module that 0.10.1 must not change (as in 0.10.0)
SCORERS = ('contract.py', 'display.py', 'x14.py', 'x15.py', 'x16.py', 'x16gui.py', 'x17.py', 'x17gui.py', 'x18.py', 'x18gui.py', 'x19.py')


def _ctl(name):
    return hashlib.sha256((ROOT / 'controller' / name).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


class Pure0101(unittest.TestCase):
    def test_versions(self):
        self.assertEqual((A.ADAPTER_VERSION, x19.VERSION, review.CONTRACT_VERSION), ('0.10.1', 'ATA-CONTRACT-1.9.0', 'ATA-CONTRACT-1.9.0'))
        self.assertEqual(A.CANDIDATE_APP_VERSION, '1.5.1')
        self.assertEqual(A.CANDIDATE_RULE, {'0.4.4': '1.4.0-alpha.3', '0.4.5': '1.4.0-alpha.3', '0.5.0': '1.4.0-alpha.5',
                                            '0.6.0': '1.4.0-alpha.6', '0.7.0': '1.4.0-alpha.7', '0.8.0': '1.4.0-beta.1', '0.9.0': '1.4.0',
                                            '0.10.0': '1.5.0', '0.10.1': '1.5.1'})
        self.assertEqual(A.PLANNED, A.IDS_19); self.assertEqual((len(A.IDS), len(A.PLANNED)), (39, 43))   # same 43 cases
        self.assertEqual(review._M0101, review._M0100)                                    # same run-manifest fields

    def test_contract_and_runtime_unchanged(self):
        # the 1.9.0 contract and case map, and the current runtime rule with its pins (no R package changed in v1.5.1)
        self.assertEqual((runtime.RULE_CURRENT, runtime.INVENTORY_PIN_150, runtime.ADDITIONS_PIN_150, runtime.INVENTORY_BOUND_150),
                         ('CANDIDATE_INVENTORY_1.5.0', '51e78a3991b27e45f711e49cedd2cbd8b0794368a0e8a398c3650521a9006e66',
                          '757d5909f360dfb07e01a212038e8abf90d2384212adfbf65fda27a08d32b936', True))
        # the x19 worker stays the application's seam module byte for byte
        app = ROOT.parents[1] / 'src/statexplore/ata_pilot_x19.py'
        if app.is_file():
            self.assertEqual(app.read_bytes(), (ROOT / 'worker/pilot_worker_x19.py').read_bytes())
        for f in SCORERS:
            self.assertTrue((ROOT / 'controller' / f).is_file(), f)

    def test_scorers_identical_to_the_0100_controller(self):
        # every controller module except adapter.py / review.py / runtime.py (version rule and comments only) is the 0.10.0
        # file unchanged (LF-normalised SHA-256 prefixes computed on the 0.10.0 tree, v1.5.0 records + v1.5.1 workstreams)
        self.assertEqual({f: _ctl(f)[:16] for f in SCORERS}, SCORER_PINS)

    def test_legacy_0100_declared(self):
        L = review.LEGACY['0.10.0']
        self.assertEqual((L['contract'], L['controller_digest'], L['manifest_keys'], L['process_records']),
                         (x19.VERSION, DIGEST_0100, review._M0100, True))
        self.assertEqual({h for h, v in review.LEGACY_ARCHIVES.items() if v.endswith('(0.10.0)')}, set(ARCHIVES_0100))
        for h, (name, _kind) in ARCHIVES_0100.items():
            self.assertIn(name[:-4], review.LEGACY_ARCHIVES[h])
        self.assertNotEqual(A.controller_digest(), DIGEST_0100)       # 0.10.1 is other controller code (version rule)
        self.assertNotIn(A.ADAPTER_VERSION, review.LEGACY)

    def test_expected_version_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ver, mode, want in (('0.10.1', 'SOURCE_CANDIDATE_UNACCEPTED', '1.5.1'), ('0.10.1', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.5.1'),
                                    ('0.10.1', 'SOURCE_REAL_R_PILOT_NOT_PORTABLE', '1.4.0-alpha.2'),
                                    ('0.10.0', 'SOURCE_CANDIDATE_UNACCEPTED', '1.5.0'), ('0.10.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.5.0')):
                run = Path(tmp) / ver / mode; d = run / 'cases' / 'ATA-216'; d.mkdir(parents=True)
                (run / 'run_manifest.json').write_text(json.dumps({'adapter': ver, 'mode': mode}), encoding='utf-8')
                self.assertEqual(A.expected_app_version(d), want, (ver, mode))
                # A4-L01: a tree that still reports 1.5.0 is refused as the 1.5.1 candidate (and vice versa)
                for wrong in {'1.4.0-alpha.2', '1.4.0', '1.5.0', '1.5.1', '1.5.1 ', '1.5.1-beta.1', '1.5.10'} - {want}:
                    with self.assertRaisesRegex(ValueError, 'application version mismatch'):
                        x14._env_checks(A, d, {'app_version': wrong, 'frozen': False}, None, None)

    def test_gui_plan(self):
        self.assertEqual(A.GUI_2XX, A.GUI_2XX_19)
        for c in A.PLANNED:
            self.assertEqual(A.gui_planned(c), A.gui_planned(c, '0.10.0'), c)       # 0.10.1 plans what 0.10.0 planned
        self.assertEqual(len([c for c in A.PLANNED if A.gui_planned(c, '0.10.0')]), 32)
        self.assertEqual(len([c for c in A.PLANNED if A.gui_planned(c)]), 32)

    def test_kit_texts(self):
        ps1 = (ROOT / 'launcher/Run_ATA_Pilot.ps1').read_text(encoding='utf-8')
        self.assertIn("'--candidate-runtime'", ps1); self.assertIn("$qaZip = 'StatExplore-1.5.1-portable'", ps1)
        kit = (ROOT / 'launcher/README_KIT.txt').read_text(encoding='utf-8')
        self.assertIn('Application Testing Adapter v0.10.1, ATA-CONTRACT-1.9.0', kit); self.assertIn('43 cases', kit)
        self.assertIn('StatExplore-1.5.1-portable.zip', kit); self.assertIn('StatExplore-1.5.1-ATA-Pilot-Kit.zip', kit)
        self.assertNotIn('StatExplore-1.5.0-portable.zip', kit)
        bk = (ROOT / 'launcher/build_kit.py').read_text(encoding='utf-8')
        self.assertIn("KIT = 'StatExplore-1.5.1-ATA-Pilot-Kit'", bk); self.assertIn('if not runtime.INVENTORY_BOUND_150:', bk)
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        self.assertIn('v0.10.1', readme.splitlines()[0])
        self.assertIn('# StatExplore Application Testing Adapter v0.10.0', readme)          # the 0.10.0 section is kept


SCORER_PINS = {'contract.py': 'e8c85692341346ea', 'display.py': '341e9e1b22fd334b', 'x14.py': '2d13a907c3b070fd',
               'x15.py': '7ddbcf02d399f35d', 'x16.py': '70820e61e0ba0a44', 'x16gui.py': 'a371b9a91e7d8abe',
               'x17.py': '0ab8528ab5c90e64', 'x17gui.py': 'b2008b75e3573be6', 'x18.py': 'b692c7f8592744a9',
               'x18gui.py': '62162953ae469152', 'x19.py': '3506d32999ad8050'}


def _pins(z):
    m = json.loads(zipfile.ZipFile(z).read('run_manifest.json'))
    return [] if m['mode'].startswith('SOURCE_') else ['--worker-sha', m['worker_sha256'], '--worker-tree-sha', m['worker_tree_sha256']]


@unittest.skipUnless(LEG100 and FIXT, 'ATA_LEGACY100_ZIPS (the pinned v1.5.0 0.10.0 archives) / ATA_FIXTURES_ZIP not set')
class Legacy0100(unittest.TestCase):
    def test_0100_archives_replay_with_legacy(self):
        from test_xver import review as spawn
        for z in LEG100:
            kind = ARCHIVES_0100[A.sha(Path(z))][1]
            for py in PYTHONS:
                rc, out, text, ver = spawn(z, '--legacy', python=py, pins=_pins(z))
                self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
                self.assertEqual((out['mode'], out['archive_adapter'], out['archive_contract'], out['runtime_rule']),
                                 ('LEGACY_STRICT_REPLAY', '0.10.0', x19.VERSION, runtime.RULE_CURRENT))
                self.assertIs(out['consistent_with_claimed_summary'], True)
                if kind == 'killed':                                                 # its genuine, recorded failures
                    self.assertIs(out['all_cases_pass'], False)
                else:
                    self.assertIs(out['all_cases_pass'], True)
                    self.assertEqual(out['a1_status_counts'], {'CONTRACT_PASS': 41, 'REFUSAL_PASS': 2})
                    self.assertEqual(out['a3_status_counts'], {'GUI_PASS': 32})
            rc, out, text, ver = spawn(z, python=PYTHONS[-1], pins=_pins(z))          # never current evidence
            self.assertEqual(rc, 1, text[-400:]); self.assertIn('use --legacy', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
