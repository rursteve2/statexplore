"""AUD-ATA3-01 cross-version controls XVER-01..07 (directive SX-REV4-W0W1-01, section 4.1).

The reviewer is run as a separate process under every interpreter listed in ATA_XVER_PYTHONS (os.pathsep-separated;
the developer runs CPython 3.11 and 3.13). Archives:
  ATA_FIXTURES_ZIP       StatExplore_Permanent_Fixtures_v0.16.0.zip
  ATA_QA3_ARCHIVE        the pinned QA-ATA.3 owner-kit archive ATA_Pilot_20261130_122223_a30a5377.zip (adapter 0.3.1)
  ATA_KILLED_ARCHIVE     the QA-ATA.3 SR04 archive with killed workers (adapter 0.3.1)
  ATA_CURRENT_ARCHIVE    a FROZEN QA pilot archive written by THIS adapter (fresh evidence, A1 + A3); before the frozen
                         candidate exists, a candidate-source pilot of THIS adapter (reviewed without QA pins: its mode
                         is SOURCE_CANDIDATE_UNACCEPTED, which the reviewer checks against the absence of pins)
  ATA_CURRENT_KILLED     an archive written by THIS adapter (frozen, or candidate-source as above) in which real
                         workers were killed by the controller (SR04 / short --timeout)
  ATA_FROZEN_CONTROLLER  ATA_Controller.exe of the kit, reviewed as a further runtime (optional in a source-only run)
  ATA_REQUIRE_FROZEN     1 = QUALIFICATION run (BETA2-AUD-04): the frozen controller, the frozen ATA_CURRENT_ARCHIVE /
                         ATA_CURRENT_KILLED with their QA pins and a second interpreter are REQUIRED - a missing or
                         source-mode one fails (QualificationEvidence; the archive-dependent tests then run and fail
                         instead of skipping). Otherwise the run is SOURCE-ONLY and is not qualification evidence.
  ATA_CURRENT_QA_SHA256 / ATA_CURRENT_TREE_SHA256  the trust anchors of the QA program the CURRENT archives ran (published
                         outside the archive, e.g. the kit's RELEASE_HASHES.txt); required with ATA_CURRENT_ARCHIVE /
                         ATA_CURRENT_KILLED (adapter 0.4.4: the W0 QA-ATA3 pins below apply only to the historical archives)
Without them the tests are SKIPPED (never counted as passed). XVER-00 and XVER-06 need no archive.
"""
import ast, copy, hashlib, json, math, os, shutil, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from controller import pf034c, contract  # noqa: E402

FIXT = os.environ.get('ATA_FIXTURES_ZIP')
QA3 = os.environ.get('ATA_QA3_ARCHIVE')
KILLED = os.environ.get('ATA_KILLED_ARCHIVE')
CURRENT = os.environ.get('ATA_CURRENT_ARCHIVE')
CURRENT_KILLED = os.environ.get('ATA_CURRENT_KILLED')
FROZEN = os.environ.get('ATA_FROZEN_CONTROLLER')
PYTHONS = [p for p in os.environ.get('ATA_XVER_PYTHONS', '').split(os.pathsep) if p] or [sys.executable]
QA_SHA = '350609a0c29b91e65a03ce810c4ee135feadd1a14bcaae07c9c67bd0be1afdcb'    # W0 QA-ATA3 program (historical archives)
TREE_SHA = '48ff6601e84020537c182f56919de704feeb4a4b46a9633ab1f34cd789c1d8a0'
FROZEN_ARGS = ['--worker-sha', QA_SHA, '--worker-tree-sha', TREE_SHA]
CURRENT_QA_SHA = os.environ.get('ATA_CURRENT_QA_SHA256')
CURRENT_TREE_SHA = os.environ.get('ATA_CURRENT_TREE_SHA256')
REQUIRE_FROZEN = os.environ.get('ATA_REQUIRE_FROZEN') == '1'
FROZEN_MODE = 'FROZEN_QA_PILOT_UNACCEPTED_HOST'


_VERSIONS = {}


def interpreter_problem():
    """BETA2-RA-04: '' when ATA_XVER_PYTHONS names at least two DIFFERENT interpreters - distinct resolved paths and
    distinct major.minor versions (the cross-version claim is 3.11 + 3.13); otherwise the reason."""
    paths = {os.path.normcase(os.path.realpath(p)) for p in PYTHONS}
    if len(paths) < len(PYTHONS) or len(paths) < 2:
        return f'ATA_XVER_PYTHONS must name at least two different interpreters (distinct resolved paths): {PYTHONS}'
    for p in PYTHONS:
        if p not in _VERSIONS:
            try:
                r = subprocess.run([p, '-c', 'import sys;print("%d.%d" % sys.version_info[:2])'], capture_output=True,
                                   text=True, timeout=120)
                _VERSIONS[p] = r.stdout.strip() if r.returncode == 0 else None
            except OSError:
                _VERSIONS[p] = None
    vers = [_VERSIONS[p] for p in PYTHONS]
    if None in vers:
        return f'an interpreter of ATA_XVER_PYTHONS does not run: {dict(zip(PYTHONS, vers))}'
    if len(set(vers)) < 2:
        return f'ATA_XVER_PYTHONS interpreters must differ in major.minor version: {dict(zip(PYTHONS, vers))}'
    return ''


def qualification_problems():
    """BETA2-AUD-04: every reason this environment is NOT a qualification run of the frozen candidate ([] = it is)."""
    out = []
    if not FIXT:
        out.append('ATA_FIXTURES_ZIP not set')
    if not (FROZEN and os.path.isfile(FROZEN)):
        out.append('ATA_FROZEN_CONTROLLER (the frozen ATA_Controller.exe of this kit) not set or not found')
    for name, path in (('ATA_CURRENT_ARCHIVE', CURRENT), ('ATA_CURRENT_KILLED', CURRENT_KILLED)):
        if not (path and os.path.isfile(path)):
            out.append(f'{name} not set or not found')
            continue
        with zipfile.ZipFile(path) as z:
            m = json.loads(z.read('run_manifest.json'))
        from controller.adapter import ADAPTER_VERSION
        if m.get('adapter') != ADAPTER_VERSION or m.get('mode') != FROZEN_MODE:
            out.append(f'{name} is adapter {m.get("adapter")} / mode {m.get("mode")}, not a frozen archive of adapter '
                       f'{ADAPTER_VERSION} ({FROZEN_MODE})')
    if not (CURRENT_QA_SHA and CURRENT_TREE_SHA):
        out.append('ATA_CURRENT_QA_SHA256 / ATA_CURRENT_TREE_SHA256 (the frozen QA program pins) not set')
    why = interpreter_problem()
    if why:
        out.append(why)
    return out


def _require_frozen(what):
    if REQUIRE_FROZEN:
        raise RuntimeError(f'ATA_REQUIRE_FROZEN=1 (qualification run): {what}')


def written_by_this_adapter(archive):
    from controller.adapter import ADAPTER_VERSION
    with zipfile.ZipFile(archive) as z:
        return json.loads(z.read('run_manifest.json')).get('adapter') == ADAPTER_VERSION


def source_mode(archive):
    """A candidate-source / baseline-source archive (no QA program pins exist for it); decided by the manifest's mode.
    Choosing no pins never weakens the review: the reviewer requires mode SOURCE_* exactly when no pins are given."""
    with zipfile.ZipFile(archive) as z:
        return str(json.loads(z.read('run_manifest.json')).get('mode', '')).startswith('SOURCE_')


def qa_sha_for(adapter_version):
    """The QA program pin to review an archive of this adapter version with: the current QA program (outside trust anchor
    from the environment) for archives of THIS adapter, the W0 QA-ATA3 program otherwise. Choosing by the archive's
    adapter label never weakens the review: a wrong label meets a pin that does not match and is rejected."""
    from controller.adapter import ADAPTER_VERSION
    if adapter_version != ADAPTER_VERSION:
        return QA_SHA
    if CURRENT and source_mode(CURRENT):
        _require_frozen(f'ATA_CURRENT_ARCHIVE {CURRENT} is a source-mode archive')
        return None
    if not CURRENT_QA_SHA:
        raise RuntimeError('ATA_CURRENT_QA_SHA256 must be set to review an archive of this adapter')
    return CURRENT_QA_SHA


def frozen_args(archive):
    if source_mode(archive):       # a source-mode archive (of any adapter label) has no QA program pins
        if written_by_this_adapter(archive):    # historical source archives keep their own (pinned) contracts
            _require_frozen(f'{archive} is a source-mode archive of this adapter')
        return []
    if not written_by_this_adapter(archive):
        return FROZEN_ARGS
    if not (CURRENT_QA_SHA and CURRENT_TREE_SHA):
        raise RuntimeError('ATA_CURRENT_QA_SHA256 / ATA_CURRENT_TREE_SHA256 must be set to review an archive of this adapter')
    return ['--worker-sha', CURRENT_QA_SHA, '--worker-tree-sha', CURRENT_TREE_SHA]


def review(archive, *extra, python=None, frozen_exe=None, pins=None):
    """Run the reviewer as its own process; return (exit code, parsed JSON or None, stdout, interpreter version). `pins`:
    the QA program pins to review with (default: by the archive's adapter, frozen_args); a mutated copy passes the pins of
    the original archive it was made from."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('PYTHON')}
    if frozen_exe:
        cmd, ver = [frozen_exe, 'review', str(archive), FIXT, *(pins if pins is not None else frozen_args(archive)), *extra], 'frozen'
    else:
        cmd = [python, '-X', 'utf8', str(ROOT / 'controller/review.py'), str(archive), FIXT, *(pins if pins is not None else frozen_args(archive)), *extra]
        ver = subprocess.run([python, '-c', 'import sys;print(sys.version.split()[0])'], capture_output=True, text=True).stdout.strip()
    p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', env=env, timeout=900)
    out = None
    if '{' in p.stdout:
        try:
            out = json.loads(p.stdout[p.stdout.index('{'):p.stdout.rindex('}') + 1])
        except ValueError:
            out = None
    return p.returncode, out, p.stdout + p.stderr, ver


def runtimes():
    if not FROZEN:
        _require_frozen('ATA_FROZEN_CONTROLLER is not set: the frozen controller is a required runtime')
    if REQUIRE_FROZEN:
        why = interpreter_problem()
        if why:
            _require_frozen(why)
    return [dict(python=py) for py in PYTHONS] + ([dict(frozen_exe=FROZEN)] if FROZEN else [])


def rezip(src_dir, dest):
    """Re-pack an evidence tree with a recomputed manifest (an attacker can always do that)."""
    src_dir = Path(src_dir)
    fs = sorted(p for p in src_dir.rglob('*') if p.is_file() and p.name != 'RESULT_SHA256SUMS.txt')
    (src_dir / 'RESULT_SHA256SUMS.txt').write_text(''.join(
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(src_dir).as_posix()}\n' for p in fs), encoding='utf-8')
    with zipfile.ZipFile(dest, 'w') as z:
        for p in sorted(src_dir.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(src_dir).as_posix())
    return dest


def jedit(path, fn):
    d = json.loads(path.read_text(encoding='utf-8'))
    r = fn(d)
    path.write_text(json.dumps(d if r is None else r, indent=2), encoding='utf-8')


class Arithmetic(unittest.TestCase):
    """XVER-00 (ATA-ARITH-1): the PF034C scoring uses explicit left-to-right double summation only."""

    def test_no_builtin_sum_pow_or_fsum_in_pf034c(self):
        tree = ast.parse((ROOT / 'controller/pf034c.py').read_text(encoding='utf-8'))
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                self.assertNotIn(n.func.id, ('sum', 'pow'), f'built-in {n.func.id}() at line {n.lineno}')
            if isinstance(n, ast.Attribute):
                self.assertNotIn(n.attr, ('fsum', 'prod', 'sumprod', 'pow', 'exp', 'log', 'sqrt'), f'math.{n.attr} at line {n.lineno}')
            if isinstance(n, ast.BinOp):
                self.assertNotIsInstance(n.op, ast.Pow, f'** at line {n.lineno}')

    def test_seqsum_is_left_to_right_not_compensated(self):
        # Neumaier (CPython >= 3.12 sum) gives 1.0; left-to-right double addition gives 0.0
        self.assertEqual(pf034c._seqsum([1e16, 1.0, -1e16]), 0.0)
        self.assertEqual(pf034c._seqsum([0.1] * 10), 0.9999999999999999)
        self.assertEqual(pf034c._seqsum([]), 0.0)
        self.assertEqual(math.copysign(1, pf034c._seqsum([-0.0])), 1.0)     # as CPython 3.11: 0.0 + -0.0 = 0.0
        acc = 0.0
        vals = [(-1) ** i * (i * 0.37) ** 3 / 7 for i in range(500)]
        for v in vals:
            acc += v
        self.assertEqual(pf034c._seqsum(iter(vals)), acc)

    def test_native_values_must_be_json_numbers(self):
        # XVER-05 type-invalid: a string / boolean / null native value is rejected, never coerced by float()
        for bad in ('11.95', True, None):
            with self.assertRaises(ValueError):
                pf034c._num(bad, 'scale')
        self.assertEqual(pf034c._num(3, 'scale'), 3.0)


class Boundaries(unittest.TestCase):
    """XVER-06: predetermined verdicts at and around the frozen tolerance boundary, on every runtime."""

    PROBE = r'''
import json, math, sys
sys.path.insert(0, sys.argv[1])
from controller import contract
cases = json.loads(sys.argv[2])
out = []
for a, e, at, rt in cases:
    a = float(a); e = float(e)
    ok, err, allowed = contract._numeric(a, e, at, rt)
    out.append([bool(ok) and math.isfinite(a), repr(err), repr(allowed)])
print(json.dumps(out))
'''

    def cases(self):
        e, at, rt = 11.954135848542336, 1e-6, 2e-6
        allowed = at + rt * abs(e)
        c = [(1.5, 1.0, 0.5, 0.0),                                    # error exactly 0.5 = allowed (exact in binary): PASS
             (math.nextafter(1.5, math.inf), 1.0, 0.5, 0.0),          # one ulp outside the boundary: FAIL
             (e + 0.5 * allowed, e, at, rt), (e + 2 * allowed, e, at, rt),          # well inside / outside
             (-0.002592647828466684, -0.0025926478284667718, 1e-7, 1e-4),         # negative, inside
             (-0.0025, -0.0025926478284667718, 1e-7, 1e-4),                       # negative, outside
             (1e-300, 0.0, 1e-12, 0.0), (2e-12, 0.0, 1e-12, 0.0),                 # near zero inside / outside
             (5e-324, 0.0, 0.0, 0.0),                                             # subnormal vs exact zero: FAIL
             (-91.48233015104119, -91.482330151041197, 1e-9, 1e-9),               # log10 p scale, inside
             ('nan', 1.0, 1.0, 1.0), ('inf', 1.0, 1.0, 1.0), ('-inf', 1.0, 1.0, 1.0)]
        want = [True, False, True, False, True, False, True, False, False, True, False, False, False]   # predetermined
        return c, want

    def test_verdicts_identical_and_predetermined_on_every_runtime(self):
        c, want = self.cases()
        results = []
        for py in PYTHONS:
            p = subprocess.run([py, '-c', self.PROBE, str(ROOT), json.dumps([[str(x) if isinstance(x, str) else x for x in r] for r in c])],
                               capture_output=True, text=True, timeout=120)
            self.assertEqual(p.returncode, 0, p.stderr)
            results.append(json.loads(p.stdout))
        for r in results[1:]:
            self.assertEqual(r, results[0], 'verdict / error / allowed error differ between runtimes')
        self.assertEqual([x[0] for x in results[0]], want)


@unittest.skipUnless(FIXT and QA3, 'ATA_FIXTURES_ZIP / ATA_QA3_ARCHIVE not set')
class PF034CProduction(unittest.TestCase):
    """XVER-03 / 06 on the production PF034C scorer with the pinned archive's real ATA-008 data (FABLE-W0C-09)."""

    def setUp(self):
        import csv, io
        with zipfile.ZipFile(QA3) as z:
            self.rows = list(csv.DictReader(io.TextIOWrapper(z.open('cases/ATA-008/input.csv'), encoding='utf-8-sig')))
            self.cap = json.loads(z.read('cases/ATA-008/raw/capture.json'))
            self.cfg = json.loads(z.read('cases/ATA-008/raw/configuration.json'))
            self.claimed = [r for r in json.loads(z.read('checks.json')) if r['case_id'] == 'ATA-008']
        self.orig = pf034c.original_tolerances(FIXT)
        self.names = contract._native_names(self.cap, self.cfg, 'coef_names')

    def score(self, native):
        return {r['reference_key']: r for r in pf034c.evaluate(self.rows, native, self.names, self.orig)}

    def test_unmodified_evidence_reproduces_the_archived_records(self):
        got = self.score(self.cap['native'])
        self.assertEqual([got[r['reference_key']] for r in self.claimed], self.claimed)   # exact, every field
        self.assertTrue(all(r['anchor_verdict'] == 'PASS' for r in got.values()))

    def test_material_deviation_and_nonfinite_fail_their_own_keys(self):
        n = copy.deepcopy(self.cap['native']); n['qic']['QIC'] += 50.0
        got = self.score(n)
        self.assertEqual(got['QIC.1']['anchor_verdict'], 'FAIL')
        self.assertEqual(sorted(k for k, r in got.items() if r['anchor_verdict'] == 'FAIL'), ['QIC.1'])
        n = copy.deepcopy(self.cap['native']); n['scale'] = float('nan')
        got = self.score(n)
        self.assertEqual(got['initialized_scale.1']['anchor_verdict'], 'FAIL')
        n = copy.deepcopy(self.cap['native']); n['scale'] = str(n['scale'])
        with self.assertRaises(ValueError):
            self.score(n)


need_qa3 = unittest.skipUnless(FIXT and QA3, 'ATA_FIXTURES_ZIP / ATA_QA3_ARCHIVE not set')
need_killed = unittest.skipUnless(FIXT and KILLED, 'ATA_FIXTURES_ZIP / ATA_KILLED_ARCHIVE not set')
# a qualification run never skips the current-evidence controls: a missing archive fails them
need_current = unittest.skipUnless((FIXT and CURRENT) or REQUIRE_FROZEN, 'ATA_FIXTURES_ZIP / ATA_CURRENT_ARCHIVE not set')


class QualificationEvidence(unittest.TestCase):
    """BETA2-AUD-04: a qualification run (ATA_REQUIRE_FROZEN=1) has the frozen controller, frozen current and killed
    archives of this adapter with their QA pins, and two interpreters; a source-only run skips this control (and the
    configured runner labels it SOURCE-ONLY, NON-QUALIFYING)."""

    def test_qualification_run_has_frozen_evidence(self):
        if not REQUIRE_FROZEN:
            self.skipTest('ATA_REQUIRE_FROZEN is not 1: SOURCE-ONLY run (non-qualifying)')
        self.assertEqual(qualification_problems(), [])


@need_qa3
class LegacyReplay(unittest.TestCase):
    """XVER-01: the original QA-ATA.3 archive, strict legacy replay on every runtime."""

    def test_xver01_legacy_strict_replay_every_runtime(self):
        outs = []
        for rt in runtimes():
            rc, out, text, ver = review(QA3, '--legacy', **rt)
            self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
            self.assertEqual(out['mode'], 'LEGACY_STRICT_REPLAY')
            self.assertIs(out['consistent_with_claimed_summary'], True)
            self.assertEqual((out['anchor_checks'], out['anchor_passes']), (55, 55))
            self.assertEqual(out['a1_status_counts'], {'CONTRACT_PASS': 8, 'REFUSAL_PASS': 1})
            self.assertEqual(out['a3_status_counts'], {'GUI_PASS': 8})
            self.assertIs(out['all_cases_pass'], True)
            outs.append(out)
        for o in outs[1:]:
            self.assertEqual(o['cases'], outs[0]['cases'])

    def test_xver01_strict_mode_does_not_relabel_a_legacy_archive(self):
        for rt in runtimes():
            rc, out, text, ver = review(QA3, **rt)
            self.assertEqual(rc, 1, text[-400:])
            self.assertIn('use --legacy', text)

    def test_xver01_rescore_is_diagnostic_only(self):
        rc, out, text, ver = review(QA3, '--rescore', python=PYTHONS[0])
        self.assertEqual(rc, 4)          # FABLE-W0C-07: a diagnostic never exits like a strict consistent replay
        self.assertEqual(out['mode'], 'DIAGNOSTIC_RESCORE')
        self.assertIsNone(out['consistent_with_claimed_summary'])

    def test_xver01_relabelled_legacy_archive_is_not_current_evidence(self):
        # FABLE-W0C-01 S00: a 0.3.1 archive whose manifest is edited to claim the current adapter must not pass strict replay
        from controller.adapter import ADAPTER_VERSION
        tmp = Path(tempfile.mkdtemp(prefix='ata-xver-r-'))
        try:
            with zipfile.ZipFile(QA3) as z:
                z.extractall(tmp / 'run')
            # BETA1-ATA-02: every relabelling step is refused by the safeguard it targets (named reason, current labels
            # taken from the reviewer, never a hard-coded older contract)
            from controller import review as R
            from controller.adapter import controller_digest
            # (1) only the adapter label: the contract-identity check (the archive still says ATA-CONTRACT-1.3)
            jedit(tmp / 'run/run_manifest.json', lambda d: d.__setitem__('adapter', ADAPTER_VERSION))
            rc, out, text, ver = review(rezip(tmp / 'run', tmp / 'r.zip'), python=PYTHONS[0], pins=FROZEN_ARGS)   # the original archive's pins
            self.assertEqual(rc, 1, text[-400:])
            self.assertIn(f'archive written by adapter {ADAPTER_VERSION} / ATA-CONTRACT-1.3, not {ADAPTER_VERSION} / {R.CONTRACT_VERSION}', text, text[-400:])
            # (2) + the current contract label and every current contract-file digest: the manifest-shape check (a 0.3.1
            #     manifest lacks the runtime-rule fields and has controller_tree_sha256)
            from controller import contract as C, x14, x15, x16, x17, x18, x19, x20, x21
            cur = {'contract': R.CONTRACT_VERSION, 'contract_sha256': R.sha(C.CONTRACT), 'sup1_sha256': R.sha(C.SUP1),
                   **{k: R.sha(f) for k, f in {**x14.FILES, **x15.FILES, **x16.FILES, **x17.FILES, **x18.FILES, **x19.FILES,
                                               **x20.FILES, **x21.FILES}.items()}}   # adapter 0.11.0: + the 1.10.0 digests; 0.12.0: + the 1.11.0 digests
            jedit(tmp / 'run/run_manifest.json', lambda d: d.update(cur))
            rc, out, text, ver = review(rezip(tmp / 'run', tmp / 'r1.zip'), python=PYTHONS[0], pins=FROZEN_ARGS)
            self.assertEqual(rc, 1, text[-400:])
            self.assertIn(f'run manifest fields differ from what adapter {ADAPTER_VERSION} writes', text, text[-400:])
            # (3) + exactly the current manifest fields (a plausible runtime rule, the current controller digest): the
            #     plan check (nine 1.3 cases are not the current plan)
            def current_shape(d):
                d.pop('controller_tree_sha256', None)
                d.update(controller_digest=controller_digest(), runtime_rule='ACCEPTED_ALPHA2_PORTABLE', runtime_inventory_sha256=None,
                         approved_additions_sha256=None, runtime_files_verified=1)
                for k in set(R._M0120) - set(d):          # adapter 0.11.0 manifest fields; 0.12.0: the current (_M0120)
                    d[k] = None
                for k in set(d) - set(R._M0120):
                    d.pop(k)
            jedit(tmp / 'run/run_manifest.json', current_shape)
            rc, out, text, ver = review(rezip(tmp / 'run', tmp / 'r2.zip'), python=PYTHONS[0], pins=FROZEN_ARGS)   # the original archive's pins
            self.assertNotEqual((rc, out and out.get('all_cases_pass')), (2, True), text[-400:])
            self.assertEqual(rc, 1, text[-400:])
            self.assertIn('run contract mismatch', text, text[-400:])
            self.assertNotIn('run manifest fields differ', text); self.assertNotIn('other controller code', text)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_xver01_pinned_initialised_scale(self):
        # FABLE-W0C-03: the legacy equivalence (C pow(x, 2) in 0.3.1 vs x * x now) is verified on the pinned archive
        with zipfile.ZipFile(QA3) as z:
            claimed = next(r for r in json.loads(z.read('checks.json')) if r['case_id'] == 'ATA-008' and r['reference_key'] == 'initialized_scale.1')
        self.assertEqual(claimed['expected'], '11.95413584854234')
        rc, out, text, ver = review(QA3, '--legacy', python=PYTHONS[0])
        self.assertEqual(rc, 2)
        self.assertIs(out['consistent_with_claimed_summary'], True)

    def test_xver01_legacy_and_rescore_are_exclusive(self):
        rc, out, text, ver = review(QA3, '--legacy', '--rescore', python=PYTHONS[0])
        self.assertEqual(rc, 64)


@need_current
class CurrentReplay(unittest.TestCase):
    """XVER-02: fresh evidence of THIS controller; strict replay on every runtime and the frozen controller."""

    def test_xver02_strict_replay_identical_on_every_runtime(self):
        outs = []
        for rt in runtimes():
            rc, out, text, ver = review(CURRENT, **rt)
            self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
            self.assertEqual(out['mode'], 'STRICT_REPLAY')
            self.assertIs(out['consistent_with_claimed_summary'], True)
            self.assertEqual((out['anchor_checks'], out['anchor_passes']), (55, 55))
            self.assertIs(out['all_cases_pass'], True)
            outs.append(out)
        for o in outs[1:]:
            self.assertEqual(o['cases'], outs[0]['cases'])
            self.assertEqual(o['a1_status_counts'], outs[0]['a1_status_counts'])

    def test_xver02_current_archive_rejected_by_legacy_mode(self):
        rc, out, text, ver = review(CURRENT, '--legacy', python=PYTHONS[0])
        self.assertEqual(rc, 1)


class _Tamper(unittest.TestCase):
    SOURCE = None

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='ata-xver-'))
        self.root = self.tmp / 'run'
        with zipfile.ZipFile(self.SOURCE) as z:
            z.extractall(self.root)
        self.n = 0

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def reset(self):
        shutil.rmtree(self.root)
        with zipfile.ZipFile(self.SOURCE) as z:
            z.extractall(self.root)

    def rejected(self, *extra, reason=None, runtime=None):
        """Re-pack with a recomputed manifest; the review must not report a consistent all-pass. Returns (rc, out, text)."""
        self.n += 1
        z = rezip(self.root, self.tmp / f't{self.n}.zip')
        rc, out, text, ver = review(z, *extra, **(runtime or dict(python=PYTHONS[0])))
        self.assertNotEqual((rc, out and out.get('all_cases_pass')), (2, True), f'false PASS: {text[-500:]}')
        self.assertIn(rc, (1, 3), text[-500:])
        if reason:
            self.assertIn(reason, text, text[-800:])
        self.reset()
        return rc, out, text

    def case(self, c):
        return self.root / 'cases' / c


@need_current
class SemanticTampering(_Tamper):
    """XVER-03 / 04 / 05 on fresh current evidence (valid recomputed manifest every time)."""
    SOURCE = CURRENT

    # XVER-03: a raw numerical observation materially outside the original tolerance
    def test_xver03_native_scale_outside_tolerance(self):
        jedit(self.case('ATA-008') / 'raw/capture.json', lambda d: d['native'].__setitem__('scale', d['native']['scale'] * 1.01))
        rc, out, text = self.rejected(reason='initialized_scale.1 field abs_error')
        self.assertIn('summary inconsistent with recomputed result ATA-008', text)   # the case no longer passes

    def test_xver03_native_qic_outside_tolerance_detected_as_numerical_fail(self):
        jedit(self.case('ATA-008') / 'raw/capture.json', lambda d: d['native']['qic'].__setitem__('QIC', d['native']['qic']['QIC'] + 50.0))
        # make the claimed records consistent with the recomputation so only the numerical verdict remains
        self._recompute_claims()
        rc, out, text = self.rejected()
        a8 = next(x for x in out['cases'] if x['case_id'] == 'ATA-008')
        self.assertEqual(a8['status'], 'FAIL', a8)

    def _recompute_claims(self):
        """Attacker rewrites checks.json AND summary.json to what the reviewer would compute except the status claim."""
        sys.path.insert(0, str(ROOT))
        from controller import review as R
        from controller.adapter import evaluate, readcsv
        refs = contract.load_references(FIXT)
        cases = {c['case_id']: c for c in readcsv(ROOT / 'reference/Pilot_Case_Map.csv')}
        keys = readcsv(ROOT / 'reference/Pilot_Reference_Keys.csv'); rosters = readcsv(ROOT / 'reference/Pilot_Expected_Input_Rosters.csv')
        run = json.loads((self.root / 'run_manifest.json').read_text())
        allc = []
        for c in [x for x in run['planned'] if x in cases]:
            s, cc = evaluate(c, self.case(c), cases[c], [r for r in rosters if r['case_id'] == c], [k for k in keys if k['case_id'] == c], refs, qa_sha_for(run['adapter']), run['worker_module_root'])
            allc += cc
        (self.root / 'checks.json').write_text(json.dumps(allc, indent=2), encoding='utf-8')
        # leave summary.json claiming the original CONTRACT_PASS: the replay must recompute FAIL, never accept the claim

    # XVER-04: claims changed without corresponding valid evidence
    def test_xver04_claimed_anchor_pass_changed(self):
        jedit(self.root / 'checks.json', lambda d: d[0].__setitem__('anchor_verdict', 'FAIL'))
        self.rejected(reason='anchor_verdict')

    def test_xver04_claimed_case_identity(self):
        jedit(self.root / 'summary.json', lambda d: d[0].__setitem__('case_id', 'ATA-002'))
        self.rejected(reason='case summary inventory mismatch')

    def test_xver04_sample_identity(self):
        p = self.case('ATA-001') / 'input.csv'
        p.write_bytes(p.read_bytes().replace(b'\n', b'\n', 1) + b'')
        lines = p.read_bytes().splitlines(keepends=True)
        p.write_bytes(b''.join(lines[:-1]))          # drop one observation
        self.rejected(reason='fixture mismatch ATA-001')

    def test_xver04_reference_key_tolerance_error_expected(self):
        for field, value in (('reference_key', 'QIC.9'), ('atol', 1.0), ('rtol', 0.5), ('abs_error', '0.0'),
                             ('allowed_error', '1e9'), ('expected', '17000.0'), ('observed', '1.0')):
            def f(d):
                rec = next(x for x in d if x['case_id'] == 'ATA-008' and x['reference_key'] == 'QIC.1')
                rec[field] = value
            jedit(self.root / 'checks.json', f)
            self.rejected(reason='claimed anchor checks inconsistent')

    def test_xver04_claimed_summary_status(self):
        def f(d):
            s = next(x for x in d if x['case_id'] == 'ATA-005')
            s['passed'] = s['passed'] - 1
        jedit(self.root / 'summary.json', f)
        rc, out, text = self.rejected()
        self.assertEqual(rc, 3)
        self.assertIn('not verified', json.dumps(next(x for x in out['cases'] if x['case_id'] == 'ATA-005')))

    # XVER-05: structural tampering
    def test_xver05_remove_duplicate_reorder_substitute_records(self):
        for fn in (lambda d: d[:-1], lambda d: d + [d[-1]], lambda d: [d[1], d[0]] + d[2:],
                   lambda d: d[:5] + [dict(d[5], reference_key=d[6]['reference_key'])] + d[6:]):
            jedit(self.root / 'checks.json', fn)
            self.rejected(reason='claimed anchor checks inconsistent')

    def test_xver05_controller_digest(self):
        jedit(self.root / 'run_manifest.json', lambda d: d.__setitem__('controller_digest', '0' * 64))
        self.rejected(reason='other controller code')

    def test_xver05_modified_hash_is_tampering(self):
        z = self.tmp / 'h.zip'
        with zipfile.ZipFile(self.SOURCE) as src, zipfile.ZipFile(z, 'w') as dst:
            for i in src.infolist():
                b = src.read(i.filename)
                if i.filename == 'RESULT_SHA256SUMS.txt':
                    b = b.replace(b[:64], b'0' * 64, 1)
                dst.writestr(i, b)
        rc, out, text, ver = review(z, python=PYTHONS[0])
        self.assertEqual(rc, 1)
        self.assertIn('tampered artifact', text)

    def test_xver05_unsafe_path(self):
        z = self.tmp / 'u.zip'
        shutil.copy(self.SOURCE, z)
        with zipfile.ZipFile(z, 'a') as dst:
            dst.writestr('../evil.txt', b'x')
        rc, out, text, ver = review(z, python=PYTHONS[0])
        self.assertEqual(rc, 1)
        self.assertIn('unsafe archive path', text)

    def test_xver05_nonfinite_and_type_invalid(self):
        p = self.case('ATA-008') / 'raw/capture.json'
        p.write_text(p.read_text(encoding='utf-8').replace('"scale": ', '"scale": NaN, "x_scale": ', 1), encoding='utf-8')
        self.rejected()
        jedit(self.case('ATA-008') / 'raw/capture.json', lambda d: d['native'].__setitem__('scale', str(d['native']['scale'])))
        self.rejected()

    def test_xver05_process_record_tampering(self):
        # a 0.3.2 archive must carry the process record; editing or deleting it cannot turn a case into a pass
        (self.case('ATA-001') / 'process.json').unlink()
        self.rejected(reason='process record')
        jedit(self.case('ATA-001') / 'process.json', lambda d: d['worker'].__setitem__('exit_code', 3))
        self.rejected(reason='worker exit 3')
        jedit(self.case('ATA-001') / 'process.json', lambda d: d['worker'].__setitem__('killed', True))
        self.rejected(reason='a killed worker must have exit_code null')        # AUD-ATA4-01: contradictory record
        jedit(self.case('ATA-001') / 'process.json', lambda d: d['worker'].update(killed=True, exit_code=None, reason='timeout after 2 s'))
        self.rejected(reason='disagree')


@need_killed
class KilledLegacy(unittest.TestCase):
    """XVER-07: the QA-ATA.3 SR04 archive (real workers killed at the time limit)."""

    def test_xver07_killed_archive_replays_truthfully_on_every_runtime(self):
        outs = []
        for rt in runtimes():
            rc, out, text, ver = review(KILLED, '--legacy', **rt)
            self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
            self.assertIs(out['consistent_with_claimed_summary'], True)
            self.assertIs(out['all_cases_pass'], False)
            self.assertIn('NOT all cases pass', text)
            for x in out['cases']:
                if x['status'] in ('FAIL', 'BLOCKED'):
                    self.assertIn('timeout', x['detail'])
                    self.assertNotIn('not verified', x['detail'])
                if 'gui' in x and x['gui']['status'] != 'GUI_PASS':
                    self.assertEqual(x['gui']['detail'], 'GUI worker timeout')
            outs.append(out)
        for o in outs[1:]:
            self.assertEqual(o['cases'], outs[0]['cases'])

    def test_xver07_killed_case_cannot_be_turned_into_a_pass(self):
        tmp = Path(tempfile.mkdtemp(prefix='ata-xver-k-'))
        try:
            with zipfile.ZipFile(KILLED) as z:
                z.extractall(tmp / 'run')
            summ = json.loads((tmp / 'run/summary.json').read_text())
            victim = next(x['case_id'] for x in summ if x['status'] in ('FAIL', 'BLOCKED') and (tmp / 'run/cases' / x['case_id'] / 'raw/result.json').is_file())
            f = tmp / 'run/cases' / victim / 'raw/worker_status.json'
            st = json.loads(f.read_text())
            f.write_text(json.dumps(st['worker_reported'] or {'status': 'COMPLETED'}), encoding='utf-8')   # erase the kill
            rc, out, text, ver = review(rezip(tmp / 'run', tmp / 'k.zip'), '--legacy', python=PYTHONS[0])
            self.assertNotEqual((rc, out and out.get('all_cases_pass')), (2, True), text[-400:])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipUnless((FIXT and CURRENT_KILLED) or REQUIRE_FROZEN, 'ATA_FIXTURES_ZIP / ATA_CURRENT_KILLED not set')
class KilledCurrent(unittest.TestCase):
    """XVER-07 on fresh evidence: real workers killed by THIS controller (SR04), strict replay on every runtime."""

    def test_xver07_current_killed_archive(self):
        outs = []
        for rt in runtimes():
            rc, out, text, ver = review(CURRENT_KILLED, **rt)
            self.assertEqual(rc, 2, f'{ver}: {text[-600:]}')
            self.assertIs(out['consistent_with_claimed_summary'], True)
            self.assertIs(out['all_cases_pass'], False)
            killed = [x for x in out['cases'] if 'timeout' in x.get('detail', '') or 'timeout' in x.get('gui', {}).get('detail', '')]
            self.assertTrue(killed, 'no killed case in the SR04 archive')
            for x in out['cases']:
                self.assertNotIn('not verified', json.dumps(x))
            outs.append(out)
        for o in outs[1:]:
            self.assertEqual(o['cases'], outs[0]['cases'])
        with zipfile.ZipFile(CURRENT_KILLED) as z:
            for x in outs[0]['cases']:
                if x['status'] in ('FAIL', 'BLOCKED') and 'timeout' in x.get('detail', ''):
                    st = json.loads(z.read(f"cases/{x['case_id']}/raw/worker_status.json"))
                    self.assertEqual(st['status'], 'KILLED_BY_CONTROLLER')
                    pr = json.loads(z.read(f"cases/{x['case_id']}/process.json"))
                    self.assertIs(pr['worker']['killed'], True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
