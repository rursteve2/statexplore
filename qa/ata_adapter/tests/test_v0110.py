"""Adapter 0.11.0 (v1.6.0): ATA-CONTRACT-1.10.0 = 1.9.0 unchanged + the data-driven typed route families ATA-220 ... ATA-224
(controller/x20.py); runtime rule CANDIDATE_INVENTORY_1.6.0 (historical lock + the 1.5.0 additions + GLMMadaptive 0.9-9,
OWN-160-05; PROVISIONAL until bound); candidate 1.6.0; 0.10.1 archives (v1.5.1) replay with --legacy.

Pure part (always): versions, the inherited contract / scorers / pins unchanged, the 1.6.0 rule (additions == pin, inventory
== lock + additions, a baseline package as an addition refused, an extra or missing file refused, older rules unchanged),
the 1.10.0 contract / case map / check table / references, the x20 scorer on synthetic evidence (positive + every kind
red), the worker = the application's seam module, the A3 plan, kit texts.
Evidence part (ATA_LEGACY101_ZIPS = the pinned v1.5.1 0.10.1 archives, ATA_FIXTURES_ZIP): LEGACY_STRICT_REPLAY CONSISTENT.
"""
import copy, csv, hashlib, io, json, os, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller import adapter as A, review, runtime, x14, x19, x20  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
LEG101 = [p for p in os.environ.get('ATA_LEGACY101_ZIPS', '').split(os.pathsep) if p]
PYTHONS = [p for p in os.environ.get('ATA_XVER_PYTHONS', '').split(os.pathsep) if p] or [sys.executable]
DIGEST_0101 = '24424b801a39f002ee6df04dc90899faf124d3897330ee4f6a9dc38b72e81c17'     # the v1.5.1 ATA Pilot Kit controller
ARCHIVES_0101 = {'f71b4db859f31c6af4582bc90a757ae60cad0c4ef14e805433088e5a52149cc0': ('ATA_Pilot_20261214_055734_7f7b21fe.zip', 'source'),
                 '2a4dea95a4f456c30e4d5da867ed7846c54af88d5aff877e6a9a2513f1491dc8': ('ATA_Pilot_20261214_060227_f317699e.zip', 'frozen'),
                 '737d9ce02a3d9eb130217afc9c0e62d7be2cbad8cb329531868f5e907a2f3ccc': ('ATA_Pilot_20261214_060830_41554466.zip', 'killed')}
CONTRACT_19_PIN = 'ATA_Contract_v1_9_0.csv'


def _lf(p):
    return hashlib.sha256(Path(p).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


class Pure0110(unittest.TestCase):
    def test_versions(self):
        # adapter 0.11.1 (v1.6.1, test_v0111) moved 0.11.0 to --legacy: its candidate rule (1.6.0), contract (1.10.0), plan (51)
        # and run-manifest fields are kept; the current versions are pinned in test_v0111
        self.assertEqual((x20.VERSION, review.LEGACY['0.11.0']['contract']), ('ATA-CONTRACT-1.10.0',) * 2)   # current contract: test_v0120
        self.assertEqual((A.CANDIDATE_RULE['0.10.1'], A.CANDIDATE_RULE['0.10.0'], A.CANDIDATE_RULE['0.11.0']), ('1.5.1', '1.5.0', '1.6.0'))
        self.assertEqual(x20.IDS, ['ATA-220', 'ATA-221', 'ATA-222', 'ATA-223', 'ATA-224', 'ATA-225', 'ATA-226', 'ATA-227'])
        # adapter 0.12.0 (test_v0120): a current run plans A.IDS_111 = A.IDS_110 + ATA-228 ... ATA-233; the 1.10.0 plan is A.IDS_110
        self.assertEqual(A.PLANNED[:51], A.IDS_110); self.assertEqual(A.IDS_110, A.IDS_19 + x20.IDS)
        self.assertEqual((len(A.IDS), len(A.IDS_19), len(A.IDS_110)), (39, 43, 51))   # the 43 inherited cases preserved, 8 added (G / I / V included)
        self.assertEqual(set(review._M0110) - set(review._M0101), set(x20.FILES))
        self.assertEqual(x20.PENDING, [])                                            # round 2: nothing reserved any more

    def test_inherited_contract_unchanged(self):
        # ATA-CONTRACT-1.9.0 and every older contract file unchanged (the pins of test_v0100 / test_x19 hold too)
        self.assertEqual(len(x19.load_contract()), 38)
        self.assertEqual({k: A.sha(f) for k, f in x19.FILES.items()},
                         {'contract_x19_sha256': A.sha(ROOT / 'reference/contracts' / CONTRACT_19_PIN),
                          'x19_case_map_sha256': A.sha(ROOT / 'reference/x19/X19_Case_Map.csv')})
        from test_v0101 import SCORER_PINS, _ctl
        self.assertEqual({f: _ctl(f)[:16] for f in SCORER_PINS}, SCORER_PINS)      # every inherited scorer byte-unchanged

    def test_legacy_0101_declared(self):
        L = review.LEGACY['0.10.1']
        self.assertEqual((L['contract'], L['controller_digest'], L['manifest_keys'], L['process_records']),
                         (x19.VERSION, DIGEST_0101, review._M0101, True))
        self.assertEqual({h for h, v in review.LEGACY_ARCHIVES.items() if v.endswith('(0.10.1)')}, set(ARCHIVES_0101))
        self.assertNotEqual(A.controller_digest(), DIGEST_0101)
        self.assertNotIn(A.ADAPTER_VERSION, review.LEGACY)

    def test_gui_plan(self):
        self.assertEqual(A.GUI_2XX_110, A.GUI_2XX_19)                                # adapter 0.12.0: GUI_2XX = GUI_2XX_111 = GUI_2XX_110 (test_v0120)
        for c in x20.IDS:
            self.assertFalse(A.gui_planned(c))                                       # A1 only (GUI routes: kit case V16)
        self.assertEqual(len([c for c in A.PLANNED if A.gui_planned(c)]), 32)
        for c in A.IDS_19:
            self.assertEqual(A.gui_planned(c), A.gui_planned(c, '0.10.1'), c)

    def test_worker_is_the_seam_module_and_routed(self):
        app = ROOT.parents[1] / 'src/statexplore/ata_pilot_x20.py'
        if app.is_file():
            self.assertEqual(app.read_bytes(), (ROOT / 'worker/pilot_worker_x20.py').read_bytes())
            main = (ROOT.parents[1] / 'src/statexplore/__main__.py').read_text(encoding='utf-8')
            self.assertIn('"--ata-pilot-x20"', main)
        src = (ROOT / 'controller/adapter.py').read_text(encoding='utf-8')
        self.assertIn("('--ata-pilot-x20','worker/pilot_worker_x20.py') if c in x20.IDS", src)
        # the only extra worker argument of a 1.10.0 case is its declared configuration (never a reference / expected value)
        self.assertIn("cmd+=['--config',str(d/'x20_config.json')]", src); self.assertIn("dump(d/'x20_config.json',case['configuration'])", src)
        sys.path.insert(0, str(ROOT / 'worker'))
        import pilot_worker_x20 as W
        self.assertEqual(W.X20, tuple(x20.IDS))
        self.assertEqual(W.X20_HASHES, {r['case_id']: r['dataset_sha256'] for r in x20.case_map()})
        self.assertEqual(W.ENTRIES, ('framework', 'agreement', 'mlmed', 'mi_pooled', 'amd_partitions', 'amd_check'))

    def test_kit_texts(self):
        bk = (ROOT / 'launcher/build_kit.py').read_text(encoding='utf-8')
        self.assertIn('if not runtime.INVENTORY_BOUND_170:', bk)        # adapter 0.11.1: kit name of v1.6.1 (test_v0111); 0.12.0: the 1.7.0 guard (test_v0120)
        spec = (ROOT / 'launcher/ata_controller.spec').read_text(encoding='utf-8')
        for n in ('ATA_Contract_v1_10_0.csv', 'X20_Case_Map.csv', 'X20_Checks.csv', 'X20_References.csv',
                  'Candidate_Runtime_Inventory_1.6.0.json', 'Approved_R_Package_Additions_1.6.0.csv', '"controller.x20"'):
            self.assertIn(n, spec, n)
        kit = (ROOT / 'launcher/README_KIT.txt').read_text(encoding='utf-8')
        self.assertIn('ATA-CONTRACT-1.10.0', kit); self.assertIn('51 cases', kit)       # adapter 0.11.1: v0.11.1 text (test_v0111)
        self.assertIn('159 R packages', kit); self.assertIn('GLMMadaptive', kit)
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        self.assertIn('# StatExplore Application Testing Adapter v0.11.0', readme)      # its section is kept (0.11.1 on top)


class Runtime160(unittest.TestCase):
    def test_rule_table(self):
        # adapter 0.12.0: RULE_CURRENT is CANDIDATE_INVENTORY_1.7.0 (test_v0120); the 1.6.0 rule keeps its name, files and pins
        self.assertEqual((runtime.CANDIDATE_160, runtime.RULE_CANDIDATE_160), ('1.6.0', 'CANDIDATE_INVENTORY_1.6.0'))
        self.assertEqual(runtime.RULES[:5], (runtime.RULE_ACCEPTED, runtime.RULE_CANDIDATE, runtime.RULE_CANDIDATE_A6,
                                             runtime.RULE_CANDIDATE_150, runtime.RULE_CANDIDATE_160))
        self.assertEqual(runtime.rule_files(runtime.RULE_CANDIDATE_160)[1:],
                         (runtime.INVENTORY_160, runtime.INVENTORY_PIN_160, runtime.ADDITIONS_160, runtime.ADDITIONS_PIN_160))
        # every older rule and pin unchanged
        self.assertEqual((runtime.BASELINE_LOCK_PIN, runtime.INVENTORY_PIN_150, runtime.ADDITIONS_PIN_150, runtime.INVENTORY_BOUND_150),
                         ('812edbf6d075e952196c798ed40a95b10b3d622c147d68f8493621bee0c84823',
                          '51e78a3991b27e45f711e49cedd2cbd8b0794368a0e8a398c3650521a9006e66',
                          '757d5909f360dfb07e01a212038e8abf90d2384212adfbf65fda27a08d32b936', True))

    def test_additions_equal_pin_and_extend_150(self):
        b = runtime.ADDITIONS_160.read_bytes()
        self.assertEqual(runtime.sha_bytes(b), runtime.ADDITIONS_PIN_160)
        self.assertTrue(b.startswith(runtime.ADDITIONS_150.read_bytes()))          # the 14 rows of 1.5.0, byte-identical
        self.assertEqual(b[len(runtime.ADDITIONS_150.read_bytes()):],
                         b'GLMMadaptive,0.9-9,v1.6.0 S07/X04 (owner D1): AGHQ GLMM routes L04/L05/L10\n')
        a = runtime.approved_additions(runtime.RULE_CANDIDATE_160)
        self.assertEqual(a, {**runtime.approved_additions(runtime.RULE_CANDIDATE_150), 'GLMMadaptive': '0.9-9'})
        # the additions lock of the build (r/packages_v160_additions.lock.json) names exactly the same package / version
        lock = json.loads((ROOT.parents[1] / 'r/packages_v160_additions.lock.json').read_text(encoding='utf-8'))
        self.assertEqual(lock['packages'], {'GLMMadaptive': '0.9-9'})
        exp = runtime.expected_packages(runtime.RULE_CANDIDATE_160)
        self.assertEqual((len(exp['packages']), exp['packages']['GLMMadaptive']), (159, '0.9-9'))
        self.assertNotIn('GLMMadaptive', runtime.pins_for(runtime.RULE_CANDIDATE_150)['packages'])   # a 1.5.x run never accepts it

    def test_inventory_is_lock_plus_additions(self):
        inv = runtime.inventory(runtime.RULE_CANDIDATE_160)
        self.assertEqual(runtime.sha_file(runtime.INVENTORY_160), runtime.INVENTORY_PIN_160)
        self.assertEqual((inv['candidate'], len(inv['packages']), len(inv['files'])), ('1.6.0', 159, 8882))
        i15 = runtime.inventory(runtime.RULE_CANDIDATE_150)
        extra = sorted(set(inv['files']) - set(i15['files']))
        self.assertTrue(extra and all(k.startswith('rlib/GLMMadaptive/') for k in extra), extra[:5])
        self.assertEqual(set(i15['files']) - set(inv['files']), set())
        self.assertEqual([k for k in i15['files'] if i15['files'][k] != inv['files'][k]], [runtime.LOCK_REL])
        self.assertEqual({k: v for k, v in inv['packages'].items() if k != 'GLMMadaptive'}, i15['packages'])
        # bound by the integrator: build_inventory.py on the real 1.6.0 portable reproduced this pin exactly
        self.assertIs(runtime.INVENTORY_BOUND_160, True)

    def test_addition_naming_a_baseline_package_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / 'add.csv'
            bad.write_bytes(runtime.ADDITIONS_160.read_bytes() + b'lme4,9.9-9,not an addition\n')
            old = (runtime.ADDITIONS_160, runtime.ADDITIONS_PIN_160)
            try:
                runtime.ADDITIONS_160, runtime.ADDITIONS_PIN_160 = bad, runtime.sha_file(bad)
                with self.assertRaisesRegex(runtime.RuntimeInventoryError, 'baseline package'):
                    runtime.expected_packages(runtime.RULE_CANDIDATE_160)
            finally:
                runtime.ADDITIONS_160, runtime.ADDITIONS_PIN_160 = old
            with self.assertRaisesRegex(runtime.RuntimeInventoryError, 'differs from its pin'):   # any edit of the pinned list
                old = runtime.ADDITIONS_160
                try:
                    runtime.ADDITIONS_160 = bad; runtime.approved_additions(runtime.RULE_CANDIDATE_160)
                finally:
                    runtime.ADDITIONS_160 = old

    def test_extra_or_missing_runtime_file_refused(self):
        """verify_candidate on a synthetic runtime tree whose files equal the inventory except one extra / one missing file:
        refused before any Alpha.2 comparison (disk == inventory is checked first)."""
        inv = runtime.inventory(runtime.RULE_CURRENT)
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            some = sorted(inv['files'])[:3]
            (base / 'R/bin/x64').mkdir(parents=True); (base / 'rlib').mkdir()
            for rel in some:
                (base / rel).parent.mkdir(parents=True, exist_ok=True); (base / rel).write_bytes(b'x')
            (base / 'rlib/unapproved.txt').write_bytes(b'x')
            with self.assertRaisesRegex(runtime.RuntimeInventoryError, 'unexpected runtime files|missing'):
                runtime.verify_candidate(Path(tmp) / 'none.zip', base / 'R/bin/x64/Rscript.exe', base / 'rlib', runtime.RULE_CURRENT)

    def test_reviewer_refuses_a_150_run_as_current(self):
        i15 = runtime.inventory(runtime.RULE_CANDIDATE_150)
        old = {'runtime_rule': runtime.RULE_CANDIDATE_150, 'runtime_files_verified': len(i15['files']),
               'runtime_inventory_sha256': runtime.INVENTORY_PIN_150, 'approved_additions_sha256': runtime.ADDITIONS_PIN_150,
               'rscript_sha256': i15['rscript_sha256']}
        with self.assertRaises(ValueError):
            review._check_runtime_fields(old)
        inv = runtime.inventory(runtime.RULE_CURRENT)       # adapter 0.12.0: the current rule is 1.7.0 (its pins; test_v0120 refuses 1.6.0 too)
        _c, _i, inv_pin, _a, add_pin = runtime.rule_files(runtime.RULE_CURRENT)
        review._check_runtime_fields({'runtime_rule': runtime.RULE_CURRENT, 'runtime_files_verified': len(inv['files']),
                                      'runtime_inventory_sha256': inv_pin,
                                      'approved_additions_sha256': add_pin, 'rscript_sha256': inv['rscript_sha256']})


# ---- x20 scorer on synthetic evidence ---------------------------------------------------------------------------------------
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
                cur = el if not last else cur
                if last:
                    raise AssertionError('a k=v token cannot be the last one')
            else:
                j = int(t)
                while len(cur) <= j:
                    cur.append(None)
                if last:
                    cur[j] = value
                else:
                    cur[j] = cur[j] if cur[j] is not None else make(); cur = cur[j]
        else:
            if last:
                cur[t] = value
            else:
                cur = cur.setdefault(t, make())


def _good_subs():
    """Synthetic worker records that satisfy every check row exactly (built from the pinned references, as a positive control
    of the scorer; never application output)."""
    subs = {}
    for r in x20.checks():
        s = subs.setdefault(r['case_id'], {}).setdefault(r['sub'], {'sub': r['sub'], 'status': 'ok', 'refusal': None, 'tables': [],
                                                                     'n_used': None, 'route': None, 'typed': None})
        want = r['ref'][6:] if r['ref'].startswith('EXACT:') else None
        if r['kind'] == 'refusal':
            s.update(status='RAISED', refusal={'raised': 'RouteRefusal', 'id': want, 'message': f'[{want}] reason. Supported alternative: x'})
        elif r['kind'] == 'typed':
            sc, cap = want.split('|'); s['typed'] = {'schema': sc, 'capability_id': cap, 'verify_stored': True}
        elif r['kind'] == 'route':
            s['route'] = want
        elif r['kind'] == 'n_used':
            s['n_used'] = x20.ref_value(r['ref'])
        elif r['kind'] == 'value':
            head, _, rest = r['column'].partition('|')
            _set_path(s.setdefault(head, {}), rest, want if want is not None else x20.ref_value(r['ref']))
        else:
            t = next((t for t in s['tables'] if t['name'] == r['table']), None)
            if t is None:
                t = {'name': r['table'], 'columns': [], 'rows': []}; s['tables'].append(t)
            vals = [want] if r['kind'] == 'cell' else x20.ref_value(r['ref'])
            vals = vals if isinstance(vals, list) else [vals]
            cols = r['column'].split(',')
            if r['row'] == '*' or ':' in r['row']:
                a0 = int(r['row'].split(':')[0]) if ':' in r['row'] else 0
                pairs = [(cols[0], a0 + i, v) for i, v in enumerate(vals)]
            else:
                pairs = [(c, int(r['row']), v) for c, v in zip(cols, vals)]
            for c, i, v in pairs:
                if c not in t['columns']:
                    t['columns'].append(c); [row.append(None) for row in t['rows']]
                while len(t['rows']) <= i:
                    t['rows'].append([None] * len(t['columns']))
                t['rows'][i][t['columns'].index(c)] = v
    return subs


def _score(case, subs):
    ck = x20._Checks(case)
    for r in x20.checks():
        if r['case_id'] == case:
            x20._eval_row(r, subs.get(r['sub']), ck)
    return {r['check_id']: r['verdict'] for r in ck.records()}


class X20Scorer(unittest.TestCase):
    def test_contract_case_map_checks_references(self):
        rows = x20.load_contract()
        self.assertEqual(len(rows), 50); self.assertEqual({r['case_id'] for r in rows}, set(x20.IDS))
        self.assertEqual(len(x20.checks()), 113)
        cm = x20.case_map()
        self.assertEqual([r['case_id'] for r in cm], x20.IDS)
        for name in x20.REFERENCES:
            x20.reference(name)                                           # every pinned reference verifies
        refs = {r['reference']: r for r in csv.DictReader(io.StringIO((ROOT / 'reference/x20/X20_References.csv').read_text(encoding='utf-8')))}
        self.assertEqual({k: v['sha256'] for k, v in refs.items()}, x20.REFERENCES)
        repo = ROOT.parents[1]
        for k, v in refs.items():                                         # byte copies of the campaign files
            src = repo / v['source']
            if src.is_file():
                self.assertEqual(A.sha(src), v['sha256'], k)
        for r in cm:                                                       # every bundle dataset = the campaign CSV bytes
            bundle = json.loads(x20.x17.fixture_path(r['fixture']).read_text(encoding='utf-8'))
            for sub in r['configuration']['fields']['subs']:
                self.assertIn(sub['dataset'], bundle['datasets'])
                self.assertIn(sub['entry'], ('framework', 'agreement', 'mlmed', 'mi_pooled', 'amd_partitions', 'amd_check'))

    def test_build_script_reproduces_the_committed_files(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            before = {p: A.sha(p) for p in list((ROOT / 'reference/x20').rglob('*.*')) + [x20.CONTRACT] if p.is_file() and p.suffix != '.py'}
            r = subprocess.run([sys.executable, str(ROOT / 'reference/x20/build_x20.py')], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual({p: A.sha(p) for p in before}, before)

    def test_positive_control_all_pass(self):
        subs = _good_subs()
        for c in x20.IDS:
            got = _score(c, subs[c])
            self.assertEqual(set(got.values()), {'PASS'}, (c, got))

    def test_red_controls(self):
        base = _good_subs()

        def red(case, edit, cid, also=()):
            s = copy.deepcopy(base[case]); edit(s)
            got = _score(case, s)
            self.assertEqual(got[cid], 'FAIL', (case, cid, got))
            self.assertEqual({k for k, v in got.items() if v != 'PASS'}, {cid, *also}, (case, cid))

        def cell(sub, table, col, i, f):
            def e(s):
                t = next(t for t in s[sub]['tables'] if t['name'] == table); j = t['columns'].index(col); t['rows'][i][j] = f(t['rows'][i][j])
            return e
        red('ATA-220', cell('alpha_feldt', 'Reliability coefficients', 'estimate', 0, lambda v: v + 2e-9), 'ATA-220.alpha', ('ATA-220.alpha_native',))
        red('ATA-220', lambda s: s['alpha_feldt']['typed'].__setitem__('verify_stored', False), 'ATA-220.typed')
        red('ATA-220', lambda s: s['alpha_feldt'].__setitem__('n_used', 293), 'ATA-220.n')
        red('ATA-220', lambda s: s['kr_non_binary']['refusal'].__setitem__('id', 'r07.kr.other'), 'ATA-220.refusal')
        red('ATA-221', lambda s: s['kappa_nominal'].__setitem__('route', 'A01.cohen.weighted'), 'ATA-221.kappa_route')
        red('ATA-221', cell('icc_twoway_agreement', 'Intraclass correlation', 'ci_low', 0, lambda v: v + 1e-5), 'ATA-221.icc_numpy', ('ATA-221.icc_native',))
        red('ATA-222', lambda s: s['pca_correlation']['tables'][0]['rows'].pop(), 'ATA-222.percent', ('ATA-222.cumulative',))
        red('ATA-223', cell('nb2_ri_aghq', 'Model fit', 'engine', 0, lambda v: 'glmer.nb'), 'ATA-223.nb2_engine')
        red('ATA-223', cell('crossed_reml', 'Fixed effects', 'se', 1, lambda v: v * 1.01), 'ATA-223.crossed_se')
        red('ATA-224', lambda s: s['units_undeclared'].update(status='ok', refusal=None), 'ATA-224.refusal')
        def con(s):
            c = next(x for x in s['K1_contrasts']['record']['custom']['contrasts'] if x['id'] == 'C2'); c['qbar'] += 1e-8
        red('ATA-226', con, 'ATA-226.contrasts')
        red('ATA-226', lambda s: s['K1_contrasts']['record'].__setitem__('schema', 'sx-mi-pooled-result/1.0'), 'ATA-226.schema')
        red('ATA-226', lambda s: s['route_without_coefficients']['record']['custom'].__setitem__('capability_id', 'x'), 'ATA-226.refusal')
        def part(s):
            p = next(x for x in s['binary_cluster_parts']['record']['parts'] if x['part'] == '3'); p['test'] = p['test'][1:]
        red('ATA-227', part, 'ATA-227.partitions')
        red('ATA-225', lambda s: s['med111_fixed']['values']['routes'].__setitem__(1, 'M01.med111.random.between'), 'ATA-225.routes')
        red('ATA-225', lambda s: s['med111_fixed']['values']['mlmed']['quantities'].__setitem__('ind.within', 0.2), 'ATA-225.indirect')
        # a positive configuration that came back refused fails every one of its checks (never a silent pass)
        s = copy.deepcopy(base['ATA-224']); s['quadratic_ri_ml'].update(status='invalid', refusal={'id': 'x'})
        got = _score('ATA-224', s)
        self.assertEqual({k for k, v in got.items() if v == 'FAIL'}, {'ATA-224.typed', 'ATA-224.n', 'ATA-224.beta', 'ATA-224.se'})
        # a missing sub-configuration is a FAIL, a missing table too; NaN never passes
        s = copy.deepcopy(base['ATA-222']); del s['pca_correlation']
        self.assertEqual(_score('ATA-222', s)['ATA-222.percent'], 'FAIL')
        self.assertFalse(x20.close(float('nan'), 1.0, 'cf:1e-10')); self.assertFalse(x20.close(None, 1.0, 'rel:1e-3'))
        self.assertTrue(x20.close(1.0 + 1e-11, 1.0, 'cf:1e-10')); self.assertFalse(x20.close(1.0 + 1e-9, 1.0, 'cf:1e-10'))

    def test_undeclared_check_row_refused(self):
        text = x20.CHECKS.read_text(encoding='utf-8')
        old = x20.CHECKS
        with tempfile.TemporaryDirectory() as tmp:
            for bad in (text.replace(',number,', ',magic,', 1), text + 'ATA-220,ATA-220.extra,alpha_feldt,typed,,,,EXACT:x|y,exact,undeclared\n',
                        text.replace('ATA-221,ATA-221.kappa_route', 'ATA-221,ATA-220.kappa_route', 1)):
                p = Path(tmp) / 'c.csv'; p.write_text(bad, encoding='utf-8', newline='')
                try:
                    x20.CHECKS = p
                    with self.assertRaises(x20.contract.ContractError):
                        x20.checks()
                finally:
                    x20.CHECKS = old


def _pins(z):
    m = json.loads(zipfile.ZipFile(z).read('run_manifest.json'))
    return [] if m['mode'].startswith('SOURCE_') else ['--worker-sha', m['worker_sha256'], '--worker-tree-sha', m['worker_tree_sha256']]


@unittest.skipUnless(LEG101 and FIXT, 'ATA_LEGACY101_ZIPS (the pinned v1.5.1 0.10.1 archives) / ATA_FIXTURES_ZIP not set')
class Legacy0101(unittest.TestCase):
    def test_0101_archives_replay_with_legacy(self):
        from test_xver import review as spawn
        for z in LEG101:
            kind = ARCHIVES_0101[A.sha(Path(z))][1]
            for py in PYTHONS:
                rc, out, text, ver = spawn(z, '--legacy', python=py, pins=_pins(z))
                self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
                self.assertEqual((out['mode'], out['archive_adapter'], out['archive_contract'], out['runtime_rule']),
                                 ('LEGACY_STRICT_REPLAY', '0.10.1', x19.VERSION, runtime.RULE_CANDIDATE_150))
                self.assertIs(out['consistent_with_claimed_summary'], True)
                if kind == 'killed':
                    self.assertIs(out['all_cases_pass'], False)
                else:
                    self.assertIs(out['all_cases_pass'], True)
                    self.assertEqual(out['a1_status_counts'], {'CONTRACT_PASS': 41, 'REFUSAL_PASS': 2})
                    self.assertEqual(out['a3_status_counts'], {'GUI_PASS': 32})
            rc, out, text, ver = spawn(z, python=PYTHONS[-1], pins=_pins(z))          # never current evidence
            self.assertEqual(rc, 1, text[-400:]); self.assertIn('use --legacy', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
