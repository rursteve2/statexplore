"""Negative controls NC01-NC22 (reference/Acceptance_Test_Plan.md) for the A1 pilot harness.

Most controls mutate a REAL returned pilot archive (not a mock) and require the trusted controller /
independent review to reject it. Set:
  ATA_EVIDENCE_ZIP   a source-mode ATA_Pilot_*.zip produced by controller/adapter.py
  ATA_FIXTURES_ZIP   StatExplore_Permanent_Fixtures_v0.16.0.zip
Optional end-to-end controls (NC11 crash/timeout, NC22 complete inventory on failure) also need
  ATA_SOURCE_ZIP, ATA_PORTABLE_ZIP, ATA_PORTABLE_DIR (extracted accepted portable, ...\\StatExplore)
Without the variables those tests are SKIPPED (never counted as passed).

All 22 controls are executed (docs/w0/W0.04_negative_controls.md): NC12 on the refusal case ATA-R01, NC21 on the A3
GUI evidence, NC14 through the inherited A2 workflow tests, NC20 on the status vocabulary.
"""
import ast, hashlib, io, json, os, re, shutil, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from controller.adapter import evaluate, readcsv, PLANNED as IDS  # noqa: E402   (adapter 0.10.0: the current plan, 1.8.0 + 1.9.0 cases)
from controller import review, contract, x14, x15, x16, x17, x18, x19, x20, x21  # noqa: E402

EVID = os.environ.get('ATA_EVIDENCE_ZIP')
FIXT = os.environ.get('ATA_FIXTURES_ZIP')
# every case map of the current contract (BETA1-ATA-02: the inventory stopped at 1.6.0, so ATA-210..215 raised KeyError)
CASES = {c['case_id']: c for c in readcsv(ROOT / 'reference/Pilot_Case_Map.csv') + readcsv(ROOT / 'reference/Refusal_Case_Map.csv') + x14.case_map() + x15.case_map() + x16.case_map() + x17.case_map() + x18.case_map() + x19.case_map() + x20.case_map() + x21.case_map()}   # 0.12.0: + ATA-228..233
KEYS = readcsv(ROOT / 'reference/Pilot_Reference_Keys.csv')
ROSTERS = readcsv(ROOT / 'reference/Pilot_Expected_Input_Rosters.csv') + x14.rosters()   # + ATA-CONTRACT-1.4
need_evidence = unittest.skipUnless(EVID and FIXT, 'ATA_EVIDENCE_ZIP / ATA_FIXTURES_ZIP not set')


_REFS = []


def refs():
    if not _REFS:
        _REFS.append({**contract.load_references(FIXT), **x14.load_references(FIXT), **x15.load_references()})
    return _REFS[0]


def ev(case_dir, c, worker_sha=None):
    return evaluate(c, case_dir, CASES[c], [r for r in ROSTERS if r['case_id'] == c],
                    [k for k in KEYS if k['case_id'] == c], refs(), worker_sha)


def verdicts_after(test, c):
    ev(test.case(c), c)
    return verdicts(test.case(c))


def verdicts(case_dir):
    return {x['check_id']: x for x in json.loads((case_dir / 'contract_checks.json').read_text(encoding='utf-8'))}


def jedit(path, fn):
    d = json.loads(path.read_text(encoding='utf-8'))
    fn(d)
    path.write_text(json.dumps(d, indent=2), encoding='utf-8')


def table(r, name):
    return next(t for t in r['tables'] if t['name'] == name)


def set_cell(r, name, col, value, row=0):
    t = table(r, name)
    t['rows'][row][t['columns'].index(col)] = value


def rezip(src_dir, dest, manifest=True, extra=None):
    """Re-pack an evidence tree; optionally recompute the manifest (an attacker can always do that)."""
    src_dir = Path(src_dir)
    if manifest:
        fs = sorted(p for p in src_dir.rglob('*') if p.is_file() and p.name != 'RESULT_SHA256SUMS.txt')
        (src_dir / 'RESULT_SHA256SUMS.txt').write_text(''.join(
            f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(src_dir).as_posix()}\n' for p in fs),
            encoding='utf-8')
    with zipfile.ZipFile(dest, 'w') as z:
        for p in sorted(src_dir.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(src_dir).as_posix())
        for name, data in (extra or {}).items():
            if isinstance(data, zipfile.ZipInfo):
                z.writestr(data, b'x')
            else:
                z.writestr(name, data)
    return dest


@need_evidence
class EvidenceControls(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='ata-nc-'))
        self.root = self.tmp / 'run'
        with zipfile.ZipFile(EVID) as z:
            z.extractall(self.root)

    def reset(self):
        shutil.rmtree(self.root)
        with zipfile.ZipFile(EVID) as z:
            z.extractall(self.root)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def case(self, c):
        return self.root / 'cases' / c

    def rejected(self, c):
        """evaluate must raise or return a non-pass status."""
        try:
            s, _ = ev(self.case(c), c)
        except (ValueError, KeyError, TypeError, StopIteration) as e:
            return str(e)
        self.assertIn(s['status'], ('FAIL', 'REVIEW', 'BLOCKED', 'INCOMPLETE'), s)
        return s['status']

    def audit_rejects(self, archive, reason):
        """The review must reject for a stated reason (raise, or tag the claimed pass as not verified)."""
        reasons = (reason,) if isinstance(reason, str) else reason
        try:
            out = review.audit(archive, Path(FIXT))
        except (ValueError, KeyError, StopIteration) as e:
            self.assertTrue(any(r in str(e) for r in reasons), str(e))
            return str(e)
        bad = [x for x in out['cases'] if 'not verified' in x.get('detail', '')]
        self.assertTrue(bad, 'audit accepted tampered evidence: ' + json.dumps(out)[:400])
        self.assertTrue(any(r in x['detail'] for x in bad for r in reasons), bad)
        return bad

    # --- baseline: the unmodified real evidence must evaluate exactly as claimed
    def test_baseline_unmodified(self):
        claimed = json.loads((self.root / 'summary.json').read_text())
        self.assertEqual(sorted(CASES), sorted(IDS))                                   # the inventory is the whole plan
        self.assertEqual([x['case_id'] for x in claimed], IDS)
        for c in IDS:
            s, _ = ev(self.case(c), c)
            want = {k: v for k, v in next(x for x in claimed if x['case_id'] == c).items() if k != 'gui'}   # A3 checked separately
            self.assertEqual(s, want)

    def test_positive_control_audit_accepts_untampered_evidence(self):
        # Without this, an over-strict review that rejects everything would pass every audit control below.
        out = review.audit(Path(EVID), Path(FIXT))
        claimed = json.loads((self.root / 'summary.json').read_text())
        self.assertEqual(out['cases'], claimed)
        self.assertEqual((out['anchor_checks'], out['anchor_passes']), (55, 55))       # 25 archived anchors + 30 PF034C (W0-Q04)
        self.assertIs(out['consistent_with_claimed_summary'], True)
        # re-packed by this test's own zip writer (no directory entries): still accepted
        out2 = review.audit(rezip(self.root, self.tmp / 'same.zip', manifest=False), Path(FIXT))
        self.assertEqual(out2['cases'], claimed)

    def test_nc01_changed_coefficient_same_rows(self):
        jedit(self.case('ATA-005') / 'raw/result.json',
              lambda r: set_cell(r, 'Coefficients', 'B', table(r, 'Coefficients')['rows'][1][1] * 1.001, 1))
        self.assertEqual(self.rejected('ATA-005'), 'FAIL')

    def test_nc01_audit_recomputes_even_with_rebuilt_manifest(self):
        jedit(self.case('ATA-005') / 'raw/result.json',
              lambda r: set_cell(r, 'Coefficients', 'B', table(r, 'Coefficients')['rows'][1][1] * 1.001, 1))
        self.audit_rejects(rezip(self.root, self.tmp / 'a.zip'), ('ATA-005', 'claimed anchor checks inconsistent'))

    def test_nc02_zero_and_out_of_range_p(self):
        for p in (0, 0.0, -1e-300, 1.5):
            self.reset()
            jedit(self.case('ATA-001') / 'raw/result.json', lambda r: set_cell(r, 'Welch t-test', 'p', p))
            self.assertIn('invalid p', self.rejected('ATA-001'))

    def test_nc02_pearson_p_zero(self):
        jedit(self.case('ATA-004') / 'raw/result.json', lambda r: set_cell(r, 'Pearson correlation', 'p', 0.0))
        self.assertEqual(self.rejected('ATA-004'), 'FAIL')

    def test_nc03_exceptional_and_wrong_types(self):
        for bad in ('NaN', '1.0', True, None, {'exceptional_number': 'nan'}, [1.0]):
            self.reset()
            jedit(self.case('ATA-001') / 'raw/result.json', lambda r: set_cell(r, 'Welch t-test', 't', bad))
            self.assertIn('nonfinite/non-numeric', self.rejected('ATA-001'))

    def test_nc04_missing_duplicate_table_and_row(self):
        jedit(self.case('ATA-006') / 'raw/result.json',
              lambda r: r['tables'].remove(table(r, 'Fixed effects')))
        self.assertIn('missing or duplicate table', self.rejected('ATA-006'))
        self.reset()
        jedit(self.case('ATA-006') / 'raw/result.json', lambda r: r['tables'].append(table(r, 'Model fit')))
        self.assertIn('missing or duplicate table', self.rejected('ATA-006'))
        self.reset()
        jedit(self.case('ATA-005') / 'raw/result.json',
              lambda r: table(r, 'Coefficients')['rows'].append(list(table(r, 'Coefficients')['rows'][1])))
        self.assertIn('nonunique selection', self.rejected('ATA-005'))

    def test_nc05_swapped_term_labels(self):
        def swap(r):
            t = table(r, 'Coefficients'); i = t['columns'].index('term')
            t['rows'][1][i], t['rows'][2][i] = t['rows'][2][i], t['rows'][1][i]
        jedit(self.case('ATA-005') / 'raw/result.json', swap)
        self.assertEqual(self.rejected('ATA-005'), 'FAIL')

    def test_nc05_swapped_factor_direction(self):
        def flip(r):
            for col in ('t', 'difference', 'ci_low', 'ci_high'):
                set_cell(r, 'Welch t-test', col, -table(r, 'Welch t-test')['rows'][0][table(r, 'Welch t-test')['columns'].index(col)])
        jedit(self.case('ATA-001') / 'raw/result.json', flip)
        self.assertEqual(self.rejected('ATA-001'), 'FAIL')

    def test_nc05_capture_group_mapping(self):
        jedit(self.case('ATA-001') / 'raw/capture.json', lambda d: d['group'].reverse())
        self.assertIn('wrong factor mapping', self.rejected('ATA-001'))

    def test_nc06_changed_data_same_size(self):
        p = self.case('ATA-003') / 'input.csv'
        lines = p.read_bytes().split(b'\n'); lines[5] = lines[5].replace(b'1', b'2', 1); p.write_bytes(b'\n'.join(lines))
        self.assertIn('fixture identity mismatch', self.rejected('ATA-003'))

    def test_nc06_changed_fit_input_same_size(self):
        p = self.case('ATA-003') / 'raw/session/data.csv'
        p.write_bytes(p.read_bytes().replace(b'1', b'2', 1))
        self.assertIn('fit input CSV mismatch', self.rejected('ATA-003'))

    def test_nc06_changed_membership_same_n(self):
        def shift(d):
            d['row_index'][0] = d['row_index'][0] + 100000
        jedit(self.case('ATA-002') / 'raw/capture.json', shift)
        self.assertIn('wrong analysis membership', self.rejected('ATA-002'))

    def test_nc07_tamper_without_manifest(self):
        jedit(self.case('ATA-004') / 'raw/result.json', lambda r: set_cell(r, 'Pearson correlation', 'r', 0.5))
        self.audit_rejects(rezip(self.root, self.tmp / 'a.zip', manifest=False), 'tampered artifact')

    def test_nc07_unlisted_extra_file(self):
        z = rezip(self.root, self.tmp / 'a.zip', manifest=False, extra={'cases/ATA-001/raw/extra.json': b'{}'})
        self.audit_rejects(z, 'manifest inventory mismatch')

    def test_nc08_tamper_value_and_claims_consistently(self):
        # Change the raw value, then rewrite checks.json / summary.json to agree; review recomputes.
        jedit(self.case('ATA-007') / 'raw/result.json', lambda r: set_cell(r, 'Weighted means', 'mean', 6.0))
        claims = json.loads((self.root / 'checks.json').read_text())
        for x in claims:
            if x['case_id'] == 'ATA-007' and x['reference_key'] == 'mean.1':
                x['observed'] = '6.0'
        (self.root / 'checks.json').write_text(json.dumps(claims, indent=2))
        self.audit_rejects(rezip(self.root, self.tmp / 'a.zip'), ('ATA-007', 'claimed anchor checks inconsistent'))

    def test_nc09_failed_case_never_falls_back(self):
        # A case whose worker failed stays failed even if an older passing run exists elsewhere.
        jedit(self.case('ATA-002') / 'raw/worker_status.json', lambda d: d.update(status='ERROR'))
        self.assertIn('worker incomplete', self.rejected('ATA-002'))

    def test_nc10_mode_and_runtime_provenance(self):
        jedit(self.case('ATA-001') / 'raw/environment.json', lambda d: d.update(frozen=True, executable_sha256='0' * 64))
        self.assertIn('worker mode/executable mismatch', self.rejected('ATA-001'))
        self.reset()
        jedit(self.case('ATA-001') / 'raw/environment.json', lambda d: d.update(app_version='1.3.6'))
        self.assertIn('application version mismatch', self.rejected('ATA-001'))
        self.reset()
        jedit(self.case('ATA-001') / 'raw/result.json', lambda r: r['engine'].update(version='R version 4.5.0'))
        self.assertIn('unexpected R runtime', self.rejected('ATA-001'))

    def test_nc10_claimed_frozen_mode_without_executable(self):
        jedit(self.root / 'run_manifest.json', lambda d: d.update(mode='FROZEN_QA_PILOT_UNACCEPTED_HOST'))
        self.audit_rejects(rezip(self.root, self.tmp / 'a.zip'), 'run mode/worker mismatch')

    def test_nc10_frozen_evidence_reviewed_as_wrong_executable(self):
        with self.assertRaises(ValueError):
            review.audit(Path(EVID), Path(FIXT), worker_sha='f' * 64, worker_tree_sha='e' * 64)

    def test_nc11_missing_result_is_blocked_not_pass(self):
        (self.case('ATA-006') / 'raw/result.json').unlink()
        self.assertRaises(FileNotFoundError, ev, self.case('ATA-006'), 'ATA-006')

    def test_nc13_warning_or_message_is_review(self):
        jedit(self.case('ATA-002') / 'raw/result.json', lambda r: r.update(status='warning'))
        self.assertEqual(self.rejected('ATA-002'), 'REVIEW')
        self.reset()
        jedit(self.case('ATA-002') / 'raw/result.json', lambda r: r['messages'].append('model is singular'))
        self.assertEqual(self.rejected('ATA-002'), 'REVIEW')

    def test_nc13_nonconverged_logistic(self):
        jedit(self.case('ATA-005') / 'raw/capture.json', lambda d: d['native'].update(converged=False))
        self.assertIn('convergence', self.rejected('ATA-005'))

    def test_nc15_missing_displayed_metric(self):
        # the native fit still has the scale; the stored result lacks it: MISSING (coverage gap), never substituted
        def drop(r):
            t = table(r, 'Model fit'); i = t['columns'].index('scale'); t['columns'].pop(i); [x.pop(i) for x in t['rows']]
        jedit(self.case('ATA-008') / 'raw/result.json', drop)
        self.assertEqual(self.rejected('ATA-008'), 'INCOMPLETE')
        self.assertEqual(verdicts(self.case('ATA-008'))['fit.scale']['verdict'], 'MISSING')

    def test_nc15_missing_native_covariance(self):
        jedit(self.case('ATA-005') / 'raw/capture.json', lambda d: d['native'].pop('vcov'))
        self.assertEqual(self.rejected('ATA-005'), 'INCOMPLETE')
        self.assertEqual(sum(v['verdict'] == 'MISSING' for v in verdicts(self.case('ATA-005')).values()), 9)

    # --- ATA-CONTRACT-1.1 controls (W0.02 / W0.04)
    def test_nc02_cancellation_zero_vs_genuine_underflow(self):
        # 3.29e-92 shown as 0 (the W0-D02 defect): FAIL; the intercept's 0 (true log10 p = -2968) is a genuine underflow
        jedit(self.case('ATA-008') / 'raw/result.json', lambda r: set_cell(r, 'Coefficients (population-average)', 'p', 0.0, row=1))
        self.assertEqual(self.rejected('ATA-008'), 'FAIL')
        v = verdicts(self.case('ATA-008'))
        self.assertEqual(v['coef.Time.log10_p']['verdict'], 'FAIL')
        self.assertEqual(v['coef.(Intercept).log10_p']['verdict'], 'UNDERFLOW_CONSISTENT')

    def test_nc02_tiny_nonzero_p_where_reference_underflows(self):
        jedit(self.case('ATA-006') / 'raw/result.json', lambda r: set_cell(r, 'Fixed effects', 'p', 1e-300, row=0))
        self.assertEqual(self.rejected('ATA-006'), 'FAIL')
        self.assertEqual(verdicts(self.case('ATA-006'))['fx.(Intercept).log10_p']['verdict'], 'FAIL')

    def test_nc05_swapped_contrast_labels(self):
        def swap(r):
            t = table(r, 'Pairwise comparisons: Group'); i = t['columns'].index('contrast')
            t['rows'][0][i], t['rows'][2][i] = t['rows'][2][i], t['rows'][0][i]
        jedit(self.case('ATA-003') / 'raw/result.json', swap)
        self.assertEqual(self.rejected('ATA-003'), 'FAIL')
        v = verdicts(self.case('ATA-003'))
        self.assertEqual(v['order.pairs']['verdict'], 'FAIL')
        self.assertEqual(v['pair.Control - Education.estimate']['verdict'], 'FAIL')

    def test_nc05_prediction_grid_row_order(self):
        def rev(r):
            t = table(r, 'Predicted probabilities'); t['rows'].reverse()
        jedit(self.case('ATA-005') / 'raw/result.json', rev)
        self.assertEqual(self.rejected('ATA-005'), 'FAIL')

    def test_decision_pending_is_never_a_pass(self):
        # a check whose convention awaits an owner decision is reported, never counted as a pass (policy kept after
        # W0-Q01 / Q03 were decided: injected here on one ATA-002 check)
        from unittest import mock
        real = contract.load_contract
        def patched():
            rows = real()
            for r in rows:
                if r['case_id'] == 'ATA-002' and r['check_id'] == 'effect.dz.ci_low.nct':
                    r['policy'] = 'decision'
            return rows
        with mock.patch.object(contract, 'load_contract', patched):
            s, _ = ev(self.case('ATA-002'), 'ATA-002')
        self.assertEqual(s['status'], 'REVIEW')
        self.assertEqual(s['decisions_pending'], ['effect.dz.ci_low.nct'])

    def test_unexpected_r_stderr_is_review(self):
        jedit(self.case('ATA-001') / 'raw/r_log.json', lambda d: d.update(stderr_tail=['Warning message: something']))
        self.assertEqual(self.rejected('ATA-001'), 'REVIEW')

    def test_stderr_allowlist_is_per_case(self):
        allowed = "Contrasts set to contr.sum for the following variables: v002"
        jedit(self.case('ATA-001') / 'raw/r_log.json', lambda d: d.update(stderr_tail=[allowed]))
        self.assertEqual(self.rejected('ATA-001'), 'REVIEW')

    # --- FABLE-W0-02-02 mutations (each must now fail on its OWN check, not only indirectly)
    def test_lme_native_covariance_off_diagonal_zero(self):
        def z(d):
            n = d['native']['vcov_names']; i, j = n.index('sx_time'), next(k for k, x in enumerate(n) if x not in ('(Intercept)', 'sx_time'))
            d['native']['vcov'][i][j] = 0.0; d['native']['vcov'][j][i] = 0.0
        jedit(self.case('ATA-006') / 'raw/capture.json', z)
        self.assertEqual(self.rejected('ATA-006'), 'FAIL')
        self.assertEqual(verdicts(self.case('ATA-006'))['vcov.Time.Stress']['verdict'], 'FAIL')

    def test_lme_se_without_adjust_sigma(self):
        f = (1437 / 1440) ** 0.5
        def m(r):
            t = table(r, 'Fixed effects'); i = t['columns'].index('se')
            for row in t['rows']: row[i] *= f
        jedit(self.case('ATA-006') / 'raw/result.json', m)
        self.assertEqual(self.rejected('ATA-006'), 'FAIL')
        self.assertEqual(verdicts(self.case('ATA-006'))['fx.Time.se']['verdict'], 'FAIL')

    def test_lme_reml_estimate(self):
        # REML Stress coefficient (PF025 ri.reml.coef.3) in place of ML
        jedit(self.case('ATA-006') / 'raw/result.json', lambda r: set_cell(r, 'Fixed effects', 'estimate', 0.5757161918717183, row=2))
        self.assertEqual(verdicts_after(self, 'ATA-006')['fx.Stress.estimate']['verdict'], 'FAIL')

    def test_lme_trajectory_ci_with_t_quantile(self):
        from statistics import NormalDist
        q = 1.9619739 / NormalDist().inv_cdf(0.975)          # t(1150) / z quantile ratio
        def m(r):
            t = table(r, 'Population-level trajectory'); p, lo, hi = (t['columns'].index(k) for k in ('predicted', 'ci_low', 'ci_high'))
            for row in t['rows']: row[lo] = row[p] - (row[p] - row[lo]) * q; row[hi] = row[p] + (row[hi] - row[p]) * q
        jedit(self.case('ATA-006') / 'raw/result.json', m)
        self.assertEqual(verdicts_after(self, 'ATA-006')['traj.1.ci_low']['verdict'], 'FAIL')

    def test_extra_table_is_not_ignored(self):
        jedit(self.case('ATA-004') / 'raw/result.json', lambda r: r['tables'].append(dict(table(r, 'Pearson correlation'), name='Unexpected')))
        self.assertEqual(self.rejected('ATA-004'), 'FAIL')
        self.assertEqual(verdicts(self.case('ATA-004'))['tables.inventory']['verdict'], 'FAIL')

    def test_pf025_gee_binding_detects_wrong_cluster_sandwich(self):
        jedit(self.case('ATA-008') / 'raw/capture.json', lambda d: d['native']['covariance'][1].__setitem__(1, d['native']['covariance'][1][1] * 1.01))
        v = verdicts_after(self, 'ATA-008')
        self.assertEqual(v['pf.PF025.gee.independence.robust.5']['verdict'], 'FAIL')
        self.assertEqual(v['r1.robust.Time.Time']['verdict'], 'FAIL')

    # --- NC21: the displayed value is wrong although the stored / native value is right (A3, independent of A1)
    def gui_status(self, c):
        from controller.adapter import evaluate_gui
        return evaluate_gui(c, self.case(c), refs())

    def disp_edit(self, c, title, row, col, text):
        def m(d):
            t = next(x for x in d['tables'] if x['title'] == title); j = t['rows'][0].index(col); t['rows'][row][j] = text
        jedit(self.case(c) / 'gui/gui_display.json', m)

    def test_nc21_baseline_gui_pass(self):
        self.assertEqual(self.gui_status('ATA-001')['status'], 'GUI_PASS')

    def test_nc21_displayed_number_wrong(self):
        self.disp_edit('ATA-001', 'Welch t-test', 1, 't', '-6.761')
        self.assertEqual(self.gui_status('ATA-001')['status'], 'FAIL')

    def test_nc21_misrounded_display(self):
        self.disp_edit('ATA-001', 'Welch t-test', 1, 'difference', '-6.079')     # stored -6.078046
        self.assertEqual(self.gui_status('ATA-001')['status'], 'FAIL')

    def test_nc21_false_underflow_and_blank_p(self):
        self.disp_edit('ATA-001', 'Welch t-test', 1, 'p', '< 1e-300')            # D04/D03 class
        self.assertEqual(self.gui_status('ATA-001')['status'], 'FAIL')
        self.reset()
        self.disp_edit('ATA-006', 'Fixed effects', 1, 'p', '')                   # blank cell (W0-D04)
        self.assertEqual(self.gui_status('ATA-006')['status'], 'FAIL')

    def test_nc21_displayed_rows_swapped(self):
        def m(d):
            t = next(x for x in d['tables'] if x['title'] == 'Pairwise comparisons: Group'); t['rows'][1], t['rows'][3] = t['rows'][3], t['rows'][1]
        jedit(self.case('ATA-003') / 'gui/gui_display.json', m)
        g = self.gui_status('ATA-003')
        self.assertEqual(g['status'], 'FAIL')

    def test_nc21_table_not_displayed(self):
        jedit(self.case('ATA-002') / 'gui/gui_display.json', lambda d: d.update(tables=[t for t in d['tables'] if t['title'] != 'Assumption check']))
        self.assertEqual(self.gui_status('ATA-002')['status'], 'FAIL')

    def test_nc21_gui_path_computed_other_numbers(self):
        jedit(self.case('ATA-004') / 'gui/gui_result.json', lambda r: set_cell(r, 'Pearson correlation', 'r', 0.25))
        g = self.gui_status('ATA-004')
        self.assertEqual(g['status'], 'FAIL'); self.assertIs(g['parity_with_A1'], False)

    def test_nc21_clipboard_drops_a_value(self):
        p = self.case('ATA-004') / 'gui/gui_clipboard.tsv'
        p.write_text(p.read_text(encoding='utf-8').replace('0.24292043288672588', '0.24'), encoding='utf-8')
        g = self.gui_status('ATA-004')
        self.assertEqual(g['status'], 'FAIL'); self.assertTrue(g['clipboard_missing'])

    def test_nc21_precision_loss_is_a_display_defect(self):
        # FABLE-W0-05-02: correctly rounded but coarser than the display contract
        for col, text in (('p', '0'), ('p', '0.000'), ('t', '-7'), ('df', '190')):
            self.reset()
            self.disp_edit('ATA-001', 'Welch t-test', 1, col, text)
            self.assertEqual(self.gui_status('ATA-001')['status'], 'FAIL', (col, text))

    def test_nc21_clipboard_label_or_row_order(self):
        p = self.case('ATA-003') / 'gui/gui_clipboard.tsv'
        txt = p.read_text(encoding='utf-8')
        p.write_text(txt.replace('Control - Education', 'Education - Control', 1), encoding='utf-8')
        self.assertEqual(self.gui_status('ATA-003')['status'], 'FAIL')
        self.reset()
        lines = (self.case('ATA-003') / 'gui/gui_clipboard.tsv').read_text(encoding='utf-8').split('\n')
        i = next(k for k, l in enumerate(lines) if l.startswith('Control - Education'))
        lines[i], lines[i + 1] = lines[i + 1], lines[i]
        (self.case('ATA-003') / 'gui/gui_clipboard.tsv').write_text('\n'.join(lines), encoding='utf-8')
        self.assertEqual(self.gui_status('ATA-003')['status'], 'FAIL')

    def test_nc21_gui_session_identity(self):
        for mutate, reason in ((lambda d: d.update(gui_rscript_sha256='0' * 64), 'another Rscript'),
                               (lambda d: d.update(settings_file='C:/Users/x/registry'), 'isolated settings')):
            self.reset()
            jedit(self.case('ATA-004') / 'gui/gui_environment.json', mutate)
            with self.assertRaisesRegex(ValueError, reason):
                self.gui_status('ATA-004')

    def test_nc21_displayed_n_used(self):
        jedit(self.case('ATA-004') / 'gui/gui_display.json', lambda d: d.update(text=d['text'].replace('n used = 300', 'n used = 299')))
        with self.assertRaisesRegex(ValueError, 'n used'):
            self.gui_status('ATA-004')

    def test_nc21_gui_run_on_other_dataset_or_exe(self):
        jedit(self.case('ATA-004') / 'gui/gui_environment.json', lambda d: d.update(dataset_sha256='0' * 64))
        with self.assertRaises(ValueError):
            self.gui_status('ATA-004')

    # --- NC12: an unsupported request must be refused with zero side effects (real refusal evidence, ATA-R01)
    def test_nc12_baseline_refusal_passes(self):
        s, _ = ev(self.case('ATA-R01'), 'ATA-R01')
        self.assertEqual(s['status'], 'REFUSAL_PASS')
        self.assertTrue(s['message'].startswith('GEE has no random effects'))

    def test_nc12_fit_executed_despite_refusal_case(self):
        (self.case('ATA-R01') / 'raw/result.json').write_text('{}', encoding='utf-8')
        s, _ = ev(self.case('ATA-R01'), 'ATA-R01')
        self.assertEqual(s['status'], 'FAIL'); self.assertIn('result.json', s['side_effects'])

    def test_nc12_session_or_artifacts_left_behind(self):
        (self.case('ATA-R01') / 'raw/session').mkdir(); (self.case('ATA-R01') / 'raw/session/data.csv').write_text('x', encoding='utf-8')
        self.assertEqual(ev(self.case('ATA-R01'), 'ATA-R01')[0]['status'], 'FAIL')

    def test_nc12_r_started_or_wrong_reason(self):
        jedit(self.case('ATA-R01') / 'raw/refusal.json', lambda d: d.update(r_started=True))
        self.assertEqual(ev(self.case('ATA-R01'), 'ATA-R01')[0]['status'], 'FAIL')
        self.reset()
        jedit(self.case('ATA-R01') / 'raw/refusal.json', lambda d: d.update(message='Fewer than 3 complete cases'))
        self.assertEqual(ev(self.case('ATA-R01'), 'ATA-R01')[0]['status'], 'FAIL')

    def test_nc12_refusal_case_must_be_the_declared_request(self):
        # FABLE-R2-03 / R6-03: a "refusal" of some other request (here: a coherent GEE) proves nothing
        jedit(self.case('ATA-R01') / 'raw/configuration.json', lambda d: d['spec'].update(random='none'))
        with self.assertRaisesRegex(ValueError, 'not the declared request'):
            ev(self.case('ATA-R01'), 'ATA-R01')

    def test_nc12_not_refused_is_fail(self):
        jedit(self.case('ATA-R01') / 'raw/worker_status.json', lambda d: d.update(status='COMPLETED'))
        self.assertEqual(ev(self.case('ATA-R01'), 'ATA-R01')[0]['status'], 'FAIL')

    # --- NC20: a required case relabelled N/A (or any status outside the closed set) is never accepted
    def test_nc20_claimed_not_applicable_is_rejected(self):
        jedit(self.root / 'summary.json', lambda d: next(x for x in d if x['case_id'] == 'ATA-004').update(status='NOT_APPLICABLE'))
        out = review.audit(rezip(self.root, self.tmp / 'na.zip'), Path(FIXT))
        self.assertIs(out['consistent_with_claimed_summary'], False)
        got = next(x for x in out['cases'] if x['case_id'] == 'ATA-004')
        # AUD-W0D-02: the report keeps the RECOMPUTED status (ATA-004 really passes); the claim is not verified and the
        # replay is inconsistent, so it is never an all-pass
        self.assertEqual(got['status'], 'CONTRACT_PASS'); self.assertIn('claimed result not verified', got['detail'])
        self.assertIs(out['all_cases_pass'], False)

    # --- W0-Q04: ATA-008 scored on the 30 ORIGINAL PF034C keys (dynamic, original tolerances)
    def test_q04_pf034c_original_keys_baseline(self):
        s, checks = ev(self.case('ATA-008'), 'ATA-008')
        self.assertEqual(s['status'], 'CONTRACT_PASS')
        self.assertEqual(len(checks), 30)
        self.assertTrue(all(c['anchor_verdict'] == 'PASS' and c['reference'].startswith('PF034C') for c in checks))
        self.assertEqual(sorted({c['reference_key'].rsplit('.', 1)[0] for c in checks}),
                         ['QIC', 'coef', 'independence_naive_covariance', 'initialized_scale', 'robust_covariance', 'score_zero'])

    def pf_verdicts(self):
        _, checks = ev(self.case('ATA-008'), 'ATA-008')
        return {c['reference_key']: c['anchor_verdict'] for c in checks}

    def test_q04_unit_scale_naive_covariance_fails(self):
        # the "phi = 1" reading of PF034C: naive covariance without the scale
        jedit(self.case('ATA-008') / 'raw/capture.json', lambda d: d['native'].update(naive=[[v / d['native']['scale'] for v in r] for r in d['native']['naive']]))
        v = self.pf_verdicts()
        self.assertTrue(all(v[f'independence_naive_covariance.{i}'] == 'FAIL' for i in range(1, 10)))
        self.assertEqual(self.rejected('ATA-008'), 'FAIL')

    def test_q04_scale_one_fails_initialized_scale(self):
        jedit(self.case('ATA-008') / 'raw/capture.json', lambda d: d['native'].update(scale=1.0))
        v = self.pf_verdicts()
        self.assertEqual((v['initialized_scale.1'], v['initialized_scale.2']), ('FAIL', 'FAIL'))

    def test_q04_coefficients_off_the_solution_fail_score_zero(self):
        jedit(self.case('ATA-008') / 'raw/capture.json', lambda d: d['native']['coef'].__setitem__(1, d['native']['coef'][1] + 1e-6))
        v = self.pf_verdicts()
        self.assertEqual(v['score_zero.2'], 'FAIL')
        self.assertEqual(v['coef.2'], 'PASS')               # 1e-6 is inside the coefficient tolerance: the score catches it

    def test_q04_missing_coefficient_names_is_not_a_pass(self):
        jedit(self.case('ATA-008') / 'raw/capture.json', lambda d: d['native'].pop('coef_names'))
        self.assertIn('native coefficient names not captured', self.rejected('ATA-008'))

    def test_nc16_gee_fixed_scale_or_other_corstr(self):
        jedit(self.case('ATA-008') / 'raw/capture.json', lambda d: d['native'].update(scale_fix=True))
        self.assertIn('default estimated-scale', self.rejected('ATA-008'))

    def test_nc16_gee_scale_convention_mismatch_fails(self):
        # N - p instead of N in the scale (another moment convention): the R1 scale check fails
        jedit(self.case('ATA-008') / 'raw/capture.json', lambda d: d['native'].update(scale=d['native']['scale'] * 1440 / 1437))
        s, _ = ev(self.case('ATA-008'), 'ATA-008')
        self.assertEqual(s['status'], 'FAIL')
        self.assertEqual(verdicts(self.case('ATA-008'))['r1.scale']['verdict'], 'FAIL')

    def test_nc18_unsafe_archive_entries(self):
        for name in ('../evil.txt', '/abs.txt', 'cases\\x.txt', 'C:/x.txt', 'cases/./x', 'cases/x. ', 'RUN_MANIFEST.json',
                     'cases/ATA-001/raw/nul', 'cases/con.txt', 'cases/COM1.json', 'cases/a\x01b'):
            z = rezip(self.root, self.tmp / 'a.zip', manifest=False, extra={name: b'x'})
            with self.subTest(name=name), self.assertRaises(ValueError):
                review.audit(z, Path(FIXT))
        link = zipfile.ZipInfo('cases/link'); link.external_attr = (0o120777 << 16)
        z = rezip(self.root, self.tmp / 'b.zip', manifest=False, extra={'cases/link': link})
        with self.assertRaises(ValueError):
            review.audit(z, Path(FIXT))

    # --- Fable review findings (v0.2.1)
    def test_string_or_bool_typed_native_values_refused(self):
        for mutate, check in [(lambda d: d['native'].update(scale=str(d['native']['scale'])), 'r1.scale'),
                              (lambda d: d['native']['qic'].update(QIC=str(d['native']['qic']['QIC'])), 'r1.QIC'),
                              (lambda d: d['native'].update(coef=[str(x) for x in d['native']['coef']]), 'r1.coef.Time'),
                              (lambda d: d['native']['qic'].update(CIC=True), 'r1.CIC')]:
            self.reset()
            jedit(self.case('ATA-008') / 'raw/capture.json', mutate)
            # 0.3.2: the original PF034C scoring refuses a non-number before any contract check (was: coerced by
            # float() and caught only by the R1 contract check)
            self.assertIn('is not a JSON number', self.rejected('ATA-008'))
        self.reset()
        jedit(self.case('ATA-008') / 'raw/capture.json', lambda d: d['native'].update(error=False))
        self.assertIn('GEE did not converge', self.rejected('ATA-008'))

    def test_duplicate_json_keys_refused(self):
        p = self.case('ATA-001') / 'raw/worker_status.json'
        p.write_text('{"status": "ERROR", "status": "COMPLETED"}')
        self.assertIn('duplicate JSON object key', self.rejected('ATA-001'))

    def test_r_package_versions_pinned_to_accepted_lock(self):
        jedit(self.case('ATA-008') / 'raw/result.json', lambda r: r['engine']['packages'].update(geepack='1.3.12'))
        self.assertIn('R package geepack 1.3.12 differs', self.rejected('ATA-008'))
        self.reset()
        jedit(self.case('ATA-001') / 'raw/result.json', lambda r: r['engine']['packages'].update(notinlock='1.0'))
        self.assertIn('R package notinlock', self.rejected('ATA-001'))

    def test_worker_r_script_pinned(self):
        jedit(self.case('ATA-003') / 'raw/environment.json', lambda d: d.update(worker_script_sha256='0' * 64))
        self.assertIn('R worker script differs', self.rejected('ATA-003'))

    def test_application_module_root(self):
        run = json.loads((self.root / 'run_manifest.json').read_text())
        s, _ = ev(self.case('ATA-001'), 'ATA-001')  # without a root: not checked
        with self.assertRaises(ValueError):
            evaluate('ATA-001', self.case('ATA-001'), CASES['ATA-001'], [r for r in ROSTERS if r['case_id'] == 'ATA-001'],
                     [k for k in KEYS if k['case_id'] == 'ATA-001'], refs(), None, 'C:/elsewhere/src')
        s2, _ = evaluate('ATA-001', self.case('ATA-001'), CASES['ATA-001'], [r for r in ROSTERS if r['case_id'] == 'ATA-001'],
                         [k for k in KEYS if k['case_id'] == 'ATA-001'], refs(), None, run['worker_module_root'])
        self.assertEqual(s, s2)

    def test_review_flags_changed_ata008_capture(self):
        # tampering ATA-008's native capture after the run: the replay must not accept the claimed result (either
        # the archive is rejected or the case is flagged inconsistent)
        jedit(self.case('ATA-008') / 'raw/capture.json', lambda d: d['native'].update(error=1))
        try:
            out = review.audit(rezip(self.root, self.tmp / 'a.zip'), Path(FIXT))
        except ValueError as e:
            self.assertIn('inconsistent', str(e))
        else:
            self.assertIs(out['consistent_with_claimed_summary'], False)

    def test_review_rscript_consistency(self):
        jedit(self.case('ATA-004') / 'raw/environment.json', lambda d: d.update(rscript_sha256='0' * 64))
        self.audit_rejects(rezip(self.root, self.tmp / 'a.zip'), ('different Rscript', 'claimed anchor checks inconsistent'))

    def test_nc22_omitted_case(self):
        shutil.rmtree(self.case('ATA-004'))
        jedit(self.root / 'summary.json', lambda d: d.remove(next(x for x in d if x['case_id'] == 'ATA-004')))
        self.assertRaises(ValueError, review.audit, rezip(self.root, self.tmp / 'a.zip'), Path(FIXT))


class ArchitectureControls(unittest.TestCase):
    def test_nc19_worker_has_no_oracle_access(self):
        src = (ROOT / 'worker/pilot_worker.py').read_text(encoding='utf-8')
        mods = {n.module for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ImportFrom)} | \
               {a.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Import) for a in n.names}
        self.assertFalse({m for m in mods if m and m.split('.')[0] in ('controller', 'reference', 'scipy')}, mods)
        for k in KEYS:
            if len(k['expected']) >= 8:  # significant digits of every non-trivial frozen anchor
                self.assertNotIn(k['expected'][:10], src)
        for name in ('Pilot_Reference_Keys', 'Pilot_Expected_Input_Rosters', 'supplemental', 'expected_v011', 'ATA_SUP1', 'ATA_Contract', 'sup1', 'contracts'):
            self.assertNotIn(name, src)

    def test_nc19_worker_command_carries_no_reference_paths(self):
        src = (ROOT / 'controller/adapter.py').read_text(encoding='utf-8')
        cmd = re.search(r"cmd=\((.*?)\n", src).group(1)
        self.assertEqual(sorted(set(re.findall(r"'--[a-z-]+'", cmd))),
                         ["'--ata-pilot'", "'--case'", "'--dataset'", "'--out'", "'--rlib'", "'--rscript'"])

    def test_nc17_worker_refuses_existing_output(self):
        sys.path.insert(0, str(ROOT / 'worker'))
        import pilot_worker
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(pilot_worker.main(['--case', 'ATA-001', '--dataset', td, '--out', td, '--rscript', td,
                                                '--rlib', td]), 3)
            self.assertEqual(os.listdir(td), [])

    def test_nc17_worker_rejects_unknown_case(self):
        sys.path.insert(0, str(ROOT / 'worker'))
        import pilot_worker
        self.assertEqual(pilot_worker.main(['--case', 'ATA-009', '--dataset', 'x', '--out', 'y', '--rscript', 'z',
                                            '--rlib', 'w']), 2)


E2E = all(os.environ.get(k) for k in ('ATA_SOURCE_ZIP', 'ATA_PORTABLE_ZIP', 'ATA_PORTABLE_DIR', 'ATA_FIXTURES_ZIP'))


@unittest.skipUnless(E2E and os.name == 'nt', 'end-to-end controller controls need the pinned archives on Windows')
class EndToEndControls(unittest.TestCase):
    """NC11 + NC22: crashing / hanging worker executables are BLOCKED with logs, every planned case returned."""

    def run_with_fake_worker(self, body, timeout, inspect=None, name='fake_worker.cmd'):
        with tempfile.TemporaryDirectory(prefix='ata-e2e-') as td:
            (Path(td) / 'qa').mkdir()
            fake = Path(td) / 'qa' / name
            fake.write_bytes(body.encode('ascii'))
            shaval = hashlib.sha256(fake.read_bytes()).hexdigest()
            tree = Path(td) / 'QA_BUILD_SHA256SUMS.txt'
            tree.write_bytes(f'{shaval}  {name}\n'.encode())
            base = Path(os.environ['ATA_PORTABLE_DIR'])
            cmd = [sys.executable, str(ROOT / 'controller/adapter.py'), '--source', os.environ['ATA_SOURCE_ZIP'],
                   '--portable', os.environ['ATA_PORTABLE_ZIP'], '--fixtures', os.environ['ATA_FIXTURES_ZIP'],
                   '--rscript', str(base / 'R/bin/x64/Rscript.exe'), '--rlib', str(base / 'rlib'),
                   '--out', str(Path(td) / 'out'), '--worker-exe', str(fake), '--worker-sha', shaval,
                   '--worker-tree', str(tree), '--timeout', str(timeout)]
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
            self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
            run = next((Path(td) / 'out').glob('ATA_Pilot_*/'))
            summary = json.loads((run / 'summary.json').read_text())
            self.assertEqual([s['case_id'] for s in summary], IDS)
            for x in summary:   # never a pass; FAIL exactly when the killed / crashed worker had written a result
                has = (run / 'cases' / x['case_id'] / 'raw' / 'result.json').is_file()
                self.assertEqual(x['status'], 'FAIL' if has else 'BLOCKED', x)
            for c in IDS:
                self.assertTrue((run / 'cases' / c / 'worker.log').is_file())
                self.assertTrue((run / 'cases' / c / 'review_error.txt').is_file())
            # W0-D11: the independent strict replay of the same archive reproduces every claimed failure detail
            out = review.audit(Path(str(run) + '.zip'), Path(os.environ['ATA_FIXTURES_ZIP']), shaval, hashlib.sha256(tree.read_bytes()).hexdigest())
            self.assertEqual(out['mode'], 'STRICT_REPLAY')
            self.assertIs(out['consistent_with_claimed_summary'], True, out['cases'])
            self.assertIs(out['all_cases_pass'], False)
            self.assertEqual([x['detail'] for x in out['cases']], [x['detail'] for x in summary])
            for c in IDS:
                self.assertTrue((run / 'cases' / c / 'process.json').is_file())
            if inspect:
                inspect(run)
            return summary

    def test_nc11_crash(self):
        s = self.run_with_fake_worker('@echo off\r\necho simulated crash\r\nexit /b 3\r\n', 60)
        self.assertTrue(all('worker exit 3' in x['detail'] for x in s))

    def test_nc11_timeout(self):
        s = self.run_with_fake_worker('@echo off\r\nping -n 30 127.0.0.1 >nul\r\n', 2)
        self.assertTrue(all('worker timeout' in x['detail'] for x in s))

    def test_nc11_killed_after_reporting_completed(self):
        """SR04 (qa.ata.3): a worker that wrote COMPLETED but had not exited when the limit expired is killed; its
        case directory must not keep claiming COMPLETED."""
        body = ('@echo off\r\nmkdir "%~7" 2>nul\r\necho {"status": "COMPLETED"}> "%~7\\worker_status.json"\r\n'
                'ping -n 30 127.0.0.1 >nul\r\n')
        captured = {}
        s = self.run_with_fake_worker(body, 3, lambda run: captured.update(
            {c: json.loads((run / 'cases' / c / 'raw' / 'worker_status.json').read_text(encoding='utf-8')) for c in IDS}))
        self.assertTrue(all('worker timeout' in x['detail'] for x in s))
        for c, st in captured.items():
            self.assertEqual(st['status'], 'KILLED_BY_CONTROLLER', c)
            self.assertEqual(st['worker_reported'], {'status': 'COMPLETED'}, c)
        self.assertTrue(all(x['detail'] == 'worker timeout' for x in s))

    def test_nc11_killed_after_writing_its_result(self):
        """FABLE-W0C-06: killed after writing result.json and COMPLETED: FAIL (result present), never a pass; the replay
        reproduces it (run_with_fake_worker checks the strict review and the process records)."""
        body = ('@echo off\r\nmkdir "%~7" 2>nul\r\necho {"status": "ok"}> "%~7\\result.json"\r\n'
                'echo {"status": "COMPLETED"}> "%~7\\worker_status.json"\r\nping -n 30 127.0.0.1 >nul\r\n')
        s = self.run_with_fake_worker(body, 3)
        self.assertTrue(all(x['detail'] == 'worker timeout' for x in s), s)
        self.assertTrue(all(x['status'] == 'FAIL' for x in s), s)

    def test_w0d03_worker_that_cannot_start(self):
        """AUD-W0D-03: Popen fails (not an executable). BLOCKED with the start error, a 'not started' process record and a
        consistent strict replay (run_with_fake_worker asserts it) - not an 'invalid evidence' replay."""
        s = self.run_with_fake_worker('this is not a program', 60, name='fake_worker.exe')
        self.assertTrue(all(x['status'] == 'BLOCKED' and x['detail'].startswith('worker not started: OSError') for x in s), s)

    def test_w0d04_exit0_without_result_replays_consistently(self):
        """AUD-W0D-04: a worker that exits 0 without writing anything; the missing-file detail names the file relative to
        the case folder, so the controller's run and the replay state the same detail."""
        s = self.run_with_fake_worker('@echo off\r\nexit /b 0\r\n', 60)
        self.assertTrue(all(x['status'] == 'BLOCKED' and '<case>' in x['detail'] for x in s), s)

    def test_nc11_crash_after_reporting_completed(self):
        """W0-D11: a worker that wrote COMPLETED and then exited nonzero is a failure; the replay says so, too."""
        body = ('@echo off\r\nmkdir "%~7" 2>nul\r\necho {"status": "COMPLETED"}> "%~7\\worker_status.json"\r\nexit /b 5\r\n')
        s = self.run_with_fake_worker(body, 60)
        self.assertTrue(all(x['detail'] == 'worker exit 5' for x in s), s)



class KilledWorkerStatus(unittest.TestCase):
    """SR04 (qa.ata.3): a worker killed at the time limit after writing COMPLETED must not leave that claim."""

    def test_killed_worker_status_is_overwritten_and_keeps_the_report(self):
        from controller.adapter import mark_killed
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / 'raw' / 'worker_status.json'
            f.parent.mkdir()
            f.write_text('{"status": "COMPLETED"}', encoding='utf-8')
            mark_killed(f, 'timeout after 2 s')
            st = json.loads(f.read_text(encoding='utf-8'))
            self.assertEqual(st['status'], 'KILLED_BY_CONTROLLER')
            self.assertEqual(st['worker_reported'], {'status': 'COMPLETED'})
            self.assertEqual(st['reason'], 'timeout after 2 s')

    def test_killed_worker_without_status_file_gets_one(self):
        from controller.adapter import mark_killed
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / 'gui' / 'gui_status.json'
            mark_killed(f, 'timeout after 2 s')
            st = json.loads(f.read_text(encoding='utf-8'))
            self.assertEqual(st['status'], 'KILLED_BY_CONTROLLER')
            self.assertIsNone(st['worker_reported'])

    def test_unreadable_status_is_kept_verbatim(self):
        from controller.adapter import mark_killed
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / 'worker_status.json'
            f.write_text('{"status": "COMPL', encoding='utf-8')
            mark_killed(f, 'timeout after 2 s')
            st = json.loads(f.read_text(encoding='utf-8'))
            self.assertEqual(st['status'], 'KILLED_BY_CONTROLLER')
            self.assertEqual(st['worker_reported_raw'], '{"status": "COMPL')


class StatusVocabulary(unittest.TestCase):
    def test_nc20_controller_has_no_not_applicable_status(self):
        # the controller can only emit these statuses; there is no N/A / skipped / waived path for a planned case
        src = (ROOT / 'controller/adapter.py').read_text(encoding='utf-8') + (ROOT / 'controller/contract.py').read_text(encoding='utf-8')
        for word in ('NOT_APPLICABLE', "'N/A'", 'WAIVED', "'SKIPPED'"):
            self.assertNotIn(word, src)


@unittest.skipUnless(os.environ.get('ATA_PORTABLE_DIR') and EVID, 'ATA_PORTABLE_DIR / ATA_EVIDENCE_ZIP not set')
class GuiSeamFailFast(unittest.TestCase):
    def run_bad(self, case):
        tmp = Path(tempfile.mkdtemp(prefix='ata-gui-'))
        try:
            with zipfile.ZipFile(EVID) as z:
                name = next(n for n in z.namelist() if n.endswith(f'cases/{case}/input.csv'))
                (tmp / 'input.csv').write_bytes(z.read(name))
            (tmp / 'emptylib').mkdir()
            portable = Path(os.environ['ATA_PORTABLE_DIR'])
            env = dict(os.environ, PYTHONPATH=str(ROOT.parents[1] / 'src'))
            t0 = __import__('time').monotonic()
            p = subprocess.run([sys.executable, str(ROOT / 'worker/gui_worker.py'), '--case', case, '--dataset', str(tmp / 'input.csv'),
                                '--out', str(tmp / 'out'), '--rscript', str(portable / 'R/bin/x64/Rscript.exe'), '--rlib', str(tmp / 'emptylib'),
                                '--offscreen'], env=env, capture_output=True, timeout=240)
            return p.returncode, __import__('time').monotonic() - t0, json.loads((tmp / 'out/gui_status.json').read_text(encoding='utf-8'))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_mixed_and_survey_page_errors_fail_fast(self):
        # FABLE-R6-02: these pages show a failed fit as red text (no dialog); it must end the run with that text
        for case in ('ATA-006', 'ATA-007'):
            rc, dt, st = self.run_bad(case)
            self.assertEqual((rc, st['status']), (1, 'ERROR'), case)
            self.assertIn('error instead of a result', st['message'])
            self.assertLess(dt, 120, case)

    def test_page_error_message_fails_fast_with_diagnostics(self):
        """FABLE-W0-05-03: an error dialog on the page must end the GUI run at once with its text, not hang."""
        tmp = Path(tempfile.mkdtemp(prefix='ata-gui-'))
        try:
            with zipfile.ZipFile(EVID) as z:
                name = next(n for n in z.namelist() if n.endswith('cases/ATA-001/input.csv'))
                (tmp / 'input.csv').write_bytes(z.read(name))
            (tmp / 'emptylib').mkdir()
            portable = Path(os.environ['ATA_PORTABLE_DIR'])
            env = dict(os.environ, PYTHONPATH=str(ROOT.parents[1] / 'src'))
            t0 = __import__('time').monotonic()
            p = subprocess.run([sys.executable, str(ROOT / 'worker/gui_worker.py'), '--case', 'ATA-001', '--dataset', str(tmp / 'input.csv'),
                                '--out', str(tmp / 'out'), '--rscript', str(portable / 'R/bin/x64/Rscript.exe'), '--rlib', str(tmp / 'emptylib'),
                                '--offscreen'], env=env, capture_output=True, timeout=240)
            self.assertEqual(p.returncode, 1)
            self.assertLess(__import__('time').monotonic() - t0, 120)
            st = json.loads((tmp / 'out/gui_status.json').read_text(encoding='utf-8'))
            self.assertEqual(st['status'], 'ERROR'); self.assertIn('Analysis failed', st['message'])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


LEGACY = os.environ.get('ATA_LEGACY_EVIDENCE_ZIP')   # an adapter-0.2.1 archive (8 planned cases)


@unittest.skipUnless(LEGACY and FIXT, 'ATA_LEGACY_EVIDENCE_ZIP / ATA_FIXTURES_ZIP not set')
class LegacyRescore(unittest.TestCase):
    def test_rescore_of_an_eight_case_v021_archive(self):
        """FABLE-R2-01 / R6-03: older archives stay reviewable under the current contract; plain replay refuses them."""
        out = review.audit(Path(LEGACY), Path(FIXT), rescore=True)
        self.assertEqual([c['case_id'] for c in out['cases']], IDS[:8])
        self.assertEqual(out['archive_contract'], None)                # 0.2.1 had no contract
        self.assertIsNone(out['consistent_with_claimed_summary'])
        self.assertEqual(next(c for c in out['cases'] if c['case_id'] == 'ATA-008')['status'], 'FAIL')   # W0-D02 in alpha.2
        with self.assertRaisesRegex(ValueError, 'archive written by adapter 0.2.1'):
            review.audit(Path(LEGACY), Path(FIXT))
if __name__ == '__main__':
    unittest.main(verbosity=2)
