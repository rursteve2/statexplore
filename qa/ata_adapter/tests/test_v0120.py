"""Adapter 0.12.0 (v1.7.0, CFA / SEM private candidate): ATA-CONTRACT-1.11.0 = ATA-CONTRACT-1.10.0 byte-preserved + the
data-driven CFA / SEM capture cases ATA-228 ... ATA-233 (controller/x21.py); runtime rule CANDIDATE_INVENTORY_1.7.0
(historical lock + the 1.6.0 additions + lavaan / pbivnorm / quadprog / semTools, OWN-170-05; PROVISIONAL until bound to
the real build); candidate 1.7.0; adapter 0.11.3 archives (v1.6.3 release 45b4b87) replay with --legacy.

Pure part (always): versions and the application-version table, every inherited contract file / scorer module unchanged
(pins carried over from test_v0113 = the v1.6.3 release tree), the 0.11.3 legacy declaration, the 1.7.0 runtime rule,
the 1.11.0 contract / case map / check table / references (byte copies of the frozen oracle and inputs; build_x21.py
reproduces them), the x21 scorer on synthetic evidence (positive control + red controls of every kind), the worker = the
application's seam module and routed, the A3 plan, run-manifest fields, kit texts.
Live part (ATA_X21_LIVE=1, source mode: statexplore importable, R with r/library_v170): the x21 worker run on the
candidate source with real R, every 1.11.0 check scored PASS (and red controls on the real records).
Evidence part (ATA_LEGACY113_ZIPS = the pinned v1.6.3 0.11.3 archives, ATA_FIXTURES_ZIP): LEGACY_STRICT_REPLAY CONSISTENT,
refused as current evidence.
"""
import copy, csv, hashlib, io, json, os, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller import adapter as A, review, runtime, x14, x20, x21  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG113 = [p for p in os.environ.get('ATA_LEGACY113_ZIPS', '').split(os.pathsep) if p]
PYTHONS = [p for p in os.environ.get('ATA_XVER_PYTHONS', '').split(os.pathsep) if p] or [sys.executable]
LIVE = os.environ.get('ATA_X21_LIVE') == '1'
REPO = ROOT.parents[1]
DIGEST_0113 = '09fc05e20fcb9d21dcb13d95965a206d8774abc4a12c7bbc000414af364221a0'     # the v1.6.3 ATA Pilot Kit controller (= its source, 45b4b87)
DIGEST_0112 = '828d924cf5962908f3575b60d324ec8afc8e4b10ed8874062ee2a3bcfdbf52d5'
ARCHIVES_0113 = {'f1a5d84fe68f326ff46a8a306f8aab7ee8c7eac0e05e2f77263ea3b463da22b4': ('ATA_Pilot_20261223_030621_0091acd0.zip', 'source'),
                 'e75d250c314be96a9bd14ca2c576762279a1ceacc03ec8a49e5e655465619ff8': ('ATA_Pilot_20261223_031156_ffd0016c.zip', 'frozen'),
                 '1fb39d6f8539245632485892e26ac4d1243f4ff890384e574b44790906d65ae6': ('ATA_Pilot_20261223_032115_38842307.zip', 'killed')}
# LF-normalised SHA-256 (first 16 hex) of every inherited scorer / contract module (= test_v0113's pins: v1.6.2 dc386fb =
# v1.6.3 45b4b87); adapter 0.12.0 adds controller/x21.py and changes only adapter.py / review.py / runtime.py
SCORER_PINS = {'contract.py': 'e8c85692341346ea', 'display.py': '341e9e1b22fd334b', 'x14.py': '2d13a907c3b070fd',
               'x15.py': '7ddbcf02d399f35d', 'x16.py': '70820e61e0ba0a44', 'x16gui.py': 'a371b9a91e7d8abe',
               'x17.py': '0ab8528ab5c90e64', 'x17gui.py': 'b2008b75e3573be6', 'x18.py': 'b692c7f8592744a9',
               'x18gui.py': '62162953ae469152', 'x19.py': '3506d32999ad8050', 'x20.py': '7e1b769ed14f90ec'}
CONTRACT_110_PINS = {'contract_x20_sha256': 'a35c83c5292afd687d7944edcf16f966f641d8d3eacd3661415a5f7546bc6ba7',
                     'x20_case_map_sha256': '203722eabe7cb89c93d4fefba1385013032a3ba94eb49dad5e1466b47c780731',
                     'x20_checks_sha256': '273cff91827a7735fd644b9c79afd73f5c29b15b45351584da4a427cb406b45a'}
X21_IDS = ['ATA-228', 'ATA-229', 'ATA-230', 'ATA-231', 'ATA-232', 'ATA-233']
ENTRIES = ('sem_fit', 'sem_mediation', 'sem_import')


def _lf(p):
    return hashlib.sha256(Path(p).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


class Pure0120(unittest.TestCase):
    def test_versions(self):
        # adapter 0.12.1 (v1.7.1, test_v0121) moved 0.12.0 to --legacy: its candidate rule (1.7.0), contract (1.11.0, still
        # current), plan (57) and run-manifest fields are kept; the current versions are pinned in test_v0121
        self.assertEqual((x21.VERSION, review.CONTRACT_VERSION, review.LEGACY['0.12.0']['contract']), ('ATA-CONTRACT-1.11.0',) * 3)
        self.assertEqual(x20.VERSION, 'ATA-CONTRACT-1.10.0')
        self.assertEqual({k: v for k, v in A.CANDIDATE_RULE.items() if k not in (A.ADAPTER_VERSION, '0.12.1', '0.13.0', '0.13.1')}, {'0.4.4': '1.4.0-alpha.3', '0.4.5': '1.4.0-alpha.3', '0.5.0': '1.4.0-alpha.5',
                                            '0.6.0': '1.4.0-alpha.6', '0.7.0': '1.4.0-alpha.7', '0.8.0': '1.4.0-beta.1', '0.9.0': '1.4.0',
                                            '0.10.0': '1.5.0', '0.10.1': '1.5.1', '0.11.0': '1.6.0', '0.11.1': '1.6.1', '0.11.2': '1.6.2',
                                            '0.11.3': '1.6.3', '0.12.0': '1.7.0'})
        self.assertEqual(x21.IDS, X21_IDS); self.assertEqual(A.IDS_V17, X21_IDS)
        self.assertEqual(A.IDS_111, A.IDS_110 + X21_IDS); self.assertEqual(A.PLANNED, A.IDS_111)
        self.assertEqual((len(A.IDS_110), len(A.PLANNED)), (51, 57))                   # the 51 inherited cases kept, 6 added
        self.assertEqual(set(review._M0120) - set(review._M0113), set(x21.FILES))
        self.assertEqual(review._M0113, review._M0110)
        self.assertEqual(sorted(A.REFUSAL), ['ATA-R01']); self.assertEqual(sorted(x14.REFUSAL), ['ATA-R02'])   # refusal CASES unchanged

    def test_inherited_contract_and_scorers_unchanged(self):
        self.assertEqual({k: _lf(f) for k, f in x20.FILES.items()}, CONTRACT_110_PINS)
        self.assertEqual((len(x20.load_contract()), len(x20.checks()), x20.PENDING), (50, 113, []))
        self.assertEqual({f: _lf(ROOT / 'controller' / f)[:16] for f in SCORER_PINS}, SCORER_PINS)
        from test_v0101 import SCORER_PINS as P101, _ctl
        self.assertEqual({f: _ctl(f)[:16] for f in P101}, P101)
        # the x19 / x20 / x21 workers stay the application's seam modules byte for byte
        for n in ('x19', 'x20', 'x21'):
            app = REPO / f'src/statexplore/ata_pilot_{n}.py'
            self.assertTrue(app.is_file(), n)
            self.assertEqual(app.read_bytes(), (ROOT / f'worker/pilot_worker_{n}.py').read_bytes(), n)

    def test_legacy_0113_declared(self):
        L = review.LEGACY['0.11.3']
        self.assertEqual((L['contract'], L['controller_digest'], L['manifest_keys'], L['process_records']),
                         (x20.VERSION, DIGEST_0113, review._M0113, True))
        self.assertEqual(review.LEGACY['0.11.2']['controller_digest'], DIGEST_0112)      # 0.11.2 kept as it was
        self.assertEqual({h for h, v in review.LEGACY_ARCHIVES.items() if v.endswith('(0.11.3)')}, set(ARCHIVES_0113))
        for h, (name, _kind) in ARCHIVES_0113.items():
            self.assertIn(name[:-4], review.LEGACY_ARCHIVES[h])
        self.assertNotIn(A.controller_digest(), (DIGEST_0113, DIGEST_0112))
        self.assertNotIn(A.ADAPTER_VERSION, review.LEGACY)
        # a 0.11.x archive is checked against the 51 cases it planned, a current or 0.12.0 one against the 57
        src = (ROOT / 'controller/review.py').read_text(encoding='utf-8')
        self.assertIn("ids=PLANNED if run.get('adapter') in (ADAPTER_VERSION,'0.12.0','0.12.1','0.13.0','0.13.1') else IDS_110 if run.get('adapter') in ('0.11.0','0.11.1','0.11.2','0.11.3')", src)

    def test_expected_version_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ver, mode, want in (('0.12.0', 'SOURCE_CANDIDATE_UNACCEPTED', '1.7.0'), ('0.12.0', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.7.0'),
                                    ('0.12.0', 'SOURCE_REAL_R_PILOT_NOT_PORTABLE', '1.4.0-alpha.2'),
                                    ('0.11.3', 'SOURCE_CANDIDATE_UNACCEPTED', '1.6.3'), ('0.11.3', 'FROZEN_QA_PILOT_UNACCEPTED_HOST', '1.6.3')):
                run = Path(tmp) / ver / mode; d = run / 'cases' / 'ATA-228'; d.mkdir(parents=True)
                (run / 'run_manifest.json').write_text(json.dumps({'adapter': ver, 'mode': mode}), encoding='utf-8')
                self.assertEqual(A.expected_app_version(d), want, (ver, mode))
                # A4-L01: a tree that still reports 1.6.3 is refused as the 1.7.0 candidate (and vice versa)
                for wrong in {'1.4.0-alpha.2', '1.6.2', '1.6.3', '1.7.0', '1.7.0 ', '1.7.0-rc.1', '1.7.00'} - {want}:
                    with self.assertRaisesRegex(ValueError, 'application version mismatch'):
                        x14._env_checks(A, d, {'app_version': wrong, 'frozen': False}, None, None)

    def test_gui_plan(self):
        self.assertEqual(A.GUI_2XX, A.GUI_2XX_111); self.assertEqual(A.GUI_2XX_111, A.GUI_2XX_110)
        for c in X21_IDS:
            self.assertFalse(A.gui_planned(c))                                       # A1 only (GUI: acceptance kit)
        for c in A.IDS_110:
            self.assertEqual(A.gui_planned(c), A.gui_planned(c, '0.11.3'), c)       # 0.12.0 plans what 0.11.3 planned
        self.assertEqual(len([c for c in A.PLANNED if A.gui_planned(c)]), 32)

    def test_worker_is_the_seam_module_and_routed(self):
        main = (REPO / 'src/statexplore/__main__.py').read_text(encoding='utf-8')
        self.assertIn('"--ata-pilot-x21"', main); self.assertIn('from .ata_pilot_x21 import main', main)
        self.assertIn('"statexplore.ata_pilot_x21"', (REPO / 'packaging/statexplore.spec').read_text(encoding='utf-8'))
        src = (ROOT / 'controller/adapter.py').read_text(encoding='utf-8')
        self.assertIn("seam,wf=('--ata-pilot-x21','worker/pilot_worker_x21.py') if c in x21.IDS else ('--ata-pilot-x20'", src)
        self.assertIn("dump(d/'x21_config.json',case['configuration']);cmd+=['--config',str(d/'x21_config.json')]", src)
        self.assertIn("'x20_config.json','x21_config.json',PROCESS_FILE", src)
        self.assertIn("if c in x21.IDS:return x21.evaluate(", src)
        sys.path.insert(0, str(ROOT / 'worker'))
        import pilot_worker_x21 as W
        self.assertEqual(W.X21, tuple(x21.IDS))
        self.assertEqual(W.X21_HASHES, {r['case_id']: r['dataset_sha256'] for r in x21.case_map()})
        self.assertEqual(W.ENTRIES, ENTRIES)
        # the worker never sees a reference: no oracle file name, no expected value
        text = (ROOT / 'worker/pilot_worker_x21.py').read_text(encoding='utf-8')
        for n in x21.REFERENCES:
            self.assertNotIn(n, text)

    def test_kit_texts(self):
        bk = (ROOT / 'launcher/build_kit.py').read_text(encoding='utf-8')
        self.assertIn('if not runtime.INVENTORY_BOUND_', bk)            # adapter 0.12.1: kit name of v1.7.1 (test_v0121); 0.13.0: the 1.8.0 guard (test_v0130)
        ps1 = (ROOT / 'launcher/Run_ATA_Pilot.ps1').read_text(encoding='utf-8')
        self.assertIn("'--candidate-runtime'", ps1)                       # adapter 0.12.1: v1.7.1 portable name (test_v0121)
        spec = (ROOT / 'launcher/ata_controller.spec').read_text(encoding='utf-8')
        for n in ('ATA_Contract_v1_11_0.csv', 'X21_Case_Map.csv', 'X21_Checks.csv', 'X21_References.csv',
                  'Candidate_Runtime_Inventory_1.7.0.json', 'Approved_R_Package_Additions_1.7.0.csv', '"controller.x21"',
                  'ATA_Contract_v1_10_0.csv', 'Candidate_Runtime_Inventory_1.6.0.json'):
            self.assertIn(n, spec, n)
        kit = (ROOT / 'launcher/README_KIT.txt').read_text(encoding='utf-8')
        self.assertIn('ATA-CONTRACT-1.11.0', kit); self.assertIn('57 cases', kit)       # adapter 0.12.1: v0.12.1 / v1.7.1 texts (test_v0121)
        self.assertIn('163 R packages', kit); self.assertIn('--ata-pilot-x21', kit)
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        self.assertIn('# StatExplore Application Testing Adapter v0.12.0', readme)          # its section is kept (0.12.1 on top)
        self.assertIn('# StatExplore Application Testing Adapter v0.11.3', readme)          # the 0.11.3 section is kept


class Runtime170(unittest.TestCase):
    def test_rule_table(self):
        self.assertEqual((runtime.CANDIDATE_170, runtime.RULE_CANDIDATE_170), ('1.7.0', 'CANDIDATE_INVENTORY_1.7.0'))   # RULE_CURRENT until 0.13.0 (test_v0130)
        self.assertEqual(runtime.RULES[4:6], (runtime.RULE_CANDIDATE_160, runtime.RULE_CANDIDATE_170))
        self.assertEqual(runtime.rule_files(runtime.RULE_CANDIDATE_170)[1:],
                         (runtime.INVENTORY_170, runtime.INVENTORY_PIN_170, runtime.ADDITIONS_170, runtime.ADDITIONS_PIN_170))
        # the 1.6.0 rule and pins unchanged (0.11.x legacy replay)
        self.assertEqual((runtime.INVENTORY_PIN_160, runtime.ADDITIONS_PIN_160, runtime.INVENTORY_BOUND_160),
                         ('f1d7f1a15a2b53b3d33a3215bd13c611891c5eca46cefde8f2f38104956a313d',
                          '498ebfa746834794b8d63db3e7e194fc322fab4c958b5420ecaa83fbf4acc07b', True))
        # bound at the freeze: build_inventory.py on the real 1.7.0 portable reproduced this pin exactly
        self.assertIs(runtime.INVENTORY_BOUND_170, True)

    def test_additions_extend_160_and_equal_the_v170_lock(self):
        b = runtime.ADDITIONS_170.read_bytes()
        self.assertEqual(runtime.sha_bytes(b), runtime.ADDITIONS_PIN_170)
        self.assertTrue(b.startswith(runtime.ADDITIONS_160.read_bytes()))        # the 15 rows of 1.6.0, byte-identical
        a = runtime.approved_additions(runtime.RULE_CANDIDATE_170)
        lock = json.loads((REPO / 'r/packages_v170_additions.lock.json').read_text(encoding='utf-8'))
        self.assertEqual({k: v for k, v in a.items() if k not in runtime.approved_additions(runtime.RULE_CANDIDATE_160)}, lock['packages'])
        self.assertEqual(lock['packages'], {'lavaan': '0.7-4', 'pbivnorm': '0.6.0', 'quadprog': '1.5-8', 'semTools': '0.5-10'})
        exp = runtime.expected_packages(runtime.RULE_CANDIDATE_170)
        self.assertEqual(len(exp['packages']), 163)
        for k in lock['packages']:
            self.assertNotIn(k, runtime.pins_for(runtime.RULE_CANDIDATE_160)['packages'])   # a 1.6.x run never accepts them

    def test_inventory_is_160_plus_the_v170_folders(self):
        inv = runtime.inventory(runtime.RULE_CANDIDATE_170)
        self.assertEqual(runtime.sha_file(runtime.INVENTORY_170), runtime.INVENTORY_PIN_170)
        self.assertEqual((inv['candidate'], len(inv['packages']), len(inv['files'])), ('1.7.0', 163, 8957))
        i16 = runtime.inventory(runtime.RULE_CANDIDATE_160)
        extra = sorted(set(inv['files']) - set(i16['files']))
        self.assertTrue(extra and all(k.split('/')[:2] in (['rlib', p] for p in ('lavaan', 'pbivnorm', 'quadprog', 'semTools')) for k in extra), extra[:5])
        self.assertEqual(set(i16['files']) - set(inv['files']), set())
        self.assertEqual([k for k in i16['files'] if i16['files'][k] != inv['files'][k]], [runtime.LOCK_REL])
        self.assertEqual({k: v for k, v in inv['packages'].items() if k in i16['packages']}, i16['packages'])
        self.assertEqual(inv['rscript_sha256'], i16['rscript_sha256'])           # R itself unchanged

    def test_reviewer_accepts_the_current_rule_only(self):
        inv = runtime.inventory(runtime.RULE_CURRENT)          # adapter 0.13.0: the 1.8.0 rule and its pins
        _c, _i, inv_pin, _a, add_pin = runtime.rule_files(runtime.RULE_CURRENT)
        ok = {'runtime_rule': runtime.RULE_CURRENT, 'runtime_files_verified': len(inv['files']), 'runtime_inventory_sha256': inv_pin,
              'approved_additions_sha256': add_pin, 'rscript_sha256': inv['rscript_sha256']}
        review._check_runtime_fields(ok)
        i16 = runtime.inventory(runtime.RULE_CANDIDATE_160)
        with self.assertRaisesRegex(ValueError, 'unknown runtime rule'):           # a 1.6.0-runtime run is not current evidence
            review._check_runtime_fields({**ok, 'runtime_rule': runtime.RULE_CANDIDATE_160, 'runtime_files_verified': len(i16['files']),
                                          'runtime_inventory_sha256': runtime.INVENTORY_PIN_160, 'approved_additions_sha256': runtime.ADDITIONS_PIN_160})
        with self.assertRaisesRegex(ValueError, 'file count'):
            review._check_runtime_fields({**ok, 'runtime_files_verified': len(i16['files'])})

    def test_kit_build_refused_while_provisional(self):
        src = (ROOT / 'launcher/build_kit.py').read_text(encoding='utf-8')
        self.assertIn('if not runtime.INVENTORY_BOUND_', src)                                           # adapter 0.13.0: the 1.8.0 guard
        self.assertIn("INVENTORY_BOUND_170 = True", (ROOT / 'controller/runtime.py').read_text(encoding='utf-8'))   # bound at the freeze


# ---- x21 scorer on synthetic evidence -------------------------------------------------------------------------------------
def _set_path(root, path, value):
    """Create the nested record a 'value' path reads (dict keys, 'k=v' list elements, integer list indexes)."""
    toks = path.split('|'); cur = root
    for i, t in enumerate(toks):
        last = i == len(toks) - 1
        nxt = None if last else toks[i + 1]
        make = (lambda: []) if nxt is not None and ('=' in nxt or nxt.lstrip('-').isdigit()) else (lambda: {})
        if isinstance(cur, list):
            if '=' in t:
                k, v = t.split('=', 1)
                el = next((x for x in cur if str(x.get(k)) == v), None)
                if el is None:
                    el = {k: v}; cur.append(el)
                cur = el
            else:
                j = int(t)
                while len(cur) <= j:
                    cur.append(None)
                if last:
                    cur[j] = value
                else:
                    cur[j] = cur[j] if cur[j] is not None else make(); cur = cur[j]
        elif last:
            cur[t] = value
        else:
            cur = cur.setdefault(t, make())


def _good_subs():
    """Synthetic worker records that satisfy every check row exactly (built from the pinned references, as a positive control
    of the scorer; never application output)."""
    subs = {}
    for r in x21.checks():
        s = subs.setdefault(r['case_id'], {}).setdefault(r['sub'], {'sub': r['sub'], 'status': 'ok', 'refusal': None,
                                                                     'record': {'state': 'fitted', 'converged': True, 'r_requests': 1, 'parameters': []}})
        want = r['ref'][6:] if r['ref'].startswith('EXACT:') else None
        if r['kind'] == 'refusal':
            s.update(status='RAISED', refusal={'raised': 'SemRefused', 'id': want, 'reason': 'r', 'alternative': 'a', 'message': f'r [{want}]'},
                     record={'state': None, 'parameters': None, 'r_requests': 0})
        elif r['kind'] == 'value':
            _set_path(s['record'], r['path'].partition('|')[2], json.loads(want) if want is not None else x21.ref_value(r['ref']))
    return subs


def _score(case, subs):
    ck = x21._Checks(case)
    for r in x21.checks():
        if r['case_id'] == case:
            x21._eval_row(r, subs.get(r['sub']), ck)
    return {r['check_id']: r['verdict'] for r in ck.records()}


class X21Scorer(unittest.TestCase):
    def test_contract_case_map_checks_references(self):
        rows = x21.load_contract()
        self.assertEqual(len(rows), 37); self.assertEqual({r['case_id'] for r in rows}, set(X21_IDS))
        self.assertEqual(len(x21.checks()), 570)
        self.assertEqual({r['policy'] for r in rows}, {'exact', 'abs:1e-10', 'abs:1e-6', 'abs:1e-5', 'fit:1e-6'})   # PLAN.md tiers only
        cm = x21.case_map()
        self.assertEqual([r['case_id'] for r in cm], X21_IDS)
        refs = {r['reference']: r for r in csv.DictReader(io.StringIO((ROOT / 'reference/x21/X21_References.csv').read_text(encoding='utf-8')))}
        self.assertEqual({k: v['sha256'] for k, v in refs.items()}, x21.REFERENCES)
        for k, v in refs.items():                                         # byte copies of the frozen oracle files
            x21.reference(k)
            self.assertEqual(A.sha(REPO / v['source']), v['sha256'], k)

    def test_build_script_reproduces_the_committed_files(self):
        if True:
            r = subprocess.run([sys.executable, str(ROOT / 'reference/x21/build_x21.py'), '--check'], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_bundles_are_the_v170_inputs(self):
        B = _builder()
        for r in x21.case_map():
            bundle = json.loads(x21.x17.fixture_path(r['fixture']).read_text(encoding='utf-8'))
            for name, text in bundle['datasets'].items():
                self.assertEqual(text.encode('utf-8'), (REPO / 'tests/fixtures/v170' / B.DATA[name]).read_bytes(), name)
            for sub in r['configuration']['fields']['subs']:
                self.assertIn(sub['dataset'], bundle['datasets']); self.assertIn(sub['entry'], ENTRIES)

    def test_positive_control_all_pass(self):
        subs = _good_subs()
        for c in X21_IDS:
            got = _score(c, subs[c])
            self.assertEqual(set(got.values()), {'PASS'}, (c, got))

    def test_red_controls(self):
        base = _good_subs()

        def red(case, edit, cid, also=()):
            s = copy.deepcopy(base[case]); edit(s)
            got = _score(case, s)
            self.assertEqual(got[cid], 'FAIL', (case, cid, got))
            self.assertEqual({k for k, v in got.items() if v != 'PASS'}, {cid, *also}, (case, cid))

        def par(sub, key, f, field='est'):
            def e(s):
                p = next(x for x in s[sub]['record']['parameters'] if x['key'] == key); p[field] = f(p[field])
            return e
        # tolerances bite exactly at the predeclared tier (just outside fails, just inside passes)
        red('ATA-228', par('ml_marker', 'A=~a2@1', lambda v: v + 2e-6), 'ATA-228.ml_est')
        s = copy.deepcopy(base['ATA-228']); par('ml_marker', 'A=~a2@1', lambda v: v + 5e-7)(s)
        self.assertEqual(set(_score('ATA-228', s).values()), {'PASS'})
        red('ATA-228', lambda s: s['b01_fixed_population']['record']['implied'][0].__setitem__('b1,a1', 0.272 + 2e-10), 'ATA-228.implied')
        red('ATA-228', lambda s: s['ml_marker']['record'].__setitem__('analysis_n', 1080), 'ATA-228.n')
        red('ATA-228', lambda s: s['ml_marker']['record']['fit'].__setitem__('chisq', s['ml_marker']['record']['fit']['chisq'] * (1 + 2e-6)), 'ATA-228.fit')
        red('ATA-228', lambda s: s['ml_marker']['record']['lavaan_options'].__setitem__('information', ['expected', 'expected']), 'ATA-228.options')
        red('ATA-229', par('mlr_marker', 'B=~b3@1', lambda v: v + 2e-6, 'se'), 'ATA-229.mlr_se')
        red('ATA-229', lambda s: s['mlr_marker']['record']['fit'].__setitem__('chisq.scaling.factor', 1.011819), 'ATA-229.fit_scaled')   # the old predeclared (wrong) variant
        red('ATA-230', par('wlsmv_stdlv', 'a1/t2@1', lambda v: v + 2e-5), 'ATA-230.thresholds')
        red('ATA-230', lambda s: s['wlsmv_stdlv']['record']['ordinal'].__setitem__('parameterization', 'theta'), 'ATA-230.ordinal')
        red('ATA-230', lambda s: next(i for i in s['wlsmv_stdlv']['record']['ordinal']['items'] if i['variable'] == 'b2')['levels'].pop(), 'ATA-230.levels')
        red('ATA-230', lambda s: s['ordinal_fiml_refused'].update(status='ok', refusal=None, record={'state': 'fitted', 'parameters': [], 'r_requests': 1, 'converged': True}),
            'ATA-230.fiml_refused')
        def eff(s):
            e = next(x for x in s['serial']['record']['defined_effects']['effects'] if x['name'] == 'ind_1_2'); e['se'] += 2e-6
        red('ATA-231', eff, 'ATA-231.effects')
        red('ATA-231', lambda s: s['parallel']['record']['defined_effects'].__setitem__('verified', False), 'ATA-231.effects_verified')
        red('ATA-232', par('metric', 'A=~a3@2', lambda v: v + 1e-3), 'ATA-232.metric_est')
        red('ATA-232', lambda s: s['metric']['record'].__setitem__('nobs', [601, 599]), 'ATA-232.groups')
        # C08: a reduced model fitted instead of the refusal fails; so does a refusal that still started R or returned estimates
        red('ATA-233', lambda s: s['syntax_interaction'].update(status='ok', refusal=None, record={'state': 'fitted', 'parameters': [{'key': 'b3~A@1'}], 'r_requests': 1, 'converged': True}),
            'ATA-233.refused')
        red('ATA-233', lambda s: s['imported_interaction']['record'].__setitem__('r_requests', 1), 'ATA-233.refused')
        red('ATA-233', lambda s: s['imported_interaction']['record'].__setitem__('parameters', []), 'ATA-233.refused')
        red('ATA-233', lambda s: s['syntax_interaction']['refusal'].__setitem__('id', 'sem.model.unknown_name'), 'ATA-233.refused')
        # a positive configuration that came back refused / not converged fails every one of its checks (never a silent pass)
        s = copy.deepcopy(base['ATA-229']); s['mlr_marker'].update(status='invalid', refusal={'id': 'x'})
        self.assertEqual(set(_score('ATA-229', s).values()), {'FAIL'})
        s = copy.deepcopy(base['ATA-229']); s['mlr_marker']['record']['converged'] = False
        self.assertEqual(_score('ATA-229', s)['ATA-229.fitted'], 'FAIL')
        s = copy.deepcopy(base['ATA-231']); del s['serial']
        self.assertEqual(_score('ATA-231', s)['ATA-231.effects'], 'FAIL')
        self.assertFalse(x21.close(float('nan'), 1.0, 'abs:1e-6')); self.assertFalse(x21.close(None, 1.0, 'fit:1e-6'))
        self.assertTrue(x21.close(1.0 + 9e-7, 1.0, 'abs:1e-6')); self.assertFalse(x21.close(1.0 + 1.1e-6, 1.0, 'abs:1e-6'))
        self.assertTrue(x21.close(1e-11, 0.0, 'fit:1e-6')); self.assertFalse(x21.close(True, 1, 'exact'))
        self.assertTrue(x21.close(['1', '2'], ['1', '2'], 'exact')); self.assertFalse(x21.close(['1'], ['1', '2'], 'exact'))

    def test_undeclared_check_row_refused(self):
        text = x21.CHECKS.read_text(encoding='utf-8')
        old = x21.CHECKS
        with tempfile.TemporaryDirectory() as tmp:
            for bad in (text.replace(',value,', ',magic,', 1), text + 'ATA-228,ATA-228.extra,ml_marker,value,record|x,EXACT:1,exact,undeclared\n',
                        text.replace('ATA-229,ATA-229.options', 'ATA-229,ATA-228.options', 1)):
                p = Path(tmp) / 'c.csv'; p.write_text(bad, encoding='utf-8', newline='')
                try:
                    x21.CHECKS = p
                    with self.assertRaises(x21.contract.ContractError):
                        x21.checks()
                finally:
                    x21.CHECKS = old

    def test_reference_tamper_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = x21.REFDIR
            d = Path(tmp); (d / 'b02_continuous.json').write_bytes((old / 'b02_continuous.json').read_bytes() + b' ')
            try:
                x21.REFDIR = d; x21._REF_CACHE.clear()
                with self.assertRaises(x21.contract.ContractError):
                    x21.ref_value('b02_continuous.json#single_marker|chisq')
            finally:
                x21.REFDIR = old; x21._REF_CACHE.clear()


def _builder():
    import importlib.util
    spec = importlib.util.spec_from_file_location('build_x21', ROOT / 'reference/x21/build_x21.py')
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def _live_python():
    return os.environ.get('ATA_SUITE_PYTHON') or sys.executable


@unittest.skipUnless(LIVE, 'ATA_X21_LIVE=1 not set (source mode with statexplore importable and R + r/library_v170)')
class LiveSource(unittest.TestCase):
    """The x21 worker on the candidate source with real R: what the production SEM code returns satisfies every 1.11.0 check
    (scored by the controller's own rows; the worker gets only the declared configuration).
    Freeze successor (v1.7.0): the worker and the red control run in a SUBPROCESS with the candidate source alone on
    PYTHONPATH (in the configured suite another test may already have imported an older statexplore into this process),
    with the application's interpreter (ATA_SUITE_PYTHON, the project venv, so the stdlib-only second interpreter of the
    configured suite runs it too), on the candidate's bundled R runtime when ATA_CANDIDATE_PORTABLE_DIR is set (its merged rlib holds the v1.7.0
    additions; a clean source extract has no r/library), else on the checkout's R (find_rscript, r/library)."""

    def _env(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith(('PYTHON', 'STATEXPLORE_'))}
        env.update(PYTHONPATH=os.environ.get('ATA_CANDIDATE_SRC') or str(REPO / 'src'), PYTHONIOENCODING='utf-8',
                   PYTHONDONTWRITEBYTECODE='1')
        return env

    def _runtime(self, env):
        port = os.environ.get('ATA_CANDIDATE_PORTABLE_DIR')
        if port:
            return Path(port) / 'R/bin/x64/Rscript.exe', Path(port) / 'rlib'
        r = subprocess.run([_live_python(), '-X', 'utf8', '-c', 'from statexplore.rbridge.locate import find_rscript; print(find_rscript() or "")'],
                           env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr); self.assertTrue(r.stdout.strip(), 'R not found')
        return Path(r.stdout.strip()), REPO / 'r/library'

    def test_every_case_contract_pass_on_the_candidate_source(self):
        env = self._env()
        rs, lib = self._runtime(env)
        self.assertTrue(rs.is_file(), rs); self.assertTrue((lib / 'lavaan').is_dir(), lib)
        worker = ROOT / 'worker' / 'pilot_worker_x21.py'
        with tempfile.TemporaryDirectory(prefix='x21') as tmp:
            for r in x21.case_map():
                c = r['case_id']; d = Path(tmp) / c; d.mkdir()
                cfg = d / 'x21_config.json'; cfg.write_text(json.dumps(r['configuration']), encoding='utf-8')
                p = subprocess.run([_live_python(), '-X', 'utf8', str(worker), '--case', c, '--dataset', str(x21.x17.fixture_path(r['fixture'])),
                                    '--out', str(d / 'raw'), '--rscript', str(rs), '--rlib', str(lib), '--config', str(cfg)],
                                   env=env, capture_output=True, text=True, timeout=1800)
                status = d / 'raw/worker_status.json'
                self.assertEqual(p.returncode, 0, status.read_text(encoding='utf-8') if status.is_file() else p.stderr[-2000:])
                subs = {s['sub']: s for s in json.loads((d / 'raw/routes.json').read_text(encoding='utf-8'))['subs']}
                got = _score(c, subs)
                self.assertEqual({k for k, v in got.items() if v != 'PASS'}, set(), (c, got))
                envj = json.loads((d / 'raw/environment.json').read_text(encoding='utf-8'))
                self.assertEqual(envj['worker_script_sha256'], A.WORKER_R_PIN)
                if c == 'ATA-233':
                    self.assertFalse(list((d / 'raw').glob('executed_*.R')))       # nothing was sent to R
                    # red control on the real record: a model with the interaction removed (the reduced model) is fitted
                    # by the same code and is NOT a refusal (run in the same kind of subprocess)
                    sub = dict(r['configuration']['fields']['subs'][0]); sub['syntax'] = sub['syntax'].replace(' + A:B', '')
                    spec = d / 'red_sub.json'; spec.write_text(json.dumps({'sub': sub, 'data': str(d / 'raw/data' / sub['dataset']),
                                                                           'rscript': str(rs), 'rlib': str(lib), 'out': str(d)}), encoding='utf-8')
                    code = ('import json, os, sys; s = json.load(open(sys.argv[1], encoding="utf-8")); sys.path.insert(0, sys.argv[2])\n'
                            'os.environ.update(STATEXPLORE_R_LIB=s["rlib"], R_LIBS_USER=s["rlib"], R_LIBS_SITE=s["rlib"])\n'
                            'import pilot_worker_x21 as W\n'
                            'from pathlib import Path\n'
                            'from statexplore.analysis.session import RSession\n'
                            'from statexplore.rbridge.worker import RWorker\n'
                            'with RWorker(Path(s["rscript"])) as w:\n'
                            '    ds = W._import(Path(s["data"]), s["sub"]["measures"])\n'
                            '    rec = W.run_sub(RSession(w, Path(s["out"]) / "red"), ds, s["sub"], Path(s["out"]))\n'
                            'open(Path(s["out"]) / "red_rec.json", "w", encoding="utf-8").write(json.dumps(rec, default=str))\n')
                    q = subprocess.run([_live_python(), '-X', 'utf8', '-c', code, str(spec), str(ROOT / 'worker')],
                                       env=env, capture_output=True, text=True, timeout=1800)
                    self.assertEqual(q.returncode, 0, q.stderr[-2000:])
                    rec = json.loads((d / 'red_rec.json').read_text(encoding='utf-8'))
                    self.assertEqual(_score(c, {**subs, 'syntax_interaction': rec})['ATA-233.refused'], 'FAIL')

def _pins(z):
    m = json.loads(zipfile.ZipFile(z).read('run_manifest.json'))
    return [] if m['mode'].startswith('SOURCE_') else ['--worker-sha', m['worker_sha256'], '--worker-tree-sha', m['worker_tree_sha256']]


@unittest.skipUnless(LEG113 and FIXT, 'ATA_LEGACY113_ZIPS (the pinned v1.6.3 0.11.3 archives) / ATA_FIXTURES_ZIP not set')
class Legacy0113(unittest.TestCase):
    def test_0113_archives_replay_with_legacy(self):
        from test_xver import review as spawn
        for z in LEG113:
            kind = ARCHIVES_0113[A.sha(Path(z))][1]
            for py in PYTHONS:
                rc, out, text, ver = spawn(z, '--legacy', python=py, pins=_pins(z))
                self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
                self.assertEqual((out['mode'], out['archive_adapter'], out['archive_contract'], out['runtime_rule']),
                                 ('LEGACY_STRICT_REPLAY', '0.11.3', x20.VERSION, runtime.RULE_CANDIDATE_160))
                self.assertIs(out['consistent_with_claimed_summary'], True)
                if kind == 'killed':
                    self.assertIs(out['all_cases_pass'], False)
                else:
                    self.assertIs(out['all_cases_pass'], True)
                    self.assertEqual(out['a1_status_counts'], {'CONTRACT_PASS': 49, 'REFUSAL_PASS': 2})
                    self.assertEqual(out['a3_status_counts'], {'GUI_PASS': 32})
            rc, out, text, ver = spawn(z, python=PYTHONS[-1], pins=_pins(z))          # never current evidence
            self.assertEqual(rc, 1, text[-400:]); self.assertIn('use --legacy', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
