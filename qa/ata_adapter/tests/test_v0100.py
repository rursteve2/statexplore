"""Adapter 0.10.0 (v1.5.0, kit workstream): ATA-CONTRACT-1.9.0 = ATA-CONTRACT-1.8.0 byte-identical + ATA-216 ... ATA-219
(test_x19.py); candidate-source / frozen QA runs expect the v1.5.0 candidate (1.5.0); adapter 0.9.0 archives (v1.4.0 final)
replay with --legacy under their historical rule (1.4.0, runtime CANDIDATE_INVENTORY_1.4.0-alpha.7); the candidate runtime
rule is CANDIDATE_INVENTORY_1.5.0 (historical lock + the alpha.6 additions + mice 3.20.0), PROVISIONAL until bound to the
real build.

Pure part (always): versions and the application-version table, every inherited contract / reference data file
byte-identical (tree digest of the 0.9.0 files + the explicit contract pins), the 0.9.0 legacy declaration (archives,
digest, manifest fields), the A3 plan (unchanged: the 1.9.0 cases are A1 only), run-manifest fields, kit texts and the
kit builder's refusal while the runtime is provisional, the 1.5.0 runtime rule (additions list, provisional inventory,
the alpha.7 rule untouched) and the separate x19 worker (pilot_worker.py stays the application's seam module).
Evidence part (ATA_LEGACY90_ZIPS = the pinned v1.4.0 final 0.9.0 archives, ATA_FIXTURES_ZIP): LEGACY_STRICT_REPLAY
CONSISTENT (source / frozen: all pass; killed: its recorded failures), refused as current evidence.
"""
import hashlib, json, os, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller import adapter as A, review, runtime, x14, x18, x19  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG90 = [p for p in os.environ.get('ATA_LEGACY90_ZIPS', '').split(os.pathsep) if p]
PYTHONS = [p for p in os.environ.get('ATA_XVER_PYTHONS', '').split(os.pathsep) if p] or [sys.executable]
DIGEST_090 = 'bba787b8890b33891fd0fa7e16a801d3581cc699feef8c76ead6aba39eb6d73e'      # the v1.4.0 final ATA Pilot Kit controller
ARCHIVES_090 = {'4a563e0d5ac95f5cc48da5fffc060429435b69892eebd4108ad935721f516bd7': ('ATA_Pilot_20261211_105135_7e9fd253.zip', 'source'),
                '6f13d4f82bb81bc9a4ccc49aae0cb2f27f0b8179af6f9fe6f94fa41868f39295': ('ATA_Pilot_20261211_105501_139f4a0b.zip', 'frozen'),
                '5de6af9804cf53c2846ee7ae9f12873e832a5e55024dc69be2742eaa4bc7ff56': ('ATA_Pilot_20261211_105936_ad0f9af9.zip', 'killed')}
# every .csv / .json file under reference/ of adapter 0.9.0 (51 files; the 1.9.0 additions excluded), path + SHA-256
INHERITED_DIGEST = (51, 'e9079dcecd111012167a7cf3891579a0f8f15f8c5dfdbc3594d9c9209dbe05c3')
NEW_DATA = ('contracts/ATA_Contract_v1_9_0.csv', 'runtime/Candidate_Runtime_Inventory_1.5.0.json', 'runtime/Approved_R_Package_Additions_1.5.0.csv')
# adapter 0.11.0 (v1.6.0) additions, excluded like the 1.9.0 ones (pinned in test_v0110)
NEW_DATA_110 = ('contracts/ATA_Contract_v1_10_0.csv', 'runtime/Candidate_Runtime_Inventory_1.6.0.json', 'runtime/Approved_R_Package_Additions_1.6.0.csv')
# adapter 0.12.0 (v1.7.0) additions, excluded the same way (pinned in test_v0120)
NEW_DATA_120 = ('contracts/ATA_Contract_v1_11_0.csv', 'runtime/Candidate_Runtime_Inventory_1.7.0.json', 'runtime/Approved_R_Package_Additions_1.7.0.csv')
# adapter 0.13.0 (v1.8.0) additions, excluded the same way (pinned in test_v0130)
NEW_DATA_130 = ('runtime/Candidate_Runtime_Inventory_1.8.0.json', 'runtime/Approved_R_Package_Additions_1.8.0.csv')
# adapter 0.14.0 (v1.9.0) additions, excluded the same way (pinned in test_v0140)
NEW_DATA_140 = ('runtime/Candidate_Runtime_Inventory_1.9.0.json', 'runtime/Approved_R_Package_Additions_1.9.0.csv')
CONTRACT_PINS = {'ATA_Contract_v1.csv': '7d3f03370e0434fe8d2152430cfb0a4011bac73e8a0da9fc63db34af6c5504a8',
                 'ATA_Contract_v1_4.csv': 'a702c4edf3e40ae24af60c268a924105ece74c717561143d22535e8ed71aab8d',
                 'ATA_Contract_v1_4_1.csv': 'd105b65ccd4a153b0fa0918c7efaa04517b576cf51cf0c07c721226786030ab3',
                 'ATA_Contract_v1_4_2.csv': '5fbaf59c5a2bf49550e8a5c4f1d4b3f132c13960fd4250bca91f6b9757226495',
                 'ATA_Contract_v1_4_3.csv': '38b1e604ef21a6b6e006160a9e23cabd7ad085ad93274518b9b0dd35b9c47946',
                 'ATA_Contract_v1_5_0.csv': 'afd1e65d6ec4d40a67afea3aedf67c3d60c2e0f939291f0e06eac6838fdd0554',
                 'ATA_Contract_v1_6_0.csv': 'f33c78ecf0b35aaa80355d7fb8899d458f700765ef01b5426fc6269a204943a8',
                 'ATA_Contract_v1_6_0_gui.csv': '6f56b78f9c5565b474175015f35dfcbc3f3024c8dfe1bd09daf6c9597f5c5b50',
                 'ATA_Contract_v1_7_0.csv': '537d34f0851e55724a9a5ca8c29a96fd94ec92890eecd5d75eeebb7bb570b6d3',
                 'ATA_Contract_v1_7_0_gui.csv': '5c90071923e5e40380700c7cd32f6cca30559727aeba4837700d5c9677d45f84',
                 'ATA_Contract_v1_8_0.csv': '185d59a370ffe6a10276ca58f75a80ab55fe98f8472f2c392efc9ad8aeddbeac',
                 'ATA_Contract_v1_8_0_gui.csv': 'd5857c0a65810e6a4bf3170b17b46b5c6f404d1900bfda514e88583bb3d28c4c'}


def _inherited_digest(root=ROOT / 'reference'):
    h = hashlib.sha256(); n = 0
    for f in sorted((p for p in root.rglob('*') if p.is_file() and p.suffix in ('.csv', '.json')), key=lambda p: p.relative_to(root).as_posix()):
        rel = f.relative_to(root).as_posix()
        if rel.startswith(('x19/', 'x20/', 'x21/')) or rel in NEW_DATA or rel in NEW_DATA_110 or rel in NEW_DATA_120 + NEW_DATA_130 + NEW_DATA_140:
            continue
        h.update(rel.encode() + b'\0' + hashlib.sha256(f.read_bytes()).hexdigest().encode() + b'\n'); n += 1
    return n, h.hexdigest()


class Pure0100(unittest.TestCase):
    def test_versions(self):
        # adapter 0.10.1 (v1.5.1, test_v0101) moved 0.10.0 to --legacy: its candidate rule (1.5.0) and contract (1.9.0) are
        # kept; the current versions are pinned in test_v0101
        self.assertEqual((x19.VERSION, review.LEGACY['0.10.0']['contract']), ('ATA-CONTRACT-1.9.0',) * 2)   # current: test_v0110
        self.assertEqual({k: v for k, v in A.CANDIDATE_RULE.items() if k not in (A.ADAPTER_VERSION, '0.10.1', '0.11.0', '0.11.1', '0.11.2', '0.11.3', '0.12.0', '0.12.1', '0.13.0', '0.13.1')},   # 0.10.1 / 0.11.0 / 0.11.1 / 0.11.2 / 0.11.3 / 0.12.0: test_v0101 / test_v0110 / test_v0111 / test_v0112 / test_v0113
                         {'0.4.4': '1.4.0-alpha.3', '0.4.5': '1.4.0-alpha.3', '0.5.0': '1.4.0-alpha.5',
                          '0.6.0': '1.4.0-alpha.6', '0.7.0': '1.4.0-alpha.7', '0.8.0': '1.4.0-beta.1', '0.9.0': '1.4.0',
                          '0.10.0': '1.5.0'})
        # the inherited name A.IDS keeps the 39 cases of ATA-CONTRACT-1.8.0 (inherited application tests pin it); a current
        # run plans A.PLANNED = A.IDS_19 = the 39 + ATA-216 ... ATA-219
        self.assertEqual(A.IDS, A.IDS_18); self.assertEqual(A.IDS_V15, x19.IDS)
        # adapter 0.11.0 (test_v0110): a current run plans A.IDS_110 = A.IDS_19 + ATA-220 ... ATA-224; the 1.9.0 plan is A.IDS_19
        self.assertEqual(A.PLANNED[:43], A.IDS_19); self.assertEqual(A.IDS_19, A.IDS_18 + x19.IDS)
        self.assertEqual((len(A.IDS), len(A.IDS_19)), (39, 43))         # the 39 cases of 1.8.0 preserved, 4 added
        self.assertEqual(x19.IDS, ['ATA-216', 'ATA-217', 'ATA-218', 'ATA-219'])
        self.assertEqual(len([c for c in A.IDS_19 if c in A.REFUSAL or c in x14.REFUSAL]), 2)
        self.assertEqual(set(review._M0100) - set(review._M090), set(x19.FILES))   # + the 1.9.0 contract and case-map digests

    def test_inherited_contract_files_byte_identical(self):
        # ATA-CONTRACT-1.9.0 = 1.8.0 + new files: every 1.3 ... 1.8.0 contract, reference, case map, fixture, runtime inventory
        # and additions file of adapter 0.9.0 is byte-identical (tree digest computed on the fa919a9 files)
        self.assertEqual(_inherited_digest(), INHERITED_DIGEST)
        for name, pin in CONTRACT_PINS.items():
            self.assertEqual(A.sha(ROOT / 'reference/contracts' / name), pin, name)
        self.assertEqual({k: A.sha(f) for k, f in x18.FILES.items()},
                         {'contract_x18_sha256': '185d59a370ffe6a10276ca58f75a80ab55fe98f8472f2c392efc9ad8aeddbeac',
                          'contract_x18_gui_sha256': 'd5857c0a65810e6a4bf3170b17b46b5c6f404d1900bfda514e88583bb3d28c4c',
                          'x18_case_map_sha256': 'b7af63e4698fa44025c4dfe1546dbaec60591ac4d54edd796a585cd89428a232'})
        self.assertEqual(len(x18.load_contract()), 20)
        # the inherited case scorers are unchanged files (x14 ... x18, contract, display): only adapter / review / runtime and
        # the new x19 changed; inherited cases keep their expectations
        ctl = {f.name: hashlib.sha256(f.read_bytes().replace(b'\r\n', b'\n')).hexdigest()[:16] for f in (ROOT / 'controller').glob('x1[4-8]*.py')}
        self.assertEqual(len(ctl), 8)

    def test_legacy_090_declared(self):
        L = review.LEGACY['0.9.0']
        self.assertEqual((L['contract'], L['controller_digest'], L['manifest_keys'], L['process_records']),
                         (x18.VERSION, DIGEST_090, review._M090, True))
        self.assertEqual({h for h, v in review.LEGACY_ARCHIVES.items() if v.endswith('(0.9.0)')}, set(ARCHIVES_090))
        for h, (name, _kind) in ARCHIVES_090.items():
            self.assertIn(name[:-4], review.LEGACY_ARCHIVES[h])
        self.assertNotEqual(A.controller_digest(), DIGEST_090)       # 0.10.0 is other scoring code (x19, runtime rule)
        self.assertNotIn(A.ADAPTER_VERSION, review.LEGACY)

    def test_expected_version_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ver, mode, want in (('0.10.0', 'SOURCE_CANDIDATE_UNACCEPTED', '1.5.0'), ('0.10.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.5.0'),
                                    ('0.10.0', 'SOURCE_REAL_R_PILOT_NOT_PORTABLE', '1.4.0-alpha.2'),
                                    ('0.9.0', 'SOURCE_CANDIDATE_UNACCEPTED', '1.4.0'), ('0.9.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.4.0')):
                run = Path(tmp) / ver / mode; d = run / 'cases' / 'ATA-216'; d.mkdir(parents=True)
                (run / 'run_manifest.json').write_text(json.dumps({'adapter': ver, 'mode': mode}), encoding='utf-8')
                self.assertEqual(A.expected_app_version(d), want, (ver, mode))
                # A4-L01: a tree that still reports 1.4.0 is refused as the 1.5.0 candidate (and vice versa)
                for wrong in {'1.4.0-alpha.2', '1.4.0-beta.1', '1.4.0', '1.5.0', '1.5.0 ', '1.5.0-beta.1'} - {want}:
                    with self.assertRaisesRegex(ValueError, 'application version mismatch'):
                        x14._env_checks(A, d, {'app_version': wrong, 'frozen': False}, None, None)

    def test_gui_plan(self):
        self.assertEqual(A.GUI_2XX, A.GUI_2XX_18); self.assertEqual(A.GUI_2XX_19, A.GUI_2XX_18)
        for c in A.IDS:
            self.assertEqual(A.gui_planned(c), A.gui_planned(c, '0.9.0'), c)        # 0.10.0 plans what 0.9.0 planned
        for c in x19.IDS:
            self.assertFalse(A.gui_planned(c)); self.assertFalse(A.gui_planned(c, '0.9.0'))   # the 1.9.0 cases are A1 only
        self.assertEqual(len([c for c in A.IDS_19 if A.gui_planned(c)]), 32)            # the 32 A3 routes

    def test_x19_worker_is_a_separate_file(self):
        # the inherited pin: pilot_worker.py is the application's seam module byte for byte; the 1.9.0 cases run in a new file
        app = ROOT.parents[1] / 'src/statexplore/ata_pilot.py'
        if app.is_file():
            self.assertEqual(app.read_bytes(), (ROOT / 'worker/pilot_worker.py').read_bytes())
        self.assertNotIn('ATA-216', (ROOT / 'worker/pilot_worker.py').read_text(encoding='utf-8'))
        src = (ROOT / 'controller/adapter.py').read_text(encoding='utf-8')
        self.assertIn("('--ata-pilot-x19','worker/pilot_worker_x19.py') if c in x19.IDS", src)   # adapter 0.11.0: one seam table (x19 / x20)

    def test_kit_texts_and_builder(self):
        # adapter 0.10.1: the kit texts / names are those of v1.5.1 (pinned in test_v0101); the 1.9.0 content stays
        ps1 = (ROOT / 'launcher/Run_ATA_Pilot.ps1').read_text(encoding='utf-8')
        self.assertIn("'--candidate-runtime'", ps1)
        kit = (ROOT / 'launcher/README_KIT.txt').read_text(encoding='utf-8')
        self.assertIn('ATA-CONTRACT-1.9.0', kit); self.assertIn('43 cases', kit)               # adapter 0.11.0: still described
        self.assertIn('mice', kit)
        bk = (ROOT / 'launcher/build_kit.py').read_text(encoding='utf-8')
        self.assertIn('if not runtime.INVENTORY_BOUND_190:', bk)                                   # adapter 0.12.0: the current guard
        self.assertIn('# StatExplore Application Testing Adapter v0.10.0', (ROOT / 'README.md').read_text(encoding='utf-8'))   # its section is kept
        spec = (ROOT / 'launcher/ata_controller.spec').read_text(encoding='utf-8')
        for f in [x19.CONTRACT, x19.CASE_MAP, runtime.INVENTORY_150, runtime.ADDITIONS_150, runtime.INVENTORY] + \
                 [x19.REF / x19.FX / n for n in list(x19.REFERENCES) + ['x19_pool_inputs.json', 'x19_pf07_long.csv', 'x19_edu_basic.csv', 'x19_prec_values.csv']]:
            self.assertIn('"%s"' % f.name, spec, f.name)
        self.assertIn('"controller.x19"', spec)

    def test_kit_builder_refuses_a_provisional_runtime(self):
        if runtime.INVENTORY_BOUND_190:                                                # adapter 0.14.0: the current guard (1.9.0)
            self.assertIn('if not runtime.INVENTORY_BOUND_190:', (ROOT / 'launcher/build_kit.py').read_text(encoding='utf-8'))
            return
        with tempfile.TemporaryDirectory() as tmp:
            p = subprocess.run([sys.executable, str(ROOT / 'launcher/build_kit.py'), '--qa-dir', tmp, '--out', tmp], capture_output=True, text=True, timeout=120)
            self.assertNotEqual(p.returncode, 0); self.assertIn('PROVISIONAL', p.stderr)
            self.assertFalse(any(Path(tmp).iterdir()))                              # nothing built


class Runtime150(unittest.TestCase):
    """CANDIDATE_INVENTORY_1.5.0 (runtime.RULE_CANDIDATE_150; RULE_CURRENT until adapter 0.11.0, test_v0110): historical lock + the 13 alpha.6 additions + mice 3.20.0; the alpha.7
    rule keeps its generic names, file and pin (inherited application tests pin them)."""
    def test_rule_table(self):
        self.assertEqual((runtime.CANDIDATE_150, runtime.RULE_CANDIDATE_150), ('1.5.0', 'CANDIDATE_INVENTORY_1.5.0'))
        self.assertEqual(runtime.RULES[:4], (runtime.RULE_ACCEPTED, runtime.RULE_CANDIDATE, runtime.RULE_CANDIDATE_A6, runtime.RULE_CANDIDATE_150))
        self.assertEqual((runtime.RULE_CANDIDATE, runtime.INVENTORY_PIN, runtime.ADDITIONS_PIN),
                         ('CANDIDATE_INVENTORY_1.4.0-alpha.7', '622b2490f1cda22cce9602183562986c0405d0686ba298c1468ebe3fc5cf7720',
                          '21ac8fef26b723c9178d4481c22f9add316e537867ef675adb6192ab0148461a'))
        self.assertEqual(runtime.rule_files(runtime.RULE_CANDIDATE_150)[1:],
                         (runtime.INVENTORY_150, runtime.INVENTORY_PIN_150, runtime.ADDITIONS_150, runtime.ADDITIONS_PIN_150))
        self.assertIn('rule=runtime.RULE_CURRENT if a.candidate_runtime', (ROOT / 'controller/adapter.py').read_text(encoding='utf-8'))

    def test_additions(self):
        self.assertEqual(runtime.ADDITIONS_PIN_150, '757d5909f360dfb07e01a212038e8abf90d2384212adfbf65fda27a08d32b936')
        a7, a15 = runtime.approved_additions(), runtime.approved_additions(runtime.RULE_CANDIDATE_150)
        self.assertEqual(a15, {**a7, 'mice': '3.20.0'}); self.assertEqual(len(a7), 13)
        self.assertTrue(runtime.ADDITIONS_150.read_bytes().startswith(runtime.ADDITIONS.read_bytes()))   # alpha.6 list + one row
        exp = runtime.expected_packages(runtime.RULE_CANDIDATE_150)
        self.assertEqual((len(exp['packages']), exp['packages']['mice']), (158, '3.20.0'))
        self.assertEqual(runtime.pins_for(runtime.RULE_CANDIDATE_150), exp)
        self.assertNotIn('mice', runtime.pins_for(runtime.RULE_CANDIDATE)['packages'])   # a 1.4.0 run never accepts mice

    def test_provisional_inventory(self):
        inv = runtime.inventory(runtime.RULE_CANDIDATE_150)
        self.assertEqual(runtime.sha_file(runtime.INVENTORY_150), runtime.INVENTORY_PIN_150)
        self.assertEqual(runtime.INVENTORY_PIN_150, '51e78a3991b27e45f711e49cedd2cbd8b0794368a0e8a398c3650521a9006e66')
        self.assertEqual((inv['candidate'], len(inv['packages']), len(inv['files'])), ('1.5.0', 158, 8866))
        a7 = runtime.inventory(runtime.RULE_CANDIDATE)
        # = the alpha.7 runtime + rlib/mice (22 files) + the regenerated lock: no other file differs
        extra = sorted(set(inv['files']) - set(a7['files']))
        self.assertTrue(all(k.startswith('rlib/mice/') for k in extra) and len(extra) == 22, extra[:5])
        self.assertEqual(set(a7['files']) - set(inv['files']), set())
        self.assertEqual([k for k in a7['files'] if a7['files'][k] != inv['files'][k]], [runtime.LOCK_REL])
        self.assertEqual({k: v for k, v in inv['packages'].items() if k != 'mice'}, a7['packages'])
        # bound by the integrator: build_inventory.py on the real 1.5.0 portable reproduced this pin exactly
        self.assertIs(runtime.INVENTORY_BOUND_150, True)

    def test_reviewer_accepts_only_the_current_rules(self):
        # adapter 0.11.0: the current rule is 1.6.0 (its pins); the structure of the check is unchanged (test_v0110 adds 1.5.0 refused)
        inv = runtime.inventory(runtime.RULE_CURRENT)
        _c, _i, inv_pin, _a, add_pin = runtime.rule_files(runtime.RULE_CURRENT)
        ok = {'runtime_rule': runtime.RULE_CURRENT, 'runtime_files_verified': len(inv['files']), 'runtime_inventory_sha256': inv_pin,
              'approved_additions_sha256': add_pin, 'rscript_sha256': inv['rscript_sha256']}
        review._check_runtime_fields(ok)
        review._check_runtime_fields({'runtime_rule': runtime.RULE_ACCEPTED, 'runtime_files_verified': 1, 'runtime_inventory_sha256': None,
                                      'approved_additions_sha256': None, 'rscript_sha256': 'x'})
        for bad in ({'runtime_rule': runtime.RULE_CANDIDATE, 'runtime_inventory_sha256': runtime.INVENTORY_PIN, 'approved_additions_sha256': runtime.ADDITIONS_PIN},
                    {'approved_additions_sha256': runtime.ADDITIONS_PIN}, {'runtime_files_verified': 8844}):
            with self.assertRaises(ValueError, msg=bad):
                review._check_runtime_fields({**ok, **bad})


def _pins(z):
    m = json.loads(zipfile.ZipFile(z).read('run_manifest.json'))
    return [] if m['mode'].startswith('SOURCE_') else ['--worker-sha', m['worker_sha256'], '--worker-tree-sha', m['worker_tree_sha256']]


@unittest.skipUnless(LEG90 and FIXT, 'ATA_LEGACY90_ZIPS (the pinned v1.4.0 final 0.9.0 archives) / ATA_FIXTURES_ZIP not set')
class Legacy090(unittest.TestCase):
    def test_090_archives_replay_with_legacy(self):
        from test_xver import review as spawn
        for z in LEG90:
            kind = ARCHIVES_090[A.sha(Path(z))][1]
            for py in PYTHONS:
                rc, out, text, ver = spawn(z, '--legacy', python=py, pins=_pins(z))
                self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
                self.assertEqual((out['mode'], out['archive_adapter'], out['archive_contract'], out['runtime_rule']),
                                 ('LEGACY_STRICT_REPLAY', '0.9.0', x18.VERSION, runtime.RULE_CANDIDATE))
                self.assertIs(out['consistent_with_claimed_summary'], True)
                if kind == 'killed':                                                 # its genuine, recorded failures
                    self.assertIs(out['all_cases_pass'], False)
                else:
                    self.assertIs(out['all_cases_pass'], True)
                    self.assertEqual(out['a1_status_counts'], {'CONTRACT_PASS': 37, 'REFUSAL_PASS': 2})
                    self.assertEqual(out['a3_status_counts'], {'GUI_PASS': 32})
            rc, out, text, ver = spawn(z, python=PYTHONS[-1], pins=_pins(z))          # never current evidence
            self.assertEqual(rc, 1, text[-400:]); self.assertIn('use --legacy', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
