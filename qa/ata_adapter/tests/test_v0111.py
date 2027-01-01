"""Adapter 0.11.1 (v1.6.1, corrective release): ATA-CONTRACT-1.10.0 unchanged (every contract file, row, tolerance, case map,
check table, reference and scorer of adapter 0.11.0 byte-identical); candidate-source / frozen QA runs expect the v1.6.1
candidate (1.6.1); adapter 0.11.0 archives (v1.6.0 release 3b4309b) replay with --legacy under their historical rule (1.6.0,
runtime CANDIDATE_INVENTORY_1.6.0, which stays current: v1.6.1 changes no R package).

Pure part (always): versions and the application-version table, the 1.10.0 contract files and the inherited scorers
unchanged, the 0.11.0 legacy declaration (archives, digest, manifest fields), the A3 plan, run-manifest fields, kit texts.
Evidence part (ATA_LEGACY110_ZIPS = the pinned v1.6.0 0.11.0 archives, ATA_FIXTURES_ZIP): LEGACY_STRICT_REPLAY CONSISTENT
(source / frozen: all pass; killed: its recorded failures), refused as current evidence.
"""
import hashlib, json, os, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller import adapter as A, review, runtime, x14, x20  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG110 = [p for p in os.environ.get('ATA_LEGACY110_ZIPS', '').split(os.pathsep) if p]
PYTHONS = [p for p in os.environ.get('ATA_XVER_PYTHONS', '').split(os.pathsep) if p] or [sys.executable]
DIGEST_0110 = 'd4fda1f6073061ae4281ba5eda3b785761ed642460136db4ad3213cbb56c5656'     # the v1.6.0 ATA Pilot Kit controller
ARCHIVES_0110 = {'1a76162767c052c0ccd89c4473d4d23a0f430d2fc4be1dafc95472b9a24564e3': ('ATA_Pilot_20261215_215156_4bafcc09.zip', 'source'),
                 '35db75152e094a710672768fcabc32fab4e5e36b830f626888cbce6d0f78a40a': ('ATA_Pilot_20261215_215748_07e5253f.zip', 'frozen'),
                 '1ea4e058215a30a52a3443029fe37f5c49d6d2783538bf61c1538dfbf91087f1': ('ATA_Pilot_20261215_220755_bec3f429.zip', 'killed')}
# LF-normalised SHA-256 (first 16 hex) of every scorer / contract module that 0.11.1 must not change (computed on the
# v1.6.0 release tree 3b4309b)
SCORER_PINS = {'contract.py': 'e8c85692341346ea', 'display.py': '341e9e1b22fd334b', 'x14.py': '2d13a907c3b070fd',
               'x15.py': '7ddbcf02d399f35d', 'x16.py': '70820e61e0ba0a44', 'x16gui.py': 'a371b9a91e7d8abe',
               'x17.py': '0ab8528ab5c90e64', 'x17gui.py': 'b2008b75e3573be6', 'x18.py': 'b692c7f8592744a9',
               'x18gui.py': '62162953ae469152', 'x19.py': '3506d32999ad8050', 'x20.py': '7e1b769ed14f90ec'}
# ATA-CONTRACT-1.10.0 files (LF-normalised SHA-256) as released with v1.6.0 (3b4309b)
CONTRACT_110_PINS = {'contract_x20_sha256': 'a35c83c5292afd687d7944edcf16f966f641d8d3eacd3661415a5f7546bc6ba7',
                     'x20_case_map_sha256': '203722eabe7cb89c93d4fefba1385013032a3ba94eb49dad5e1466b47c780731',
                     'x20_checks_sha256': '273cff91827a7735fd644b9c79afd73f5c29b15b45351584da4a427cb406b45a'}


def _lf(p):
    return hashlib.sha256(Path(p).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


class Pure0111(unittest.TestCase):
    def test_versions(self):
        # adapter 0.11.2 (v1.6.2, test_v0112) moved 0.11.1 to --legacy: its candidate rule (1.6.1), contract (1.10.0), plan (51)
        # and run-manifest fields are kept; the current versions are pinned in test_v0112
        self.assertEqual((x20.VERSION, review.LEGACY['0.11.1']['contract']), ('ATA-CONTRACT-1.10.0',) * 2)   # current contract: test_v0120
        self.assertEqual({k: v for k, v in A.CANDIDATE_RULE.items() if k not in (A.ADAPTER_VERSION, '0.11.2', '0.11.3', '0.12.0', '0.12.1', '0.13.0', '0.13.1')}, {'0.4.4': '1.4.0-alpha.3', '0.4.5': '1.4.0-alpha.3', '0.5.0': '1.4.0-alpha.5',
                                            '0.6.0': '1.4.0-alpha.6', '0.7.0': '1.4.0-alpha.7', '0.8.0': '1.4.0-beta.1', '0.9.0': '1.4.0',
                                            '0.10.0': '1.5.0', '0.10.1': '1.5.1', '0.11.0': '1.6.0', '0.11.1': '1.6.1'})
        self.assertEqual(A.PLANNED[:51], A.IDS_110); self.assertEqual((len(A.IDS_19), len(A.IDS_110)), (43, 51))   # the 51 cases kept (0.12.0: + 6, test_v0120)
        self.assertEqual(review._M0111, review._M0110)                                    # same run-manifest fields

    def test_contract_and_runtime_unchanged(self):
        # the 1.10.0 contract, case map and check table as released with v1.6.0
        self.assertEqual({k: _lf(f) for k, f in x20.FILES.items()}, CONTRACT_110_PINS)
        self.assertEqual((len(x20.load_contract()), len(x20.checks()), x20.PENDING), (50, 113, []))
        # the current runtime rule with its pins (no R package changed in v1.6.1)
        self.assertEqual((runtime.RULE_CANDIDATE_160, runtime.INVENTORY_PIN_160, runtime.ADDITIONS_PIN_160, runtime.INVENTORY_BOUND_160),   # RULE_CURRENT until 0.12.0 (test_v0120)
                         ('CANDIDATE_INVENTORY_1.6.0', 'f1d7f1a15a2b53b3d33a3215bd13c611891c5eca46cefde8f2f38104956a313d',
                          '498ebfa746834794b8d63db3e7e194fc322fab4c958b5420ecaa83fbf4acc07b', True))
        # the x19 / x20 workers stay the application's seam modules byte for byte
        for n in ('x19', 'x20'):
            app = ROOT.parents[1] / f'src/statexplore/ata_pilot_{n}.py'
            if app.is_file():
                self.assertEqual(app.read_bytes(), (ROOT / f'worker/pilot_worker_{n}.py').read_bytes(), n)

    def test_scorers_identical_to_the_0110_controller(self):
        # every controller module except adapter.py / review.py / runtime.py (version rule and comments only) is the 0.11.0
        # file unchanged
        self.assertEqual({f: _lf(ROOT / 'controller' / f)[:16] for f in SCORER_PINS}, SCORER_PINS)

    def test_legacy_0110_declared(self):
        L = review.LEGACY['0.11.0']
        self.assertEqual((L['contract'], L['controller_digest'], L['manifest_keys'], L['process_records']),
                         (x20.VERSION, DIGEST_0110, review._M0110, True))
        self.assertEqual({h for h, v in review.LEGACY_ARCHIVES.items() if v.endswith('(0.11.0)')}, set(ARCHIVES_0110))
        for h, (name, _kind) in ARCHIVES_0110.items():
            self.assertIn(name[:-4], review.LEGACY_ARCHIVES[h])
        self.assertNotEqual(A.controller_digest(), DIGEST_0110)       # 0.11.1 is other controller code
        self.assertNotIn(A.ADAPTER_VERSION, review.LEGACY)

    def test_expected_version_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ver, mode, want in (('0.11.1', 'SOURCE_CANDIDATE_UNACCEPTED', '1.6.1'), ('0.11.1', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.6.1'),
                                    ('0.11.1', 'SOURCE_REAL_R_PILOT_NOT_PORTABLE', '1.4.0-alpha.2'),
                                    ('0.11.0', 'SOURCE_CANDIDATE_UNACCEPTED', '1.6.0'), ('0.11.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.6.0')):
                run = Path(tmp) / ver / mode; d = run / 'cases' / 'ATA-216'; d.mkdir(parents=True)
                (run / 'run_manifest.json').write_text(json.dumps({'adapter': ver, 'mode': mode}), encoding='utf-8')
                self.assertEqual(A.expected_app_version(d), want, (ver, mode))
                # A4-L01: a tree that still reports 1.6.0 is refused as the 1.6.1 candidate (and vice versa)
                for wrong in {'1.4.0-alpha.2', '1.5.1', '1.6.0', '1.6.1', '1.6.1 ', '1.6.1-beta.1', '1.6.10'} - {want}:
                    with self.assertRaisesRegex(ValueError, 'application version mismatch'):
                        x14._env_checks(A, d, {'app_version': wrong, 'frozen': False}, None, None)

    def test_gui_plan(self):
        self.assertEqual(A.GUI_2XX, A.GUI_2XX_110)
        for c in A.IDS_110:
            self.assertEqual(A.gui_planned(c), A.gui_planned(c, '0.11.0'), c)       # 0.11.1 plans what 0.11.0 planned
        self.assertEqual(len([c for c in A.IDS_110 if A.gui_planned(c, '0.11.0')]), 32)
        self.assertEqual(len([c for c in A.IDS_110 if A.gui_planned(c)]), 32)

    def test_kit_texts(self):
        bk = (ROOT / 'launcher/build_kit.py').read_text(encoding='utf-8')
        self.assertIn('if not runtime.INVENTORY_BOUND_', bk)            # 0.12.0: the 1.7.0 guard (test_v0120); adapter 0.11.2: kit name of v1.6.2 (test_v0112)
        ps1 = (ROOT / 'launcher/Run_ATA_Pilot.ps1').read_text(encoding='utf-8')
        self.assertIn("'--candidate-runtime'", ps1)                       # adapter 0.11.2: v1.6.2 portable name (test_v0112)
        kit = (ROOT / 'launcher/README_KIT.txt').read_text(encoding='utf-8')
        self.assertIn('ATA-CONTRACT-1.10.0', kit); self.assertIn('51 cases', kit)       # adapter 0.11.2: v0.11.2 / v1.6.2 texts (test_v0112)
        self.assertIn('159 R packages', kit)
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        self.assertIn('# StatExplore Application Testing Adapter v0.11.1', readme)      # its section is kept (0.11.2 on top)
        self.assertIn('# StatExplore Application Testing Adapter v0.11.0', readme)          # the 0.11.0 section is kept


def _pins(z):
    m = json.loads(zipfile.ZipFile(z).read('run_manifest.json'))
    return [] if m['mode'].startswith('SOURCE_') else ['--worker-sha', m['worker_sha256'], '--worker-tree-sha', m['worker_tree_sha256']]


@unittest.skipUnless(LEG110 and FIXT, 'ATA_LEGACY110_ZIPS (the pinned v1.6.0 0.11.0 archives) / ATA_FIXTURES_ZIP not set')
class Legacy0110(unittest.TestCase):
    def test_0110_archives_replay_with_legacy(self):
        from test_xver import review as spawn
        for z in LEG110:
            kind = ARCHIVES_0110[A.sha(Path(z))][1]
            for py in PYTHONS:
                rc, out, text, ver = spawn(z, '--legacy', python=py, pins=_pins(z))
                self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
                self.assertEqual((out['mode'], out['archive_adapter'], out['archive_contract'], out['runtime_rule']),
                                 ('LEGACY_STRICT_REPLAY', '0.11.0', x20.VERSION, runtime.RULE_CANDIDATE_160))
                self.assertIs(out['consistent_with_claimed_summary'], True)
                if kind == 'killed':                                                 # its genuine, recorded failures
                    self.assertIs(out['all_cases_pass'], False)
                else:
                    self.assertIs(out['all_cases_pass'], True)
                    self.assertEqual(out['a1_status_counts'], {'CONTRACT_PASS': 49, 'REFUSAL_PASS': 2})
                    self.assertEqual(out['a3_status_counts'], {'GUI_PASS': 32})
            rc, out, text, ver = spawn(z, python=PYTHONS[-1], pins=_pins(z))          # never current evidence
            self.assertEqual(rc, 1, text[-400:]); self.assertIn('use --legacy', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
