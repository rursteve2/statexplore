"""Adapter 0.12.1 (v1.7.1, corrective release): ATA-CONTRACT-1.11.0 unchanged (every contract file, row, tolerance, case map,
check table, reference and scorer of adapter 0.12.0 byte-identical); candidate-source / frozen QA runs expect the v1.7.1
candidate (1.7.1); adapter 0.12.0 archives (v1.7.0 release 3d2316f9) replay with --legacy under their historical rule (1.7.0,
runtime CANDIDATE_INVENTORY_1.7.0, which stays current: v1.7.1 changes no R package).

Pure part (always): versions and the application-version table, the 1.11.0 contract files and the inherited scorers
unchanged, the 0.12.0 legacy declaration (archives, digest, manifest fields), the A3 plan, run-manifest fields, kit texts.
Evidence part (ATA_LEGACY120_ZIPS = the pinned v1.7.0 0.12.0 archives, ATA_FIXTURES_ZIP): LEGACY_STRICT_REPLAY CONSISTENT
(source / frozen: all pass; killed: its recorded failures), refused as current evidence.
"""
import hashlib, json, os, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller import adapter as A, review, runtime, x14, x21  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG120 = [p for p in os.environ.get('ATA_LEGACY120_ZIPS', '').split(os.pathsep) if p]
PYTHONS = [p for p in os.environ.get('ATA_XVER_PYTHONS', '').split(os.pathsep) if p] or [sys.executable]
DIGEST_0120 = '2d9f1d7cdd0ff2c051c26e48fdbb54d0a2264380394811ea62fbf8293cd196b4'     # the v1.7.0 ATA Pilot Kit controller (= its source, 3d2316f9)
DIGEST_0113 = '09fc05e20fcb9d21dcb13d95965a206d8774abc4a12c7bbc000414af364221a0'     # the v1.6.3 ATA Pilot Kit controller
ARCHIVES_0120 = {'d4126754e55466ffe0386b8e41f884a00305aaae015589e48ec77d9f14e93183': ('ATA_Pilot_20261224_205427_4e4c955a.zip', 'source'),
                 '7cd476187950965cb13d197a5471feacf4350727fd9bb432fb2a65371569e487': ('ATA_Pilot_20261224_210040_51e10563.zip', 'frozen'),
                 'ce55d44e7933ca348aeb43f0ee9f5bdbdecc57de41fe05bfe149c2d50e17dd59': ('ATA_Pilot_20261224_211053_7ff55936.zip', 'killed')}
# LF-normalised SHA-256 (first 16 hex) of every scorer / contract module that 0.12.1 must not change (= test_v0120's pins;
# x21.py as released with v1.7.0 3d2316f9)
SCORER_PINS = {'contract.py': 'e8c85692341346ea', 'display.py': '341e9e1b22fd334b', 'x14.py': '2d13a907c3b070fd',
               'x15.py': '7ddbcf02d399f35d', 'x16.py': '70820e61e0ba0a44', 'x16gui.py': 'a371b9a91e7d8abe',
               'x17.py': '0ab8528ab5c90e64', 'x17gui.py': 'b2008b75e3573be6', 'x18.py': 'b692c7f8592744a9',
               'x18gui.py': '62162953ae469152', 'x19.py': '3506d32999ad8050', 'x20.py': '7e1b769ed14f90ec',
               'x21.py': 'e162f69c8f3cfbdd'}
# ATA-CONTRACT-1.11.0 files (LF-normalised SHA-256) as released with v1.7.0 (3d2316f9)
CONTRACT_111_PINS = {'contract_x21_sha256': '839f2e16d50d9aa0bfc7e427a6954b496e0c709d9cf17c7c2dd1b4d00eee33b3',
                     'x21_case_map_sha256': '6bca822229e08117c07bb3dc632ce4fb6ca76b9b77aa15f99e31222b498e2943',
                     'x21_checks_sha256': 'effd8c691df6617948de53ab7a4f64f0c4cbe9b3c4bc9d20e4fde15dee0dd9d3'}


def _lf(p):
    return hashlib.sha256(Path(p).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


class Pure0121(unittest.TestCase):
    def test_versions(self):
        self.assertEqual((A.ADAPTER_VERSION, x21.VERSION, review.CONTRACT_VERSION), ('0.12.1', 'ATA-CONTRACT-1.11.0', 'ATA-CONTRACT-1.11.0'))
        self.assertEqual(A.CANDIDATE_APP_VERSION, '1.7.1')
        self.assertEqual(A.CANDIDATE_RULE, {'0.4.4': '1.4.0-alpha.3', '0.4.5': '1.4.0-alpha.3', '0.5.0': '1.4.0-alpha.5',
                                            '0.6.0': '1.4.0-alpha.6', '0.7.0': '1.4.0-alpha.7', '0.8.0': '1.4.0-beta.1', '0.9.0': '1.4.0',
                                            '0.10.0': '1.5.0', '0.10.1': '1.5.1', '0.11.0': '1.6.0', '0.11.1': '1.6.1', '0.11.2': '1.6.2',
                                            '0.11.3': '1.6.3', '0.12.0': '1.7.0', '0.12.1': '1.7.1'})
        self.assertEqual(A.PLANNED, A.IDS_111); self.assertEqual((len(A.IDS_110), len(A.IDS_111)), (51, 57))
        self.assertEqual(review._M0121, review._M0120)                                 # same run-manifest fields

    def test_contract_and_runtime_unchanged(self):
        self.assertEqual({k: _lf(f) for k, f in x21.FILES.items()}, CONTRACT_111_PINS)
        self.assertEqual((runtime.RULE_CURRENT, runtime.INVENTORY_PIN_170, runtime.ADDITIONS_PIN_170, runtime.INVENTORY_BOUND_170),
                         ('CANDIDATE_INVENTORY_1.7.0', 'cfffa71779f8850b52ff76ce8d6b86a69a4c11596139d36492c3f3913227f126',
                          '6564f5a652ddf2f22215284cd51f551a450d8622169291972750077494a463ba', True))
        for n in ('x19', 'x20', 'x21'):
            app = ROOT.parents[1] / f'src/statexplore/ata_pilot_{n}.py'
            if app.is_file():
                self.assertEqual(app.read_bytes(), (ROOT / f'worker/pilot_worker_{n}.py').read_bytes(), n)

    def test_scorers_identical_to_the_0120_controller(self):
        # every controller module except adapter.py / review.py / runtime.py (version rule and comments only) is the 0.12.0
        # file unchanged
        self.assertEqual({f: _lf(ROOT / 'controller' / f)[:16] for f in SCORER_PINS}, SCORER_PINS)

    def test_legacy_0120_declared(self):
        L = review.LEGACY['0.12.0']
        self.assertEqual((L['contract'], L['controller_digest'], L['manifest_keys'], L['process_records']),
                         (x21.VERSION, DIGEST_0120, review._M0120, True))
        self.assertEqual(review.LEGACY['0.11.3']['controller_digest'], DIGEST_0113)     # 0.11.3 kept as it was
        self.assertEqual({h for h, v in review.LEGACY_ARCHIVES.items() if v.endswith('(0.12.0)')}, set(ARCHIVES_0120))
        for h, (name, _kind) in ARCHIVES_0120.items():
            self.assertIn(name[:-4], review.LEGACY_ARCHIVES[h])
        self.assertNotIn(A.controller_digest(), (DIGEST_0120, DIGEST_0113))   # 0.12.1 is other controller code
        self.assertNotIn(A.ADAPTER_VERSION, review.LEGACY)

    def test_expected_version_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ver, mode, want in (('0.12.1', 'SOURCE_CANDIDATE_UNACCEPTED', '1.7.1'), ('0.12.1', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.7.1'),
                                    ('0.12.1', 'SOURCE_REAL_R_PILOT_NOT_PORTABLE', '1.4.0-alpha.2'),
                                    ('0.12.0', 'SOURCE_CANDIDATE_UNACCEPTED', '1.7.0'), ('0.12.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.7.0')):
                run = Path(tmp) / ver / mode; d = run / 'cases' / 'ATA-228'; d.mkdir(parents=True)
                (run / 'run_manifest.json').write_text(json.dumps({'adapter': ver, 'mode': mode}), encoding='utf-8')
                self.assertEqual(A.expected_app_version(d), want, (ver, mode))
                # A4-L01: a tree that still reports 1.7.0 is refused as the 1.7.1 candidate (and vice versa)
                for wrong in {'1.4.0-alpha.2', '1.6.3', '1.7.0', '1.7.1', '1.7.1 ', '1.7.1-rc.1', '1.7.10'} - {want}:
                    with self.assertRaisesRegex(ValueError, 'application version mismatch'):
                        x14._env_checks(A, d, {'app_version': wrong, 'frozen': False}, None, None)

    def test_gui_plan(self):
        self.assertEqual(A.GUI_2XX, A.GUI_2XX_111)
        for c in A.PLANNED:
            self.assertEqual(A.gui_planned(c), A.gui_planned(c, '0.12.0'), c)       # 0.12.1 plans what 0.12.0 planned
        self.assertEqual(len([c for c in A.PLANNED if A.gui_planned(c, '0.12.0')]), 32)
        self.assertEqual(len([c for c in A.PLANNED if A.gui_planned(c)]), 32)

    def test_kit_texts(self):
        bk = (ROOT / 'launcher/build_kit.py').read_text(encoding='utf-8')
        self.assertIn("KIT = 'StatExplore-1.7.1-ATA-Pilot-Kit'", bk); self.assertIn('if not runtime.INVENTORY_BOUND_170:', bk)
        ps1 = (ROOT / 'launcher/Run_ATA_Pilot.ps1').read_text(encoding='utf-8')
        self.assertIn("'--candidate-runtime'", ps1); self.assertIn("$qaZip = 'StatExplore-1.7.1-portable'", ps1)
        kit = (ROOT / 'launcher/README_KIT.txt').read_text(encoding='utf-8')
        self.assertIn('Application Testing Adapter v0.12.1, ATA-CONTRACT-1.11.0', kit); self.assertIn('57 cases', kit)
        self.assertIn('StatExplore-1.7.1-portable.zip', kit); self.assertIn('StatExplore-1.7.1-ATA-Pilot-Kit.zip', kit)
        self.assertNotIn('StatExplore-1.7.0-', kit); self.assertIn('163 R packages', kit)
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        self.assertIn('v0.12.1', readme.splitlines()[0])
        self.assertIn('# StatExplore Application Testing Adapter v0.12.0', readme)          # the 0.12.0 section is kept


def _pins(z):
    m = json.loads(zipfile.ZipFile(z).read('run_manifest.json'))
    return [] if m['mode'].startswith('SOURCE_') else ['--worker-sha', m['worker_sha256'], '--worker-tree-sha', m['worker_tree_sha256']]


@unittest.skipUnless(LEG120 and FIXT, 'ATA_LEGACY120_ZIPS (the pinned v1.7.0 0.12.0 archives) / ATA_FIXTURES_ZIP not set')
class Legacy0120(unittest.TestCase):
    def test_0120_archives_replay_with_legacy(self):
        from test_xver import review as spawn
        for z in LEG120:
            kind = ARCHIVES_0120[A.sha(Path(z))][1]
            for py in PYTHONS:
                rc, out, text, ver = spawn(z, '--legacy', python=py, pins=_pins(z))
                self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
                self.assertEqual((out['mode'], out['archive_adapter'], out['archive_contract'], out['runtime_rule']),
                                 ('LEGACY_STRICT_REPLAY', '0.12.0', x21.VERSION, runtime.RULE_CURRENT))
                self.assertIs(out['consistent_with_claimed_summary'], True)
                if kind == 'killed':                                                 # its genuine, recorded failures
                    self.assertIs(out['all_cases_pass'], False)
                else:
                    self.assertIs(out['all_cases_pass'], True)
                    self.assertEqual(out['a1_status_counts'], {'CONTRACT_PASS': 55, 'REFUSAL_PASS': 2})
                    self.assertEqual(out['a3_status_counts'], {'GUI_PASS': 32})
            rc, out, text, ver = spawn(z, python=PYTHONS[-1], pins=_pins(z))          # never current evidence
            self.assertEqual(rc, 1, text[-400:]); self.assertIn('use --legacy', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
